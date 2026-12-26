"""Amerikaanse federale rechtspraak uit de bulkbestanden van CourtListener (Free Law Project; #323).

Elk kwartaal zet CourtListener zijn tabellen als CSV (bz2) in een openbare S3-map, vrij van bekende auteursrechten
(Public Domain Mark; https://wiki.free.law/c/courtlistener/help/api/bulk-data/bulk-legal-data, 23-12-2026). Hier alleen
het Supreme Court en de federale hoven van beroep.

De opinions zijn samen ruim 50 GB gecomprimeerd. Daarom wordt elk bestand één keer gestreamd en meteen gefilterd, zonder
het op te slaan; na een verbroken verbinding gaat het verder waar het was. Wat nodig is, komt in een werkbestand
(`<datamap>/courtlistener/<versie>-<hoven>.db`):

1. dockets → hof en zaaknummer; 2. clusters (= de zaken); 3. citations → vindplaatsen; 4. opinions → tekst per opinie.

Een stap die af is, wordt bij een volgende keer overgeslagen. Daarna gaan de zaken naar `Uitspraak`, de meest geciteerde
eerst, en als laatste worden alle verwijzingen in één keer gekoppeld. Het werkbestand mag na afloop weg.

Overgeslagen: zaken die CourtListener op verzoek afschermt (`blocked`), en `Unpublished`: die gelden niet als precedent.
"""
from __future__ import annotations

import bz2
import csv
import io
import json
import re
import sqlite3
import time
import zlib
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import Uitspraak, now
from ..services import gegevensbronnen, gerechten, leading_cases
from ..services import uitspraken as dienst
from . import http, ruimte

BASIS = "https://com-courtlistener-storage.s3-us-west-2.amazonaws.com"
WEB = "https://www.courtlistener.com/opinion/{id}/{slug}/"
TABELLEN = ("dockets", "opinion-clusters", "citations", "opinions")
# court_id van CourtListener → (Gerecht.code, zoals het hof in een citatie staat)
HOVEN: dict[str, tuple[str, str]] = {
    "scotus": ("US-SCOTUS", ""),
    "ca1": ("US-CA1", "1st Cir."), "ca2": ("US-CA2", "2d Cir."), "ca3": ("US-CA3", "3d Cir."),
    "ca4": ("US-CA4", "4th Cir."), "ca5": ("US-CA5", "5th Cir."), "ca6": ("US-CA6", "6th Cir."),
    "ca7": ("US-CA7", "7th Cir."), "ca8": ("US-CA8", "8th Cir."), "ca9": ("US-CA9", "9th Cir."),
    "ca10": ("US-CA10", "10th Cir."), "ca11": ("US-CA11", "11th Cir."),
    "cadc": ("US-CADC", "D.C. Cir."), "cafc": ("US-CAFC", "Fed. Cir."),
}
# Wat de import van alle hoven kost, per GB van opinions.csv.bz2. Gemeten op 26-12-2026 aan 24 stukken uit de versie van
# 30-09-2026 (55 GB): 1,35 miljoen zaken met een vindplaats, 10 GB tekst en 12 miljoen verwijzingen; samen met opinies die
# alleen aan hun tekst als federaal te herkennen zijn 2,1 miljoen zaken, 22 GB en 19 miljoen. Gerekend is met het hoogste.
# Per rij 0,4 kB (uitspraak) en 0,09 kB (verwijzing), in het werkbestand gecomprimeerd tot 36 %.
WERK_PER_GB = 0.17
DB_PER_GB = 0.45
ZAKEN_PER_GB = 38_000
# `koppel_alle` houdt alle vindplaatsen in het geheugen: 1,3 kB per zaak. De container heeft 384 MB en is dus te klein.
GEHEUGEN_GB = 3.0
# De officiële vindplaats eerst; wat er niet in staat is een parallelle vindplaats.
_RANG = {"U.S.": 0, "F.4th": 1, "F.3d": 1, "F.2d": 1, "F.": 1, "S. Ct.": 2, "L. Ed.": 3, "L. Ed. 2d": 3}
_OFFICIEEL = 1  # tot en met deze rang
_DATABANK = {"6", "7"}  # Lexis en Westlaw: nummers van betaalde databanken, geen vindplaats voor de lezer
# Volgorde die CourtListener zelf aanraadt: html_with_citations bestaat voor bijna alles.
_TEKSTVELDEN = ("html_with_citations", "html_columbia", "html_lawbox", "xml_harvard", "html_anon_2020", "html", "plain_text")
_SOORTEN = {"010": None, "015": "Unanimous opinion", "020": "Opinion of the Court", "025": "Plurality opinion",
            "030": "Concurring opinion", "035": "Concurring in part and dissenting in part", "040": "Dissenting opinion",
            "050": "Addendum", "060": "Remittitur", "070": "Rehearing", "080": "On the merits",
            "090": "On motion to strike cost bill", "100": "Trial court document"}


# --- bestanden --------------------------------------------------------------------------

def versies(c: httpx.Client) -> list[str]:
    """Datums waarvoor alle vier de tabellen er staan, nieuwste eerst (tijdens het maken staan er nog niet alle)."""
    per_tabel = []
    for tabel in TABELLEN:
        r = c.get(BASIS + "/", params={"list-type": "2", "prefix": f"bulk-data/{tabel}-"})
        r.raise_for_status()
        per_tabel.append(set(re.findall(rf"<Key>bulk-data/{tabel}-(\d{{4}}-\d\d-\d\d)\.csv\.bz2</Key>", r.text)))
    return sorted(set.intersection(*per_tabel), reverse=True)


def _brokken(c: httpx.Client, url: str, pogingen: int = 8, pauze: float = 10.0) -> Iterator[bytes]:
    """De bytes van `url`; na een verbroken verbinding verder vanaf de laatste byte, zolang het hetzelfde bestand is."""
    positie, mis, etag, totaal = 0, 0, None, None
    while totaal is None or positie < totaal:
        kop = {"Range": f"bytes={positie}-", "If-Match": etag} if positie and etag else {}
        try:
            with c.stream("GET", url, headers=kop) as r:
                r.raise_for_status()
                if positie and r.status_code != 206:
                    raise RuntimeError(f"{url}: hervatten lukt niet (HTTP {r.status_code})")
                if not positie:
                    etag = r.headers.get("etag")
                    totaal = int(r.headers["content-length"])
                for brok in r.iter_raw():
                    positie += len(brok)
                    mis = 0
                    yield brok
        except (httpx.TransportError, httpx.HTTPStatusError) as e:
            mis += 1
            # Een storing bij S3 (5xx) gaat voorbij; een 4xx (bestand weg of vervangen) niet.
            blijvend = isinstance(e, httpx.HTTPStatusError) and e.response.status_code < 500
            if blijvend or mis >= pogingen or not etag:
                raise
            time.sleep(pauze * mis)


class _Uitgepakt(io.RawIOBase):
    """Bz2-brokken als leesbaar bestand; ook als het uit meer stromen achter elkaar bestaat."""

    def __init__(self, brokken: Iterable[bytes]) -> None:
        self.brokken = iter(brokken)
        self.bz2 = bz2.BZ2Decompressor()
        self.over = b""
        self.leeg = True  # nog niets van de huidige stroom gelezen

    def readable(self) -> bool:
        return True

    def readinto(self, doel) -> int:
        while not self.over:
            if self.bz2.eof:
                rest, self.bz2, self.leeg = self.bz2.unused_data, bz2.BZ2Decompressor(), True
            elif self.bz2.needs_input:
                rest = next(self.brokken, b"")
                if not rest:
                    if self.leeg:
                        return 0
                    raise EOFError("het bestand is afgekapt")
            else:
                rest = b""
            if rest:
                self.leeg = False
            self.over = self.bz2.decompress(rest, max_length=1 << 20) if rest or not self.leeg else b""
        n = min(len(doel), len(self.over))
        doel[:n], self.over = self.over[:n], self.over[n:]
        return n


def rijen(brokken: Iterable[bytes]) -> Iterator[dict[str, str]]:
    """De rijen van een bulkbestand: CSV van PostgreSQL met kopregel en `\\` als escape."""
    csv.field_size_limit(1 << 30)  # gescande opinies staan als base64 in één veld
    tekst = io.TextIOWrapper(io.BufferedReader(_Uitgepakt(brokken), 1 << 20), encoding="utf-8", newline="")
    lezer = csv.reader(tekst, doublequote=False, escapechar="\\")
    kop = next(lezer)
    for rij in lezer:
        if len(rij) != len(kop):
            raise ValueError(f"rij met {len(rij)} velden in plaats van {len(kop)}")
        yield dict(zip(kop, rij))


# --- tekst ------------------------------------------------------------------------------

class _Alineas(HTMLParser):
    """Alinea's uit de HTML of XML van een opinie, zonder paginanummers en scripts."""

    BLOK = {"p", "div", "blockquote", "pre", "li", "tr", "table", "center", "opinion", "author", "footnote", "judges",
            "attorneys", "headnotes", "h1", "h2", "h3", "h4", "h5", "h6"}
    WEG = {"style", "script", "page-number"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.weg: list[str] = []
        self.pre = 0
        self.stukken: list[str] = []
        self.alineas: list[str] = []

    def _sluit(self) -> None:
        geheel = "".join(self.stukken)
        self.stukken = []
        for deel in re.split(r"\n[ \t\f]*\n|\f", geheel) if self.pre else [geheel]:
            if t := " ".join(deel.split()):
                self.alineas.append(t)

    def handle_starttag(self, tag: str, attrs) -> None:
        if self.weg:
            if tag == self.weg[-1]:
                self.weg.append(tag)
        elif tag in self.WEG or (tag == "span" and "star-pagination" in (dict(attrs).get("class") or "")):
            self.weg.append(tag)
        elif tag in self.BLOK:
            self._sluit()
            self.pre += tag == "pre"
        elif tag in ("br", "td"):
            self.stukken.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if self.weg:
            if tag == self.weg[-1]:
                self.weg.pop()
        elif tag in self.BLOK:
            self._sluit()
            if tag == "pre":
                self.pre = max(0, self.pre - 1)

    def handle_data(self, data: str) -> None:
        if not self.weg:
            self.stukken.append(data)


def tekst(rij: dict[str, str]) -> str:
    """De tekst van één opinie in alinea's, uit het beste veld dat gevuld is."""
    for veld in _TEKSTVELDEN:
        bron = (rij.get(veld) or "").strip()
        if not bron:
            continue
        p = _Alineas()
        if veld == "plain_text":
            p.pre = 1
            p.handle_data(bron)
        else:
            p.feed(bron)
            p.close()
        p._sluit()
        if p.alineas:
            return "\n\n".join(p.alineas)
    return ""


def voeg_samen(opinies: list[tuple[str, str, str]]) -> str | None:
    """(soort, auteur, tekst) → één tekst met een kop per opinie. Een samengevoegde versie (`010`) vervalt als de losse
    opinies er ook zijn."""
    met = sorted((o for o in opinies if o[2]), key=lambda o: o[0])
    los = [o for o in met if not o[0].startswith("010")]
    delen: list[str] = []
    for soort, auteur, t in los or met:
        kop = _SOORTEN.get(soort[:3])
        if kop and (len(los) > 1 or auteur):
            delen.append(f"{kop} ({auteur})" if auteur else kop)
        delen.append(t)
    return "\n\n".join(delen) or None


# --- werkbestand --------------------------------------------------------------------------

_SCHEMA = """
CREATE TABLE IF NOT EXISTS klaar (stap TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS docket (id INTEGER PRIMARY KEY, hof TEXT, nummer TEXT);
CREATE TABLE IF NOT EXISTS zaak (id INTEGER PRIMARY KEY, docket INTEGER, naam TEXT, datum TEXT, slug TEXT,
                                 samenvatting TEXT, geciteerd INTEGER);
CREATE TABLE IF NOT EXISTS vindplaats (zaak INTEGER, rang INTEGER, citatie TEXT, PRIMARY KEY (zaak, citatie)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS opinie (id INTEGER PRIMARY KEY, zaak INTEGER, soort TEXT, auteur TEXT, tekst BLOB);
"""


@contextmanager
def _werkbestand(pad: Path) -> Iterator[sqlite3.Connection]:
    pad.parent.mkdir(parents=True, exist_ok=True)
    w = sqlite3.connect(pad)
    try:
        w.executescript(_SCHEMA)
        yield w
    finally:
        w.close()


def _dockets(w: sqlite3.Connection, bron: Iterable[dict[str, str]], hoven: list[str]) -> None:
    w.executemany("INSERT OR REPLACE INTO docket VALUES (?, ?, ?)",
                  ((int(r["id"]), r["court_id"], r["docket_number"]) for r in bron if r["court_id"] in hoven))


def _zaken(w: sqlite3.Connection, bron: Iterable[dict[str, str]], hoven: list[str]) -> None:
    dockets = {i for (i,) in w.execute("SELECT id FROM docket")}
    w.executemany("INSERT OR REPLACE INTO zaak VALUES (?, ?, ?, ?, ?, ?, ?)", (
        (int(r["id"]), int(r["docket_id"]), r["case_name"] or r["case_name_full"] or r["case_name_short"],
         r["date_filed"], r["slug"], r["syllabus"], int(r["citation_count"] or 0))
        for r in bron
        if r["docket_id"] and int(r["docket_id"]) in dockets and r["blocked"] != "t"
        and r["precedential_status"] != "Unpublished"))


def _vindplaatsen(w: sqlite3.Connection, bron: Iterable[dict[str, str]], hoven: list[str]) -> None:
    zaken = {i for (i,) in w.execute("SELECT id FROM zaak")}
    w.executemany("INSERT OR REPLACE INTO vindplaats VALUES (?, ?, ?)", (
        (int(r["cluster_id"]), _RANG.get(r["reporter"], 4),
         dienst.normaliseer(f"{r['volume']} {r['reporter']} {r['page']}"))
        for r in bron if int(r["cluster_id"]) in zaken and r["type"] not in _DATABANK and r["page"]))


def _bewaakt(bron: Iterable[dict[str, str]]) -> Iterator[dict[str, str]]:
    """De opinies lezen duurt uren: intussen de schijf en het geheugen in de gaten houden."""
    for n, r in enumerate(bron):
        if n % 50_000 == 0:
            ruimte.controleer()
        yield r


def _opinies(w: sqlite3.Connection, bron: Iterable[dict[str, str]], hoven: list[str]) -> None:
    zaken = {i for (i,) in w.execute("SELECT id FROM zaak")}
    w.executemany("INSERT OR REPLACE INTO opinie VALUES (?, ?, ?, ?, ?)", (
        (int(r["id"]), int(r["cluster_id"]), r["type"], r["author_str"], zlib.compress(tekst(r).encode()))
        for r in _bewaakt(bron) if int(r["cluster_id"]) in zaken))
    w.execute("CREATE INDEX IF NOT EXISTS opinie_zaak ON opinie (zaak)")


_STAPPEN = (("dockets", _dockets), ("opinion-clusters", _zaken), ("citations", _vindplaatsen), ("opinions", _opinies))


def verzamel(w: sqlite3.Connection, c: httpx.Client, versie: str, hoven: list[str], melding: Callable[[str], None]) -> None:
    """De vier tabellen gefilterd in het werkbestand; elke stap in één transactie, zodat een halve stap niet telt."""
    for tabel, stap in _STAPPEN:
        if w.execute("SELECT 1 FROM klaar WHERE stap = ?", (tabel,)).fetchone():
            continue
        url = f"{BASIS}/bulk-data/{tabel}-{versie}.csv.bz2"
        melding(f"  {tabel}-{versie} lezen")
        with w:
            stap(w, rijen(_brokken(c, url)), hoven)
            w.execute("INSERT INTO klaar VALUES (?)", (tabel,))


# --- opslaan --------------------------------------------------------------------------------

@dataclass
class Gelezen:
    id: int
    hof: str
    naam: str
    datum: date | None
    nummer: str | None
    slug: str
    samenvatting: str | None
    vindplaatsen: list[str] = field(default_factory=list)  # officiële eerst
    officieel: str | None = None
    tekst: str | None = None

    @property
    def bron_url(self) -> str:
        return WEB.format(id=self.id, slug=self.slug or "-")


def citatie(g: Gelezen) -> str:
    """'Brown v. Board of Education, 347 U.S. 483 (1954)'; '…, 123 F.3d 456 (9th Cir. 1997)'; zonder vindplaats met het
    zaaknummer. Een lange zaaknaam wordt ingekort (kolom van 200)."""
    waar = g.officieel or (g.vindplaatsen[0] if g.vindplaatsen else None) or (f"No. {g.nummer[:60]}" if g.nummer else None)
    haken = " ".join(x for x in (HOVEN[g.hof][1], str(g.datum.year) if g.datum else "") if x)
    staart = (f", {waar}" if waar else "") + (f" ({haken})" if haken else "")
    ruimte = 200 - len(staart)
    naam = g.naam if len(g.naam) <= ruimte else g.naam[:ruimte - 1].rstrip() + "…"
    return naam + staart


def _datum(s: str) -> date | None:
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


def zaken(w: sqlite3.Connection) -> Iterator[Gelezen]:
    """De zaken uit het werkbestand, de meest geciteerde eerst; nog zonder tekst."""
    q = ("SELECT z.id, d.hof, z.naam, z.datum, d.nummer, z.slug, z.samenvatting FROM zaak z JOIN docket d ON d.id = z.docket "
         "ORDER BY z.geciteerd DESC, z.id")
    for i, hof, naam, datum, nummer, slug, samenvatting in w.execute(q):
        plaatsen = w.execute("SELECT rang, citatie FROM vindplaats WHERE zaak = ? ORDER BY rang, citatie", (i,)).fetchall()
        yield Gelezen(i, hof, naam, _datum(datum), nummer or None, slug,
                      tekst({"html": samenvatting}) or None, [p for _, p in plaatsen],
                      plaatsen[0][1] if plaatsen and plaatsen[0][0] <= _OFFICIEEL else None)


def _tekst_van(w: sqlite3.Connection, zaak: int) -> str | None:
    return voeg_samen([(soort, auteur, zlib.decompress(t).decode()) for soort, auteur, t in w.execute(
        "SELECT soort, auteur, tekst FROM opinie WHERE zaak = ? ORDER BY soort, id", (zaak,))])


def _parallel(g: Gelezen, bron_id: str) -> str | None:
    """Alle vindplaatsen behalve `bron_id`; ook de officiële als een andere zaak op die bladzijde haar al heeft."""
    ook = [p for p in g.vindplaatsen if p != bron_id]
    return json.dumps(ook) if ook else None


def bewaar(db: Session, g: Gelezen, bron_id: str, bestaand: int | None = None) -> Uitspraak:
    """Koppelen gebeurt na afloop voor alles tegelijk (`uitspraken.koppel_alle`)."""
    u = (db.get(Uitspraak, bestaand) if bestaand else None) or Uitspraak(stelsel_code="US")
    u.bron_id, u.gerecht_code, u.citatie = bron_id, HOVEN[g.hof][0], citatie(g)
    u.parallel = _parallel(g, bron_id)
    u.datum, u.zaaknummer, u.titel = g.datum, (g.nummer or "")[:120] or None, g.naam[:400] or None
    if not leading_cases.is_eigen_samenvatting(u):  # die van een leading case gaat voor de syllabus
        u.samenvatting = g.samenvatting
    u.tekst, u.taal, u.bron_url, u.opgehaald = g.tekst, "en", g.bron_url, now()
    db.add(u)
    db.flush()
    # Geen wetsartikelen: "CPLR article 78" werd art. 78 van de VS en "Art. 4, Constitution of Missouri" de Ierse grondwet
    # (steekproef 25-12-2026), en "28 U.S.C. § 1291" herkent `citaties` niet.
    dienst.vervang_verwijzingen(db, u, dienst.verwijzingen_van(g.tekst or "", "US", eigen=g.officieel or bron_id, wetten=False))
    return u


@dataclass
class Resultaat:
    versie: str = ""
    bekeken: int = 0
    nieuw: int = 0
    bijgewerkt: int = 0
    overgeslagen: int = 0
    zonder_tekst: int = 0
    gekoppeld: int = 0
    fouten: int = 0


def controleer_ruimte(db: Session, c: httpx.Client, versie: str, werk: Path) -> str:
    """Stopt (`ruimte.Stop`) als schijf of geheugen niet genoeg is voor de import van alle hoven; geeft anders de rekensom.
    Wat een eerdere poging al schreef, telt niet nog eens mee."""
    r = c.head(f"{BASIS}/bulk-data/opinions-{versie}.csv.bz2")
    r.raise_for_status()
    bron = int(r.headers["content-length"]) / 1e9
    werk_nu = werk.stat().st_size / 1e9 if werk.exists() else 0.0
    er_al = db.scalar(select(func.count()).select_from(Uitspraak).where(
        Uitspraak.stelsel_code == "US", Uitspraak.bron_url.startswith(WEB.split("{")[0]))) or 0
    werk_gb = max(0.0, WERK_PER_GB * bron - werk_nu)
    db_gb = DB_PER_GB * bron * max(0.0, 1 - er_al / (ZAKEN_PER_GB * bron))
    nodig, vrij = werk_gb + db_gb + settings.min_vrij_gb, ruimte.vrij_gb(settings.data_dir)
    som = (f"schijf: {nodig:.0f} GB nodig (werkbestand {werk_gb:.0f}, database {db_gb:.0f}, reserve {settings.min_vrij_gb:g}), "
           f"{vrij:.0f} GB vrij")
    if vrij < nodig:
        raise ruimte.Stop(f"te weinig {som}")
    geheugen = ruimte.vrij_geheugen_gb()
    if geheugen is not None:
        som += f"; geheugen: {GEHEUGEN_GB:g} GB nodig, {geheugen:.1f} GB vrij"
        if geheugen < GEHEUGEN_GB:
            raise ruimte.Stop(f"te weinig geheugen ({som})")
    return som


def importeer(db: Session, hoven: Iterable[str] = ("scotus",), limiet: int | None = None, opnieuw: bool = False,
              melding: Callable[[str], None] = print, c: httpx.Client | None = None, versie: str | None = None) -> Resultaat:
    """De nieuwste bulkversie inlezen voor `hoven`. `limiet` geldt voor het opslaan (de meest geciteerde zaken); de
    bestanden worden ook dan helemaal gelezen."""
    hoven = sorted(set(hoven))
    if onbekend := [h for h in hoven if h not in HOVEN]:
        raise ValueError(f"onbekend hof: {', '.join(onbekend)} (kies uit {', '.join(HOVEN)})")
    if not gegevensbronnen.mag_importeren(BASIS):
        raise RuntimeError("de bron staat importeren niet toe (gegevensbronnen.py)")
    gerechten.zorg(db)
    db.commit()
    eigen = c is None
    c = c or http.client()
    try:
        if not versie:
            versie = next(iter(versies(c)), None)
        if not versie:
            raise RuntimeError("geen volledige bulkversie gevonden")
        res = Resultaat(versie)
        werk = settings.data_dir / "courtlistener" / f"{versie}-{'-'.join(hoven)}.db"
        melding(f"  {controleer_ruimte(db, c, versie, werk)}")
        with _werkbestand(werk) as w:
            verzamel(w, c, versie, hoven, melding)
            _opslaan(db, w, res, limiet, opnieuw, melding)
    finally:
        if eigen:
            c.close()
    res.gekoppeld = dienst.koppel_alle(db)
    return res


def _opslaan(db: Session, w: sqlite3.Connection, res: Resultaat, limiet: int | None, opnieuw: bool,
             melding: Callable[[str], None]) -> None:
    # Het clusternummer in bron_url blijft gelijk, ook als een zaak later zijn vindplaats in U.S. of F.4th krijgt.
    bekend: dict[int, tuple[int, str, str, str | None]] = {}
    bezet: set[str] = set()
    # Een leading case (seed/leading_cases.py) staat er al zonder tekst: de importer vult die rij aan. De naam of anders de
    # dag moet kloppen, want op dezelfde bladzijde kan een andere zaak staan.
    zonder_tekst: dict[str, tuple[tuple[int, str, str, str | None], str, date | None]] = {}
    for uid, bron_id, cit, par, url, titel, datum, leeg in db.execute(
            select(Uitspraak.id, Uitspraak.bron_id, Uitspraak.citatie, Uitspraak.parallel, Uitspraak.bron_url, Uitspraak.titel,
                   Uitspraak.datum, Uitspraak.tekst.is_(None)).where(Uitspraak.stelsel_code == "US")):
        bezet.add(bron_id)
        if m := re.match(r"https://www\.courtlistener\.com/opinion/(\d+)/", url or ""):
            bekend[int(m.group(1))] = (uid, bron_id, cit, par)
        elif leeg:
            zonder_tekst[bron_id] = ((uid, bron_id, cit, par), leading_cases.partij(titel), datum)
    for g in zaken(w):
        if limiet and res.bekeken >= limiet:
            break
        if res.bekeken % 1000 == 0:
            ruimte.controleer()
        res.bekeken += 1
        rij = bekend.get(g.id)
        if not rij and g.officieel in zonder_tekst:
            leeg, partij, datum = zonder_tekst[g.officieel]
            if partij == leading_cases.partij(g.naam) or (datum and datum == g.datum):
                rij = leeg
        uid, oud, *rest = rij or (None, None)
        # Op één bladzijde van U.S. of F.3d kunnen meer zaken staan: de meest geciteerde krijgt de vindplaats als id.
        bron_id = g.officieel if g.officieel and (g.officieel == oud or g.officieel not in bezet) else f"CourtListener {g.id}"
        if g.id in bekend and bron_id == oud and rest == [citatie(g), _parallel(g, bron_id)] and not opnieuw:
            res.overgeslagen += 1
            continue
        try:
            g.tekst = _tekst_van(w, g.id)
            if not g.tekst:
                res.zonder_tekst += 1
                continue
            bewaar(db, g, bron_id, uid)
            db.commit()
        except Exception as e:  # noqa: BLE001 — één kapotte zaak mag de rest niet tegenhouden
            db.rollback()
            res.fouten += 1
            melding(f"  {bron_id}: {e}")
            continue
        zonder_tekst.pop(oud or "", None)  # een tweede zaak op die bladzijde krijgt een eigen rij
        bezet.discard(oud or "")
        bezet.add(bron_id)
        if uid:
            res.bijgewerkt += 1
        else:
            res.nieuw += 1
        if (res.nieuw + res.bijgewerkt) % 1000 == 0:
            db.expunge_all()
            melding(f"  {res.bekeken} bekeken, {res.nieuw} nieuw, {res.bijgewerkt} bijgewerkt")

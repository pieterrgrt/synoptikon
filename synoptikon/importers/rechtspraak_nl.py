"""Uitspraken van de Nederlandse rechtspraak uit de open data van data.rechtspraak.nl.

1. `zoeken`: Atom-lijst van ECLI's per instantie (standaard de Hoge Raad), nieuwste eerst, in porties van 1000
   (`max`/`from`); met `sinds` alleen wat sinds die datum is gewijzigd (`modified`).
2. `content?id=ECLI`: per uitspraak de metadata (RDF), inhoudsindicatie en volledige tekst.

Elke uitspraak wordt een `Uitspraak` met zijn verwijzingen (services/uitspraken.py); de formele relaties uit de
metadata (in cassatie op, conclusie) komen er ook bij. Wat er al staat, wordt overgeslagen tenzij `opnieuw`.
De HTTP-client is beleefd (één verzoek per seconde per host, zie http.py).
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Uitspraak, Verwijzing, now
from ..services import gegevensbronnen, gerechten
from ..services import uitspraken as dienst
from . import http

ZOEKEN = "https://data.rechtspraak.nl/uitspraken/zoeken"
INHOUD = "https://data.rechtspraak.nl/uitspraken/content"
WEB = "https://uitspraken.rechtspraak.nl/details?id={ecli}"
INSTANTIES = {
    "HR": "http://standaarden.overheid.nl/owms/terms/Hoge_Raad_der_Nederlanden",
    "PHR": "http://standaarden.overheid.nl/owms/terms/Parket_bij_de_Hoge_Raad",
    "RVS": "http://standaarden.overheid.nl/owms/terms/Raad_van_State",
    "CRVB": "http://standaarden.overheid.nl/owms/terms/Centrale_Raad_van_Beroep",
    "CBB": "http://standaarden.overheid.nl/owms/terms/College_van_Beroep_voor_het_bedrijfsleven",
}
_MAANDEN = ("januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september", "oktober",
            "november", "december")
_ATOM = "{http://www.w3.org/2005/Atom}"


def _lokaal(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


# `<?linebreak?>` verdwijnt bij het parsen en plakt dan twee zinnen aan elkaar; daarom eerst een eigen teken.
_REGEL = "\ue000"


def _tekst(el) -> str:
    return re.sub(r"\s+", " ", " ".join(el.itertext()).replace(_REGEL, " ")).strip()


def _alinea_tekst(el) -> str:
    """Volledige tekst, met een lege regel tussen de alinea's en een enkele regelovergang waar de bron die binnen een alinea zet.

    Het nummer van een rechtsoverweging (`<nr>` in een paragroup) komt voor haar eerste alinea ("3.1 Het middel …"), zodat
    je kunt citeren; een voetnoot begint met haar nummer ("[2] Vgl. …"), dat ook op de plek van de verwijzing staat."""
    noten = {e.get("id"): e.get("label") or str(i) for i, e in enumerate((x for x in el.iter() if _lokaal(x.tag) == "footnote"), 1)}

    def plat(e) -> str:
        delen = [e.text or ""]
        for c in e:
            n = _lokaal(c.tag)
            if n == "footnote-ref":
                delen.append(f"[{noten[c.get('linkend')]}]" if c.get("linkend") in noten else "")
            else:
                delen.append(plat(c) + (" " if n in ("nr", "para", "title") else ""))
            delen.append(c.tail or "")
        return "".join(delen)

    regels: list[str] = []
    nummer = ""

    def loop(e) -> None:
        nonlocal nummer
        n = _lokaal(e.tag)
        if n == "nr":
            nummer = re.sub(r"\s+", " ", plat(e)).strip()
        elif n in ("para", "title"):
            stukken = (re.sub(r"\s+", " ", s).strip() for s in plat(e).split(_REGEL))
            if t := "\n".join(s for s in stukken if s):
                regels.append(f"{nummer} {t}" if nummer else t)
                nummer = ""
        else:
            if n == "footnote":
                nummer = f"[{noten[e.get('id')]}]"
            for c in e:
                loop(c)

    loop(el)
    return "\n\n".join(regels) or _tekst(el)


def lijst_xml(xml: bytes) -> tuple[int | None, list[str]]:
    """Uit een zoek-feed: het totaal (uit de subtitle) en de ECLI's."""
    w = ET.fromstring(xml)
    totaal = None
    sub = w.find(f"{_ATOM}subtitle")
    if sub is not None and (m := re.search(r"(\d+)", sub.text or "")):
        totaal = int(m.group(1))
    return totaal, [e.findtext(f"{_ATOM}id").strip() for e in w.findall(f"{_ATOM}entry") if e.findtext(f"{_ATOM}id")]


@dataclass
class Gelezen:
    ecli: str
    instantie: str
    datum: date | None
    zaaknummer: str | None
    samenvatting: str | None
    tekst: str | None
    procedure: str | None
    rechtsgebied: str | None
    relaties: list[str] = field(default_factory=list)


def lees(xml: bytes) -> Gelezen | None:
    w = ET.fromstring(re.sub(rb"<\?linebreak\s*\?>", b"&#xE000;", xml))
    meta: dict[str, str] = {}
    relaties: list[str] = []
    samenvatting = tekst = None
    for el in w.iter():
        n = _lokaal(el.tag)
        if n in ("identifier", "creator", "date", "zaaknummer", "procedure", "subject") and n not in meta and (el.text or "").strip():
            meta[n] = el.text.strip()
        elif n == "relation":
            for k, v in el.attrib.items():
                if k.endswith("resourceIdentifier") and v.upper().startswith("ECLI:"):
                    relaties.append(v.upper())
        elif n == "inhoudsindicatie" and samenvatting is None:
            samenvatting = _tekst(el) or None
        elif n in ("uitspraak", "conclusie") and tekst is None:
            tekst = _alinea_tekst(el) or None
    ecli = meta.get("identifier", "").upper()
    if not ecli.startswith("ECLI:"):
        return None
    try:
        d = date.fromisoformat(meta.get("date", "")[:10])
    except ValueError:
        d = None
    return Gelezen(ecli, meta.get("creator", ""), d, meta.get("zaaknummer"), samenvatting, tekst,
                   meta.get("procedure"), meta.get("subject"), relaties)


def _kort(instantie: str, gerecht: str | None) -> str:
    return {"NL-HR": "HR", "NL-PHR": "PHR", "NL-RVS": "ABRvS", "NL-CRVB": "CRvB", "NL-CBB": "CBb"}.get(gerecht or "", instantie)


def citatie(g: Gelezen, gerecht: str | None) -> str:
    """Zoals men in Nederland citeert: 'HR 11 december 2026, ECLI:NL:HR:2026:2109'."""
    d = f" {g.datum.day} {_MAANDEN[g.datum.month - 1]} {g.datum.year}" if g.datum else ""
    return f"{_kort(g.instantie, gerecht)}{d}, {g.ecli}"


def bewaar(db: Session, g: Gelezen) -> Uitspraak:
    gerecht = gerechten.uit_ecli(g.ecli)
    u = db.scalar(select(Uitspraak).where(Uitspraak.bron_id == g.ecli)) or Uitspraak(bron_id=g.ecli, stelsel_code="NL")
    u.gerecht_code, u.citatie, u.datum, u.zaaknummer = gerecht, citatie(g, gerecht), g.datum, g.zaaknummer
    u.titel = ", ".join(x for x in (g.procedure, g.rechtsgebied) if x) or None
    u.samenvatting, u.tekst, u.taal, u.bron_url, u.opgehaald = g.samenvatting, g.tekst, "nl", WEB.format(ecli=g.ecli), now()
    db.add(u)
    db.flush()
    vw = dienst.verwijzingen_van("\n".join(x for x in (g.samenvatting, g.tekst) if x), "NL", eigen=g.ecli)
    gezien = {v.naar_citatie for v in vw}
    vw += [Verwijzing(soort="uitspraak", naar_citatie=dienst.normaliseer(r)) for r in g.relaties if r not in gezien and r != g.ecli]
    dienst.bewaar_verwijzingen(db, u, vw)
    dienst.koppel(db, u)
    return u


@dataclass
class Resultaat:
    totaal_bron: int | None = None
    bekeken: int = 0
    nieuw: int = 0
    overgeslagen: int = 0
    fouten: int = 0


def eclis(c, instantie: str = "HR", sinds: date | None = None, limiet: int | None = None) -> Iterator[tuple[int | None, str]]:
    """(totaal volgens de bron, ECLI), nieuwste eerst."""
    van, per = 0, 1000
    while True:
        params = {"creator": INSTANTIES[instantie], "max": per, "from": van, "return": "DOC", "sort": "DESC"}
        if sinds:
            params["modified"] = sinds.isoformat()
        r = c.get(ZOEKEN, params=params)
        r.raise_for_status()
        totaal, ids = lijst_xml(r.content)
        for e in ids:
            yield totaal, e
            van += 1
            if limiet and van >= limiet:
                return
        if len(ids) < per:
            return


def importeer(db: Session, instantie: str = "HR", sinds: date | None = None, limiet: int | None = None,
              opnieuw: bool = False, melding: Callable[[str], None] = print, c=None) -> Resultaat:
    if not gegevensbronnen.mag_importeren(ZOEKEN):
        raise RuntimeError("data.rechtspraak.nl staat niet als open bron in services/gegevensbronnen.py")
    gerechten.zorg(db)
    res = Resultaat()
    eigen = c is None
    c = c or http.client()
    try:
        bestaand = set(db.scalars(select(Uitspraak.bron_id).where(Uitspraak.stelsel_code == "NL")))
        for totaal, ecli in eclis(c, instantie, sinds, limiet):
            res.totaal_bron = totaal
            res.bekeken += 1
            if ecli in bestaand and not opnieuw:
                res.overgeslagen += 1
                continue
            try:
                r = c.get(INHOUD, params={"id": ecli})
                r.raise_for_status()
                g = lees(r.content)
                if g is None:
                    raise ValueError("geen ECLI in het document")
                bewaar(db, g)
                res.nieuw += 1
            except Exception as e:  # noqa: BLE001 — één kapotte uitspraak mag de rest niet tegenhouden
                db.rollback()
                res.fouten += 1
                melding(f"  {ecli}: {e}")
                continue
            db.commit()  # per uitspraak: elk verzoek duurt een seconde, en de site moet intussen kunnen schrijven
            if res.nieuw % 50 == 0:
                melding(f"  {res.bekeken} bekeken, {res.nieuw} nieuw")
        db.commit()
    finally:
        if eigen:
            c.close()
    return res

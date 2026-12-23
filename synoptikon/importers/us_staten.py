"""Amerikaanse staten met HTML per titel of hoofdstuk (#280): Texas, South Carolina, Indiana, Connecticut en Colorado.

Id = `<staat>:<deel>`; de opbouw per staat staat in `STATEN`:

* `TX:BC.2`: Business & Commerce Code, chapter 2 (één bestand per hoofdstuk op de bestandsdienst achter de site).
* `SC:36.2`: Title 36, chapter 2.
* `IN:26-1`: Title 26, article 1; het bestand is de hele titel, hier alleen het article.
* `CT:chap_742` of `CT:art_002` (Title 42a, UCC): de General Statutes worden om het jaar herzien; de sections uit het
  supplement van daarna vervangen die uit het hoofdstuk.
* `CO:4-2`: Title 4, article 2; ook hier is het bestand de hele titel.

Overgenomen wordt alleen de wettekst: per section het nummer, het opschrift en de alinea's. Vindplaatsen in het
staatsblad, annotaties, noten van de redactie en verwijzingen naar rechtspraak vallen weg; op die toelichting kan
auteursrecht rusten, op de wettekst zelf niet.

In de bestanden van Colorado ontbreken alle dubbele aanhalingstekens (ook rond gedefinieerde begrippen); dat is de bron.
"""
from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import date
from html.parser import HTMLParser

import httpx

from . import Artikel, Geparseerd
from .http import client

_BLOK = {"p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "table", "ul", "ol", "li", "hr", "pre", "center", "blockquote"}
_VET = re.compile(r"font-weight:\s*bold")


@dataclass
class Blok:
    """Eén alinea: de tekst, het vette begin (nummer en opschrift), en wat er over de opmaak bekend is."""

    tekst: str
    vet: str = ""
    midden: bool = False
    cursief: bool = False
    klas: str = ""
    id: str = ""


class _Lezer(HTMLParser):
    """Splitst een pagina in alinea's; twee keer `<br>` achter elkaar is ook een nieuwe alinea (South Carolina)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blokken: list[Blok] = []
        self._stil = 0
        self._nieuw({})

    def _nieuw(self, a: dict) -> None:
        self._stukken: list[tuple[str, bool, bool]] = []  # tekst, vet, cursief
        self._open: list[tuple[str, bool, bool]] = []  # tag, vet, cursief
        self._br = 0
        klas = a.get("class") or ""
        self._kop = dict(klas=klas, id=a.get("id") or "", midden="center" in klas or "text-align:center" in (a.get("style") or "").replace(" ", ""))
        self._alles_vet = bool(_VET.search(a.get("style") or ""))

    def _sluit(self, a: dict | None = None) -> None:
        tekst = _plat("".join(s for s, _, _ in self._stukken))
        if tekst:
            vet = []
            for s, v, _ in self._stukken:
                if s.strip() and not v:
                    break
                vet.append(s)
            cursief = all(c for s, _, c in self._stukken if s.strip())
            self.blokken.append(Blok(tekst, vet=_plat("".join(vet)), cursief=cursief, **self._kop))
        self._nieuw(a or {})

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style", "title", "noscript"):
            self._stil += 1
        elif tag in _BLOK:
            self._sluit(a)
        elif tag == "br":
            self._br += 1
            if self._br == 2:
                self._sluit()
            else:
                self._stukken.append((" ", False, False))
        else:
            vet = tag in ("b", "strong") or bool(_VET.search(a.get("style") or ""))
            if tag == "span" and a.get("class") == "catchln":  # Connecticut: nummer en opschrift, vet via de stylesheet
                self._kop["klas"], self._kop["id"], vet = "catchln", a.get("id") or "", True
            self._open.append((tag, vet, tag in ("i", "em")))

    def handle_endtag(self, tag):
        if tag in ("script", "style", "title", "noscript"):
            self._stil = max(0, self._stil - 1)
        elif tag in _BLOK:
            self._sluit()
        else:
            for n in range(len(self._open) - 1, -1, -1):
                if self._open[n][0] == tag:
                    del self._open[n:]
                    break

    def handle_data(self, data):
        if self._stil:
            return
        if data.strip():
            self._br = 0
        self._stukken.append((data, self._alles_vet or any(v for _, v, _ in self._open), any(c for _, _, c in self._open)))


def _plat(tekst: str) -> str:
    return re.sub(r"\s+", " ", tekst.replace("\xa0", " ").replace("\u200b", "")).strip()


def blokken(data: bytes) -> list[Blok]:
    try:
        tekst = data.decode("utf-8")
    except UnicodeDecodeError:
        tekst = data.decode("cp1252", "replace")  # Colorado: §-tekens en liggende streepjes uit Windows
    lezer = _Lezer()
    lezer.feed(tekst)
    lezer.close()
    lezer._sluit()
    return lezer.blokken


@dataclass
class _Bouw:
    """Verzamelt sections; `koppen` is het pad per niveau (subhoofdstuk, deel)."""

    artikelen: list[Artikel] = field(default_factory=list)
    koppen: dict[int, str] = field(default_factory=dict)
    _nr: str | None = None
    _opschrift: str | None = None
    _regels: list[str] = field(default_factory=list)
    _tekst: bool = False

    def kop(self, niveau: int, naam: str) -> None:
        self.sluit()
        self.koppen = {n: k for n, k in self.koppen.items() if n < niveau} | {niveau: _naam(naam)}

    def begin(self, nummer: str, opschrift: str, tekst: str) -> None:
        self.sluit()
        self._nr, self._opschrift, self._regels, self._tekst = nummer, opschrift.strip().rstrip(".") or None, [], True
        self.alinea(tekst)

    def alinea(self, tekst: str) -> None:
        if self._tekst and tekst.strip():
            self._regels.append(tekst.strip())

    def stop(self) -> None:
        """Na de wettekst: wat nog volgt tot de volgende section is geschiedenis of annotatie."""
        self._tekst = False

    def vergeet(self) -> None:
        self._nr, self._tekst = None, False

    def sluit(self) -> None:
        if self._nr:
            weg = not self._opschrift or re.search(r"\b(repealed|expired|reserved|transferred)\b", self._opschrift, re.I)
            tekst = "\n\n".join(self._regels) or (f"({weg[1].lower() if weg and self._opschrift else 'repealed'})" if weg else self._opschrift)
            pad = " › ".join(self.koppen[n] for n in sorted(self.koppen)) or None
            self.artikelen.append(Artikel(nummer=self._nr, tekst=tekst, opschrift=self._opschrift, pad=pad))
        self._nr, self._opschrift, self._regels, self._tekst = None, None, [], False


_KLEIN = {"and", "or", "of", "the", "in", "to", "for", "by", "on", "with", "a", "an", "from", "as", "at"}


def _naam(kop: str) -> str:
    """Koppen staan in hoofdletters: `SUBCHAPTER B. FORM, FORMATION AND…` → `Subchapter B. Form, Formation and…`."""
    if not kop.isupper():
        return kop
    def woord(m: re.Match) -> str:
        w = m.group(0)
        if re.fullmatch(r"[IVX]+|[A-Z]", w) and m.start() and kop[:m.start()].rstrip().upper().endswith(("PART", "CHAPTER", "ARTICLE", "SUBCHAPTER", "SUBPART")):
            return w
        return w.lower() if w.lower() in _KLEIN and m.start() else w.capitalize()
    return re.sub(r"[A-Z][A-Z'’]*", woord, kop)


# --- per staat ---------------------------------------------------------------------------------------------------------

_TX_SEC = re.compile(r"^Sec\.\s*([\dA-Z]+\.[\dA-Z]+)\.\s*(.*)$")
_TX_NA = re.compile(r"^(?:Acts \d{4}|(?:Added|Amended|Renumbered|Redesignated|Transferred|Reenacted|Repealed)\b.{0,60}\b(?:Acts|by:?|from)\b)")


def texas(bron: list[Blok], deel: str) -> list[Artikel]:
    b = _Bouw()
    for k in bron:
        if m := _TX_SEC.match(k.vet):
            b.begin(m[1], m[2], k.tekst[len(k.vet):])
        elif k.midden:
            if m := re.match(r"(SUBCHAPTER|PART|SUBPART) ", k.tekst):
                b.kop(("SUBCHAPTER", "PART", "SUBPART").index(m[1]), k.tekst)
        elif _TX_NA.match(k.tekst):
            b.stop()
        else:
            b.alinea(k.tekst)
    b.sluit()
    return b.artikelen


_SC_SEC = re.compile(r"^SECTIONS? (\d+-\d+-\d+[A-Z]?)\.$")
_SC_NA = re.compile(r"^(?:HISTORY:|Code Commissioner|Editor's Note|Effect of Amendment|CROSS REFERENCES|LIBRARY REFERENCES|RESEARCH REFERENCES|"
                    r"SOUTH CAROLINA REPORTER'?S'? COMMENTS|OFFICIAL COMMENT|REPORTER'?S'? COMMENTS?)", re.I)
_SC_KOP = re.compile(r"^(ARTICLE|PART|SUBPART) [\dA-Z]+$", re.I)


def south_carolina(bron: list[Blok], deel: str) -> list[Artikel]:
    b, open_kop = _Bouw(), None
    for k in bron:
        if m := _SC_SEC.match(k.vet):
            open_kop = None
            b.begin(m[1], k.tekst[len(k.vet):], "")
        elif m := _SC_KOP.match(k.tekst):
            open_kop = (("article", "part", "subpart").index(m[1].lower()), k.tekst)
            b.kop(*open_kop)
        elif open_kop:  # de naam staat in de alinea na `Part 2`
            b.kop(open_kop[0], f"{_naam(open_kop[1])}. {_naam(k.tekst)}")
            open_kop = None
        elif _SC_NA.match(k.tekst.replace("’", "'")):
            b.stop()
        else:
            b.alinea(k.tekst)
    b.sluit()
    return b.artikelen


_IN_SEC = re.compile(r"^IC (\d+(?:\.\d+)?(?:-\d+(?:\.\d+)?)+)\s*(.*)$")


_IN_NOOT = re.compile(r"^Note: This version of (?:section|chapter|article) effective (until )?(\d+)-(\d+)-(\d{4})")


def _geldt(noot: str, dag: date) -> bool:
    """`Note: This version of section effective until 1-1-2026.` De twee versies staan onder elkaar in het bestand."""
    m = _IN_NOOT.match(noot)
    if not m:
        return True
    grens = date(int(m[4]), int(m[2]), int(m[3]))
    return dag < grens if m[1] else dag >= grens


def indiana(bron: list[Blok], deel: str) -> list[Artikel]:
    b, binnen = _Bouw(), False
    for k in bron:
        if k.klas in ("title", "article", "chapter", "part", "section"):
            if k.klas == "article":
                binnen = k.id.split("_")[0] == deel
            if not binnen:
                continue
            m = _IN_SEC.match(k.tekst)
            if k.klas == "section" and m:
                b.begin(m[1], re.sub(r"^(?:Version [a-z] |Repealed$)", "", m[2]) or m[2], "")
            elif k.klas == "chapter":
                b.kop(0, m[2] if m else k.tekst)
            elif k.klas == "part":
                b.kop(1, k.tekst)
        elif binnen:
            if k.tekst.startswith("Note: This version of"):
                if not _geldt(k.tekst, date.today()):
                    b.vergeet()
            elif k.cursief or re.match(r"(?:Formerly|As added by|\[Pre-)", k.tekst):
                if not k.tekst.startswith("["):  # `[Pre-1998 Recodification Citation: …]` staat vóór de tekst
                    b.stop()
            else:
                b.alinea(re.sub(r"^Sec\. \d+(?:\.\d+)?\. ", "", k.tekst))
    b.sluit()
    return b.artikelen


_CT_SEC = re.compile(r"^Secs?\.\s*([\da-z]+-[\da-z.-]+?)\.\s*(.*)$")


def connecticut(bron: list[Blok], deel: str) -> list[Artikel]:
    b = _Bouw()
    for k in bron:
        if k.klas == "catchln":
            if m := _CT_SEC.match(k.vet):
                b.begin(m[1], m[2], k.tekst[len(k.vet):])
            else:  # `Secs. 42-1 to 42-9. Reserved`: geen wettekst
                b.sluit()
        elif k.klas in ("part-no", "subpart-no"):
            b.kop(int(k.klas == "subpart-no"), k.tekst.rstrip("*"))
        elif k.klas in ("part-name", "subpart-name"):
            niveau = int(k.klas == "subpart-name")
            b.kop(niveau, ". ".join(x for x in (b.koppen.get(niveau), _naam(k.tekst.rstrip("*"))) if x))
        elif k.klas.startswith(("source", "annotation", "history", "cross-ref", "nav", "toc", "front-note")):
            b.stop()
        else:
            b.alinea(k.tekst)
    b.sluit()
    return b.artikelen


_CO_SEC = re.compile(r"^(\d+(?:\.\d+)?-\d+(?:\.\d+)?-\d+(?:\.\d+)?)\.\s*(.*)$")
_CO_NA = re.compile(r"^(?:Source|Editor's note|Cross references?|Law reviews?|Annotator's note|ANNOTATION|OFFICIAL COMMENT|Official comments?|"
                    r"Colorado comments?|Am\. Jur|C\.J\.S)\b.*", re.I)


def colorado(bron: list[Blok], deel: str) -> list[Artikel]:
    b, binnen, open_kop, deelkop = _Bouw(), False, False, ""
    for k in bron:
        if m := _CO_SEC.match(k.vet):
            binnen, open_kop = m[1].startswith(deel + "-"), False
            if binnen:
                b.begin(m[1], m[2], k.tekst[len(k.vet):])
            else:
                b.sluit()
        elif re.fullmatch(r"ARTICLE \d+(?:\.\d+)?", k.tekst):
            b.sluit()
            b.koppen, open_kop = {}, False
        elif m := re.match(r"PART (\d+)\b\s*(.*)$", k.tekst):
            deelkop, open_kop = f"PART {m[1]}. {m[2]}".strip(), True
            b.kop(0, deelkop.rstrip("."))
        elif open_kop and k.tekst.isupper():  # de naam kan over meer regels lopen
            deelkop += f" {k.tekst}"
            b.kop(0, deelkop)
        elif not binnen:
            continue
        elif _CO_NA.match(k.vet or "-"):
            b.stop()
        else:
            b.alinea(k.tekst)
    b.sluit()
    return b.artikelen


# --- adressen ----------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Staat:
    naam: str
    id: re.Pattern
    lees: Callable[[list[Blok], str], list[Artikel]]
    urls: Callable[[str, int], str]
    jaarlijks: bool = False  # het jaar staat in het adres: dit jaar proberen, anders het vorige


STATEN: dict[str, Staat] = {
    "TX": Staat("Texas", re.compile(r"[A-Z]{2}\.\d+[A-Z]?"), texas,
                lambda d, j: f"https://tcss.legis.texas.gov/resources/{d.split('.')[0]}/htm/{d}.htm"),
    "SC": Staat("South Carolina", re.compile(r"\d+\.\d+"), south_carolina,
                lambda d, j: "https://www.scstatehouse.gov/code/t{:02d}c{:03d}.php".format(*map(int, d.split(".")))),
    "IN": Staat("Indiana", re.compile(r"\d+(?:\.\d+)?-\d+(?:\.\d+)?"), indiana,
                lambda d, j: f"https://iga.in.gov/ic/{j}/Title_{d.split('-')[0]}.html", jaarlijks=True),
    "CT": Staat("Connecticut", re.compile(r"(?:chap|art)_\d{3}[a-z]*"), connecticut,
                lambda d, j: f"https://www.cga.ct.gov/current/pub/{d}.htm"),
    "CO": Staat("Colorado", re.compile(r"\d+-\d+(?:\.\d+)?"), colorado,
                lambda d, j: f"https://olls.info/crs/crs{j}-title-{int(d.split('-')[0]):02d}.htm", jaarlijks=True),
}
_CT_SUPPLEMENT = "https://www.cga.ct.gov/{jaar}/sup/{deel}.htm"


def _splits(wet_id: str) -> tuple[Staat, str]:
    code, _, deel = wet_id.partition(":")
    staat = STATEN.get(code)
    if staat is None or not staat.id.fullmatch(deel):
        raise ValueError(f"ongeldig id {wet_id!r} (verwacht bijv. TX:BC.2, SC:36.2, IN:26-1, CT:chap_742 of CO:4-2)")
    return staat, deel


def _sleutel(nummer: str) -> list:
    return [(0, int(d)) if d.isdigit() else (1, d) for d in re.findall(r"\d+|[a-z]+", nummer)]


def met_supplement(hoofd: list[Artikel], supplement: list[Artikel]) -> list[Artikel]:
    """Connecticut: sections uit het supplement vervangen die uit de herziening; nieuwe komen op volgorde van nummer."""
    uit = list(hoofd)
    for a in supplement:
        i = next((n for n, h in enumerate(uit) if h.nummer == a.nummer), None)
        if i is not None:
            a.pad = a.pad or uit[i].pad
            uit[i] = a
            continue
        i = next((n for n, h in enumerate(uit) if _sleutel(h.nummer) > _sleutel(a.nummer)), len(uit))
        a.pad = a.pad or (uit[i - 1].pad if i else None)
        uit.insert(i, a)
    return uit


def _uniek(artikelen: list[Artikel]) -> list[Artikel]:
    """Van een section die door twee wetten los van elkaar is gewijzigd (Indiana, Texas) blijft de eerste versie staan."""
    gezien: dict[str, Artikel] = {}
    for a in artikelen:
        gezien.setdefault(a.nummer, a)
    return list(gezien.values())


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None, versie: str | None = None,
          supplement: bytes | None = None) -> Geparseerd:
    staat, deel = _splits(wet_id)
    artikelen = _uniek(staat.lees(blokken(data), deel))
    if supplement:
        artikelen = met_supplement(artikelen, _uniek(staat.lees(blokken(supplement), deel)))
        data = data + b"\n<!-- supplement -->\n" + supplement
    if not artikelen:
        raise RuntimeError(f"{staat.naam} {deel}: geen sections gevonden")
    vandaag = date.today()
    return Geparseerd(wet_id=wet_id, titel=titel or f"{staat.naam} {deel}", versie=versie or vandaag.isoformat(),
                      bron_url=bron_url or staat.urls(deel, vandaag.year), artikelen=artikelen, ruw=data, ruw_extensie="html")


def _haal(c: httpx.Client, urls: Iterator[str]) -> httpx.Response:
    """Het eerste adres dat bestaat; alleen een 404 gaat door naar het volgende."""
    for url in urls:
        r = c.get(url, follow_redirects=True)
        if r.status_code != 404:
            break
    r.raise_for_status()
    if r.status_code != 200:  # Colorado gaf eerder een 202 met een controlepagina: geen wettekst
        raise RuntimeError(f"{r.url} gaf HTTP {r.status_code} in plaats van de tekst")
    return r


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    staat, deel = _splits(wet_id)
    jaar = date.today().year
    with client(timeout=180.0) as c:
        r = _haal(c, (staat.urls(deel, j) for j in ((jaar, jaar - 1, jaar - 2) if staat.jaarlijks else (jaar,))))
        versie = m[1] + "-01-01" if staat.jaarlijks and (m := re.search(r"(?:/|crs)(\d{4})(?:/|-)", str(r.url))) else None
        supplement = None
        if staat.naam == "Connecticut" and (m := re.search(rb'href\s*=\s*"/(\d{4})/sup/', r.content)):
            s = c.get(_CT_SUPPLEMENT.format(jaar=m[1].decode(), deel=deel), follow_redirects=True)
            if s.status_code != 404:  # zonder wijzigingen heeft het hoofdstuk geen supplement
                s.raise_for_status()
                supplement = s.content
            versie = f"{m[1].decode()}-01-01"
    return parse(r.content, wet_id, str(r.url), titel, versie, supplement)

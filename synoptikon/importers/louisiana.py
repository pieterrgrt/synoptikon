"""US-LA: Louisiana Civil Code en Code of Civil Procedure van legis.la.gov.

De site heeft geen robots.txt (18-12-2026). Haar disclaimer noemt de tekst een
informatieve publieke dienst zonder garantie, maar geeft geen afzonderlijke
hergebruiklicentie. De disclaimer staat op `Legis/Disclaimer.aspx`.

`Laws_Toc.aspx?folder=67&level=Parent` bevat de 2517 artikelen van de Civil Code;
folder 68 bevat er 1260 voor de Code of Civil Procedure. Iedere inhoudsopgave
verwijst naar compacte afdruk-HTML (`LawPrint.aspx?d=<documentid>`). De gewone
`Law.aspx`-pagina heeft dezelfde tekst, maar veel ASP.NET-ballast. De bestaande
HTTP-client houdt daarom één pauze tussen alle verzoeken aan de host.

Een afdrukpagina bevat alleen de koppen die op dat punt veranderen. De parser
houdt BOOK/TITLE/CHAPTER/SECTION/SUBSECTION daarom over de pagina's heen bij.
Gecentreerde vervolgregels horen bij de voorgaande kop ("BOOK I." + "OF
PERSONS"). De laatste alinea "Acts …" is de wetsgeschiedenis en geen artikeltekst.
De ruwe TOC en afdrukpagina's blijven samen in een zip bewaard. Rijen die in
de TOC als `Repealed` zijn gemarkeerd, slaan we over: die hebben geen actuele
artikeltekst.
"""
from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass
from datetime import date
from html.parser import HTMLParser

from . import Artikel, Geparseerd
from .http import client

FOLDERS = {"CC": 67, "CCP": 68}
TITELS = {"CC": "Louisiana Civil Code", "CCP": "Louisiana Code of Civil Procedure"}
TOC = "https://legis.la.gov/Legis/Laws_Toc.aspx?folder={folder}&level=Parent"
PRINT = "https://legis.la.gov/Legis/LawPrint.aspx?d={document_id}"

_TOC_ARTIKEL = re.compile(
    r'<a\b[^>]*href="Law\.aspx\?d=(\d+)"[^>]*>(CCP?)\s+(\d+(?:\.\d+)*)</a>',
    re.I,
)
_ARTIKEL = re.compile(r"^Art\.\s+(\d+(?:\.\d+)*)\.\s*(.*)$", re.I)
_HISTORIE = re.compile(r"^Acts\s+\d{4}\b", re.I)
_KOPPEN = (
    (re.compile(r"^PRELIMINARY\s+TITLE\b", re.I), 0),
    (re.compile(r"^BOOK\b", re.I), 0),
    (re.compile(r"^TITLE\b", re.I), 1),
    (re.compile(r"^CHAPTER\b", re.I), 2),
    (re.compile(r"^PART\b", re.I), 2),
    (re.compile(r"^SECTION\b", re.I), 3),
    (re.compile(r"^SUBPART\b", re.I), 3),
    (re.compile(r"^SUBSECTION\b", re.I), 4),
)


@dataclass(frozen=True)
class Sectie:
    nummer: str
    document_id: str


def _html(data: bytes | str) -> str:
    return data.decode("utf-8", "replace") if isinstance(data, bytes) else str(data)


def parse_toc(data: bytes | str, wet_id: str) -> list[Sectie]:
    """Artikelen in de volgorde van de officiële inhoudsopgave."""
    wet_id = wet_id.upper()
    if wet_id not in FOLDERS:
        raise ValueError(f"Onbekende Louisiana-code {wet_id!r}; verwacht CC of CCP")
    uit: list[Sectie] = []
    gezien: set[str] = set()
    for rij in re.findall(r"<tr\b[^>]*>.*?</tr>", _html(data), flags=re.I | re.S):
        # Ook ingetrokken artikelen blijven in de inhoudsopgave staan. Hun
        # LawPrint-pagina heeft geen actuele artikeltekst en hoort niet in de import.
        if re.search(r">\s*Repealed(?:\s|<)", rij, re.I):
            continue
        for document_id, soort, nummer in _TOC_ARTIKEL.findall(rij):
            if soort.upper() == wet_id and nummer not in gezien:
                uit.append(Sectie(nummer, document_id))
                gezien.add(nummer)
    return uit


class _Afdruk(HTMLParser):
    """Leest uitsluitend de alinea's in `span#LabelDocument` van LawPrint."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.alineas: list[tuple[str, str]] = []
        self._document = 0
        self._align = ""
        self._delen: list[str] | None = None

    def handle_starttag(self, tag: str, attrs) -> None:
        a = dict(attrs)
        if tag == "span" and a.get("id") == "LabelDocument":
            self._document = 1
            return
        if not self._document:
            return
        if tag == "span":
            self._document += 1
        elif tag == "p":
            self._align = (a.get("align") or "").lower()
            self._delen = []
        elif tag == "br" and self._delen is not None:
            self._delen.append(" ")

    def handle_startendtag(self, tag: str, attrs) -> None:
        if tag == "br" and self._delen is not None:
            self._delen.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag == "p" and self._delen is not None:
            tekst = re.sub(r"\s+", " ", "".join(self._delen)).strip()
            if tekst:
                self.alineas.append((tekst, self._align))
            self._delen = None
        elif tag == "span" and self._document:
            self._document -= 1

    def handle_data(self, data: str) -> None:
        if self._delen is not None:
            self._delen.append(data)


def _kop_rang(tekst: str) -> int | None:
    return next((rang for patroon, rang in _KOPPEN if patroon.match(tekst)), None)


class _Code:
    """Parserstatus over de opeenvolgende afdrukpagina's van één code."""

    def __init__(self) -> None:
        self.artikelen: list[Artikel] = []
        self._stapel: list[tuple[int, str]] = []
        self._laatste_kop = False
        self._nummer: str | None = None
        self._opschrift: str | None = None
        self._pad: str | None = None
        self._regels: list[str] = []

    def _pad_nu(self) -> str | None:
        return " › ".join(tekst for _, tekst in self._stapel) or None

    def _beëindig(self) -> None:
        if self._nummer is None:
            return
        regels = list(self._regels)
        while regels and _HISTORIE.match(regels[-1]):
            regels.pop()
        self.artikelen.append(Artikel(
            nummer=self._nummer,
            opschrift=self._opschrift,
            tekst="\n\n".join(regels),
            pad=self._pad,
        ))
        self._nummer = self._opschrift = self._pad = None
        self._regels = []

    def _kop(self, tekst: str) -> None:
        self._beëindig()
        # "TITLE I. NATURAL …" is één html-alinea, maar bestaat net als
        # "BOOK I." + "OF …" uit een nummer en een titel.
        tekst = re.sub(
            r"^((?:BOOK|TITLE|CHAPTER|PART|SECTION|SUBPART|SUBSECTION)\s+(?:[IVXLCDM]+|\d+)\.)\s+",
            r"\1 · ",
            tekst,
            flags=re.I,
        )
        vervolg = self._laatste_kop and self._stapel
        rang = _kop_rang(tekst)
        if rang is None and vervolg:
            vorige_rang, vorige = self._stapel[-1]
            self._stapel[-1] = (vorige_rang, f"{vorige} · {tekst}")
        else:
            if rang is None:
                rang = self._stapel[-1][0] if vervolg else 0
            while self._stapel and self._stapel[-1][0] >= rang:
                self._stapel.pop()
            self._stapel.append((rang, tekst))
        self._laatste_kop = True

    def voeg_toe(self, data: bytes | str, verwacht: str | None = None) -> None:
        p = _Afdruk()
        p.feed(_html(data))
        p.close()
        voor = len(self.artikelen)
        for tekst, align in p.alineas:
            artikel = _ARTIKEL.match(tekst)
            if artikel:
                self._beëindig()
                self._nummer = artikel.group(1)
                self._opschrift = artikel.group(2).strip() or None
                self._pad = self._pad_nu()
                self._laatste_kop = False
            elif align == "center":
                self._kop(tekst)
            elif self._nummer is not None:
                self._regels.append(tekst)
                self._laatste_kop = False
        self._beëindig()
        if len(self.artikelen) == voor:
            raise ValueError("Geen artikel in de Louisiana-afdpagina")
        if verwacht is not None and self.artikelen[voor].nummer != verwacht:
            raise ValueError(f"Louisiana gaf artikel {self.artikelen[voor].nummer} in plaats van {verwacht}")


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None,
          versie: str | None = None) -> Geparseerd:
    """Parse een door `haal_op` gemaakte bron-zip, of één LawPrint-pagina."""
    wet_id = wet_id.upper()
    p = _Code()
    extensie = "html"
    if zipfile.is_zipfile(io.BytesIO(data)):
        extensie = "zip"
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            secties = parse_toc(z.read("toc.html"), wet_id)
            for sectie in secties:
                p.voeg_toe(z.read(f"artikelen/{sectie.document_id}.html"), sectie.nummer)
    else:
        p.voeg_toe(data)
    url = bron_url or TOC.format(folder=FOLDERS[wet_id])
    return Geparseerd(
        wet_id=wet_id,
        titel=titel or TITELS[wet_id],
        versie=versie or date.today().isoformat(),
        bron_url=url,
        artikelen=p.artikelen,
        ruw=data,
        ruw_extensie=extensie,
        stijl="Art",
    )


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    """Haal één complete code op; ieder ontbrekend artikel is een fout, geen stil gat."""
    wet_id = wet_id.upper()
    url = TOC.format(folder=FOLDERS[wet_id])
    ruw = io.BytesIO()
    with client(timeout=60.0) as c:
        r = c.get(url)
        r.raise_for_status()
        toc = r.content
        secties = parse_toc(toc, wet_id)
        if not secties:
            raise ValueError(f"Geen artikelen in de Louisiana-inhoudsopgave voor {wet_id}")
        p = _Code()
        with zipfile.ZipFile(ruw, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("toc.html", toc)
            for sectie in secties:
                artikel_url = PRINT.format(document_id=sectie.document_id)
                r = c.get(artikel_url)
                r.raise_for_status()
                z.writestr(f"artikelen/{sectie.document_id}.html", r.content)
                p.voeg_toe(r.content, sectie.nummer)
    if len(p.artikelen) != len(secties):
        raise ValueError(f"Louisiana {wet_id}: {len(p.artikelen)} van {len(secties)} artikelen gelezen")
    return Geparseerd(
        wet_id=wet_id,
        titel=titel or TITELS[wet_id],
        versie=date.today().isoformat(),
        bron_url=url,
        artikelen=p.artikelen,
        ruw=ruw.getvalue(),
        ruw_extensie="zip",
        stijl="Art",
    )

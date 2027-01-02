"""Amerikaanse staten met één bestand per titel of hoofdstuk (#280): Texas, South Carolina, Indiana, Connecticut, Colorado,
Minnesota, South Dakota, Vermont, Utah, North Dakota, Iowa, Wyoming, Virginia, West Virginia, Missouri, Maryland,
Washington, Hawaii, Kansas, Kentucky, Montana en het District of Columbia.

Id = `<staat>:<deel>`; de opbouw per staat staat in `STATEN`:

* `TX:BC.2`: Business & Commerce Code, chapter 2 (één bestand per hoofdstuk op de bestandsdienst achter de site).
* `SC:36.2` of `SC:36.2A`: Title 36, chapter 2 of 2A.
* `IN:26-1`: Title 26, article 1; het bestand is de hele titel, hier alleen het article.
* `CT:chap_742` of `CT:art_002` (Title 42a, UCC): de General Statutes worden om het jaar herzien; de sections uit het
  supplement van daarna (jaar uit de titellijst) vervangen die uit het hoofdstuk.
* `CO:4-2`: Title 4, article 2; ook hier is het bestand de hele titel.
* `MN:325F` of `MN:336.2`: chapter 325F, of van chapter 336 (UCC) alleen article 2; het bestand is het hele hoofdstuk.
* `SD:57A-2`: Title 57A, chapter 2.
* `VT:09A.002`: Title 9A, article 2 (`VT:12.023`: Title 12, chapter 23).
* `UT:70A-2`: Title 70A, chapter 2; XML, waarvan de naam op de pagina van het hoofdstuk staat.
* `ND:41-02`: chapter 41-02; pdf met tekstlaag.
* `IA:554.2` of `IA:714H`: chapter 554 (UCC), alleen article 2, of heel chapter 714H; rtf per hoofdstuk.
* `WY:34.1-2`: Title 34.1, article 2 (`WY:17-16`: Title 17, chapter 16); de pdf is de hele title.
* `MO:400.2` of `MO:407`: chapter 400 (UCC), alleen article 2, of heel chapter 407; de pagina is het hele hoofdstuk.
* `DC:28:2` of `DC:28-39`: Title 28, article 2 van de UCC, of chapter 39; XML per section uit de laatste publicatie.
* `VA:8.2`: Title 8.2; `VA:59.1/17`: Title 59.1, chapter 17.
* `MD:gcl.2` of `MD:gca.1-3`: van Commercial Law title 2, of van Corporations and Associations titles 1 tot en met 3; pdf.
* `HI:490:2` of `HI:414`: chapter 490 (UCC), alleen article 2, of heel chapter 414; HTML per section.
* `KS:84-2` of `KS:17-60/74`: chapter 84, article 2, of chapter 17, articles 60 tot en met 74; HTML per section.
* `KY:355.2`, `KY:271B` of `KY:367.110-300`: chapter 355 (UCC), article 2, heel chapter 271B, of van chapter 367 de sections
  .110 tot en met .300; een zip met de lijst en een pdf per section.
* `WA:62A.2` of `WA:23B`: chapter 62A.2, of heel title 23B; HTML per section uit de bestandsdienst van de wetgever.
* `WV:46-2`: chapter 46, article 2; `WV:31D`: heel chapter 31D; pdf met tekstlaag.
* `MT:30-2` of `MT:30-14.1`: Title 30, chapter 2, of van chapter 14 alleen part 1; één pagina per section, dus een verzoek
  per artikel. In het opgeslagen bestand staan ze achter elkaar, zonder menu's.

Overgenomen wordt alleen de wettekst: per section het nummer, het opschrift en de alinea's. Vindplaatsen in het
staatsblad, annotaties, noten van de redactie en verwijzingen naar rechtspraak vallen weg; op die toelichting kan
auteursrecht rusten, op de wettekst zelf niet.

Staan er twee versies van een section in de bron, dan telt de versie die vandaag geldt (Indiana, Colorado, Vermont, Utah, Virginia); zijn het twee
wetten die los van elkaar dezelfde section wijzigden, dan staan beide versies in het artikel (Texas, Indiana).
"""
from __future__ import annotations

import html
import io
import re
import xml.etree.ElementTree as ET
import zipfile
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from datetime import date, datetime
from html.parser import HTMLParser
from itertools import groupby, takewhile
from urllib.parse import unquote

import httpx
from pypdf import PdfReader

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
            vet = tag in ("b", "strong") or a.get("class") == "catchline" or bool(_VET.search(a.get("style") or ""))
            if tag == "span" and a.get("class") in ("bold", "stat_number", "stat_caption"):  # Missouri en Kansas, ook via de stylesheet
                vet = True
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
    return re.sub(r"\s+", " ", tekst.replace("\xa0", " ").replace("\u200b", "").replace("\xad", "")).strip()


def blokken(data: bytes) -> list[Blok]:
    if data[1:2] == b"\0":  # South Dakota: UTF-16 zonder BOM
        data = data.decode("utf-16-le", "replace").encode()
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
    _noot: str = ""

    def noot(self, tekst: str) -> None:
        """Een regel die bij de volgende section hoort, zoals `Text of section as amended by …`."""
        self._noot = f"[{tekst.rstrip('.')}]"

    def kop(self, niveau: int, naam: str) -> None:
        self.sluit()
        self.koppen = {n: k for n, k in self.koppen.items() if n < niveau} | {niveau: _naam(naam)}

    def begin(self, nummer: str, opschrift: str, tekst: str) -> None:
        self.sluit()
        self._nr, self._opschrift, self._regels, self._tekst = nummer, opschrift.strip().rstrip(".") or None, [], True
        self.alinea(self._noot)
        self._noot = ""
        self.alinea(tekst)

    def alinea(self, tekst: str) -> None:
        if self._tekst and tekst.strip():
            self._regels.append(tekst.strip())

    def naschrift(self, tekst: str) -> None:
        """Een noot na de geschiedenis die toch bij de wettekst hoort, zoals wanneer een wijziging ingaat."""
        if self._nr:
            self._regels.append(f"[{tekst}]")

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
        return w.lower() if w.lower() in _KLEIN and re.search(r"[^.:\s]\s*$", kop[:m.start()]) else w.capitalize()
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
            elif re.match(r"Text of section\b", k.tekst):  # twee wetten wijzigden dezelfde section: beide versies staan er
                b.sluit()
                b.noot(k.tekst)
            elif k.tekst.startswith("Text of "):
                b.alinea(f"[{k.tekst.rstrip('.')}]")
            elif not k.vet:  # een modelformulier in de wettekst; de kop van het wetboek is vet
                b.alinea(k.tekst)
        elif _TX_NA.match(k.tekst):
            b.stop()
        else:
            b.alinea(k.tekst)
    b.sluit()
    return b.artikelen


_SC_NR = r"\d+-\d+[A-Z]?-\d+[A-Z]?(?:\.\d+)?"
_SC_SEC = re.compile(rf"^SECTIONS? ({_SC_NR})\.$")
_SC_PLAT = re.compile(rf"^SECTION ({_SC_NR})\.\s+(\S.*)$")  # dezelfde kop, maar niet vet: heel Title 36 ch. 2A en 4A, en losse sections elders
_SC_REEKS = re.compile(rf"^SECTIONS {_SC_NR} (?:to|through|and|,)")  # `SECTIONS 56-5-120 to 56-5-140. Reserved.`
_SC_NA = re.compile(r"^(?:HISTORY:|Code Commissioner|Editor's Note|Effect of Amendment|CROSS REFERENCES|LIBRARY REFERENCES|RESEARCH REFERENCES|"
                    r"SOUTH CAROLINA REPORTER'?S'? COMMENTS|OFFICIAL COMMENT|REPORTER'?S'? COMMENTS?)", re.I)
_SC_KOP = re.compile(r"^(ARTICLE|PART|SUBPART) [\dA-Z]+$", re.I)


def south_carolina(bron: list[Blok], deel: str) -> list[Artikel]:
    b, open_kop = _Bouw(), None
    eigen = deel.replace(".", "-") + "-"
    for k in bron:
        if m := _SC_SEC.match(k.vet):
            open_kop = None
            b.begin(m[1], k.tekst[len(k.vet):], "")
        elif (m := _SC_PLAT.match(k.tekst)) and m[1].startswith(eigen):
            open_kop = None
            b.begin(m[1], m[2], "")
        elif _SC_REEKS.match(k.tekst):
            open_kop = None
            b.sluit()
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


_MAANDEN = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
_GELDT = re.compile(r"\beffective (until )?(?:(\d+)-(\d+)-(\d{4})|(" + "|".join(_MAANDEN) + r") (\d+), (\d{4}))", re.I)


def _geldt(noot: str, dag: date) -> bool:
    """Of de versie bij deze noot op `dag` geldt: `effective until 1-1-2026` (Indiana), `effective January 1, 2027` (Colorado).

    Beide staten zetten de oude en de komende versie onder elkaar in het bestand."""
    m = _GELDT.search(noot)
    if not m:
        return True
    grens = date(int(m[4]), int(m[2]), int(m[3])) if m[2] else date(int(m[7]), _MAANDEN.index(m[5].lower()) + 1, int(m[6]))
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
                noot = k.tekst.partition(" See also ")[0].removeprefix("Note: ")
                if not _geldt(noot, date.today()):
                    b.vergeet()
                elif not _GELDT.search(noot):  # door twee wetten los van elkaar gewijzigd: beide versies blijven staan
                    b.alinea(f"[{noot.rstrip('.')}]")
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


_CO_NOOT = re.compile(r"\s*\[Editor's note:\s*([^\]]*)\]\s*")
_CO_LID = re.compile(r"subsections? ((?:\([\dA-Za-z.]+\))+)", re.I)
_CO_LABELS = re.compile(r"((?:\([\dA-Za-z.]+\)\s*)+)")


def _diepte(label: str) -> int:
    """Colorado nummert (1) › (a) › (I) › (A)."""
    return 1 if label[0].isdigit() else 2 if label[0].islower() else 3 if re.fullmatch(r"[IVXL]+(?:\.\d+)?", label) else 4


class _Leden:
    """Haalt de noten van de redactie uit de alinea's van Colorado en laat leden weg die nu niet gelden."""

    def __init__(self, dag: date) -> None:
        self.dag, self.weg = dag, 0  # `weg`: diepte van het lid dat niet geldt; alles daaronder hoort erbij

    def alinea(self, tekst: str) -> str | None:
        """De tekst zonder noten; leeg als de alinea bij een niet geldend lid hoort, None als de hele section niet geldt."""
        labels = re.findall(r"[\dA-Za-z.]+", m[1]) if (m := _CO_LABELS.match(_CO_NOOT.sub(" ", tekst).strip())) else []
        if self.weg and labels and _diepte(labels[0]) <= self.weg:
            self.weg = 0
        for noot in _CO_NOOT.findall(tekst):
            if _geldt(noot, self.dag):
                continue
            if "introductory portion" in noot.lower():  # alleen de aanhef; de onderdelen eronder horen bij beide versies
                return ""
            if lid := _CO_LID.search(noot):
                self.weg = self.weg or lid[1].count("(")
            elif re.search(r"\bthis section\b", noot, re.I):
                return None
        return "" if self.weg else _CO_NOOT.sub(self._noot, tekst).strip()

    @staticmethod
    def _noot(m: re.Match) -> str:
        """Alleen de noot waarop gekozen is, valt weg. Een versie zonder vaste datum (`effective ninety days following
        certification`) of een noot over de toepasselijkheid houdt die noot: anders staat er een lid zonder uitleg."""
        return " " if _GELDT.search(m[1]) else m[0]


def colorado(bron: list[Blok], deel: str) -> list[Artikel]:
    b, binnen, open_kop, deelkop = _Bouw(), False, False, ""
    leden = _Leden(date.today())
    for k in bron:
        if m := _CO_SEC.match(k.vet):
            binnen, open_kop = m[1].startswith(deel + "-"), False
            if binnen:
                leden.weg = 0
                noten = "".join(n[0] for n in _CO_NOOT.finditer(m[2]))  # een noot kan in het vette opschrift staan
                rest = leden.alinea(noten + k.tekst[len(k.vet):])
                b.begin(m[1], _CO_NOOT.sub(" ", m[2]), rest or "")
                if rest is None:
                    b.vergeet()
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
        elif (tekst := leden.alinea(k.tekst)) is None:
            b.vergeet()
        else:
            b.alinea(tekst)
    b.sluit()
    return b.artikelen


_MN_SEC = re.compile(r"^(\d+[A-Z]?\.[\dA-Z-]+)\s+(.*)$")
_MN_KOP = re.compile(r"^(?:Revised )?(ARTICLE|PART|SUBPART) ([\dA-Z]+)\.?\s*(.*)$", re.I)
_MN_LID = re.compile(r"^(Subd(?:ivision|\.) \w+\.)\s*(.*)$")


def minnesota(bron: list[Blok], deel: str) -> list[Artikel]:
    b, lid, begonnen = _Bouw(), "", False
    begin = f"{deel}-" if "." in deel else f"{deel}."
    for k in bron:
        if k.klas == "shn" and (m := _MN_SEC.match(k.tekst)):
            lid, begonnen = "", True
            if m[1].startswith(begin):
                b.begin(m[1], m[2], "")
            else:
                b.sluit()
        elif k.klas == "fgh":  # een kop kan boven het volgende article staan: ook buiten `deel` bijhouden
            for kop in re.split(r" (?=(?:Part|PART|Subpart|SUBPART) \d+\.? [A-Z])", k.tekst):  # `Article 2 SALES Part 1 SHORT TITLE` staat in één kop
                if m := _MN_KOP.match(kop):
                    b.kop(("ARTICLE", "PART", "SUBPART").index(m[1].upper()), f"{m[1].capitalize()} {m[2]}. {_naam(m[3])}".strip())
                else:
                    b.kop(0, kop)
        elif not begonnen and k.klas != "sr":  # een regel uit de inhoudsopgave: de koppen daarboven gelden niet voor de tekst
            b.koppen = {}
        elif k.klas in ("sr", "see_note") or k.tekst == "§":  # vervallen nummers, de verwijzing naar een noot, de link bij een lid
            continue
        elif k.klas == "subd_no" and (m := _MN_LID.match(k.tekst)):
            lid = m[1]
            if m[2]:
                b.alinea(f"{m[1]} {m[2]}")
                lid = ""
        elif k.tekst == "History:":
            b.stop()
        elif k.tekst.startswith("NOTE:"):  # de tekst kan een wijziging bevatten die nog niet geldt: dan hoort de noot erbij
            if re.search(r"\b(?:effective|expire[sd]?|expiration)\b", k.tekst):
                b.naschrift(k.tekst)
        else:
            b.alinea(f"{lid} {k.tekst}")
            lid = ""
    b.sluit()
    return b.artikelen


_SD_SEC = re.compile(r"^(\d+[A-Z]?-\d+[A-Z]?-\d+[A-Z]?(?:\.\d+)?)\s?\.\s+(.*)$")
_SD_REEKS = re.compile(r"^\d+[A-Z]?-\d+[A-Z]?-[\d.A-Z]+(?:,| to | and )")
_SD_INHOUD = re.compile(r"^(\d+[A-Z]?-\d+[A-Z]?-[\d.A-Z]+) ")
_SD_KOP = re.compile(r"^(ARTICLE|PART|SUBPART) [\dA-Z]+\. ")


def south_dakota(bron: list[Blok], deel: str) -> list[Artikel]:
    """Vooraan staat de inhoudsopgave, met nummers zonder punt; alleen daar staan de koppen van de delen."""
    b, paden, koppen, begonnen = _Bouw(), {}, {}, False
    for k in bron:
        if m := _SD_SEC.match(k.tekst):
            begonnen = True
            b.sluit()
            b.koppen = paden.get(m[1], {})
            b.begin(m[1], m[2], "")
        elif not begonnen:
            if m := _SD_KOP.match(k.tekst):
                niveau = ("ARTICLE", "PART", "SUBPART").index(m[1])
                koppen = {n: v for n, v in koppen.items() if n < niveau} | {niveau: _naam(k.tekst).rstrip(".")}
            elif m := _SD_INHOUD.match(k.tekst):
                paden[m[1]] = koppen
        elif _SD_REEKS.match(k.tekst) and re.search(r"\. (?:Repealed|Reserved|Transferred|Superseded)\b", k.tekst):
            b.sluit()  # `15-2-9 to 15-2-12. Repealed by …`: geen wettekst
        elif k.tekst.startswith("Source:"):
            b.stop()
        else:
            b.alinea(k.tekst)
    b.sluit()
    return b.artikelen


_VT_SEC = re.compile(r"^§ ([\dA-Za-z.—-]+?)\. (.*)$")
_VT_NA = re.compile(r"\s*\((?:Added|Amended|Repealed|Redesignated|Recodified|\d{4}, No\. |\d{4} \(Adj\. Sess\.\))(?:[^()]|\([^()]*\))*\)$")
_VT_NOOT = re.compile(r"\s*\[((?:Repealed )?Effective[^\]]*)\]", re.I)


def vermont(bron: list[Blok], deel: str) -> list[Artikel]:
    b = _Bouw()
    for k in bron:
        if m := _VT_SEC.match(k.vet):
            noot = _VT_NOOT.search(m[2])
            b.begin(m[1].replace("—", "-"), _VT_NOOT.sub("", m[2]), k.tekst[len(k.vet):])
            if noot and not _geldt(re.sub("repealed effective", "effective until", noot[1], flags=re.I), date.today()):
                b.vergeet()
            elif noot and not _GELDT.search(noot[1]):
                b.alinea(noot[0].strip())
        elif k.vet.startswith("§§") or k.klas == "header":  # een reeks vervallen nummers; `Noteworthy` onder de wettekst
            b.sluit()
        elif re.match(r"Subchapter \w+:", k.vet):
            b.kop(0, k.tekst)
        else:
            b.alinea(_VT_NA.sub("", k.tekst))
    b.sluit()
    return b.artikelen


_UT_WEG = {"histories", "catchline", "effdate", "enddate"}


def _ut_geldt(e: ET.Element, dag: date) -> bool:
    """`effdate`: geldt vanaf die dag; `enddate`: tot die dag. De oude en de komende versie staan achter elkaar."""
    def d(tag: str) -> date | None:
        m = re.search(r"(\d+)/(\d+)/(\d{4})", e.findtext(tag) or "")
        return date(int(m[3]), int(m[1]), int(m[2])) if m else None
    van, tot = d("effdate"), d("enddate")
    return not (van and dag < van or tot and dag >= tot)


def utah(data: bytes, deel: str) -> list[Artikel]:
    b, dag = _Bouw(), date.today()

    def lees(e: ET.Element) -> None:
        """Eén alinea per lid; het teken van het lid (`(a)`) staat alleen in het attribuut `number`."""
        stuk = [f"{m[0]} " if e.tag == "subsection" and (m := re.search(r"\([^()]+\)$", e.get("number") or "")) else "", e.text or ""]

        def klaar() -> None:
            if re.search(r"\w", tekst := _plat("".join(stuk))):  # in 70A-9a-613 staat een los haakje tussen de witregels
                b.alinea(tekst)
            stuk.clear()
        for k in e:
            if k.tag in ("subsection", "format"):  # `format`: een modelformulier, met `eol` tussen de regels
                klaar()
                if _ut_geldt(k, dag):
                    lees(k)
            elif k.tag == "eol":
                klaar()
            elif k.tag not in _UT_WEG:
                stuk.append("".join(k.itertext()) or " ")
            stuk.append(k.tail or "")
        klaar()

    def loop(e: ET.Element, niveau: int) -> None:
        for k in e:
            opschrift = _plat("".join(k.find("catchline").itertext())) if k.find("catchline") is not None else ""
            if k.tag == "section":
                b.sluit()
                b.koppen = {n: v for n, v in b.koppen.items() if n < niveau}
                if _ut_geldt(k, dag):
                    b.begin(k.get("number") or "", opschrift, "")
                    lees(k)
                    b.sluit()
            elif k.tag in ("part", "subpart"):
                b.kop(niveau, f"{k.tag.capitalize()} {(k.get('number') or '').rpartition('-')[2]}. {opschrift}")
                loop(k, niveau + 1)

    loop(ET.fromstring(data), 0)
    return b.artikelen


_ND_SEC = re.compile(r"^(\d+(?:\.\d+)?-\d+(?:\.\d+)?-\d+(?:\.\d+)?)\.\s+(.*)$")
_ND_LID = re.compile(r"\d{1,3}\.|([a-z])\1{0,3}\.|\((?:\d{1,3}|[a-z]{1,4})\)")  # `aa.` volgt op `z.`; `fee.` is geen teken
_ND_LID_VAST = re.compile(r"([a-z])\1{2,3}\. ")  # `iiii.` staat soms vast aan de tekst


@dataclass
class _Regel:
    """Eén regel uit een pdf: waar hij begint, of dat begin vet is, en het teken van een lid als dat er los voor staat."""

    x: float
    vet: bool
    tekst: str
    lid: bool


def _pdf_regels(data: bytes, leeg: bool = False) -> list[_Regel]:
    """`leeg`: ook de lege regels, waar die tussen de alinea's staan (Wyoming)."""
    uit: list[_Regel] = []
    for pagina in PdfReader(io.BytesIO(data)).pages:
        stukken: list[tuple[float, float, bool, str]] = []

        def bezoek(tekst, cm, tm, font, _maat) -> None:
            if tekst.strip() or stukken and tekst and (leeg and tekst != "\n" or "\n" not in tekst):  # ook een losse spatie
                stukken.append((round(cm[5] + tm[5]), cm[4] + tm[4], "Bold" in str((font or {}).get("/BaseFont", "")), tekst))
        pagina.extract_text(visitor_text=bezoek)
        for _, groep in groupby(stukken, key=lambda k: k[0]):
            rij = list(groep)
            tekst = _plat("".join(k[3] for k in rij))
            if not re.fullmatch(r"Page No\. ?\d+", tekst):
                uit.append(_Regel(rij[0][1], rij[0][2], tekst,
                                  len(rij) > 1 and bool(_ND_LID.fullmatch(rij[0][3].strip())) or bool(_ND_LID_VAST.match(tekst))))
    return uit


def _nd_url(deel: str) -> str:
    """`4.1-01` → `t04-1c01.pdf`, `10-19.1` → `t10c19-1.pdf`: de punt wordt een streepje, het gehele deel van de title krijgt twee cijfers."""
    title, hoofdstuk = deel.split("-", 1)
    hele, _, rest = title.partition(".")
    return f"https://ndlegis.gov/cencode/t{hele:0>2}{'-' + rest if rest else ''}c{hoofdstuk.replace('.', '-')}.pdf"


def north_dakota(data: bytes, deel: str) -> list[Artikel]:
    """Een vette regel is een opschrift; een lid heeft zijn teken los voor de tekst staan; een alinea zonder teken springt in
    en loopt aan de kantlijn door."""
    b, alinea, kop, vorige = _Bouw(), [], "", None  # `vorige`: de eerste regel van de lopende alinea
    regels = _pdf_regels(data)
    kantlijn = min((r.x for r in regels), default=0)

    def klaar() -> None:
        nonlocal kop
        b.alinea(" ".join(alinea))
        alinea.clear()
        if kop:
            b.begin(*_ND_SEC.match(kop).groups(), "")
            kop = ""

    for r in regels:
        if r.vet and (m := _ND_SEC.match(r.tekst)) and m[1].startswith(deel + "-"):
            klaar()
            kop = r.tekst
        elif r.vet and kop:
            kop += f" {r.tekst}"
        elif kop or b._nr:  # daarvoor staat alleen de titel van het hoofdstuk
            nieuw = r.lid or r.x > kantlijn + 10 and not (vorige and (
                vorige.lid and r.x > vorige.x + 10  # de tekst van een lid
                or not vorige.lid and vorige.x > kantlijn + 30 and abs(r.x - vorige.x) < 3))  # slottekst onder een opsomming
            if kop or nieuw:
                klaar()
                vorige = r
            alinea.append(r.tekst)
    klaar()
    b.sluit()
    return b.artikelen


_WY_SEC = re.compile(r"^(\d+(?:\.\d+)?-\d+(?:\.[A-Z\d]+)?-\d+[A-Z]?)\. (.*)$")
_WY_KOP = re.compile(r"(?:REVISED )?(?:ARTICLE|(PART|Subarticle|[A-Z]\.)|(SUBPART)) ")


def _koppel(tekst: str) -> str:
    """`health-care-` aan het eind van een regel hoort vast aan de volgende; `pre- and postnatal` niet."""
    return re.sub(r"(?<=\w)- (?!(?:and|or|to)\b(?!-))(?=\w)", "-", tekst)


def wyoming(data: bytes, deel: str) -> list[Artikel]:
    """De pdf is een hele title. Een vette regel is een opschrift, een kop staat gecentreerd, en een alinea springt in of
    volgt op een lege regel."""
    b, alinea, kop, koptekst = _Bouw(), [], "", []  # `kop`: het opschrift; `koptekst`: ARTICLE of PART met de regels eronder

    def klaar() -> None:
        nonlocal kop
        if koptekst:
            tekst = re.sub(r"^(?:REVISED )?(\w+)(?: -)? ([\dA-Z.]+?)\.?(?: -)? ", r"\1 \2. ", _plat(" ".join(koptekst))).rstrip(".")
            m = _WY_KOP.match(tekst)
            b.kop(2 if m[2] else 1 if m[1] else 0, tekst if tekst.isupper() else re.sub(r"^[A-Z]+", lambda w: w[0].capitalize(), tekst))
            koptekst.clear()
        if kop:
            m = _WY_SEC.match(_koppel(kop))
            kop = ""
            if m[1].startswith(deel + "-"):
                b.begin(m[1], m[2], "")
            else:
                b.sluit()
        b.alinea(_koppel(" ".join(alinea)))
        alinea.clear()

    for r in _pdf_regels(data, leeg=True):
        midden = r.x > 80 and abs(r.x + len(r.tekst) * 3.6 - 306) < 8  # Courier: elke letter is 7,2 breed
        if not r.tekst:
            klaar()
        elif r.vet and _WY_SEC.match(r.tekst):
            klaar()
            kop = r.tekst
        elif r.vet and kop:
            kop += f" {r.tekst}"
        elif midden and r.tekst.startswith("CHAPTER "):
            klaar()
            b.sluit()
            b.koppen.clear()
        elif midden and _WY_KOP.match(r.tekst + " "):
            klaar()
            koptekst.append(r.tekst)
        elif koptekst and (midden or r.tekst.isupper()):  # een lange kop begint aan de kantlijn
            koptekst.append(r.tekst)
        else:
            if r.x > 80 or kop or koptekst:
                klaar()
            alinea.append(r.tekst)
    klaar()
    b.sluit()
    return b.artikelen


_RTF = re.compile(rb"\\([a-z]+)(-?\d+)? ?|\\'([0-9a-f]{2})|\\([^a-z])|([{}])|[\r\n]+|([^\\{}\r\n]+)", re.I)
_RTF_WEG = {"fonttbl", "colortbl", "stylesheet", "info", "fldinst", "listtable", "listoverridetable", "header", "footer", "pict"}


@dataclass
class _Rtf:
    """Eén alinea uit een rtf; `vet` is het vette begin. Een vaste spatie blijft staan: daaraan begint een lid."""

    tekst: str
    vet: str
    midden: bool
    marge: int  # `li`: een formulier of tabel springt in
    noot: bool  # geschiedenis (eerste regel springt in) of een verwijzing in kleine letters


def _rtf(data: bytes) -> list[_Rtf]:
    uit: list[_Rtf] = []
    stukken: list[tuple[bool, str]] = []
    leeg = {"weg": False, "b": False, "qc": False, "li": 0, "fi": 0, "fs": 0}
    stapel, nu, sla_over = [], dict(leeg), False
    for m in _RTF.finditer(data):
        woord, getal, hexa, teken, haak, tekst = m.groups()
        erbij = ""
        if haak == b"{":
            stapel.append(dict(nu))
        elif haak and stapel:
            nu = stapel.pop()
        elif woord:
            w, g = woord.decode(), int(getal) if getal else None
            if w in _RTF_WEG:
                nu["weg"] = True
            elif w == "pard":
                nu.update(qc=False, li=0, fi=0)
            elif w in ("b", "qc"):
                nu[w] = g != 0
            elif w == "plain":
                nu["b"] = False
            elif w in ("li", "fi", "fs"):
                nu[w] = g or 0
            elif w == "par" and not nu["weg"]:
                vet = "".join(t for v, t in takewhile(lambda s: s[0] or not s[1].strip(), stukken))
                uit.append(_Rtf("".join(t for _, t in stukken), vet, nu["qc"], nu["li"], nu["fi"] > 0 or 0 < nu["fs"] < 16))
                stukken = []
            elif w in ("tab", "line"):
                erbij = " "
            elif w == "u" and g is not None:
                erbij, sla_over = chr(g % 65536), True  # daarna staat het teken voor lezers zonder Unicode
        elif hexa:
            erbij = "" if sla_over else bytes([int(hexa, 16)]).decode("cp1252", "replace")
            sla_over = False
        elif teken == b"*":
            nu["weg"] = True
        elif teken:
            erbij = {b"~": "\xa0", b"_": "-", b"\\": "\\", b"{": "{", b"}": "}"}.get(teken, "")
        elif tekst:
            erbij = tekst.decode("cp1252", "replace")
        if erbij and not nu["weg"]:
            stukken.append((nu["b"], erbij))
    return uit


_IA_SEC = re.compile(r"^(\d+[A-Z]?\.\d+[A-Z]?)\s+(.*)$", re.S)


def iowa(data: bytes, deel: str) -> list[Artikel]:
    """Een lid begint met een vaste spatie. Een verwijzing naar een wet staat in de rtf als eigen alinea midden in de zin:
    wat geen vaste spatie heeft, loopt door, behalve de regels van een formulier."""
    hoofdstuk, _, art = deel.partition(".")
    eigen = re.compile(re.escape(hoofdstuk) + r"\." + (rf"{art}\d{{3}}" if art else r"\d+") + "[A-Z]?")
    b, alinea, kop, in_tekst = _Bouw(), "", "", False

    def klaar() -> None:
        nonlocal alinea, kop
        if kop:
            m = re.match(r"(SUBCHAPTER|ARTICLE|PART|SUBPART) (\w+)\s*(.*)$", _plat(kop))
            b.kop({"PART": 1, "SUBPART": 2}.get(m[1], 0), f"{m[1]} {m[2]}. {m[3]}".rstrip(". "))
            kop = ""
        b.alinea(re.sub(r"\$ (?=\d)", "$", re.sub(r"(?<=[\w”)])(?=Section \d)", " ", _plat(alinea))))  # kolommen van een tabel
        alinea = ""

    for k in _rtf(data):
        if not k.tekst.strip():
            continue
        if re.match(r"\d+[A-Z]?\.\d+[A-Z]? (?:through|and) \d", k.vet):  # een reeks vervallen of gereserveerde nummers
            klaar()
            b.sluit()
            in_tekst = False
        elif k.vet and (m := _IA_SEC.match(k.vet.strip())) and not k.midden:
            klaar()
            in_tekst = bool(eigen.fullmatch(m[1]))
            if in_tekst:
                b.begin(m[1], _plat(m[2]), "")
                alinea = k.tekst[len(k.vet):]  # `Repealed by …`
            else:
                b.sluit()
        elif k.midden and not k.marge and not k.noot:
            in_tekst = False
            if re.match(r"(?:SUBCHAPTER|ARTICLE|PART|SUBPART) \w", k.tekst.strip()):
                klaar()
                kop = k.tekst
            elif kop:
                kop += f" {k.tekst}"
        elif k.noot:
            klaar()
            in_tekst = False
        elif in_tekst:
            los = k.tekst.startswith("\xa0") or k.marge and re.match(r"[^\sa-z\d]", k.tekst)
            if los:
                klaar()
            elif re.search(r"[\w,;:”’)]$", alinea) and re.match(r"[\w“($]", k.tekst):  # een afgebroken regel in een tabel
                alinea += " "
            alinea += k.tekst
    klaar()
    b.sluit()
    return b.artikelen


_VA_SEC = re.compile(r"^§ (\d[\dA-Z.:]*-\d+(?:\.\d+)*(?::\d+)?)\. (.*)$")
_VA_NOOT = re.compile(r"^\(((?:Effective|Expires|Contingent)[^)]*)\) ", re.I)
_VA_NA = re.compile(r"^(?:Code 1919, §|Code 1950\b|\d{4}(?:, [^,;]*Sess\.[^,;]*)?, cc?\. )")


def virginia(bron: list[Blok], deel: str) -> list[Artikel]:
    """Onder elke section staat als laatste alinea de geschiedenis (`1964, c. 219; 2024, c. 652.`)."""
    b = _Bouw()
    for k in bron:
        if m := _VA_SEC.match(k.vet):
            noot = n[1] if (n := _VA_NOOT.match(m[2])) else ""
            geldt = re.sub("^expires", "effective until", noot, flags=re.I)
            b.begin(m[1], _VA_NOOT.sub("", m[2]), k.tekst[len(k.vet):])
            if not _geldt(geldt, date.today()):
                b.vergeet()
            elif noot and not _GELDT.search(geldt):
                b.alinea(f"[{noot}]")
        elif not b._tekst and (m := re.match(r"(Part|Article) [\d.]+\. ", k.tekst)):
            b.kop(int(m[1] == "Article"), k.tekst.rstrip("."))
        elif _VA_NA.match(k.tekst):
            b.stop()
        else:
            b.alinea(k.tekst)
            if k.tekst.startswith("Repealed by Acts"):
                b.stop()
    b.sluit()
    return b.artikelen


_WV_SEC = re.compile(r"^§\s?(\d+[A-Z]?-\d+[A-Z]?-\d+[a-z]*)\.\s*(.*)$")
_WV_KOP = re.compile(r"(Part|Subpart) [\dA-Z]+\b", re.I)
_WV_LID = re.compile(r"\([\dA-Za-z]{1,5}\)")


def _wv_paginas(data: bytes) -> Iterator[list[tuple[float, bool, str]]]:
    """Per pagina de regels van de wettekst: hoogte, of hij vet is, en de tekst.

    De tekens staan als UTF-16 in het bestand. `extract_text` van pypdf bouwt daar per pagina drie keer een tabel van
    65.536 tekens voor op (ruim een seconde per pagina); rechtstreeks lezen kost bijna niets."""
    for pagina in PdfReader(io.BytesIO(data)).pages:
        fonts = {n: f.get_object() for n, f in pagina["/Resources"]["/Font"].items()}
        if any(b"<0000> <FFFF> <0000>" not in f["/ToUnicode"].get_object().get_data() for f in fonts.values()):
            raise RuntimeError("West Virginia: de tekens in de pdf staan niet meer als UTF-16")
        regels, vet, maat, y = [], False, 0.0, 0.0
        for waarden, teken in pagina.get_contents().operations:
            if teken == b"Tf":
                vet, maat = "Bold" in fonts[waarden[0]]["/BaseFont"], float(waarden[1])
            elif teken == b"Td":
                y = float(waarden[1])
            elif teken in (b"Tj", b"TJ") and 10 < maat < 20:  # niet de kop- en voetregel, het titelblad en het watermerk
                rauw = b"".join(w.original_bytes for w in (waarden[0] if teken == b"TJ" else waarden) if hasattr(w, "original_bytes"))
                if (tekst := rauw.decode("utf-16-be")).strip():
                    regels.append((y, vet, tekst))
        yield regels


def west_virginia(data: bytes, deel: str) -> list[Artikel]:
    """Elke section begint op een nieuwe pagina; opschriften zijn vet en tussen alinea's zit een lege regel. Loopt een section
    door op de volgende pagina, dan is de eerste regel daar een nieuwe alinea als de vorige pagina met een punt of een
    ander leesteken eindigt."""
    b, alinea, soort, koppen, article, boven = _Bouw(), [], "", [], None, False

    def klaar() -> None:
        nonlocal article
        tekst = _plat(re.sub(r"(?<=\w)-\n(?!(?:and|or|to)\b)", "-", "\n".join(alinea)))  # `letter-` + `of-credit`
        alinea.clear()
        m = _WV_SEC.match(re.sub("[–—‑]", "-", tekst[:25]) + tekst[25:])
        if m and m[1].startswith(deel + "-") and (soort == "kop" or boven):  # een enkel opschrift is niet vet
            if "-" not in deel and (nieuw := m[1].split("-")[1]) != article:  # het bestand is een heel hoofdstuk
                article = nieuw
                b.kop(0, f"Article {article}")
            for niveau, naam in koppen:
                b.kop(niveau, naam)
            koppen.clear()
            b.begin(m[1], m[2], "")
        elif soort == "kop" and (m := _WV_KOP.match(tekst)):  # staat boven de section, ook boven de eerste van een article
            koppen.append((1 + (m[1].lower() == "subpart"), _naam(tekst.upper()).rstrip(".")))
        elif tekst:
            b.alinea(tekst)

    for stukken in _wv_paginas(data):
        vorige = None
        for y, groep in groupby(stukken, key=lambda k: k[0]):
            rij = list(groep)
            tekst, nu = _plat("".join(k[2] for k in rij)), "kop" if all(k[1] for k in rij) else "tekst"
            if vorige is None:
                af = r"[;:—]$|; (?:and|or)$" if tekst[0].islower() else r"[.;:?!)\"”—]$|[;,] (?:and|or)$"
                nieuw = nu != soort or nu == "kop" or not alinea or bool(re.search(af, alinea[-1])) or bool(_WV_LID.match(tekst))
            else:
                nieuw = nu != soort or vorige - y > 20
            if nu == soort == "kop" and alinea and _WV_KOP.match(alinea[0]) and not (_WV_KOP.match(tekst) or tekst.startswith("§")):
                nieuw = False  # de naam van een deel loopt door op de volgende regel
            if nieuw:
                klaar()
                boven = vorige is None or bool(koppen)  # bovenaan de pagina of onder de kop van een deel
            soort, vorige = nu, y
            alinea.append(tekst)
    klaar()
    b.sluit()
    return b.artikelen


_MO_SEC = re.compile(r"^\**(\d+[A-Z]?\.[\dA-Z-]+)\. ?(.*?)[ —]*$")


def missouri(bron: list[Blok], deel: str) -> list[Artikel]:
    """Na elke section staat de geschiedenis onder een streepjeslijn, en dan een regel met de datum waarop deze tekst inging."""
    b, voor = _Bouw(), re.compile(re.escape(deel) + (r"-" if "." in deel else r"\."))
    for k in bron:
        if (m := _MO_SEC.match(k.vet)) and k.tekst.startswith(k.vet):
            b.begin(m[1], m[2], k.tekst[len(k.vet):])
            if not voor.match(m[1]):
                b.vergeet()
        elif m := re.match(r"-{9,} [\dA-Z.-]+ (\d+)/(\d+)/(\d{4})", k.tekst):
            if date(int(m[3]), int(m[1]), int(m[2])) > date.today():
                b.vergeet()
            b.sluit()
        elif re.fullmatch(r"-{5,}", k.tekst):
            b.stop()
        elif re.match(r"\*.*unconstitutional|\*?(Contingent expiration|Expires \d)", k.tekst) and not b._tekst:  # noten over de geldigheid
            b.naschrift(re.sub(r", see \d{4} annotation below", "", k.tekst.lstrip("*")).rstrip("."))
        else:
            b.alinea(k.tekst)
    b.sluit()
    return b.artikelen


_MT_SEC = re.compile(r"^(\d+-\d+[A-Z]?-\d+[A-Z]?)\s?\.?\s*(.*)$")


def montana(bron: list[Blok], deel: str) -> list[Artikel]:
    """Eén pagina per section, achter elkaar gezet door `_montana`; elke pagina herhaalt de kop van haar deel."""
    b = _Bouw()
    for k in bron:
        if k.klas == "section-part-title":
            b.sluit()
            b.kop(0, k.tekst)
        elif k.klas.startswith("section-") or k.tekst.startswith("Montana Code Annotated"):
            b.sluit()
        elif not b._nr and (m := _MT_SEC.match(k.vet)):
            if not re.match(r"(?:through|and) \d", m[2]):  # `27-2-220 through 27-2-230 reserved`: geen wettekst
                b.begin(m[1], m[2], "" if re.match(r"(?:Repealed|Renumbered)\b", m[2]) else k.tekst[len(k.vet):])  # daarna alleen de wet die dat deed
        elif k.vet.startswith("History:") or k.tekst.startswith("History:"):
            b.stop()
        else:
            b.alinea(k.tekst)
    b.sluit()
    return b.artikelen


_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_ME_SEC = re.compile(r"^§\s*(\d+(?:-\d+)?(?:-[A-Z]+)?)\.\s*(.*)$")
_ME_HERKOMST = re.compile(r"\s*\[[^\[\]]*\((?:NEW|AMD|RPR|RP|AFF|COR|REV|RAL|RNU|REEN|TEXT|NFF|SAF)\)[^\[\]]*\]$")


def _me_alineas(data: bytes) -> list[Blok]:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        boom = ET.fromstring(z.read("word/document.xml"))
    uit = []
    for p in boom.iter(_W + "p"):
        jc = p.find(f"{_W}pPr/{_W}jc")
        if tekst := _plat("".join(t.text or "" for t in p.iter(_W + "t"))):
            uit.append(Blok(tekst, midden=jc is not None and jc.get(_W + "val") == "center"))
    return uit


def maine(data: bytes, deel: str) -> list[Artikel]:
    """Word-bestand per hoofdstuk. Koppen staan gecentreerd, nummer en naam in twee alinea's; na `SECTION HISTORY` volgt
    alleen geschiedenis en achter elk lid staat tussen haken de wet waar het vandaan komt. Onderaan staat de vermelding
    die de staat eist (`me_vermelding`)."""
    b, kop = _Bouw(), ""
    for k in _me_alineas(data):
        if k.tekst.startswith("The State of Maine claims a copyright"):
            break
        if k.midden:
            if k.tekst == "(REPEALED)":
                if not kop:
                    b.alinea("(repealed)")
            elif m := re.match(r"(?:(ARTICLE|CHAPTER)|(PART|SUBCHAPTER)|SUBPART) \S+$", k.tekst):
                b.sluit()
                kop, niveau = ("" if m[1] else k.tekst), 0 if m[2] else 1
            elif kop:
                b.kop(niveau, re.sub(r"(?<=\d)(St|Nd|Rd|Th)\b", lambda m: m[1].lower(), _naam(f"{kop}. {k.tekst}")))
                kop = ""
            else:  # titel van een modelformulier binnen een section, of de naam van het hoofdstuk (dan is er nog geen section)
                b.alinea(k.tekst)
        elif m := _ME_SEC.match(k.tekst):
            b.begin(m[1], m[2], "")
        elif k.tekst == "SECTION HISTORY":
            b.stop()
        else:
            tekst = k.tekst
            while (kort := _ME_HERKOMST.sub("", tekst)) != tekst:
                tekst = kort
            if re.fullmatch(r"\(?\w{1,4}\)?\.?", tekst) and tekst != k.tekst:  # alleen nog het lidnummer: ingetrokken
                tekst += " (repealed)"
            b.alinea(re.sub(r"^(\(\w+\))\. ", r"\1 ", tekst))
    b.sluit()
    return b.artikelen


def me_vermelding(data: bytes) -> tuple[str, str]:
    """(de vermelding die de staat bij hergebruik eist, letterlijk; de datum tot wanneer de tekst is bijgewerkt)."""
    regels = [k.tekst for k in _me_alineas(data)]
    v = next((r for r in regels if r.startswith("All copyrights and other rights to statutory text are reserved by the State of Maine")), "")
    v = v.replace(" . ", ". ")
    m = re.search(r"current through ([A-Z][a-z]+ \d{1,2}, \d{4})", v)
    if not m:  # zonder deze vermelding mag de tekst niet getoond worden
        raise RuntimeError("Maine: de verplichte vermelding staat niet in het bestand")
    return v, datetime.strptime(m[1], "%B %d, %Y").date().isoformat()


_DC_REPO = "github.com/DCCouncil/law-xml-codified"  # `law-xml` zelf is de code zoals die in 2016 was, zonder de wijzigingen
_DC = "https://raw.githubusercontent.com/DCCouncil/law-xml-codified/{sha}/us/dc/council/code/titles/{title}/index.xml"
_DC_PUBLICATIE = re.compile(rb"([0-9a-f]{40}) refs/heads/publication/(\d{4}-\d\d-\d\d)(?:\.(\d{4}-\d\d-\d\d)(?:-(\d+))?)?\n")
_DC_NS = "{https://code.dccouncil.us/schemas/dc-library}"
_DC_NOOT = "{https://code.dccouncil.us/schemas/codify}annotation"
_DC_INCLUDE = "{http://www.w3.org/2001/XInclude}include"


def dc_publicatie(refs: bytes) -> tuple[str, str]:
    """Commit en datum van de laatste publicatie; elke publicatie is een eigen tak `publication/<basis>.<datum>` (een nieuwe basis heeft
    nog geen tweede datum)."""
    takken = [(m[3] or m[2], int(m[4] or 0), m[2], m[1]) for m in _DC_PUBLICATIE.finditer(refs)]
    if not takken:
        raise RuntimeError(f"{_DC_REPO} heeft geen publicaties")
    datum, _, _, sha = max(takken)
    return sha.decode(), datum.decode()


def dc_bundel(index: bytes, deel: str, haal: Callable[[str], bytes]) -> bytes:
    """Het artikel of hoofdstuk uit de index van de title, met elke section op de plaats van haar `xi:include`."""
    title, soort, nummer = re.fullmatch(r"(\d+)([:-])(\w+)", deel).groups()
    prefix = "Article" if soort == ":" else "Chapter"
    stuk = next((c for c in ET.fromstring(index).iter(_DC_NS + "container")
                 if (c.findtext(_DC_NS + "prefix"), c.findtext(_DC_NS + "num")) == (prefix, nummer)), None)
    if stuk is None:
        raise RuntimeError(f"D.C. Code title {title}: {prefix} {nummer} staat niet in de index")
    for ouder in list(stuk.iter(_DC_NS + "container")):
        for n, k in enumerate(list(ouder)):
            if k.tag == _DC_INCLUDE:
                ouder[n] = ET.fromstring(haal(k.get("href") or ""))
    return ET.tostring(stuk, encoding="utf-8")


def district_of_columbia(data: bytes, deel: str) -> list[Artikel]:
    b = _Bouw()

    def tekst(e: ET.Element) -> str:
        return _plat("".join(e.itertext()))

    def lees(e: ET.Element) -> None:
        kop: list[str] = []  # nummer en opschrift van een lid staan voor zijn eerste tekst
        for k in e:
            tag = k.tag.removeprefix(_DC_NS)
            if tag in ("num", "heading") and e.tag == _DC_NS + "para":
                kop.append(tekst(k))
            elif tag in ("text", "aftertext"):
                # `*NOTE: …*` staat boven een section uit een noodwet, die na negentig dagen vervalt
                b.alinea(re.sub(r"^\*NOTE: (.*)\*$", r"[\1]", " ".join([*kop, tekst(k)])))
                kop = []
            elif tag in ("para", "include"):
                if kop:
                    b.alinea(" ".join(kop))
                    kop = []
                lees(k)
        b.alinea(" ".join(kop))

    def loop(e: ET.Element, niveau: int) -> None:
        for k in e:
            if k.tag == _DC_NS + "container":
                prefix, nummer, naam = (_plat(k.findtext(_DC_NS + t) or "") for t in ("prefix", "num", "heading"))
                b.kop(niveau, f"{prefix} {nummer}. {naam}".rstrip(". "))
                loop(k, niveau + 1)
                b.sluit()
                b.koppen.pop(niveau, None)
            elif k.tag == _DC_NS + "section":
                b.begin(k.findtext(_DC_NS + "num") or "", _plat(k.findtext(_DC_NS + "heading") or ""), "")
                for noot in k.iter(_DC_NOOT):  # een nieuwe section of wijziging die nog niet is ingevoerd staat wel in de code
                    if noot.get("type") == "Applicability":
                        b.alinea(f"[{tekst(noot)}]")
                lees(k)
                b.sluit()

    loop(ET.fromstring(data), 0)
    return b.artikelen


_MD_SEC = re.compile(r"^§([\dA-Z]+(?:–[\dA-Z]+)?–\d+(?:\.\d+)?)\.(?: (.+))?$")
_MD_VANAF = re.compile(r"(?:TAKES EFFECT|EFFECTIVE) ([A-Z]+ \d+, \d{4})")


def _md_regels(data: bytes) -> Iterator[tuple[float, str] | None]:
    """Per regel waar de eerste letter staat en de tekst; None is een lege regel. Een nieuwe pagina telt niet als lege regel."""
    for pagina in PdfReader(io.BytesIO(data)).pages:
        stukken: list[tuple[float, float, str]] = []
        pagina.extract_text(visitor_text=lambda t, cm, tm, _f, _m: stukken.append((round(cm[5] + tm[5]), cm[4] + tm[4], t)) if t.strip("\n") else None)
        begonnen = False
        for y, groep in groupby(stukken, key=lambda k: k[0]):
            rij = list(groep)
            if y < 50:  # het paginanummer
                continue
            tekst = re.sub(r"(?<=\w)–(?=\w)", "-", _plat("".join(k[2] for k in rij)))  # `common–law`, `§ 8–101`
            if tekst:
                begonnen = True
                yield next(x for _, x, s in rij if s.strip()), tekst
            elif begonnen:
                yield None


def maryland(data: bytes, deel: str) -> list[Artikel]:
    """De pdf is een heel article, zonder opschriften. Een alinea springt in of volgt op een lege regel. Achter het nummer kan
    staan vanaf wanneer een versie geldt; van elk nummer telt de laatste die is ingegaan."""
    eerste, _, laatste = deel.split(".")[1].partition("-")
    titles = [str(n) for n in range(int(eerste), int(laatste) + 1)] if laatste else [eerste]
    versies: dict[str, tuple[date, str]] = {}
    alineas: list[str] = []
    nummer, stand, boven, leeg = "", "", False, True  # `boven`: nog in de regels over de geldigheid

    def klaar() -> None:
        if nummer:
            m = _MD_VANAF.search(stand)
            vanaf = datetime.strptime(m[1].title(), "%B %d, %Y").date() if m else date.max if "NOT IN EFFECT" in stand else date.min
            if vanaf <= date.today() and vanaf >= versies.get(nummer, (date.min,))[0]:
                versies[nummer] = vanaf, "\n\n".join(_koppel(re.sub(r"(?<=\w)– (?=\w)", "- ", a)) for a in alineas)
        alineas.clear()

    for r in _md_regels(data):
        if r is None:
            leeg = True
            continue
        x, tekst = r
        if m := _MD_SEC.match(tekst.replace("-", "–")):
            klaar()
            nummer, stand, boven = m[1].replace("–", "-"), m[2] or "", bool(m[2])
            if nummer.split("-")[0] not in titles:
                nummer = ""
                if versies:  # de titles staan op volgorde
                    break
        elif boven and (re.match(r"\*\*|//", tekst) or len(re.findall(r"\*\*|//", stand)) % 2):
            stand += f" {tekst}"
        elif nummer:
            boven = False
            if leeg or x > 80 or not alineas:
                alineas.append(tekst)
            else:
                alineas[-1] += f" {tekst}"
        leeg = False
    klaar()
    return [Artikel(nummer=n, tekst=t or "(repealed)", pad=f"Title {n.split('-')[0]}" if laatste else None) for n, (_, t) in versies.items()]


_WA = "https://lawfilesext.leg.wa.gov/law/RCW/"
_WA_VELD = re.compile(r"<!-- field: (\w+) -->(.*?)<!-- field: -->", re.S)


def _rijen(pagina: str) -> str:
    """Een rij van een tabel is één alinea."""
    return re.sub(r"<tr.*?</tr>", lambda m: f"<p>{re.sub('</?(?:div|p|t[drh])[^>]*>', ' ', m[0])}</p>", pagina, flags=re.S)


def wa_bundel(deel: str, haal: Callable[[str], bytes]) -> bytes:
    """Alle bestanden van een hoofdstuk, of van elk hoofdstuk van een title, op volgorde van de map. De namen in de map zijn
    met spaties uitgelijnd (`RCW  62A.  2 -105.htm`); zonder spaties zijn ze te herkennen."""
    def lijst(pad: str) -> list[tuple[str, str]]:
        hrefs = re.findall(r'href="([^"]+)"', haal(pad).decode("utf-8", "replace"), re.I)
        return [(re.sub(r"\s", "", unquote(h.rstrip("/").rpartition("/")[2])), h) for h in hrefs]

    title, _, hoofdstuk = deel.partition(".")
    mappen = [h for n, h in lijst(_WA) if n == f"RCW{title}TITLE"]
    mappen = [h for m in mappen for n, h in lijst(m) if re.fullmatch(rf"RCW{title}\.{hoofdstuk or '[0-9A-Z]+'}CHAPTER", n)]
    paginas = [haal(h) for m in mappen for n, h in lijst(m) if n.lower().endswith(".htm")]
    if not paginas:
        raise RuntimeError(f"RCW {deel} staat niet in de map")
    return b"\n".join(paginas)


def washington(data: bytes, deel: str) -> list[Artikel]:
    b = _Bouw()
    for pagina in data.decode("utf-8", "replace").replace("\ufeff", "").split("<body>")[1:]:
        pagina = _rijen(pagina)
        veld = {n: blokken(t.encode()) for n, t in _WA_VELD.findall(pagina)}
        regels = {n: " ".join(k.tekst for k in v) for n, v in veld.items()}
        if m := re.fullmatch(r"RCW ([\dA-Z.-]+)", regels.get("Citations", "")):
            b.begin(m[1], regels.get("CaptionsTitles", ""), "")
            for k in veld.get("Text", []):
                b.alinea(k.tekst)
            b.sluit()
        elif m := re.fullmatch(r"Chapter ([\dA-Z.]+) RCW", regels.get("Citations", "")):
            if "." not in deel:
                b.kop(0, f"Chapter {m[1]}. {_naam(regels['CaptionsTitles'])}")
        elif not veld and (kop := [k.tekst for k in blokken(pagina.partition(">")[2].encode())]):  # `PART 1`, met de naam eronder
            for deelkop in re.split(r" (?=SUBPART )", " ".join(kop)):
                b.kop(1 + deelkop.startswith("SUBPART"), re.sub(r"^(\w+ [\dIVXA-Z]+)\.? (?=\w)", r"\1. ", deelkop))
    return b.artikelen


_HI = "https://data.capitol.hawaii.gov/hrscurrent/"
_HI_NR = r"\d+[A-Z]*(?::\d+[A-Z]?)?-[\dA-Z.]*[\dA-Z]"
_HI_SEC = re.compile(rf"^\[?§+ ?({_HI_NR})\]?(?: and ({_HI_NR})|((?:, [\d.]*\d)+))? (.*)$")
_HI_KOP = re.compile(r"^\[?(?:(?:PART|SUBPART|ARTICLE)\b|[A-Z]\.)")  # niet `PARTNERSHIPS`, uit de naam van de title
_HI_BRON = re.compile(r" ?\[(?:L|am|gen|ree|imp|CC|PC|RL|HRS|Repeal)\b[^\[\]]*(?:\[[^\]]*\][^\[\]]*)*\]?$")


def hi_bundel(deel: str, haal: Callable[[str], bytes]) -> tuple[str, bytes]:
    """De pagina van het hoofdstuk en alle sections (bij `490:2` die van article 2), op volgorde van de map."""
    def lijst(pad: str) -> list[str]:
        return re.findall(r'href="([^"]+)"', haal(pad).decode("utf-8", "replace"), re.I)

    m = re.fullmatch(r"(\d+)([A-Z]?)(?::(\d+)([A-Z]?))?", deel)
    hoofdstuk, begin = f"{int(m[1]):04d}{m[2]}", f"{int(m[3]):04d}{m[4]}-" if m[3] else ""
    band = next((h for h in lijst(_HI) if (v := re.search(r"/Vol\d+_Ch(\d+)[A-Z]*-(\d+)[A-Z]*/$", h)) and int(v[1]) <= int(m[1]) <= int(v[2])), None)
    paginas = [h for h in lijst(f"{band}HRS{hoofdstuk}/") if f"/HRS_{hoofdstuk}-{begin}" in h and h.endswith(".htm")] if band else []
    if not paginas:
        raise RuntimeError(f"HRS {deel} staat niet in de map")
    return f"{band}HRS{hoofdstuk}/HRS_{hoofdstuk}-.htm", b"\n".join(haal(h) for h in paginas)


def hawaii(bron: list[Blok], deel: str) -> list[Artikel]:
    """De geschiedenis staat tussen haken aan het eind van de laatste alinea; daarna komen de noten."""
    b, kop = _Bouw(), []

    def klaar() -> None:
        if kop:
            tekst = " ".join(kop).strip("[]")
            m = re.match(r"((?:SUB)?PART|ARTICLE|[A-Z])\b", tekst)
            b.kop({"ARTICLE": 0, "PART": 1}.get(m[1], 2), re.sub(r"^((?:\w+ )?[\dA-Z]+)\.? ", r"\1. ", tekst).rstrip("."))
            kop.clear()

    for k in bron:
        if k.midden and k.vet == k.tekst and (kop or _HI_KOP.match(k.tekst)):
            if _HI_KOP.match(k.tekst):
                klaar()
            kop.append(k.tekst)
        elif k.klas.startswith("XNotes"):
            klaar()
            b.stop()
        elif (m := _HI_SEC.match(k.tekst)) and k.vet[:2] in (k.tekst[:2], "§", "["):
            klaar()
            if re.match(r"(?:to \S+ )?REPEALED", m[4]):
                rest = [m[1].rpartition("-")[0] + "-" + n for n in re.findall(r"[\d.]*\d", m[3] or "")]  # `490:2-313.1, 313.2`
                for nummer in filter(None, [m[1], m[2], *rest]):
                    b.begin(nummer, "Repealed", k.tekst if " to " in m[4] else "")
                    b.stop()
                continue
            opschrift = re.sub(r"^\S+ ", "", k.vet)
            rest = k.tekst[len(k.vet):]
            b.begin(m[1], opschrift, _HI_BRON.sub("", rest))
            if _HI_BRON.search(rest):
                b.stop()
        else:
            b.alinea(_HI_BRON.sub("", k.tekst))
            if _HI_BRON.search(k.tekst):
                b.stop()
    b.sluit()
    # bij een vervangen article staat eerst de regel dat de oude sections zijn ingetrokken, met dezelfde nummers
    laatste = {a.nummer: n for n, a in enumerate(b.artikelen)}
    return [a for n, a in enumerate(b.artikelen) if a.opschrift != "Repealed" or laatste[a.nummer] == n]


_KS = "https://ksrevisor.gov/statutes/ksa_ch{}.html"
_KS_INDEX = re.compile(r"""role="button">\s*(Article \d+[a-z]?\.[^<]*?)\s*</a>|<li>\s*([\w,\-: ]+?)\s*<a href="(/statutes/chapters/[^"]+)">\s*(.*?)\s*</a>""", re.S)
_KS_SEC = re.compile(r"^(\d+[a-z]?-[\da-z]+(?:[,-][\da-z]+)?)\. ?(.*)$")


def _ks_nummers(nummers: str) -> list[str]:
    """`17-7626 through 17-7628` zijn drie nummers."""
    if m := re.fullmatch(r"(\d+[a-z]?-(?:\d+[,-])?)(\d+) (?:through|to) \1(\d+)", nummers):
        return [f"{m[1]}{n}" for n in range(int(m[2]), int(m[3]) + 1)]
    return re.findall(r"\d+[a-z]?-[^ ]*\w", nummers)


def ks_bundel(index: bytes, deel: str, haal: Callable[[str], bytes]) -> bytes:
    """De articles uit de index van het hoofdstuk, elke section op haar plaats. Een ingetrokken section heeft een pagina zonder
    tekst; daarvan is het nummer in de index genoeg."""
    eerste, _, laatste = deel.partition("-")[2].partition("/")
    uit: list[str] = []
    for kop, nummers, pad, opschrift in _KS_INDEX.findall(index.decode("utf-8", "replace")):
        if kop:
            nr = re.match(r"Article (\w+)", kop)[1]  # article 2a is een ander dan article 2
            hoort = nr.isdigit() and int(eerste) <= int(nr) <= int(laatste) if laatste else nr == eerste
            uit += [f"<h2>{kop}</h2>"] * hoort
        elif not hoort or opschrift.startswith("Revisor"):
            continue
        elif re.fullmatch(r"(?:Repealed|Reserved)\.?", opschrift):  # `Reserved power of state to …` is geldende wet
            uit += [f'<p class="ksa_stat"><span class="stat_number">{n}.</span> <span class="stat_caption">{opschrift[:8]}.</span></p>'
                    for n in _ks_nummers(nummers)]
        else:
            m = re.search(r'<div id="print">.*?</div>\s*</div>', haal(pad).decode("utf-8", "replace"), re.S)  # zonder menu en Kansas Comments
            if not m:
                raise RuntimeError(f"K.S.A. {nummers}: de pagina is anders opgebouwd")
            uit.append(_rijen(m[0]))
    if not uit:
        raise RuntimeError(f"K.S.A. {deel} staat niet in de index")
    return "\n".join(uit).encode()


def kansas(bron: list[Blok], deel: str) -> list[Artikel]:
    b = _Bouw()
    for k in bron:
        if "/" in deel and (m := re.match(r"Article (\d+[a-z]?)\.[ —]*(.*)", k.tekst)) and not k.klas:
            b.kop(0, f"Article {m[1]}. {_naam(m[2].removesuffix(' (Not in active use)'))}")
        elif k.klas == "ksa_stat" and (m := _KS_SEC.match(k.vet)):
            b.begin(m[1], m[2], k.tekst[len(k.vet):])
            if m[2] in ("Repealed.", "Reserved."):
                b.stop()
        elif k.klas.startswith("ksa_stat_hist"):
            b.stop()
        else:
            b.alinea(k.tekst)
    b.sluit()
    return b.artikelen


_KY = "https://apps.legislature.ky.gov/law/statutes/"
_KY_INDEX = re.compile(r'class="heading_text">([^<]*)|href="statute\.aspx\?id=(\d+)"[^>]*>\s*\.([\dA-Z-]+)\s([^<]*)')
_KY_GELDT = re.compile(r"\s*\((?:Effective|Expires)\b(?: (until))?(?: ([A-Z][a-z]+ \d+, \d{4}))?[^)]*\)", re.I)
_KY_DEEL = re.compile(r"(\d+[A-Z]?)(?:\.(\d+[A-Z]?)(?:-(\d+))?)?")


def _ky_index(pagina: str, deel: str) -> Iterator[tuple[str, str, str, str]]:
    """Per kop of section uit de lijst van een hoofdstuk: de kop, of het id van de pdf, het nummer en het opschrift. Van een
    section met een oude en een nieuwe versie staat alleen de geldende erin."""
    hoofdstuk, van, tot = _KY_DEEL.fullmatch(deel).groups()
    for kop, id_, nummer, opschrift in _KY_INDEX.findall(pagina):
        opschrift = _plat(html.unescape(opschrift))
        if kop:
            yield _plat(html.unescape(kop)), "", "", ""
        elif opschrift.startswith("Not yet utilized") or tot and not van <= nummer <= tot:  # `.3611` staat tussen `.360` en `.362`
            continue
        elif (m := _KY_GELDT.search(opschrift)) and (
                not m[2] or (datetime.strptime(m[2], "%B %d, %Y").date() <= date.today()) == bool(m[1])):
            continue
        else:
            yield "", id_, f"{hoofdstuk}.{nummer}", _KY_GELDT.sub("", opschrift)


def ky_bundel(index: bytes, deel: str, haal: Callable[[str], bytes]) -> bytes:
    """Een zip met de lijst van het hoofdstuk (bij 271B een lijst per subtitle, bij de UCC die van het article) en de pdf van elke
    section. De datum in de zip staat vast, zodat hetzelfde hoofdstuk hetzelfde bestand geeft."""
    hoofdstuk, article, tot = _KY_DEEL.fullmatch(deel).groups()
    voor, gevonden, rest = _plat(index.decode("utf-8", "replace")).partition(f">CHAPTER {hoofdstuk} ")
    eigen = re.search(r'chapter\.aspx\?id=\d+"$', voor)
    onder = re.findall(r'href="(chapter\.aspx\?id=\d+)">\s*((?:Article|Subtitle) (\w+) [^<]*)', rest.partition(">CHAPTER ")[0])
    if article and not tot:
        onder = [o for o in onder if o[2] == article]
    if not gevonden or not eigen or article and not tot and not onder:
        raise RuntimeError(f"KRS {deel} staat niet in de index")
    uit = io.BytesIO()
    with zipfile.ZipFile(uit, "w", zipfile.ZIP_DEFLATED) as z:
        for n, (pad, kop, _) in enumerate(onder or [(eigen[0].rstrip('"'), "", "")]):
            pagina = haal(pad)
            z.writestr(zipfile.ZipInfo(f"{n:02d}.html"), pagina if article or not kop else f'<div class="heading_text">{kop}</div>'.encode() + pagina, zipfile.ZIP_DEFLATED)
            for _, id_, _, opschrift in _ky_index(_plat(pagina.decode("utf-8", "replace")), deel):
                if id_ and not opschrift.startswith("Repealed"):
                    z.writestr(zipfile.ZipInfo(f"{id_}.pdf"), haal(f"statute.aspx?id={id_}"), zipfile.ZIP_DEFLATED)
    return uit.getvalue()


def _ky_alineas(data: bytes) -> Iterator[str]:
    """De alinea's tussen het vette opschrift en de vette regel `Effective:` of `History:`. Tussen alinea's is de regelafstand
    groter; bovenaan een pagina begint een nieuwe alinea met een lidteken of na een punt of ander leesteken."""
    alinea: list[str] = []
    begonnen = False
    for pagina in PdfReader(io.BytesIO(data)).pages:
        stukken: list[tuple[float, bool, str]] = []
        pagina.extract_text(visitor_text=lambda t, cm, tm, f, _m: stukken.append((round(cm[5] + tm[5], 1), "Bold" in str((f or {}).get("/BaseFont")), t))
                            if t.strip("\n") else None)
        vorige = None
        for y, groep in groupby(stukken, key=lambda k: k[0]):
            rij = list(groep)
            tekst, vet = _plat("".join(k[2] for k in rij)), next((k[1] for k in rij if k[2].strip()), False)
            if not tekst:
                continue
            if vet and begonnen and re.match(r"(Effective|History|Legislative Research Commission Notes?)\b", tekst):
                yield _koppel(" ".join(alinea))
                return
            if vet and not begonnen:
                continue
            begonnen = True
            nieuw = vorige - y > 16 if vorige is not None else bool(re.match(r"\(\w{1,5}\)", tekst) or alinea and re.search(r"[.:;]$|; (?:and|or)$", alinea[-1]))
            if nieuw and alinea:
                yield _koppel(" ".join(alinea))
                alinea.clear()
            alinea.append(tekst)
            vorige = y
    yield _koppel(" ".join(alinea))


def kentucky(data: bytes, deel: str) -> list[Artikel]:
    b = _Bouw()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for naam in z.namelist():
            if not naam.endswith(".html"):
                continue
            for kop, id_, nummer, opschrift in _ky_index(_plat(z.read(naam).decode("utf-8", "replace")), deel):
                if kop.startswith("CHAPTER "):
                    continue
                for k in re.split(r" (?=Subpart )", kop) if kop else ():
                    b.kop(0 if k.startswith("Subtitle ") else 2 if k.startswith("Subpart ") else 1, re.sub(r"^((?:Part|Subpart|Subtitle) \w+)\.? ", r"\1. ", k).replace(" -- ", "; "))
                if not id_:
                    continue
                if opschrift.startswith("Repealed"):
                    b.begin(nummer, "Repealed", "")
                    continue
                b.begin(nummer, opschrift, "")
                for alinea in _ky_alineas(z.read(f"{id_}.pdf")):
                    b.alinea(alinea)
    b.sluit()
    return b.artikelen


# --- adressen ----------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Staat:
    naam: str
    id: re.Pattern
    lees: Callable[[list[Blok], str], list[Artikel]] | Callable[[bytes, str], list[Artikel]]
    urls: Callable[[str, int], str]
    merk: bytes = b""  # staat in elke echte pagina; Indiana geeft voor een jaar dat er nog niet is een lege app-pagina
    jaarlijks: bool = False  # het jaar staat in het adres: dit jaar proberen, anders het vorige
    extensie: str = "html"  # bij xml, pdf en rtf krijgt `lees` het bestand zelf in plaats van de alinea's


def _mt_hoofdstuk(deel: str) -> str:
    """`30-9A` staat onder `title_0300/chapter_009A/`: drie cijfers en de letter, of een nul."""
    titel, hoofdstuk = deel.partition(".")[0].split("-")
    m = re.fullmatch(r"(\d+)([A-Z]?)", hoofdstuk)
    return f"https://mca.legmt.gov/bills/mca/title_{int(titel):03d}0/chapter_{int(m[1]):03d}{m[2] or 0}/"


STATEN: dict[str, Staat] = {
    "TX": Staat("Texas", re.compile(r"[A-Z]{2}\.\d+[A-Z]?"), texas,
                lambda d, j: f"https://tcss.legis.texas.gov/resources/{d.split('.')[0]}/htm/{d}.htm"),
    "SC": Staat("South Carolina", re.compile(r"\d+\.\d+[A-Z]?"), south_carolina,
                lambda d, j: re.sub(r"(\d+)\.(\d+)(.*)", lambda m: f"https://www.scstatehouse.gov/code/t{int(m[1]):02d}c{int(m[2]):03d}{m[3]}.php", d)),
    "IN": Staat("Indiana", re.compile(r"\d+(?:\.\d+)?-\d+(?:\.\d+)?"), indiana,
                lambda d, j: f"https://iga.in.gov/ic/{j}/Title_{d.split('-')[0]}.html", b'id="ic_number"', jaarlijks=True),
    "CT": Staat("Connecticut", re.compile(r"(?:chap|art)_\d{3}[a-z]*"), connecticut,
                lambda d, j: f"https://www.cga.ct.gov/current/pub/{d}.htm"),
    "CO": Staat("Colorado", re.compile(r"\d+-\d+(?:\.\d+)?"), colorado,
                lambda d, j: f"https://olls.info/crs/crs{j}-title-{int(d.split('-')[0]):02d}.htm", jaarlijks=True),
    "MN": Staat("Minnesota", re.compile(r"\d+[A-Z]?(?:\.\d+[A-Z]?)?"), minnesota,
                lambda d, j: f"https://www.revisor.mn.gov/statutes/cite/{d.split('.')[0]}/full"),
    "SD": Staat("South Dakota", re.compile(r"\d+[A-Z]?-\d+[A-Z]?"), south_dakota,
                lambda d, j: f"https://sdlegislature.gov/api/Statutes/{d}.html?all=true"),
    "VT": Staat("Vermont", re.compile(r"\d{2}[A-Z]?\.\d{3}[A-Z]?"), vermont,
                lambda d, j: "https://legislature.vermont.gov/statutes/fullchapter/" + d.replace(".", "/")),
    "UT": Staat("Utah", re.compile(r"\d+[A-Z]?-\d+[a-z]?"), utah,
                lambda d, j: "https://le.utah.gov/xcode/Title{0}/Chapter{1}/{0}-{1}.html".format(*d.split("-")), extensie="xml"),
    "ND": Staat("North Dakota", re.compile(r"[1-9]\d?(?:\.\d+)?-\d{2}(?:\.\d+)?"), north_dakota,
                lambda d, j: _nd_url(d), extensie="pdf"),
    "IA": Staat("Iowa", re.compile(r"\d{2,3}[A-Z]?(?:\.\d{1,2})?"), iowa,
                lambda d, j: f"https://www.legis.iowa.gov/docs/code/{d.split('.')[0]}.rtf", b"{\\rtf", extensie="rtf"),
    "WY": Staat("Wyoming", re.compile(r"\d{1,2}(?:\.\d)?-\d+(?:\.[A-Z])?"), wyoming,
                lambda d, j: "https://wyoleg.gov/statutes/compress/title{:0>2}.pdf".format(d.split("-")[0]), b"%PDF", extensie="pdf"),
    "MO": Staat("Missouri", re.compile(r"\d{3}[A-Z]?(?:\.\d{1,2}[A-Z]?)?"), missouri,
                lambda d, j: f"https://revisor.mo.gov/main/ViewChapter.aspx?chapter={d.split('.')[0]}", b"-----------------"),
    "DC": Staat("District of Columbia", re.compile(r"\d{1,2}[:-]\d{1,2}[A-Z]?"), district_of_columbia,
                lambda d, j: "https://code.dccouncil.gov/us/dc/council/code/titles/" + re.sub(
                    r"(\w+)([:-])(\w+)", lambda m: f"{m[1]}/{'subtitles/I/articles' if m[2] == ':' else 'chapters'}/{m[3]}", d), extensie="xml"),
    "HI": Staat("Hawaii", re.compile(r"\d+[A-Z]?(?::\d+[A-Z]?)?"), hawaii, lambda d, j: _HI),
    "KS": Staat("Kansas", re.compile(r"\d+[a-z]?-\d+(?:/\d+)?"), kansas, lambda d, j: _KS.format(d.split("-")[0])),
    "KY": Staat("Kentucky", _KY_DEEL, kentucky, lambda d, j: _KY, extensie="zip"),
    "MD": Staat("Maryland", re.compile(r"g[a-z]{2}\.(?:\d+[A-Z]?|\d+-\d+)"), maryland,
                lambda d, j: "https://mgaleg.maryland.gov/{1}RS/Statute_Web/{0}/{0}.pdf".format(d.split(".")[0], j + 1), b"%PDF",
                jaarlijks=True, extensie="pdf"),
    "WA": Staat("Washington", re.compile(r"\d+[A-Z]?(?:\.\d+[A-Z]?)?"), washington,
                lambda d, j: f"https://app.leg.wa.gov/RCW/default.aspx?cite={d}", extensie="htm"),
    "VA": Staat("Virginia", re.compile(r"\d+(?:\.\d+)?[A-Z]?(?:/\d+(?:\.\d+)?)?"), virginia,
                lambda d, j: "https://law.lis.virginia.gov/vacodefull/title" + d.replace("/", "/chapter") + "/", b"id='va_code'"),
    "WV": Staat("West Virginia", re.compile(r"\d+[A-Z]?(?:-\d+[A-Z]?)?"), west_virginia,
                lambda d, j: f"https://code.wvlegislature.gov/pdf/{d}/", b"%PDF", extensie="pdf"),
    "ME": Staat("Maine", re.compile(r"\d+(?:-[A-Z])?/\d+(?:-[A-Z])?"), maine,
                lambda d, j: "https://legislature.maine.gov/statutes/{0}/title{0}ch{1}.docx".format(*d.split("/")), b"PK", extensie="docx"),
    "MT": Staat("Montana", re.compile(r"\d+-\d+[A-Z]?(?:\.\d+)?"), montana, lambda d, j: _mt_hoofdstuk(d) + "parts_index.html", b"mca-content"),
}
_CT_TITELS = "https://www.cga.ct.gov/current/pub/titles.htm"
_CT_SUPPLEMENT = "https://www.cga.ct.gov/{jaar}/sup/{deel}.htm"


def _splits(wet_id: str) -> tuple[Staat, str]:
    code, _, deel = wet_id.partition(":")
    staat = STATEN.get(code)
    if staat is None or not staat.id.fullmatch(deel):
        raise ValueError(f"ongeldig id {wet_id!r} (verwacht bijv. TX:BC.2, SC:36.2, IN:26-1, CT:chap_742, CO:4-2, MN:336.2, SD:57A-2, VT:09A.002, UT:70A-2, ND:41-02, IA:554.2, WY:34.1-2, VA:8.2, WV:46-2, MO:400.2, MD:gcl.2, WA:62A.2, HI:490:2, KS:84-2, KY:355.2, MT:30-2, ME:11/2 of DC:28:2)")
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


def _samen(artikelen: list[Artikel]) -> list[Artikel]:
    """Van een section die door twee wetten los van elkaar is gewijzigd (Indiana, Texas) gelden beide versies: die komen
    onder elkaar in één artikel, elk met de regel van de bron erboven welke wet het is."""
    gezien: dict[str, Artikel] = {}
    for a in artikelen:
        eerste = gezien.setdefault(a.nummer, a)
        if eerste is not a and a.tekst != eerste.tekst:
            eerste.tekst += "\n\n" + a.tekst
    return list(gezien.values())


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None, versie: str | None = None,
          supplement: bytes | None = None) -> Geparseerd:
    staat, deel = _splits(wet_id)
    artikelen = _samen(staat.lees(blokken(data) if staat.extensie == "html" else data, deel))
    if supplement:
        artikelen = met_supplement(artikelen, _samen(staat.lees(blokken(supplement), deel)))
        data = data + b"\n<!-- supplement -->\n" + supplement
    if not artikelen:
        raise RuntimeError(f"{staat.naam} {deel}: geen sections gevonden")
    vandaag, voorbehoud = date.today(), None
    if staat.naam == "Maine":
        voorbehoud, versie = me_vermelding(data)
    return Geparseerd(voorbehoud=voorbehoud, wet_id=wet_id, titel=titel or f"{staat.naam} {deel}", versie=versie or vandaag.isoformat(),
                      bron_url=bron_url or staat.urls(deel, vandaag.year), artikelen=artikelen, ruw=data, ruw_extensie=staat.extensie)


def _haal(c: httpx.Client, urls: Iterable[str], merk: bytes = b"") -> httpx.Response:
    """De eerste pagina die bestaat; alleen een 404 of een pagina zonder `merk` gaat door naar het volgende adres."""
    for url in urls:
        r = c.get(url, follow_redirects=True)
        if r.status_code != 404 and (r.status_code != 200 or merk in r.content):
            break
    r.raise_for_status()
    if r.status_code != 200:  # Colorado gaf eerder een 202 met een controlepagina: geen wettekst
        raise RuntimeError(f"{r.url} gaf HTTP {r.status_code} in plaats van de tekst")
    if merk not in r.content:
        raise RuntimeError(f"{r.url} heeft geen wettekst")
    return r


def _supplement(c: httpx.Client, deel: str) -> tuple[str | None, bytes | None]:
    """Connecticut: het jaar van het laatste supplement en de pagina van dit hoofdstuk daarin (None: niets gewijzigd).

    Het jaar staat in de titellijst; niet elk hoofdstuk verwijst er zelf naar (Title 42a, de UCC, doet dat niet)."""
    m = re.search(rb'href\s*=\s*"/(\d{4})/sup/', _haal(c, [_CT_TITELS]).content)
    if not m:  # vlak na een herziening is er nog geen supplement
        return None, None
    jaar = m[1].decode()
    r = c.get(_CT_SUPPLEMENT.format(jaar=jaar, deel=deel), follow_redirects=True)
    if r.status_code == 404:
        return jaar, None
    r.raise_for_status()
    return jaar, r.content


def _montana(c: httpx.Client, index: httpx.Response, deel: str) -> bytes:
    """De sections van een hoofdstuk (of één deel ervan) achter elkaar: alleen het blok met de tekst."""
    part, basis = deel.partition(".")[2], str(index.url).rpartition("/")[0]
    delen = [d.decode() for d in re.findall(rb'href="\./(part_\w+)/sections_index\.html"', index.content)]
    stukken = []
    for d in delen:
        if part and d != f"part_{int(part):03d}0":
            continue
        lijst = _haal(c, [f"{basis}/{d}/sections_index.html"], b"mca-content")
        for pad in re.findall(rb'href="\./(section_\w+/[\w-]+\.html)"', lijst.content):
            pagina = _haal(c, [f"{basis}/{d}/{pad.decode()}"], b"mca-content").content
            stukken.append(pagina[pagina.index(b'<div class="mca-content'):].partition(b"<footer")[0])
    return b"\n".join(stukken)


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    staat, deel = _splits(wet_id)
    jaar = date.today().year
    with client(timeout=180.0) as c:
        if staat.naam == "District of Columbia":  # de index van de title verwijst per section naar een eigen bestand
            sha, versie = dc_publicatie(_haal(c, [f"https://{_DC_REPO}.git/info/refs?service=git-upload-pack"]).content)
            index = _haal(c, [_DC.format(sha=sha, title=re.split("[:-]", deel)[0])], b"<container")
            ruw = dc_bundel(index.content, deel, lambda pad: _haal(c, [str(index.url.join(pad))], b"<section").content)
            return parse(ruw, wet_id, None, titel, versie)
        if staat.naam == "Hawaii":
            pad, ruw = hi_bundel(deel, lambda pad: _haal(c, [str(httpx.URL(_HI).join(pad))]).content)
            return parse(ruw, wet_id, str(httpx.URL(_HI).join(pad)), titel)
        if staat.naam == "Kansas":
            index = _haal(c, [staat.urls(deel, jaar)], b"/statutes/chapters/")
            ruw = ks_bundel(index.content, deel, lambda pad: _haal(c, [str(index.url.join(pad))], b"ksa_stat").content)
            return parse(ruw, wet_id, str(index.url), titel)
        if staat.naam == "Kentucky":
            index = _haal(c, [_KY], b"chapter.aspx").content
            return parse(ky_bundel(index, deel, lambda pad: _haal(c, [_KY + pad]).content), wet_id, None, titel)
        if staat.naam == "Washington":  # een map per hoofdstuk, met een bestand per section
            return parse(wa_bundel(deel, lambda pad: _haal(c, [str(httpx.URL(_WA).join(pad))]).content), wet_id, None, titel)
        r = _haal(c, (staat.urls(deel, j) for j in ((jaar, jaar - 1, jaar - 2) if staat.jaarlijks else (jaar,))), staat.merk)
        versie = m[1] + "-01-01" if staat.jaarlijks and (m := re.search(r"(?:/|crs)(\d{4})(?:/|-)", str(r.url))) else None
        supplement = None
        if staat.naam == "Utah":  # de pagina van het hoofdstuk noemt het bestand met de geldende versie
            m = re.search(rb'versionDefault\s*=\s*"(C[\w-]+)"', r.content)
            if not m:
                raise RuntimeError(f"{r.url} noemt geen versie")
            r = _haal(c, [str(r.url).rpartition("/")[0] + f"/{m[1].decode()}.xml"], b"<chapter")
        if staat.naam == "Connecticut":
            bij, supplement = _supplement(c, deel)
            versie = f"{bij}-01-01" if bij else None
        ruw = r.content
        if staat.naam == "Maine":  # link naar de leesbare pagina, niet naar het Word-bestand
            return parse(ruw, wet_id, str(r.url).removesuffix(".docx") + "sec0.html", titel)
        if staat.naam == "Montana":
            ruw = _montana(c, r, deel)
    return parse(ruw, wet_id, str(r.url), titel, versie, supplement)

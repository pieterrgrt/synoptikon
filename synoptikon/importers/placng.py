"""NG: Laws of the Federation of Nigeria 2004 van PLAC (`placng.org/lawsofnigeria`), een tweede bron (#203).

De Policy and Legal Advocacy Centre (PLAC, een stichting) zet de compilatie als HTML (`view2.php?sn=<nummer>`) of pdf
(`laws/<naam>.pdf`) online; geen robots.txt (404) en geen hergebruiksvoorwaarden, wel "© PLAC" in de voettekst
(23-12-2026). De compilatie geeft de stand van 31 december 2002 (FAQ van PLAC). Daarom staan in `register_ng.py` alleen
wetten die sindsdien niet vervangen zijn, voor zover nagegaan.

In de HTML staat de tekst in `<div class="field-item even">`, secties als `<p><strong>N. Opschrift</strong></p>` of
`<li value="N"><strong>Opschrift</strong></li>`. De pdf's hebben een tekstlaag met "N. Opschrift"; de inhoudsopgave ervoor
wordt overgeslagen. `PART`-koppen worden het `pad`; bijlagen vallen weg.
"""
from __future__ import annotations

import re
from collections import Counter
from html.parser import HTMLParser
from urllib.parse import quote

from . import Artikel, Geparseerd, pdftekst
from .http import client

BASE = "https://placng.org/lawsofnigeria/"
VERSIE = "LFN 2004, stand 31 december 2002"

_SECTIE = re.compile(r"^(\d{1,3})\.\s+(.+)$")
_PART = re.compile(r"^(?:P\s?)?A\s?RT\s*([IVXLCDMY]+|\d+)$")  # "PARTY" en "A RT Y" zijn PART V
_DOORLOOP = re.compile(r"(?:[-‐]|\b(?:of|or|and|the|to|in|on|for|from|with|by|a|an))$")
_STOP = {"SCHEDULE", "SCHEDULES", "FIRST SCHEDULE", "SECOND SCHEDULE", "THIRD SCHEDULE",
         "SUBSIDIARY LEGISLATION"}
# Alleen een regel die een bijlagekop is: "First Schedule to this Act may, …" is gewone wettekst.
_BIJLAGE = re.compile(r"^(?:(?:FIRST|SECOND|THIRD)\s+)?SCHEDULES?(?:\s*[-‐–\[(].*)?$|^(?:First|Second|Third) Schedule$|^SUBSIDIARY LEGISLATION$")
# Boven en onder elke pagina: "CAP.Ll", de naam van de wet, "[Issue 1] Ll-5" (met OCR-varianten)
_PAGINARAND = re.compile(r"^CAP\s?\.|^[\[(]?\s?[Il1i]ssue\b|^[\[(][Il1i]ssue|^[A-Z][\dIl]{1,2}\s?[-‐–]\s?[\dIl]+(?:\s*[\[(].*)?$")
_TUSSENKOP = re.compile(r"^[A-Z][^.;:]{2,68}[a-z]$")
_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param",
         "source", "track", "wbr"}


def _norm(t: str) -> str:
    return re.sub(r"\s+", " ", t.replace("\xa0", " ")).strip()


class _Html(HTMLParser):
    """Verzamelt de blokken uit `div.field-item.even` en de wetskop uit `div.inside`."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blokken: list[dict] = []
        self.titel: str | None = None
        self._divs: list[dict] = []
        self._h3: list[str] | None = None
        self._blok: dict | None = None
        self._buf: list[str] = []
        self._lijsten: list[list] = []  # per <ol>: [teller]

    def _in(self, sleutel: str) -> bool:
        return any(d.get(sleutel) for d in self._divs)

    def _sluit_blok(self) -> None:
        if self._blok is None:
            return
        tekst = _norm("".join(self._buf))
        blok = self._blok
        self._blok, self._buf = None, []
        if tekst:
            blok["tekst"] = tekst
            self.blokken.append(blok)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        klassen = set((a.get("class") or "").split())
        if tag == "div":
            self._divs.append({"inside": "inside" in klassen,
                               "field": "field-item" in klassen and "even" in klassen})
            return
        if tag == "h3" and self._in("inside") and not self._in("field"):
            self._h3, self._buf = [], []
            return
        if not self._in("field"):
            return
        if tag in ("ol", "ul"):
            try:
                start = int(a.get("start") or 1)
            except ValueError:
                start = 1
            self._lijsten.append([start - 1])
            if self._blok is not None:
                self._sluit_blok()
        elif tag == "li":
            self._sluit_blok()
            nummer = None
            if self._lijsten:
                if "value" in a:
                    try:
                        self._lijsten[-1][0] = int(a["value"])
                    except (TypeError, ValueError):
                        self._lijsten[-1][0] += 1
                else:
                    self._lijsten[-1][0] += 1
                nummer = self._lijsten[-1][0]
            self._blok = {"soort": "li", "strong": False, "nummer": nummer}
            self._buf = []
        elif tag in ("p", "h1", "h2", "h4", "h5", "h6"):
            self._sluit_blok()
            self._blok = {"soort": "p", "strong": False, "nummer": None}
            self._buf = []
        elif self._blok is not None:
            if tag == "strong":
                self._blok["strong"] = True
            elif tag == "br":
                self._buf.append(" ")

    def handle_startendtag(self, tag, attrs):
        if tag == "br" and self._blok is not None:
            self._buf.append(" ")

    def handle_endtag(self, tag):
        if tag == "div" and self._divs:
            if self._in("field"):
                self._sluit_blok()
            self._divs.pop()
            return
        if tag == "h3" and self._h3 is not None:
            kop = _norm("".join(self._buf))
            if kop and kop.lower() != "a searchable compendium" and self.titel is None:
                self.titel = kop
            self._h3, self._buf = None, []
            return
        if not self._in("field"):
            return
        if tag in ("p", "li", "h1", "h2", "h4", "h5", "h6"):
            self._sluit_blok()
        elif tag in ("ol", "ul") and self._lijsten:
            if self._blok is not None:
                self._sluit_blok()
            self._lijsten.pop()

    def handle_data(self, data):
        if self._h3 is not None:
            self._buf.append(data)
        elif self._blok is not None:
            self._buf.append(data)


def _kop(blok: dict) -> tuple[str, str] | None:
    """Nummer en opschrift als dit blok een sectiekop is."""
    if not blok["strong"]:
        return None
    tekst = blok["tekst"]
    m = _SECTIE.match(tekst)
    if m and not m.group(2).startswith("("):
        return m.group(1), m.group(2).strip()
    if blok["soort"] == "li" and blok["nummer"] and not tekst.startswith("("):
        return str(blok["nummer"]), tekst.strip()
    return None


def parse_html(html: str, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    p = _Html()
    p.feed(html)
    p.close()
    p._sluit_blok()

    per_nummer: dict[str, Artikel] = {}
    huidig: Artikel | None = None
    huidige_alineas: list[str] = []
    part: str | None = None
    groep: str | None = None

    def beëindig() -> None:
        nonlocal huidig, huidige_alineas, groep
        if huidig is not None:
            # een tussenkop ("Negotiation of Bills") of de herhaalde wetsnaam onder de laatste sectie hoort niet bij de tekst
            while len(huidige_alineas) > 1 and (_TUSSENKOP.match(huidige_alineas[-1]) or huidige_alineas[-1].isupper()):
                kop = huidige_alineas.pop()
                groep = groep if kop.isupper() else kop
            huidig.tekst = "\n\n".join(huidige_alineas)
        huidig, huidige_alineas = None, []

    for blok in p.blokken:
        tekst = blok["tekst"]
        if tekst.upper() in _STOP and per_nummer:
            break
        if (part_m := _PART.match(tekst)):
            beëindig()
            groep = None
            part = f"PART {part_m.group(1).replace('Y', 'V')}"
            continue
        kop = _kop(blok)
        if kop:
            beëindig()
            nummer, opschrift = kop
            opschrift, lid = _splits(opschrift)
            huidig = Artikel(nummer=nummer, tekst="", opschrift=opschrift, pad=" › ".join(filter(None, (part, groep))) or None)
            per_nummer[nummer] = huidig
            huidige_alineas = [lid] if lid else []
        elif huidig is not None:
            huidige_alineas.append(tekst)
    beëindig()

    return Geparseerd(
        wet_id=wet_id,
        titel=titel or p.titel or wet_id,
        versie=VERSIE,
        bron_url=bron_url,
        artikelen=[a for a in per_nummer.values() if a.tekst],
        ruw=html.encode("utf-8"),
        ruw_extensie="html",
    )


def _letters(tekst: str) -> str:
    return re.sub(r"[\W\d_]", "", tekst).lower()


def _splits(opschrift: str) -> tuple[str, str | None]:
    """"Interpretation (1) In this Act-" → het opschrift en de lidtekst die erachter staat."""
    kop, _, lid = opschrift.partition(" (1) ")
    return (kop, f"(1) {lid}") if lid else (opschrift, None)


def _zonder_paginaranden(paginas: list[list[str]]) -> list[str]:
    schoon = [[r for r in map(_norm, p) if r] for p in paginas]
    boven = Counter(r for p in schoon for r in p[:3])
    uit: list[str] = []
    for p in schoon:
        for i, regel in enumerate(p):
            rand = i < 3 or i >= len(p) - 2
            if rand and (_PAGINARAND.search(regel) or (i < 3 and boven[regel] >= 5)):
                continue
            uit.append(regel)
    return uit


def _is_kop(regel: str) -> tuple[str, str] | None:
    m = _SECTIE.match(regel)
    if m and not m.group(1).startswith("0"):
        return m.group(1), m.group(2).strip()
    return None


def _sleutel(nummer: str) -> tuple[int, str]:
    m = re.fullmatch(r"(\d+)([A-Za-z]*)", nummer)
    return (int(m.group(1)), m.group(2)) if m else (10**9, nummer)


def _begin(regels: list[str]) -> int:
    """Sla de inhoudsopgave over: zoek de eerste sectie 1 met tekst onder zich."""
    for i, regel in enumerate(regels):
        kop = _is_kop(regel)
        if not kop or kop[0] != "1":
            continue
        for volgende in regels[i + 1:i + 14]:
            if _is_kop(volgende):
                break
            if (len(volgende) > 50 and not volgende.upper().startswith(("PART ", "ARRANGEMENT"))
                    and not set(volgende) <= {"_", " "}):
                return i
    for i, regel in enumerate(regels):
        if regel.upper().startswith("ARRANGEMENT OF"):
            return i + 1
    return 0


def _tekst(regels: list[str]) -> str:
    uit: list[str] = []
    for regel in regels:
        if not regel or set(regel) <= {"_", " "}:
            continue
        if uit and re.match(r"^\((?:\d+|[a-z])\)", regel):
            uit.append("\n\n" + regel)
        elif uit:
            uit.append(regel if uit[-1].endswith("‐") else " " + regel)
        else:
            uit.append(regel)
    return re.sub(r"(?<=[a-z])‐(?=[a-z])", "", re.sub(r"[ \t]+", " ", "".join(uit))).strip()


def parse_pdf(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    paginas = pdftekst.regels(data)
    regels = _zonder_paginaranden(paginas)
    begin = _begin(regels)
    # Opschriften uit de inhoudsopgave: daarmee is een kop te herkennen waarvan het nummer in de tekst ontbreekt.
    inhoud = {int(k[0]): _letters(k[1]) for k in map(_is_kop, regels[:begin]) if k}
    regels = regels[begin:]

    artikelen: list[Artikel] = []
    nummer: str | None = None
    opschrift: str | None = None
    pad: str | None = None
    regels_artikel: list[str] = []
    vorige: tuple[int, str] | None = None
    part: str | None = None
    groep: str | None = None
    i = 0

    def beëindig() -> None:
        nonlocal nummer, opschrift, regels_artikel
        if nummer is not None and (tekst := _tekst(regels_artikel)):
            artikelen.append(Artikel(nummer=nummer, opschrift=opschrift, tekst=tekst, pad=pad))
        nummer, opschrift, regels_artikel = None, None, []

    while i < len(regels):
        regel = regels[i]
        if _BIJLAGE.match(regel) and artikelen:
            break
        if (part_m := _PART.match(regel)):
            beëindig()
            part, groep = f"PART {part_m.group(1).replace('Y', 'V')}", None
        else:
            kop = _is_kop(regel)
            if not kop and vorige and len(_letters(regel)) > 5 and _letters(regel) == inhoud.get(vorige[0] + 1) \
                    and not any(r.startswith(f"{vorige[0] + 1}. ") for r in regels[i + 1:i + 4]):  # anders is het een tussenkop
                kop = str(vorige[0] + 1), re.sub(r"^[\W\d]+", "", regel)
            nieuwe = False
            if kop:
                sleutel = _sleutel(kop[0])
                nieuwe = (vorige is None and sleutel == (1, "")) or (vorige is not None and sleutel > vorige)
            if nieuwe:
                # een tussenkop ("Recruiting") staat los tussen het vorige artikel en deze kop
                if len(regels_artikel) > 1 and _TUSSENKOP.match(regels_artikel[-1]) and regels_artikel[-2].endswith((".", ".]", ".)")):
                    groep = regels_artikel.pop()
                beëindig()
                nummer, opschrift = kop
                # het opschrift loopt door op de volgende regel: "… credit-sale transac-" + "tions"
                while i + 1 < len(regels) and _DOORLOOP.search(opschrift) and not regels[i + 1].startswith("("):
                    i += 1
                    opschrift = (opschrift[:-1] if opschrift[-1] in "-‐" else opschrift + " ") + regels[i]
                opschrift, lid = _splits(opschrift)
                regels_artikel = [lid] if lid else []
                pad = " › ".join(filter(None, (part, groep))) or None
                vorige = _sleutel(nummer)
            elif nummer is not None and regel:
                if regel.isdigit() and len(regel) <= 3:
                    pass  # paginanummer
                elif set(regel) <= {"_", " "}:
                    pass
                else:
                    regels_artikel.append(regel)
        i += 1
    beëindig()

    return Geparseerd(
        wet_id=wet_id,
        titel=titel or wet_id,
        versie=VERSIE,
        bron_url=bron_url,
        artikelen=artikelen,
        ruw=data,
        ruw_extensie="pdf",
    )


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    if data.lstrip().startswith(b"%PDF"):
        return parse_pdf(data, wet_id, bron_url=bron_url, titel=titel)
    return parse_html(data.decode("utf-8", errors="replace"), wet_id, bron_url=bron_url, titel=titel)


def _haal(url: str) -> bytes:
    with client(timeout=180.0) as c:
        r = c.get(url, follow_redirects=True)
        r.raise_for_status()
        return r.content


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    if wet_id.startswith("sn-"):
        url = f"{BASE}view2.php?sn={wet_id[3:]}"
        return parse(_haal(url), wet_id, bron_url=url, titel=titel)
    url = f"{BASE}laws/{quote(wet_id)}"
    return parse(_haal(url), wet_id, bron_url=url, titel=titel)

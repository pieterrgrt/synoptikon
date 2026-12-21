"""PH: The LawPhil Project (lawphil.net), de Filipijnse kernwetten als HTML.

De pagina's zijn openbaar (geen robots.txt, 404 op 21-12-2026) en dragen een
Creative Commons Naamsvermelding-NietCommercieel-licentie (geen commercieel
hergebruik zonder toestemming). De bron is niet geconsolideerd: het is de
oorspronkelijke tekst met latere wijzigingen erin verwerkt zoals LawPhil hem
publiceert.

Opbouw: de artikelen staan in `<p>`-blokken. Koppen zijn gecentreerde `<p>`'s
(vaak met `align="center"`), in de Revised Penal Code ook `<p class="cb">`
(hoofdkop) en `<p class="c">` (onderkop). De indeling verschilt per wet:

* de Grondwet: `ARTICLE I NATIONAL TERRITORY`, daaronder `Section 1.` telkens
  opnieuw per artikel (het nummer wordt daarom `<artikel>, Sec. <n>`);
* het Burgerlijk Wetboek en de Corporation Code: `BOOK`, `TITLE`, `CHAPTER`,
  artikelen `Article N.` / `Section N.`;
* de Revised Penal Code: `PRELIMINARY TITLE`, `BOOK`, `TITLE`, `CHAPTER`,
  artikelen `Article N.`;
* de Rules of Court: `RULE 1 GENERAL PROVISIONS` met per rule opnieuw
  `Section N.` (nummer `Rule <n>, Sec. <m>`).

Van een artikel wordt de inleidende cursief/bold titel vóór `.-` of `. -`
het opschrift (bijv. `Definition` of `Title of the Code`); de rest is tekst.
Latere alinea's tot de volgende kop of het volgende artikel horen erbij.
"""
from __future__ import annotations

import re
from datetime import date
from html.parser import HTMLParser

from . import Artikel, Geparseerd
from .http import client

WEB = "https://lawphil.net/"
_URLS = {
    "const1987": "https://lawphil.net/consti/cons1987.html",
    "civil": "https://lawphil.net/statutes/repacts/ra1949/ra_386_1949.html",
    "penal": "https://lawphil.net/statutes/acts/act1930/act_3815_1930.html",
    "corporations": "https://lawphil.net/statutes/repacts/ra2019/ra_11232_2019.html",
    "rules": "https://lawphil.net/courts/rules/am_19-10-20-sc_2019.html",
    "consumer": "https://lawphil.net/statutes/repacts/ra1992/ra_7394_1992.html",
    "ip": "https://lawphil.net/statutes/repacts/ra1997/ra_8293_1997.html",
}
_TITELS = {
    "const1987": "The 1987 Constitution of the Republic of the Philippines",
    "civil": "Civil Code of the Philippines (Republic Act No. 386)",
    "penal": "Revised Penal Code (Act No. 3815)",
    "corporations": "Revised Corporation Code of the Philippines (Republic Act No. 11232)",
    "rules": "Rules of Court (A.M. No. 19-10-20-SC, 2019)",
    "consumer": "Consumer Act of the Philippines (Republic Act No. 7394)",
    "ip": "Intellectual Property Code of the Philippines (Republic Act No. 8293)",
}
_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param",
         "source", "track", "wbr"}


def _norm(t: str) -> str:
    return re.sub(r"\s+", " ", t.replace("\xa0", " ")).strip()


def _decode(data: bytes) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


class _Blok:
    __slots__ = ("tag", "attrs", "delen")

    def __init__(self, tag: str, attrs: dict) -> None:
        self.tag, self.attrs, self.delen = tag, attrs, []

    def tekst(self) -> str:
        return _norm("".join(self.delen))


class _Lezer(HTMLParser):
    """Verzamelt de `<p>`-blokken (en `<li>`) met hun attributen; scripts en stijlen vallen weg."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blokken: list[_Blok] = []
        self._blok: _Blok | None = None
        self._skip = 0
        self._skip_tag = ""

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): v or "" for k, v in attrs}
        if tag in ("script", "style"):
            self._skip += 1
            self._skip_tag = tag
            return
        if self._skip:
            if tag not in _VOID:
                self._skip += 1
            return
        if tag in ("p", "li"):
            self._sluit()
            self._blok = _Blok(tag, a)
        elif tag == "div" and self._blok is None:
            # kopblokken buiten een <p> (zelden bij LawPhil)
            return
        elif tag == "br" and self._blok is not None:
            self._blok.delen.append(" ")

    def handle_startendtag(self, tag, attrs):
        if tag == "br" and self._blok is not None:
            self._blok.delen.append(" ")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            if self._skip:
                self._skip -= 1
            return
        if self._skip:
            if tag not in _VOID:
                self._skip -= 1
            return
        if tag in ("p", "li"):
            self._sluit()

    def handle_data(self, data):
        if self._skip:
            return
        if self._blok is not None:
            self._blok.delen.append(data)

    def _sluit(self) -> None:
        if self._blok is not None:
            t = self._blok.tekst()
            if t:
                self.blokken.append(self._blok)
            self._blok = None

    def close(self) -> None:
        super().close()
        self._sluit()


_ART = re.compile(r"^(Article|Section)\s+(\d+[A-Za-z]*)\s*\.\s*(.*)$", re.I | re.S)
_KOP = {
    "PRELIMINARY TITLE": 0,
    "BOOK": 1,
    "TITLE": 2,
    "ARTICLE": 1,
    "CHAPTER": 3,
    "SOLE CHAPTER": 3,
    "RULE": 1,
    "PART": 1,
}


def _kop_soort(t: str) -> tuple[int | None, str]:
    """(rang, label) voor een gecentreerde kop; `None` als het geen kop is."""
    t = t.strip()
    if not t:
        return None, ""
    for kern, rang in _KOP.items():
        if kern == "ARTICLE":
            m = re.match(r"^ARTICLE\s+([IVXLC]+)\b", t)
            if m:
                return rang, m.group(1)
        elif kern == "RULE":
            if re.match(r"^RULE\s+\d+\b", t):
                m = re.match(r"^RULE\s+(\d+)", t)
                return rang, m.group(1)
        elif kern == "PRELIMINARY TITLE":
            if t == "PRELIMINARY TITLE":
                return rang, ""
        elif re.match(rf"^{kern}\b", t):
            m = re.match(rf"^{kern}\s+([IVXLC\d]+)", t)
            return rang, (m.group(1) if m else "")
    if t == "PREAMBLE":
        return 0, "PREAMBLE"
    return None, ""


def _is_subkop(t: str) -> bool:
    """Korte, volledig in kapitalen gecentreerde regel (onderkop, bijv. STATE POLICIES)."""
    letters = [c for c in t if c.isalpha()]
    return bool(t) and len(t) <= 150 and len(letters) >= 3 and all(c.isupper() for c in letters)


def _opschrift_en_tekst(rest: str) -> tuple[str | None, str]:
    """`Title of the Code. - This Code ...` of `Definition.-Acts ...`; anders geen opschrift."""
    m = re.match(r"^(.{1,120}?)\.\s*[-—–]\s*(.+)$", rest, re.S)
    if m:
        return _norm(m.group(1)), _norm(m.group(2))
    return None, _norm(rest)


def parse(data: bytes | str, wet_id: str, bron_url: str | None = None,
          titel: str | None = None) -> Geparseerd:
    html = data if isinstance(data, str) else _decode(data)
    lezer = _Lezer()
    lezer.feed(html)
    lezer.close()
    blokken = lezer.blokken

    const_mode = False
    rules_mode = False
    artikel_label = ""
    rule_label = ""
    koppen: dict[int, str] = {}
    laatste_kop = False
    artikelen: list[Artikel] = []
    huidig: dict | None = None

    def pad() -> str | None:
        return " › ".join(koppen[n] for n in sorted(koppen)) or None

    def sluit() -> None:
        nonlocal huidig
        if huidig is not None:
            tekst = "\n\n".join(p for p in huidig["delen"] if p)
            if tekst:
                artikelen.append(Artikel(nummer=huidig["nummer"], tekst=tekst,
                                         opschrift=huidig["opschrift"], pad=huidig["pad"]))
            huidig = None

    def voeg(tekst: str) -> None:
        if huidig is None:
            return
        if tekst:
            huidig["delen"].append(tekst)

    # De Rules of Court beginnen na een resolutie; neem de laatste RULE 1-kop als begin.
    start = 0
    rule_cols = [i for i, b in enumerate(blokken) if _kop_soort(b.tekst())[1] and b.tekst().upper().startswith("RULE 1 ")]
    if rule_cols:
        start = rule_cols[-1]

    for b in blokken[start:]:
        t = b.tekst()
        if not t:
            continue
        a = b.attrs
        center = "center" in (a.get("align") or "").lower() or "center" in (a.get("style") or "").lower()
        klasse = (a.get("class") or "").lower().split()
        kopachtig = center or "cb" in klasse or "c" in klasse
        rang, label = _kop_soort(t) if kopachtig else (None, "")
        if rang is not None:
            sluit()
            if t.upper().startswith("ARTICLE ") and label:
                const_mode = True
            if t.upper().startswith("RULE ") and label:
                rules_mode = True
            if label and t.upper().startswith("ARTICLE "):
                artikel_label = label
            elif label and t.upper().startswith("RULE "):
                rule_label = label
            if t.upper() == "PREAMBLE":
                koppen = {}
                huidig = {"nummer": "Preamble", "opschrift": None, "pad": "PREAMBLE", "delen": []}
                laatste_kop = False
                continue
            koppen = {n: k for n, k in koppen.items() if n < rang}
            koppen[rang] = t
            laatste_kop = True
            if const_mode and t.upper().startswith("ARTICLE ") and label:
                # Artikelen zonder eigen secties (bijv. Artikel I) krijgen het artikelnummer als nummer;
                # komt er wel een Section, dan vervangt die dit lege voorlopige artikel.
                huidig = {"nummer": label, "opschrift": None, "pad": pad(), "delen": []}
            continue
        if kopachtig and _is_subkop(t):
            if laatste_kop and koppen:
                hoogste = max(koppen)
                koppen[hoogste] = f"{koppen[hoogste]} · {t}"
            else:
                nieuw = (max(koppen) + 1) if koppen else 0
                koppen[nieuw] = t
            laatste_kop = True
            continue
        laatste_kop = False
        m = _ART.match(t)
        if m:
            soort, nummer, rest = m.group(1).lower(), m.group(2), m.group(3)
            if const_mode and huidig is not None and huidig["nummer"] == artikel_label and not huidig["delen"]:
                huidig = None
            else:
                sluit()
            if const_mode:
                nummer = f"{artikel_label}, Sec. {nummer}" if artikel_label else nummer
            elif rules_mode:
                nummer = f"Rule {rule_label}, Sec. {nummer}" if rule_label else nummer
            opschrift, tekst = _opschrift_en_tekst(rest)
            huidig = {"nummer": nummer, "opschrift": opschrift, "pad": pad(), "delen": [tekst] if tekst else []}
            continue
        voeg(t)

    sluit()
    return Geparseerd(wet_id=wet_id, titel=titel or _TITELS.get(wet_id, wet_id),
                      versie="online" if not bron_url else _versie(html, wet_id),
                      bron_url=bron_url or _URLS.get(wet_id), artikelen=artikelen,
                      ruw=html.encode("utf-8"), ruw_extensie="html", stijl="Art")


def _versie(html: str, wet_id: str) -> str:
    # LawPhil geeft geen consolidatiedatum; een vaste datum per pagina voorkomt een nieuwe versie per nacht.
    return "2026-12-21"


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = _URLS.get(wet_id)
    if not url:
        raise ValueError(f"Onbekende LawPhil-wet {wet_id}")
    with client(timeout=120.0) as c:
        r = c.get(url)
        r.raise_for_status()
    return parse(r.content, wet_id, url, titel)

"""UNCITRAL: verdragen en modelwetten met Engelstalige pdf-tekst op uncitral.un.org.

De tekstpagina (`/en/...`) linkt naar de pdf; daar staat de tekst zelf. robots.txt sluit de tekst- en pdf-paden niet
uit (nagekeken 24-12-2026). De pdf's zijn boekjes: eerst een inhoudsopgave en vaak een resolutie, dan de tekst, dan een
toelichting die per artikel dezelfde koppen gebruikt. Daarom leest `_regels` ook het lettertype:

* kleiner dan de broodtekst (voetnoten, nootcijfers, kopregels) valt weg;
* een regel die grotendeels in een ander lettertype staat dan de broodtekst is een kop. Alleen zo'n regel kan een artikel
  openen; een zin die toevallig met "Article 7" begint, doet dat niet.

De tekst begint bij het eerste artikel 1 waar echte tekst onder staat (in de inhoudsopgave staat er niets onder) en
stopt bij de slotformule, een toelichting of een nieuw artikel 1. De titel komt uit het register.
"""
from __future__ import annotations

import io
import re
from collections import Counter
from math import hypot
from urllib.parse import urljoin

from pypdf import PdfReader

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://uncitral.un.org"
PADEN: dict[str, str] = {
    "cisg": "/en/texts/salegoods/conventions/sale_of_goods/cisg",
    "limitation": "/en/texts/salegoods/conventions/limitation_period_international_sale_of_goods",
    "electronic-communications": "/en/texts/ecommerce/conventions/electronic_communications",
    "rotterdam-rules": "/en/texts/transportgoods/conventions/rotterdam_rules",
    "new-york-convention": "/en/texts/arbitration/conventions/foreign_arbitral_awards",
    "singapore-mediation": "/en/texts/mediation/conventions/international_settlement_agreements",
    "judicial-sale-ships": "/en/judicialsaleofships",
    "model-arbitration": "/en/texts/arbitration/modellaw/commercial_arbitration",
    "model-cross-border-insolvency": "/en/texts/insolvency/modellaw/cross-border_insolvency",
    "model-electronic-commerce": "/en/texts/ecommerce/modellaw/electronic_commerce",
    "model-electronic-signatures": "/en/texts/ecommerce/modellaw/electronic_signatures",
    "model-secured-transactions": "/en/texts/securityinterests/modellaw/secured_transactions",
    "model-electronic-transferable-records": "/en/texts/ecommerce/modellaw/electronic_transferable_records",
}
VERSIES: dict[str, str] = {
    "cisg": "1980-04-11",
    "limitation": "1974-06-14",
    "electronic-communications": "2005-11-23",
    "rotterdam-rules": "2008-12-11",
    "new-york-convention": "1958-06-10",
    "singapore-mediation": "2018-12-20",
    "judicial-sale-ships": "2022-12-07",
    "model-arbitration": "2006-12-07",
    "model-cross-border-insolvency": "1997-05-30",
    "model-electronic-commerce": "1996-06-12",
    "model-electronic-signatures": "2001-07-05",
    "model-secured-transactions": "2016-11-23",
    "model-electronic-transferable-records": "2017-07-13",
}

_ARTIKEL = re.compile(r"^Article\s+(\d+(?:\s+(?:bis|ter|[A-Z])(?=[.\s]|$))?|[IVXLC]+)(?=[.,\s*]|$)[.,*\s]*(.*)$")
_NIVEAUS = (re.compile(r"^part\b", re.I), re.compile(r"^chapter\b", re.I), re.compile(r"^section\b", re.I))
_ONDERDEEL = re.compile(r"^(?:Option|Variant|Alternative)\s+(?:[IVX]+|[A-Z]|\d+)\b")
_SLOT = re.compile(
    r"^(?:[IVX]+\.\s+)?(?:Explanatory\s+note|Resolution\s+adopted|General\s+Assembly\s+resolution|Guide\s+to\s+Enactment|Part\s+two\b(?!\.)|"
    r"IN\s+WITNESS\s+WHEREOF|\*?\d{6,}\*?$|DONE\s+(?:at|in)\b)", re.I)
_ALINEA = re.compile(r"^(?:\(\d+[a-z]?\)|\d+\.|\([ivxlcdm]+\)|\(([a-z])\1?\)|[a-z]\))\s")
_PDF = re.compile(r"""href\s*=\s*["']([^"']+\.pdf(?:\?[^"']*)?)["']""", re.IGNORECASE)


def _schoon(t: str) -> str:
    t = re.sub(r"([ﬁﬂ])\s?", r"\1", t).replace("ﬁ", "fi").replace("ﬂ", "fl")  # "deﬁ nition"
    t = re.sub(r"(?<=[A-Za-z.,;:)])\*+(?=\s|$)", "", t)  # verwijzing naar een voetnoot
    t = re.sub(r"(?<=[a-z\]…])([.;\]]{0,2})\d{1,2}(?=\s|$)", r"\1", t)
    t = re.sub(r"^\(\s+(?=[a-z]{1,2}\))", "(", t.lstrip())  # "( f) "
    return re.sub(r"\s+", " ", t.replace("\xa0", " ").replace("\u200b", "").replace("\xad", "")).strip()


def _pdf_link(html: str, pagina_url: str) -> str:
    """De Engelstalige pdf-link op de tekstpagina (anders de eerste pdf-link).

    De pagina van het CISG noemt eerst de *Digest*: de verdragstekst met rechtspraak ertussen. Die slaan we over."""
    links = [u for m in _PDF.finditer(html) if "digest" not in (u := urljoin(pagina_url, m.group(1))).lower()]
    if not links:
        raise ValueError(f"geen pdf-link op {pagina_url}")
    for link in links:
        naam = link.rsplit("/", 1)[-1].lower()
        if "_e_" in naam or "_e." in naam or "english" in naam or "/en/" in link.lower():
            return link
    return links[0]


KOP, BEGIN = "kop", "begin"


def _regels(data: bytes) -> list[tuple[str, str]]:
    """De regels van de pdf met per regel `KOP` (begint in een ander lettertype dan de broodtekst en staat er grotendeels in),
    `BEGIN` (begint er alleen in) of een lege tekst."""
    paginas: list[list[tuple[str, tuple[str, float]]]] = []
    letters: list[Counter[tuple[str, float]]] = []
    for pagina in PdfReader(io.BytesIO(data)).pages:
        stukken: list[tuple[str, tuple[str, float]]] = []

        def bezoek(tekst, cm, tm, font, corps, stukken=stukken):
            naam = str((font or {}).get("/BaseFont", "")).rsplit("+", 1)[-1].lstrip("/")
            stukken.append((tekst, (naam, round(corps * hypot(tm[0], tm[1]) * hypot(cm[0], cm[1]), 1))))

        pagina.extract_text(visitor_text=bezoek)
        paginas.append(stukken)
        letters.append(Counter())
        for tekst, letter in stukken:
            letters[-1][letter] += len(tekst.strip())
    uit: list[tuple[str, str]] = []
    for i, stukken in enumerate(paginas):
        # de toelichting kan een andere letter hebben dan de tekst zelf: tel alleen deze bladzijde en haar buren
        (gewoon, corps), _ = sum(letters[max(0, i - 1):i + 2], Counter({("", 1.0): 1})).most_common(1)[0]
        regel, gewone, andere, eerst = "", 0, 0, False
        for tekst, (naam, grootte) in [*stukken, ("\n", (gewoon, corps))]:
            for n, deel in enumerate(tekst.split("\n")):
                if n:
                    if _schoon(regel):
                        t = _schoon(regel)
                        if (hoofd := re.sub(r"[^A-Za-z]", "", t)) and len(hoofd) > 6 and sum(c.isupper() for c in hoofd) > 0.7 * len(hoofd):
                            t, eerst, gewone = t.upper(), True, 0  # "CHAPTER II. ...", soms in dezelfde letter als de tekst
                            andere = 1
                        if not re.fullmatch(r"\d{1,3}", t):  # paginanummer
                            uit.append((t, "" if not eerst else KOP if andere > gewone or t.startswith("Article ") else BEGIN))
                    regel, gewone, andere, eerst = "", 0, 0, False
                if deel.strip() and grootte < corps * 0.93:
                    continue  # voetnoot, nootcijfer of kopregel
                regel += deel
                if not deel.strip():
                    continue
                if naam == gewoon and grootte < corps * 1.05:
                    gewone += len(deel.strip())
                else:
                    eerst = eerst or not gewone
                    andere += len(deel.strip())
    return uit


class _Uncitral:
    """Regel voor regel door de pdf-tekst van één UNCITRAL-instrument."""

    def __init__(self) -> None:
        self.artikelen: list[Artikel] = []
        self._pad: list[tuple[int, str]] = []
        self._huidig: Artikel | None = None
        self._paras: list[str] = []
        self._koppen: list[str] = []  # koppen sinds de laatste broodtekst, nog niet geplaatst
        self._opschrift = False  # de volgende kopregels horen bij het opschrift van het lopende artikel
        self._nieuw_onderdeel = False  # de laatste alinea is alleen "Option A"
        self._reeks = ""  # voorvoegsel voor artikelen van een regeling die in een ander artikel staat
        self.klaar = False

    def regel(self, t: str, letter: str) -> None:
        kop = letter == KOP
        if self._opschrift and (o := self._huidig.opschrift):  # een invulplek in het opschrift staat in gewone letters
            kop = kop or letter == BEGIN or o.count("[") > o.count("]") or bool(re.search(r"\b(?:of|the|under)$", o))
        if self.klaar:
            return
        if self._begonnen() and _SLOT.match(t):
            if self._echt():
                self.klaar = True
            else:
                self._opnieuw()
        elif kop and (m := _ARTIKEL.match(t)):
            self._open(re.sub(r"\s+", " ", m.group(1)), m.group(2))
        elif kop and self._opschrift and not self._is_groep(t) and not _ONDERDEEL.match(t):
            self._huidig.opschrift = _lijm(self._huidig.opschrift or "", t)
        elif kop:
            self._opschrift = False
            midden_in_zin = self._paras and not self._koppen and not re.search(r"[.:;,\])”]$", self._paras[-1])
            if self._paras and _ALINEA.match(t) or midden_in_zin and not self._is_groep(t) and not _ONDERDEEL.match(t):
                self._voeg(t)  # cursieve woorden in de tekst
            else:
                self._koppen.append(t)
        elif re.search(r"[^\W\d_]", t) or self._begonnen():
            self._opschrift = False
            if any(map(self._is_groep, self._koppen)):  # de titel boven het boekje
                self._koppen = []
            for k in self._koppen:  # geen artikel erna: een kop binnen het artikel ("Option A")
                if _ONDERDEEL.match(k):
                    self._paras.append(k)
                    self._nieuw_onderdeel = True
                else:
                    self._voeg(k)
            self._koppen = []
            self._voeg(t)

    def _begonnen(self) -> bool:
        return bool(self.artikelen) or bool(self._huidig and self._paras)

    def _echt(self) -> bool:
        """Of wat er staat bij artikel 1 begon; anders is het een restje van de inhoudsopgave."""
        return (self.artikelen or [self._huidig])[0].nummer in ("1", "I")

    def _opnieuw(self) -> None:
        self.artikelen, self._huidig, self._paras, self._pad, self._koppen, self._opschrift = [], None, [], [], [], False

    @staticmethod
    def _is_groep(t: str) -> bool:
        return any(n.match(t) for n in _NIVEAUS)

    def _open(self, nummer: str, rest: str) -> None:
        if nummer in ("1", "I") and self._begonnen() and not self._echt():
            self._opnieuw()
        elif nummer in ("1", "I") and self._begonnen():
            if any("Model Registry Provisions" in k for k in self._koppen):
                self._reeks = "MRP "  # modelwet zekerheden: de registerregeling staat met eigen nummers in artikel 28
            else:
                self.klaar = True  # de toelichting begint weer bij artikel 1
                return
        if self._reeks and any(_NIVEAUS[1].match(k) for k in self._koppen):
            self._reeks = ""
        nummer = self._reeks + nummer
        if self._huidig is not None and self._huidig.nummer == nummer:  # tweede variant van hetzelfde artikel ("Option II")
            self._paras.append(" · ".join([*self._koppen, rest] if rest else self._koppen))
            self._koppen, self._opschrift, self._nieuw_onderdeel = [], False, True
            return
        variant = [k for k in self._koppen if _ONDERDEEL.match(k)]
        self._sluit()
        self._groepen([k for k in self._koppen if k not in variant])
        self._pad = [p for p in self._pad if not re.search(r"UNCITRAL Model Law|^CONVENTION", p[1])]  # de titel van de wet zelf
        self._koppen = []
        self._huidig = Artikel(nummer=nummer, tekst="", opschrift=rest or None, pad=" › ".join(k for _, k in self._pad) or None)
        self._paras = variant
        self._opschrift = self._nieuw_onderdeel = True

    def _groepen(self, koppen: list[str]) -> None:
        """Delen, hoofdstukken en afdelingen boven een artikel. Een kop over twee regels wordt één kop."""
        vorige = None
        for k in koppen:
            niveau = next((i for i, n in enumerate(_NIVEAUS) if n.match(k)), None)
            nieuw = niveau is not None or vorige is None or re.match(r"^[A-Z]\.\s", k) or (k.isupper() and not vorige.isupper())
            if not nieuw:  # tweede regel van dezelfde kop
                self._pad[-1] = (self._pad[-1][0], _lijm(self._pad[-1][1], k))
                continue
            niveau = len(_NIVEAUS) if niveau is None else niveau
            self._pad = [p for p in self._pad if p[0] < niveau] + [(niveau, k)]
            vorige = k

    def _voeg(self, t: str) -> None:
        if not self._paras or _ALINEA.match(t) or (_ONDERDEEL.match(self._paras[-1]) and self._nieuw_onderdeel):
            self._paras.append(t)
        else:
            self._paras[-1] = _lijm(self._paras[-1], t)
        self._nieuw_onderdeel = bool(_ONDERDEEL.fullmatch(t))

    def _sluit(self) -> None:
        if self._huidig is not None and self._paras:
            self._huidig.tekst = "\n\n".join(self._paras)
            if self._huidig.opschrift:
                self._huidig.opschrift = self._huidig.opschrift.rstrip(".")
            self.artikelen.append(self._huidig)
        self._huidig, self._paras = None, []


_STREEPJE = re.compile(r"\b(?:non|deposit|deferred|swap|twenty|thirty|forty)-$", re.I)  # "non-main", "deposit-taking": hoort bij het woord


def _lijm(a: str, b: str) -> str:
    """Twee regels aan elkaar; een afgebroken woord wordt weer één woord."""
    if len(a) > 1 and a[-1] == "-" and a[-2].isalpha() and b[:1].islower():
        return (a if _STREEPJE.search(a) else a[:-1]) + b
    return f"{a} {b}".strip()


# De pdf van de modelwet zekerheden geeft de ligatuur "fi" in de broodtekst als "f" ("specifed", "feld").
_FI = re.compile(r"((?:[tcdlr]i|is)f)(?=ed\b|ers?\b|es\b|c|able)|(benef)(?=[tc])|(\bf)(?=elds?\b|nanc|xed|rst|ts\b)", re.I)


# In de pdf van de Rotterdam Rules staat in een paar woorden een losse spatie.
_LOS = {"F or": "For", "f or": "for", "An y": "Any", "ne gotiable": "negotiable", "w ithout": "without", "re gional": "regional"}


def _herstel_regel(t: str, wet_id: str) -> str:
    if wet_id == "new-york-convention":  # een punt waar een spatie hoort, en ".." waar een punt hoort
        t = re.sub(r"\s*\.", " ", t.replace("..", "\0")).replace("\0", ". ")
        return re.sub(r"\s+(?=[.,;:])|(?<=,)\.", "", _schoon(t))
    return t


def _herstel(t: str, wet_id: str) -> str:
    """Bekende fouten in de tekstlaag, op de hele tekst van een artikel (een woord kan over twee regels staan)."""
    if wet_id == "new-york-convention":  # aan het eind van een regel staat soms ook ".." zonder dat de zin uit is
        t = re.sub(r"\.(?= [a-z])", "", t)
        return re.sub(r"\b(the|of|and|or|to|in|under|by)\.(?= )", r"\1", t)
    if wet_id == "model-secured-transactions":
        return _FI.sub(lambda m: m.group(0) + "i", t)
    if wet_id == "rotterdam-rules":
        return re.sub(rf"\b(?:{'|'.join(_LOS)})\b", lambda m: _LOS[m.group(0)], t)
    return t


def lees(regels: list[tuple[str, str]]) -> list[Artikel]:
    p = _Uncitral()
    for t, kop in regels:
        p.regel(t, kop)
    p._sluit()
    return p.artikelen


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    artikelen = lees([(_herstel_regel(t, wet_id), kop) for t, kop in _regels(data)])
    for a in artikelen:
        a.tekst = _herstel(a.tekst, wet_id)
        a.opschrift = _herstel(a.opschrift, wet_id) if a.opschrift else None
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=VERSIES.get(wet_id, "onbekend"),
                      bron_url=bron_url or (BASIS + PADEN[wet_id] if wet_id in PADEN else None),
                      artikelen=artikelen, ruw=data, ruw_extensie="pdf", stijl="Art")


def _haal(url: str) -> bytes:
    with client(timeout=180.0) as c:
        r = c.get(url)
        r.raise_for_status()
        return r.content


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    if wet_id not in PADEN:
        raise ValueError(f"Onbekende UNCITRAL-tekst {wet_id}")
    pagina = BASIS + PADEN[wet_id]
    html = _haal(pagina).decode("utf-8", "replace")
    pdf_url = _pdf_link(html, pagina)
    return parse(_haal(pdf_url), wet_id, bron_url=pdf_url, titel=titel)

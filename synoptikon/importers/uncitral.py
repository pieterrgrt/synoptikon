"""UNCITRAL: verdragen en modelwetten met Engelstalige pdf-tekst op uncitral.un.org.

De tekstpagina (`/en/texts/...`) linkt naar de pdf; daar staat de tekst zelf. robots.txt sluit de tekst- en
pdf-paden niet uit (nagekeken 17-12-2026). De pdf's worden met `pdftekst` uitgelezen en hier opgeschoond:
vaste kop- en voetregels (VN-kop, documentsymbool, paginanummer, publicatiecode) vallen weg. Een regel die met
`Article N` begint opent een artikel (het opschrift na de punt of het streepje als dat er is); hoofdstuk- en
deelkoppen worden het `pad` van de artikelen erna. Alles vóór het eerste artikel valt weg; vanaf een
toelichting (Explanatory note) of resolutie na het laatste artikel stoppen we. De titel komt uit het register.
"""
from __future__ import annotations

import re
from urllib.parse import urljoin

from . import Artikel, Geparseerd, pdftekst
from .http import client

BASIS = "https://uncitral.un.org"
PADEN: dict[str, str] = {
    "cisg": "/en/texts/salegoods/conventions/sale_of_goods/cisg",
    "limitation": "/en/texts/salegoods/conventions/limitation_period_international_sale_of_goods",
    "electronic-communications": "/en/texts/ecommerce/conventions/electronic_communications",
    "rotterdam-rules": "/en/texts/transportgoods/conventions/rotterdam_rules",
    "new-york-convention": "/en/texts/arbitration/conventions/foreign_arbitral_awards",
    "singapore-mediation": "/en/texts/mediation/conventions/international_settlement_agreements",
    "judicial-sale-ships": "/en/texts/transportgoods/conventions/judicial_sale_of_ships",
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

_ARTIKEL = re.compile(r"^Article\s+([0-9]+[a-z]?|[IVXLC]+)\.?\s*(.*)$")
_KOP = re.compile(r"^(?:PART|Part|CHAPTER|Chapter)\b")
_STOP = re.compile(
    r"^(?:Explanatory\s+[Nn]otes?|EXPLANATORY\s+NOTES?|Resolution\s+adopted|RESOLUTION\s+ADOPTED|"
    r"General Assembly\s+resolution|IN WITNESS WHEREOF|DONE\s+(?:at|in)\b|Done\s+(?:at|in)\b)"
)
_KOPVOET = re.compile(
    r"^(?:United Nations|UNITED NATIONS|A/CN\.9/\S+|V\.\d{2}-\d+(?:\s.*)?|\d{2}-\d{5}(?:\s.*)?|\d{1,3})$"
)
_ALINEA = re.compile(r"^(?:\(\d+[a-z]?\)|\d+\.|\([ivxlcdm]+\)|\([a-z]\)|[a-z]\))\s")
_PDF = re.compile(r"""href\s*=\s*["']([^"']+\.pdf(?:\?[^"']*)?)["']""", re.IGNORECASE)


def _schoon(t: str) -> str:
    return re.sub(r"\s+", " ", t.replace("\xa0", " ").replace("\u200b", "")).strip()


def _pdf_link(html: str, pagina_url: str) -> str:
    """De Engelstalige pdf-link op de tekstpagina (anders de eerste pdf-link)."""
    links = [urljoin(pagina_url, m.group(1)) for m in _PDF.finditer(html)]
    if not links:
        raise ValueError(f"geen pdf-link op {pagina_url}")
    for link in links:
        naam = link.rsplit("/", 1)[-1].lower()
        if "_e_" in naam or "_e." in naam or "english" in naam or "/en/" in link.lower():
            return link
    return links[0]


class _Uncitral:
    """Regel voor regel door de pdf-tekst van één UNCITRAL-instrument."""

    def __init__(self) -> None:
        self.artikelen: list[Artikel] = []
        self._pad: str | None = None
        self._huidig: Artikel | None = None
        self._paras: list[str] = []
        self.stop = False

    def regel(self, ruw: str) -> None:
        if self.stop:
            return
        t = _schoon(ruw)
        if not t or _KOPVOET.fullmatch(t):
            return
        if self.artikelen and _STOP.match(t):
            self._sluit()
            self.stop = True
            return
        m = _ARTIKEL.match(t)
        if m and len(t) <= 140:
            self._sluit()
            rest = m.group(2).strip()
            opschrift = None
            if rest and not (rest[:1].isdigit() or rest.startswith("(")):
                opschrift = rest.rstrip(".") or None
                rest = ""
            self._huidig = Artikel(nummer=m.group(1), tekst="", opschrift=opschrift, pad=self._pad)
            if rest:
                self._voeg(rest)
            return
        if _KOP.match(t) and len(t) <= 160:
            self._sluit()
            self._pad = t
            return
        if self._huidig is not None:
            self._voeg(t)

    def _voeg(self, t: str) -> None:
        if not self._paras or _ALINEA.match(t):
            self._paras.append(t)
            return
        laatste = self._paras[-1]
        if (len(laatste) > 1 and laatste.endswith("-") and laatste[-2].isalpha()
                and t[:1].islower()):
            self._paras[-1] = laatste[:-1] + t
        else:
            self._paras[-1] = laatste + " " + t

    def _sluit(self) -> None:
        if self._huidig is not None:
            self._huidig.tekst = "\n\n".join(self._paras)
            self.artikelen.append(self._huidig)
        self._huidig, self._paras = None, []


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    p = _Uncitral()
    for pagina in pdftekst.regels(data):
        for regel in pagina:
            p.regel(regel)
            if p.stop:
                break
        if p.stop:
            break
    p._sluit()
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=VERSIES.get(wet_id, "onbekend"),
                      bron_url=bron_url or (BASIS + PADEN[wet_id] if wet_id in PADEN else None),
                      artikelen=p.artikelen, ruw=data, ruw_extensie="pdf", stijl="Art")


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

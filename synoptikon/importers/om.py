"""OM: het Official Gazette / de wettenbank van het Ministerie van Justitie en Juridische Zaken (mjla.gov.om).

`https://www.mjla.gov.om/laws/1/page/<n>` noemt per wet een directe pdf onder
`https://www.mjla.gov.om/images/laws/file/Book<id>.pdf`. Die paden zijn toegestaan door robots.txt (alleen
`/search` en `/statistics` zijn uitgesloten; 23-12-2026) en vallen onder de Oman Open Government Licence.
De pdf's hebben een tekstlaag in het Arabisch; het artikelnummer staat in de kop op zijn kop, als
`') 1 ( المـــادة'`, en de artikelnummers lopen in de hoofdtekst door vanaf 1. De artikelen van het
afkondigingsdecreet vóór de eigenlijke wet (`المــادة الأولـــــى` enz.) slaan we over; de kop van een artikel is
een hele regel met het patroon `) n ( المادة`, zodat verwijzingen in de tekst (`المادة (15)`) geen artikel worden.

De kopindeling (`الكتاب`, `الباب`, `الفصل`, `الفرع`, `القسم`, `الجزء`) wordt als pad bewaard; door de
bidirectionele tekstlaag staat `الفصل` soms omgekeerd (`سل الأولالف`), dat zetten we terug. Paginakop- en
voetregels die op vrijwel elke pagina terugkomen vallen weg. De versie is het hoogste jaartal op de eerste
pagina's (de datum van het laatste wijzigingsbesluit/de afkondiging), anders de datum van vandaag.
"""
from __future__ import annotations

import re
from collections import Counter
from datetime import date

from . import Artikel, Geparseerd, pdftekst
from .http import client

BASIS = "https://www.mjla.gov.om"
PDF_BASIS = BASIS + "/images/laws/file/"
_ARTIKEL = re.compile(r"^\)\s*(\d+)\s*\(\s*(?:الم[ـ\s]*ادة|ادة\s*الم[ـ\s]*)\s*(مكررا)?\s*$")
_PAGINA = re.compile(r"^-\s*\d+\s*-$")
_TATWEEL = re.compile(r"[\u0640\ufffd]+")
_KOPPEN = ((1, "الكتاب"), (1, "الباب"), (2, "الفصل"), (3, "الفرع"), (4, "القسم"), (4, "الجزء"))


def _norm(regel: str) -> str:
    return re.sub(r"\s+", " ", _TATWEEL.sub("", regel)).strip()


def _kop(regel: str) -> tuple[int, str] | None:
    """Kopniveau en schone tekst van een `الكتاب`/`الباب`/`الفصل`/`الفرع`/`القسم`/`الجزء`-regel."""
    n = _norm(regel)
    sq = n.replace(" ", "")
    if sq.startswith("سل") and sq.endswith("الف"):
        # pypdf keert `الفصل` soms om: `سل الأولالف` → `الفصل الأول`.
        return 2, "الفصل " + sq[2:-3].strip()
    for niveau, sleutel in _KOPPEN:
        if sq.startswith(sleutel):
            return niveau, re.sub(r"^ا\s+ل", "ال", n)
    return None


def _versie(paginas: list[list[str]]) -> str:
    tekst = " ".join(regel for pagina in paginas[:3] for regel in pagina)
    jaren = [int(j) for j in re.findall(r"\b(?:19|20)\d{2}\b", tekst)]
    return str(max(jaren)) if jaren else date.today().isoformat()


def _schone_regels(paginas: list[list[str]]) -> list[str]:
    regels = [_norm(regel) for pagina in paginas for regel in pagina]
    regels = [r for r in regels if r]
    telling = Counter(regels)
    herhaald = {r for r, n in telling.items() if len(paginas) >= 6 and n >= max(4, len(paginas) * 3 // 5)}
    return [r for r in regels if not _PAGINA.match(r) and r not in herhaald]


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None,
          versie: str | None = None) -> Geparseerd:
    paginas = pdftekst.regels(data)
    regels = _schone_regels(paginas)
    artikelen: list[Artikel] = []
    koppen: dict[int, str] = {}
    nummer = None
    pad = None
    alineas: list[str] = []
    begonnen = False

    def sluit() -> None:
        nonlocal nummer, pad, alineas
        if nummer is not None:
            tekst = re.sub(r"\s+", " ", " ".join(alineas)).strip()
            if tekst:
                artikelen.append(Artikel(nummer=nummer, tekst=tekst, pad=pad))
        nummer = pad = None
        alineas = []

    i = 0
    while i < len(regels):
        regel = regels[i]
        a = _ARTIKEL.match(regel) if begonnen or _ARTIKEL.match(" ".join(regels[i:i + 1])) else None
        # Vóór het eerste genummerde artikel staan de artikelen van het afkondigingsdecreet; die tellen niet mee.
        if not begonnen:
            a = _ARTIKEL.match(regel)
            if not a:
                i += 1
                continue
            begonnen = True
        if a:
            sluit()
            nummer = a.group(1) + (" مكرر" if a.group(2) else "")
            pad = " › ".join(koppen[k] for k in sorted(koppen)) or None
            i += 1
            continue
        kop = _kop(regel)
        if kop:
            sluit()
            niveau, tekst = kop
            # Een korte volgende regel is de ondertitel van de kop (`الباب` + `أحكام عامة`).
            if i + 1 < len(regels):
                volgende = regels[i + 1]
                if (not _ARTIKEL.match(volgende) and not _kop(volgende) and not _PAGINA.match(volgende)
                        and len(volgende) <= 60 and not volgende.endswith((".", "،"))):
                    tekst = f"{tekst} · {volgende}"
                    i += 1
            koppen = {k: v for k, v in koppen.items() if k < niveau}
            koppen[niveau] = tekst
            i += 1
            continue
        if nummer is not None:
            alineas.append(regel)
        i += 1
    sluit()

    return Geparseerd(
        wet_id=wet_id,
        titel=titel or wet_id,
        versie=versie or _versie(paginas),
        bron_url=bron_url or PDF_BASIS + wet_id + ".pdf",
        artikelen=artikelen,
        ruw=data,
        ruw_extensie="pdf",
    )


def _haal(url: str) -> bytes:
    with client(timeout=300.0) as c:
        r = c.get(url)
        r.raise_for_status()
        return r.content


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = wet_id if wet_id.startswith("http") else PDF_BASIS + wet_id + ".pdf"
    return parse(_haal(url), wet_id, url, titel)


def geldende_wetten() -> set[str]:
    """De Book-ids van alle wetten in de wettenlijst van mjla.gov.om (register voor de dekkingsmeting)."""
    uit: set[str] = set()
    for pagina in range(1, 100):
        data = _haal(f"{BASIS}/laws/1/page/{pagina}")
        tekst = data.decode("utf-8", errors="replace")
        ids = set(re.findall(r"/images/(?:laws|legislation)/file/(Book\d+)\.pdf", tekst))
        if not ids or ids <= uit:
            break
        uit |= ids
    return uit

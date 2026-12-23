"""VA: Governatorato dello Stato della Città del Vaticano (vaticanstate.va), wetten als pdf met tekstlaag.

`https://www.vaticanstate.va/it/stato-e-governo/legislazione-e-normativa/leggi-fondamentali-dello-stato.html?download=N`
geeft de pdf van één document (Joomla/Phoca Download; het deel na `N:` in de adressen op de pagina mag wegblijven).
robots.txt (23-12-2026) verbiedt alleen systeemmappen. De pagina's met wetten staan in `BRONNEN`; nu alleen de Legge
fondamentale van 31 juli 2026 (`315`).

Opbouw: `Titolo I` met de titel op de volgende regel, `Articolo N` zonder opschrift en daarna de alinea's (`1. …`).
Losse cijferregels zijn paginanummers. De versie is de datum in de slotzin (`Dal Vaticano, il 31 luglio 2026`).
"""
from __future__ import annotations

import re
from datetime import date

from . import Artikel, Geparseerd, pdftekst
from .http import client

BASIS = "https://www.vaticanstate.va/it/stato-e-governo/legislazione-e-normativa/{pagina}.html?download={id}"

# id -> (pagina, titel)
BRONNEN: dict[str, tuple[str, str]] = {
    "315": ("leggi-fondamentali-dello-stato", "Legge fondamentale dello Stato della Città del Vaticano (31 luglio 2026)"),
}

_ARTIKEL = re.compile(r"^Articolo\s+(\d+)\s*$")
_TITOLO = re.compile(r"^Titolo\s+([IVXL]+)\s*$")
_MAANDEN = {m: i for i, m in enumerate(
    "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split(), 1)}
_DATUM = re.compile(r"Dal Vaticano,\s+il\s+(\d{1,2})\s+(" + "|".join(_MAANDEN) + r")\s+(\d{4})")
_EINDE = re.compile(r"^(Comando che l.originale|Dal Vaticano,)")


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    regels = [r.strip() for pagina in pdftekst.regels(data) for r in pagina]
    tekst = " ".join(regels)
    m = _DATUM.search(tekst)
    versie = f"{int(m.group(3)):04d}-{_MAANDEN[m.group(2)]:02d}-{int(m.group(1)):02d}" if m else date.today().isoformat()
    artikelen: list[Artikel] = []
    kop: str | None = None
    wacht_kop = False
    nummer = pad = None
    alineas: list[str] = []
    lopend: list[str] = []

    def alinea() -> None:
        if lopend:
            alineas.append(" ".join(lopend))
            lopend.clear()

    def sluit() -> None:
        nonlocal nummer, pad
        alinea()
        if nummer is not None and alineas:
            artikelen.append(Artikel(nummer=nummer, tekst="\n\n".join(alineas), pad=pad))
        nummer = pad = None
        alineas.clear()

    for r in regels:
        if re.fullmatch(r"\d{1,3}", r):
            continue  # paginanummer
        t = _TITOLO.match(r)
        a = _ARTIKEL.match(r)
        if a:
            sluit()
            nummer, pad = a.group(1), kop
        elif t:
            sluit()
            kop, wacht_kop = f"Titolo {t.group(1)}", True
        elif wacht_kop and r and nummer is None:
            kop = f"{kop} – {r}"
            wacht_kop = False
        elif nummer is not None:
            if _EINDE.match(r):
                sluit()  # slotformule, niet meer deel van een artikel
            elif not r:
                alinea()
            elif re.match(r"^\d+\.\s", r):
                alinea()
                lopend.append(r)
            else:
                lopend.append(r)
    sluit()
    gekozen = BRONNEN.get(wet_id)
    return Geparseerd(wet_id=wet_id, titel=titel or (gekozen[1] if gekozen else wet_id), versie=versie,
                      bron_url=bron_url or (BASIS.format(pagina=gekozen[0], id=wet_id) if gekozen else None),
                      artikelen=artikelen, ruw=data, ruw_extensie="pdf")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    """`wet_id`: het downloadnummer in `BRONNEN`, bijv. '315' (Legge fondamentale 2026)."""
    pagina, _ = BRONNEN[wet_id]
    url = BASIS.format(pagina=pagina, id=wet_id)
    with client(timeout=180.0) as c:
        r = c.get(url)
        r.raise_for_status()
    return parse(r.content, wet_id, url, titel)

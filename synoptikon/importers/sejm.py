"""PL: geconsolideerde wetgeving (*tekst jednolity*) uit de ELI-API van de Sejm.

De zoekdienst koppelt een bekendmaking van een geconsolideerde tekst aan de
oorspronkelijke wet. Van die bekendmakingen gebruiken we de nieuwste pdf. De
oorspronkelijke ELI blijft het `wet_id`, zodat een nieuwe consolidatie een
nieuwe versie van dezelfde wet is en geen nieuwe wet.

De gedeelde HTTP-client houdt tussen alle verzoeken aan api.sejm.gov.pl minstens
één seconde. De pagina's worden uitsluitend door `pdftekst` van tekst voorzien;
hier volgen de Sejm-specifieke opschoning en structuurherkenning.
"""
from __future__ import annotations

import json
import re

from . import Artikel, Geparseerd, pdftekst
from .http import client

API = "https://api.sejm.gov.pl/eli/acts"
ZOEK = API + "/search"
ISAP = "https://isap.sejm.gov.pl/isap.nsf/DocDetails.xsp?id="

ZOEKTITELS = {
    "DU/1964/93": "Kodeks cywilny",
    "DU/1964/296": "Kodeks postępowania cywilnego",
    "DU/1964/59": "Kodeks rodzinny",
    "DU/2000/1037": "Kodeks spółek handlowych",
    "DU/1997/553": "Kodeks karny",
    "DU/1997/555": "Kodeks postępowania karnego",
    "DU/1974/141": "Kodeks pracy",
    "DU/2011/432": "Prawo prywatne międzynarodowe",
}

_ART = re.compile(r"^Art\. (\d+[a-z]*(?:\[\d+\])?)\.\s*(.*)$")
_KOP = re.compile(r"^(KSIĘGA|CZĘŚĆ|TYTUŁ|DZIAŁ|Rozdział|Oddział)\b")
_PAGINAKOP = re.compile(r"^Dziennik Ustaw – \d+ – Poz\. \d+$")
_OUDE_PAGINAKOP = re.compile(r"^Dziennik Ustaw Nr \d+ - \d+\s*-$")
_PAGINAVOET = re.compile(r"^Poz\. \d+$")
_VOETNOOT = re.compile(r"^\d+\)\s")
_ALINEA = re.compile(r"^(?:§ \d|\d+\)\s|[a-z]\)\s)")
_RANG = {"KSIĘGA": 0, "CZĘŚĆ": 1, "TYTUŁ": 2, "DZIAŁ": 3, "Rozdział": 4, "Oddział": 5}
_MAANDEN = {
    "stycznia": 1,
    "lutego": 2,
    "marca": 3,
    "kwietnia": 4,
    "maja": 5,
    "czerwca": 6,
    "lipca": 7,
    "sierpnia": 8,
    "września": 9,
    "października": 10,
    "listopada": 11,
    "grudnia": 12,
}
_PEILDATUM = re.compile(
    r"z\s+uwzględnieniem\s+stanu\s+prawnego\s+na\s+dzień\s+"
    r"(\d{1,2})\s+(" + "|".join(_MAANDEN) + r")\s+(\d{4})\s+r\."
)


def _haal(url: str, **params) -> bytes:
    """Eén API-antwoord; aparte functie maakt de netwerkgrens in tests klein."""
    with client(timeout=180.0) as c:
        r = c.get(url, params=params or None)
        r.raise_for_status()
        return r.content


def laatste_tekst_jednolity(eli: str) -> str | None:
    """ELI van de nieuwste bekendmaking van een tekst jednolity voor `eli`."""
    zoektitel = ZOEKTITELS.get(eli)
    if zoektitel is None:
        return None
    antwoord = json.loads(_haal(ZOEK, title=zoektitel, type="Obwieszczenie", limit=500))
    treffers = []
    for item in antwoord.get("items", []):
        verwijzingen = item.get("references", {}).get("Tekst jednolity dla aktu", [])
        if any(v.get("id") == eli for v in verwijzingen):
            treffers.append(item)
    if not treffers:
        return None
    return max(treffers, key=lambda item: (item["year"], item["pos"]))["ELI"]


def _nummer(nummer: str) -> str:
    """pypdf zet een superscript tussen blokhaken; de citeervorm gebruikt ^."""
    return re.sub(r"\[(\d+)\]", r"^\1", nummer)


def _isap_url(eli: str, address: str | None = None) -> str | None:
    if address is None:
        try:
            uitgever, jaar, positie = eli.strip("/").split("/")
            address = f"W{uitgever}{jaar}{int(positie):07d}"
        except (ValueError, TypeError):
            return None
    return ISAP + address


def _schone_pagina(pagina: list[str]) -> list[str]:
    """Verwijder één voetnootstaart vóór de lege regels verdwijnen."""
    einde = len(pagina)
    for i in range(len(pagina) - 1):
        if not pagina[i].strip() and _VOETNOOT.match(pagina[i + 1]):
            einde = i
            break
    return [regel.strip() for regel in pagina[:einde]
            if regel.strip() and not _PAGINAKOP.fullmatch(regel.strip())
            and not _OUDE_PAGINAKOP.fullmatch(regel.strip())
            and not _PAGINAVOET.fullmatch(regel.strip())]


def _versie(eerste_pagina: list[str]) -> str | None:
    m = _PEILDATUM.search("\n".join(eerste_pagina))
    if not m:
        return None
    dag, maand, jaar = m.groups()
    return f"{int(jaar):04d}-{_MAANDEN[maand]:02d}-{int(dag):02d}"


def _tekst(regels: list[str]) -> str:
    uit = ""
    for regel in regels:
        if not uit:
            uit = regel
        elif (len(uit) > 1 and uit.endswith("-") and uit[-2].isalpha()
              and regel[0].islower()):
            uit = uit[:-1] + regel
        elif _ALINEA.match(regel):
            uit += "\n\n" + regel
        else:
            uit += " " + regel
    return uit


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None,
          versie: str | None = None) -> Geparseerd:
    paginas = pdftekst.regels(data)
    gevonden_versie = _versie(paginas[0]) if paginas else None
    regels = [regel for pagina in paginas for regel in _schone_pagina(pagina)]

    bijlagen = [i for i, regel in enumerate(regels) if regel.startswith("Załącznik do obwieszczenia")]
    if bijlagen:
        regels = regels[bijlagen[0]:]
    else:
        eerste = next((i for i, regel in enumerate(regels) if _ART.match(regel)), len(regels))
        regels = regels[eerste:]

    artikelen: list[Artikel] = []
    stapel: list[tuple[int, str]] = []
    nummer: str | None = None
    tekstregels: list[str] = []
    pad: str | None = None

    def beëindig() -> None:
        nonlocal nummer, tekstregels, pad
        if nummer is not None:
            artikelen.append(Artikel(nummer=nummer, tekst=_tekst(tekstregels), pad=pad))
        nummer, tekstregels, pad = None, [], None

    i = 0
    while i < len(regels):
        regel = regels[i]
        art = _ART.match(regel)
        kop = _KOP.match(regel)
        if art:
            beëindig()
            nummer = _nummer(art.group(1))
            tekstregels = [art.group(2)] if art.group(2) else []
            pad = " › ".join(tekst for _, tekst in stapel) or None
        elif kop:
            beëindig()
            soort = kop.group(1)
            while stapel and stapel[-1][0] >= _RANG[soort]:
                stapel.pop()
            tekst = regel
            if i + 1 < len(regels):
                volgende = regels[i + 1]
                # In het KC is CZĘŚĆ OGÓLNA de ondertitel van KSIĘGA PIERWSZA,
                # niet een eigen padniveau; andere koppen krijgen alleen een
                # niet-kopregel als naam.
                ondertitel = soort == "KSIĘGA" and volgende.startswith("CZĘŚĆ")
                if (ondertitel or not _KOP.match(volgende)) and not _ART.match(volgende):
                    tekst += " · " + volgende
                    i += 1
            stapel.append((_RANG[soort], tekst))
        elif nummer is not None:
            tekstregels.append(regel)
        i += 1
    beëindig()

    return Geparseerd(
        wet_id=wet_id,
        titel=titel or wet_id,
        versie=gevonden_versie or versie or "",
        bron_url=bron_url or _isap_url(wet_id),
        artikelen=artikelen,
        ruw=data,
        ruw_extensie="pdf",
        stijl="Art",
    )


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    """Haal de nieuwste consolidatie op onder de ELI van de oorspronkelijke wet."""
    tekst_eli = laatste_tekst_jednolity(wet_id) or wet_id
    metadata = json.loads(_haal(f"{API}/{tekst_eli}"))
    pdf = _haal(f"{API}/{tekst_eli}/text.pdf")
    return parse(
        pdf,
        wet_id,
        bron_url=_isap_url(tekst_eli, metadata.get("address")),
        titel=titel or metadata.get("title"),
        versie=metadata.get("announcementDate"),
    )

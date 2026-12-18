"""ID: oorspronkelijke Undang-Undang als pdf (*salinan*) van JDIH Kemensetneg.

De pdf's zijn geen geconsolideerde teksten. `setneg_register` levert de metadata en
bestandsnaam; dit module bouwt daar de officiële download-URL van en gebruikt
`pdftekst` voor de bestaande tekstlaag. Er wordt geen OCR uitgevoerd: een pdf
zonder herkenbare Pasal-markeringen wordt met een melding overgeslagen.

De hoofdtekst kent BAB › Bagian › Paragraf als pad en Pasal N als artikel.
Leden `(1)`, `(2)`, … beginnen een eigen alinea. Presidentskoppen,
paginanummers, controlecodes en doorloopregels aan het einde van een pagina
horen niet bij de wettekst. De import stopt bij de slotformule of PENJELASAN.
"""
from __future__ import annotations

import re
from urllib.parse import urlencode

from . import Artikel, Geparseerd, ImportOvergeslagen, pdftekst, setneg_register
from .http import client

PDF = "https://jdih.setneg.go.id/api/hukumproduk/pdf"

_PAGINANUMMER = re.compile(r"^(?:-\s*\d+\s*-?|\d+\s*-)$")
_KOPREGEL = re.compile(r"^(?:PRESIDEN|REPUBLIK INDONESIA|PRESIDEN REPUBLIK INDONESIA),?$", re.I)
_CONTROLECODE = re.compile(r"^SK\s+No\s+\S+", re.I)
_KOP = re.compile(r"^(BAB|Bagian|Paragraf)\s+(\S+)$")
_RANG = {"bab": 0, "bagian": 1, "paragraf": 2}
_PASAL = re.compile(r"^Pasal\s*([A-Za-z0-9]+)(?:\s+(.*))?$")
_DOORLOOP = re.compile(r"(?:\.\s*){2,}$|…$")
_DOORLOOP_STRUCTUUR = re.compile(r"^(?:BAB|Bagian|Paragraf|Pasal)\b.*?(?:(?:\.\s*){2,}|…)$", re.I)
_PENJELASAN = re.compile(r"^PENJELASAN$", re.I)
_EINDE = re.compile(r"^(?:Agar\s+setiap\s+orang|Disahkan\s+di\s+Jakarta|Ditetapkan\s+di\s+Jakarta)\b", re.I)
_LID = re.compile(r"^\(\d+\)")
_OCR_CIJFERS = str.maketrans({"O": "0", "o": "0", "I": "1", "l": "1", "T": "7"})


def _schone_pagina(pagina: list[str]) -> list[str]:
    """Verwijder paginafurniture en een zichtbaar doorloopstaartje per pagina."""
    regels = [regel.strip() for regel in pagina if regel.strip()]

    # Bij de salinan is de presidentskop soms beschadigd ("FRESIDEN",
    # "PRESlOEN"). Alles t/m het paginanummer bovenaan is dan toch één kop.
    for i, regel in enumerate(regels[:6]):
        if _PAGINANUMMER.fullmatch(regel):
            regels = regels[i + 1:]
            break

    uit = [regel for regel in regels
           if not _PAGINANUMMER.fullmatch(regel)
           and not _KOPREGEL.fullmatch(regel)
           and not _CONTROLECODE.match(regel)
           and not _DOORLOOP_STRUCTUUR.match(regel)]
    # Andere doorloopwoorden ("5. Prosesor . . .", "b.diluar...", "Agar")
    # staan pas helemaal onderaan en worden op de volgende pagina volledig
    # herhaald. Alleen daar zijn de puntjes geen wettekst.
    if uit and (_DOORLOOP.search(uit[-1]) or uit[-1] in {"Agar", "Dengan"}):
        uit.pop()
    return uit


def _pasal_nummer(token: str) -> str | None:
    """Normaliseer alleen cijferverwisselingen in een bestaande tekstlaag.

    Sommige salinan hebben een OCR-tekstlaag met `Pasal I`, `1O` of `T2`.
    Dit is geen nieuwe OCR en verandert geen letters in de wettekst zelf.
    """
    if token.isdecimal():
        return str(int(token))
    if re.fullmatch(r"[0-9OoIlT]+", token):
        return str(int(token.translate(_OCR_CIJFERS)))
    m = re.fullmatch(r"(\d+)([A-Za-z])", token)
    return f"{int(m.group(1))}{m.group(2).upper()}" if m else None


def _nummerdeel(nummer: str) -> int:
    m = re.match(r"\d+", nummer)
    return int(m.group()) if m else -1


def _nieuw_pasal(kandidaat: str, huidige: str | None, rest: str | None) -> bool:
    """Voorkom dat een verwijzing midden in een artikel een nieuw Pasal begint."""
    if huidige is None:
        return kandidaat == "1"
    nieuw, oud = _nummerdeel(kandidaat), _nummerdeel(huidige)
    if rest:
        # Een kop met tekst op dezelfde regel komt in sommige pdf's voor;
        # een aangehaald later artikel mag daarentegen geen nieuwe Pasal openen.
        return nieuw == oud + 1
    return nieuw > oud or (nieuw == oud and kandidaat != huidige)


def _tekst(regels: list[str]) -> str:
    uit = ""
    for regel in regels:
        if not uit:
            uit = regel
        elif len(uit) > 1 and uit.endswith("-") and uit[-2].isalpha() and regel[0].islower():
            uit = uit[:-1] + regel
        elif _LID.match(regel):
            uit += "\n\n" + regel
        else:
            uit += " " + regel
    return uit


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None,
          versie: str | None = None) -> Geparseerd:
    paginas = pdftekst.regels(data)
    regels = [regel for pagina in paginas for regel in _schone_pagina(pagina)]

    artikelen: list[Artikel] = []
    stapel: list[tuple[int, str]] = []
    nummer: str | None = None
    laatste_nummer: str | None = None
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
        if _PENJELASAN.fullmatch(regel) or (nummer is not None and _EINDE.match(regel)):
            break

        kop = _KOP.fullmatch(regel)
        pasal = _PASAL.fullmatch(regel)
        kandidaat = _pasal_nummer(pasal.group(1)) if pasal else None
        if kandidaat is not None and _nieuw_pasal(kandidaat, laatste_nummer, pasal.group(2)):
            beëindig()
            nummer = kandidaat
            laatste_nummer = kandidaat
            tekstregels = [pasal.group(2)] if pasal.group(2) else []
            pad = " › ".join(tekst for _, tekst in stapel) or None
        elif kop:
            beëindig()
            soort = kop.group(1)
            rang = _RANG[soort.lower()]
            while stapel and stapel[-1][0] >= rang:
                stapel.pop()
            tekst = regel
            if i + 1 < len(regels):
                volgende = regels[i + 1]
                if not _KOP.fullmatch(volgende) and not _PASAL.fullmatch(volgende) and not _EINDE.match(volgende):
                    tekst += " · " + volgende
                    i += 1
            stapel.append((rang, tekst))
        elif nummer is not None:
            tekstregels.append(regel)
        i += 1
    beëindig()

    if not artikelen:
        raise ImportOvergeslagen(
            f"{wet_id}: geen bruikbare tekstlaag met Pasal 1; scan overgeslagen (geen OCR)"
        )

    # Een beschadigde tekstlaag verliest Pasal-koppen; de artikelen schuiven dan in elkaar.
    nummers = {_nummerdeel(a.nummer) for a in artikelen}
    if gemist := max(nummers) - len(nummers):
        raise ImportOvergeslagen(f"{wet_id}: {gemist} Pasal-nummers ontbreken in de tekstlaag; overgeslagen")

    return Geparseerd(
        wet_id=wet_id,
        titel=titel or wet_id,
        versie=versie or "",
        bron_url=bron_url,
        artikelen=artikelen,
        ruw=data,
        ruw_extensie="pdf",
        stijl="Art",
    )


def _versie(rij: dict) -> str:
    for veld in ("tgl_di", "diundangkan"):
        waarde = rij.get(veld) or ""
        if re.match(r"^\d{4}-\d{2}-\d{2}", waarde):
            return waarde[:10]
    return ""


def pdf_url(rij: dict) -> str:
    """Download-URL zoals de officiële detailpagina die uit de metadata opbouwt."""
    bestand = (rij.get("files") or "").strip()
    identificatie = (rij.get("idperaturan") or "").strip()
    if not bestand or not identificatie:
        raise ImportOvergeslagen("JDIH Setneg: de wet heeft geen downloadbare pdf in `files`")
    return PDF + "?" + urlencode({"l": "uploads", "f": bestand, "fl": identificatie})


def _haal(url: str) -> bytes:
    """Aparte netwerkgrens, zodat tests de pdf-download kunnen vervangen."""
    with client(timeout=180.0) as c:
        r = c.get(url)
        r.raise_for_status()
        return r.content


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    wet_id = wet_id.lower()
    rij = setneg_register.vind_uu(wet_id)
    if rij is None:
        raise ImportOvergeslagen(f"{wet_id}: niet aanwezig in het UU-register van JDIH Setneg")
    url = pdf_url(rij)
    data = _haal(url)
    standaardtitel = f"UU {rij['no_peraturan']}/{rij['tahun']} — {rij.get('tentang') or wet_id}"
    return parse(data, wet_id, bron_url=url, titel=titel or standaardtitel, versie=_versie(rij))

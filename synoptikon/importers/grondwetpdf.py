"""Grondwetten uit een officiële pdf met een eigen opmaak: Kenia (parlement) en Moldavië (Constitutioneel Hof).

Kenia zet het kopje op de regel vóór het artikelnummer, Moldavië op de regel erna.
"""

import re

from . import Artikel, Geparseerd, pdftekst
from .http import client

# id → (titel, versie: datum van de tekst, url)
BRONNEN = {
    "ke-constitution": ("The Constitution of Kenya, 2010", "2010-08-27",
                        "https://www.parliament.go.ke/sites/default/files/2023-03/The_Constitution_of_Kenya_2010.pdf"),
    # Engelse vertaling van het Hof; de laatste wijziging die de voetnoten noemen is van 2016 (uitspraak van het Hof).
    "md-constitution": ("Constitution of the Republic of Moldova (English translation)", "2016-03-04",
                        "https://www.constcourt.md/public/files/file/Actele%20Curtii/acte_en/MDA_Constitution_EN.pdf"),
}

_KE_ARTIKEL = re.compile(r"^(\d{1,3})\.\s+(\S.*)$")
_KE_DEEL = re.compile(r"^(CHAPTER [A-Z]+|PART \d+)\s*[—–-]\s*(.*)$")
_MD_ARTIKEL = re.compile(r"^Article\s+(\d{1,3})(?:\s*\^?\s*(\d))?\s*$")
_MD_DEEL = re.compile(r"^((?i:title) [IVX]+|CHAPTER [IVX]+|(?:First|Second|Third|Fourth|Fifth) Section)\b\.?\s*(.*)$")
_LID = re.compile(r"^(?:\(\w{1,3}\)|[a-z]\)|\[)")

_EINDE_REGEL = re.compile(r"(?:[.;:,—–\]-]|\b(?:and|or))$")


def _alineas(regels: list[str]) -> str:
    """Afgebroken regels weer aaneen; een lid of onderdeel begint een nieuwe alinea."""
    uit: list[str] = []
    for regel in regels:
        # Een afgebroken regel kan met "(1)" beginnen ("Article 169 / (1) (d)"): een lid volgt op een zinseinde.
        if uit and not (_LID.match(regel) and _EINDE_REGEL.search(uit[-1])) and not uit[-1].endswith("]"):
            uit[-1] += f" {regel}"
        else:
            uit.append(regel)
    return "\n\n".join(uit)


def _kenia(regels: list[str]) -> list[Artikel]:
    regels = [r for r in regels if not re.fullmatch(r"\d{1,3}|Constitution of Kenya, 2010", r)]
    artikelen: list[Artikel] = []
    buffer: list[str] = []
    delen: dict[str, str] = {}
    open_deel: str | None = None
    kopje: str | None = None
    nummer = 0

    def sluit() -> None:
        if nummer:
            artikelen.append(Artikel(nummer=str(nummer), opschrift=kopje, tekst=_alineas(buffer),
                                     pad=" › ".join(delen.values()) or None))

    def kopblok() -> str | None:
        """De regels na het laatste zinseinde: het kopje van het volgende artikel, soms over twee regels."""
        if not buffer or re.search(r"[;:—,]$", buffer[-1]):
            return None
        if not nummer:  # vóór artikel 1 staat de preambule
            return buffer[-1].rstrip(".")
        blok = [buffer.pop()]
        while buffer and not re.search(r"[.;:—]$", buffer[-1]):
            blok.insert(0, buffer.pop())
        return " ".join(blok).rstrip(".")

    nieuwe_delen: list[tuple[str, str]] = []
    for regel in regels:
        if nummer >= 1 and regel.startswith(("SCHEDULES", "FIRST SCHEDULE")):
            break
        if m := _KE_DEEL.match(regel):
            open_deel = m[1].split()[0]
            nieuwe_delen.append((open_deel, f"{m[1]} — {m[2]}"))
        elif open_deel and regel.isupper():
            soort, kop = nieuwe_delen[-1]
            nieuwe_delen[-1] = (soort, f"{kop} {regel}")
        elif (m := _KE_ARTIKEL.match(regel)) and int(m[1]) == nummer + 1:
            volgend = kopblok()
            sluit()
            for soort, kop in nieuwe_delen:
                if soort == "CHAPTER":
                    delen.clear()
                delen[soort] = kop
            nieuwe_delen, open_deel = [], None
            nummer, kopje, buffer = nummer + 1, volgend, [m[2]]
        else:
            open_deel = None
            buffer.append(regel)
    sluit()
    return artikelen


def _moldavie(regels: list[str]) -> list[Artikel]:
    regels = [r for r in regels if not re.fullmatch(r"\d{1,3}", r)]
    starts = [i for i, r in enumerate(regels) if (m := _MD_ARTIKEL.match(r)) and m[1] == "1" and not m[2]]
    if not starts:
        return []
    # De inhoudsopgave zet nummer en kopje op één regel; het eerste losse "Article 1" is de tekst zelf.
    begin = next((i for i in range(starts[0] - 1, -1, -1) if _MD_DEEL.match(regels[i])), starts[0])
    artikelen: list[Artikel] = []
    delen: dict[int, str] = {}
    buffer: list[str] = []
    nummer: str | None = None
    open_deel: int | None = None
    pad: str | None = None

    def sluit() -> None:
        if nummer and buffer:
            kop, rest = buffer[0], buffer[1:]
            while len(rest) > 1 and not _LID.match(rest[0]) and (rest[0][:1].islower() or kop.endswith((" and", " of", " Other"))):
                kop, rest = f"{kop} {rest[0]}", rest[1:]
            artikelen.append(Artikel(nummer=nummer, opschrift=kop, tekst=_alineas(rest), pad=pad))

    for regel in regels[begin:]:
        if m := _MD_ARTIKEL.match(regel):
            sluit()
            nummer, buffer, open_deel = m[1] + (f"-{m[2]}" if m[2] else ""), [], None
            pad = " › ".join(delen[r] for r in sorted(delen)) or None
        elif m := _MD_DEEL.match(regel):
            sluit()
            nummer, buffer = None, []
            open_deel = 0 if m[1].upper().startswith("TITLE") else 1 if m[1].startswith("CHAPTER") else 2
            delen = {r: k for r, k in delen.items() if r < open_deel}
            delen[open_deel] = regel
        elif nummer:
            buffer.append(regel)
        elif open_deel is not None:
            delen[open_deel] += f" {regel}"
    sluit()
    return artikelen


_PARSERS = {"ke-constitution": _kenia, "md-constitution": _moldavie}


def artikelen(wet_id: str, regels: list[str]) -> list[Artikel]:
    return _PARSERS[wet_id]([r2 for r in regels if (r2 := " ".join(r.split()))])


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    naam, versie, url = BRONNEN[wet_id]
    regels = [r for blad in pdftekst.regels(data) for r in blad]
    return Geparseerd(wet_id=wet_id, titel=titel or naam, versie=versie, bron_url=bron_url or url,
                      artikelen=artikelen(wet_id, regels), ruw=data, ruw_extensie="pdf")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = BRONNEN[wet_id][2]
    with client(timeout=300.0) as c:
        r = c.get(url)
        r.raise_for_status()
    return parse(r.content, wet_id, url, titel)

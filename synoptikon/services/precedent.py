"""Binding en overtuigingskracht van uitspraken in de common-law-stelsels (stare decisis).

`werking(db, uitspraak, gerecht_code)` zegt of een uitspraak voor een gerecht `bindend`,
`overtuigend` of `geen` is (en `onbekend` als het gerecht van de uitspraak ontbreekt). De functie
is geschreven voor common-law-stelsels; voor civil-law-stelsels geeft zij altijd `geen`.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Gerecht, Stelsel, Uitspraak

# Stelsels waarvan het hoogste beroep nog naar de Privy Council gaat. Van de stelsels in Synoptikon is dat er
# geen: AU (Australia Acts 1986), NZ (Supreme Court Act 2003, in werking 2004), CA (1949), IE (1933),
# HK (1997), ZA (1950), SG (1994) en IN (1949) hebben het beroep afgeschaft (jaartallen niet geverifieerd
# tegen de officiële teksten). Een UKPC-uitspraak overtuigt daar dus alleen. Vul de lijst aan als een
# stelsel erbij komt dat nog naar Londen gaat (bijv. een Caribisch stelsel).
PRIVY_COUNCIL_STELSELS: list[str] = []

# Jaar waarin het beroep op de House of Lords voor het stelsel eindigde.
# AU: Australia Act 1986 (s 11); NZ: Supreme Court Act 2003 (in werking 2004);
# CA: 1949; HK: terugkeer onder de Volksrepubliek 1997; SG: 1994; IN: 1949.
# (jaartallen niet geverifieerd in deze repo.)
UKHL_AFGESCHAFT: dict[str, int] = {
    "AU": 1986,
    "NZ": 2004,
    "CA": 1949,
    "HK": 1997,
    "SG": 1994,
    "IN": 1949,
}

# Externe binding: gerechten die buiten hun eigen stelsel binden. De Privy Council bindt de
# Gemenebest-stelsels uit `PRIVY_COUNCIL_STELSELS`; UKHL-uitspraken zijn daar sinds de
# afschaffing van het beroep alleen nog overtuigend (zie `UKHL_AFGESCHAFT`).
BUITENLANDS_BOVEN: dict[str, list[str]] = {
    "EN-UKPC": PRIVY_COUNCIL_STELSELS,  # lege lijst: alleen overtuigend
    "EN-UKHL": list(UKHL_AFGESCHAFT),
}

# Gerechten waarvan een eigen eerdere uitspraak bindt (stare decisis; Young v Bristol Aeroplane).
# Hoogste gerechten (UKSC, UKHL, HCA, SCC, SCOTUS en de andere hoogste rechters) binden zichzelf
# niet: hun eerdere uitspraken overtuigen (Practice Statement 1966).
BINDT_ZICHZELF: set[str] = {
    "EN-EWCA", "EN-EWHC", "EN-UKUT", "EN-CC", "EN-CROWN",
    "CA-ONCA", "CA-QCCA", "CA-BCCA", "CA-ABCA", "CA-MBCA", "CA-SKCA", "CA-NSCA", "CA-NBCA",
    "CA-PECA", "CA-NLCA", "CA-FCA", "CA-FC",
    "AU-FCAFC", "AU-FCA", "AU-NSWCA", "AU-NSWSC", "AU-VICCA", "AU-VICSC", "AU-QLDCA", "AU-QLDSC",
    "AU-SACA", "AU-SASC", "AU-WACA", "AU-WASC", "AU-TASCA", "AU-TASSC", "AU-NTCA", "AU-NTSC",
    "NZ-CA", "NZ-HC",
    "IE-CA", "IE-HC",
    "HK-CA", "HK-CFI",
    "ZA-ZASCA", "ZA-HC",
    "US-CA", *(f"US-CA{n}" for n in range(1, 12)), "US-CADC", "US-CAFC", "US-DC",
}

# Stelsels met een civil-law-kern (gemengd) doen niet aan binding als bedoeld in deze functie,
# behalve Zuid-Afrika, dat ondanks zijn gemengde familie in de common-law-reeks valt.
_COMMON_LAW_EXTRA = {"ZA"}


def _is_common_law(db: Session, stelsel_code: str) -> bool:
    if stelsel_code in _COMMON_LAW_EXTRA:
        return True
    stelsel = db.get(Stelsel, stelsel_code)
    return stelsel is not None and stelsel.familie == "common_law"


def _boven(db: Session, bron: Gerecht, doel: Gerecht) -> bool:
    """Staat `bron` via de `boven`-keten boven `doel`?"""
    gezien: set[str] = set()
    code = doel.boven
    while code and code not in gezien:
        if code == bron.code:
            return True
        gezien.add(code)
        g = db.get(Gerecht, code)
        code = g.boven if g is not None else None
    return False


def werking(db: Session, uitspraak: Uitspraak, gerecht_code: str) -> str:
    """Uitkomst: `bindend`, `overtuigend`, `geen` of `onbekend`.

    `onbekend` als het gerecht van de uitspraak (of het doelgerecht) niet bekend is.
    In hetzelfde stelsel bindt een uitspraak als hij van een gerecht komt dat via `boven` boven
    het doelgerecht staat, of van hetzelfde gerecht als dat zichzelf bindt (`BINDT_ZICHZELF`).
    Uitspraken uit een ander common-law-stelsel overtuigen, tenzij `BUITENLANDS_BOVEN` ze daar
    bindend maakt. In civil-law-stelsels (en voor uitspraken daaruit) geeft de functie `geen`.
    """
    doel = db.get(Gerecht, gerecht_code)
    if uitspraak.gerecht_code is None or doel is None:
        return "onbekend"
    bron = db.get(Gerecht, uitspraak.gerecht_code)
    if bron is None:
        return "onbekend"

    if not _is_common_law(db, bron.stelsel_code) or not _is_common_law(db, doel.stelsel_code):
        return "geen"

    if bron.stelsel_code == doel.stelsel_code:
        if bron.code == doel.code:
            return "bindend" if bron.code in BINDT_ZICHZELF else "overtuigend"
        # De historische House of Lords bond de lagere Engelse gerechten; de UKSC-keten loopt via UKSC.
        if bron.code == "EN-UKHL" and doel.stelsel_code == "EN":
            return "bindend"
        return "bindend" if _boven(db, bron, doel) else "overtuigend"

    # Ander stelsel. UKHL-uitspraken binden na de afschaffing van het beroep niet meer; ze overtuigen
    # (ook een oude uitspraak uit 1980 voor een Australisch gerecht).
    if bron.code == "EN-UKHL":
        return "overtuigend"
    if doel.stelsel_code in BUITENLANDS_BOVEN.get(bron.code, []):
        return "bindend"
    return "overtuigend"


def werking_overzicht(db: Session, uitspraak: Uitspraak) -> dict[str, list[Gerecht]]:
    """Alle gerechten gegroepeerd per uitkomst van `werking` (voor de weergave)."""
    uitkomsten: dict[str, list[Gerecht]] = {"bindend": [], "overtuigend": [], "geen": [], "onbekend": []}
    for g in db.scalars(select(Gerecht).order_by(Gerecht.stelsel_code, Gerecht.niveau, Gerecht.code)):
        uitkomsten[werking(db, uitspraak, g.code)].append(g)
    return uitkomsten

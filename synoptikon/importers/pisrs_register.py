"""RS: de lijst van geldende wetten uit de rubriekenboom van het Pravno-informacioni sistem.

`https://reg.pravno-informacioni-sistem.rs/api/regAreas` geeft de hoofdrubrieken (458 REPUBLIČKI PROPISI);
`regAreas?parentId=<rubriek>` geeft de kinderen tot de bladrubrieken, en `lawsAndSubareas/<rubriek>` op een
bladrubriek de wetten: `{name, url (guid), regId}`. `name` is de titel met de verwijzingen naar het Službeni
glasnik (`Закон о јавној својини: 72/2011-114, 88/2013-3, …`).

Alleen `Закон`, `Законик` en `Устав` zijn wetten; besluiten, verordeningen en strategieën blijven erbuiten.
De eerste verwijzing `N/JJJJ` geeft de sleutel `JJJJ/N` (bijvoorbeeld `2011/72`, zie `sleutel`). Die sleutel is niet
uniek: in één nummer van het Službeni glasnik staan meerdere wetten (447 van de 728 delen een nummer). Het unieke
`wet_id` is daarom het ELI-pad, dat `GetEliInfoByGuid?guid=<guid>` per wet geeft
(`eli/rep/sgrs/skupstina/zakon/2011/72/2/reg`, zonder `/reg`).
Voor de drie wetten zonder ELI-pad is de guid zelf de sleutel (`pisrs_rs.haal_op` leest die). Zo passen de
sleutels bij `pisrs_rs.py` en `register_rs.py`.

robots.txt van pravno-informacioni-sistem.rs noemt alleen de ELI-paden en sluit niets uit; reg… heeft geen
robots.txt (404) en geen Crawl-delay (nagelezen 02-01-2027, #550). De pauze tussen verzoeken staat in
`http.HOST_TUSSENTIJD` (0,5 s voor reg…).
"""
from __future__ import annotations

import re
from collections import deque
from collections.abc import Callable

from .http import client

API = "https://reg.pravno-informacioni-sistem.rs/api"
WORTEL = "458"  # REPUBLIČKI PROPISI
MINSTENS = 700  # stand van 02-01-2027: 728 wetten (726 Закон, 1 Законик, 1 Устав)
_KOP = re.compile(r"^(?:Закон|Законик|Устав)(?=\s|$)")
# Eén wet in de lijst heeft in de titel Latijnse lookalikes (Зaкoн): voor de kop tellen we die als Cyrillisch.
_LOOKALIKE = str.maketrans("aeopcxykmt", "аеорсхукмт")
_VERWIJZING = re.compile(r":\s*(\d+)/(\d{4})(?!\d)")
_ELI = re.compile(r"^/eli/rep/[a-z]+/skupstina/(?:zakon|ustav)(?:/\d+){2,3}$")

TITELS: dict[str, str] = {}  # wet_id (ELI-pad) → titel, gevuld door `geldende_wetten`


def titel_en_sleutel(naam: str) -> tuple[str, str] | None:
    """(titel, `JJJJ/N`) van een wet in de lijst; None voor een ander document of zonder verwijzing."""
    naam = " ".join(naam.split())
    kop, _, rest = naam.partition(" ")
    if not _KOP.match(kop.translate(_LOOKALIKE)):
        return None
    m = _VERWIJZING.search(naam)
    if not m:
        return None
    return naam[:m.start()].rstrip(" :"), f"{m.group(2)}/{m.group(1)}"


def sleutel(naam: str) -> str | None:
    """De `JJJJ/N`-sleutel uit de eerste Službeni glasnik-verwijzing, of None."""
    paar = titel_en_sleutel(naam)
    return paar[1] if paar else None


def _eli_link(antwoord: dict) -> str | None:
    if not antwoord.get("hasEli"):
        return None
    link = (antwoord.get("eliLink") or "").strip("/")
    if link.endswith("/reg"):
        link = link[:-4]
    eli = "/" + link
    return eli if _ELI.fullmatch(eli) else None


def geldende_wetten(haal: Callable[[str], object] | None = None) -> set[str]:
    """De wet_id's van alle geldende Закон, Законик en Устав onder rubriek 458.

    Dat zijn de ELI-paden, en voor de drie wetten zonder ELI-pad de guid uit de lijst. `haal(url) -> json` is er
    voor tests; zonder `haal` gaat elk verzoek via `http.client` (beleefde pauze).
    """
    with client(timeout=120.0) as c:
        def vraag(url: str):
            if haal is not None:
                return haal(url)
            r = c.get(url)
            r.raise_for_status()
            return r.json()

        uit: set[str] = set()
        gezien: set[str] = set()
        wacht = deque([WORTEL])
        while wacht:
            gebied = wacht.popleft()
            if gebied in gezien:
                continue
            gezien.add(gebied)
            kinderen = vraag(f"{API}/regAreas?parentId={gebied}")
            if kinderen:
                wacht.extend(str(k["k"]) for k in kinderen if k.get("k") is not None)
                continue
            for wet in vraag(f"{API}/lawsAndSubareas/{gebied}"):
                naam = wet.get("name") or ""
                paar = titel_en_sleutel(naam)
                guid = wet.get("url")
                if paar is None or not guid:
                    continue
                antwoord = vraag(f"{API}/GetEliInfoByGuid?guid={guid}")
                # drie wetten hebben geen ELI-pad; hun guid is dan de sleutel (pisrs_rs.haal_op leest hem)
                eli = _eli_link(antwoord) or guid
                uit.add(eli)
                TITELS[eli] = paar[0]
    if len(uit) < MINSTENS:
        raise RuntimeError(f"Servië: maar {len(uit)} wetten in de rubriekenboom (verwacht minstens {MINSTENS})")
    return uit

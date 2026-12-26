"""IE: de lijst van geldende Acts of the Oireachtas uit de Classified List of In-Force Legislation (Law Reform Commission).

De Classified List (`https://revisedacts.lawreform.ie/classlist/{1..36}`) verdeelt de
in-force Acts en statutory instruments over 36 rubrieken. Elke actus-rij linkt naar
de eISB en/of de Revised Act in ELI-vorm (`/eli/{jaar}/act/{nr}/...`); de
statutory instruments hebben `/si/` of `/sro/` en vallen buiten de regex. We houden
de unieke `{jaar}/act/{nr}`-ids over, gelijk aan het wet_id dat de importer opslaat.
De Constitution staat niet in de Classified List.

robots.txt van revisedacts.lawreform.ie staat alles toe (`User-agent: * / Disallow:`,
nagekeken 18-12-2026); de lijst valt onder de open-data-licentie van de LRC
(https://revisedacts.lawreform.ie/open-data-licence).
"""
from __future__ import annotations

import re

from .http import client

BASIS = "https://revisedacts.lawreform.ie/classlist"
RUBRIEKEN = 36
_ACT = re.compile(r"/eli/(\d{4})/act/(\d+)/")


def _act_ids(html: str) -> set[str]:
    return {f"{jaar}/act/{int(nr)}" for jaar, nr in _ACT.findall(html)}


def geldende_acts(haal=None, rubrieken: int = RUBRIEKEN) -> set[str]:
    """De `{jaar}/act/{nr}`-ids van alle in-force Acts; `haal(nr) -> html` is er voor tests."""
    uit: set[str] = set()
    if haal is not None:
        for nr in range(1, rubrieken + 1):
            uit |= _act_ids(haal(nr))
        return uit
    with client(timeout=120.0) as c:
        for nr in range(1, rubrieken + 1):
            r = c.get(f"{BASIS}/{nr}")
            r.raise_for_status()
            uit |= _act_ids(r.text)
    return uit


def aan_te_vullen(haal=None) -> list[str]:
    """Wat `bijwerken` ophaalt, de nieuwste eerst: de geldende Acts vanaf 1922. Van oudere wetten heeft de eISB geen
    ELI-XML (404; nagekeken 25-12-2026); die blijven wel in de lijst waartegen gemeten wordt."""
    return sorted((i for i in geldende_acts(haal) if int(i[:4]) >= 1922),
                  key=lambda i: (int(i[:4]), int(i.rsplit("/", 1)[-1])), reverse=True)

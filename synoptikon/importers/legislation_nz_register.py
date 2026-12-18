"""NZ: de lijst van geldende principal public Acts uit de New Zealand Legislation API (v0).

`GET https://api.legislation.govt.nz/v0/works/` met filters `legislation_type=act`,
`act_type=public`, `act_classification=principal` en `act_status=in_force`, per pagina
(`page` vanaf 1, `per_page` maximaal 100). De API vraagt een sleutel (`X-Api-Key`;
aanvragen per e-mail bij contact@pco.govt.nz, 10.000 verzoeken per dag). Zonder
sleutel gooit `geldende_acts` `ImportOvergeslagen`; `haal(page) -> dict` is er voor
tests en hoeft dan geen sleutel te gebruiken.

De `work_id` van een werk (`act_public_2017_5`) is dezelfde id als in het register en
de importer; de website-URL maakt daar `act/public/2017/5` van.
"""
from __future__ import annotations

import os

from . import ImportOvergeslagen
from .http import client

URL = "https://api.legislation.govt.nz/v0/works/"
FILTERS = {
    "legislation_type": "act",
    "act_type": "public",
    "act_classification": "principal",
    "act_status": "in_force",
}


def _sleutel() -> str:
    sleutel = os.environ.get("SYNOPTIKON_NZ_API_KEY") or os.environ.get("NZ_LEGISLATION_API_KEY")
    if not sleutel:
        raise ImportOvergeslagen(
            "New Zealand Legislation API: SYNOPTIKON_NZ_API_KEY ontbreekt; dekking overgeslagen."
        )
    return sleutel


def _geldig(rij: dict) -> bool:
    return (
        rij.get("legislation_type") == "act"
        and rij.get("act_type") == "public"
        and rij.get("act_classification") == "principal"
        and rij.get("act_status") == "in_force"
    )


def geldende_acts(haal=None, per_page: int = 100) -> set[str]:
    """De work_id's van alle geldende principal public Acts; `haal(page) -> dict` is er voor tests."""
    uit: set[str] = set()
    page = 1
    while True:
        if haal is not None:
            data = haal(page)
        else:
            with client() as c:
                r = c.get(URL, params={**FILTERS, "page": str(page), "per_page": str(per_page)},
                          headers={"X-Api-Key": _sleutel()})
                r.raise_for_status()
                data = r.json()
        rijen = data.get("results", []) if isinstance(data, dict) else data
        for rij in rijen:
            if _geldig(rij):
                uit.add(rij["work_id"])
        if not rijen:
            break
        totaal = data.get("total") if isinstance(data, dict) else None
        if totaal is not None:
            if page * per_page >= int(totaal):
                break
        elif len(rijen) < per_page:
            break
        page += 1
        if page > 10000:  # vangnet tegen een bron die blijft pagina's geven
            break
    return uit

"""CZ: de lijst van geldende zákony en de Ústava uit de open data van e-Sbírka (deel 1 van #72).

Bron: `GET https://opendata.eselpoint.gov.cz/datove-sady-esbirka/006PravniAktMetadata.json.gz`
(±6 MB gzip, ±46.700 items, elke nacht ververst). e-Sbírka vraagt de bulkdata uit deze dumps te halen in
plaats van het portaal af te lopen, en pas na 05:00 CET te downloaden (dan is de nachtelijke verversing klaar).
Eén download per meting.

JSON: `{"položky": [ … ]}`. Per item onder meer `metadata-eli` (bijv. `/eli/cz/sb/2012/89`),
`metadata-název`, `cis-esb-druh-aktu-položka` (`ZAKON`, `ZAKONUST` voor de grondwet, `VYHLASKA`, …),
`metadata-datum-zrušení` en `metadata-datum-platnosti-do` (datum of `null`).

Een item telt mee als het een `ZAKON` of `ZAKONUST` is, niet is ingetrokken of buiten werking gesteld op de
peildatum, en geen wijzigingswet is. De id's gaan terug als `sb/<jaar>/<nummer>` (ook de latere `wet_id`).
"""
from __future__ import annotations

import gzip
import json
import re
from datetime import date

from .http import client

URL = "https://opendata.eselpoint.gov.cz/datove-sady-esbirka/006PravniAktMetadata.json.gz"
SOORTEN = {"ZAKON", "ZAKONUST"}
_WIJZIGING = re.compile(r"kterým se mění|kterým se měn|o změně", re.I)


def _datum(waarde: object) -> date | None:
    if not waarde:
        return None
    return date.fromisoformat(str(waarde)[:10])


def _geldt(item: dict, peildatum: date) -> bool:
    if item.get("cis-esb-druh-aktu-položka") not in SOORTEN:
        return False
    for veld in ("metadata-datum-zrušení", "metadata-datum-platnosti-do"):
        datum = _datum(item.get(veld))
        if datum is not None and datum <= peildatum:
            return False
    return not _WIJZIGING.search(item.get("metadata-název") or "")


def geldende_zakony(data: bytes | None = None, peildatum: date | None = None) -> set[str]:
    """De id's van alle geldende zákony en de Ústava (`sb/<jaar>/<nummer>`), volgens de e-Sbírka-metadata."""
    if data is None:
        with client(timeout=120.0) as c:
            r = c.get(URL)
            r.raise_for_status()
            data = r.content
    peil = peildatum or date.today()
    uit: set[str] = set()
    for item in json.loads(gzip.decompress(data)).get("položky", []):
        if not _geldt(item, peil):
            continue
        eli = str(item.get("metadata-eli") or "")
        if "/sb/" in eli:
            uit.add("sb/" + eli.split("/sb/", 1)[1])
    return uit

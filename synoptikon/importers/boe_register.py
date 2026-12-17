"""ES: de lijst van geldende staatswetten met rang van wet uit de BOE legislación consolidada.

`GET https://www.boe.es/datosabiertos/api/legislacion-consolidada?offset={n}&limit={limit}` met
`Accept: application/json` geeft `{"status": ..., "data": [...]}`; de server geeft hooguit 10.000 items per verzoek.
We pagineren tot een pagina korter is dan `limit`, met één seconde tussen verzoeken.

Per item: `identificador` (`BOE-A-1889-4763`, dezelfde vorm als de `wet_id` van `boe.py`), `ambito.texto`
(`Estatal`/`Autonómico`), `rango.codigo`, `vigencia_agotada` (`"S"`/`"N"`), `titulo`.

Mee tellen alleen landelijke (`Estatal`), nog geldende (`vigencia_agotada == "N"`) wetten met de rangen Constitución,
Ley Orgánica, Ley, Real Decreto Legislativo en Real Decreto-ley, plus Real Decreto (1340) met `"Código"` in de titel:
zo vallen Código Civil en Código de Comercio erin, die formeel als Real Decreto zijn bekendgemaakt.
"""
from __future__ import annotations

import time

from .http import client

URL = "https://www.boe.es/datosabiertos/api/legislacion-consolidada"
# Constitución, Ley Orgánica, Ley, Real Decreto Legislativo, Real Decreto-ley
RANGEN = {"1070", "1290", "1300", "1310", "1320"}
RANG_REAL_DECRETO = "1340"


def _hoort(rij: dict) -> bool:
    if (rij.get("ambito") or {}).get("texto") != "Estatal":
        return False
    if rij.get("vigencia_agotada") != "N":
        return False
    code = (rij.get("rango") or {}).get("codigo")
    if code in RANGEN:
        return True
    return code == RANG_REAL_DECRETO and "Código" in (rij.get("titulo") or "")


def geldende_wetten(haal=None, limit: int = 10000) -> set[str]:
    """De `identificador`s van alle geldende staatswetten met rang van wet; `haal(offset) -> dict` is voor tests."""
    uit: set[str] = set()
    offset = 0
    while True:
        if haal is not None:
            data = haal(offset)
        else:
            if offset:
                time.sleep(1)
            with client(headers={"Accept": "application/json", "User-Agent": "Synoptikon/0.1"}) as c:
                r = c.get(URL, params={"offset": str(offset), "limit": str(limit)})
                r.raise_for_status()
                data = r.json()
        rijen = data.get("data", []) if isinstance(data, dict) else data
        for rij in rijen:
            if _hoort(rij) and rij.get("identificador"):
                uit.add(rij["identificador"])
        if len(rijen) < limit:
            break
        offset += limit
    return uit

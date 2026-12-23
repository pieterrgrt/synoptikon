"""ES: de lijst van geldende staatswetten met rang van wet uit de BOE legislación consolidada.

`GET https://www.boe.es/datosabiertos/api/legislacion-consolidada?offset={n}&limit={limit}` met
`Accept: application/json` geeft `{"status": ..., "data": [...]}`; de server geeft hooguit 10.000 items per verzoek.
We pagineren tot een pagina korter is dan `limit`, met één seconde tussen verzoeken.

Per item: `identificador` (`BOE-A-1889-4763`, dezelfde vorm als de `wet_id` van `boe.py`), `ambito.texto`
(`Estatal`/`Autonómico`), `rango.codigo`, `vigencia_agotada` (`"S"`/`"N"`), `titulo`.

Mee tellen alleen landelijke (`Estatal`), nog geldende (`vigencia_agotada == "N"`) wetten met de rangen Constitución,
Ley Orgánica, Ley, Real Decreto Legislativo en Real Decreto-ley, plus Real Decreto (1340) met `"Código"` in de titel:
zo vallen Código Civil en Código de Comercio erin, die formeel als Real Decreto zijn bekendgemaakt.

Voor de forale stelsels (`geldende_regionale_wetten`) telt dezelfde lijst, maar dan `Autonómico` van de gemeenschap
(veld `departamento.texto`) en met de rangen Ley, Ley Foral, Decreto Legislativo, Decreto-ley, Decreto-ley Foral en
Decreto Foral Legislativo. Die lijst wordt in één keer opgehaald en per stelsel gefilterd.
"""
from __future__ import annotations

import time

from .http import client

URL = "https://www.boe.es/datosabiertos/api/legislacion-consolidada"
# Constitución, Ley Orgánica, Ley, Real Decreto Legislativo, Real Decreto-ley
RANGEN = {"1070", "1290", "1300", "1310", "1320"}
RANG_REAL_DECRETO = "1340"
# Ley, Ley Foral, Decreto Legislativo, Decreto-ley, Decreto-ley Foral, Decreto Foral Legislativo
RANGEN_REGIONAAL = {"1300", "1450", "1470", "1500", "1325", "1480"}
DEPARTAMENTEN = {
    "ES-CT": ("Comunidad Autónoma de Cataluña",),
    "ES-AR": ("Comunidad Autónoma de Aragón",),
    "ES-NC": ("Comunidad Foral de Navarra",),
    "ES-PV": ("Comunidad Autónoma del País Vasco",),
    "ES-GA": ("Comunidad Autónoma de Galicia",),
    "ES-IB": ("Comunidad Autónoma de las Illes Balears", "Comunidad Autónoma de las Islas Baleares"),
}
# De Navarraanse Compilación is in 1973 als staatswet afgekondigd en staat daarom als `Estatal` in de lijst.
STAATSWET_REGIONAAL = {"BOE-A-1973-330": "ES-NC"}
_CACHE_REGIO: dict[str, set[str]] | None = None


def _hoort(rij: dict) -> bool:
    if (rij.get("ambito") or {}).get("texto") != "Estatal":
        return False
    if rij.get("vigencia_agotada") != "N":
        return False
    code = (rij.get("rango") or {}).get("codigo")
    if code in RANGEN:
        return True
    return code == RANG_REAL_DECRETO and "Código" in (rij.get("titulo") or "")


def _hoort_regionaal(rij: dict, departamenten: tuple[str, ...]) -> bool:
    if (rij.get("ambito") or {}).get("texto") != "Autonómico":
        return False
    if rij.get("vigencia_agotada") != "N":
        return False
    if (rij.get("departamento") or {}).get("texto") not in departamenten:
        return False
    return (rij.get("rango") or {}).get("codigo") in RANGEN_REGIONAAL


def _paginas(haal=None, limit: int = 10000):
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
        yield rijen
        if len(rijen) < limit:
            break
        offset += limit


def geldende_wetten(haal=None, limit: int = 10000) -> set[str]:
    """De `identificador`s van alle geldende staatswetten met rang van wet; `haal(offset) -> dict` is voor tests."""
    uit: set[str] = set()
    for rijen in _paginas(haal, limit):
        for rij in rijen:
            if _hoort(rij) and rij.get("identificador"):
                uit.add(rij["identificador"])
    return uit


def _regionale_sets(haal=None, limit: int = 10000) -> dict[str, set[str]]:
    uit: dict[str, set[str]] = {code: set() for code in DEPARTAMENTEN}
    for rijen in _paginas(haal, limit):
        for rij in rijen:
            if not rij.get("identificador"):
                continue
            if rij["identificador"] in STAATSWET_REGIONAAL and rij.get("vigencia_agotada") == "N":
                uit[STAATSWET_REGIONAAL[rij["identificador"]]].add(rij["identificador"])
            for code, departamenten in DEPARTAMENTEN.items():
                if _hoort_regionaal(rij, departamenten):
                    uit[code].add(rij["identificador"])
    return uit


def geldende_regionale_wetten(stelsel: str, haal=None, limit: int = 10000) -> set[str]:
    """De `identificador`s van de geldende wetten van een deelstaat met rang van wet."""
    global _CACHE_REGIO
    if haal is None:
        if _CACHE_REGIO is None:
            _CACHE_REGIO = _regionale_sets(None, limit)
        return set(_CACHE_REGIO.get(stelsel, set()))
    return _regionale_sets(haal, limit).get(stelsel, set())

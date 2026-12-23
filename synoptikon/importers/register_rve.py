"""Register voor de verdragen van de Raad van Europa (RVE): één regel per verdrag en taal, uit de tabel in `rve.py` (#80)."""
from __future__ import annotations

from .register import Wet
from .rve import VERDRAGEN


def _wetten() -> list[Wet]:
    """Per taal één wet: Engels onder het kale id, een andere taal met een achtervoegsel (`cets/148.fr`)."""
    uit = []
    for v in VERDRAGEN.values():
        naam = "ECHR" if v.cets == "005" else f"CETS {v.cets}"
        for taal in v.talen:
            uit.append(Wet("RVE", naam, "rve", v.id if taal == "en" else f"{v.id}.{taal}", v.titel, taal=taal))
    return uit


WETTEN: list[Wet] = _wetten()

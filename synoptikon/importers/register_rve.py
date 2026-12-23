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
            erbij = "" if taal == v.talen[0] else f" ({taal})"  # "CETS 226" is de Engelse tekst, "CETS 226 (fr)" de Franse
            uit.append(Wet("RVE", naam + erbij, "rve", v.id if taal == "en" else f"{v.id}.{taal}", v.titel + erbij, taal=taal))
    return uit


WETTEN: list[Wet] = _wetten()

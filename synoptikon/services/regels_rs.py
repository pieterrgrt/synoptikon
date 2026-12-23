"""Citeerregels voor Servië (#316): `art. 5 ZOO`, `art. 10 ZPD`."""
from __future__ import annotations

from .artikelen import Regels

# ZPP en Ustav bestaan ook elders: het stelsel bepaalt welke wet het is
REGELS: dict[str, Regels] = {
    "RS": Regels(
        "ZOO", ("Ustav", "ZPD", "ZZP", "ZPP"), nummer=r"\d+[а-шђјљњћџa-z]?",
        namen={"ZOO": "Zakon o obligacionim odnosima (1978)", "Ustav": "Ustav Republike Srbije (2006)",
               "ZPD": "Zakon o privrednim društvima", "ZZP": "Zakon o zaštiti potrošača", "ZPP": "Zakon o parničnom postupku"},
    ),
}

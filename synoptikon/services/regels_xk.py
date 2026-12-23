"""Citeerregels voor Kosovo (#308): `neni 3 LMD` (wet op de verbintenissen) en `neni 3 KRK` (Grondwet)."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "XK": Regels(
        None,
        ("LMD", "KRK"),
        nummer=r"\d+",
        namen={"LMD": "Ligji për marrëdhëniet e detyrimeve (2012)", "KRK": "Kushtetuta e Republikës së Kosovës (2008)"},
    ),
}

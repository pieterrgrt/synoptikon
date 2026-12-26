"""Citeerregels voor Kosovo (#308): `neni 3 LMD` (wet op de verbintenissen) en `neni 3 KRK` (Grondwet)."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "XK": Regels(
        None,
        ("LMD", "KRK", "LSHTK", "LMDHP", "LPDTS", "LPK", "LFK", "LTK", "LPunK", "KPRK"),
        nummer=r"\d+",
        namen={"LMD": "Ligji për marrëdhëniet e detyrimeve (2012)", "KRK": "Kushtetuta e Republikës së Kosovës (2008)",
               "LSHTK": "Ligji për shoqëritë tregtare (2018)", "LMDHP": "Ligji për mbrojtjen e të dhënave personale (2019)",
               "LPDTS": "Ligji për pronësinë dhe të drejtat tjera sendore (2009)", "LPK": "Ligji për procedurën kontestimore (2008)",
               "LFK": "Ligji për familjen i Kosovës (2004)", "LTK": "Ligji për trashëgiminë i Kosovës (2004)", "LPunK": "Ligji i punës (2010)",
               "KPRK": "Kodi Penal i Republikës së Kosovës (2018)"},
    ),
}

"""Citeerregels voor Albanië (#272): zonder afkorting is het Kodi Civil bedoeld, bv. `art. 1 KPen`."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "AL": Regels(
        "KC",
        ("Kusht", "KPen", "KPC", "KPP", "KP", "LSHT"),
        nummer=r"\d+(?:/\w{1,3})?",
        namen={
            "KC": "Kodi Civil (Burgerlijk Wetboek, wet 7850/1994)",
            "Kusht": "Kushtetuta (Grondwet)",
            "KPen": "Kodi Penal (Strafwetboek)",
            "KPC": "Kodi i Procedurës Civile (burgerlijk proces)",
            "KPP": "Kodi i Procedurës Penale (strafproces)",
            "KP": "Kodi i Punës (Arbeidswetboek)",
            "LSHT": "Ligji për tregtarët dhe shoqëritë tregtare (vennootschapswet)",
        },
    ),
}

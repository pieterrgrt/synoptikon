"""Citeerregels voor Albanië (#272): zonder afkorting is het Kodi Civil bedoeld, bv. `art. 1 KPen`."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "AL": Regels(
        "KCiv",
        ("Kusht", "KPen", "KPrC", "KPrP", "KPun", "LSHT"),
        nummer=r"\d+(?:/\w{1,3})*",
        namen={
            "KCiv": "Kodi Civil (Burgerlijk Wetboek, wet 7850/1994)",
            "Kusht": "Kushtetuta (Grondwet)",
            "KPen": "Kodi Penal (Strafwetboek)",
            "KPrC": "Kodi i Procedurës Civile (burgerlijk proces)",
            "KPrP": "Kodi i Procedurës Penale (strafproces)",
            "KPun": "Kodi i Punës (Arbeidswetboek)",
            "LSHT": "Ligji për tregtarët dhe shoqëritë tregtare (vennootschapswet)",
        },
    ),
}

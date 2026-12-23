"""Registerregels voor Kosovo (#308). Bron: Gazeta Zyrtare (gzk.rks-gov.net), oorspronkelijke publicatie als HTML.

robots.txt (23-12-2026) verbiedt alleen systeemmappen en /gzk.asmx. Het `ActID` in de URL is de identificatie van de akt.
Alleen de akten waarvan het ActID is nagelezen staan hier: de Grondwet (3702) en de wet op de verbintenissen (2828).
De wetten op handelsvennootschappen, consumentenbescherming en civiele procedure zijn niet opgenomen omdat hun ActID
niet zonder het zoekformulier van de site te vinden was (de lijsten pagineren via postbacks).
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("XK", "LMD", "gzk_xk", "2828", "Ligji Nr. 04/L-077 për marrëdhëniet e detyrimeve", systematiek=True),
    Wet("XK", "KRK", "gzk_xk", "3702", "Kushtetuta e Republikës së Kosovës", systematiek=True),
]

"""Registerregels voor Kosovo (#308). Bron: Gazeta Zyrtare (gzk.rks-gov.net), oorspronkelijke publicatie als HTML.

robots.txt (23-12-2026) verbiedt alleen systeemmappen en /gzk.asmx. Het `ActID` in de URL is de identificatie van de akt.
Alleen de akten waarvan het ActID is nagelezen staan hier (de laatste acht op 25-12-2026, #470). De wet op de
consumentenbescherming (06/L-034) ontbreekt: haar ActID is niet zonder het zoekformulier van de site te vinden (de
lijsten pagineren via postbacks).
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("XK", "LMD", "gzk_xk", "2828", "Ligji Nr. 04/L-077 për marrëdhëniet e detyrimeve", systematiek=True),
    Wet("XK", "KRK", "gzk_xk", "3702", "Kushtetuta e Republikës së Kosovës", systematiek=True),
    *[Wet("XK", afk, "gzk_xk", i, t, systematiek=True) for afk, i, t in [
        ("LSHTK", "16426", "Ligji Nr. 06/L-016 për shoqëritë tregtare"),
        ("LMDHP", "18616", "Ligji Nr. 06/L-082 për mbrojtjen e të dhënave personale"),
        ("LPDTS", "2643", "Ligji Nr. 03/L-154 për pronësinë dhe të drejtat tjera sendore"),
        ("LPK", "2583", "Ligji Nr. 03/L-006 për procedurën kontestimore"),
        ("LFK", "2410", "Ligji Nr. 2004/32 për familjen i Kosovës"),
        ("LTK", "2407", "Ligji Nr. 2004/26 për trashëgiminë i Kosovës"),
        ("LPunK", "2735", "Ligji Nr. 03/L-212 i punës"),
        ("KPRK", "18413", "Kodi Nr. 06/L-074 Penal i Republikës së Kosovës"),
    ]],
]

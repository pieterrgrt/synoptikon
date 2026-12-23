"""Registerregels voor Albanië (#272): grondwet en codes uit de Fletorja Zyrtare; zie `fletorja.py`."""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("AL", None, "fletorja", "ligj/1994/07/29/7850", "Kodi Civil i Republikës së Shqipërisë", systematiek=True),
    *[Wet("AL", afk, "fletorja", f"ligj/{pad}", titel, systematiek=True) for afk, pad, titel in (
        ("Kusht", "1998/10/21/8417", "Kushtetuta e Republikës së Shqipërisë"),
        ("KPen", "1995/01/27/7895", "Kodi Penal"),
        ("KPrC", "1996/03/29/8116", "Kodi i Procedurës Civile"),
        ("KPrP", "1995/03/21/7905", "Kodi i Procedurës Penale"),
        ("KPun", "1995/07/12/7961", "Kodi i Punës"),
        ("LSHT", "2008/04/14/9901", "Ligji për tregtarët dhe shoqëritë tregtare"),
    )],
]

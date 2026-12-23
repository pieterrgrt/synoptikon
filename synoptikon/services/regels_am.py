"""Citeerregels voor Armenië (#310): `art. 3 ՔՕ` (Burgerlijk Wetboek) en `art. 3 ՍՀՄ` (Grondwet)."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "AM": Regels(
        None,
        ("ՔՕ", "ՍՀՄ"),
        nummer=r"\d+(?:\.\d+)*",
        namen={"ՔՕ": "Քաղաքացիական օրենսգիրք (1998)", "ՍՀՄ": "Սահմանադրություն (2015)"},
    ),
}

"""PL: kernwetten uit de geconsolideerde ELI-pdf's van de Sejm."""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("PL", None, "sejm", "DU/1964/93", "Kodeks cywilny"),
    Wet("PL", "Konst", "sejm", "DU/1997/483", "Konstytucja Rzeczypospolitej Polskiej"),
    Wet("PL", "KPC", "sejm", "DU/1964/296", "Kodeks postępowania cywilnego"),
    Wet("PL", "KRO", "sejm", "DU/1964/59", "Kodeks rodzinny i opiekuńczy"),
    Wet("PL", "KSH", "sejm", "DU/2000/1037", "Kodeks spółek handlowych"),
    Wet("PL", "KK", "sejm", "DU/1997/553", "Kodeks karny"),
    Wet("PL", "KPK", "sejm", "DU/1997/555", "Kodeks postępowania karnego"),
    Wet("PL", "KP", "sejm", "DU/1974/141", "Kodeks pracy"),
    Wet("PL", "PPM", "sejm", "DU/2011/432", "Prawo prywatne międzynarodowe"),
]

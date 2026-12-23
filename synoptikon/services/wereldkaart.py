"""Platte wereldkaart voor /dekking: de landvormen van de bol (`static/kaart/bol.json`) in Equal Earth, als SVG-paden.

Op de server getekend, zodat de kaart zonder JavaScript werkt. Alleen landen: deelstaten tellen op /dekking bij hun
ouder (`dekking.standen`), dus hun aparte vormen vallen weg; Antarctica ook. Coördinaten in hele kaarteenheden
(viewBox 0 0 BREEDTE HOOGTE) met relatieve stappen, wat het pad klein houdt."""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

BREEDTE = 1000
A1, A2, A3, A4 = 1.340264, -0.081106, 0.000893, 0.003796  # Equal Earth (Šavrič, Patterson & Jenny 2018)
_W = math.sqrt(3) / 2
_XMAX = math.pi / (_W * A1)  # x bij lengte 180° op de evenaar
_YMAX = (lambda t: t * (A1 + A2 * t * t + t ** 8 * (A3 + A4 * t * t)))(math.asin(_W))
_SCHAAL = BREEDTE / (2 * _XMAX)
HOOGTE = round(2 * _YMAX * _SCHAAL)
_ZUID = -60  # onder deze breedte geen land met een stelsel (Antarctica valt weg)


def _xy(lon: float, lat: float) -> tuple[int, int]:
    theta = math.asin(_W * math.sin(math.radians(lat)))
    t2 = theta * theta
    y = theta * (A1 + A2 * t2 + t2 ** 4 * (A3 + A4 * t2))
    x = math.radians(lon) * math.cos(theta) / (_W * (A1 + 3 * A2 * t2 + t2 ** 4 * (9 * A3 + 11 * A4 * t2)))
    return round((x + _XMAX) * _SCHAAL), round((_YMAX - y) * _SCHAAL)


def _pad(ringen: list[list[float]]) -> str:
    delen = []
    for ring in ringen:
        punten = [_xy(ring[i], ring[i + 1]) for i in range(0, len(ring) - 1, 2)]
        if all(ring[i + 1] < _ZUID for i in range(0, len(ring) - 1, 2)):
            continue
        stappen, (vx, vy) = [], punten[0]
        for x, y in punten[1:]:
            if (x, y) != (vx, vy):
                stappen.append(f"{x - vx} {y - vy}")
                vx, vy = x, y
        if len(stappen) >= 2:
            delen.append(f"M{punten[0][0]} {punten[0][1]}l" + " ".join(stappen) + "z")
    return "".join(delen)


@lru_cache(maxsize=1)
def paden() -> dict[str, str]:
    """Landcode → SVG-pad. Leeg als bol.json ontbreekt (de pagina laat de kaart dan weg)."""
    bestand = Path(__file__).resolve().parents[1] / "static" / "kaart" / "bol.json"
    try:
        landen = json.loads(bestand.read_text())["landen"]
    except (OSError, ValueError, KeyError):
        return {}
    uit = {}
    for code, ringen in sorted(landen.items()):
        # SC is hier Schotland (zoals GB-NIR een deel van GB), maar als ISO-code de Seychellen: niet op de landenkaart
        if "-" in code or code in ("AQ", "SC"):
            continue
        pad = _pad(ringen)
        if pad:
            uit[code] = pad
    return uit

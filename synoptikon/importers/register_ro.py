"""Register van de Roemeense kernwetten (Portal Legislativ, regio "europa").

Eén regel per wet: stelsel, citeerafkorting (`None` = de hoofdcodificatie Codul civil),
importer, het documentnummer op legislatie.just.ro en de titel. De ids zijn nagekeken op
17-12-2026. De consolidatie is de `forma consolidată` van het basisdocument; oudere
consolidaties en het Monitorul Oficial blijven erbuiten.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("RO", None, "legislatie_ro", "109884", "Codul civil (Legea nr. 287/2009)"),
    Wet("RO", "Const", "legislatie_ro", "47355", "Constituția României"),
    Wet("RO", "CPC", "legislatie_ro", "140271", "Codul de procedură civilă (Legea nr. 134/2010)"),
    Wet("RO", "CP", "legislatie_ro", "109855", "Codul penal (Legea nr. 286/2009)"),
    Wet("RO", "CPP", "legislatie_ro", "120611", "Codul de procedură penală (Legea nr. 135/2010)"),
    Wet("RO", "LSC", "legislatie_ro", "798", "Legea societăților nr. 31/1990"),
    Wet("RO", "CM", "legislatie_ro", "41627", "Codul muncii (Legea nr. 53/2003)"),
]

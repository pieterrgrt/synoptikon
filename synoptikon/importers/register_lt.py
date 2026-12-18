"""Register van de Litouwse kernwetten (Teisės aktų registras via data.gov.lt, regio "europa").

Eén regel per wet: stelsel, citeerafkorting (`None` = de hoofdcodificatie, het Civilinis kodeksas), importer,
het `dokumento_id` in de Teisės aktų registras. De ids zijn nagekeken op 18-12-2026. De geconsolideerde tekst
komt uit de `Suvestine` van dezelfde open dataset (CC BY 4.0); e-tar.lt zelf blokkeert met een Cloudflare-challenge.
Het internationaal privaatrecht staat in Boek 1 van het Civilinis kodeksas (1.36–1.62).
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("LT", None, "lt", "TAR.8A39C83848CB", "Lietuvos Respublikos civilinis kodeksas"),
    Wet("LT", "Konstitucija", "lt", "TAR.47BB952431DA", "Lietuvos Respublikos Konstitucija"),
    Wet("LT", "CPK", "lt", "TAR.2E7C18F61454", "Lietuvos Respublikos civilinio proceso kodeksas"),
    Wet("LT", "ABĮ", "lt", "TAR.E22116F1B0E0", "Lietuvos Respublikos akcinių bendrovių įstatymas"),
    Wet("LT", "VTAL", "lt", "TAR.D790096B17EE", "Lietuvos Respublikos vartotojų teisių apsaugos įstatymas"),
]

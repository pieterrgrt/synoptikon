"""Register van Bulgaarse kernwetten bij Държавен вестник (#182).

Alleen de oorspronkelijke КМЧП (DV 42/2005) is op 21-12-2026 als volledige
HTML zonder gevonden latere wijziging beschikbaar. Grondwet: scan zonder
tekstlaag; ZZD en Търговски закон: geen origineel in het archief; ZZP en GPK:
wel oorspronkelijke HTML, maar latere wijzigingen zonder consolidatie. Daarom
zijn die vijf niet geregistreerd.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("BG", "КМЧП", "dv_parliament", "292", "Кодекс на международното частно право", systematiek=True),
]

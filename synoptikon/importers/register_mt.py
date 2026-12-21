"""Register van de Maltese kernwetten (Legislation Malta, ELI, regio "europa").

De Engelse geconsolideerde pdf's hebben een tekstlaag. De grondwet heeft de
vaste ELI `const`; de hoofdwetten gebruiken hun hoofdstuknummer (`cap/<nr>`).
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("MT", None, "legislation_mt", "cap/16", "Civil Code", systematiek=True),
    Wet("MT", "Const.", "legislation_mt", "const", "Constitution of Malta", systematiek=True),
    Wet("MT", "CCom", "legislation_mt", "cap/13", "Commercial Code", systematiek=True),
    Wet("MT", "CA", "legislation_mt", "cap/386", "Companies Act", systematiek=True),
    Wet("MT", "CAA", "legislation_mt", "cap/378", "Consumer Affairs Act", systematiek=True),
    Wet("MT", "COCP", "legislation_mt", "cap/12", "Code of Organization and Civil Procedure", systematiek=True),
]

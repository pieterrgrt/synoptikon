"""Registerregels voor Mongolië (#257). Bron: legalinfo.mn, wetten als HTML (`/mn/detail/<id>`).

robots.txt geeft 404 (22-12-2026): geen beperkingen opgegeven. Grondwet en Burgerlijk Wetboek; vennootschaps- en
consumentenrecht zijn niet als aparte stap uitgewerkt (het id van die wetten is niet gezocht).
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("MN", "UH", "legalinfo_mn", "367", "Монгол Улсын Үндсэн хууль", systematiek=True),
    Wet("MN", "IH", "legalinfo_mn", "299", "Иргэний хууль", systematiek=True),
]

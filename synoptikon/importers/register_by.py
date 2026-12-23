"""Registerregels voor Wit-Rusland (#234). Bron: pravo.by (Nationaal juridisch internetportaal), geconsolideerde HTML.

robots.txt (22-12-2026) laat `/document/` toe. Het `p0` in de URL is de identificatie van het document. Kernwetten:
het Burgerlijk Wetboek (met het IPR in afdeling VII), het Burgerlijk Proceswetboek, de Consumentenwet en de Grondwet.
Handels- en vennootschapsrecht staat grotendeels in het Burgerlijk Wetboek.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("BY", None, "pravo_by", "hk9800218", "Гражданский кодекс Республики Беларусь"),
    Wet("BY", "ГПК РБ", "pravo_by", "hk9900238", "Гражданский процессуальный кодекс Республики Беларусь", systematiek=True),
    Wet("BY", "ЗоЗПП", "pravo_by", "H10200090", "Закон Республики Беларусь «О защите прав потребителей»", systematiek=True),
    Wet("BY", "Конст. РБ", "pravo_by", "V19402875", "Конституция Республики Беларусь", systematiek=True),
]

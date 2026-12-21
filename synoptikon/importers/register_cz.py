"""Register van de Tsjechische kernwetten (e-Sbírka open data, regio "europa").

De id's zijn dezelfde ELI's als in `esbirka_register.geldende_zakony`, zodat de
tekstimport en de bestaande dekkingsmeting exact op elkaar aansluiten.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("CZ", None, "esbirka", "sb/2012/89", "Občanský zákoník (zákon č. 89/2012 Sb.)", systematiek=True),
    Wet("CZ", "Ústava", "esbirka", "sb/1993/1", "Ústava České republiky (ústavní zákon č. 1/1993 Sb.)", systematiek=True),
    Wet("CZ", "ZOK", "esbirka", "sb/2012/90", "Zákon o obchodních korporacích (č. 90/2012 Sb.)", systematiek=True),
    Wet("CZ", "OSŘ", "esbirka", "sb/1963/99", "Občanský soudní řád (č. 99/1963 Sb.)", systematiek=True),
    Wet("CZ", "ZMPS", "esbirka", "sb/2012/91", "Zákon o mezinárodním právu soukromém (č. 91/2012 Sb.)", systematiek=True),
    Wet("CZ", "ZOS", "esbirka", "sb/1992/634", "Zákon o ochraně spotřebitele (č. 634/1992 Sb.)", systematiek=True),
]

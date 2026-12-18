"""Register van de Estse kernwetten (Riigi Teataja, regio "europa").

Eén regel per wet: stelsel, citeerafkorting, importer, het aktnummer van de
geldende terviktekst en de titel. De ids zijn op 18-12-2026 uit de zoek-API
gehaald (categorie `seadused`, geldende terviktekst). Riigi Teataja geeft elke
consolidatie een nieuw aktnummer; bij een nieuwe stand hoort hier dus een nieuw
id.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("EE", None, "riigiteataja", "111042025003", "Eesti Vabariigi põhiseadus"),
    Wet("EE", "TsÜS", "riigiteataja", "131122024048", "Tsiviilseadustiku üldosa seadus"),
    Wet("EE", "AÕS", "riigiteataja", "130062026005", "Asjaõigusseadus"),
    Wet("EE", "VÕS", "riigiteataja", "104122026017", "Võlaõigusseadus"),
    Wet("EE", "PKS", "riigiteataja", "107052025017", "Perekonnaseadus"),
    Wet("EE", "PärS", "riigiteataja", "114032025019", "Pärimisseadus"),
    Wet("EE", "ÄS", "riigiteataja", "106072023131", "Äriseadustik"),
    Wet("EE", "TKS", "riigiteataja", "104122026039", "Tarbijakaitseseadus"),
    Wet("EE", "TsMS", "riigiteataja", "104122026013", "Tsiviilkohtumenetluse seadustik"),
    Wet("EE", "REÕS", "riigiteataja", "107052025016", "Rahvusvahelise eraõiguse seadus"),
]

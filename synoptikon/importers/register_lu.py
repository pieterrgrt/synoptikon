"""Register van de Luxemburgse kerncodes (Legilux, regio "europa").

Eén regel per code: stelsel, citeerafkorting (`None` = hoofdcodificatie Code
civil), importer en het ELI-pad onder `https://legilux.public.lu/eli/etat/leg/`.
De importer zoekt zelf de laatste consolidatie die vandaag geldt. Gekozen op
18-12-2026: Code civil, Code de commerce, Code de la consommation en het
Nouveau Code de procédure civile.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("LU", None, "legilux", "code/civil", "Code civil"),
    Wet("LU", "C. com. lux.", "legilux", "code/commerce", "Code de commerce"),
    Wet("LU", "C. consom. lux.", "legilux", "code/consommation", "Code de la consommation"),
    Wet("LU", "NCPC lux.", "legilux", "code/procedure_civile", "Nouveau Code de procédure civile"),
]

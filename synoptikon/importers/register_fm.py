"""Registerregels voor Micronesia (#311). Bron: fsmlaw.org, zie `importers/fsmlaw.py`."""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [Wet("FM", a, "fsmlaw", i, t, systematiek=True) for a, i, t in [
    ("Const. FSM", "constitution", "Constitution of the Federated States of Micronesia"),
    ("FSMC 6", "title06", "FSM Code, Title 6: Judicial Procedure"),
    ("FSMC 32", "title32", "FSM Code, Title 32: Business Regulations"),
    ("FSMC 33", "title33", "FSM Code, Title 33: Commercial Law"),
    ("FSMC 34", "title34", "FSM Code, Title 34: Consumer Protection"),
    ("FSMC 36", "title36", "FSM Code, Title 36: Corporations and Business Associations"),
]]

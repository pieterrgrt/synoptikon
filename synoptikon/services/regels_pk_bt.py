"""Citeerregels voor Pakistan en Bhutan (#312)."""
from __future__ import annotations

from .artikelen import Regels

# CA, SGA en CPC bestaan ook elders: het stelsel bepaalt welke wet het is
REGELS: dict[str, Regels] = {
    "PK": Regels(None, ("CONST", "CA", "SGA", "CPC", "COA"), stijl="s", nummer=r"\d+[A-Z]{0,3}",
                 namen={"CONST": "Constitution of the Islamic Republic of Pakistan", "CA": "Contract Act, 1872",
                        "SGA": "Sale of Goods Act, 1930", "CPC": "Code of Civil Procedure, 1908", "COA": "Companies Act, 2017"}),
    "BT": Regels(None, ("CA", "SGA", "EA", "CCPC"), stijl="s", nummer=r"\d+[A-Z]?",
                 namen={"CA": "Contract Act of Bhutan 2013", "SGA": "Commercial Sale of Goods Act 2001",
                        "EA": "Evidence Act of Bhutan 2005", "CCPC": "Civil and Criminal Procedure Code of Bhutan 2001"}),
}

"""Citeerregels voor Zimbabwe (#318)."""
from __future__ import annotations

from .artikelen import Regels

# niet CZ: dat is de code van Tsjechië, en dan gaf "art. 5 CZ" de grondwet van Zimbabwe
REGELS: dict[str, Regels] = {
    "ZW": Regels(None, ("CoZ", "COBEA", "CPAZW", "CDPAZW", "LAZW", "MAZW", "DRAZW", "CLCRA"), stijl="s", nummer=r"\d+[A-Z]?", namen={"CoZ": "Constitution of Zimbabwe", "COBEA": "Companies and Other Business Entities Act",
                       "CPAZW": "Consumer Protection Act (Zimbabwe)", "CDPAZW": "Cyber and Data Protection Act (Zimbabwe)", "LAZW": "Labour Act (Zimbabwe)",
                       "MAZW": "Marriages Act (Zimbabwe)", "DRAZW": "Deeds Registries Act (Zimbabwe)",
                       "CLCRA": "Criminal Law (Codification and Reform) Act (Zimbabwe)"}),
}

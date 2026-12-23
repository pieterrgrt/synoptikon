"""Citeerregels voor Marokko (#203): zonder afkorting is het Dahir des obligations et des contrats bedoeld."""
from __future__ import annotations

from .artikelen import Regels

_NAMEN = {
    "DOC": "Dahir des obligations et des contrats (1913)", "CstMA": "Constitution du Royaume du Maroc (2011)", "CCom": "Code de commerce",
    "LSA": "Loi 17-95, sociétés anonymes", "LSARL": "Loi 5-96, SNC, SARL et autres sociétés",
    "LPC": "Loi 31-08, protection du consommateur", "LConc": "Loi 104-12, liberté des prix et concurrence",
    "LSM": "Loi 21-18, sûretés mobilières", "CPC": "Code de procédure civile", "LArb": "Loi 95-17, arbitrage et médiation",
    "CDR": "Code des droits réels", "CFam": "Code de la famille (Moudawana)", "CT": "Code du travail", "CP": "Code pénal",
    "LDP": "Loi 09-08, données personnelles",
}
REGELS: dict[str, Regels] = {
    "MA": Regels("DOC", tuple(k for k in _NAMEN if k != "DOC"), nummer=r"\d+(?:[-.]\d+)?(?:\s(?:bis|ter|quater))?", namen=_NAMEN),
}

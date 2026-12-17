"""Registerregels voor UNIDROIT: verdragen en protocollen met tekst op unidroit.org.

De Engelse teksten staan als WordPress-pagina's onder /instruments/ (zie `unidroit.py`). Agency 1983 en
Washington 1973 hebben geen HTML-tekst en ontbreken; de UNIDROIT Principles en model laws horen er niet bij.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("UNIDROIT", None, "unidroit", "cultural-1995", "UNIDROIT Convention on Stolen or Illegally Exported Cultural Objects"),
    Wet("UNIDROIT", "Factoring", "unidroit", "factoring", "UNIDROIT Convention on International Factoring"),
    Wet("UNIDROIT", "Leasing", "unidroit", "leasing", "UNIDROIT Convention on International Financial Leasing"),
    Wet("UNIDROIT", "GSC", "unidroit", "geneva-2009", "UNIDROIT Convention on Substantive Rules for Intermediated Securities"),
    Wet("UNIDROIT", "CTC", "unidroit", "cape-town", "Convention on International Interests in Mobile Equipment"),
    Wet("UNIDROIT", "AircraftProt", "unidroit", "aircraft", "Protocol on Matters Specific to Aircraft Equipment"),
    Wet("UNIDROIT", "RailProt", "unidroit", "rail", "Luxembourg Protocol on Matters Specific to Railway Rolling Stock"),
    Wet("UNIDROIT", "SpaceProt", "unidroit", "space", "Protocol on Matters Specific to Space Assets"),
    Wet("UNIDROIT", "MACProt", "unidroit", "mac", "Protocol on Matters Specific to Mining, Agricultural and Construction Equipment"),
    Wet("UNIDROIT", "ULIS", "unidroit", "ulis-1964", "Uniform Law on the International Sale of Goods"),
    Wet("UNIDROIT", "ULFC", "unidroit", "ulfc-1964", "Uniform Law on the Formation of Contracts for the International Sale of Goods"),
    Wet("UNIDROIT", "CCV", "unidroit", "ccv", "International Convention on Travel Contracts"),
]

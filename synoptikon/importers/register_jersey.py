"""Registerregels voor Jersey (#216). Bron: Jersey Legal Information Board (jerseylaw.je), Current Laws.

De pagina's `/laws/current/<id>` zijn de officiële geconsolideerde versies (`Showing the law from … to Current`)
onder de Open States Assembly Licence (OSAL-J) v1; robots.txt staat `/laws/current/` toe (22-12-2026). Id's zijn
`L_<nummer>_<jaar>`. Jersey heeft geen codificatie en geen geschreven grondwet; de kern bestaat uit de States of
Jersey Law 2005 en de Human Rights (Jersey) Law 2000, de wetten voor vermogen en handel (Wills and Successions,
Probate, Supply of Goods and Services, Trusts, Companies, Bankruptcy), personen- en familierecht (Matrimonial
Causes) en straf- en procesrecht (Criminal Offences, Criminal Justice, Criminal Procedure, Civil Proceedings,
Royal Court). De dekkingslijst komt uit `jersey_register.geldende_wetten`.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("JE", "SoJL 2005", "jersey", "L_8_2005", "States of Jersey Law 2005", systematiek=True),
    Wet("JE", "HRL 2000", "jersey", "L_19_2000", "Human Rights (Jersey) Law 2000", systematiek=True),
    Wet("JE", "WSL 1993", "jersey", "L_18_1993", "Wills and Successions (Jersey) Law 1993", systematiek=True),
    Wet("JE", "ProbL 1998", "jersey", "L_16_1998", "Probate (Jersey) Law 1998", systematiek=True),
    Wet("JE", "SGSL 2009", "jersey", "L_14_2009", "Supply of Goods and Services (Jersey) Law 2009", systematiek=True),
    Wet("JE", "TrustsL 1984", "jersey", "L_11_1984", "Trusts (Jersey) Law 1984", systematiek=True),
    Wet("JE", "CompL 1991", "jersey", "L_30_1991", "Companies (Jersey) Law 1991", systematiek=True),
    Wet("JE", "BankrL 1990", "jersey", "L_8_1990", "Bankruptcy (Désastre) (Jersey) Law 1990", systematiek=True),
    Wet("JE", "MatrL 1949", "jersey", "L_22_1949", "Matrimonial Causes (Jersey) Law 1949", systematiek=True),
    Wet("JE", "COJL 2009", "jersey", "L_24_2009", "Criminal Offences (Jersey) Law 2009", systematiek=True),
    Wet("JE", "CrJL 1957", "jersey", "L_2_1957", "Criminal Justice (Jersey) Law 1957", systematiek=True),
    Wet("JE", "CrimPL 2018", "jersey", "L_25_2018", "Criminal Procedure (Jersey) Law 2018", systematiek=True),
    Wet("JE", "CivPL 1956", "jersey", "L_30_1956", "Civil Proceedings (Jersey) Law 1956", systematiek=True),
    Wet("JE", "RCL 1948", "jersey", "L_8_1948", "Royal Court (Jersey) Law 1948", systematiek=True),
    Wet("JE", "InterpL 1954", "jersey", "L_17_1954", "Interpretation (Jersey) Law 1954", systematiek=True),
]

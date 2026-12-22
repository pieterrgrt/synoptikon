"""Citeerregels voor Jersey (#216): common law, Laws met jaartal: `s 1 WSL 1993`, `s 6 SoJL 2005`."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "JE": Regels(
        None,
        ("SoJL 2005", "HRL 2000", "WSL 1993", "ProbL 1998", "SGSL 2009", "TrustsL 1984", "CompL 1991", "BankrL 1990",
         "MatrL 1949", "COJL 2009", "CrJL 1957", "CrimPL 2018", "CivPL 1956", "RCL 1948", "InterpL 1954"),
        stijl="s",
        nummer=r"\d+[A-Z]{0,3}",
        namen={
            "SoJL 2005": "States of Jersey Law 2005",
            "HRL 2000": "Human Rights (Jersey) Law 2000",
            "WSL 1993": "Wills and Successions (Jersey) Law 1993",
            "ProbL 1998": "Probate (Jersey) Law 1998",
            "SGSL 2009": "Supply of Goods and Services (Jersey) Law 2009",
            "TrustsL 1984": "Trusts (Jersey) Law 1984",
            "CompL 1991": "Companies (Jersey) Law 1991",
            "BankrL 1990": "Bankruptcy (Désastre) (Jersey) Law 1990",
            "MatrL 1949": "Matrimonial Causes (Jersey) Law 1949",
            "COJL 2009": "Criminal Offences (Jersey) Law 2009",
            "CrJL 1957": "Criminal Justice (Jersey) Law 1957",
            "CrimPL 2018": "Criminal Procedure (Jersey) Law 2018",
            "CivPL 1956": "Civil Proceedings (Jersey) Law 1956",
            "RCL 1948": "Royal Court (Jersey) Law 1948",
            "InterpL 1954": "Interpretation (Jersey) Law 1954",
        },
    ),
}

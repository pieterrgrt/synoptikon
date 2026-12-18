"""Registerregels voor UNCITRAL: de vaste selectie verdragen en modelwetten uit #81.

Alle dertien instrumenten hebben op uncitral.un.org een Engelstalige pdf met tekstlaag
(gecontroleerd 17-12-2026). Andere UNCITRAL-instrumenten vallen buiten deze selectie.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("UNCITRAL", "CISG", "uncitral", "cisg",
        "United Nations Convention on Contracts for the International Sale of Goods"),
    Wet("UNCITRAL", "Limitation", "uncitral", "limitation",
        "Convention on the Limitation Period in the International Sale of Goods"),
    Wet("UNCITRAL", "ECIC", "uncitral", "electronic-communications",
        "United Nations Convention on the Use of Electronic Communications in International Contracts"),
    Wet("UNCITRAL", "Rotterdam", "uncitral", "rotterdam-rules",
        "United Nations Convention on Contracts for the International Carriage of Goods Wholly or Partly by Sea"),
    Wet("UNCITRAL", "NYC", "uncitral", "new-york-convention",
        "Convention on the Recognition and Enforcement of Foreign Arbitral Awards"),
    Wet("UNCITRAL", "Singapore", "uncitral", "singapore-mediation",
        "United Nations Convention on International Settlement Agreements Resulting from Mediation"),
    Wet("UNCITRAL", "Beijing", "uncitral", "judicial-sale-ships",
        "United Nations Convention on the International Effects of Judicial Sales of Ships"),
    Wet("UNCITRAL", "MLA", "uncitral", "model-arbitration",
        "UNCITRAL Model Law on International Commercial Arbitration (1985), with amendments as adopted in 2006"),
    Wet("UNCITRAL", "MLCBI", "uncitral", "model-cross-border-insolvency",
        "UNCITRAL Model Law on Cross-Border Insolvency"),
    Wet("UNCITRAL", "MLEC", "uncitral", "model-electronic-commerce",
        "UNCITRAL Model Law on Electronic Commerce"),
    Wet("UNCITRAL", "MLES", "uncitral", "model-electronic-signatures",
        "UNCITRAL Model Law on Electronic Signatures"),
    Wet("UNCITRAL", "MLST", "uncitral", "model-secured-transactions",
        "UNCITRAL Model Law on Secured Transactions"),
    Wet("UNCITRAL", "MLETR", "uncitral", "model-electronic-transferable-records",
        "UNCITRAL Model Law on Electronic Transferable Records"),
]

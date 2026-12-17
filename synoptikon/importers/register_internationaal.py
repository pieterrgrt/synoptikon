"""Registerregels voor internationale stelsels. Bronnen per stelsel en waarom:

* WTO: de officiële Engelse juridische teksten op wto.org (`docs_e/legal_e/<id>_e.htm`): het Marrakesh-akkoord en
  de bijlagen 1A–4 zonder TRIPS (die staat apart in delen) en zonder de plurilaterale akkoorden behalve de GPA.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("WTO", None, "wto", "marag", "Marrakesh Agreement Establishing the World Trade Organization"),
    *[Wet("WTO", afk, "wto", i, t) for afk, i, t in [
        ("GATT", "gatt47", "General Agreement on Tariffs and Trade 1947"),
        ("AoA", "ag", "Agreement on Agriculture"),
        ("SPS", "sps", "Agreement on the Application of Sanitary and Phytosanitary Measures"),
        ("TBT", "tbt", "Agreement on Technical Barriers to Trade"),
        ("TRIMs", "trims", "Agreement on Trade-Related Investment Measures"),
        ("ADA", "adp", "Anti-Dumping Agreement"),
        ("CVA", "cv", "Customs Valuation Agreement"),
        ("PSI", "psi", "Agreement on Preshipment Inspection"),
        ("RoO", "ro", "Agreement on Rules of Origin"),
        ("ILP", "lic", "Agreement on Import Licensing Procedures"),
        ("SCM", "scm", "Agreement on Subsidies and Countervailing Measures"),
        ("SG", "sg", "Agreement on Safeguards"),
        ("TFA", "tfa", "Trade Facilitation Agreement"),
        ("GATS", "gats", "General Agreement on Trade in Services"),
        ("DSU", "dsu", "Dispute Settlement Understanding"),
        ("GPA", "gpa", "Agreement on Government Procurement"),
    ]],
]

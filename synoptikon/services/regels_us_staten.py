"""Citeerregels voor Amerikaanse staten (#214): Delaware, Florida, Pennsylvania (13, 15 en 42 Pa.C.S.),
Texas, South Carolina, Indiana, Connecticut en Colorado.

Common law, geen codificatie met een hoofdwet: een section van een onderdeel van de staatscode. Delaware citeert
`8 Del. C. § 102`, Florida `Fla. Stat. § 605.0102`; hier staat het onderdeel (`DGCL`, `FRLLCA`) erachter, omdat
Synoptikon per onderdeel een eigen tekst en systematiek heeft. Nummers: `102`, `2A-103`, `9-102` (UCC-sections in
Delaware), `605.0102`, `672.401` (Florida).
"""
from __future__ import annotations

from .artikelen import Regels

_NUMMER_PA = r"\d+[A-Z]?\d*(?:[-.]\d+[A-Z]?)*"  # 1301, 2A103, 5524, 1101.1
_NUMMER = r"\d+[A-Z]?(?:[-.]\d+[A-Z]?)*"

REGELS: dict[str, Regels] = {
    "US-DE": Regels(
        None,
        ("DGCL", "DE UCC 1", "DE UCC 2", "DE UCC 2A", "DE UCC 9", "DLLCA", "DRULPA"),
        stijl="§",
        nummer=_NUMMER,
        namen={"DGCL": "Delaware General Corporation Law (8 Del. C. ch. 1)", "DE UCC 1": "Delaware UCC Article 1 (6 Del. C. ch. 1)",
               "DE UCC 2": "Delaware UCC Article 2 (6 Del. C. ch. 2)", "DE UCC 2A": "Delaware UCC Article 2A (6 Del. C. ch. 2A)",
               "DE UCC 9": "Delaware UCC Article 9 (6 Del. C. ch. 9)", "DLLCA": "Delaware Limited Liability Company Act (6 Del. C. ch. 18)",
               "DRULPA": "Delaware Revised Uniform Limited Partnership Act (6 Del. C. ch. 17)"},
    ),
    "US-FL": Regels(
        None,
        ("FBCA", "FRLLCA", "FL UCC 1", "FL UCC 2", "FL UCC 9", "FL Lim.", "FL Usury", "FL Neg.", "FDUTPA"),
        stijl="§",
        nummer=_NUMMER,
        namen={"FBCA": "Florida Business Corporation Act (Fla. Stat. ch. 607)", "FRLLCA": "Florida Revised Limited Liability Company Act (Fla. Stat. ch. 605)",
               "FL UCC 1": "Florida UCC: General Provisions (Fla. Stat. ch. 671)", "FL UCC 2": "Florida UCC: Sales (Fla. Stat. ch. 672)",
               "FL UCC 9": "Florida UCC: Secured Transactions (Fla. Stat. ch. 679)", "FL Lim.": "Limitations of Actions (Fla. Stat. ch. 95)",
               "FL Usury": "Interest and Usury (Fla. Stat. ch. 687)", "FL Neg.": "Negligence (Fla. Stat. ch. 768)",
               "FDUTPA": "Florida Deceptive and Unfair Trade Practices Act (Fla. Stat. ch. 501, part II)"},
    ),
    "US-PA": Regels(
        None,
        ("PA UCC", "PA Corp.", "PA Jud."),
        stijl="§",
        nummer=_NUMMER_PA,
        namen={"PA UCC": "Pennsylvania Commercial Code (13 Pa.C.S.)",
               "PA Corp.": "Pennsylvania Corporations and Unincorporated Associations (15 Pa.C.S.)",
               "PA Jud.": "Pennsylvania Judiciary and Judicial Procedure (42 Pa.C.S.)"},
    ),
    "US-TX": Regels(
        None,
        ("TX UCC 1", "TX UCC 2", "TX UCC 9", "TX DTPA", "TX Corp.", "TX LLC", "TX Lim."),
        stijl="§",
        nummer=r"\d+[A-Z]?\.\d+[A-Z]?",
        namen={"TX UCC 1": "Texas Uniform Commercial Code: General Provisions (Bus. & Com. Code ch. 1)",
               "TX UCC 2": "Texas Uniform Commercial Code: Sales (Bus. & Com. Code ch. 2)",
               "TX UCC 9": "Texas Uniform Commercial Code: Secured Transactions (Bus. & Com. Code ch. 9)",
               "TX DTPA": "Texas Deceptive Trade Practices (Bus. & Com. Code ch. 17, incl. DTPA)",
               "TX Corp.": "Texas For-Profit Corporations (Bus. Orgs. Code ch. 21)",
               "TX LLC": "Texas Limited Liability Companies (Bus. Orgs. Code ch. 101)",
               "TX Lim.": "Texas Limitations (Civ. Prac. & Rem. Code ch. 16)"},
    ),
    "US-SC": Regels(
        None,
        ("SC UCC 1", "SC UCC 2", "SC UCC 9", "SCUTPA", "SC LLC", "SC Lim."),
        stijl="§",
        nummer=r"\d+-\d+-\d+[A-Z]?",
        namen={"SC UCC 1": "South Carolina Uniform Commercial Code: General Provisions (Title 36, Chapter 1)",
               "SC UCC 2": "South Carolina Uniform Commercial Code: Sales (Title 36, Chapter 2)",
               "SC UCC 9": "South Carolina Uniform Commercial Code: Secured Transactions (Title 36, Chapter 9)",
               "SCUTPA": "South Carolina Unfair Trade Practices Act (Title 39, Chapter 5)",
               "SC LLC": "South Carolina Uniform Limited Liability Company Act of 1996 (Title 33, Chapter 44)",
               "SC Lim.": "South Carolina Limitation of Civil Actions (Title 15, Chapter 3)"},
    ),
    "US-IN": Regels(
        None,
        ("IN UCC", "IN Corp.", "IN LLC", "IN Cons.", "IN Lim."),
        stijl="§",
        nummer=r"\d+(?:\.\d+)?(?:-\d+(?:\.\d+)?){3}",
        namen={"IN UCC": "Indiana Uniform Commercial Code (IC 26-1)",
               "IN Corp.": "Indiana Business Corporation Law (IC 23-1)",
               "IN LLC": "Indiana Business Flexibility Act: Limited Liability Companies (IC 23-18)",
               "IN Cons.": "Indiana Consumer Sales (IC 24-5, incl. Deceptive Consumer Sales Act)",
               "IN Lim.": "Indiana Limitation of Actions (IC 34-11)"},
    ),
    "US-CT": Regels(
        None,
        ("CT UCC 2", "CT UCC 9", "CUTPA", "CT Cons.", "CT CBCA", "CT LLC", "CT Lim."),
        stijl="§",
        nummer=r"\d+a?-(?:\d+[A-Z]?-)?\d+[a-z]*",
        namen={"CT UCC 2": "Connecticut Uniform Commercial Code: Sales (Title 42a, Article 2)",
               "CT UCC 9": "Connecticut Uniform Commercial Code: Secured Transactions (Title 42a, Article 9)",
               "CUTPA": "Connecticut Unfair Trade Practices Act (Chapter 735a)",
               "CT Cons.": "Connecticut Consumer Contracts (Chapter 742)",
               "CT CBCA": "Connecticut Business Corporation Act (Chapter 601)",
               "CT LLC": "Connecticut Uniform Limited Liability Company Act (Chapter 613a)",
               "CT Lim.": "Connecticut Statute of Limitations (Chapter 926)"},
    ),
    "US-CO": Regels(
        None,
        ("CO UCC 1", "CO UCC 2", "CO UCC 9", "CCPA (CO)", "CO LLC", "CO Lim."),
        stijl="§",
        nummer=r"\d+(?:\.\d+)?-\d+(?:\.\d+)?-\d+(?:\.\d+)?",
        namen={"CO UCC 1": "Colorado Uniform Commercial Code: General Provisions (C.R.S. title 4, article 1)",
               "CO UCC 2": "Colorado Uniform Commercial Code: Sales (C.R.S. title 4, article 2)",
               "CO UCC 9": "Colorado Uniform Commercial Code: Secured Transactions (C.R.S. title 4, article 9)",
               "CCPA (CO)": "Colorado Consumer Protection Act (C.R.S. title 6, article 1)",
               "CO LLC": "Colorado Limited Liability Company Act (C.R.S. title 7, article 80)",
               "CO Lim.": "Colorado Limitations: Personal Actions (C.R.S. title 13, article 80)"},
    ),
}

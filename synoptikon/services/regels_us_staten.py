"""Citeerregels voor Amerikaanse staten (#214): Delaware, Florida en Pennsylvania (13, 15 en 42 Pa.C.S.).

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
}

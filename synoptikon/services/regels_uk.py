"""Citeerregels voor Schotland en Noord-Ierland (#286).

Een Act of the Scottish Parliament telt in sections (`s 1 TC(S)A 2003`), een Northern Ireland Order in articles
(`art. 3 LO(NI) 1989`).
"""
from __future__ import annotations

from .artikelen import Regels

_SC = {
    "AWI(S)A 2000": "Adults with Incapacity (Scotland) Act 2000",
    "AFT(S)A 2000": "Abolition of Feudal Tenure etc. (Scotland) Act 2000",
    "TC(S)A 2003": "Title Conditions (Scotland) Act 2003",
    "FL(S)A 2006": "Family Law (Scotland) Act 2006",
    "BD(S)A 2007": "Bankruptcy and Diligence etc. (Scotland) Act 2007",
}
_NIR = {
    "CA(NI) 1986": "Companies (Northern Ireland) Order 1986",
    "IO(NI) 1989": "Insolvency (Northern Ireland) Order 1989",
    "LO(NI) 1989": "Limitation (Northern Ireland) Order 1989",
    "ERO(NI) 1996": "Employment Rights (Northern Ireland) Order 1996",
    "FH&DVO(NI) 1998": "Family Homes and Domestic Violence (Northern Ireland) Order 1998",
}

REGELS = {
    "SC": Regels(None, tuple(_SC), stijl="s", nummer=r"\d+[A-Z]{0,3}", namen=_SC),
    "GB-NIR": Regels(None, tuple(_NIR), nummer=r"\d+[A-Z]{0,3}", namen=_NIR),
}

"""Citeerregels voor Ontario (#251): wetten met secties, geciteerd als `s 5 OBCA` of `s. 5 Limitations Act`."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "CA-ON": Regels(
        None,
        ("OBCA", "SGA", "CPA", "LA", "CJA"),
        stijl="s",
        nummer=r"\d+(?:\.\d+)?[A-Z]?",
        namen={"OBCA": "Business Corporations Act (RSO 1990 c. B.16)", "SGA": "Sale of Goods Act (RSO 1990 c. S.1)",
               "CPA": "Consumer Protection Act, 2002 (SO 2002 c. 30, Sched. A)",
               "LA": "Limitations Act, 2002 (SO 2002 c. 24, Sched. B)", "CJA": "Courts of Justice Act (RSO 1990 c. C.43)"},
    ),
}

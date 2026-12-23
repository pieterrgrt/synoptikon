"""Citeerregels voor Zuid-Australië, West-Australië, Tasmanië (#236) en het Northern Territory (#266): wetten met sections, geciteerd als `s 5 SGA`."""
from __future__ import annotations

from .artikelen import Regels

_NR = r"[A-Z]?\d+[A-Z]{0,2}"

REGELS: dict[str, Regels] = {
    "AU-SA": Regels(None, ("SGA", "LAA", "FTA", "CLA"), stijl="s", nummer=_NR,
                    namen={"SGA": "Sale of Goods Act 1895 (SA)", "LAA": "Limitation of Actions Act 1936 (SA)",
                           "FTA": "Fair Trading Act 1987 (SA)", "CLA": "Civil Liability Act 1936 (SA)"}),
    "AU-WA": Regels(None, ("SGA", "LA", "FTA", "CLA"), stijl="s", nummer=_NR,
                    namen={"SGA": "Sale of Goods Act 1895 (WA)", "LA": "Limitation Act 2005 (WA)",
                           "FTA": "Fair Trading Act 2010 (WA)", "CLA": "Civil Liability Act 2002 (WA)"}),
    "AU-TAS": Regels(None, ("SGA", "CLA", "LA", "ACLTA"), stijl="s", nummer=_NR,
                     namen={"SGA": "Sale of Goods Act 1896 (Tas)", "CLA": "Civil Liability Act 2002 (Tas)",
                            "LA": "Limitation Act 1974 (Tas)", "ACLTA": "Australian Consumer Law (Tasmania) Act 2010"}),
    "AU-NT": Regels(None, ("SGA", "LA", "CAFTA", "PILDA"), stijl="s", nummer=_NR,
                    namen={"SGA": "Sale of Goods Act 1972 (NT)", "LA": "Limitation Act 1981 (NT)",
                           "CAFTA": "Consumer Affairs and Fair Trading Act 1990 (NT)",
                           "PILDA": "Personal Injuries (Liabilities and Damages) Act 2003 (NT)"}),
}

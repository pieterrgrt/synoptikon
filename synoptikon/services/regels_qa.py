"""Citeerregels voor Qatar (#272): zonder afkorting is het Burgerlijk Wetboek bedoeld, bv. `art. 1 Const`."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "QA": Regels(
        "CC",
        ("Const", "CP", "CCom", "CPC", "CCo", "Lab", "CrPC"),
        nummer=r"\d+(?:\s*مكرر(?:\s*\d+)?)?",
        namen={
            "CC": "القانون المدني (Burgerlijk Wetboek, wet 22/2004)",
            "Const": "الدستور الدائم (Grondwet)",
            "CP": "قانون العقوبات (Strafwetboek, wet 11/2004)",
            "CCom": "قانون التجارة (Handelswetboek, wet 27/2006)",
            "CPC": "قانون المرافعات المدنية والتجارية (burgerlijk proces, wet 13/1990)",
            "CCo": "قانون الشركات التجارية (Vennootschapswet, wet 11/2015)",
            "Lab": "قانون العمل (Arbeidswet, wet 14/2004)",
            "CrPC": "قانون الإجراءات الجنائية (strafproces, wet 23/2004)",
        },
    ),
}

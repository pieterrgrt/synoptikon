"""Citeerregels voor Oman (#272): `art. 1 CC` (Burgerlijk Wetboek), `art. 1 CCom`, `art. 1 CP`, enz."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "OM": Regels(
        "CC",
        ("Basic", "CCom", "CP", "CPC", "CrPC", "Evid", "Lab", "CCo"),
        nummer=r"\d+(?:\s*مكرر)?",
        namen={
            "CC": "قانون المعاملات المدنية (Burgerlijk Wetboek, KB 29/2013)",
            "Basic": "النظام الأساسي للدولة (Basisstatuut, KB 6/2021)",
            "CCom": "قانون التجارة (Handelswetboek, KB 55/90)",
            "CP": "قانون الجزاء (Strafwetboek, KB 7/2018)",
            "CPC": "قانون الإجراءات المدنية والتجارية (burgerlijke en handelsproces, KB 29/2002)",
            "CrPC": "قانون الإجراءات الجزائية (strafproces, KB 97/99)",
            "Evid": "قانون الإثبات (Bewijswet, KB 68/2008)",
            "Lab": "قانون العمل (Arbeidswet, KB 53/2023)",
            "CCo": "قانون الشركات التجارية (Vennootschapswet, KB 18/2019)",
        },
    ),
}

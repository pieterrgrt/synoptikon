"""Citeerregels voor Palestina (#311): `art. 1 BL PS`-stijl, met de afkortingen hieronder."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "PS": Regels(
        "BL",
        ('CCom', 'CCo', 'CPC', 'Ev', 'CrPC', 'Lab', 'CPL'),
        nummer=r"\d+(?:\s*مكرر)?",
        namen={
            "BL": "القانون الأساسي المعدل لسنة 2003",
            "CCom": "قانون التجارة رقم 12 لسنة 1966",
            "CCo": "قرار بقانون رقم 42 لسنة 2021 بشأن الشركات",
            "CPC": "قانون أصول المحاكمات المدنية والتجارية رقم 2 لسنة 2001",
            "Ev": "قانون البينات في المواد المدنية والتجارية رقم 4 لسنة 2001",
            "CrPC": "قانون الإجراءات الجزائية رقم 3 لسنة 2001",
            "Lab": "قانون العمل رقم 7 لسنة 2000",
            "CPL": "قانون حماية المستهلك رقم 21 لسنة 2005",
        },
    ),
}

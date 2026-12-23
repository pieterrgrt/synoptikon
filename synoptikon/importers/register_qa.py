"""Registerregels voor Qatar (#272): de Grondwet en de kernwetten van Al Meezan; zie `al_meezan.py`."""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("QA", None, "al_meezan", "41003d1a-cbd9-4dc3-bc21-fa6e4565c2d7", "القانون المدني (قانون رقم 22 لسنة 2004)", systematiek=True),
    *[Wet("QA", afk, "al_meezan", wet_id, titel, systematiek=True) for afk, wet_id, titel in (
        ("Const", "8e6147cb-a8a8-4378-b59f-6f85d59b83f3", "الدستور الدائم لدولة قطر"),
        ("CP", "415d8273-12e0-4e2c-aa02-5c0bf0a5c53c", "قانون العقوبات (قانون رقم 11 لسنة 2004)"),
        ("CCom", "41dac9e8-6191-4518-83c7-edafe16377e3", "قانون التجارة (قانون رقم 27 لسنة 2006)"),
        ("CPC", "5c9caa69-4dc1-4d92-9543-9ba236171476", "قانون المرافعات المدنية والتجارية (قانون رقم 13 لسنة 1990)"),
        ("CCo", "66253e38-5696-4b73-84a8-e7696d9508e5", "قانون الشركات التجارية (قانون رقم 11 لسنة 2015)"),
        ("Lab", "800cf3cc-7799-4405-a5eb-c16408300d73", "قانون العمل (قانون رقم 14 لسنة 2004)"),
        ("CrPC", "a8a7fe99-6d30-4ea2-b1fd-55c7a6c1b27e", "قانون الإجراءات الجنائية (قانون رقم 23 لسنة 2004)"),
    )],
]

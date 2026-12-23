"""Registerregels voor Oman (#272). Bron: qanoon.om (tweede bron, HTML); zie `om.py`.

Kernwetten: het Basisstatuut, het Burgerlijk Wetboek, het Handelswetboek, het Strafwetboek, de burgerlijke en
strafvordering, het bewijs-, arbeids- en vennootschapsrecht. De id is het pad onder https://qanoon.om/p/.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("OM", None, "om", "2013/rd2013029", "مرسوم سلطاني رقم 29 / 2013 بإصدار قانون المعاملات المدنية", systematiek=True),
    Wet("OM", "Basic", "om", "2021/l2021006", "مرسوم سلطاني رقم 6 / 2021 بإصدار النظام الأساسي للدولة", systematiek=True),
    Wet("OM", "CCom", "om", "1990/l1990055", "مرسوم سلطاني رقم 55 / 90 بإصدار قانون التجارة", systematiek=True),
    Wet("OM", "CP", "om", "2018/l2018007", "مرسوم سلطاني رقم 7 / 2018 بإصدار قانون الجزاء", systematiek=True),
    Wet("OM", "CPC", "om", "2002/l2002029", "مرسوم سلطاني رقم 29 / 2002 بإصدار قانون الإجراءات المدنية والتجارية", systematiek=True),
    Wet("OM", "CrPC", "om", "1999/l1999097", "مرسوم سلطاني رقم 97 / 99 بإصدار قانون الإجراءات الجزائية", systematiek=True),
    Wet("OM", "Evid", "om", "2008/rd2008068", "مرسوم سلطاني رقم 68 / 2008 بإصدار قانون الإثبات في المعاملات المدنية والتجارية", systematiek=True),
    Wet("OM", "Lab", "om", "2023/l2023053", "مرسوم سلطاني رقم 53 / 2023 بإصدار قانون العمل", systematiek=True),
    Wet("OM", "CCo", "om", "2019/rd2019018", "مرسوم سلطاني رقم 18 / 2019 بإصدار قانون الشركات التجارية", systematiek=True),
]

"""Registerregels voor Oman (#272). Bron: mjla.gov.om (officiële wettenbank, pdf met tekstlaag).

robots.txt (23-12-2026) sluit alleen /search en /statistics uit; /laws/ en /images/laws/file/ zijn toegestaan.
De namen van de pdf's zijn Book<n>.pdf; de id in het register is die Book-naam. Kernwetten: het Basisstatuut,
het Burgerlijk Wetboek, het Handelswetboek, het Strafwetboek, de burgerlijke en strafvordering, het bewijs-,
arbeids- en vennootschapsrecht.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("OM", None, "om", "Book22924", "مرسوم سلطاني رقم 29 / 2013 بإصدار قانون المعاملات المدنية", systematiek=True),
    Wet("OM", "Basic", "om", "Book871678", "مرسوم سلطاني رقم 6 / 2021 بإصدار النظام الأساسي للدولة", systematiek=True),
    Wet("OM", "CCom", "om", "Book985841", "مرسوم سلطاني رقم 55 / 90 بإصدار قانون التجارة", systematiek=True),
    Wet("OM", "CP", "om", "Book420409", "مرسوم سلطاني رقم 7 / 2018 بإصدار قانون الجزاء", systematiek=True),
    Wet("OM", "CPC", "om", "Book343240", "مرسوم سلطاني رقم 29 / 2002 بإصدار قانون الإجراءات المدنية والتجارية", systematiek=True),
    Wet("OM", "CrPC", "om", "Book371533", "مرسوم سلطاني رقم 97 / 99 بإصدار قانون الإجراءات الجزائية", systematiek=True),
    Wet("OM", "Evid", "om", "Book542897", "مرسوم سلطاني رقم 68 / 2008 بإصدار قانون الإثبات في المعاملات المدنية والتجارية", systematiek=True),
    Wet("OM", "Lab", "om", "Book524081", "مرسوم سلطاني رقم 53 / 2023 بإصدار قانون العمل", systematiek=True),
    Wet("OM", "CCo", "om", "Book938018", "مرسوم سلطاني رقم 18 / 2019 بإصدار قانون الشركات التجارية", systematiek=True),
]

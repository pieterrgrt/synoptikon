"""Registerregels voor Palestina (#311). Bron: Maqam (An-Najah-universiteit, tweede bron), zie `importers/maqam.py`."""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("PS", None, "maqam", "11", "القانون الأساسي المعدل لسنة 2003", systematiek=True),
    Wet("PS", 'CCom', "maqam", "16", "قانون التجارة رقم 12 لسنة 1966", systematiek=True),
    Wet("PS", 'CCo', "maqam", "1211", "قرار بقانون رقم 42 لسنة 2021 بشأن الشركات", systematiek=True),
    Wet("PS", 'CPC', "maqam", "4", "قانون أصول المحاكمات المدنية والتجارية رقم 2 لسنة 2001", systematiek=True),
    Wet("PS", 'Ev', "maqam", "8", "قانون البينات في المواد المدنية والتجارية رقم 4 لسنة 2001", systematiek=True),
    Wet("PS", 'CrPC', "maqam", "20", "قانون الإجراءات الجزائية رقم 3 لسنة 2001", systematiek=True),
    Wet("PS", 'Lab', "maqam", "1", "قانون العمل رقم 7 لسنة 2000", systematiek=True),
    Wet("PS", 'CPL', "maqam", "84", "قانون حماية المستهلك رقم 21 لسنة 2005", systematiek=True),
]

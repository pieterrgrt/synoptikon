"""Registerregels voor Burkina Faso, Kaapverdië, Vanuatu en Zambia (#318); bronnen in `pdfwet.py`, `pdfsecties.py`
en `zmpdf.py`."""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("BF", "CstBF", "pdfwet", "bf-constitution", "Constitution du Burkina Faso (1991, révisée en 2015)", systematiek=True),
    Wet("CV", "CRCV", "pdfwet", "cv-constituicao", "Constituição da República de Cabo Verde (2010)", systematiek=True),
    Wet("VU", "CoVU", "pdfsecties", "vu-constitution", "Constitution of the Republic of Vanuatu", systematiek=True),
    Wet("ZM", "CAZ", "zmpdf", "zm-companies", "Companies Act, 2017", systematiek=True),
    Wet("ZM", "ECAZ", "zmpdf", "zm-employment", "Employment Code Act, 2019", systematiek=True),
]

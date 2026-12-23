"""Registerregels voor de grondwetten van Kenia en Moldavië (#319); zie `grondwetpdf.py`."""
from __future__ import annotations

from .grondwetpdf import BRONNEN
from .register import Wet

WETTEN: list[Wet] = [
    Wet(code, afk, "grondwetpdf", wet_id, BRONNEN[wet_id][0], systematiek=True)
    for code, afk, wet_id in (("KE", "CoK", "ke-constitution"), ("MD", "CoRM", "md-constitution"))
]

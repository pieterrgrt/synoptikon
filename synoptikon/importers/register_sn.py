"""Registerregels voor Senegal (#225). Bron: Primature du Sénégal (primature.sn), de Constitution als HTML.

robots.txt (22-12-2026) sluit /core/, /profiles/, /admin/, /search/ en enkele Drupal-paden uit; de publicaties
onder /publications/lois-et-reglements/ zijn toegestaan. Alleen de Constitution is als bruikbare HTML-kernwet
opgenomen; de overige Senegalese codes staan er niet als geconsolideerde open HTML.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("SN", "CSN", "primature_sn", "loi-ndeg-2001-03-du-22-janvier-2001-portant-constitution-modifiee",
        "Constitution de la République du Sénégal", systematiek=True),
]

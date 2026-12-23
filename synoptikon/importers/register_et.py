"""Registerregels voor Ethiopië (#313). Importer `enwet`.

Ministry of Justice (justice.gov.et; robots.txt sluit alleen /wp-admin/ uit): tweetalige pdf uit de Federal Negarit Gazette, het Engels achterin. (23-12-2026)
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("ET", afk, "enwet", i, t, systematiek=True) for afk, i, t in [
        ("EthComC", "et-commercial-code", "Commercial Code of Ethiopia (2021)"),
    ]
]

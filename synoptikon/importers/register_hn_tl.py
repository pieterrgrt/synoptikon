"""Registerregels voor Honduras en Timor-Leste (#315). Alle teksten zijn pdf's met tekstlaag (importer `pdfwet`).

HN: bibliotheek van het Tribunal Superior de Cuentas (tsc.gob.hn; robots.txt sluit alleen /wp-admin/ uit, 23-12-2026).
Het Código Civil en het Código de Comercio zijn daar niet gevonden. TL: Jornal da República (mj.gov.tl/jornal;
robots.txt: Crawl-delay 10, de pdf's zijn toegestaan, 23-12-2026).
Het Código de Processo Civil staat er alleen tweetalig (Portugees en Tetum door elkaar) en ontbreekt daarom.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    *[Wet("HN", afk, "pdfwet", i, t, systematiek=True) for afk, i, t in [
        ("CRHN", "hn-constitucion", "Constitución de la República de Honduras"),
        ("CFHN", "hn-familia", "Código de Familia de Honduras"),
        ("CPCHN", "hn-procesal-civil", "Código Procesal Civil de Honduras"),
        ("CTHN", "hn-trabajo", "Código del Trabajo de Honduras"),
        ("CTRHN", "hn-tributario", "Código Tributario de Honduras"),
    ]],
    *[Wet("TL", afk, "pdfwet", i, t, systematiek=True) for afk, i, t in [
        ("CRDTL", "tl-constituicao", "Constituição da República Democrática de Timor-Leste"),
        ("CCTL", "tl-civil", "Código Civil de Timor-Leste"),
    ]],
]

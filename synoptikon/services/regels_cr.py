"""Citeerregels voor Costa Rica (#253): `art. 45 CPCR` (Constitución Política), `art. 1045 CCCR` (Código Civil)."""
from __future__ import annotations

from .artikelen import _LAT, Regels

REGELS = {
    "CR": Regels(
        None,
        ("CPCR", "CCCR", "CComCR", "LPCDCCR", "LPDCR", "CTCR", "CPCCR", "CFCR", "CPenCR"),
        nummer=rf"\d+(?:\s?(?:{_LAT}))?",
        namen={"CPCR": "Constitución Política de Costa Rica", "CCCR": "Código Civil de Costa Rica",
               "CComCR": "Código de Comercio (Ley 3284)", "LPCDCCR": "Ley de Promoción de la Competencia y Defensa Efectiva del Consumidor (Ley 7472)",
               "LPDCR": "Ley de Protección de datos personales (Ley 8968)", "CTCR": "Código de Trabajo", "CPCCR": "Código Procesal Civil (Ley 9342)",
               "CFCR": "Código de Familia", "CPenCR": "Código Penal"},
    ),
}

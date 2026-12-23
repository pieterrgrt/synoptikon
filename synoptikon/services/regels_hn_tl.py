"""Citeerregels voor Honduras en Timor-Leste (#315): `art. 1 CRHN`, `art. 483 CCTL`."""
from __future__ import annotations

from .artikelen import _LAT, Regels

_NUMMER = rf"\d+(?:\s?(?:{_LAT}))?"

REGELS = {
    "HN": Regels(
        None,
        ("CRHN", "CFHN", "CPCHN", "CTHN", "CTRHN"),
        nummer=_NUMMER,
        namen={"CRHN": "Constitución de la República de Honduras", "CFHN": "Código de Familia de Honduras",
               "CPCHN": "Código Procesal Civil de Honduras", "CTHN": "Código del Trabajo de Honduras",
               "CTRHN": "Código Tributario de Honduras"},
    ),
    "TL": Regels(
        None,
        ("CRDTL", "CCTL", "CPCTL"),
        nummer=_NUMMER,
        namen={"CRDTL": "Constituição da República Democrática de Timor-Leste", "CCTL": "Código Civil de Timor-Leste",
               "CPCTL": "Código de Processo Civil de Timor-Leste"},
    ),
}

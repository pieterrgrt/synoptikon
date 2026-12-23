"""Citeerregels voor Angola (#317): artikelen, ook ingevoegde als 12-A."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "AO": Regels(
        None,
        ("LGT", "CP", "CPP", "CPA", "CPT", "LREI"),
        nummer=r"\d+(?:-[A-Z])?",
        namen={"LGT": "Lei Geral do Trabalho", "CP": "Código Penal (Angola)", "CPP": "Código do Processo Penal (Angola)",
               "CPA": "Código do Procedimento Administrativo (Angola)", "CPT": "Código de Processo do Trabalho (Angola)",
               "LREI": "Lei da Recuperação de Empresas e da Insolvência"},
    ),
}

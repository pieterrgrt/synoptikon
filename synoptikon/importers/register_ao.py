"""Registerregels voor Angola (#317). Bron: LEX.AO, zie `importers/lexao.py`."""
from __future__ import annotations

from .register import Wet

_AN = "assembleia-nacional/"

WETTEN: list[Wet] = [
    *[Wet("AO", afk, "lexao", _AN + i, t, systematiek=True) for afk, i, t in [
        ("CRA", "2021/lei-n-o-18-21-de-16-de-agosto", "Constituição da República de Angola (herziening 2021)"),
        ("LGT", "2023/lei-n-o-12-23-de-27-de-dezembro", "Lei Geral do Trabalho (Lei n.º 12/23)"),
        ("CP", "2020/lei-n-o-38-20-de-11-de-novembro", "Código Penal (Lei n.º 38/20)"),
        ("CPP", "2020/lei-n-o-39-20-de-11-de-novembro", "Código do Processo Penal (Lei n.º 39/20)"),
        ("CPA", "2022/lei-n-o-31-22-de-30-de-agosto", "Código do Procedimento Administrativo (Lei n.º 31/22)"),
        ("CPT", "2024/lei-n-o-2-24-de-19-de-marco", "Código de Processo do Trabalho (Lei n.º 2/24)"),
        ("LREI", "2021/lei-n-o-13-21-de-10-de-maio", "Regime Jurídico da Recuperação de Empresas e da Insolvência (Lei n.º 13/21)"),
    ]],
]

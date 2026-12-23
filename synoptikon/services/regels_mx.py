"""Citeerregels voor Mexico (#316): `art. 1910 CCF`, `art. 1390 bis 1 CCom`."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "MX": Regels(
        "CCF", ("CPEUM", "CCom", "LGSM", "LFPC", "CNPCF"),
        nummer=r"\d+(?:-[A-Z])?(?:\s?(?:bis|ter|qu[aá]ter|quintus|qu[ií]nquies|sexies|septies|octies|nonies|decies|"
               r"undecies|duodecies|terdecies|quaterdecies|quindecies)(?:\s\d+)?)?",
        namen={"CCF": "Código Civil Federal", "CPEUM": "Constitución Política de los Estados Unidos Mexicanos",
               "CCom": "Código de Comercio", "LGSM": "Ley General de Sociedades Mercantiles",
               "LFPC": "Ley Federal de Protección al Consumidor",
               "CNPCF": "Código Nacional de Procedimientos Civiles y Familiares"},
    ),
}

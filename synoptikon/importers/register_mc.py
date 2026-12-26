"""Registerregels voor Monaco (#62, #470). Bron: LégiMonaco, zie `importers/legimonaco.py`."""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("MC", "CCMC", "legimonaco", "code-civil", "Code civil (Monaco)", systematiek=True),
    *[Wet("MC", afk, "legimonaco", i, t, systematiek=True) for afk, i, t in [
        ("ConstMC", "constitution", "Constitution de la Principauté de Monaco (1962)"),
        ("CComMC", "code-commerce", "Code de commerce (Monaco)"),
        ("CDIPMC", "code-droit-international-prive", "Code de droit international privé (Monaco)"),
        ("CPCMC", "code-procedure-civile", "Code de procédure civile (Monaco)"),
        ("CPenMC", "code-penal", "Code pénal (Monaco)"),
        ("CPPMC", "code-procedure-penale", "Code de procédure pénale (Monaco)"),
        ("CMerMC", "code-mer", "Code de la mer (Monaco)"),
        ("CEnvMC", "code-environnement", "Code de l'environnement (Monaco)"),
        ("LPDMC", "tnc/loi/2024/12-03-1.565", "Loi n° 1.565 relative à la protection des données personnelles (Monaco)"),
        ("LNumMC", "tnc/loi/2011/08-02-1.383", "Loi n° 1.383 pour une Principauté numérique"),
        ("LCTMC", "tnc/loi/1963/03-16-729", "Loi n° 729 concernant le contrat de travail (Monaco)"),
    ]],
]

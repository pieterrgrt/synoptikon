"""Citeerregels voor Burkina Faso, Kaapverdië, Vanuatu en Zambia (#318)."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "BF": Regels(None, ("CstBF",), nummer=r"\d+(?:-A)?", namen={"CstBF": "Constitution du Burkina Faso"}),
    "CV": Regels(None, ("CRCV",), namen={"CRCV": "Constituição da República de Cabo Verde"}),
    "VU": Regels(None, ("CoVU",), stijl="s", nummer=r"\d+[A-Z]?", namen={"CoVU": "Constitution of Vanuatu"}),
    "ZM": Regels(None, ("CAZ", "ECAZ"), stijl="s", nummer=r"\d+[A-Z]?",
                 namen={"CAZ": "Companies Act (Zambia)", "ECAZ": "Employment Code Act (Zambia)"}),
}

"""Citeerregels voor Vietnam (#317): artikelen ("Điều")."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "VN": Regels(
        "BLDS",
        ("HP", "LDN", "BLLĐ", "BVNTD", "BLTTDS"),
        nummer=r"\d+",
        namen={"BLDS": "Bộ luật Dân sự", "HP": "Hiến pháp Việt Nam", "LDN": "Luật Doanh nghiệp", "BLLĐ": "Bộ luật Lao động",
               "BVNTD": "Luật Bảo vệ quyền lợi người tiêu dùng", "BLTTDS": "Bộ luật Tố tụng dân sự"},
    ),
}

"""Registerregels voor Vietnam (#317). Bron: de Công báo, zie `importers/congbao.py`; het id is de paginanaam onder ``/van-ban/``."""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    *[Wet("VN", afk, "congbao", i, t, systematiek=True) for afk, i, t in [
        ("BLDS", "luat-so-91-2015-qh13-18397", "Bộ luật Dân sự (91/2015/QH13)"),
        ("HP", "so-hien-phap-11012", "Hiến pháp (2013)"),
        ("LDN", "luat-so-59-2020-qh14-31674", "Luật Doanh nghiệp (59/2020/QH14)"),
        ("BLLĐ", "nghi-quyet-so-45-2019-qh14-30232", "Bộ luật Lao động (45/2019/QH14)"),
        ("BVNTD", "luat-so-19-2023-qh15-39843", "Luật Bảo vệ quyền lợi người tiêu dùng (19/2023/QH15)"),
        ("BLTTDS", "luat-so-92-2015-qh13-18411", "Bộ luật Tố tụng dân sự (92/2015/QH13)"),
    ]],
]

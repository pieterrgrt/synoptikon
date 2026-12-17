"""US: de titels van de US Code, zoals uscode.house.gov ze in de laatste release point aanbiedt.

Download: https://uscode.house.gov/download.html linkt per titel naar een zip (`xml_usc42@119-21.zip`) en daarnaast
naar één zip met alle titels (`xml_uscAll@119-21.zip`). `titels()` leest die lijst en geeft de titelnummers terug
als `usc42` (zonder voorloopnul, met letter als die er is: `usc5a`)."""
from __future__ import annotations

import re

from .http import client

URL = "https://uscode.house.gov/download.html"
_TITEL = re.compile(r"xml_usc(\d+)([a-zA-Z]?)@")


def titels(html: str | None = None) -> set[str]:
    if html is None:
        with client(timeout=60.0) as c:
            r = c.get(URL)
            r.raise_for_status()
            html = r.text
    return {"usc" + (cijfers.lstrip("0") or "0") + letter for cijfers, letter in _TITEL.findall(html)}

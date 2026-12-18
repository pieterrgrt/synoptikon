"""QC: de lijst van geldende wetten uit `Statutes_FR_Status.txt` in de zip op Données Québec.

De zip met de gecodificeerde wetten bevat `Statutes_FR_Status.txt`, één regel per wet:
`"CCQ-1991", "À jour au 15 octobre 2026", "J", "20261015"`. Het derde veld is de status: `J` = à jour (geldend),
`A` = abrogée en `R` = remplacée. De wetten met `J` vormen de noemer; de id's (`CCQ-1991`, `C-25.01`, …) zijn
dezelfde vorm als de `wet_id` van `quebec.py`. We lezen alleen het statusbestand uit de zip met range-verzoeken
(zie `quebec.py`; robots.txt: Crawl-delay 10, /recherche/api/ uitgesloten).
"""
from __future__ import annotations

import csv
import io
import zipfile

from . import quebec
from .http import client


def geldende_wetten(status: str | bytes | None = None) -> set[str]:
    """De id's van alle wetten met status `J`; `status` is de inhoud van `Statutes_FR_Status.txt` voor tests."""
    if status is None:
        with client(timeout=180.0) as c:
            url = quebec.lois_zip_url(c)
            z = zipfile.ZipFile(io.BufferedReader(quebec._OpAfstand(c, url), buffer_size=1 << 18))
            status = z.read("Statutes_FR_Status.txt")
    if isinstance(status, bytes):
        status = status.decode("utf-8-sig", "replace")
    uit: set[str] = set()
    for regel in csv.reader(io.StringIO(status.lstrip("\ufeff")), skipinitialspace=True):
        if len(regel) >= 3 and regel[2].strip() == "J" and regel[0].strip():
            uit.add(regel[0].strip())
    return uit

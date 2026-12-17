"""CA: de lijst van geconsolideerde federale Acts uit de Justice Laws-mirror (justicecanada/laws-lois-xml).

`lookup/lookup.xml` (Open Government Licence – Canada) bevat een `<Statutes>`-deel met per `<Statute>` onder meer
`<ChapterNumber>`, `<Language>` en `<ConsolidateFlag>`; daarna een `<Regulations>`-deel dat we overslaan. We nemen
alle Engelse Statutes met `ConsolidateFlag` `True` en gebruiken `ChapterNumber` als id, precies zoals
`justicelaws.haal_op` ze opslaat (`C-46`, `I-15`). De Constitution Acts (`Const/1867`, `Const/1982`) staan niet in
deze lijst.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET

from .http import client

URL = "https://raw.githubusercontent.com/justicecanada/laws-lois-xml/main/lookup/lookup.xml"


def geldende_acts(data: bytes | None = None) -> set[str]:
    """De id's van alle geconsolideerde Engelse federale Acts; `data` is de XML zelf (voor tests)."""
    if data is None:
        with client() as c:
            r = c.get(URL)
            r.raise_for_status()
            data = r.content
    wortel = ET.fromstring(data)
    uit: set[str] = set()
    for statute in wortel.findall("./Statutes/Statute"):
        if statute.findtext("Language") != "en" or statute.findtext("ConsolidateFlag") != "True":
            continue
        nummer = (statute.findtext("ChapterNumber") or "").strip()
        if nummer:
            uit.add(nummer)
    return uit

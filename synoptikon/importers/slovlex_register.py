"""SK: de lijst van geldende zákony en ústavné zákony uit de open-data-API van Slov-Lex.

`GET https://api-gateway.slov-lex.sk/vyhladavanie/predpisZbierky/rozsirene` met
`ucinnyK={datum}&typPredp=Zakon&rows={rows}&start={offset}` (en idem `UstavnyZakon`)
geeft de wetten die op die datum gelden, met hun `iri` (`/SK/ZZ/1964/40/20260731`).
Wijzigingswetten (`… ktorým sa mení / dopĺňa …`) en `Zákon o zmene a doplnení …` zijn
geen zelfstandige wetten om te vergelijken en vallen weg. De API is open (geen sleutel),
`robots.txt` van www.slov-lex.sk staat alles toe. De peildatum is 18-12-2026.
"""
from __future__ import annotations

import re
from datetime import date

from .http import client

URL = "https://api-gateway.slov-lex.sk/vyhladavanie/predpisZbierky/rozsirene"
TYPEN = ("Zakon", "UstavnyZakon")
_NOVELA = re.compile(
    r"^\s*(?:Zákon|Ústavný zákon)\s+o\s+zmene\s+a\s+doplnení\b|"
    r"\bktorým sa\s+(?:mení|dopĺňa|menia|dopĺňajú|zrušuje)\b",
    re.I,
)
_IRI = re.compile(r"/SK/ZZ/(\d{4})/(\d+)(?:/\d{8})?$")


def _id(iri: str) -> str | None:
    m = _IRI.search(iri or "")
    return f"{m.group(1)}/{m.group(2)}" if m else None


def geldende_zakony(haal=None, datum: str | None = None, rows: int = 500) -> set[str]:
    """De `jaar/nummer`-ids van alle op `datum` geldende zákony, voor de dekkingsmeting."""
    datum = datum or date.today().isoformat()
    if haal is None:
        with client(timeout=120.0) as c:
            def haal(typ, start):  # noqa: E306
                r = c.get(URL, params={"ucinnyK": datum, "typPredp": typ, "rows": str(rows), "start": str(start)})
                r.raise_for_status()
                return r.json()
    uit: set[str] = set()
    for typ in TYPEN:
        start = 0
        while True:
            data = haal(typ, start)
            docs = data.get("docs") or []
            for doc in docs:
                if _NOVELA.search(doc.get("nazov") or ""):
                    continue
                wet_id = _id(doc.get("iri") or "")
                if wet_id:
                    uit.add(wet_id)
            start += len(docs)
            if len(docs) < rows or start >= (data.get("numFound") or 0) or not docs:
                break
    return uit

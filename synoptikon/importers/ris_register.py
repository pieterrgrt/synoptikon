"""AT: de lijst van geldende Bundesgesetze (BG) en Bundesverfassungsgesetze (BVG) uit de OGD-API van het RIS.

Bron: `GET https://data.bka.gv.at/ris/api/v2.6/Bundesrecht` met
`Applikation=BrKons&Typ=BG|BVG&Fassung.FassungVom=<datum>&DokumenteProSeite=OneHundred&Seitennummer=<n>`.
De API levert per paragraaf een document; we houden de unieke `Gesetzesnummer` over. Dat is dezelfde id die de
RIS-importer als `wet_id` opslaat (`importers/ris.py`), zodat de al ingelezen wetten meetellen.

Voorwaarden (data.bka.gv.at, 17-12-2026): de OGD-datasets van RIS staan onder CC BY 4.0 (Naamvermelding 4.0
Internationaal); de API vraagt hoogstens 0,5 verzoeken per seconde (twee seconden pauze), geen parallelle
verbindingen en massale ophaalacties aan te melden bij ris.it@bka.gv.at. robots.txt van data.bka.gv.at bevat
alleen sitemaps, geen Verboden regels. De wachttijd van twee seconden staat in `http.HOST_TUSSENTIJD`.

Id-vorm: de `Gesetzesnummer` als string, bijv. `10001622` (ABGB) of `10000138` (B-VG).
"""
from __future__ import annotations

from datetime import date

from .http import client

URL = "https://data.bka.gv.at/ris/api/v2.6/Bundesrecht"
SOORTEN = ("BG", "BVG")
PAGINA_GROOTTE = 100
_DOCUMENTEN_PER_PAGINA = "OneHundred"


def _documenten(data: dict) -> tuple[list[dict], int]:
    resultaat = data.get("OgdSearchResult") or {}
    if resultaat.get("Error"):
        fout = resultaat["Error"]
        raise ValueError(fout.get("Message") if isinstance(fout, dict) else str(fout))
    gezocht = resultaat.get("OgdDocumentResults") or {}
    hits = gezocht.get("Hits") or {}
    totaal = int(hits.get("#text") or 0) if isinstance(hits, dict) else int(hits or 0)
    refs = gezocht.get("OgdDocumentReference") or []
    if isinstance(refs, dict):
        refs = [refs]
    return refs, totaal


def _gesetzesnummer(ref: dict) -> str | None:
    meta = (ref.get("Data") or {}).get("Metadaten") or {}
    recht = meta.get("Bundesrecht") or {}
    konsolidiert = recht.get("BrKons") or {}
    nr = konsolidiert.get("Gesetzesnummer")
    return str(nr) if nr else None


def geldende_gesetze(haal=None, peildatum: date | None = None) -> set[str]:
    """De Gesetzesnummern van alle op `peildatum` geldende BG en BVG; `haal(params) -> dict` is er voor tests."""
    datum = (peildatum or date.today()).isoformat()
    uit: set[str] = set()
    c = None if haal is not None else client(timeout=120.0)
    try:
        for soort in SOORTEN:
            pagina = 1
            while True:
                params = {
                    "Applikation": "BrKons",
                    "Typ": soort,
                    "Fassung.FassungVom": datum,
                    "DokumenteProSeite": _DOCUMENTEN_PER_PAGINA,
                    "Seitennummer": str(pagina),
                }
                if haal is not None:
                    data = haal(params)
                else:
                    r = c.get(URL, params=params)
                    r.raise_for_status()
                    data = r.json()
                refs, totaal = _documenten(data)
                for ref in refs:
                    nr = _gesetzesnummer(ref)
                    if nr:
                        uit.add(nr)
                if not refs or len(refs) < PAGINA_GROOTTE or pagina * PAGINA_GROOTTE >= totaal:
                    break
                pagina += 1
    finally:
        if c is not None:
            c.close()
    return uit

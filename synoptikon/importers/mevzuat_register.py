"""TR: de lijst van geldende kanunlar uit de DataTables-zoekdienst van mevzuat.gov.tr.

De tab "Kanunlar" op https://www.mevzuat.gov.tr/ (het officiële Mevzuat Bilgi Sistemi van het presidentschap) vraagt
zijn lijst op met `POST https://www.mevzuat.gov.tr/Anasayfa/MevzuatDatatable` en een DataTables-JSON:
`{"draw": 1, "start": n, "length": 100, "parameters": {"AranacakIfade": "", "AranacakYer": "2", "TamCumle": false,
"MevzuatTur": "1", "GenelArama": false}}`. Het antwoord heeft `recordsTotal` en `data`; per rij staan `mevzuatNo`,
`mevzuatTur`, `mevzuatTertip` en `mevAdi`. De tab "Kanunlar" is de geldende lijst; de ingetrokken wetten staan in de
aparte tab "Mülga". `length` is hoogstens 100 (daarboven antwoordt de server met `FormValidate`).

Id-vorm als in `mevzuat.py`: het wetsnummer alleen (`4721`) voor tur=1 en tertip=5, anders `tur.tertip.nummer`
(bijv. `1.3.6551` voor de oudere wet nr. 6551 in tertip 3, of `0.1.22` voor een Osmaanse wet). robots.txt beperkt
alleen Googlebot (noindex op enkele paden); de voorwaarden zijn niet apart te openen (de voettekst vermeldt "Tüm
Hakları Saklıdır … Gizlilik, Kullanım ve Telif Hakları bildirimi").
"""
from __future__ import annotations

from .http import client

URL = "https://www.mevzuat.gov.tr/Anasayfa/MevzuatDatatable"
PER_PAGINA = 100


def _id(rij: dict) -> str:
    tur = str(rij.get("mevzuatTur") if rij.get("mevzuatTur") is not None else 1)
    tertip = str(rij.get("mevzuatTertip") or 5)
    nummer = str(rij.get("mevzuatNo") or "").strip()
    if tur == "1" and tertip == "5":
        return nummer
    return f"{tur}.{tertip}.{nummer}"


def _zoek(start: int, lengte: int, c) -> dict:
    r = c.post(URL, json={
        "draw": 1,
        "start": start,
        "length": lengte,
        "parameters": {
            "AranacakIfade": "",
            "AranacakYer": "2",
            "TamCumle": False,
            "MevzuatTur": "1",
            "GenelArama": False,
        },
    }, headers={"X-Requested-With": "XMLHttpRequest"})
    r.raise_for_status()
    try:
        return r.json()
    except ValueError as e:
        raise RuntimeError(f"mevzuat.gov.tr: geen JSON-antwoord ({r.text[:80]!r})") from e


def _loop(haal, per_pagina: int) -> set[str]:
    start = 0
    uit: set[str] = set()
    while True:
        antwoord = haal(start, per_pagina)
        rijen = antwoord.get("data") or []
        for rij in rijen:
            if rij.get("mevzuatNo") is not None:
                uit.add(_id(rij))
        start += len(rijen)
        totaal = int(antwoord.get("recordsTotal") or 0)
        if not rijen or len(rijen) < per_pagina or start >= totaal:
            break
    return uit


def geldende_wetten(haal=None, per_pagina: int = PER_PAGINA) -> set[str]:
    """De id's van alle geldende kanunlar; `haal(start, lengte) -> antwoord` is er voor tests."""
    if haal is not None:
        return _loop(haal, per_pagina)
    with client(timeout=120.0) as c:
        return _loop(lambda start, lengte: _zoek(start, lengte, c), per_pagina)

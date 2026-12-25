"""ID: de lijst van geldende Undang-Undang uit de JSON-API van JDIH Kementerian Sekretariat Negara.

Bron: `POST https://jdih.setneg.go.id/api/hukumproduk/produkhukum` met `jns: ["UU"]` (jdih.setneg.go.id;
robots.txt staat alles toe, nagekeken 17-12-2026). Het antwoord heeft `data` en `jml`; de lijst begint in 1983
(het KUHPerdata van 1847 staat er niet in), dus dit is geen volledig register en de dekkingsmeting gebruikt
methode `beste_bron`.

Mee tellen de UU's met `status_hukum` `berlaku` of `sebagian` (deels ingetrokken), zonder wijzigingswetten
(`PERUBAHAN …`), begrotingswetten (`ANGGARAN PENDAPATAN DAN BELANJA NEGARA …`) en hun verantwoording
(`PERTANGGUNGJAWABAN ATAS PELAKSANAAN …`), want dat zijn geen zelfstandige wetten om te vergelijken.

Id-vorm: `uu/<tahun>/<no_peraturan>` (bijv. `uu/2023/1` voor het nieuwe KUHP); dat wordt ook de `wet_id`
van de latere ID-importer.

Stand op 17-12-2026: 905 UU, waarvan 562 `berlaku`, 264 `sebagian` en 79 `dicabut`; na de selectie 665.
"""
from __future__ import annotations

import json
import re
import time

from .http import client

URL = "https://jdih.setneg.go.id/api/hukumproduk/produkhukum"
DETAIL = "https://jdih.setneg.go.id/api/hukumproduk/detaildata"
STATUSSEN = {"berlaku", "sebagian"}
_GEEN = re.compile(r"^(PERUBAHAN|ANGGARAN PENDAPATAN DAN BELANJA NEGARA|PERTANGGUNGJAWABAN ATAS PELAKSANAAN)", re.I)
LENGTH = 3000
MAX_VERZOEKEN = 5


def geldende_uu(data: bytes | None = None) -> set[str]:
    """De id's (`uu/<tahun>/<no_peraturan>`) van de geldende UU's; `data` is een JSON-antwoord voor tests."""
    if data is not None:
        rijen = json.loads(data).get("data") or []
    else:
        rijen = _alle_uu()
    uit: set[str] = set()
    for rij in rijen:
        if rij.get("status_hukum") not in STATUSSEN:
            continue
        if _GEEN.search((rij.get("tentang") or "").strip()):
            continue
        uit.add(f"uu/{rij['tahun']}/{rij['no_peraturan']}")
    return uit


def vind_uu(wet_id: str, data: bytes | None = None) -> dict | None:
    """Metadatarij voor `uu/<tahun>/<no_peraturan>`; `data` is een JSON-antwoord voor tests."""
    rijen = json.loads(data).get("data") or [] if data is not None else _alle_uu()
    for rij in rijen:
        if f"uu/{rij.get('tahun')}/{rij.get('no_peraturan')}" == wet_id.lower():
            return rij
    return None


def bestanden(rij: dict) -> list[str]:
    """De namen van alle pdf's bij een wet, zoals de detailpagina ze toont; `files` in de lijst noemt er maar één."""
    with client(timeout=180.0) as c:
        r = c.post(DETAIL, json={"jns": rij["jns"], "no": rij["no_peraturan"], "thn": rij["tahun"], "k": ""})
        r.raise_for_status()
        return [b["realName"] for b in r.json().get("file") or [] if b.get("realName")]


def geldende_rijen() -> dict[str, dict]:
    """{id: metadatarij} van de geldende UU's, de nieuwste eerst."""
    rijen = _alle_uu()
    geldend = geldende_uu(json.dumps({"data": rijen}).encode())
    per = {f"uu/{r['tahun']}/{r['no_peraturan']}": r for r in rijen}
    return {i: per[i] for i in sorted(geldend, key=lambda i: (per[i].get("tgl_di") or "", i), reverse=True)}


def _alle_uu() -> list[dict]:
    rijen: list[dict] = []
    start = 0
    for poging in range(MAX_VERZOEKEN):
        if poging:
            time.sleep(1)
        with client() as c:
            r = c.post(URL, json={
                "tentang": "",
                "p_lihan": "semua",
                "jns": ["UU"],
                "thn": [],
                "status": "",
                "terx": "All",
                "sortOrder": "desc",
                "length": LENGTH,
                "start": start,
            })
            r.raise_for_status()
            antwoord = r.json()
        rijen.extend(antwoord.get("data") or [])
        if len(rijen) >= (antwoord.get("jml") or 0):
            break
        start += LENGTH
    return rijen

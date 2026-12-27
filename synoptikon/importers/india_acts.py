"""IN: Central Acts uit de Zenodo-dataset "An annotated dataset of Central Acts enacted by the Indian Parliament for
legal research" (Sakshi Parashar, record 5088102, CC BY 4.0), JSON per wet in één zip van 13 MB.

De dataset zet de pdf's van India Code (Legislative Department, Ministry of Law and Justice) om naar JSON: 858 Central
Acts uit 1838-2020, de stand van 2021. Latere wijzigingen (en de DPDP Act 2023) staan er niet in. India Code zelf heeft
een kapotte robots.txt (HTTP 500) en legislative.gov.in geeft een 403; die gebruiken we niet. De dataset is een tweede
bron: de tekst is uit de pdf gehaald en kan afbreekfouten bevatten (een lid dat midden in een zin knipt).

`wet_id` is de bestandsnaam in de zip (`A1872-9.json`). Structuur per bestand: `Chapters` (of `Parts`) met `Sections`,
eventueel via `Subheadings`; of `Sections` direct onder de wet. Een sectie heeft `heading` en `paragraphs`, waarin een lid
een tekst is of `{text, contains: {…}}`. Schedules, Annexures en voetnoten laten we weg: de eerste Schedule van het
Code of Civil Procedure (de Orders) staat daardoor niet in Synoptikon.
robots.txt van zenodo.org (27-12-2026): `/api/records/*/files` is toegestaan, Crawl-delay 10.
"""
from __future__ import annotations

import functools
import io
import json
import re
import zipfile

from . import Artikel, Geparseerd
from .http import client

RECORD = "https://zenodo.org/records/5088102"
ZIP = "https://zenodo.org/api/records/5088102/files/annotatedCentralActs.zip/content"
VERSIE = "2021-07-29"  # publicatiedatum van de dataset; de teksten zijn India Code zoals die in 2020/2021 was
VOORBEHOUD = ("Tekst uit de Zenodo-dataset 'An annotated dataset of Central Acts enacted by the Indian Parliament for legal "
              "research' (S. Parashar, 2021, CC BY 4.0, doi:10.5281/zenodo.5088102), afgeleid van India Code. Stand 2020; "
              "later wijzigingen zijn niet verwerkt.")
_NUMMER = re.compile(r"^Section\s+(\d+[A-Z]{0,3})\.?$")


def _lid(node, uit: list[str]) -> None:
    if isinstance(node, str):
        if node.strip():
            uit.append(" ".join(node.split()))
    elif isinstance(node, dict):
        if "text" in node or "contains" in node:
            _lid(node.get("text"), uit)
            _lid(node.get("contains"), uit)
        else:
            for k in sorted(node, key=lambda x: (not str(x).isdigit(), int(x) if str(x).isdigit() else 0, str(x))):
                _lid(node[k], uit)
    elif isinstance(node, list):
        for n in node:
            _lid(n, uit)


def _secties(knoop: dict, pad: list[str], uit: list[Artikel]) -> None:
    """Loopt een hoofdstuk, deel of tussenkop af; een tussenkop komt achter het hoofdstuk in het pad (hooguit twee niveaus)."""
    kop = " ".join(f"{knoop.get('ID') or ''} {knoop.get('Name') or ''}".split())
    pad = [*pad, kop] if kop and len(pad) < 2 else pad
    for sleutel, s in (knoop.get("Sections") or {}).items():
        m = _NUMMER.match(sleutel.strip())
        if m is None or not isinstance(s, dict):
            continue
        lid: list[str] = []
        _lid(s.get("paragraphs"), lid)
        uit.append(Artikel(nummer=m.group(1), tekst="\n\n".join(lid) or "—",
                           opschrift=(s.get("heading") or "").strip() or None, pad=" › ".join(pad) or None))
    for sub in knoop.get("Subheadings") or []:
        if isinstance(sub, dict):
            _secties(sub, pad[:1], uit)


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    """`data`: het JSON-bestand van één wet."""
    d = json.loads(data.decode("utf-8"))
    artikelen: list[Artikel] = []
    delen = d.get("Chapters") or d.get("Parts")
    if isinstance(delen, dict):
        for k in sorted(delen, key=lambda x: int(x) if str(x).isdigit() else 0):
            _secties(delen[k], [], artikelen)
    if isinstance(d.get("Sections"), dict):
        _secties({"Sections": d["Sections"]}, [], artikelen)
    if not artikelen:
        raise ValueError(f"{wet_id}: geen secties in de dataset")
    return Geparseerd(wet_id=wet_id, titel=titel or d.get("Act Title") or wet_id, versie=VERSIE, bron_url=bron_url or RECORD,
                      artikelen=artikelen, ruw=data, ruw_extensie="json", stijl=None, voorbehoud=VOORBEHOUD)


@functools.lru_cache(maxsize=1)
def _zip() -> bytes:
    with client(timeout=300.0) as c:
        r = c.get(ZIP)
        r.raise_for_status()
        return r.content


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with zipfile.ZipFile(io.BytesIO(_zip())) as z:
        return parse(z.read(wet_id), wet_id, titel=titel)

"""Supreme Court of India, uit de open dataset "Indian Supreme Court Judgments" (Dattam Labs, AWS Open Data; #327).

CC BY 4.0 (https://registry.opendata.aws/indian-supreme-court-judgments/, 23-12-2026). Per jaar één tar met metadata
(het HTML-fragment van de zoeksite van het hof) en per uitspraak een pdf uit de Supreme Court Reports; 1950 tot nu.

De S.C.R. staat hier met punten, ook in de verwijzingen: "[1990] 1 SCR 1" zonder punten is de Canadese reeks.
"""
from __future__ import annotations

import html
import io
import json
import re
import tarfile
from collections import Counter
from collections.abc import Callable, Iterator
from datetime import date

from sqlalchemy.orm import Session

from ..models import Verwijzing
from ..services import uitspraken as dienst
from . import uitspraak_opslag as opslag

BASIS = "https://indian-supreme-court-judgments.s3.amazonaws.com"
META = BASIS + "/metadata/tar/year={jaar}/metadata.tar"
PDF = BASIS + "/data/pdf/year={jaar}/english/{pad}_EN.pdf"
# Alles: 43.610 uitspraken, naar schatting 1,4 GB tekst en 190.000 verwijzingen (steekproef van 60, 23-12-2026). Vanaf 2000
# zou 0,9 GB zijn; die besparing weegt niet op tegen het missen van de zaken waar het hof nu nog op steunt.
EERSTE_JAAR = 1950
_BEGIN = re.compile(r"^(?:\d{1,3}\.\s+\S|Issue for Consideration|Headnotes|Case Law Cited|List of Acts|Held:|Judgment\b)")
_RUIS = re.compile(r"^(?:\d+\s+)?\[\d{4}\] \d+ S\.C\.R\.(?:\s+\d+)?$|^(?:Digital )?Supreme Court Reports$|^\* ?Author$")
_SCR = re.compile(r"^(\[\d{4}\] (?:\d+ )?)SCR( \d+)$")


def _schoon(s: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())


def lees(d: dict, jaar: int) -> opslag.Gelezen | None:
    """Eén metadatabestand; None zonder vindplaats."""
    h = d.get("raw_html") or ""
    scr = re.search(r"class='escrText'>([^<]+)<", h)
    nc = re.fullmatch(r"(\d{4})\s*INSC\s*(\d+)", (d.get("nc_display") or "").strip())
    if not d.get("path") or not (nc or scr):
        return None
    vindplaats = _schoon(scr.group(1)) if scr else None
    naam = re.search(r"<font size='4'>\s*<strong>(.*?)</strong>", h, re.S)
    dag = re.search(r"Decision Date :</span><font[^>]*>\s*([\d-]+)", h)
    nummer = re.search(r"Case No :</span><font[^>]*>\s*([^<]+)", h)
    url = PDF.format(jaar=jaar, pad=d["path"])
    return opslag.Gelezen(
        bron_id=f"[{nc.group(1)}] INSC {nc.group(2)}" if nc else vindplaats,
        citatie_id=f"{nc.group(1)} INSC {nc.group(2)}" if nc else None,
        titel=re.sub(r"\s+versus\s+", " v. ", _schoon(naam.group(1))) if naam else "",
        datum=opslag.datum(dag.group(1), "%d-%m-%Y") if dag else None,
        zaaknummer=_schoon(nummer.group(1)) if nummer else None,
        parallel=[vindplaats] if nc and vindplaats else [], pdf_url=url, bron_url=url)


def lees_tar(data: bytes, jaar: int) -> list[opslag.Gelezen]:
    """Alle uitspraken van een jaargang, nieuwste eerst."""
    uit = []
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        for lid in t:
            if lid.isfile() and lid.name.endswith(".json") and (g := lees(json.load(t.extractfile(lid)), jaar)):
                uit.append(g)
    return sorted(uit, key=lambda g: (g.datum or date.min, g.bron_id), reverse=True)


def jaren(tot: int | None = None) -> list[int]:
    return list(range(tot or date.today().year, EERSTE_JAAR - 1, -1))


def lijst(c, welke: list[int] | None = None) -> Iterator[opslag.Gelezen]:
    for jaar in welke or jaren():
        r = c.get(META.format(jaar=jaar))
        if r.status_code == 404:  # het lopende jaar kan nog ontbreken
            continue
        r.raise_for_status()
        yield from lees_tar(r.content, jaar)


def tekst(regels: list[str]) -> str | None:
    # de zaaknaam staat als kopregel op elke tweede pagina
    keer = Counter(" ".join(r.split()) for r in regels if " v. " in r)
    return opslag.alineas([r for r in regels if keer[" ".join(r.split())] < 3], _BEGIN, _RUIS)


def verwijzingen(t: str, eigen: str) -> list[Verwijzing]:
    vw = dienst.verwijzingen_van(t, "IN", eigen=eigen)
    for v in vw:
        if v.naar_citatie:
            v.naar_citatie = _SCR.sub(r"\1S.C.R.\2", v.naar_citatie)
    return vw


def importeer(db: Session, limiet: int | None = None, opnieuw: bool = False,
              melding: Callable[[str], None] = print, c=None,
              welke: list[int] | None = None, **nacht) -> opslag.Resultaat:
    return opslag.importeer(db, "IN", "IN-INSC", lambda c: lijst(c, welke), tekst, limiet, opnieuw, melding, c, verwijzingen, **nacht)

"""RW: wetten uit Amategeko (amategeko.gov.rw), de officiële wettendatabank van Rwanda (#317).

Het id is het bestandsnummer van de open API (``/v1/site/documents-files/<id>``), die een tijdelijk adres van de pdf
geeft. robots.txt laat alles toe (23-12-2026). De pdf's zijn de drietalige bladen van de Official Gazette: Kinyarwanda,
Engels en Frans naast elkaar. Alleen de middelste (Engelse) kolom wordt gelezen.
"""
from __future__ import annotations

import io
import re

from pypdf import PdfReader

from . import Geparseerd, enwet
from .http import client

API = "https://apis.amategeko.gov.rw/v1/site/documents-files"
_LINKS, _RECHTS = 0.35, 0.63  # grenzen van de middelste kolom, als deel van de paginabreedte


def kolom(stukken: list[tuple[float, float, str]], breedte: float) -> list[str]:
    """``stukken`` (x, y, tekst) van één pagina → de regels van de middelste kolom, van boven naar beneden."""
    regels: dict[int, list[tuple[float, str]]] = {}
    for x, y, tekst in stukken:
        if _LINKS * breedte <= x < _RECHTS * breedte:
            regels.setdefault(round(y), []).append((x, tekst.replace("\n", "")))
    return [" ".join("".join(t for _, t in sorted(regels[y], key=lambda s: s[0])).split()) for y in sorted(regels, reverse=True)]


def paginas(data: bytes) -> list[list[str]]:
    uit = []
    for pagina in PdfReader(io.BytesIO(data)).pages:
        stukken: list[tuple[float, float, str]] = []

        def bezoek(tekst, cm, tm, _font, _size):
            if tekst.strip():
                stukken.append((tm[4] * cm[0] + tm[5] * cm[2] + cm[4], tm[4] * cm[1] + tm[5] * cm[3] + cm[5], tekst))

        pagina.extract_text(visitor_text=bezoek)
        uit.append(kolom(stukken, float(pagina.mediabox.width)))
    return uit


def _genummerd(bladen: list[list[str]]) -> list[list[str]]:
    """Het eerste artikel heet "Article One"; de bladen hebben ook "Article32", "Article_81" en "u Article 138"."""
    def net(regel: str) -> str:
        regel = re.sub(r"^Article [Oo]ne\b", "Article 1", regel)
        return re.sub(r"^(?:[a-z] )?Article[\s_]*(?=\d)", "Article ", regel)

    return [[net(r) for r in blad] for blad in bladen]


def parse(data: bytes, wet_id: str, titel: str | None = None) -> Geparseerd:
    return Geparseerd(
        wet_id=wet_id, titel=titel or wet_id, versie="Engelse kolom van de Official Gazette; latere wijzigingen niet verwerkt",
        bron_url="https://amategeko.gov.rw/", artikelen=enwet.artikelen(enwet._regels(_genummerd(paginas(data))), "artikelkop"),
        ruw=data, ruw_extensie="pdf",
    )


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=180.0) as c:
        r = c.get(f"{API}/{wet_id}")
        r.raise_for_status()
        pdf = c.get(r.json()["data"]["file_url"])
        pdf.raise_for_status()
    return parse(pdf.content, wet_id, titel=titel)

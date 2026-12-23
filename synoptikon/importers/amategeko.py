"""RW: wetten uit Amategeko (amategeko.gov.rw), de officiële wettendatabank van Rwanda (#317).

Het id is het bestandsnummer van de open API (``/v1/site/documents-files/<id>``), die een tijdelijk adres van de pdf
geeft. robots.txt laat alles toe (23-12-2026). De pdf's zijn de drietalige bladen van de Official Gazette: Kinyarwanda,
Engels en Frans naast elkaar. Alleen de middelste (Engelse) kolom wordt gelezen.
"""
from __future__ import annotations

import io
import re
from collections import Counter

from pypdf import PdfReader

from . import Geparseerd, enwet
from .http import client

API = "https://apis.amategeko.gov.rw/v1/site/documents-files"
# waar de middelste en de rechterkolom kunnen beginnen, en de grens als dat niet blijkt; als deel van de paginabreedte
_LINKS, _RECHTS = (0.31, 0.42, 0.33), (0.58, 0.70, 0.63)


_NUMMER = re.compile(r"^\s*(?:\d{1,2}\s?[º°]|\(\d{1,2}\)|\([a-z]\)|\d{1,2}\)|\d{1,2}\s*$|[º°])")


def kolom(stukken: list[tuple[float, float, str]], breedte: float, zoek: bool = False) -> list[str]:
    """``stukken`` (x, y, tekst) van één pagina → de regels van de middelste kolom, van boven naar beneden."""
    links = _marge(stukken, breedte, *_LINKS) if zoek else _LINKS[2] * breedte
    rechts = _marge(stukken, breedte, *_RECHTS) if zoek else _RECHTS[2] * breedte
    uitsprong = 0.04 * breedte if zoek else 0.0  # opsommingsnummers staan links van de kantlijn van hun kolom
    regels: dict[int, list[tuple[float, str]]] = {}
    for x, y, tekst in stukken:
        schuif = uitsprong if _NUMMER.match(tekst) else 0.0
        if links - schuif <= x < rechts - schuif:
            regels.setdefault(round(y), []).append((x, tekst.replace("\n", "")))
    return [" ".join("".join(t for _, t in sorted(regels[y], key=lambda s: s[0])).split()) for y in sorted(regels, reverse=True)]


def _marge(stukken: list[tuple[float, float, str]], breedte: float, van: float, tot: float, anders: float) -> float:
    """Waar de kolom begint: de meest linkse x tussen ``van`` en ``tot`` waarop veel regels starten. De grens verschilt per blad
    en per pagina; losse letters van de kolom ernaast staan telkens ergens anders."""
    tellen = Counter(x for x, _ in {(round(x), round(y)) for x, y, _ in stukken if van * breedte <= x < tot * breedte})
    vaak = max(5, max(tellen.values(), default=0) * 0.4)  # de meest linkse van de veelgebruikte: verderop staat de inspringing
    marges = [x for x, aantal in tellen.items() if aantal >= vaak]
    return min(marges) - 2 if marges else anders * breedte


def paginas(data: bytes) -> tuple[list[list[str]], list[list[str]]]:
    """De middelste kolom op twee manieren: met vaste grenzen en met de marges van elke pagina."""
    uit: tuple[list[list[str]], list[list[str]]] = ([], [])
    for pagina in PdfReader(io.BytesIO(data)).pages:
        stukken: list[tuple[float, float, str]] = []

        def bezoek(tekst, cm, tm, _font, _size):
            if tekst.strip():
                stukken.append((tm[4] * cm[0] + tm[5] * cm[2] + cm[4], tm[4] * cm[1] + tm[5] * cm[3] + cm[5], tekst))

        pagina.extract_text(visitor_text=bezoek)
        for zoek in (False, True):
            uit[zoek].append(kolom(stukken, float(pagina.mediabox.width), zoek))
    return uit


def _genummerd(bladen: list[list[str]]) -> list[list[str]]:
    """Het eerste artikel heet "Article One"; de bladen hebben ook "Article32", "Article_81" en "u Article 138"."""
    def net(regel: str) -> str:
        regel = re.sub(r"^Article [Oo]ne\b", "Article 1", regel)
        return re.sub(r"^(?:[a-z] )?Article[\s_]*(?=\d)", "Article ", regel)

    return [[net(r) for r in blad] for blad in bladen]


def parse(data: bytes, wet_id: str, titel: str | None = None) -> Geparseerd:
    # Geen van beide grenzen past op elk blad; de lezing met de meeste artikelen met echte tekst wint.
    lezingen = (enwet.artikelen(enwet._regels(_genummerd(bladen)), "artikelkop") for bladen in paginas(data))
    return Geparseerd(
        wet_id=wet_id, titel=titel or wet_id, versie="Engelse kolom van de Official Gazette; latere wijzigingen niet verwerkt",
        bron_url="https://amategeko.gov.rw/", ruw=data, ruw_extensie="pdf",
        artikelen=max(lezingen, key=lambda artikelen: sum(len(a.tekst) > 60 for a in artikelen)),
    )


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=180.0) as c:
        r = c.get(f"{API}/{wet_id}")
        r.raise_for_status()
        pdf = c.get(r.json()["data"]["file_url"])
        pdf.raise_for_status()
    return parse(pdf.content, wet_id, titel=titel)

"""LT: geconsolideerde teksten uit het Teisės aktų registras, ontsloten via data.gov.lt.

De officiële site e-tar.lt blokkeert geautomatiseerde toegang met een Cloudflare-challenge (18-12-2026).
Dezelfde teksten staan als open data op data.gov.lt (dataset 2613, Teisės aktų registro duomenys, CC BY 4.0):
een Spinta-API op `get.data.gov.lt` met aparte modellen voor de oorspronkelijke documenten (`Dokumentas`) en de
consolidaties (`Suvestine`). robots.txt van data.gov.lt vraagt om `Crawl-delay: 5` (18-12-2026).

Een document (`dokumento_id`, bijv. `TAR.8A39C83848CB`) heeft meestal meerdere consolidaties met ieder een
`galioja_nuo` en `galioja_iki`. We kiezen de versie die op de peildatum geldt (standaard vandaag) en verder de
nieuwste versie die al begon. De tekst is platte tekst met artikelkoppen als `1.1 straipsnis. …`; de koppen van
KNYGA, DALIS, SKYRIUS en SKIRSNIS worden het `pad`. Bij kodeksen die met een goedkeuringswet beginnen
(Civilinis kodeksas, Civilinio proceso kodeksas) slaan we die inleiding over en beginnen bij het kodeks zelf.
"""
from __future__ import annotations

import re
from datetime import date
from urllib.parse import quote

from . import Artikel, Geparseerd
from .http import client

API = "https://get.data.gov.lt/datasets/gov/lrsk/teises_aktai"
DOKUMENTAS = API + "/Dokumentas/:format/json"
SUVESTINE = API + "/Suvestine/:format/json"

_KOPPEN = re.compile(
    r"^(?P<nr>[A-ZĄČĘĖĮŠŲŪŽ][a-ząčęėįšųūž]+|\d+|[IVXLC]+)\s+"
    r"(?P<soort>KNYGA|DALIS|SKYRIUS|SKIRSNIS)$",
    re.I,
)
_RANG = {"KNYGA": 0, "DALIS": 1, "SKYRIUS": 2, "SKIRSNIS": 3}
_ART = re.compile(
    r"^(?P<nr>\d+(?:\.\d+)*(?:-\d+)?)\s+straipsnis\.?(?:\s+(?P<opschrift>.+?))?\s*$",
    re.I,
)
_META = re.compile(
    r"^(?:Straipsnio\s+(?:pakeitimai|papildymai|dalies|punkto|numeracijos|pripažinimas)|"
    r"Pakeistas straipsnio|Papildytas straipsnis|Pripažintas straipsnis|Nr\.\s)",
    re.I,
)
_PATVIRTINTAS = re.compile(r"(?:^|\n)PATVIRTINTAS\b.*?\n[^\n]*KODEKSAS\s*\n", re.S)


def _haal(url: str, *vragen: str) -> list[dict]:
    """Eén Spinta-query; de expressies (`select(...)`, `limit(...)`) staan als kale querydelen."""
    vraag = "&".join(quote(v, safe='(),=.-_"\'') for v in vragen)
    with client(timeout=120.0) as c:
        r = c.get(f"{url}?{vraag}")
        r.raise_for_status()
        return r.json().get("_data") or []


def _datum(waarde: str | None) -> str | None:
    return waarde[:10] if waarde else None


def kies_versie(rijen: list[dict], datum: str | date) -> dict | None:
    """De consolidatie die op `datum` geldt; anders de nieuwste die al begonnen is."""
    peil = datum.isoformat() if isinstance(datum, date) else str(datum)
    actief = []
    begonnen = []
    for r in rijen:
        nuo = _datum(r.get("galioja_nuo"))
        tot = _datum(r.get("galioja_iki"))
        if not nuo or nuo > peil:
            continue
        begonnen.append(r)
        if tot is None or tot >= peil:
            actief.append(r)
    kandidaten = actief or begonnen
    return max(kandidaten, key=lambda r: _datum(r.get("galioja_nuo")) or "") if kandidaten else None


def haal_op(wet_id: str, titel: str | None = None, datum: str | date | None = None) -> Geparseerd:
    """Haalt de geldende consolidatie van één wet op bij data.gov.lt en parseert die."""
    datum = datum or date.today()
    docs = _haal(DOKUMENTAS, f'dokumento_id="{wet_id}"',
                 "select(dokumento_id,pavadinimas,nuoroda,galioj_busena,priimtas,paskelbta_tar)")
    if not docs:
        raise ValueError(f"lt: document {wet_id} niet gevonden")
    doc = docs[0]
    rijen = _haal(SUVESTINE, f'dokumento_id="{wet_id}"',
                  "select(suvestines_id,galioja_nuo,galioja_iki,nuoroda)", "sort(-galioja_nuo)", "limit(500)")
    keuze = kies_versie(rijen, datum)
    if keuze is not None:
        tekst_rijen = _haal(
            SUVESTINE, f'dokumento_id="{wet_id}"', f'suvestines_id="{keuze["suvestines_id"]}"',
            "select(tekstas_lt,galioja_nuo,galioja_iki,nuoroda)",
        )
        if tekst_rijen:
            rij = tekst_rijen[0]
            versie = _datum(rij.get("galioja_nuo")) or _datum(keuze.get("galioja_nuo")) or datum.isoformat()
            return parse(rij.get("tekstas_lt") or "", wet_id,
                         titel=titel or doc.get("pavadinimas") or wet_id,
                         versie=versie,
                         bron_url=rij.get("nuoroda") or keuze.get("nuoroda") or doc.get("nuoroda"))
    # Geen consolidatie (bijv. een klein besluit): val terug op de oorspronkelijke tekst.
    ruw = _haal(DOKUMENTAS, f'dokumento_id="{wet_id}"', "select(tekstas_lt,nuoroda)")
    if not ruw:
        raise ValueError(f"lt: geen tekst voor {wet_id}")
    rij = ruw[0]
    return parse(rij.get("tekstas_lt") or "", wet_id,
                 titel=titel or doc.get("pavadinimas") or wet_id,
                 versie=datum.isoformat(),
                 bron_url=rij.get("nuoroda") or doc.get("nuoroda"))


def _zonder_inleiding(tekst: str) -> str:
    """Bij een kodeks dat met een goedkeuringswet begint: vanaf het kodeks zelf."""
    m = _PATVIRTINTAS.search(tekst)
    return tekst[m.end():] if m else tekst


def _blokken(regels: list[str]) -> list[str]:
    """Alinea's scheiden met een lege regel; regels binnen één alinea samenvoegen."""
    blokken: list[list[str]] = []
    huidig: list[str] = []
    for regel in regels:
        s = regel.strip()
        if not s:
            if huidig:
                blokken.append(huidig)
                huidig = []
            continue
        huidig.append(s)
    if huidig:
        blokken.append(huidig)
    uit = []
    for blok in blokken:
        tekst = " ".join(blok)
        if _META.match(tekst):
            continue
        uit.append(tekst)
    return uit


def parse(data: bytes | str, wet_id: str, *, titel: str | None = None, versie: str | None = None,
          bron_url: str | None = None) -> Geparseerd:
    ruw = data if isinstance(data, bytes) else data.encode("utf-8")
    tekst = data.decode("utf-8") if isinstance(data, bytes) else data
    tekst = tekst.replace("\xa0", " ").replace("\r\n", "\n").replace("\r", "\n")
    if versie is None:
        m = re.search(r"Suvestinė redakcija nuo (\d{4}-\d{2}-\d{2})", tekst)
        versie = m.group(1) if m else date.today().isoformat()
    tekst = _zonder_inleiding(tekst)
    regels = tekst.splitlines()
    structuur: dict[int, str] = {}
    artikelen: list[Artikel] = []
    i = 0
    while i < len(regels):
        regel = regels[i].strip()
        if not regel:
            i += 1
            continue
        kop = _KOPPEN.fullmatch(regel)
        if kop:
            soort = kop.group("soort")
            nr = kop.group("nr")
            j = i + 1
            while j < len(regels) and not regels[j].strip():
                j += 1
            naam = ""
            if j < len(regels):
                volgende = regels[j].strip()
                if not _ART.match(volgende) and not _KOPPEN.fullmatch(volgende):
                    naam = re.sub(r"\s+", " ", volgende)
                    i = j
            label = " · ".join(x for x in (f"{nr} {soort}".strip(), naam) if x)
            rang = _RANG[soort.upper()]
            for k in [k for k in structuur if k >= rang]:
                del structuur[k]
            structuur[rang] = label
            i += 1
            continue
        art = _ART.match(regel)
        if art:
            nummer = art.group("nr")
            opschrift = (art.group("opschrift") or "").strip() or None
            j = i + 1
            while j < len(regels):
                s = regels[j].strip()
                if s and (_ART.match(s) or _KOPPEN.fullmatch(s)):
                    break
                j += 1
            body = _blokken(regels[i + 1:j])
            pad = " › ".join(structuur[k] for k in sorted(structuur)) or None
            artikelen.append(Artikel(nummer=nummer, tekst="\n\n".join(body), opschrift=opschrift, pad=pad))
            i = j
            continue
        i += 1
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=versie, bron_url=bron_url,
                      artikelen=artikelen, ruw=ruw, ruw_extensie="txt", stijl="Art")

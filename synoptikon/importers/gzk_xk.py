"""XK: Gazeta Zyrtare e Republikës së Kosovës (gzk.rks-gov.net), oorspronkelijke publicatie van een akt als HTML.

`https://gzk.rks-gov.net/ActDocumentDetail.aspx?ActID=N` geeft de volledige akt als platte tekst in één `<span
id="MainContent_txtDocument">`, regels gescheiden door `<br>`. robots.txt (23-12-2026) verbiedt alleen systeemmappen en
`/gzk.asmx`. De tekst is de gepubliceerde versie, niet geconsolideerd (wijzigingswetten staan als eigen akten).

Opbouw: `Neni N` met de titel op de volgende regel (Verbintenissenwet) of `Neni N [Titel]` op één regel (Grondwet);
koppen `LIBRI 1`, `PJESA I`, `KREU 2`, `KAPITULLI I` met de titel op de volgende regel. Losse cijferregels zijn
paginanummers en vallen weg. De inhoudsopgave van de Grondwet staat in hoofdletters (`NENI 1 [...] ....1`) en telt niet mee.
Een alinea loopt over meerdere regels; een lege regel scheidt alinea's. De ondertekening achter het laatste artikel
(`Ligji Nr. …`, datum, `Shpallur me dekretin …`) blijft buiten de tekst. De versie is de datum van het eerste
staatsbladnummer in de kop, anders de datum van vandaag.
"""
from __future__ import annotations

import html
import re
from datetime import date

from . import Artikel, Geparseerd
from .http import client

URL = "https://gzk.rks-gov.net/ActDocumentDetail.aspx?ActID={id}"

_SPAN = re.compile(r'id="MainContent_txtDocument">(.*?)</span>', re.S)
_TITEL = re.compile(r'id="MainContent_lblActName">(.*?)</span>', re.S)
_KOP = re.compile(r"^Neni\s+(\d+)(?:\s*\[(.*)\])?$")
_BLOK = re.compile(r"^(LIBRI|PJESA|KREU|KAPITULLI)\s+(\S+)$")
_KAPITULLI = re.compile(r"^(Kapitulli)\s+([IVXL]+)\s+(\S.*)$")
# Kopjes binnen een hoofdstuk, in kapitalen: "NËNKREU 2 PËRFAQËSIMI", "II. OBJEKTI", "1. KAPARI".
_KOPJE = re.compile(r"^(N[ËE]NKREU\s+\d+|[IVXL]+\.|[IVXL]{2,}|\d{1,2}\.)(?:\s+(.*))?$")
_KOPJE_RANG = {"NËNKREU": 4, "ROMEINS": 5, "CIJFER": 6}
_NIVEAUS = {"LIBRI": 0, "PJESA": 1, "KREU": 2, "KAPITULLI": 3, **_KOPJE_RANG}
_STAART = re.compile(r"^(Ligji\b.*|\d{1,2}\s+\w+\s+\d{4}|Shpallur me dekretin.*)$")
_MAANDEN = {m: i for i, m in enumerate(
    "janar shkurt mars prill maj qershor korrik gusht shtator tetor nëntor dhjetor".split(), 1)}
_DATUM = re.compile(r"(\d{1,2})\s+(" + "|".join(_MAANDEN) + r")\w*\s+(\d{4})", re.I)


def _regels(inner: str) -> list[str]:
    return [re.sub(r"\s+", " ", html.unescape(x).replace("\xa0", " ")).strip() for x in re.split(r"<br\s*/?>", inner)]


def _voeg_koppen_samen(regels: list[str]) -> list[str]:
    """Een kop `Neni N [Titel` die over twee regels loopt, wordt één regel."""
    uit: list[str] = []
    i = 0
    while i < len(regels):
        r = regels[i]
        while re.match(r"^Neni\s+\d+\s*\[[^\]]*$", r) and i + 1 < len(regels):
            i += 1
            r = f"{r} {regels[i]}".strip()
        uit.append(r)
        i += 1
    return uit


def _kopje(regel: str) -> str | None:
    """De soort van een kopje, of None voor gewone tekst: het telt alleen als het helemaal in kapitalen staat."""
    m = _KOPJE.match(regel)
    if not m or regel != regel.upper() or (not m[2] and not m[1][1] in "ËE"):
        return None
    return "NËNKREU" if m[1][1] in "ËE" else "CIJFER" if m[1][0].isdigit() else "ROMEINS"


def _versie(regels: list[str]) -> str:
    for r in regels[:6]:
        m = _DATUM.search(r)
        if m:
            return f"{int(m.group(3)):04d}-{_MAANDEN[m.group(2).lower()]:02d}-{int(m.group(1)):02d}"
    return date.today().isoformat()


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    pagina = data.decode("utf-8", errors="replace")
    m = _SPAN.search(pagina)
    regels = _voeg_koppen_samen(_regels(m.group(1))) if m else []
    t = _TITEL.search(pagina)
    gevonden = re.sub(r"\s+", " ", html.unescape(t.group(1))).strip() if t else None
    artikelen: list[Artikel] = []
    koppen: dict[str, str] = {}
    nummer = opschrift = pad = None
    alineas: list[str] = []
    lopend: list[str] = []
    wacht_titel = False  # de volgende niet-lege regel is de titel van het artikel
    wacht_blok: str | None = None  # de volgende niet-lege regel is de titel van een kop
    open_kopje: str | None = None  # kapitalen die hierna komen horen nog bij dit kopje
    gezien: set[str] = set()

    def alinea() -> None:
        if lopend:
            alineas.append(" ".join(lopend))
            lopend.clear()

    def sluit() -> None:
        nonlocal nummer, opschrift, pad
        alinea()
        if nummer is not None and nummer not in gezien:
            while alineas and _STAART.match(alineas[-1]):
                alineas.pop()
            if alineas or opschrift:
                gezien.add(nummer)
                artikelen.append(Artikel(nummer=nummer, tekst="\n\n".join(alineas) or opschrift, opschrift=opschrift, pad=pad))
        nummer = opschrift = pad = None
        alineas.clear()

    def zet(soort: str, tekst: str) -> None:
        for s in [s for s in koppen if _NIVEAUS[s] >= _NIVEAUS[soort]]:
            del koppen[s]
        koppen[soort] = tekst

    # "… një dobi. NËNKREU 2" staat soms zonder <br> achter de zin.
    regels_los = [d for r in regels for d in re.split(r"(?<=\.)\s+(?=N[ËE]NKREU\s+\d+$)", r)]
    for r in regels_los:
        if re.fullmatch(r"\d{1,4}", r):
            continue  # paginanummer
        if open_kopje and r and r == r.upper() and not _kopje(r) and not _KOP.match(r) and not _BLOK.match(r):
            koppen[open_kopje] += f" {r}"
            continue
        if r:
            open_kopje = None
        k = _KOP.match(r)
        b = _BLOK.match(r)
        kap = _KAPITULLI.match(r) if not b and "...." not in r else None
        if soort := _kopje(r):
            sluit()
            zet(soort, r)
            open_kopje, wacht_blok = soort, None
        elif k:
            sluit()
            nummer = k.group(1)
            opschrift = (k.group(2) or "").strip() or None
            wacht_titel = opschrift is None
            pad = " › ".join(koppen.values()) or None
        elif b:
            sluit()
            zet(b.group(1), r)
            wacht_blok = b.group(1)
        elif kap:
            sluit()
            koppen = {}
            koppen["KAPITULLI"] = f"Kapitulli {kap.group(2)} – {kap.group(3)}"
        elif not r:
            if lopend:
                alinea()
        elif wacht_blok:
            koppen[wacht_blok] += f" – {r}"
            wacht_blok = None
        elif wacht_titel and nummer is not None:
            opschrift = r
            wacht_titel = False
        elif nummer is not None:
            lopend.append(r)
    sluit()
    return Geparseerd(wet_id=wet_id, titel=titel or gevonden or wet_id, versie=_versie(regels),
                      bron_url=bron_url or URL.format(id=wet_id), artikelen=artikelen, ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    """`wet_id`: de `ActID` van gzk.rks-gov.net, bijv. '2828' (Ligji për marrëdhëniet e detyrimeve)."""
    url = URL.format(id=wet_id)
    with client(timeout=180.0) as c:
        r = c.get(url)
        r.raise_for_status()
    return parse(r.content, wet_id, url, titel)

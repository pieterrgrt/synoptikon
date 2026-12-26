"""XK: Gazeta Zyrtare e Republikës së Kosovës (gzk.rks-gov.net), oorspronkelijke publicatie van een akt als HTML.

`https://gzk.rks-gov.net/ActDocumentDetail.aspx?ActID=N` geeft de volledige akt als platte tekst in één `<span
id="MainContent_txtDocument">`, regels gescheiden door `<br>`. robots.txt (23-12-2026) verbiedt alleen systeemmappen en
`/gzk.asmx`. De tekst is de gepubliceerde versie, niet geconsolideerd (wijzigingswetten staan als eigen akten).

Opbouw: `Neni N` met de titel op de volgende regel (Verbintenissenwet) of `Neni N [Titel]` op één regel (Grondwet);
koppen `LIBRI 1`, `PJESA I`, `KREU 2`, `KAPITULLI I` met de titel op de volgende regel. Losse cijferregels zijn
paginanummers en vallen weg. De inhoudsopgave van de Grondwet staat in hoofdletters (`NENI 1 [...] ....1`) en telt niet mee.
Een alinea loopt over meerdere regels; een lege regel scheidt alinea's. De ondertekening achter het laatste artikel
(`Ligji Nr. …`, datum, `Shpallur me dekretin …`) blijft buiten de tekst. In het erfrecht en de wet op de burgerlijke
procedure staat het opschrift juist vóór `Neni N` en begint de tekst eronder met `N.1` (`_opschrift_vooraf`); de kopregels
van het staatsblad op elke pagina vallen weg. De versie is de datum van het eerste
staatsbladnummer in de kop, anders de datum van vandaag.
"""
from __future__ import annotations

import html
import re
from collections import Counter
from datetime import date

from . import Artikel, Geparseerd
from .http import client

URL = "https://gzk.rks-gov.net/ActDocumentDetail.aspx?ActID={id}"

_SPAN = re.compile(r'id="MainContent_txtDocument">(.*?)</span>', re.S)
_TITEL = re.compile(r'id="MainContent_lblActName">(.*?)</span>', re.S)
_KOP = re.compile(r"^Neni\s+(\d+)(?:\s*\[(.*)\])?$")
_BLOK = re.compile(r"^(LIBRI|PJESA|KREU|KAPITULLI)\s+((?:[EI]\s+)?\S+)$")
_KAPITULLI = re.compile(r"^(Kapitulli)\s+([IVXL]+)\s+(\S.*)$")
# Kopjes binnen een hoofdstuk, in kapitalen: "NËNKREU 2 PËRFAQËSIMI", "II. OBJEKTI", "1. KAPARI".
_KOPJE = re.compile(r"^(N[ËE]NKREU\s+\d+|N[ËE]N-KAPITULLI\s+\d+|[IVXL]+\.|[IVXL]{2,}|\d{1,2}\.)(?:\s+(.*))?$")
_KOPJE_RANG = {"NËNKREU": 4, "ROMEINS": 5, "CIJFER": 6}
_NIVEAUS = {"LIBRI": 0, "PJESA": 1, "KREU": 2, "KAPITULLI": 3, "KAPITALEN": 3.5, **_KOPJE_RANG}
_STAART = re.compile(r"^(Ligji\b.*|\d{1,2}\s+\w+\s+\d{4}|Shpallur me dekretin.*)$")
_MAANDEN = {m: i for i, m in enumerate(
    "janar shkurt mars prill maj qershor korrik gusht shtator tetor nëntor dhjetor".split(), 1)}
_DATUM = re.compile(r"(\d{1,2})\s+(" + "|".join(_MAANDEN) + r")\w*\s+(\d{4})", re.I)


# "P J E S A E D Y T Ë", "K REU II": gespatieerd gezette koppen
_GESPATIEERD = re.compile(r"^(P ?J ?E ?S ?A|K ?R ?E ?U)\s+(?:([EI])\s+)?((?:\S ?)+)$")
_KOPREGEL = re.compile(r"^GAZETA ZYRTARE E REPUBLIKËS")
_SLOT = re.compile(r"^(?:(?:Ligji|Kodi)\s+Nr\.\s*\d+\s*/\s*L\s*-\s*\d+|Më \d{1,2} \w+ \d{4})$")
_NIEUW_LID = re.compile(r"^\(?\d")
_ONDERKOP = re.compile(r"^(?:[IVXL]+\s*[–.-]|[A-Za-z]\)\.?|\d{1,2}\.)\s*(?=\S)")


def _gelijkgetrokken(regels: list[str]) -> list[str]:
    """Kopregels van het staatsblad weg, en de koppen in de vorm die `parse` leest."""
    aantal = Counter(regels)
    uit = []
    for r in regels:
        r = re.sub(r"\s*\{nospagebreak title=.*?\}", "", r)
        if _KOPREGEL.match(r) or (aantal[r] > 20 and r.startswith(("LIGJI N", "KODI N"))):
            continue
        if (m := _GESPATIEERD.match(r)) and r == r.upper():
            rest = m[3].replace(" ", "") if re.fullmatch(r"(?:\S )+\S", m[3]) else m[3]
            r = " ".join(x for x in (m[1].replace(" ", ""), m[2], rest) if x)
        if m := re.match(r"^Neni\s+([l\d]+)\.?$", r):
            r = f"Neni {m[1].replace('l', '1')}"
        uit.append(r)
    return uit


def _opschrift_vooraf(regels: list[str]) -> bool:
    """Staat het opschrift boven `Neni N`? Dan begint de tekst eronder meestal met `N.1`."""
    vol = [r for r in regels if r]
    koppen = [(m[1], na) for r, na in zip(vol, vol[1:]) if (m := _KOP.match(r))]
    return sum(na.startswith(f"{n}.1") for n, na in koppen) > len(koppen) / 4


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
    ruw = _regels(m.group(1)) if m else []
    regels = _voeg_koppen_samen(_gelijkgetrokken(ruw))
    vooraf = _opschrift_vooraf(regels)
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
                if not alineas and opschrift.endswith("."):  # één zin zonder opschrift
                    alineas.append(opschrift)
                    opschrift = None
                artikelen.append(Artikel(nummer=nummer, tekst="\n\n".join(alineas) or opschrift, opschrift=opschrift, pad=pad))
        nummer = opschrift = pad = None
        alineas.clear()

    def neem_kop() -> str | None:
        """De regels na de laatste volzin die bij het volgende artikel horen, uit de lopende tekst gehaald."""
        if not lopend and alineas and alineas[-1][-1] not in ".;:," and len(alineas[-1]) < 150:
            lopend.append(alineas.pop())
        i = len(lopend)
        while i and lopend[i - 1][-1] not in ".;:,":
            i -= 1
        kop = lopend[i:]
        if vooraf and kop and not i and alineas and alineas[-1][-1] not in ".;:," and len(alineas[-1]) < 150:
            kop.insert(0, alineas.pop())  # een witregel tussen de regels van het opschrift
        if not kop or len(kop) > 4 or not (kop[0][0].isupper() or _ONDERKOP.match(kop[0])):
            return None
        if not vooraf and not (len(kop) == 1 and re.match(r"\d{1,2}\. [A-ZË]", kop[0])) and " ".join(kop) != " ".join(kop).upper():
            return None
        if not i and not alineas and nummer is not None:
            return None  # het hele artikel is één zin zonder punt
        del lopend[i:]
        return "\n".join(kop)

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
        if len(artikelen) > 20 and _SLOT.match(r):
            break  # de ondertekening
        k = _KOP.match(r)
        b = _BLOK.match(r)
        kap = _KAPITULLI.match(r) if not b and "...." not in r else None
        if soort := _kopje(r):
            sluit()
            zet(soort, r)
            open_kopje, wacht_blok = soort, None
        elif k:
            kop = neem_kop() if nummer is not None or vooraf else None
            sluit()
            if kop and not vooraf:
                zet("CIJFER" if kop[0].isdigit() else "KAPITALEN", kop.replace("\n", " "))
            nummer = k.group(1)
            opschrift = (k.group(2) or "").strip() or None
            if vooraf and kop:
                delen = kop.split("\n")
                begin = max((n for n, d in enumerate(delen) if _ONDERKOP.match(d)), default=-1)
                opschrift = " ".join(delen[begin + 1:]) or _ONDERKOP.sub("", delen[-1])
            wacht_titel = opschrift is None and not vooraf
            wacht_blok = None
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
            open_kopje = wacht_blok if r == r.upper() else None  # een titel in kapitalen loopt soms door
            wacht_blok = None
        elif wacht_titel and nummer is not None and not _NIEUW_LID.match(r):
            opschrift = r
            wacht_titel = False
        elif nummer is not None:
            if opschrift and not alineas and not lopend and r[0].islower() and opschrift[-1] not in ".;:":
                opschrift += f" {r}"  # het opschrift loopt door op de volgende regel
                continue
            wacht_titel = False
            if vooraf and re.match(rf"{nummer}\.\s?\d", r):
                alinea()  # elk lid (74.2) begint een alinea
            lopend.append(r)
        elif vooraf:
            lopend.append(r)  # het opschrift van het eerste artikel na een kop
    sluit()
    return Geparseerd(wet_id=wet_id, titel=titel or gevonden or wet_id, versie=_versie([r for r in ruw if r]),
                      bron_url=bron_url or URL.format(id=wet_id), artikelen=artikelen, ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    """`wet_id`: de `ActID` van gzk.rks-gov.net, bijv. '2828' (Ligji për marrëdhëniet e detyrimeve)."""
    url = URL.format(id=wet_id)
    with client(timeout=180.0) as c:
        r = c.get(url)
        r.raise_for_status()
    return parse(r.content, wet_id, url, titel)

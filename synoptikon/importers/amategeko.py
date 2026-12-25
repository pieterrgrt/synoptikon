"""RW: wetten uit Amategeko (amategeko.gov.rw), de officiële wettendatabank van Rwanda (#317).

Het id is het bestandsnummer van de open API (``/v1/site/documents-files/<id>``), die een tijdelijk adres van de pdf
geeft. robots.txt laat alles toe (23-12-2026). De pdf's zijn de drietalige bladen van de Official Gazette: Kinyarwanda,
Engels en Frans naast elkaar. Alleen de middelste (Engelse) kolom wordt gelezen.

De bladen zijn in Times gezet, in losse stukjes tekst zonder spaties ertussen. De plaats en de letterbreedte zeggen waar
een spatie hoort; vet zegt waar een opschrift ophoudt (#432).
"""
from __future__ import annotations

import io
import re
from collections import Counter
from collections.abc import Iterable
from math import hypot
from typing import NamedTuple

from pypdf import PdfReader

from . import Artikel, Geparseerd, enwet
from .http import client
from .pdftekst import VET

API = "https://apis.amategeko.gov.rw/v1/site/documents-files"
# waar de middelste en de rechterkolom kunnen beginnen, als deel van de paginabreedte
_LINKS, _RECHTS = (0.31, 0.42), (0.58, 0.75)


class Stuk(NamedTuple):
    x: float
    y: float
    tekst: str
    vet: bool = False
    corps: float = 11.0


# Letterbreedte in duizendsten van het corps (Times en Times Bold); wat er niet staat is 500.
_BREEDTE = {
    False: {250: " ,.", 333: "!()-I[]`fr’‘", 408: '"', 833: "%", 778: "&m", 180: "'", 564: "+<=>", 278: "/:;\\ijlt", 444: "?acez“”",
            722: "ADGHKNOQUVXYw", 667: "BCR", 611: "ELTZ", 556: "FPS", 389: "Js", 889: "M", 944: "W", 310: "º", 400: "°", 1000: "—"},
    True: {250: " ,.", 333: "!()-:;[]`fjt’‘", 555: '"', 1000: "%W—", 833: "&m", 278: "'/\\il", 570: "+<=>", 722: "ACDNRUVXYw",
           667: "BELTZ", 611: "FP", 778: "GHKOQ", 389: "Is", 944: "M", 556: "Sbdhknpqu", 444: "cerz", 330: "º", 400: "°"},
}
_BREEDTES = {vet: {ord(t): b for b, tekens in per.items() for t in tekens} for vet, per in _BREEDTE.items()}

# "1º", "a)", "(b)": opsommingsnummers staan links van de kantlijn van hun eigen kolom
_NUMMER = re.compile(r"^(?:\d{1,2}\s?[º°]|\([a-z]\)|[a-z]\)|\d{1,2}\))$")
_UITSPRONG = 34.0
_BLADKOP = re.compile(r"Gazette\s*n[o°º]|^\s*\d\d/\d\d/\d{4}\s*$")
_KOPBEGIN = re.compile(r"\s*(?:Articles?[\s_]*(?:\d|[Oo]ne|premier)|CHAPTER|CHAPITRE)")


def _einde(s: Stuk) -> float:
    return s.x + sum(_BREEDTES[s.vet].get(ord(t), 500) for t in s.tekst) * s.corps / 1000


def _regels_van(stukken: list[Stuk]) -> list[list[Stuk]]:
    """De stukken per regel, van boven naar beneden en van links naar rechts; een º staat soms iets hoger."""
    regels: list[list[Stuk]] = []
    for s in sorted(stukken, key=lambda s: -s.y):
        if regels and regels[-1][0].y - s.y <= 3:
            regels[-1].append(s)
        else:
            regels.append([s])
    return [sorted(r, key=lambda s: s.x) for r in regels]


def _in(zone: tuple[float, float], breedte: float, x: float) -> bool:
    return zone[0] * breedte <= x < zone[1] * breedte


def margeparen(bladen: Iterable[list[Stuk]], breedte: float) -> set[tuple[int, int]]:
    """De combinaties (begin Engels, begin Frans) op de bladen van één formaat. De afstand tussen de kolommen ligt vast: ze
    springen samen in en verschuiven soms halverwege een pagina samen. Een andere afstand telt alleen als ze heel vaak
    voorkomt, of als één van de twee kolommen een opsommingsnummer heeft en de andere niet."""
    tellen: Counter[tuple[int, int]] = Counter()
    for stukken in bladen:
        for regel in _regels_van(stukken):
            links = {round(s.x) for s in regel if _in(_LINKS, breedte, s.x)}
            tellen.update((a, b) for a in links for b in {round(s.x) for s in regel if _in(_RECHTS, breedte, s.x)})
    if not tellen:
        return set()
    afstanden: Counter[int] = Counter()
    for (a, b), aantal in tellen.items():
        if aantal >= 4 or len(tellen) < 50:
            afstanden[b - a] += aantal
    vast = afstanden.most_common(1)[0][0] if afstanden else 0
    top = max(tellen.values())
    goed = {(a, b) for (a, b), aantal in tellen.items() if aantal >= 0.25 * top or abs(b - a - vast) <= 1 and aantal >= min(4, top)}
    links, rechts = {a for a, _ in goed}, {b for _, b in goed}
    goed |= {(a, b) for (a, b), aantal in tellen.items() if a in links and b in rechts and aantal >= 0.02 * top}
    return {(a + da, b + db) for a, b in goed for da in (-1, 0, 1) for db in (-1, 0, 1)}


def _met_nummer(regel: list[Stuk], i: int) -> int:
    """Een uitspringend opsommingsnummer vlak vóór stuk ``i`` hoort bij dezelfde kolom."""
    for j in range(i - 1, -1, -1) if i < len(regel) else ():
        if regel[i].x - regel[j].x > _UITSPRONG:
            break
        if _NUMMER.match("".join(s.tekst for s in regel[j:i]).strip()):
            return j
    return i


def _paar(regel: list[Stuk], paren: set[tuple[int, int]]) -> tuple[int, int] | None:
    x = [round(s.x) for s in regel]
    return next(((a, b) for i, a in enumerate(x) for b in x[i + 1:] if (a, b) in paren), None)


def _begin(regel: list[Stuk], zone: tuple[float, float], breedte: float, marges: set[int], buren: list[int], naast: list[int]) -> int:
    """Index van het eerste stuk van een kolom. ``buren``: waar de kolom begint op de regels eromheen. Voorbij die rand telt
    een stuk op een bekende marge, na witruimte of voorbij de marge ``naast`` deze regel. Links van de rand (een
    regel boven een ingesprongen lijst) telt ze na een brede witruimte; bij het Engels, waar dat ook een gat in het
    Kinyarwanda kan zijn, alleen op een bekende marge."""
    rand, dichtbij = min(buren, default=zone[0] * breedte), min(naast, default=zone[1] * breedte)
    for i, s in enumerate(regel):
        kop = regel[i:i + 7]  # ook in losse letters: "A" + "r" + "ti" + "c" + "le 223"
        if _in(zone, breedte, s.x) and any(k.vet for k in kop) and _KOPBEGIN.match("".join(k.tekst for k in kop)):
            return i
        wit = s.x - _einde(regel[i - 1]) if i else breedte
        ruim = round(s.x) in marges and wit > 6 if zone is _LINKS else s.x >= min(marges, default=breedte) - 1.5 and wit > 16
        if ruim or s.x >= rand - 1.5 and (round(s.x) in marges or s.x >= dichtbij - 1.5 or wit > 9):
            return _met_nummer(regel, i)
    return len(regel)


_VAAK = 20
_KORT = {"as", "at", "by", "if", "in", "is", "it", "of", "on", "or", "to"}  # niet "le", "wa" of het "an" van "republic-an"


def woordenschat(stukken: Iterable[Stuk]) -> Counter[str]:
    """De woorden die binnen een stuk aan beide kanten een spatie hebben, dus zeker heel zijn."""
    woorden: Counter[str] = Counter()
    for s in stukken:
        woorden.update(re.findall(r"(?<=\s)[\w’'-]+(?=[\s,;.:])", s.tekst.lower()))
    return woorden


def _gescheiden(links: Stuk, rechts: Stuk, woorden: Counter[str]) -> bool:
    """Staat er een spatie tussen deze twee stukken?"""
    a, b = re.search(r"[\w’'-]*$", links.tekst.lower()).group(), re.match(r"[\w’'-]*", rechts.tekst.lower()).group()
    if rechts.x - _einde(links) <= 0.12 * rechts.corps:
        # Soms staan twee woorden zonder ruimte tegen elkaar ("term" + "of"): alleen los als de wet beide vaak los heeft en samen nooit.
        return all(len(w) > 2 or w in _KORT for w in (a, b)) and min(woorden[a], woorden[b]) >= _VAAK and not woorden[a + b]
    if " " not in links.tekst.strip():
        return True
    # In een uitgevulde regel zijn de spaties binnen het stuk opgerekt, dus het gat zegt niet alles: kijk naar het woord.
    if not a or not b:
        return bool(b) or not re.match(r"[,;.:)º°]", rechts.tekst)
    if a.isdigit() and b.isdigit():
        return False
    return not woorden[a + b] and bool(woorden[a] or woorden[b]) or woorden[a] > woorden[a + b] < woorden[b]


_NETJES = [
    (re.compile(r"(\w) -(?=[a-z])"), r"\1-"),  # "non -officer", "fixed -term"
    (re.compile(r"\b(\d{1,3}(?:,\d{3})+), (?=\d{3}\b)"), r"\1,"),  # "3,000, 000"
    (re.compile(r"(\w) ’s\b"), r"\1’s"),  # "soldier ’s"
    (re.compile(r"\bment al\b"), "mental"),
    (re.compile(r"(?<=\w) Lor(?= [a-z])"), ""),  # begin van "Lorsque" uit de Franse kolom (RwPen 144)
]


def _netjes(zin: str) -> str:
    """Kleine zetfouten van het staatsblad die het afstanden-en-woordenschat-werk van ``_zin`` niet vangt (#432)."""
    for patroon, vervanging in _NETJES:
        zin = patroon.sub(vervanging, zin)
    return zin


def _zin(stukken: list[Stuk], woorden: Counter[str]) -> str:
    uit = ""
    for i, s in enumerate(stukken):
        if i and _gescheiden(stukken[i - 1], s, woorden):
            uit += " "
        uit += s.tekst.replace("\n", "")
    return _netjes(" ".join(uit.split()))


def kolom(stukken: list[Stuk], breedte: float, paren: set[tuple[int, int]], woorden: Counter[str]) -> list[str]:
    """De regels van de middelste kolom van één pagina, van boven naar beneden; een vette regel krijgt ``VET`` ervoor."""
    regels = [r for r in _regels_van(stukken) if not _BLADKOP.search("".join(s.tekst for s in r))]
    gevonden = [_paar(r, paren) for r in regels]
    tellen = Counter(x for r in regels for x in {round(s.x) for s in r})
    hier = {x + d for x, aantal in tellen.items() if aantal >= 4 for d in (-1, 0, 1)}  # een marge van alleen deze pagina
    links, rechts = {a for a, _ in paren}, {b for _, b in paren}
    links |= {x for x in hier if x > min(links, default=breedte)}
    rechts |= {x for x in hier if x > min(rechts, default=breedte)}
    uit = []
    for n, regel in enumerate(regels):
        buren = [p for p in gevonden[max(0, n - 8):n + 9] if p] or [p for p in gevonden if p]
        naast = [p for p in gevonden[max(0, n - 2):n + 3] if p] or buren
        i = _begin(regel, _LINKS, breedte, links, [a for a, _ in buren], [a for a, _ in naast])
        j = _begin(regel, _RECHTS, breedte, rechts, [b for _, b in buren], [b for _, b in naast])
        midden = regel[i:j]
        zin = _zin(midden, woorden)
        if not zin:
            continue
        letters = sum(len(s.tekst.strip()) for s in midden)
        uit.append((VET if sum(len(s.tekst.strip()) for s in midden if s.vet) > 0.6 * letters else "") + zin)
    return uit


def paginas(data: bytes) -> list[list[str]]:
    bladen: list[tuple[list[Stuk], float]] = []
    for pagina in PdfReader(io.BytesIO(data)).pages:
        stukken: list[Stuk] = []

        def bezoek(tekst, cm, tm, font, corps):
            if tekst.strip():
                vet = "bold" in str((font or {}).get("/BaseFont", "")).lower()
                stukken.append(Stuk(tm[4] * cm[0] + tm[5] * cm[2] + cm[4], tm[4] * cm[1] + tm[5] * cm[3] + cm[5], tekst, vet,
                                    corps * hypot(tm[2], tm[3]) * hypot(cm[2], cm[3])))

        pagina.extract_text(visitor_text=bezoek)
        bladen.append((stukken, float(pagina.mediabox.width)))
    woorden = woordenschat(s for stukken, _ in bladen for s in stukken)
    paren = {b: margeparen([stukken for stukken, breedte in bladen if breedte == b], b) for b in {b for _, b in bladen}}
    return [kolom(stukken, breedte, paren[breedte], woorden) for stukken, breedte in bladen]


# Het eerste artikel heet "Article One"; de bladen hebben ook "Article32", "Article_81", "u Article 138", "Artile 11" en "rticle 139".
_ARTIKEL = re.compile(r"^(?:[a-z] )?A?rti(?:cles?|le)[\s_]*(\d{1,3}(?:\s?(?:bis|ter))?|[Oo]ne)\s*[:.]\s*(.*)$")
_TELWOORD = "ONE|TWO|THREE|FOUR|FIVE|SIX|SEVEN|EIGHT|NINE|TEN|FIRST"
_NIVEAU = re.compile(rf"^(TITLE|PART|CHAPTER|SUB[- ]?SECTION|SECTION)\s+([IVXLC]+|\d+|{_TELWOORD})\b\s*[-–:.]?\s*(.*)$", re.I)
_RANG = {"TITLE": 0, "PART": 0, "CHAPTER": 1, "SECTION": 2, "SUBSECTION": 3}
_ONDERDEEL = re.compile(r"^(?:\d{1,2}\s?[º°]|[a-z]\)|\([a-z]\))")


def artikelen(regels: list[str], sprong: int = 10) -> list[Artikel]:
    """Een opschrift loopt door zolang de regels vet zijn. De inhoudsopgave is een eigen reeks; die met de meeste tekst telt.

    Het staatsblad nummert soms zelf verkeerd (artikel 150 van de familiewet heet er nog eens 149, artikel 83 van de
    rechtsvordering 81): een vette kop met een te laag nummer op de plaats van precies één ontbrekend artikel krijgt dat."""
    koppen = [enwet._cijfer("1" if m.group(1).lower() == "one" else m.group(1))[0]
              for r in regels if r.startswith(VET) and (m := _ARTIKEL.match(r.lstrip(VET)))]
    gezien = 0  # vette koppen tot nu toe
    reeksen: list[list[tuple[Artikel, list[str]]]] = [[]]
    niveaus: dict[int, str] = {}
    lopend: list[str] | None = None
    kop: tuple[str, int] | None = None  # het opschrift dat nog doorloopt: van een artikel of van een niveau

    for regel in regels:
        vet, kaal = regel.startswith(VET), regel.lstrip(VET)
        m = _ARTIKEL.match(kaal)
        gezien += bool(m and vet)
        if m and (vet or m.group(2)[:1].isupper()):
            nummer = "1" if m.group(1).lower() == "one" else m.group(1)
            vorige = enwet._cijfer(reeksen[-1][-1][0].nummer)[0] if reeksen[-1] else 0
            if nummer == "1" and vorige > 1:
                reeksen.append([])
                vorige = 0
            if vet and 1 < enwet._cijfer(nummer)[0] <= vorige and koppen[gezien:gezien + 1] == [vorige + 2]:
                nummer = str(vorige + 1)
            if vorige < enwet._cijfer(nummer)[0] <= vorige + sprong:
                lopend = []
                pad = " › ".join(niveaus[r] for r in sorted(niveaus)) or None
                reeksen[-1].append((Artikel(nummer=nummer, opschrift=m.group(2) or None, tekst="", pad=pad), lopend))
                kop = ("artikel", 0) if vet else None
                continue
        n = _NIVEAU.match(kaal) if vet else None
        if n:
            rang = _RANG[n.group(1).upper().replace("-", "").replace(" ", "")]
            for r in [r for r in niveaus if r >= rang]:
                del niveaus[r]
            niveaus[rang] = kaal
            kop, lopend = ("niveau", rang), None
            continue
        if vet and kop:
            if kop[0] == "niveau":
                niveaus[kop[1]] += " " + kaal
            else:
                a = reeksen[-1][-1][0]
                a.opschrift = f"{a.opschrift or ''} {kaal}".strip()
            continue
        if _SLOT.match(kaal):
            lopend = None
        kop = None
        if lopend is not None:
            if lopend and not _ONDERDEEL.match(kaal):
                lopend[-1] += ("" if lopend[-1].endswith("-") and kaal[:1].islower() else " ") + kaal
            else:
                lopend.append(kaal)
    beste = max(reeksen, key=lambda reeks: sum(len(r) for _, tekst in reeks for r in tekst))
    for a, tekst in beste:
        a.tekst = "\n\n".join(_netjes(t) for t in tekst) or a.opschrift or ""
    return [a for a, _ in beste if a.tekst]


# de plaats en datum en de ondertekening na het laatste artikel
_SLOT = re.compile(r"^(?:Kigali,|\(s[eé]\))")


def parse(data: bytes, wet_id: str, titel: str | None = None) -> Geparseerd:
    return Geparseerd(
        wet_id=wet_id, titel=titel or wet_id, versie="Engelse kolom van de Official Gazette; latere wijzigingen niet verwerkt",
        bron_url="https://amategeko.gov.rw/", ruw=data, ruw_extensie="pdf", artikelen=artikelen(enwet._regels(paginas(data))),
    )


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=180.0) as c:
        r = c.get(f"{API}/{wet_id}")
        r.raise_for_status()
        pdf = c.get(r.json()["data"]["file_url"])
        pdf.raise_for_status()
    return parse(pdf.content, wet_id, titel=titel)

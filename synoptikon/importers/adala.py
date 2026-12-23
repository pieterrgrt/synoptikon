"""MA: de Marokkaanse wetboeken uit Adala, het juridische portaal van het ministerie van Justitie (#203).

Adala (adala.justice.gov.ma) geeft geconsolideerde Franse teksten als pdf met tekstlaag; geen robots.txt (404) en geen
voorwaarden gepubliceerd (23-12-2026). Het Arabisch is de officiële taal van de wet, het Frans de officiële vertaling.
De map (`/fr/resources/<map>`) bevat in `__NEXT_DATA__` per document een vast nummer en het pad van het bestand; dat pad
verandert als het ministerie een nieuwe versie plaatst, dus het nummer is de sleutel: `wet_id` = "<map>/<nummer>".

Eigenaardigheden van de pdf's:

* voetnoten staan onderaan de pagina ("38 - Les dispositions de …") en hun cijfer plakt aan het woord of het
  artikelnummer: "Article 11238" is artikel 112 met noot 38. De noten zijn doorgenummerd; een regel telt alleen als
  noot wanneer het nummer op het vorige volgt en het cijfer hoger op de pagina als verwijzing staat;
* een vervallen artikel heeft geen tekst, alleen een noot; dan komt die noot tussen haken als tekst;
* vette koppen zijn soms dubbel gezet ("TTIITTRREE") en worden teruggebracht tot één letter;
* vóór het wetboek staat het uitvaardigingsdahir met een eigen "Article premier", en noten halen artikelen van andere
  wetten aan: de langste oplopende reeks telt.
"""
from __future__ import annotations

import json
import re
from urllib.parse import quote

from . import Artikel, Geparseerd, pdftekst
from .http import client

BASIS = "https://adala.justice.gov.ma"

_ACHTER = r"bis|ter|quater|quinquies|sexies|septies|octies|nonies"
_KOP = re.compile(rf"^(?:Article|ARTICLE)\s+([Pp]remier|PREMIER|1er|\d+(?:[-.]\d+)*)\s*({_ACHTER})?\s*(\d{{1,3}})?\s*(?:[:.\-–]\s*(.*))?$")
# "Articles 185 à 20083": vervallen artikelen bij elkaar, met noot 83
_BEREIK = re.compile(r"^Articles\s+(\d+)\s+(à|et)\s+(\d+)$")
_RANG = {"PARTIE": 0, "LIVRE": 1, "TITRE": 2, "SOUS-TITRE": 3, "CHAPITRE": 4, "SECTION": 5, "SOUS-SECTION": 6, "PARAGRAPHE": 7}
_TEL = (r"(?:[IVXL]+|Il|\d+|PRELIMINAIRE|PR[ÉE]LIMINAIRE|PREMI[EÈÉ]RE?|DEUXI[EÈÉ]ME|SECONDE?|TROISI[EÈÉ]ME|QUATRI[EÈÉ]ME|CINQUI[EÈÉ]ME|"
        r"SIXI[EÈÉ]ME|SEPTI[EÈÉ]ME|HUITI[EÈÉ]ME|NEUVI[EÈÉ]ME|DIXI[EÈÉ]ME|ONZI[EÈÉ]ME|DOUZI[EÈÉ]ME)(?:\s+(?:BIS|TER))?")
_NIVEAU = re.compile(rf"^(PARTIE|LIVRE|SOUS-TITRE|TITRE|CHAPITRE|SOUS-SECTION|SECTION|PARAGRAPHE)\s+{_TEL}\s*(?:[:.\-–].*|\d{{0,3}})$", re.I)
_DEEL = re.compile(r"^(?:PREMI[EÈÉ]RE|DEUXI[EÈÉ]ME|TROISI[EÈÉ]ME)\s+PARTIE\b.*$", re.I)
_PAGINA = re.compile(r"^-?\s*\d{1,3}\s*-?$")
_EINDE = re.compile(r"^(?:TABLE DES MATI[EÈ]RES|SOMMAIRE)\b", re.I)
_NOOT = re.compile(r"^(\d{1,3})\s?[-–]\s?(?=\S)")
_NOOTWOORD = re.compile(r"(?:Voir|[Cc]f|Ibid|A comparer|Il y a|Les? terme|Les? disposition|Les? articles?|Articles? |Alinéa|\d+(?:er|[eè]me)? alinéa|Dahir|Le dahir|Bulletin|Comparer|Rectifi|Intitulé|"
                        r"L.article|L.intitulé|L.alinéa|Loi |Décret|Arrêté|Ancien|Abrog|Modifi|Complét|Ajout|Titre |Chapitre |Section )")
_LIJST = re.compile(r"^(?:[-–•]|\d{1,2}\s?[-–°).]|[a-z]\s?[-).]|[IVX]+\s?[-–.])\s*\S")


def _enkel(regel: str) -> str:
    """"TTIITTRREE  IIII" → "TITRE II"; andere regels blijven zoals ze zijn."""
    woorden = regel.split()
    dubbel = [w for w in woorden if len(w) % 2 == 0 and all(w[i] == w[i + 1] for i in range(0, len(w), 2))]
    if not woorden or len("".join(dubbel)) < 0.6 * len("".join(woorden)) or not any(len(w) >= 4 for w in dubbel):
        return " ".join(woorden)
    return " ".join(w[::2] if w in dubbel else w for w in woorden)


def _pagina(regels: list[str], volgende: int) -> tuple[list[str], dict[int, str]]:
    """(tekstregels, voetnoten) van één pagina; `volgende` is het eerstvolgende nootnummer."""
    # Word zet vóór de noten een regel van spaties; wat daar nog boven de eerste noot staat, is het vervolg van de vorige pagina.
    streep = next((i for i, r in enumerate(regels) if len(r) >= 25 and not r.strip() and any(_NOOT.match(x) for x in regels[i:])), None)
    if streep is not None:
        eerste = next(i for i in range(streep, len(regels)) if _NOOT.match(regels[i]))
        if not any(_KOP.match(" ".join(r.split())) for r in regels[streep:eerste]):
            regels = regels[:streep + 1] + regels[eerste:]
    kaal = [(_enkel(r), i == 0 or not regels[i - 1].strip()) for i, r in enumerate(regels)]
    kaal = [(r, na_leeg) for r, na_leeg in kaal if r and not _PAGINA.match(r)]
    regels = [r for r, _ in kaal]
    for i, (regel, na_leeg) in enumerate(kaal):
        m = _NOOT.match(regel)
        # Een onderdeel van een opsomming ("6 – un tiers …") heeft geen lege regel erboven en geen nootwoord.
        if not m:
            continue
        verwezen = re.search(rf"(?:[^\s\d]|Articles? .*\d|\s){m[1]}(?=[\s.,;:)]|$)", "\n".join(regels[:i]))
        woord = _NOOTWOORD.match(regel, m.end())
        if not (woord and (verwezen or na_leeg) or na_leeg and verwezen and volgende <= int(m[1]) <= volgende + 8):
            continue
        noten: dict[int, str] = {}
        nummer = int(m[1])
        for r in regels[i:]:
            n = _NOOT.match(r)
            if n and (not noten or int(n[1]) == nummer + 1):
                nummer = int(n[1])
                noten[nummer] = r[n.end():]
            else:
                noten[nummer] += " " + r
        return regels[:i], noten
    return regels, {}


def _keuzes(ruw: str, noten: dict[int, str]) -> list[tuple[str, int | None]]:
    """(nummer, noot): het artikelnummer zoals het er staat, en zonder een aangeplakt nootcijfer van deze pagina."""
    if re.search(r"[-.]\d{3,}$", ruw):
        return [(ruw[:-k], int(ruw[-k:])) for k in (1, 2, 3) if ruw[-k - 1].isdigit()]  # "503-1238": 503-1, noot 238
    uit: list[tuple[str, int | None]] = [(ruw, None)]
    uit += [(k, n) for n in noten if ruw.endswith(str(n)) and (k := ruw[:-len(str(n))].rstrip(".-"))]
    return uit


def _sleutel(nummer: str) -> tuple[int, ...]:
    """"65-4" → (65, 4, 0), "58 ter" → (58, 0, 3): op volgorde te vergelijken."""
    cijfers = [int(x) for x in re.findall(r"\d+", nummer)][:2]
    achter = nummer.split()[1:]
    return (*cijfers, *[0] * (2 - len(cijfers)), _ACHTER.split("|").index(achter[0]) + 2 if achter else 0)


def _reeks(koppen: list[tuple[int, str, int | None]]) -> dict[int, tuple[str, int | None]]:
    """Kiest uit alle koppen (regel, nummer, noot) de langste oplopende reeks: regel → (nummer, noot).

    Het uitvaardigingsdahir en in noten aangehaalde artikelen van andere wetten vallen er zo buiten. Een sprong in de
    nummering kost iets, zodat "11238" artikel 112 met noot 38 wordt; bij gelijke stand wint de laatste kop (het
    "Article premier" van het wetboek, niet dat van het dahir)."""
    beste: list[tuple[float, int]] = []
    sleutels = [_sleutel(n) for _, n, _ in koppen]
    for i, (regel, _, _) in enumerate(koppen):
        score, van = -0.05 * min(sleutels[i][0], 200), -1
        for j in range(max(0, i - 400), i):
            if koppen[j][0] < regel and sleutels[j] < sleutels[i]:
                s = beste[j][0] - 0.05 * min(max(sleutels[i][0] - sleutels[j][0] - 1, 0), 200)
                if s >= score:
                    score, van = s, j
        beste.append((score + 1, van))
    uit: dict[int, tuple[str, int | None]] = {}
    i = max(range(len(koppen)), key=lambda k: beste[k][0], default=-1)
    while i >= 0:
        uit[koppen[i][0]] = koppen[i][1:]
        i = beste[i][1]
    return uit


def _tekst(regels: list[str]) -> str:
    alineas: list[str] = []
    for regel in regels:
        if alineas and not (alineas[-1][-1] in ".;:!" and not regel[0].islower()) and not (_LIJST.match(regel) and alineas[-1][-1] in ".;:,"):
            alineas[-1] += regel if alineas[-1].endswith("-") and not alineas[-1].endswith(" -") else " " + regel
        else:
            alineas.append(regel)
    return "\n\n".join(alineas)


def artikelen(paginas: list[list[str]]) -> list[Artikel]:
    regels: list[tuple[str, dict[int, str]]] = []
    volgende = 1
    for pagina in paginas:
        tekst, noten = _pagina(pagina, volgende)
        if noten:
            volgende = max(noten) + 1
        verwijzing = re.compile(r"(?<=[^\W\d_])(?:%s)(?=[\s.,;:)]|$)|(?<=[.,;:»)]) ?(?:%s)$" % ((("|".join(map(str, noten)) or "$^"),) * 2))
        for r in tekst:
            regels.append((r if _KOP.match(r) else verwijzing.sub("", r).rstrip(), noten))
    koppen: list[tuple[int, str, int | None]] = []
    for i, (regel, noten) in enumerate(regels):
        if m := _KOP.match(regel):
            ruw = "1" if m[1].lower() in ("premier", "1er") else m[1]
            if m[2]:
                koppen.append((i, f"{ruw} {m[2]}", int(m[3]) if m[3] else None))
            elif m[3]:
                koppen.append((i, ruw, int(m[3])))
            else:
                koppen += [(i, n, noot) for n, noot in _keuzes(ruw, noten)]
    gekozen = _reeks(koppen)

    gevonden: list[tuple[Artikel, list[str], int | None, dict[int, str]]] = []
    niveaus: dict[int, str] = {}
    lopend: list[str] | None = None
    i = -1
    while i + 1 < len(regels):
        i += 1
        regel, noten = regels[i]
        pad = " › ".join(niveaus[k] for k in sorted(niveaus)) or None
        if not regel:
            continue
        if i in gekozen:
            nummer, noot = gekozen[i]
            eerste = _KOP.match(regel)[4]
            lopend = [eerste] if eerste else []
            gevonden.append((Artikel(nummer=nummer.replace(" ", ""), tekst="", pad=pad), lopend, noot, noten))
        elif (b := _BEREIK.match(regel)) and gevonden and int(b[1]) == int(re.match(r"\d+", gevonden[-1][0].nummer)[0]) + 1:
            tot, noot = min(((int(n), noot) for n, noot in _keuzes(b[3], noten) if int(n) > int(b[1])), default=(0, None))
            if noot is not None:
                gevonden += [(Artikel(nummer=str(n), tekst="", pad=pad), [], noot, noten) for n in range(int(b[1]), tot + 1)]
            lopend = None
        elif _EINDE.match(regel) and gevonden:
            lopend = None
        elif _NIVEAU.match(regel) or _DEEL.match(regel):
            blok = [regel]
            for j, (r, _) in enumerate(regels[i + 1:i + 6], i + 1):
                if j in gekozen or _NIVEAU.match(r) or _DEEL.match(r) or r.startswith("(Article"):
                    break
                blok.append(r)
            else:
                blok = blok[:1]  # geen kop of artikel in de buurt: het vervolg is gewone tekst
            i += len(blok) - 1
            if i + 1 < len(regels) and regels[i + 1][0].startswith("(Article"):
                i += 1
            rang = 0 if _DEEL.match(regel) else _RANG[_NIVEAU.match(regel)[1].upper()]
            niveaus = {k: v for k, v in niveaus.items() if k < rang}
            niveaus[rang] = re.sub(r"(?<=[^\W\d_])\s*\d{1,3}$", "", " ".join(blok)) if len(blok) > 1 else regel
            lopend = None
        elif lopend is not None:
            lopend.append(regel)
    uit: list[Artikel] = []
    for a, tekst, noot, noten in gevonden:
        if noot not in noten:  # de noot kan bij het eerste van een rij vervallen artikelen staan
            noot = next((n for n, t in noten.items() if re.search(rf"\b{re.escape(a.nummer)}\b", t)), None)
        a.tekst = _tekst(tekst) or (f"[{noten[noot]}]" if noot in noten else "")
        if a.tekst:
            uit.append(a)
    return uit


def _versie(paginas: list[list[str]]) -> str:
    """De datum op het voorblad; ontbreekt die, dan het jaar van de afkondiging."""
    begin = " ".join(" ".join(r.split()) for p in paginas[:3] for r in p)
    m = re.search(r"Ver(?:sion|ison) consolid[ée]e (?:en date )?du\s+(\d{1,2}(?:er)? \S+ \d{4})", begin, re.I)
    if m:
        return f"geconsolideerd tot {m[1]}"
    m = re.search(r"\((\d{1,2}(?:er)?\s+[a-zéûA-ZÉÛ]+\s+\d{4})\)", begin)
    return f"zoals afgekondigd op {m[1]}" if m else ""


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    paginas = pdftekst.regels(data, spaties=True)
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=_versie(paginas), bron_url=bron_url,
                      artikelen=artikelen(paginas), ruw=data, ruw_extensie="pdf")


def bestand(pagina: str, nummer: int) -> str:
    """Het adres van document `nummer` op een mappagina."""
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', pagina, re.S)
    stapel = [json.loads(m[1])] if m else []
    while stapel:
        o = stapel.pop()
        if isinstance(o, dict):
            if o.get("id") == nummer and isinstance(o.get("path"), str) and o["path"].startswith("uploads/"):
                return f"{BASIS}/api/{quote(o['path'])}"
            stapel += o.values()
        elif isinstance(o, list):
            stapel += o
    raise ValueError(f"document {nummer} staat niet meer in de map van Adala")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    map_, nummer = wet_id.split("/")
    with client(timeout=180.0) as c:
        r = c.get(f"{BASIS}/fr/resources/{map_}")
        r.raise_for_status()
        url = bestand(r.text, int(nummer))
        r = c.get(url)
        r.raise_for_status()
    return parse(r.content, wet_id, url, titel)

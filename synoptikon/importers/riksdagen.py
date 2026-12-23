"""SE: Riksdagens öppna data, Svensk författningssamling in de geconsolideerde stand van Regeringskansliet (SFST).

`https://data.riksdagen.se/dokument/sfs-1915-218.json` geeft metadata en de tekst als HTML; de ondertitel
("t.o.m. SFS 1994:1513") is de laatst verwerkte wijziging, en dus onze versie. De HTML is geen nette XML
(losse <p>-ankers tussen de leden), dus we knippen op de vaste markeringen:

* <h3 name="K1">1 kap. …</h3>: hoofdstuk (balken en nieuwere wetten); <h3>/<h4> zonder K-naam: kop
  boven één paragraaf (opschrift) of een reeks (een eenheid in het pad);
* <a class="paragraf" name="K1P2"><b>2 §</b></a>: begin van een paragraaf, tot de volgende markering;
* <p>-ankers scheiden de leden (*stycken*), <br /> de regels van een opsomming;
* <h3 name="overgang">: overgangsbepalingen, daar houden we op.

Staat een paragraaf er twee keer (de geldende met "/Upphör att gälla U:…/" en de nieuwe met "/Träder i kraft
I:…/"), dan nemen we de eerste, die nu geldt. Verwijzingen naar de wijzigingswet aan het eind van een lid
(<i>Lag (1994:1513)</i>) vallen weg.

Nummering: begint de paragraafnummering per hoofdstuk opnieuw (de balkar, aktiebolagslagen), dan
"hoofdstuk:paragraaf" ("RB 1:1", "BrB 3:1"); anders alleen de paragraaf ("36 § AvtL").

Korte lagar zonder paragrafen worden één teksteenheid met het dok_id als nummer (#406, zelfde vorm als de verdragen in
#376). Het register geeft ook ingetrokken lagar ("Upphävd" in het document); zo'n wet zonder paragrafen lezen we niet in
en ze telt niet mee in de dekking.
"""
from __future__ import annotations

import html
import json
import re
import time
from datetime import date

import httpx

from . import Artikel, Geparseerd
from .http import client

URL = "https://data.riksdagen.se/dokument/{id}.json"
LISTA = "https://data.riksdagen.se/dokumentlista/"
_GRONDLAGAR = {"Regeringsform", "Tryckfrihetsförordning", "Successionsordning", "Riksdagsordning"}
_JAARPOGINGEN = 3
WEB = "https://rkrattsbaser.gov.se/sfst?bet={bet}"  # de bron die het document zelf noemt

_TOKEN = re.compile(
    r'<h3 name="overgang"'
    r'|<h3 name="K(?P<kap>[^"]*)"[^>]*>(?P<kaptekst>.*?)</h3>'
    r'|<h[34][^>]*>(?P<kop>.*?)</h[34]>'
    r'|<a class="paragraf" name="(?P<naam>[^"]*)"><b>(?P<par>[^<]*)</b></a>',
    re.S,
)
_STATUS = re.compile(r"/\s*(?:Upphör att gälla|Träder i kraft)\s+[UI]:[^/]*/")


def _schoon(fragment: str) -> str:
    t = re.sub(r"<i>\s*(?:Lag|Förordning|Kungörelse)\s*\([^)]*\)\.?\s*</i>\.?", "", fragment)
    t = re.sub(r"<p>\s*<a name=\"[^\"]*\"></a>\s*</p>", "\n\n", t)
    t = re.sub(r"<br\s*/?>", "\n", t)
    t = re.sub(r"<[^>]+>", "", t)
    t = _STATUS.sub("", html.unescape(t))
    leden = []
    for lid in re.split(r"\n\s*\n", t):
        regels = [re.sub(r"[ \t\r\xa0]+", " ", r).strip() for r in lid.split("\n")]
        lid = "\n".join(r for r in regels if r)
        if lid:
            leden.append(lid)
    return "\n\n".join(leden)


def _kopnummer(tekst: str) -> str | None:
    m = re.match(r"(\d+(?:\s?[a-zåäö])?)\s*kap\.", tekst)
    return re.sub(r"(\d)\s?([a-zåäö])", r"\1 \2", m.group(1)) if m else None


def _geheel(h: str) -> str:
    """De tekst van een lag zonder paragrafen: na de metadata (tot <hr />), zonder het blok overgangsbepalingen (tot de volgende kop) maar met de bijlage
    die erachter staat: bij een verdragswet is dat het verdrag zelf."""
    h = h.split("<hr />", 1)[-1]
    h = re.sub(r'<h[34][^>]*>\s*(?:<a[^>]*>)?\s*Övergångsbestämmelser.*?(?=<h[34] name="(?!Övergång)|\Z)', "", h, flags=re.S)
    return _schoon(re.sub(r"<h[34][^>]*>(.*?)</h[34]>", r"<br /><br />\1<br /><br />", h, flags=re.S))


def upphavd(data: bytes | dict) -> str | None:
    """De datum waarop de wet is ingetrokken ("1987-07-01"), als die voorbij is."""
    d = (json.loads(data) if isinstance(data, (bytes, str)) else data)["dokumentstatus"]
    uppgifter = (d.get("dokuppgift") or {}).get("uppgift") or []
    for u in [uppgifter] if isinstance(uppgifter, dict) else uppgifter:
        if u.get("kod") == "upphavd" and (datum := (u.get("text") or "")[:10]) and datum <= date.today().isoformat():
            return datum
    return None


def parse(data: bytes | dict, id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    doc = (json.loads(data) if isinstance(data, (bytes, str)) else data)["dokumentstatus"]["dokument"]
    h = doc.get("html") or ""
    begin = h.find("</div>", h.find('class="sfstoc"')) if 'class="sfstoc"' in h else 0
    h = h[max(begin, 0):]

    if 'class="paragraf"' in h and not re.search(r'<a class="paragraf"[^>]*><b>[^<]*§', h):  # Successionsordningen: "§ 1."
        h = re.sub(r'(<a class="paragraf" name="[^"]*"><b>)(?:<p />)?\s*§\s*(\d+(?:\s?[a-zåäö])?)\.\s*(</b></a>)', r"\1\2 §\3", h)

    # (hoofdstuk, nummer, tekst, pad, kop) per paragraaf; koppen tussen paragrafen houden we apart bij
    ruwe: list[tuple[str | None, str, str, list[str], int | None]] = []
    koppen: list[str] = []
    pad: list[str] = []
    hoofdstuk: str | None = None
    kop: int | None = None  # index in `koppen` van de kop die nu geldt
    tokens = list(_TOKEN.finditer(h))
    for i, m in enumerate(tokens):
        if m.group(0).startswith('<h3 name="overgang"'):
            break
        eind = tokens[i + 1].start() if i + 1 < len(tokens) else len(h)
        if m.group("kaptekst") is not None:
            tekst = _schoon(m.group("kaptekst")).replace("\n", " ")
            hoofdstuk, pad, kop = _kopnummer(tekst), [tekst] if tekst else [], None
        elif m.group("kop") is not None:
            tekst = _schoon(m.group("kop")).replace("\n", " ")
            if tekst and tekst != "Innehåll:":
                koppen.append(tekst)
                kop = len(koppen) - 1
        elif m.group("par") is not None:
            nm = re.match(r"(\d+(?:\s?[a-zåäö])?)\s*§", m.group("par").strip())
            if nm:
                nr = re.sub(r"(\d)\s?([a-zåäö])", r"\1 \2", nm.group(1))
                ruwe.append((hoofdstuk, nr, _schoon(h[m.end():eind]), list(pad), kop))

    nummers = [nr for _, nr, _, _, _ in ruwe]
    per_hoofdstuk = any(hs for hs, *_ in ruwe) and len(nummers) > len(set(nummers))
    gebruik: dict[int, int] = {}
    for *_, k in ruwe:
        if k is not None:
            gebruik[k] = gebruik.get(k, 0) + 1
    artikelen: list[Artikel] = []
    gezien: set[str] = set()
    for hoofdstuk, nr, tekst, p, k in ruwe:
        if per_hoofdstuk and hoofdstuk:
            nr = f"{hoofdstuk}:{nr}"
        if nr in gezien:
            continue
        gezien.add(nr)
        opschrift = None
        if k is not None and gebruik[k] == 1:
            opschrift = koppen[k]
        elif k is not None:
            p = [*p, koppen[k]]
        artikelen.append(Artikel(nummer=nr, tekst=tekst or "(upphävd)", opschrift=opschrift, pad=" › ".join(p) or None))

    if not artikelen and not upphavd(data) and (tekst := _geheel(h)):
        artikelen = [Artikel(nummer=id, tekst=tekst)]

    versie = (doc.get("subtitel") or "").strip() or f"SFS {doc.get('beteckning', id)}"
    if titel is None:
        titel = re.sub(r"\s+", " ", doc.get("titel") or "").strip() or id
    ruw = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
    return Geparseerd(wet_id=id, titel=titel, versie=versie, bron_url=bron_url or WEB.format(bet=doc.get("beteckning") or id), artikelen=artikelen,
                      ruw=ruw, ruw_extensie="json")


def is_wet(titel: str, beteckning: str) -> bool:
    """Is dit een lag, balk of grondwet (en geen förordning, kungörelse of wijzigingswet)?"""
    if beteckning[:1].isalpha():
        return False
    if "om ändring i" in titel:
        return False
    kop = titel.split("(", 1)[0].strip()
    return (titel.startswith("Lag ") or titel.startswith("Lag(")
            or kop.endswith("lag") or kop.endswith("balk") or kop in _GRONDLAGAR)


def _lijst(c, jaar: int, p: int) -> dict:
    r = c.get(LISTA, params={"doktyp": "sfs", "utformat": "json", "sz": "500", "rm": str(jaar), "p": str(p)})
    r.raise_for_status()
    return json.loads(r.content.decode("utf-8-sig"))


def geldende_wetten(per_jaar: dict[int, list[dict]] | None = None) -> set[str]:
    """De dok_id's van alle geldende lagar, balkar en grundlagar; `per_jaar` (jaar → dokumenten) is er voor tests."""
    uit: set[str] = set()
    if per_jaar is not None:
        for docs in per_jaar.values():
            for doc in docs:
                if is_wet(doc.get("titel") or "", doc.get("beteckning") or ""):
                    uit.add(doc["dok_id"])
        return uit
    with client() as c:
        for jaar in range(1700, date.today().year + 1):
            for poging in range(1, _JAARPOGINGEN + 1):
                try:
                    uit |= _jaar(c, jaar)
                    break
                except (httpx.TransportError, RuntimeError, ValueError):  # verbroken, onvolledig of half antwoord
                    if poging == _JAARPOGINGEN:
                        raise
                    time.sleep(5 * poging)
    return uit


def _jaar(c, jaar: int) -> set[str]:
    """De dok_id's van de geldende wetten van één jaar; een onvolledige lijst is een fout."""
    uit: set[str] = set()
    gezien: set[str] = set()
    p = 1
    while True:
        dl = _lijst(c, jaar, p).get("dokumentlista") or {}
        traffar = int(dl.get("@traffar") or 0)
        sidor = int(dl.get("@sidor") or 0)
        sida = int(dl.get("@sida") or p)
        docs = dl.get("dokument") or []
        if isinstance(docs, dict):
            docs = [docs]
        for doc in docs:
            gezien.add(doc["dok_id"])
            if is_wet(doc.get("titel") or "", doc.get("beteckning") or ""):
                uit.add(doc["dok_id"])
        if sida >= sidor or not docs:
            break
        p += 1
    if len(gezien) < traffar:
        raise RuntimeError(f"rm={jaar}: {len(gezien)} unieke dok_id's van {traffar} treffers")
    return uit


def haal_op(id: str, titel: str | None = None) -> Geparseerd:
    """`id`: SFS-nummer als '1915:218' of dok_id 'sfs-1915-218' (avtalslagen)."""
    if ":" in id:
        jaar, nr = id.split(":", 1)
        id = f"sfs-{jaar}-{nr}"
    with client(timeout=180.0) as c:
        r = c.get(URL.format(id=id))
        r.raise_for_status()
    g = parse(r.content, id, None, titel)
    if not g.artikelen and (datum := upphavd(r.content)):
        raise ValueError(f"ingetrokken per {datum}")
    return g

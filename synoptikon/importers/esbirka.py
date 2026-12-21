"""CZ: wettekst uit de open fragmentdata van e-Sbírka.

Dataset 002 bevat per wet de beschikbare versies. Voor de nieuwste versie op de
peildatum bevragen we dezelfde open data via het SPARQL-eindpunt, in plaats van
de volledige dagdumps 001 (172 MB), 003 (1,2 GB) en 004 (510 MB) te downloaden.
De vraag volgt precies de keten uit de officiële documentatie:

    versie → označení fragmentu (003) → tekstfragment (004, `text-fragmentu`).

Eén vraag per 4.000 fragmenten voorkomt dat duizenden IRI's afzonderlijk moeten
worden opgehaald. Koppen (`Cast`, `Hlava`, `Dil`, `Oddil`, `Pododdil`) vormen het
`pad`; alinea's, letters en punten onder een `Paragraf` vormen de artikeltekst.
De SPARQL-volgorde `pořadí-fragmentu…` bepaalt ook de artikelvolgorde.

robots.txt staat de open data toe met Crawl-delay 1 (21-12-2026). De gedeelde
HTTP-client houdt die seconde al aan. Geen REST-sleutel of account nodig.
"""
from __future__ import annotations

import gzip
import html
import json
import re
from dataclasses import dataclass, field
from datetime import date

from . import Artikel, Geparseerd
from .http import client

ACT = "https://opendata.eselpoint.gov.cz/datove-sady-esbirka/002PravniAkt.json.gz"
SPARQL = "https://opendata.eselpoint.gov.cz/sparql"
IRI = "https://opendata.eselpoint.gov.cz/esel-esb/"
POJEM = "https://slovník.gov.cz/datový/sbírka/pojem/"
PORTAAL = "https://www.e-sbirka.cz/sb/"
PAGINA = 4000

_QUERY = """
PREFIX esb: <https://slovník.gov.cz/datový/sbírka/pojem/>
SELECT ?oznaceni ?citace ?poradi ?typ ?predka ?tekst WHERE {
  VALUES ?verze { <%s> }
  ?verze esb:má-fragment-znění ?oznaceni .
  ?oznaceni esb:obsahuje-fragment ?fragment ;
            esb:citace-označení-fragmentu-znění-právního-aktu ?citace ;
            esb:pořadí-fragmentu-znění-právního-aktu ?poradi .
  ?fragment esb:text-fragmentu ?tekst ;
            esb:má-typ-fragmentu ?typ .
  OPTIONAL { ?oznaceni esb:má-předka ?predka }
} ORDER BY ?poradi ?oznaceni
LIMIT %d OFFSET %d
"""
_KOPPEN = {"Cast", "Hlava", "Dil", "Oddil", "Pododdil"}


@dataclass
class Fragment:
    iri: str
    citatie: str
    volgorde: str
    typ: str
    ouder: str | None
    tekst: str
    kinderen: list[str] = field(default_factory=list)


def _waarden(binding: dict) -> dict[str, str | None]:
    return {k: (v.get("value") if isinstance(v, dict) else None)
            for k, v in binding.items() if k in {"oznaceni", "citace", "poradi", "typ", "predka", "tekst"}}


def _fragmenten_uit(bindings: list[dict]) -> dict[str, Fragment]:
    uit: dict[str, Fragment] = {}
    for binding in bindings:
        b = _waarden(binding)
        if not b.get("oznaceni"):
            continue
        iri = b["oznaceni"]
        uit[iri] = Fragment(
            iri=iri,
            citatie=b.get("citace") or "",
            volgorde=b.get("poradi") or "",
            typ=(b.get("typ") or "").rsplit("/", 1)[-1],
            ouder=b.get("predka"),
            tekst=b.get("tekst") or "",
        )
    for f in uit.values():
        if f.ouder in uit:
            uit[f.ouder].kinderen.append(f.iri)
    for f in uit.values():
        f.kinderen.sort(key=lambda iri: (uit[iri].volgorde, iri))
    return uit


def _schoon(fragment: str) -> str:
    t = re.sub(r"<br\s*/?>", "\n", fragment, flags=re.I)
    t = html.unescape(re.sub(r"<[^>]+>", "", t))
    return re.sub(r"\s+", " ", t.replace("\xa0", " ")).strip()


def _pad(fragmenten: dict[str, Fragment], f: Fragment) -> str | None:
    delen = []
    ouder = fragmenten.get(f.ouder or "")
    while ouder is not None:
        if ouder.typ != "Paragraf":
            tekst = _schoon(ouder.tekst) or ouder.citatie
            if tekst:
                delen.append(tekst)
        ouder = fragmenten.get(ouder.ouder or "")
    return " › ".join(reversed(delen)) or None


def _artikel(fragmenten: dict[str, Fragment], f: Fragment, pad: str | None) -> Artikel | None:
    m = re.match(r"^§\s*(\S+)", f.citatie)
    if not m:
        return None
    nummer = m.group(1)
    eigen = _schoon(f.tekst)
    rest = re.sub(r"^§\s*" + re.escape(nummer) + r"\b\s*", "", eigen).strip()
    delen = [rest] if rest else []

    def loop(iri: str) -> None:
        for kind in fragmenten[iri].kinderen:
            k = fragmenten[kind]
            if k.typ == "Paragraf":
                continue
            tekst = _schoon(k.tekst)
            if k.typ not in _KOPPEN and tekst and tekst != k.citatie:
                delen.append(tekst)
            loop(kind)

    loop(f.iri)
    # Geen herhaling van alleen het artikelnummer of een lege kop.
    delen = [d for d in delen if d and d != f.citatie and not re.fullmatch(r"§\s*\S+", d)]
    return Artikel(nummer=nummer, tekst="\n\n".join(delen) or "—", pad=pad)


def parse(data: bytes | list[dict], wet_id: str, bron_url: str | None = None, titel: str | None = None,
          versie: str | None = None) -> Geparseerd:
    """Maak artikelen van SPARQL-resultaatbindings; geen netwerk."""
    if isinstance(data, bytes):
        data = json.loads(data)["results"]["bindings"]
    fragmenten = _fragmenten_uit(data)
    artikelen: list[Artikel] = []
    gezien: set[str] = set()
    for f in sorted(fragmenten.values(), key=lambda f: (f.volgorde, f.iri)):
        if f.typ != "Paragraf":
            continue
        a = _artikel(fragmenten, f, _pad(fragmenten, f))
        if a is not None and a.nummer not in gezien:
            gezien.add(a.nummer)
            artikelen.append(a)
    if versie is None:
        versie = wet_id
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=versie,
                      bron_url=bron_url or PORTAAL + wet_id.removeprefix("sb/"), artikelen=artikelen,
                      ruw=json.dumps(data, ensure_ascii=False).encode("utf-8"), ruw_extensie="json", stijl="§")


def _json(data: bytes) -> dict:
    if data.startswith(b"\x1f\x8b"):
        data = gzip.decompress(data)
    return json.loads(data)


def kies_versie(data: bytes, wet_id: str, peildatum: date | None = None) -> str:
    """Volledige SPARQL-IRI van de nieuwste versie die op de peildatum geldt."""
    peil = peildatum or date.today()
    prefix = f"esel-esb:eli/cz/{wet_id}/"
    for item in _json(data).get("položky", []):
        if item.get("iri") != prefix.rstrip("/"):
            continue
        kandidaten = []
        for versie in item.get("právní-akt-znění", []):
            iri = versie.get("iri") or ""
            datum = iri.removeprefix(prefix)
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", datum) and datum != "0000-00-00" \
                    and date.fromisoformat(datum) <= peil:
                kandidaten.append((datum, IRI + iri.removeprefix("esel-esb:")))
        if kandidaten:
            return max(kandidaten)[1]
        break
    raise ValueError(f"e-Sbírka: geen geldende versie van {wet_id} op {peil}")


def _haal(url: str) -> bytes:
    with client(timeout=180.0) as c:
        r = c.get(url)
        r.raise_for_status()
        return r.content


def _haal_fragmenten(versie_iri: str) -> list[dict]:
    uit: list[dict] = []
    with client(timeout=180.0) as c:
        for offset in range(0, 100_000, PAGINA):
            r = c.get(SPARQL, params={
                "query": _QUERY % (versie_iri, PAGINA, offset),
                "format": "application/sparql-results+json",
            })
            r.raise_for_status()
            bindings = r.json()["results"]["bindings"]
            uit.extend(bindings)
            if len(bindings) < PAGINA:
                break
    return uit


def haal_op(wet_id: str, titel: str | None = None, *, peildatum: date | None = None) -> Geparseerd:
    versie_iri = kies_versie(_haal(ACT), wet_id, peildatum)
    versie = versie_iri.rsplit("/", 1)[-1]
    return parse(_haal_fragmenten(versie_iri), wet_id, titel=titel, versie=versie)

"""CZ: wettekst uit de open fragmentdata van e-Sbírka.

Dataset 002 bevat per wet de beschikbare versies; die wordt hooguit één keer per ronde opgehaald en bewaard als
`{wet_id: [versiedata]}`. Voor de nieuwste versie op de
peildatum bevragen we dezelfde open data via het SPARQL-eindpunt, in plaats van
de volledige dagdumps 001 (172 MB), 003 (1,2 GB) en 004 (510 MB) te downloaden.
De vraag volgt precies de keten uit de officiële documentatie:

    versie → označení fragmentu (003) → tekstfragment (004, `text-fragmentu`).

Eén vraag per 4.000 fragmenten voorkomt dat duizenden IRI's afzonderlijk moeten
worden opgehaald. Bladeren gaat op `pořadí-fragmentu…` (uniek binnen een versie) in
plaats van met OFFSET: Virtuoso weigert offset + limiet boven 10.000 (`SR353`).

Artikelen zijn `Paragraf` (§) en `Clanek` (Čl.); koppen (`Cast`, `Hlava`, `Dil`,
`Oddil`, `Pododdil`, `Nadpis`) vormen het `pad`. Alle tekstfragmenten onder een
artikel vormen de tekst, ook die zonder citatie (ongenummerde leden). `Nadpis_pod`
is het opschrift van het artikel; `Nadpis_nad` hoort bij het eerstvolgende artikel
of de eerstvolgende kop. De volgorde van `pořadí…` bepaalt ook de artikelvolgorde.

robots.txt staat de open data toe met Crawl-delay 1 (21-12-2026). De gedeelde
HTTP-client houdt die seconde al aan. Geen REST-sleutel of account nodig.
"""
from __future__ import annotations

import gzip
import html
import json
import logging
import re
from dataclasses import dataclass, field
import time
from datetime import date
from pathlib import Path

from ..config import settings
from . import Artikel, Geparseerd
from .http import client

ACT = "https://opendata.eselpoint.gov.cz/datove-sady-esbirka/002PravniAkt.json.gz"
SPARQL = "https://opendata.eselpoint.gov.cz/sparql"
IRI = "https://opendata.eselpoint.gov.cz/esel-esb/"
POJEM = "https://slovník.gov.cz/datový/sbírka/pojem/"
PORTAAL = "https://e-sbirka.gov.cz/sb/"  # www.e-sbirka.cz weigert de verbinding vanaf de server
AFGEKONDIGD = "0000-00-00"  # de tekst zoals afgekondigd: voor wetten die nooit geconsolideerd zijn
AFGEKONDIGD_NAAM = "vyhlášené znění"
VERSIES_UREN = 20  # zo lang geldt de opgehaalde versielijst: een ronde, niet de volgende nacht
PAGINA = 4000

_QUERY = """
PREFIX esb: <https://slovník.gov.cz/datový/sbírka/pojem/>
SELECT ?oznaceni ?citace ?poradi ?typ ?predka ?tekst WHERE {
  VALUES ?verze { <%s> }
  ?verze esb:má-fragment-znění ?oznaceni .
  ?oznaceni esb:obsahuje-fragment ?fragment ;
            esb:pořadí-fragmentu-znění-právního-aktu ?poradi .
  ?fragment esb:má-typ-fragmentu ?typ .
  OPTIONAL { ?oznaceni esb:citace-označení-fragmentu-znění-právního-aktu ?citace }
  OPTIONAL { ?fragment esb:text-fragmentu ?tekst }
  OPTIONAL { ?oznaceni esb:má-předka ?predka }
  FILTER(STR(?poradi) > "%s")
} ORDER BY ?poradi
LIMIT %d
"""
_KOPPEN = {"Cast", "Hlava", "Dil", "Oddil", "Pododdil", "Nadpis"}
_ARTIKELEN = {"Paragraf", "Clanek"}
_GEEN_TEKST = ("Virtual_", "Prefix", "Postfix", "PPC", "Nadpis")  # containers, kop van de wet, voetnoten, opschriften
_log = logging.getLogger(__name__)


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


def _voorouders(fragmenten: dict[str, Fragment], f: Fragment):
    ouder = fragmenten.get(f.ouder or "")
    while ouder is not None:
        yield ouder
        ouder = fragmenten.get(ouder.ouder or "")


def _pad(fragmenten: dict[str, Fragment], f: Fragment, boven: dict[str, list[str]]) -> str | None:
    delen = []
    for ouder in _voorouders(fragmenten, f):
        if ouder.typ in _KOPPEN:
            tekst = " › ".join([*boven.get(ouder.iri, []), _schoon(ouder.tekst) or ouder.citatie])
            if tekst:
                delen.append(tekst)
    return " › ".join(reversed(delen)) or None


def _nummer(f: Fragment) -> str | None:
    m = re.match(r"^(?:§|Čl\.)\s*(\S+)", f.citatie)
    return m.group(1) if m else None


def _onder(fragmenten: dict[str, Fragment], iri: str):
    """Alle fragmenten onder een artikel, in volgorde; een artikel daarbinnen (§ onder Čl.) staat op zichzelf."""
    for kind in fragmenten[iri].kinderen:
        k = fragmenten[kind]
        if k.typ in _ARTIKELEN:
            continue
        yield k
        yield from _onder(fragmenten, kind)


def _artikel(fragmenten: dict[str, Fragment], f: Fragment, nummer: str) -> Artikel:
    kop = r"^(?:§|Čl\.)\s*" + re.escape(_nummer(f) or "") + r"(?!\w)\s*"
    rest = re.sub(kop, "", _schoon(f.tekst)).strip()
    delen = [rest] if rest else []
    opschrift = []
    for k in _onder(fragmenten, f.iri):
        tekst = _schoon(k.tekst)
        if not tekst or tekst == k.citatie or re.fullmatch(r"(?:§|Čl\.)\s*\S+", tekst):
            continue
        if k.typ == "Nadpis_pod":
            opschrift.append(tekst)
        elif k.typ not in _KOPPEN and not k.typ.startswith(_GEEN_TEKST):
            delen.append(tekst)
    return Artikel(nummer=nummer, tekst="\n\n".join(delen) or "—", opschrift=" › ".join(opschrift) or None)


def parse(data: bytes | list[dict], wet_id: str, bron_url: str | None = None, titel: str | None = None,
          versie: str | None = None) -> Geparseerd:
    """Maak artikelen van SPARQL-resultaatbindings; geen netwerk."""
    if isinstance(data, bytes):
        data = json.loads(data)["results"]["bindings"]
    fragmenten = _fragmenten_uit(data)
    artikelen: list[Artikel] = []
    gezien: set[str] = set()
    boven: dict[str, list[str]] = {}  # kop → de `Nadpis_nad` die ervoor staat
    wachtend: list[str] = []
    soorten: set[str] = set()
    for f in sorted(fragmenten.values(), key=lambda f: (f.volgorde, f.iri)):
        if f.typ == "Nadpis_nad":
            if tekst := _schoon(f.tekst):
                wachtend.append(tekst)
            continue
        if f.typ in _KOPPEN:
            boven[f.iri], wachtend = wachtend, []
            continue
        if f.typ not in _ARTIKELEN or (nummer := _nummer(f)) is None:
            continue
        artikel_boven = next((o for o in _voorouders(fragmenten, f) if o.typ == "Clanek"), None)
        if f.typ == "Paragraf" and artikel_boven is not None and _nummer(artikel_boven):
            nummer = f"{_nummer(artikel_boven)}:{nummer}"  # oude wetten: §§ per artikel, anders botsen de nummers
        a = _artikel(fragmenten, f, nummer)
        if a.tekst == "—" and any(fragmenten[k].typ == "Paragraf" for k in f.kinderen):
            continue  # een Čl. dat alleen uit §§ bestaat
        a.opschrift = " › ".join([*wachtend, *([a.opschrift] if a.opschrift else [])]) or None
        a.pad = _pad(fragmenten, f, boven)
        wachtend = []
        if a.nummer not in gezien:
            gezien.add(a.nummer)
            soorten.add(f.typ)
            artikelen.append(a)
    if leeg := sum(a.tekst == "—" for a in artikelen):
        _log.warning("e-Sbírka %s: %d van %d artikelen zonder tekst", wet_id, leeg, len(artikelen))
    if versie is None:
        versie = wet_id
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=versie,
                      bron_url=bron_url or PORTAAL + wet_id.removeprefix("sb/"), artikelen=artikelen,
                      ruw=json.dumps(data, ensure_ascii=False).encode("utf-8"), ruw_extensie="json",
                      stijl="Art" if soorten == {"Clanek"} else "§")


def _json(data: bytes) -> dict:
    if data.startswith(b"\x1f\x8b"):
        data = gzip.decompress(data)
    return json.loads(data)


def _index(data: bytes) -> dict[str, list[str]]:
    """Dataset 002 teruggebracht tot `{wet_id: [versiedata]}`."""
    uit: dict[str, list[str]] = {}
    for item in _json(data).get("položky", []):
        _, gevonden, wet_id = (item.get("iri") or "").partition("esel-esb:eli/cz/")
        if not gevonden or not wet_id.startswith("sb/"):
            continue
        datums = ((v.get("iri") or "").rsplit("/", 1)[-1] for v in item.get("právní-akt-znění", []))
        uit[wet_id] = [d for d in datums if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d)]
    return uit


_gelezen: tuple[Path, float, dict[str, list[str]]] | None = None


def versie_bestand() -> Path:
    return settings.data_dir / "esbirka_versies.json"


def versies() -> dict[str, list[str]]:
    """De versielijst per wet. Via een bestand, omdat elke bron van `bijwerken` in een eigen proces draait."""
    global _gelezen
    pad = versie_bestand()
    if not pad.exists() or time.time() - pad.stat().st_mtime > VERSIES_UREN * 3600:
        uit = _index(_haal(ACT))
        if not uit:
            raise ValueError("e-Sbírka: lege versielijst")
        pad.parent.mkdir(parents=True, exist_ok=True)
        tijdelijk = pad.with_suffix(".tmp")
        tijdelijk.write_text(json.dumps(uit))
        tijdelijk.replace(pad)
    mtime = pad.stat().st_mtime
    if _gelezen is None or _gelezen[:2] != (pad, mtime):
        _gelezen = (pad, mtime, json.loads(pad.read_text()))
    return _gelezen[2]


def kies_datum(datums: list[str], peildatum: date | None = None, ingegaan: bool = False) -> str | None:
    """De nieuwste versiedatum die op de peildatum geldt. Is er alleen de afgekondigde tekst, dan die, mits de wet
    volgens de metadata al geldt (`ingegaan`); anders None."""
    peil = peildatum or date.today()
    geldig = [d for d in datums if d != AFGEKONDIGD and date.fromisoformat(d) <= peil]
    if geldig:
        return max(geldig)
    return AFGEKONDIGD if ingegaan and set(datums) == {AFGEKONDIGD} else None


def versienaam(datum: str) -> str:
    return AFGEKONDIGD_NAAM if datum == AFGEKONDIGD else datum


def bron_url(wet_id: str, datum: str) -> str:
    url = PORTAAL + wet_id.removeprefix("sb/")
    return url if datum == AFGEKONDIGD else f"{url}/{datum}"


def is_actueel(wet_id: str, datum: str, versie: str, url: str | None) -> bool:
    """Staat deze versie al opgeslagen? Het adres telt mee: rijen met het oude adres zijn van vóór de herstelde
    parser (#303) en worden nog één keer opgehaald."""
    return versie == versienaam(datum) and url == bron_url(wet_id, datum)


def _haal(url: str) -> bytes:
    with client(timeout=180.0) as c:
        r = c.get(url)
        r.raise_for_status()
        return r.content


def _haal_fragmenten(versie_iri: str) -> list[dict]:
    uit: list[dict] = []
    with client(timeout=180.0) as c:
        laatste = ""
        for _ in range(100):  # ruim boven de grootste wet; voorkomt eindeloos bladeren
            r = c.get(SPARQL, params={
                "query": _QUERY % (versie_iri, laatste, PAGINA),
                "format": "application/sparql-results+json",
            })
            r.raise_for_status()
            bindings = r.json()["results"]["bindings"]
            uit.extend(bindings)
            if len(bindings) < PAGINA:
                break
            laatste = bindings[-1]["poradi"]["value"]
    return uit


def haal_op(wet_id: str, titel: str | None = None, *, peildatum: date | None = None,
            ingegaan: bool = False) -> Geparseerd:
    peil = peildatum or date.today()
    datum = kies_datum(versies().get(wet_id, []), peil, ingegaan)
    if datum is None:
        raise ValueError(f"e-Sbírka: geen geldende versie van {wet_id} op {peil}")
    return parse(_haal_fragmenten(f"{IRI}eli/cz/{wet_id}/{datum}"), wet_id, titel=titel,
                 versie=versienaam(datum), bron_url=bron_url(wet_id, datum))

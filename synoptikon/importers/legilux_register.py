"""LU: de geldende wetten en codes uit de SPARQL-dienst van Legilux.

Alle consolidaties met `jolux:inForceStatus` = `application-status/applicable`
vormen samen de machineleesbare lijst van geldende teksten (SPARQL-endpoint
`https://data.legilux.public.lu/sparqlendpoint`, geverifieerd 18-12-2026). Een
`code/<naam>/<datum>` wordt teruggebracht tot `code/<naam>`; bij gewone wetten
(`.../consolide/<datum>`) valt het deel vanaf `consolide` weg.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from .http import client
from .legilux import SPARQL

_QUERY = """PREFIX jolux: <http://data.legilux.public.lu/resource/ontology/jolux#>
SELECT DISTINCT ?c WHERE {
  ?c a jolux:Consolidation ;
     jolux:inForceStatus <http://data.legilux.public.lu/resource/authority/application-status/applicable> ;
     jolux:typeDocument ?t .
}"""


_STAND = """PREFIX jolux: <http://data.legilux.public.lu/resource/ontology/jolux#>
SELECT ?c ?d ?t ?f WHERE {
  ?c a jolux:Consolidation ;
     jolux:inForceStatus <http://data.legilux.public.lu/resource/authority/application-status/applicable> ;
     jolux:typeDocument ?td ; jolux:dateApplicability ?d .
  OPTIONAL {
    ?c jolux:isRealizedBy ?e .
    ?e jolux:language <http://publications.europa.eu/resource/authority/language/FRA> ;
       jolux:title ?t ; jolux:isEmbodiedBy ?m .
    ?m jolux:format <http://publications.europa.eu/resource/authority/file-type/XML> ;
       jolux:isExemplifiedBy ?f .
  }
}"""


@dataclass(frozen=True)
class Stand:
    """De geldende consolidatie van één tekst; `bestand` is None als Legilux er alleen een pdf van heeft."""

    uri: str
    datum: str
    titel: str | None
    bestand: str | None


def _vraag(query: str) -> list[dict]:
    with client(timeout=180.0) as c:
        r = c.get(SPARQL, params={"query": query, "format": "json"},
                  headers={"Accept": "application/sparql-results+json"})
        r.raise_for_status()
        return r.json().get("results", {}).get("bindings", [])


@lru_cache(maxsize=1)
def stand() -> dict[str, Stand]:
    """Sleutel → geldende consolidatie met datum en XML-bestand, in één SPARQL-verzoek (25-12-2026: 1.180 teksten, 1.149
    met XML), één keer per proces. Zo kost een wet daarna nog maar één verzoek."""
    uit: dict[str, Stand] = {}
    for b in _vraag(_STAND):
        w = {k: x["value"] for k, x in b.items()}
        s = Stand(w["c"], w["d"][:10], w.get("t"), w.get("f"))
        sleutel = _sleutel(s.uri)
        oud = uit.get(sleutel)
        if oud is None or (s.datum, bool(s.bestand)) > (oud.datum, bool(oud.bestand)):
            uit[sleutel] = s
    return uit


def _sleutel(uri: str) -> str:
    if "/eli/etat/leg/" in uri:
        pad = uri.split("/eli/etat/leg/", 1)[1]
    else:
        pad = uri
    delen = [d for d in pad.strip("/").split("/") if d]
    if not delen:
        return pad
    if delen[0] == "code" and len(delen) >= 2:
        return f"code/{delen[1]}"
    if "consolide" in delen:
        delen = delen[:delen.index("consolide")]
    elif len(delen) > 1:
        delen = delen[:-1]
    return "/".join(delen)


def geldende_wetten(haal=None) -> set[str]:
    """De sleutels van alle geldende consolidaties; `haal() -> lijst uri's` is er voor tests."""
    if haal is None:
        uris = [b["c"]["value"] for b in _vraag(_QUERY)]
    else:
        uris = haal()
    return {_sleutel(u) for u in uris}

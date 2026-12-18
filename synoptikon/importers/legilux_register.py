"""LU: de geldende wetten en codes uit de SPARQL-dienst van Legilux.

Alle consolidaties met `jolux:inForceStatus` = `application-status/applicable`
vormen samen de machineleesbare lijst van geldende teksten (SPARQL-endpoint
`https://data.legilux.public.lu/sparqlendpoint`, geverifieerd 18-12-2026). Een
`code/<naam>/<datum>` wordt teruggebracht tot `code/<naam>`; bij gewone wetten
(`.../consolide/<datum>`) valt het deel vanaf `consolide` weg.
"""
from __future__ import annotations

from .http import client
from .legilux import SPARQL

_QUERY = """PREFIX jolux: <http://data.legilux.public.lu/resource/ontology/jolux#>
SELECT DISTINCT ?c WHERE {
  ?c a jolux:Consolidation ;
     jolux:inForceStatus <http://data.legilux.public.lu/resource/authority/application-status/applicable> ;
     jolux:typeDocument ?t .
}"""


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
        with client(timeout=180.0) as c:
            r = c.get(SPARQL, params={"query": _QUERY, "format": "json"},
                      headers={"Accept": "application/sparql-results+json"})
            r.raise_for_status()
            uris = [b["c"]["value"] for b in r.json().get("results", {}).get("bindings", [])]
    else:
        uris = haal()
    return {_sleutel(u) for u in uris}

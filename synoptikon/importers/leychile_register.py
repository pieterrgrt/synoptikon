"""CL: de lijst van geldende wetten uit de zoekdienst van LeyChile (Biblioteca del Congreso Nacional).

`GET https://nuevo.leychile.cl/servicios/buscarjson?cadena=&fc_tn={soort}&fc_de=false&itemsporpagina={n}&npagina={p}`
is de zoekdienst achter leychile.cl (de site zelf is een Angular-app die deze dienst aanroept). Het antwoord is een
lijst van drie elementen: de treffers (`IDNORMA`, `NORMA`, `FECHA_DEROGACION`, …), de zoekparameters met
`totalitems`, en de facetten. `fc_de=false` beperkt tot de normas vigentes; `fc_tn` kiest het soort norm. Id = het
`idNorma` als string, de vorm die `leychile.py` als `wet_id` gebruikt (bijv. `61438` voor Ley 19.496).

Geteld worden de soorten met kracht van wet: Ley, Código, Decreto con Fuerza de Ley en Decreto Ley. De
Constitucíon is in LeyChile een Decreto (100) en valt daarmee buiten deze filter; die staat wel in het eigen
register. robots.txt van leychile.cl bestaat niet (de server geeft de SPA terug; 18-12-2026). De voorwaarden van
LeyChile (`/leychile/api/condiciones-de-uso`) zetten de inhoud onder CC BY-NC-ND 4.0; de zoekdienst wordt beleefd
bevraagd (één verzoek per seconde via `http.client`).
"""
from __future__ import annotations

import re

from .afbakening import Selectie, afbaken
from .http import client

URL = "https://nuevo.leychile.cl/servicios/buscarjson"
SOORTEN = ("Ley", "Código", "Decreto con Fuerza de Ley", "Decreto Ley")
# Het Código Civil is artikel 2 van DFL 1 (2000) en staat als kernwet onder dat deel; anders kwam het er dubbel in.
ALS_DEEL = {"172986": "172986/2"}
# DFL 2 (1995), de vorige verzamelde tekst van het Código Civil: de bron noemt hem nog geldend, DFL 1 (2000) kwam ervoor in de plaats.
VERVANGEN = frozenset({"3551"})


def _pagina(soort: str, pagina: int, c, per_pagina: int) -> list:
    r = c.get(URL, params={
        "cadena": "",
        "fc_tn": soort,
        "fc_de": "false",
        "itemsporpagina": str(per_pagina),
        "npagina": str(pagina),
        "orden": "2",
        "tipovista": "2",
    })
    r.raise_for_status()
    return r.json()


def _wetten(haal, per_pagina: int, soorten: tuple[str, ...]) -> dict[str, tuple[str, int | None]]:
    """idNorma → (titel, jaar van afkondiging); `haal(soort, pagina) -> antwoord` is er voor tests."""
    uit: dict[str, tuple[str, int | None]] = {}
    for soort in soorten:
        pagina = 1
        while True:
            data = haal(soort, pagina) if haal is not None else None
            if data is None:
                with client() as c:
                    data = _pagina(soort, pagina, c, per_pagina)
            treffers = data[0] or []
            if not treffers:
                break
            for treffer in treffers:
                if treffer.get("FECHA_DEROGACION"):
                    continue
                norma = str(treffer.get("IDNORMA") or "")
                if norma and norma not in VERVANGEN:
                    uit[ALS_DEEL.get(norma, norma)] = _titel_en_jaar(treffer)
            totaal = int((data[1] or {}).get("totalitems") or 0)
            if len(treffers) < per_pagina or pagina * per_pagina >= totaal:
                break
            pagina += 1
    return uit


def _titel_en_jaar(treffer: dict) -> tuple[str, int | None]:
    jaar = re.search(r"\b(1[89]\d\d|20\d\d)\b", str(treffer.get("FECHA_PROMULGACION") or treffer.get("FECHA_PUBLICACION") or ""))
    return re.sub(r"<[^>]+>", " ", str(treffer.get("TITULO_NORMA") or "")), int(jaar[1]) if jaar else None


def geldende_wetten(haal=None, per_pagina: int = 500, soorten: tuple[str, ...] = SOORTEN) -> set[str]:
    """De idNorma's van alle geldende wetten, zonder afbakening; `haal(soort, pagina)` voor tests."""
    return set(_wetten(haal, per_pagina, soorten))


def afgebakend(haal=None, per_pagina: int = 500, soorten: tuple[str, ...] = SOORTEN) -> Selectie:
    """Wat meetelt voor meting en aanvullen: wat niet door de titelregels van `afbakening` valt (#372)."""
    return afbaken("CL", _wetten(haal, per_pagina, soorten))

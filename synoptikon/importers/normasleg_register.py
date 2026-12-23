"""BR: de lijst van geldende federale leis, leis complementares en decreto-leis uit de catalogus achter Normas.leg.br.

De zoekpagina van normas.leg.br (`/busca`) roept de SIGEN-catalogus van de Senaat aan:
`GET https://legis.senado.leg.br/sigen/api/catalogo/basico?anoInicial={a}&anoFinal={b}&pagina={p}&tamanhoPagina={n}`
(OpenAPI: `https://legis.senado.leg.br/sigen/v3/api-docs`; zonder authenticatie, gebruikt door de publieke site —
robots.txt van normas.leg.br staat alles toe; robots.txt van legis.senado.leg.br geeft een 403 van de WAF, de API
zelf is open. De metadata op normas.leg.br vermeldt CC BY 4.0). De eigen `/api/v3` van normas.leg.br heeft alleen
metadata per URN en een sitemap, geen lijst; daarom deze catalogus.

Elk treffer heeft `content.urn` (de LexML-URN, de `wet_id` van `normasleg.py`), `content.status` (leeg bij een
geldende norm; `Revogada` bij een intrekking) en `content.urnRevogacao`. We nemen alleen URN's van het federale
niveau met soort `lei`, `lei.complementar` of `decreto.lei`, zonder intrekking. De API geeft hoogstens 10.000
treffers per zoekopdracht (Elasticsearch-limiet), dus we splitsen het jaarbereik tot elk stuk onder die grens
blijft en halen daarna alle pagina's op (`tamanhoPagina` tot 1000). `pagina` is nulgebaseerd.
"""
from __future__ import annotations

from datetime import date

from .afbakening import Selectie, afbaken
from .http import client

URL = "https://legis.senado.leg.br/sigen/api/catalogo/basico"
SOORTEN = {"lei", "lei.complementar", "decreto.lei"}
PLAFOND = 10_000


def _verwerk(treffers: list[dict], uit: dict[str, tuple[str, int | None]]) -> None:
    """URN → (ementa, jaar)."""
    for hit in treffers:
        c = hit.get("content") or {}
        urn = c.get("urn") or hit.get("id") or ""
        delen = urn.split(":")
        if len(delen) < 5 or delen[:4] != ["urn", "lex", "br", "federal"] or delen[4] not in SOORTEN:
            continue
        if c.get("urnRevogacao"):
            continue
        if any("Revog" in str(s.get("nomeSituacao") or "") or "Revog" in str(s.get("tipoDeclaracao") or "")
               for s in (c.get("status") or [])):
            continue
        jaar = delen[5][:4] if len(delen) > 5 else ""
        uit[urn] = (c.get("ementa") or "", int(jaar) if jaar.isdigit() else None)


def _bereik(haal, begin: int, eind: int, per_pagina: int, uit: dict) -> None:
    eerste = haal(begin, eind, 0)
    totaal = int(eerste.get("totalHits") or 0)
    if totaal >= PLAFOND and eind > begin:
        midden = (begin + eind) // 2
        _bereik(haal, begin, midden, per_pagina, uit)
        _bereik(haal, midden + 1, eind, per_pagina, uit)
        return
    treffers = eerste.get("searchHits") or []
    _verwerk(treffers, uit)
    pagina = 1
    while pagina * per_pagina < totaal and treffers:
        data = haal(begin, eind, pagina)
        treffers = data.get("searchHits") or []
        _verwerk(treffers, uit)
        pagina += 1


def _wetten(haal, per_pagina: int, van_jaar: int, tot_jaar: int | None) -> dict[str, tuple[str, int | None]]:
    """De LexML-URN's van de geldende federale leis, leis complementares en decreto-leis; `haal(a, b, pagina)` voor tests."""
    uit: dict[str, tuple[str, int | None]] = {}
    tot = tot_jaar or date.today().year
    if haal is not None:
        _bereik(haal, van_jaar, tot, per_pagina, uit)
        return uit
    with client(timeout=120.0) as c:
        def haal_echt(begin: int, eind: int, pagina: int) -> dict:
            r = c.get(URL, params={
                "anoInicial": str(begin),
                "anoFinal": str(eind),
                "pagina": str(pagina),
                "tamanhoPagina": str(per_pagina),
            })
            r.raise_for_status()
            return r.json()
        _bereik(haal_echt, van_jaar, tot, per_pagina, uit)
    return uit


def geldende_wetten(haal=None, per_pagina: int = 1000, van_jaar: int = 1821, tot_jaar: int | None = None) -> set[str]:
    """Alle geldende URN's, zonder afbakening; `haal(a, b, pagina)` voor tests."""
    return set(_wetten(haal, per_pagina, van_jaar, tot_jaar))


def afgebakend(haal=None, per_pagina: int = 1000, van_jaar: int = 1821, tot_jaar: int | None = None) -> Selectie:
    """Wat meetelt voor meting en aanvullen: wat niet door de titelregels van `afbakening` valt (#370)."""
    return afbaken("BR", _wetten(haal, per_pagina, van_jaar, tot_jaar))

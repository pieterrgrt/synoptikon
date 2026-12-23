"""IT: de lijst van geldende leggi, decreti legislativi en Codici uit de open data van Normattiva.

De open-data-API (`dati.normattiva.it`, `api.normattiva.it/.../bff-opendata/v1`) heeft twee bronnen:

* `POST .../api/v1/ricerca/avanzata` met `denominazioneAtto` `LEGGE` of `DECRETO LEGISLATIVO`,
  `vigenza` = vandaag, `orderType` `vecchio` en pagina's van 1.000 geeft `listaAtti` en
  `numeroAttiTrovati`; per atto `denominazioneAtto`, `giornoProvvedimento`, `meseProvvedimento`,
  `annoProvvedimento` en `numeroProvvedimento`.
* `GET .../api/v1/collections/download/collection-preconfezionata?nome=Codici&formato=URI&formatoRichiesta=V`
  geeft een zip met per codice een map en een `.txt` met de ELI-URL
  (`https://www.normattiva.it/eli/stato/REGIO_DECRETO/1942/03/16/262/CONSOLIDATED/…`). Daarin staan ook
  de Codici die geen legge of decreto legislativo zijn (Codice civile, Codice della navigazione, …).

De URN wordt opgebouwd zoals de importer hem opslaat:
`urn:nir:stato:<soort>:<jaar>-<maand>-<dag>;<nummer>`, met de soort in punten
(`legge`, `decreto.legislativo`, `regio.decreto`, `decreto.del.presidente.della.repubblica`).

robots.txt van www.normattiva.it staat `/` toe behalve `/ricerca/` en `/mfr/ricerca/` (nagekeken
17-12-2026); api.normattiva.it geeft op `/robots.txt` geen antwoord (verbinding verbroken). De voorwaarden
van dati.normattiva.it (nagekeken 17-12-2026): vanaf 1-1-2026 CC BY 4.0 voor alle atti, en de open-data-API
is de officiële weg voor hergebruik. Eén verzoek per seconde.
"""
from __future__ import annotations

import io
import re
import time
import zipfile
from datetime import date

from .afbakening import Selectie, afbaken
from .http import client

API = "https://api.normattiva.it/t/normattiva.api/bff-opendata/v1"
ZOEK = f"{API}/api/v1/ricerca/avanzata"
COLLECTIE = f"{API}/api/v1/collections/download/collection-preconfezionata"
SOORTEN = ("LEGGE", "DECRETO LEGISLATIVO")
_ELI = re.compile(r"/eli/stato/([A-Z_]+)/(\d{4})/(\d{2})/(\d{2})/(\d+)(?:/|$)")


def _soort(naam: str) -> str:
    """"DECRETO LEGISLATIVO" / "DECRETO_LEGISLATIVO" → "decreto.legislativo"."""
    return re.sub(r"[\s_]+", ".", naam.strip().lower())


def _urn(soort: str, jaar: int, maand: int, dag: int, nummer: str) -> str:
    nr = str(int(nummer)) if str(nummer).isdigit() else str(nummer).strip()
    return f"urn:nir:stato:{_soort(soort)}:{jaar:04d}-{maand:02d}-{dag:02d};{nr}"


def _urn_uit_rij(rij: dict) -> str | None:
    onderdelen = [rij.get("annoProvvedimento"), rij.get("meseProvvedimento"),
                  rij.get("giornoProvvedimento"), rij.get("numeroProvvedimento")]
    soort = (rij.get("denominazioneAtto") or "").strip()
    if not soort or not all(onderdelen):
        return None
    try:
        jaar, maand, dag = (int(x) for x in onderdelen[:3])
    except (TypeError, ValueError):
        return None
    return _urn(soort, jaar, maand, dag, str(onderdelen[3]))


def _titel(rij: dict) -> str:
    """"[Colla quale sono …  (061U0006)  ]" → "Colla quale sono …"."""
    t = (rij.get("titoloAtto") or "").strip().removeprefix("[").removesuffix("]")
    return re.sub(r"\s*\(\w{7,}\)\s*$", "", t.strip()).lstrip("( ").strip()


def _zoek_alle(denominatie: str, haal, peil: date, per_pagina: int) -> dict[str, tuple[str, int]]:
    """URN → (titel, jaar)."""
    uit: dict[str, tuple[str, int]] = {}
    pagina = 1
    while True:
        if haal is not None:
            data = haal(denominatie, pagina)
        else:
            if pagina > 1:
                time.sleep(1)
            with client() as c:
                r = c.post(ZOEK, json={
                    "denominazioneAtto": denominatie,
                    "vigenza": peil.isoformat(),
                    "orderType": "vecchio",
                    "paginazione": {"paginaCorrente": pagina, "numeroElementiPerPagina": per_pagina},
                    "limitaAnniVigenza": False,
                })
                r.raise_for_status()
                data = r.json()
        rijen = data.get("listaAtti") or []
        for rij in rijen:
            urn = _urn_uit_rij(rij)
            if urn:
                uit[urn] = (_titel(rij), int(rij["annoProvvedimento"]))
        totaal = int(data.get("numeroAttiTrovati") or 0)
        if not rijen or pagina * per_pagina >= totaal:
            break
        pagina += 1
    return uit


def _wetten(haal, peildatum: date | None, per_pagina: int) -> dict[str, tuple[str, int]]:
    peil = peildatum or date.today()
    uit: dict[str, tuple[str, int]] = {}
    for denominatie in SOORTEN:
        uit.update(_zoek_alle(denominatie, haal, peil, per_pagina))
    return uit


def geldende_wetten(haal=None, peildatum: date | None = None, per_pagina: int = 1000) -> set[str]:
    """De URN's van alle geldende leggi en decreti legislativi; `haal(denominatie, pagina) -> dict` is voor tests."""
    return set(_wetten(haal, peildatum, per_pagina))


def geldende_codici(data: bytes | None = None) -> set[str]:
    """De URN's van de geldende Codici uit de collectie-zip (`formato=URI`, `formatoRichiesta=V`)."""
    if data is None:
        with client(timeout=120.0) as c:
            r = c.get(COLLECTIE, params={"nome": "Codici", "formato": "URI", "formatoRichiesta": "V"})
            r.raise_for_status()
            data = r.content
    uit: set[str] = set()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for naam in z.namelist():
            if not naam.endswith(".txt"):
                continue
            m = _ELI.search(z.read(naam).decode("utf-8", "replace"))
            if m:
                soort, jaar, maand, dag, nummer = m.groups()
                uit.add(_urn(soort, int(jaar), int(maand), int(dag), nummer))
    return uit


def afgebakend(haal=None, codici: bytes | None = None, peildatum: date | None = None,
               per_pagina: int = 1000) -> Selectie:
    """Wat meetelt voor meting en aanvullen: de Codici, plus de leggi en decreti legislativi die niet door de
    titelregels van `afbakening` vallen (#369)."""
    wetboeken = geldende_codici(codici)
    wetten = _wetten(haal, peildatum, per_pagina)
    uit = afbaken("IT", {u: w for u, w in wetten.items() if u not in wetboeken})
    uit.binnen |= wetboeken
    return uit

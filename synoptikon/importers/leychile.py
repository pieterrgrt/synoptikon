"""CL: Ley Chile van de Biblioteca del Congreso Nacional (BCN), geconsolideerde wetten als XML.

`https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma={id}` geeft de geldende tekst van één norm in het
uitwisselingsschema van de BCN (EsquemaIntercambioNorma-v1-0, open data; geen robots.txt). id = het idNorma:
1974 Código de Comercio, 1984 Código Penal, 22740 Código de Procedimiento Civil, 61438 Ley 19.496 (consument),
242302 Constitución. Het Código Civil is artikel 2 van DFL 1 (2000), idNorma 172986: `haal_op("172986/2")` houdt
alleen de deelboom onder dat artikel.

Opbouw: geneste <EstructuraFuncional tipoParte="Libro|Título|Párrafo|Enumeración|Capítulo|Artículo|…">, elk met
<Texto> en <Metadatos> (<NombreParte>: het artikelnummer, "1184 (DEL ART. 2)" of "58 BIS"; <TituloParte>: de kop
als die er is). De tekst is in vaste regelbreedte gezet: een alinea begint met vijf spaties, andere regels lopen
door; wijzigingsnoten staan in een rechterkolom ("L. 19.585", "Art. 1º, Nº 91") en vallen weg. De norm zelf
draagt fechaVersion "2222-02-02" (geldend); `versie` is daarom de jongste fechaVersion van de onderdelen.

Twee wegen naar dezelfde XML. De oude dienst hierboven (zonder sleutel) geeft voor de meeste wetten 401 of 429. De
nieuwe API (`/leychile/api/v1/servicio/7/`) staat alleen aan met `SYNOPTIKON_LEYCHILE_API=aan` en een sleutel in
`LEYCHILE_API_KEY`: de voorwaarden (versie 1.1) verbieden zonder toestemming van de BCN het opbouwen van een
vergelijkbare databank en opslag buiten het opgegeven doel, dus dat aanzetten is een keuze van de beheerder (#372).
Hoogstens 500 verzoeken per 24 uur, gerekend vanaf het eerste; de teller staat in `<datamap>/leychile_quotum.json`.

Bijlagen (tabellen, formulieren) zitten er als base64-pdf in (<DataCodificada>, bij het Código de Procedimiento
Civil 55 MB); die laten we uit het bewaarde ruwe bestand weg.
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import time
import xml.etree.ElementTree as ET
from datetime import date

import httpx

from ..config import settings
from . import Artikel, BronVol, Geparseerd
from .http import client

URL = "https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma={id}"
API = "https://www.bcn.cl/leychile/api/v1/servicio/7/"
QUOTUM, VENSTER = 500, 24 * 3600
WEB = "https://www.bcn.cl/leychile/navegar?idNorma={id}"
NS = "{http://www.leychile.cl/esquemas}"
_KOPPEN = {"Libro", "Título", "Párrafo", "Enumeración", "Capítulo", "Otros"}
_BIJLAGE = re.compile(rb"(<(?:\w+:)?DataCodificada\b[^>]*>)[^<]*")
_NOOT = re.compile(r"\S\s{4,}\S.*$")  # tekst, dan een gat van vier of meer spaties, dan een randnoot


def _regels(tekst: str) -> list[str]:
    """Vaste regelbreedte → alinea's: randnoten weg, doorlopende regels aan elkaar."""
    alineas: list[str] = []
    for regel in tekst.replace("\xa0", " ").split("\n"):
        if not regel.strip():
            continue
        if len(regel) - len(regel.lstrip()) >= 20:  # alleen een randnoot op deze regel
            continue
        m = _NOOT.search(regel)
        if m:
            regel = regel[: m.start() + 1]
        if regel.startswith("   ") or not alineas:
            alineas.append(regel.strip())
        else:
            alineas[-1] += " " + regel.strip()
    return [re.sub(r"\s+", " ", a) for a in alineas]


def _nummer(naam: str) -> str:
    """ "1184 (DEL ART. 2)" → "1184"; "58 BIS" → "58 bis"."""
    return re.sub(r"\s*-\s*", "-", re.sub(r"\s*\(DEL ART\.?.*\)$", "", naam.strip())).lower()


def _kop(e: ET.Element) -> str:
    t = e.find(f"{NS}Metadatos/{NS}TituloParte")
    if t is not None and t.get("presente") == "si" and (t.text or "").strip():
        kop = re.sub(r"\s+", " ", t.text).strip()
    else:
        kop = " ".join(_regels(e.findtext(f"{NS}Texto") or ""))
    for w in ("TITULO", "TÍTULO", "LIBRO", "CAPITULO", "CAPÍTULO", "PARRAFO", "PÁRRAFO"):  # "T I T U L O I"
        kop = re.sub(r"\b" + " ".join(w) + r"\b", w, kop)
    # "LIBRO PRIMERO DE LAS PERSONAS" → "LIBRO PRIMERO · DE LAS PERSONAS", zoals de andere importers
    return re.sub(r"^((?:LIBRO|T[IÍ]TULO|CAP[IÍ]TULO|P[AÁ]RRAFO)\s+\S+)\s+", r"\1 · ", kop, flags=re.I)


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    root = ET.fromstring(data)
    norma, _, deel = wet_id.partition("/")
    artikelen: list[Artikel] = []
    datums: list[str] = []

    def kinderen(e: ET.Element) -> list[ET.Element]:
        return e.findall(f"{NS}EstructurasFuncionales/{NS}EstructuraFuncional")

    def loop(e: ET.Element, pad: list[str]) -> None:
        for k in kinderen(e):
            soort = k.get("tipoParte")
            if (k.get("fechaVersion") or "") < "2222":
                datums.append(k.get("fechaVersion") or "")
            if soort == "Artículo":
                nummer = _nummer(k.findtext(f"{NS}Metadatos/{NS}NombreParte") or "")
                if nummer:
                    if k.get("transitorio") == "transitorio" and "transitorio" not in nummer:
                        nummer += " transitorio"
                    alineas = _regels(k.findtext(f"{NS}Texto") or "")
                    if alineas:  # "Art. 1184. La mitad …": het nummer staat al apart
                        alineas[0] = re.sub(r"^(?:Artículo|Art\.)\s*[\dº°]+\s*(?:bis|ter|quáter)?[º°]?\s*[.\-–]*\s*", "", alineas[0], flags=re.I)
                    tekst = "\n\n".join(a for a in alineas if a) or ("(derogado)" if k.get("derogado") == "derogado" else "")
                    artikelen.append(Artikel(nummer=nummer, tekst=tekst, pad=" › ".join(p for p in pad if p) or None))
                loop(k, pad)  # het Código Civil hangt onder artikel 2 van DFL 1
            elif soort in _KOPPEN:
                loop(k, [*pad, _kop(k)])
            else:  # "Doble Articulado": een wet in een artikel
                loop(k, pad)

    start: ET.Element | None = root
    if deel:  # alleen de deelboom onder dat artikel, zonder het artikel zelf
        start = next((k for k in kinderen(root) if k.get("tipoParte") == "Artículo"
                      and _nummer(k.findtext(f"{NS}Metadatos/{NS}NombreParte") or "") == deel), None)
    if start is not None:
        loop(start, [])
    if titel is None:
        titel = (root.findtext(f"{NS}Metadatos/{NS}NombresUsoComun/{NS}NombreUsoComun")
                 or root.findtext(f"{NS}Metadatos/{NS}TituloNorma") or wet_id).strip()
    versie = max(datums) if datums else date.today().isoformat()
    return Geparseerd(wet_id=wet_id, titel=titel, versie=versie, bron_url=bron_url or WEB.format(id=norma), artikelen=artikelen,
                      ruw=_BIJLAGE.sub(rb"\1", data), ruw_extensie="xml")


class ApiFout(RuntimeError):
    """Fout van de nieuwe API. De melding bevat nooit de URL: daar staat de sleutel in."""


class DaglimietBereikt(ApiFout, BronVol):
    """Vandaag geen verzoeken meer; de andere wetten komen een volgende nacht."""


class BronWeigert(ApiFout, httpx.TransportError):
    """Geen verbinding, een geweigerde sleutel of een storing: dit ligt aan de bron, niet aan de wet."""


def _sleutel() -> str | None:
    if os.environ.get("SYNOPTIKON_LEYCHILE_API") != "aan":
        return None
    sleutel = os.environ.get("LEYCHILE_API_KEY")
    if not sleutel:
        raise ApiFout("SYNOPTIKON_LEYCHILE_API=aan, maar LEYCHILE_API_KEY is leeg")
    return sleutel


def _tel(vol: bool = False) -> None:
    """Eén verzoek van het quotum afschrijven (of met `vol` het venster opmaken, na een 429)."""
    pad = settings.data_dir / "leychile_quotum.json"
    pad.parent.mkdir(parents=True, exist_ok=True)
    with open(pad, "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        try:
            stand = json.loads(f.read())
        except ValueError:
            stand = {}
        nu = time.time()
        if nu - stand.get("start", 0) >= VENSTER:
            stand = {"start": nu, "n": 0}
        if not vol and stand["n"] >= QUOTUM:
            raise DaglimietBereikt(f"LeyChile: daglimiet van {QUOTUM} verzoeken bereikt; "
                          f"weer over {int((stand['start'] + VENSTER - nu) // 3600) + 1} uur")
        stand["n"] = QUOTUM if vol else stand["n"] + 1
        f.seek(0)
        f.truncate()
        json.dump(stand, f)


class _Teller(httpx.BaseTransport):
    """Onder de beleefde transport, zodat ook elke nieuwe poging meetelt."""

    def __init__(self, onder: httpx.BaseTransport) -> None:
        self.onder = onder

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        _tel()
        r = self.onder.handle_request(request)
        if r.status_code == 429:  # de server telt ook verzoeken van buiten dit proces
            _tel(vol=True)
            r.close()
            raise DaglimietBereikt("LeyChile: HTTP 429 (limiet van de server); 24 uur geen verzoeken meer")  # niet opnieuw proberen
        return r

    def close(self) -> None:
        self.onder.close()


def _api(norma: str, sleutel: str, transport: httpx.BaseTransport | None = None) -> bytes:
    # Niet doorverwijzen: de sleutel mag niet naar een andere host.
    with client(timeout=180.0, follow_redirects=False, transport=_Teller(transport or httpx.HTTPTransport())) as c:
        try:
            r = c.get(API, params={"idNorma": norma, "secret": sleutel})
        except httpx.HTTPError as e:
            raise BronWeigert(f"LeyChile {norma}: {type(e).__name__}") from None
    if r.status_code in (401, 403) or r.status_code >= 500:
        raise BronWeigert(f"LeyChile {norma}: HTTP {r.status_code}")
    if r.status_code != 200:
        raise ApiFout(f"LeyChile {norma}: HTTP {r.status_code}")
    return r.content


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    norma = wet_id.partition("/")[0]
    sleutel = _sleutel()
    if sleutel:
        data = _api(norma, sleutel)
    else:
        with client(timeout=180.0) as c:
            r = c.get(URL.format(id=norma))
            r.raise_for_status()
        data = r.content
    return parse(data, wet_id, WEB.format(id=norma), titel)

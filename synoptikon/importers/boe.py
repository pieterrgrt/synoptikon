"""ES: Agencia Estatal BOE, open-data-API voor geconsolideerde wetgeving.

https://www.boe.es/datosabiertos/api/legislacion-consolidada/id/{id}/texto
geeft de hele tekst als XML: een reeks <bloque>-elementen, elk met één of
meer <version>s. De laatste die al van kracht is (`fecha_vigencia`) is de
geldende: het BOE zet ook versies klaar die pas later ingaan. Een blok van het type
`encabezado` is een kop (Libro, Título, Capítulo, Sección); een blok van het
type `precepto` is een artikel. Het pad van een artikel is de stapel koppen
erboven. Noten (`nota_pie`) en wijzigingsverwijzingen (`refPost`) horen niet
bij de tekst.

Oudere en wijzigingswetten tellen soms in woorden ("Artículo primero", "Artículo único"). Die vorm telt alleen
als de wet geen enkel artikel met een cijfer heeft. Zonder meegegeven titel komt de titel uit `/metadatos`.
Ook de regionale wetgeving (Catalonië, Aragón, Navarra, Baskenland, Galicië,
Balearen) staat in dezelfde API, met eigen id's (`BOA-d-2011-90007`,
`BOIB-i-1990-90001`) naast `BOE-A-…`; de vormen zijn gelijk. Twee bijzonderheden
komen daar voor: artikelnummers met een streepje (`Artículo 621-1`), en de
`Ley 1.`-artikelen van de Navarraanse Compilación. Enkele `encabezado`-blokken in
de Catalaanse boeken zijn de `ARTÍCULO 1.`-artikelen van de wet die het boek
goedkeurt; die horen geen kop van het wetboek te worden. Staan ze wel als artikel
in de tekst (Llibre primer, `Artículo 1.` tot `8.` naast `111-1`), dan vervallen ze.

robots.txt van www.boe.es: de open-data-API en `/buscar/act.php?id=…` zijn niet
uitgesloten (nagekeken 17-12-2026); de voorwaarden van hergebruik staan in
`services/gegevensbronnen.py`.

Bekende id's: BOE-A-1889-4763 (Código Civil), BOE-A-1885-6627 (Código de
Comercio), BOE-A-2007-20555 (TRLGDCU), BOE-A-2000-323 (LEC). De forale wetten
staan in `importers/register_es.py`.
"""
from __future__ import annotations

import re
import unicodedata
import xml.etree.ElementTree as ET
from datetime import date

from . import Artikel, Geparseerd
from .http import client

URL = "https://www.boe.es/datosabiertos/api/legislacion-consolidada/id/{id}/texto"
METADATA = "https://www.boe.es/datosabiertos/api/legislacion-consolidada/id/{id}/metadatos"
WEB = "https://www.boe.es/buscar/act.php?id={id}"

# Kopniveaus naar klasse van de eerste <p>; lager getal = hoger niveau.
_NIVEAU = {"libro": 1, "titulo": 2, "capitulo": 3, "seccion": 4, "subseccion": 5}
# "Artículo 1902.", "Artículo 94 bis.", in oudere teksten "Artículo 1º." of "Art. 50."; regionaal "Artículo 621-1."
# (Catalonië) en "Ley 1." (Navarra; niet "Ley 5/2015").
_ART = re.compile(r"^(?:Art(?:[íi]culo|\.)|Ley(?=\s+\d+(?![/\d])))\s*(\d+(?:-\d+)?)(?:º|°|o(?=\.))?(?:\s+(bis|ter|quater|quinquies|sexies|septies|octies|nonies|novies|decies)\b)?\.?\s*(.*)$", re.I)
# "Artículo primero", "Artículo vigésimo primero", "Artículo uno", "Artículo único" (zonder accenten en spaties); de rest
# van de regel (`_woordkop`) is het opschrift, met of zonder punt ervoor: "Artículo primero Finalidad."
_ART_WOORD = re.compile(r"^Art[íi]culo\s+(\D.*?)\s*$", re.I)
_NA_NUMMER = ("bis", "ter", "quater", "quinquies", "sexies", "septies", "octies", "nonies", "novies", "decies")


def _woorden() -> dict[str, str]:
    """Rang- en hoofdtelwoorden tot en met 399, zonder accenten en spaties."""
    een = "primero segundo tercero cuarto quinto sexto septimo octavo noveno".split()
    uno = "uno dos tres cuatro cinco seis siete ocho nueve".split()
    rang = {w: i for i, w in enumerate(een, 1)}
    tientallen = "decimo vigesimo trigesimo cuadragesimo quincuagesimo sexagesimo septuagesimo octogesimo nonagesimo".split()
    for tiental, woord in enumerate(tientallen, 1):
        rang[woord] = tiental * 10
        rang.update({woord + w: tiental * 10 + i for i, w in enumerate(een, 1)})
        rang[woord[:-1] + "octavo"] = tiental * 10 + 8  # samengetrokken: "decimoctavo"
        rang.update({woord + "primer": tiental * 10 + 1, woord + "tercer": tiental * 10 + 3})
    rang.update({"undecimo": 11, "duodecimo": 12, "primer": 1, "tercer": 3})
    kaal = uno + ("diez once doce trece catorce quince dieciseis diecisiete dieciocho diecinueve veinte veintiuno veintidos "
                  "veintitres veinticuatro veinticinco veintiseis veintisiete veintiocho veintinueve").split()
    hoofd = {w: i for i, w in enumerate(kaal, 1)}
    for tiental, woord in enumerate("treinta cuarenta cincuenta sesenta setenta ochenta noventa".split(), 3):
        hoofd[woord] = tiental * 10
        for i, w in enumerate(uno, 1):  # de bron laat de "y" soms weg: "cuarenta siete"
            hoofd[f"{woord}y{w}"] = hoofd[woord + w] = tiental * 10 + i
    uit = {}
    for getallen, honderdtallen in ((rang, ("centesimo", "ducentesimo", "tricentesimo")),
                                    (hoofd, ("ciento", "doscientos", "trescientos"))):
        uit.update(getallen)
        for honderdtal, woord in enumerate(honderdtallen, 1):
            uit[woord] = honderdtal * 100
            uit.update({woord + w: honderdtal * 100 + n for w, n in getallen.items()})
    uit["cien"] = 100
    return {"unico": "único", **{w: str(n) for w, n in uit.items()}}


_WOORDEN = _woorden()
_TELWOORDBEGIN = ("decim", "vigesim", "trigesim", "cuadragesim", "quincuagesim", "sexagesim", "septuagesim", "octogesim",
                  "nonagesim", "centesim", "ducentesim", "tricentesim", "dieci", "veinti", "treinta", "cuarenta",
                  "cincuenta", "sesenta", "setenta", "ochenta", "noventa", "ciento")
# Twee boeken van het Codi civil de Catalunya hebben in de bron geen boekkop; zonder die kop vallen hun titels in de
# systematiek samen met die van de andere boeken.
_BOEKKOP = {"BOE-A-2006-11130": "LIBRO QUINTO Derechos reales", "BOE-A-2017-2466": "LIBRO SEXTO Obligaciones y contratos"}
_OVERSLAAN = {"nota_pie", "nota_pie_2", "refPost", "firma_rey", "firma_ministro"}


def _tekst(el: ET.Element) -> str:
    return re.sub(r"\s+", " ", "".join(el.itertext())).strip()


def _kop(versie: ET.Element) -> tuple[int, str] | None:
    ps = list(versie.iter("p"))
    if not ps:
        return None
    klasse = (ps[0].get("class") or "").split("_")[0]
    niveau = _NIVEAU.get(klasse)
    if niveau is None:
        return None
    delen = [_tekst(p) for p in ps if (p.get("class") or "").split("_")[0] == klasse]
    delen = [d for d in delen if d]
    if not delen or re.match(r"^(?:art[íi]culo|disposici[oó]n)\b", delen[0], re.I):
        return None  # het goedkeuringsartikel staat soms in een encabezado-blok; dat is geen kop
    return niveau, " ".join(delen)


def _kaal(t: str) -> str:
    return unicodedata.normalize("NFD", t.lower()).encode("ascii", "ignore").decode()


def _woordkop(rest: str, t: str) -> tuple[str, str | None] | None:
    """(nummer, opschrift) uit het deel na "Artículo " als het nummer in woorden staat; None als het geen telwoord is."""
    kop, punt, staart = rest.partition(".")
    woorden = kop.split()
    # Langste voorvoegsel dat een telwoord is: "treinta y tres a)" en "primero Finalidad" (opschrift zonder punt ervoor).
    for n in range(len(woorden), 0, -1):
        nummer = _WOORDEN.get(_kaal("".join(woorden[:n])))
        if nummer is not None:
            break
    else:
        # "adicional", "final" en dergelijke horen niet bij de telling. Begint de kop wel met een telwoord, dan
        # liever de hele wet laten mislukken dan haar zonder dat artikel opslaan.
        eerste = _kaal(woorden[0]) if woorden else ""
        if eerste in _WOORDEN or eerste.startswith(_TELWOORDBEGIN):
            raise ValueError(f"artikelnummer in woorden niet te lezen: {t[:80]}")
        return None
    rest_woorden = woorden[n:]
    if rest_woorden and _kaal(rest_woorden[0]) in _NA_NUMMER:  # "dieciocho quáter"
        nummer += f" {_kaal(rest_woorden.pop(0))}"
    if rest_woorden and re.fullmatch(r"[a-z]\)", rest_woorden[0], re.I):  # "treinta y tres a)"
        nummer += f" {rest_woorden.pop(0)[0].lower()}"
    if rest_woorden:  # "sesenta y pico": een telwoord dat we niet kennen, geen opschrift
        volgende = _kaal(rest_woorden[0])
        if volgende == "y" or volgende in _WOORDEN or volgende.startswith(_TELWOORDBEGIN):
            raise ValueError(f"artikelnummer in woorden niet te lezen: {t[:80]}")
    opschrift = " ".join([*rest_woorden, staart.strip()] if punt else rest_woorden).strip(" .")
    return nummer, opschrift or None


def _kopregel(t: str, woorden: bool) -> tuple[str, str | None] | None:
    """(nummer, opschrift) uit de kopregel van een artikel."""
    if woorden:
        m = _ART_WOORD.match(t)
        return _woordkop(m.group(1), t) if m else None
    m = _ART.match(t)
    if not m:
        return None
    nummer = m.group(1)
    if m.group(2):
        nummer += f" {m.group(2).lower()}"
    return nummer, (m.group(3) or "").strip(" .") or None


def _geldend(blok: ET.Element, peildatum: str) -> ET.Element | None:
    """De laatste versie (volgorde van de bron) die op de peildatum van kracht is; None als het blok nog niet geldt."""
    return next((v for v in reversed(blok.findall("version")) if (v.get("fecha_vigencia") or "") <= peildatum), None)


def _zonder_goedkeuringswet(artikelen: list[Artikel]) -> list[Artikel]:
    """Nummert een wetboek per boek (`111-1`), dan zijn kale nummers buiten elke kop artikelen van de goedkeuringswet."""
    if 2 * sum("-" in a.nummer for a in artikelen) <= len(artikelen):
        return artikelen
    return [a for a in artikelen if "-" in a.nummer or a.pad]


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None,
          peildatum: date | None = None) -> Geparseerd:
    peil = f"{peildatum or date.today():%Y%m%d}"
    root = ET.fromstring(data)
    stapel: list[tuple[int, str]] = [(1, _BOEKKOP[wet_id])] if wet_id in _BOEKKOP else []
    artikelen: list[Artikel] = []
    laatste = ""
    koppen = (_tekst(p) for p in root.iter("p") if p.get("class") == "articulo")
    woorden = not any(_ART.match(k) for k in koppen)
    for blok in root.iter("bloque"):
        v = _geldend(blok, peil)
        if v is None:
            continue
        laatste = max(laatste, v.get("fecha_vigencia") or "")
        soort = blok.get("tipo")
        if soort == "encabezado":
            kop = _kop(v)
            if kop:
                stapel = [k for k in stapel if k[0] < kop[0]] + [kop]
            continue
        if soort != "precepto":
            continue
        kop_p = next((p for p in v.iter("p") if p.get("class") == "articulo"), None)
        regel = _kopregel(_tekst(kop_p), woorden) if kop_p is not None else None
        if not regel:
            continue
        nummer, opschrift = regel
        alineas = [_tekst(p) for p in v.iter("p") if p is not kop_p and p.get("class") not in _OVERSLAAN]
        alineas = [a for a in alineas if a]
        if not alineas and not opschrift:
            continue
        artikelen.append(Artikel(nummer=nummer, tekst="\n\n".join(alineas) or "(sin contenido)", opschrift=opschrift,
                                 pad=" › ".join(k[1] for k in stapel) or None))
    # Het afkondigingsbesluit gaat soms vooraf met eigen artikelen 1º–4º; het wetboek zelf (later) wint.
    per_nummer = {a.nummer: a for a in artikelen}
    artikelen = _zonder_goedkeuringswet([a for a in artikelen if per_nummer[a.nummer] is a])
    versie = f"{laatste[:4]}-{laatste[4:6]}-{laatste[6:8]}" if len(laatste) == 8 else date.today().isoformat()
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=versie, bron_url=bron_url or WEB.format(id=wet_id),
                      artikelen=artikelen, ruw=data, ruw_extensie="xml")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=300.0, headers={"Accept": "application/xml", "User-Agent": "Synoptikon/0.1"}) as c:
        r = c.get(URL.format(id=wet_id))
        r.raise_for_status()
        if not titel:
            m = c.get(METADATA.format(id=wet_id))
            m.raise_for_status()
            titel = (ET.fromstring(m.content).findtext(".//titulo") or "").strip() or None
    return parse(r.content, wet_id, WEB.format(id=wet_id), titel)

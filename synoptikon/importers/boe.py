"""ES: Agencia Estatal BOE, open-data-API voor geconsolideerde wetgeving.

https://www.boe.es/datosabiertos/api/legislacion-consolidada/id/{id}/texto
geeft de hele tekst als XML: een reeks <bloque>-elementen, elk met één of
meer <version>s (de laatste is de geldende). Een blok van het type
`encabezado` is een kop (Libro, Título, Capítulo, Sección); een blok van het
type `precepto` is een artikel. Het pad van een artikel is de stapel koppen
erboven. Noten (`nota_pie`) en wijzigingsverwijzingen (`refPost`) horen niet
bij de tekst.

Oudere en wijzigingswetten tellen soms in woorden ("Artículo primero", "Artículo único"). Die vorm telt alleen
als de wet geen enkel artikel met een cijfer heeft. Zonder meegegeven titel komt de titel uit `/metadatos`.

Bekende id's: BOE-A-1889-4763 (Código Civil), BOE-A-1885-6627 (Código de
Comercio), BOE-A-2007-20555 (TRLGDCU), BOE-A-2000-323 (LEC).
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
# "Artículo 1902.", "Artículo 94 bis.", in oudere teksten "Artículo 1º." of "Art. 50."
_ART = re.compile(r"^Art(?:[íi]culo|\.)\s*(\d+)(?:º|°|o(?=\.))?(?:\s+(bis|ter|quater|quinquies|sexies|septies|octies|nonies|novies|decies)\b)?\.?\s*(.*)$", re.I)
# "Artículo primero", "Artículo vigésimo primero", "Artículo uno", "Artículo único" (zonder accenten en spaties).
_ART_WOORD = re.compile(r"^Art[íi]culo\s+([^\d.]+?)(?:\s+(bis|ter|quater|quinquies))?\s*(?:\.\s*(.*))?$", re.I)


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
    return niveau, " ".join(d for d in delen if d)


def _kopregel(t: str, woorden: bool) -> tuple[str, str | None] | None:
    """(nummer, opschrift) uit de kopregel van een artikel."""
    m = (_ART_WOORD if woorden else _ART).match(t)
    if not m:
        return None
    nummer = m.group(1)
    if woorden:
        kaal = unicodedata.normalize("NFD", nummer.lower()).encode("ascii", "ignore").decode()
        nummer = _WOORDEN.get("".join(kaal.split()))
        if nummer is None:
            # "adicional", "final" en dergelijke horen niet bij de telling. Begint de kop wel met een telwoord, dan
            # liever de hele wet laten mislukken dan haar zonder dat artikel opslaan.
            eerste = kaal.split()[0]
            if eerste in _WOORDEN or eerste.startswith(_TELWOORDBEGIN):
                raise ValueError(f"artikelnummer in woorden niet te lezen: {t[:80]}")
            return None
    if m.group(2):
        nummer += f" {m.group(2).lower()}"
    return nummer, (m.group(3) or "").strip(" .") or None


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    root = ET.fromstring(data)
    stapel: list[tuple[int, str]] = []
    artikelen: list[Artikel] = []
    laatste = ""
    koppen = (_tekst(p) for p in root.iter("p") if p.get("class") == "articulo")
    woorden = not any(_ART.match(k) for k in koppen)
    for blok in root.iter("bloque"):
        versies = blok.findall("version")
        if not versies:
            continue
        v = versies[-1]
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
    artikelen = [a for a in artikelen if per_nummer[a.nummer] is a]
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

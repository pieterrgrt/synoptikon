"""EE: Riigi Teataja (riigiteataja.ee), geconsolideerde XML per akt.

De publieke API van Riigi Teataja geeft per akt de XML van de geldende tekst op
`https://www.riigiteataja.ee/public-api/api/v1/akt/{id}/xml`; de id's zijn de
aktnummers van de terviktekst (zie `riigiteataja_register.py`). De XML heeft het
schema `tyviseadus_1_10.02.2010`; de inhoud staat onder `sisu` met
`osa` (deel), `jaotis` (afdeling), `peatykk` (hoofdstuk) en `jagu` (paragraaf
van een hoofdstuk) als koppen, en `paragrahv` (§) met `loige` (lid) en
`alampunkt` (onderdeel). `muutmismarge` (wijzigingsaantekeningen),
`veaparandus` (errata) en `normtehnmarkus` horen niet bij de tekst.

robots.txt van www.riigiteataja.ee (18-12-2026) sluit rechtspraak, kronologie en
een lange lijst oude akten uit; de akt- en API-paden van de kernwetten zijn niet
uitgesloten. Voorwaarden op de site: officiële wetteksten, nog na te lezen.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import date

from . import Artikel, Geparseerd
from .http import client

API = "https://www.riigiteataja.ee/public-api/api/v1"
XML_URL = API + "/akt/{id}/xml"
WEB = "https://www.riigiteataja.ee/akt/{id}"
NS = "{tyviseadus_1_10.02.2010}"
_KOPPEN = {"osa", "jaotis", "peatykk", "jagu"}
_SKIP = {"muutmismarge", "veaparandus", "normtehnmarkus", "viideURID", "HTMLKonteiner"}


def _lokaal(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _txt(el: ET.Element | None) -> str:
    return re.sub(r"\s+", " ", "".join(el.itertext())).strip() if el is not None else ""


def _norm(s: str) -> str:
    s = s.replace("\xa0", " ")
    s = re.sub(r"[ \t]+", " ", s)
    regels = [regel.strip() for regel in s.split("\n")]
    while regels and not regels[0]:
        regels.pop(0)
    while regels and not regels[-1]:
        regels.pop()
    return "\n".join(regels)


def _tekst(el: ET.Element | None) -> str:
    """Tekst van een `sisuTekst`: zonder aantekeningen; `viide` alleen de zichtbare tekst."""
    if el is None:
        return ""
    tag = _lokaal(el.tag)
    if tag in _SKIP:
        return ""
    if tag == "reavahetus":
        return "\n"
    if tag == "viide":
        k = next((k for k in el if _lokaal(k.tag) == "kuvatavTekst"), None)
        return _tekst(k) if k is not None else ""
    # Inspringing in de XML valt weg; alleen <reavahetus> geeft een nieuwe regel.
    uit = re.sub(r"\s+", " ", el.text or "")
    for k in el:
        if _lokaal(k.tag) in _SKIP:
            if k.tail:
                uit += re.sub(r"\s+", " ", k.tail)
            continue
        uit += _tekst(k) + re.sub(r"\s+", " ", k.tail or "")
    return uit


def _loige(loige: ET.Element) -> str:
    prefix = _txt(loige.find(NS + "kuvatavNr"))
    inhoud = _norm(_tekst(loige.find(NS + "sisuTekst")))
    regels = [f"{prefix} {inhoud}".strip()] if (prefix or inhoud) else []
    for sub in loige.findall(NS + "alampunkt"):
        sp = _txt(sub.find(NS + "kuvatavNr"))
        st = _norm(_tekst(sub.find(NS + "sisuTekst")))
        if sp or st:
            regels.append(f"{sp} {st}".strip())
    return "\n".join(regels)


def _paragraaf(p: ET.Element, pad: str | None) -> Artikel | None:
    nummer = _txt(p.find(NS + "paragrahvNr"))
    if not nummer:
        nummer = re.sub(r"^§\s*|\.$", "", _txt(p.find(NS + "kuvatavNr"))).strip()
    if not nummer:
        return None
    opschrift = _txt(p.find(NS + "paragrahvPealkiri")) or None
    blokken = []
    for k in p:
        tag = _lokaal(k.tag)
        if tag == "loige":
            t = _loige(k)
        elif tag == "sisuTekst":
            t = _norm(_tekst(k))
        else:
            continue
        if t:
            blokken.append(t)
    return Artikel(nummer=nummer, tekst="\n\n".join(blokken), opschrift=opschrift, pad=pad)


def _kop(el: ET.Element) -> str:
    tag = _lokaal(el.tag)
    kuvatav = _txt(el.find(NS + "kuvatavNr"))
    nr = _txt(el.find(NS + f"{tag}Nr"))
    titel = _txt(el.find(NS + f"{tag}Pealkiri"))
    links = kuvatav or nr
    if links and titel:
        return f"{links} · {titel}"
    return links or titel


def _versie(meta: ET.Element | None) -> str | None:
    if meta is not None:
        for pad in (NS + "avaldamismarge/" + NS + "avaldamineKuupaev", NS + "metaandmedVersioonKuupaev"):
            w = _txt(meta.find(pad))
            if w:
                return w[:10]
    return None


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None,
          versie: str | None = None) -> Geparseerd:
    root = ET.fromstring(data)
    meta = root.find(NS + "metaandmed")
    gekregen_titel = _txt(root.find(f"{NS}aktinimi/{NS}nimi/{NS}pealkiri"))
    artikelen: list[Artikel] = []

    def loop(el: ET.Element, pad: list[str]) -> None:
        for k in el:
            tag = _lokaal(k.tag)
            if tag in _KOPPEN:
                loop(k, [*pad, _kop(k)] if _kop(k) else pad)
            elif tag == "paragrahv":
                a = _paragraaf(k, " › ".join(pad) or None)
                if a is not None:
                    artikelen.append(a)
            else:
                loop(k, pad)

    sisu = root.find(NS + "sisu")
    if sisu is not None:
        loop(sisu, [])
    return Geparseerd(
        wet_id=wet_id,
        titel=titel or gekregen_titel or wet_id,
        versie=versie or _versie(meta) or date.today().isoformat(),
        bron_url=bron_url or WEB.format(id=wet_id),
        artikelen=artikelen,
        ruw=data,
        ruw_extensie="xml",
    )


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = XML_URL.format(id=wet_id)
    with client(timeout=120.0) as c:
        r = c.get(url)
        r.raise_for_status()
        data = r.content
    return parse(data, wet_id, bron_url=WEB.format(id=wet_id), titel=titel)

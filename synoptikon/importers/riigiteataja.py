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
een lange lijst oude akten uit. Op 25-12-2026 stond geen van de 1.003 geldende wetten in die lijst. Wetteksten zijn
geen voorwerp van auteursrecht (autoriõiguse seadus § 5, nagelezen op 25-12-2026).

Een ingevoegde paragraaf heeft een index (`ylaIndeks`): § 22¹ wordt nummer `22^1`, zoals in PL en RO; in de tekst
staat het superscript. Een ingetrokken paragraaf of lid heeft alleen een `muutmismarge` die met "Kehtetu" begint; die
wordt de tekst, zoals op de site. Oudere wetten (vooral ratificaties) hebben hun tekst in `HTMLKonteiner`, vaak zonder
paragrafen, of alleen in de `preambul`: dan is de hele tekst één artikel met nummer `Tekst`. Een aanhef vóór de
paragrafen (de grondwet) wordt het artikel `Preambul`. Tabellen die als plaatje zijn opgenomen (`fail`)
vallen weg.
"""
from __future__ import annotations

import html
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
_SKIP = {"muutmismarge", "veaparandus", "normtehnmarkus", "viideURID", "fail"}
_SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
# Geen wettekst: ondertekening, "(õ)" (verwijzing naar een erratum), het erratum zelf en de mededeling over inwerkingtreding.
_BIJWERK = re.compile(r"^(?:Riigikogu (?:\w+ )?(?:ase)?esimees\b|\(õ\)|Õiend\b|(?:Välisministeeriumi )?teadaanne\b[^.]*$)", re.I)


def _lokaal(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _txt(el: ET.Element | None) -> str:
    return re.sub(r"\s+", " ", _index("".join(el.itertext()))).strip() if el is not None else ""


def _index(s: str) -> str:
    """`22<sup>1</sup>` (staat zo in CDATA) → `22¹`."""
    return re.sub(r"<sup>\s*(\d+)\s*</sup>", lambda m: m.group(1).translate(_SUP), s)


def _html(fragment: str) -> str:
    """Tekst van een `HTMLKonteiner`: een regel per alinea en per tabelrij, zonder ondertekening en errata."""
    t = re.sub(r"\s+", " ", _index(fragment))
    t = re.sub(r"</t[dh]>\s*<t[dh]\b[^>]*>", " | ", t, flags=re.I)
    t = re.sub(r"<br\s*/?>|</(?:p|tr|li|div|h\d)>", "\n", t, flags=re.I)
    t = html.unescape(re.sub(r"<[^>]+>", "", t)).replace("\xa0", " ")
    uit = []
    for regel in (re.sub(r"\s+", " ", x).strip(" |") for x in t.split("\n")):
        if regel.startswith("Õiend"):  # wat erop volgt hoort bij het erratum
            break
        if regel and not _BIJWERK.match(regel):
            uit.append(regel)
    return "\n".join(uit)


def _kehtetu(el: ET.Element) -> str:
    """"[Kehtetu – RT I, 21.12.2016, 1 – jõust. 01.03.2018]" bij een ingetrokken paragraaf of lid, anders leeg."""
    def dag(d: str) -> str:
        return re.sub(r"^(\d{4})-(\d\d)-(\d\d).*$", r"\3.\2.\1", d)

    for m in el.findall(NS + "muutmismarge"):
        if not _txt(m.find(NS + "tavatekst")).lower().startswith("kehtetu"):
            continue
        a = m.find(NS + "avaldamismarge")
        plaats = [] if a is None else [_txt(a.find(NS + k)) for k in ("RTosa", "avaldamineKuupaev", "RTaasta", "RTnr", "RTartikkel")]
        if plaats and plaats[1]:
            plaats = [plaats[0], dag(plaats[1]), plaats[4]]
        delen = ["Kehtetu", ", ".join(x for x in plaats if x)]
        if joust := _txt(m.find(NS + "joustumine")):
            delen.append("jõust. " + dag(joust))
        return "[" + " – ".join(d for d in delen if d) + "]"
    return ""


def _norm(s: str) -> str:
    s = s.replace("\xa0", " ")
    s = re.sub(r"[ \t]+", " ", s)
    regels = [regel.strip() for regel in s.split("\n")]
    while regels and not regels[0]:
        regels.pop(0)
    while regels and not regels[-1]:
        regels.pop()
    return re.sub(r"\n{2,}", "\n", "\n".join(regels))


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
    if tag == "HTMLKonteiner":
        return "\n" + _html(el.text or "") + "\n"
    # Inspringing in de XML valt weg; alleen <reavahetus> geeft een nieuwe regel.
    uit = re.sub(r"\s+", " ", _index(el.text or ""))
    for k in el:
        if _lokaal(k.tag) in _SKIP:
            if k.tail:
                uit += re.sub(r"\s+", " ", k.tail)
            continue
        uit += _tekst(k) + re.sub(r"\s+", " ", k.tail or "")
    return uit


def _loige(loige: ET.Element) -> str:
    prefix = _txt(loige.find(NS + "kuvatavNr"))
    inhoud = _norm(_tekst(loige.find(NS + "sisuTekst"))) or _kehtetu(loige)
    regels = [f"{prefix} {inhoud}".strip()] if (prefix or inhoud) else []
    for sub in loige.findall(NS + "alampunkt"):
        sp = _txt(sub.find(NS + "kuvatavNr"))
        st = _norm(_tekst(sub.find(NS + "sisuTekst"))) or _kehtetu(sub)
        if sp or st:
            regels.append(f"{sp} {st}".strip())
    return "\n".join(regels)


def _paragraaf(p: ET.Element, pad: str | None) -> Artikel | None:
    nr = p.find(NS + "paragrahvNr")
    nummer = _txt(nr)
    if nummer and (index := nr.get("ylaIndeks")):
        nummer = f"{nummer}^{index}"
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
    if not blokken and nr is not None and nr.get("kehtiv") == "0":  # leeg overblijfsel, staat ook niet op de site
        return None
    return Artikel(nummer=nummer, tekst="\n\n".join(blokken) or _kehtetu(p), opschrift=opschrift, pad=pad)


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
    aanhef: list[str] = []
    los: list[str] = []  # tekst buiten een paragraaf, vóór de eerste paragraaf

    def loop(el: ET.Element, pad: list[str]) -> None:
        for k in el:
            tag = _lokaal(k.tag)
            if tag in _KOPPEN:
                loop(k, [*pad, _kop(k)] if _kop(k) else pad)
            elif tag == "paragrahv":
                a = _paragraaf(k, " › ".join(pad) or None)
                if a is not None:
                    artikelen.append(a)
            elif tag == "preambul":
                if t := _norm(_tekst(k)):
                    aanhef.append(t)
            elif tag == "sisuTekst":  # vervolg van de vorige paragraaf (oude migratie), of een wet zonder paragrafen
                if t := _norm(_tekst(k)):
                    if artikelen:
                        artikelen[-1].tekst = "\n\n".join(x for x in (artikelen[-1].tekst, t) if x)
                    else:
                        los.append(t)
            else:
                loop(k, pad)

    sisu = root.find(NS + "sisu")
    if sisu is not None:
        loop(sisu, [])
    if not artikelen and (aanhef or los):
        artikelen.append(Artikel(nummer="Tekst", tekst="\n\n".join(aanhef + los)))
    elif aanhef:
        artikelen.insert(0, Artikel(nummer="Preambul", tekst="\n\n".join(aanhef)))
    return Geparseerd(
        wet_id=wet_id,
        titel=titel or gekregen_titel or wet_id,
        versie=versie or _versie(meta) or date.today().isoformat(),
        bron_url=bron_url or WEB.format(id=wet_id),
        artikelen=artikelen,
        ruw=data,
        ruw_extensie="xml",
    )


def haal_op(wet_id: str, titel: str | None = None, akt: str | None = None) -> Geparseerd:
    """`akt`: het aktnummer van de geldende tekst als dat van `wet_id` verschilt (zie `riigiteataja_register`)."""
    akt = akt or wet_id
    with client(timeout=120.0) as c:
        r = c.get(XML_URL.format(id=akt))
        r.raise_for_status()
        data = r.content
    return parse(data, wet_id, bron_url=WEB.format(id=akt), titel=titel)

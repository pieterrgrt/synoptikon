"""NO: Lovdata, de gratis dataset "Gjeldende lover" (api.lovdata.no, NLOD 2.0), geconsolideerd.

`https://api.lovdata.no/v1/publicData/get/gjeldende-lover.tar.bz2` (±6 MB) bevat alle geldende wetten
als XHTML, één bestand per wet (`nl/nl-19180531-004.xml` voor LOV-1918-05-31-4), bijgewerkt met de
wijzigingen. De losse pagina's op lovdata.no zijn niet voor automatisch ophalen bedoeld; de dataset wel.
Eén download per proces, daarna lezen we de wetten uit het geheugen.

Structuur: <section class="section"> met een <h2>/<h3>-kop (Del, Kapittel) en daarin
<article class="legalArticle">, met een kop (<span class="legalArticleValue">"§ 1-1"</span>,
<span class="legalArticleTitle">) en leden (<article class="numberedLegalP">"(1) …"</article> of legalP),
opsommingen als <li data-name="a."> of <li data-li-identifier="-">, soms direct onder de paragraaf. Wijzigingen van andere
wetten staan als <article class="document-change"> onder de paragraaf. Wijzigingsnoten (changesToParent), voetnoten,
voetnootverwijzingen en een nog niet geldende versie onder een paragraaf (futureLegalArticle) vallen weg.

Nummering: de nieuwere wetten tellen per hoofdstuk met een streepje (`§ 1-1` tvisteloven, `§ 3-1` aksjeloven);
dat is het nummer zoals het in de wet staat. Letters met een spatie: `§ 9 a`.

Verdragen die als wet gelden (de Noordse conventies) tellen in artikelen: "Artikkel 1", "Art. 1", "Art 1". Alleen als
er in de hele tekst geen § staat, lezen we die; een verdrag als bijlage bij een wet zou anders met de §§ botsen. Tellen
ze Romeins ("Art IV"), dan is dat het nummer. Een wet zonder zulke nummers wordt één teksteenheid met haar id als nummer
(#406, zelfde vorm als de verdragen in #376).

Wijzigingswetten ("Lov om endringer i …") zonder eigen paragrafen tellen niet mee als geldende wet (`geldende_ids`): wat
ze wijzigen, staat al in de gewijzigde wet. Zo is het ook voor SE, waar "om ändring i" buiten het register blijft.

Versie: "endret ved lov/2025-06-20-106 fra 2026-01-01" (laatste wijziging en inwerkingtreding), of de
datumcode van de wet zelf als ze nooit gewijzigd is.
"""
from __future__ import annotations

import io
import re
import tarfile
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from datetime import datetime

from . import Artikel, Geparseerd
from .http import client

DATASET = "https://api.lovdata.no/v1/publicData/get/gjeldende-lover.tar.bz2"
WEB = "https://lovdata.no/dokument/NL/lov/{id}"
# Ophogen (UTC) als deze lezer een andere tekst geeft: elke Noorse wet wordt dan één keer opnieuw gelezen (`_no_verouderd`).
LEZER_SINDS = datetime(2026, 12, 24, 0, 20)
_cache: dict[str, bytes] = {}


def _klasse(el: ET.Element) -> str:
    return el.get("class", "")


def _weg(el: ET.Element) -> bool:
    return _klasse(el) in ("changesToParent", "footnotes", "footnotereference", "legalArticleHeader") or el.tag in ("footer", "h4", "h5", "h6")


_ALINEA = {"article", "p", "div", "tr", "table", "caption", "br"}


def _cel(el: ET.Element) -> str:
    return (el.text or "") + "".join((" " if _weg(k) else f" {_cel(k)} " if k.tag in _ALINEA else _cel(k)) + (k.tail or "") for k in el)


def _lid(el: ET.Element) -> str:
    """Eén ledd (of een lijst direct onder de paragraaf) in de volgorde van de bron: elk onderdeel op een eigen regel met
    zijn eigen teken ("a.", "1.", "-"), een lijst in een lijst ingesprongen, tabelcellen met " | " ertussen."""
    regels: list[str] = []
    voor = buf = ""  # het teken van het onderdeel waarvan de tekst nog komt; de lopende regel

    def sluit() -> None:
        nonlocal voor, buf
        if t := re.sub(r"\s+", " ", buf).strip(" "):
            regels.append(voor + t)
            voor = re.match(r" *", voor).group()  # een volgende alinea van hetzelfde onderdeel staat even diep
        buf = ""

    def loop(e: ET.Element, diepte: int) -> None:
        nonlocal voor, buf
        buf += e.text or ""
        for k in e:
            if k.tag in ("ol", "ul"):
                sluit()
                lijst(k, diepte + 1)
            elif not _weg(k):
                if k.tag in ("td", "th"):  # een cel blijft op één regel, ook met <br> of alinea's erin
                    buf += _cel(k) + (" | " if k is not e[-1] else "")
                else:
                    if k.tag in _ALINEA:
                        sluit()
                    loop(k, diepte)
                    if k.tag in _ALINEA:
                        sluit()
            buf += k.tail or ""

    def lijst(el: ET.Element, diepte: int) -> None:
        nonlocal voor
        if voor.strip():  # "1." en meteen een lijst met a., b.: het nummer op een eigen regel
            regels.append(voor.rstrip())
        buiten = " " * (len(voor) - len(voor.lstrip(" ")))
        for li in el.findall("li"):
            teken = li.get("data-li-identifier") or li.get("data-name") or "-"
            voor = "    " * (diepte - 1) + teken + " "
            loop(li, diepte)
            sluit()
        voor = buiten

    if el.tag in ("ol", "ul"):
        lijst(el, 1)
    else:
        loop(el, 0)
        sluit()
    return "\n".join(regels)


def _waarde(art: ET.Element) -> str:
    kop = next((k for k in art if _klasse(k) == "legalArticleHeader"), None)
    waarde = next((s for s in kop.iter("span") if _klasse(s) == "legalArticleValue"), None) if kop is not None else None
    return (waarde.text or "").strip() if waarde is not None else ""


def _nummer(art: ET.Element) -> str | None:
    m = re.match(r"§\s*(\d+(?:-\d+)?(?:\s?[a-zæøå](?![a-zæøå]))?)", _waarde(art))
    return re.sub(r"(\d)\s?([a-zæøå])$", r"\1 \2", m.group(1)) if m else None


def _artikelnummer(art: ET.Element) -> str | None:
    m = re.match(r"art(?:ikk?el|\.)?\s*(\d+(?:\s?[a-zæøå](?![a-zæøå]))?)", _waarde(art), re.I)
    return re.sub(r"(\d)\s?([a-zæøå])$", r"\1 \2", m.group(1)) if m else None


def _romeins(art: ET.Element) -> str | None:
    m = re.match(r"art(?:ikk?el|\.)?\s*([IVXLC]+)\b", _waarde(art), re.I)
    return m.group(1) if m else None


_KOPPEN = ("h2", "h3", "h4", "h5", "h6")
_LEDEN = ("legalP", "numberedLegalP", "defaultP")


def _geheel(main: ET.Element) -> str:
    """De hele tekst in volgorde: koppen, nummers en leden elk op een eigen alinea."""
    delen: list[str] = []

    def loop(el: ET.Element) -> None:
        for k in el:
            if k.tag in _KOPPEN:  # ook de kop van een legalArticle ("15 Art.")
                delen.append(re.sub(r"\s+", " ", "".join(k.itertext())).strip())
            elif _weg(k) or k.tag == "h1":
                continue
            elif k.tag in ("ol", "ul") or k.tag == "article" and _klasse(k) in _LEDEN:
                delen.append(_lid(k))
            else:
                loop(k)

    loop(main)
    return "\n\n".join(d for d in delen if d)


def _opschrift(art: ET.Element) -> str | None:
    kop = next((k for k in art if _klasse(k) == "legalArticleHeader"), None)
    titel = next((s for s in kop.iter("span") if _klasse(s) == "legalArticleTitle"), None) if kop is not None else None
    return re.sub(r"\s+", " ", "".join(titel.itertext())).strip().rstrip(".") or None if titel is not None else None


def _meta(root: ET.Element, klasse: str) -> str:
    for dd in root.iter("dd"):
        if _klasse(dd) == klasse:
            return re.sub(r"\s+", " ", "".join(dd.itertext())).strip()
    return ""


def _versie(root: ET.Element, id: str) -> str:
    gewijzigd = _meta(root, "lastChangedBy")
    return f"endret ved {gewijzigd}" if gewijzigd else (_meta(root, "legacyID") or id)


def parse(data: bytes, id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    root = ET.fromstring(data)
    main = next((e for e in root.iter("main")), root)
    artikelen: list[Artikel] = []
    gezien: set[str] = set()
    eenheden = [e for e in main.iter("article") if _klasse(e) == "legalArticle"]
    als_verdrag = not any(_nummer(e) for e in eenheden) and any(_artikelnummer(e) for e in eenheden)
    nummer = _artikelnummer if als_verdrag else _nummer
    if not als_verdrag and not any(_nummer(e) for e in eenheden) and any(_romeins(e) for e in eenheden):
        als_verdrag, nummer = True, _romeins

    def loop(el: ET.Element, pad: list[str]) -> None:
        for k in el:
            if _weg(k):
                continue
            if k.tag == "section":
                kop = next((h for h in k if h.tag in ("h2", "h3", "h4", "h5")), None)
                tekst = re.sub(r"\s+", " ", "".join(kop.itertext())).strip().rstrip(".") if kop is not None else ""
                loop(k, [*pad, tekst] if tekst else pad)
            elif k.tag == "article" and _klasse(k) == "legalArticle":
                nr = nummer(k)
                if nr is None or nr in gezien:
                    continue
                gezien.add(nr)
                leden = [_lid(l) for l in k if not _weg(l) and l.tag not in _KOPPEN and _klasse(l) != "futureLegalArticle"]
                artikelen.append(Artikel(nummer=nr, tekst="\n\n".join(l for l in leden if l) or "(Opphevet)",
                                         opschrift=_opschrift(k), pad=" › ".join(pad) or None))
            elif k.tag not in ("h1", "h2", "h3", "header"):
                loop(k, pad)

    loop(main, [])
    if not artikelen and any(_klasse(e) in _LEDEN for e in main.iter("article")) and (tekst := _geheel(main)):
        artikelen = [Artikel(nummer=id, tekst=tekst)]
    versie = _versie(root, id)
    if titel is None:
        titel = _meta(root, "title") or id
    return Geparseerd(wet_id=id, titel=titel, versie=versie, bron_url=bron_url or WEB.format(id=id), artikelen=artikelen,
                      ruw=data, ruw_extensie="xml", stijl="Art" if als_verdrag else None)


def _bestand(id: str) -> str:
    """'1918-05-31-4' → 'nl/nl-19180531-004.xml'."""
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})-(\d+)", id)
    if not m:
        raise ValueError(f"onbekende Lovdata-id: {id!r} (verwacht jjjj-mm-dd-nr)")
    return f"nl/nl-{m.group(1)}{m.group(2)}{m.group(3)}-{int(m.group(4)):03d}.xml"


def _dataset() -> dict[str, bytes]:
    if not _cache:
        with client(timeout=300.0) as c:
            r = c.get(DATASET)
            r.raise_for_status()
        with tarfile.open(fileobj=io.BytesIO(r.content), mode="r:bz2") as tar:
            for lid in tar.getmembers():
                if lid.isfile() and lid.name.endswith(".xml"):
                    f = tar.extractfile(lid)
                    if f is not None:
                        _cache[lid.name] = f.read()
    return _cache


def is_wijzigingswet(data: bytes) -> bool:
    """"Lov om endringer i …" (of "endring", "endringar") zonder eigen paragrafen of artikelen."""
    m = re.search(rb'<dd class="title">(.*?)</dd>', data, re.S)
    titel = m.group(1).decode("utf-8", "replace") if m else ""
    return b'class="legalArticle"' not in data and re.search(r"\bendring(?:er|ar)?\b", titel, re.I) is not None


def versies(ids: Iterable[str]) -> dict[str, str]:
    """De geldende versie van deze wetten, uit de dataset die toch al in het geheugen staat."""
    return {id: _versie(ET.fromstring(_dataset()[_bestand(id)]), id) for id in ids}


def geldende_ids() -> set[str]:
    """Alle geldende wetten in de dataset als id: 'nl/nl-19180531-004.xml' → '1918-05-31-4', zonder wijzigingswetten."""
    ids = set()
    for naam, data in _dataset().items():
        if is_wijzigingswet(data):
            continue
        m = re.fullmatch(r"nl/nl-(\d{4})(\d{2})(\d{2})-(\d+)\.xml", naam)
        if m:
            ids.add(f"{m.group(1)}-{m.group(2)}-{m.group(3)}-{int(m.group(4))}")
    return ids


def haal_op(id: str, titel: str | None = None) -> Geparseerd:
    """`id`: de datumcode zonder 'LOV-', bijv. '1918-05-31-4' (avtaleloven)."""
    id = id.removeprefix("LOV-").removeprefix("lov/")
    data = _dataset().get(_bestand(id))
    if data is None:
        raise ValueError(f"{id} staat niet in Gjeldende lover")
    return parse(data, id, WEB.format(id=id), titel)

"""DE: gesetze-im-internet.de, XML-download (zip met één XML).

Download: https://www.gesetze-im-internet.de/{kurz}/xml.zip, bijv. bgb, hgb, zpo. Alle wetten en verordeningen
staan in https://www.gesetze-im-internet.de/gii-toc.xml (titel + link per wet); `toc()` leest die lijst.
Elke <norm> is óf een gliederingseenheid (Buch, Abschnitt, Titel) óf een
paragraaf met <enbez>§ 929</enbez>. Paragrafen dragen hun gliederingseenheid
in de praktijk niet zelf: ze staan in documentvolgorde na de eenheid waartoe
ze behoren. Het volledige pad volgt uit de gliederingskennzahl van die
laatst geziene eenheid (3 cijfers per niveau).

In wetten met artikelen én paragrafen (EGBGB, overgangswetten) is een artikel zelf zo'n gliederingseenheid, mét tekst:
`_nummer_artikelen` geeft die een nummer. Tot 16-12-2026 viel die tekst weg en stond Art. 224 § 3 EGBGB als "3" in de
database (#65).
"""
from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from datetime import date, datetime

from . import Artikel, Geparseerd
from .http import client

URL = "https://www.gesetze-im-internet.de/{kurz}/xml.zip"
TOC = "https://www.gesetze-im-internet.de/gii-toc.xml"
# Wetten die vóór dit moment voor het laatst zijn vergeleken, haalt `bijwerken` één keer helemaal op, ook als de bron
# niets veranderd heeft: de parser leest ze nu anders. Opschuiven als `parse` andere artikelen oplevert.
PARSER_SINDS = datetime(2026, 12, 17)
_LEEG = {"", "-", "(weggefallen)"}


def _tekst(el: ET.Element | None) -> str:
    if el is None:
        return ""
    return re.sub(r"[ \t]+", " ", "".join(el.itertext())).strip()


def _inhoud(norm: ET.Element) -> str:
    content = norm.find("textdaten/text/Content")
    if content is None:
        return ""
    alineas = []
    for p in content:
        t = _tekst(p)
        if t:
            alineas.append(t)
    if not alineas:
        t = _tekst(content)
        return t
    return "\n\n".join(alineas)


def _nummer_artikelen(rijen: list[tuple[str | None, str | None, Artikel]]) -> tuple[list[Artikel], bool]:
    """Nummers voor een wet waarin artikelen gliederingseenheden zijn. Per rij: (artikel waar de paragraaf onder valt,
    eigen nummer als de rij zelf zo'n artikel is, het artikel).

    Heeft de wet meer artikelen met tekst dan verschillende paragraafnummers (EGBGB), dan is het artikel het nummer:
    "3", en "229 § 4" voor een paragraaf eronder. Anders (een wet als Art 1 met §§, en Art 2 over de inwerkingtreding)
    houden de paragrafen hun gewone nummer; een artikel heet "Art 2" en een nummer dat terugkomt "Art 2 § 1".
    Het tweede resultaat zegt of het eerste geval geldt."""
    eigen = sum(1 for _, zelf, _a in rijen if zelf)
    if not eigen and not any(onder for onder, _, _a in rijen):
        return [a for *_, a in rijen], False
    artikelwet = eigen > len({a.nummer for _, zelf, a in rijen if not zelf})
    gezien: Counter[str] = Counter()
    for onder, zelf, a in rijen:
        if zelf:
            a.nummer = zelf if artikelwet else f"Art {zelf}"
        elif onder and a.nummer[:1].isdigit():
            if artikelwet:
                a.nummer = f"{onder} § {a.nummer}"
            elif gezien[a.nummer]:
                a.nummer = f"Art {onder} § {a.nummer}"
        gezien[a.nummer] += 1
    return [a for *_, a in rijen], artikelwet


def parse(xml_bytes: bytes, wet_id: str, bron_url: str | None = None) -> Geparseerd:
    root = ET.fromstring(xml_bytes)
    builddate = root.get("builddate") or ""
    versie = f"{builddate[:4]}-{builddate[4:6]}-{builddate[6:8]}" if len(builddate) >= 8 else date.today().isoformat()

    titel = wet_id
    eerste = root.find("norm")
    afkorting = None
    if eerste is not None:
        afkorting = _tekst(eerste.find("metadaten/amtabk")) or _tekst(eerste.find("metadaten/jurabk")) or None
        titel = _tekst(eerste.find("metadaten/kurzue")) or _tekst(eerste.find("metadaten/langue")) or _tekst(eerste.find("metadaten/jurabk")) or wet_id
        stand = eerste.find("metadaten/standangabe/standkommentar")
        if stand is not None and _tekst(stand):
            versie = f"{versie} ({_tekst(stand)})"

    # Gliederungskennzahl → label, om het pad op te bouwen.
    gliederung: dict[str, str] = {}
    for norm in root.findall("norm"):
        g = norm.find("metadaten/gliederungseinheit")
        if g is not None and norm.find("metadaten/enbez") is None:
            kz = _tekst(g.find("gliederungskennzahl"))
            bez = _tekst(g.find("gliederungsbez"))
            gt = _tekst(g.find("gliederungstitel"))
            if kz:
                gliederung[kz] = f"{bez} {gt}".strip()

    def pad_voor(kz: str) -> str | None:
        delen = [gliederung.get(kz[:i]) for i in range(3, len(kz) + 1, 3)]
        delen = [d for d in delen if d]
        return " › ".join(delen) if delen else None

    rijen: list[tuple[str | None, str | None, Artikel]] = []  # zie _nummer_artikelen
    onder: dict[str, str] = {}  # gliederungskennzahl → nummer, van eenheden die een artikel zijn
    huidige_kz = ""
    koptekst = ""
    losse_eenheden: list[Artikel] = []  # tekst in een Abschnitt of Teil: alleen als de wet verder niets heeft
    zonder_nummer: list[str] = []
    met_art = met_paragraaf = 0
    for i, norm in enumerate(root.findall("norm")):
        enbez = _tekst(norm.find("metadaten/enbez"))
        g = norm.find("metadaten/gliederungseinheit")
        if g is not None and not enbez:
            huidige_kz = _tekst(g.find("gliederungskennzahl"))
            bez, opschrift = _tekst(g.find("gliederungsbez")), re.sub(r"\s+", " ", _tekst(g.find("gliederungstitel"))) or None
            m = re.fullmatch(r"(Art|§)\.?\s*(\d.*)", bez)
            if m and m.group(1) == "Art":
                onder[huidige_kz] = m.group(2)
            if (t := _inhoud(norm)) in _LEEG:
                continue
            pad = pad_voor(huidige_kz[:-3])
            if m:
                met_art += m.group(1) == "Art"
                met_paragraaf += m.group(1) == "§"
                rijen.append((None, m.group(2) if m.group(1) == "Art" else None,
                              Artikel(nummer=m.group(2), tekst=t, opschrift=opschrift, pad=pad)))
            else:
                losse_eenheden.append(Artikel(nummer=(bez or opschrift or "Text")[:40], tekst=t, opschrift=opschrift, pad=pad))
            continue
        if not enbez:
            if i == 0:
                koptekst = _inhoud(norm)
            # Wetten zonder paragrafen (of tekst vóór de eerste): de tekst bewaren, behalve de kop van de wet zelf.
            if i > 0 and (t := _inhoud(norm)):
                zonder_nummer.append(t)
            continue
        if enbez.lower() in ("inhaltsübersicht", "inhaltsverzeichnis"):
            continue
        kz = _tekst(g.find("gliederungskennzahl")) if g is not None else huidige_kz
        met_art += enbez.startswith("Art")
        met_paragraaf += enbez.startswith("§")
        nummer = re.sub(r"^(?:§+|Art\.?|Artikel)\s*", "", enbez).strip() or enbez
        tekst = _inhoud(norm) or "[weggefallen]"
        artikel = next((onder[kz[:n]] for n in range(len(kz), 0, -3) if kz[:n] in onder), None) if enbez.startswith("§") else None
        rijen.append((artikel, None, Artikel(nummer=nummer, tekst=tekst, opschrift=re.sub(r"\s+", " ", _tekst(norm.find("metadaten/titel"))) or None, pad=pad_voor(kz) if kz else None)))
    artikelen, artikelwet = _nummer_artikelen(rijen)
    artikelen = artikelen or losse_eenheden
    # Een Bekanntmachung zonder indeling heeft haar hele tekst in de kop.
    if not artikelen and (zonder_nummer or koptekst):
        artikelen.append(Artikel(nummer="Text", tekst="\n\n".join(zonder_nummer) or koptekst))
    return Geparseerd(wet_id=wet_id, titel=titel, versie=versie, bron_url=bron_url, artikelen=artikelen, ruw=xml_bytes, ruw_extensie="xml",
                      afkorting=afkorting, stijl="Art" if artikelwet or met_art > met_paragraaf else None)


def parse_zip(zip_bytes: bytes, wet_id: str, bron_url: str | None = None) -> Geparseerd:
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        namen = [n for n in z.namelist() if n.lower().endswith(".xml")]
        if not namen:
            raise ValueError("Geen XML in het zipbestand")
        xml_bytes = z.read(namen[0])
    return parse(xml_bytes, wet_id, bron_url)


def haal_op(kurz: str) -> Geparseerd:
    url = URL.format(kurz=kurz.lower())
    with client() as c:
        r = c.get(url)
        r.raise_for_status()
    return parse_zip(r.content, kurz.lower(), url)


def toc(c=None) -> list[tuple[str, str]]:
    """Alle wetten en verordeningen op gesetze-im-internet.de: [(titel, kurz)]."""
    eigen = c is None
    c = c or client()
    try:
        r = c.get(TOC, timeout=120)
        r.raise_for_status()
    finally:
        if eigen:
            c.close()
    uit = []
    for item in ET.fromstring(r.content).findall("item"):
        link = _tekst(item.find("link"))
        m = re.search(r"gesetze-im-internet\.de/([^/]+)/xml\.zip", link)
        if m:
            uit.append((_tekst(item.find("title")), m.group(1)))
    return uit

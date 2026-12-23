"""NL: wetten.overheid.nl, BWB-XML ("toestand").

Download: wetten.overheid.nl kent geen directe XML-URL meer (het oude
`xml.php?regelingID=` geeft 404). `https://wetten.overheid.nl/BWBR0005291/`
verwijst door naar de geldende versie (`/BWBR0005291/2025-07-01`); een POST
van het exportformulier naar `/BWBR0005291/2025-07-01/0` levert de toestand
als XML. Het BW is per boek een eigen regeling:

    Boek 1 BWBR0002656   Boek 4 BWBR0002761   Boek 7  BWBR0005290
    Boek 2 BWBR0003045   Boek 5 BWBR0005288   Boek 7A BWBR0006000
    Boek 3 BWBR0005291   Boek 6 BWBR0005289   Boek 8  BWBR0005034
                                              Boek 10 BWBR0030068

De artikelnummers worden als "3:84" opgeslagen zodra het boeknummer uit de
structuur bekend is (Boek 7A als "7A:1576"). Een boek zonder cijfer ("Boek Eerste"
van Rv, Sr, Sv en WvK) telt niet: die wetten nummeren door.
"""
from __future__ import annotations

import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date, datetime

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://wetten.overheid.nl"

# Sinds wanneer (UTC) deze lezer de tekst van een artikel zo leest. Verandert de uitkomst voor bestaande wetten, zet dan een
# nieuw tijdstip: `bijwerken` haalt wetten die daarvoor zijn ingelezen één keer opnieuw op, ook als de versie gelijk bleef.
LEZER_SINDS = datetime(2026, 12, 23, 12, 0)  # geneste lijsten, tabellen, tussenkoppen en het slot na een lijst

_STRUCTUUR = ("boek", "deel", "titeldeel", "hoofdstuk", "afdeling", "paragraaf", "sub-paragraaf")


def _tekst(el: ET.Element | None) -> str:
    if el is None:
        return ""
    return re.sub(r"\s+", " ", "".join(el.itertext())).strip()


def _kop(el: ET.Element) -> tuple[str, str, str]:
    kop = el.find("kop")
    if kop is None:
        return "", "", ""
    return _tekst(kop.find("label")), _tekst(kop.find("nr")), _tekst(kop.find("titel"))


def _artikel_tekst(art: ET.Element) -> str:
    """Leden worden genummerde alinea's; losse alinea's blijven alinea's. Alles in de volgorde van de bron."""
    regels: list[str] = []
    for kind in art:
        if kind.tag == "lid":
            nr = _tekst(kind.find("lidnr"))
            regels.append((f"{nr}. " if nr else "") + _inhoud(kind))
        else:
            regels.append(_stuk(kind))
    return "\n\n".join(r for r in regels if r.strip())


def _stuk(el: ET.Element) -> str:
    """Eén element met wettekst: een alinea, tussenkop, lijst of tabel; leeg voor wat geen tekst is (kop, nummer, plaatje)."""
    if el.tag in ("al", "tussenkop"):
        return _tekst(el)
    if el.tag == "lijst":
        return _lijst(el)
    if el.tag == "table":
        return _tabel(el)
    return ""


def _inhoud(el: ET.Element) -> str:
    """De inhoud van een lid of lijstonderdeel: alinea's achter elkaar, elke lijst (ook binnen een lijst) op een eigen regel.

    Een alinea na een lijst is het slot van de zin en komt dus ná de lijst."""
    uit, vorige = "", None
    for kind in el:
        stuk = _stuk(kind)
        if stuk:
            los = kind.tag != "al" or vorige not in (None, "al")
            uit += ("\n" if los else " " if uit else "") + stuk
            vorige = kind.tag
    return uit


def _lijst(lijst: ET.Element) -> str:
    return "\n".join(f"{_tekst(li.find('li.nr'))} {_inhoud(li).lstrip()}".strip() for li in lijst.findall("li"))


def _tabel(tabel: ET.Element) -> str:
    """Eén regel per rij, met ` | ` tussen de cellen."""
    regels = [_tekst(tabel.find("title"))]
    regels += [" | ".join(" ".join(_inhoud(cel).split()) for cel in rij.findall("entry")) for rij in tabel.iter("row")]
    return "\n".join(r for r in regels if r.strip(" |"))


_XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"


def _schoon(root: ET.Element) -> None:
    # Namespaces strippen vereenvoudigt het zoeken aanzienlijk.
    for el in root.iter():
        if "}" in el.tag:
            el.tag = el.tag.split("}", 1)[1]
    # meta-data (jci-verwijzingen e.d.) zit in de elementen zelf en zou anders in de tekst belanden.
    for ouder in root.iter():
        for kind in [k for k in ouder if k.tag == "meta-data"]:
            ouder.remove(kind)


def _titel_en_versie(root: ET.Element, wet_id: str) -> tuple[str, str]:
    titel = _tekst(root.find(".//citeertitel")) or _tekst(root.find(".//intitule")) or wet_id
    versie = root.get("inwerkingtreding") or root.get("inwerkingtredingsdatum") or root.get("geldigheidsdatum") or ""
    meta = root.find(".//meta-data")
    if not versie and meta is not None:
        versie = _tekst(meta.find(".//inwerkingtredingsdatum")) or _tekst(meta.find(".//geldigheidsdatum"))
    return titel, versie[:10] or date.today().isoformat()


def _artikelen(el: ET.Element) -> list[Artikel]:
    artikelen: list[Artikel] = []
    volgorde = 0

    def loop(deel: ET.Element, pad: list[str], boek: str | None):
        nonlocal volgorde
        for kind in deel:
            tag = kind.tag
            if tag in _STRUCTUUR:
                label, nr, kop_titel = _kop(kind)
                stuk = " ".join(x for x in (label, nr) if x) + (f" {kop_titel}" if kop_titel else "")
                # Alleen een genummerd boek ("Boek 6", "Boek 7A") gaat voor het artikelnummer, zoals in het BW. Rv, Sr,
                # Sv en WvK hebben "Boek Eerste" en nummeren door (art. 12 Rv, niet EERSTE:12).
                nieuw = nr.upper() if tag == "boek" and re.fullmatch(r"\d+[A-Za-z]?", nr) else boek
                loop(kind, pad + [stuk.strip()], nieuw)
            elif tag == "artikel":
                _label, nr, kop_titel = _kop(kind)
                if not nr:
                    continue
                # Een nummer dat het boek al draagt (Sv Boek 6: "6:1:12") krijgt het niet nog eens.
                nummer = f"{boek}:{nr}" if boek and ":" not in nr and "." not in nr else nr
                tekst = _artikel_tekst(kind)
                if kind.get("status") == "vervallen" or not tekst:
                    tekst = tekst or "[Vervallen]"
                volgorde += 1
                artikelen.append(Artikel(nummer=nummer, tekst=tekst, opschrift=kop_titel or None, pad=" › ".join(pad) or None))
            else:
                loop(kind, pad, boek)

    loop(el, [], None)
    return artikelen


def parse(xml_bytes: bytes, wet_id: str, bron_url: str | None = None) -> Geparseerd:
    root = ET.fromstring(xml_bytes)
    _schoon(root)
    titel, versie = _titel_en_versie(root, wet_id)
    wettekst = root.find(".//wettekst")
    artikelen = _artikelen(wettekst if wettekst is not None else root)
    return Geparseerd(wet_id=wet_id, titel=titel, versie=versie, bron_url=bron_url, artikelen=artikelen, ruw=xml_bytes, ruw_extensie="xml")


def _eigen_woorden(el: ET.Element) -> bool:
    """Staat hier meer dan redactionele opmerkingen en lijstnummers?"""
    if (el.text or "").strip():
        return True
    return any((kind.tail or "").strip() or (kind.tag not in ("redactie", "li.nr") and _eigen_woorden(kind)) for kind in el)


def _doorlopende_tekst(verdrag: ET.Element) -> str:
    """De tekst van een verdrag zonder artikelnummers (nota- en briefwisselingen): tussenkoppen, alinea's, lijsten en
    tabellen in volgorde, met de kop van elke nota. Leeg als er alleen redactionele opmerkingen staan."""
    regels: list[str] = []
    inhoud = False

    def loop(el: ET.Element) -> None:
        nonlocal inhoud
        for kind in el:
            if stuk := _stuk(kind):
                inhoud = inhoud or _eigen_woorden(kind)
                regels.append(stuk)
            elif kind.tag == "kop":
                if kop := " ".join(x for x in _kop(el) if x):
                    regels.append(kop)
            else:
                loop(kind)

    loop(verdrag)
    return "\n\n".join(regels) if inhoud else ""


def parse_verdrag(xml_bytes: bytes, wet_id: str, bron_url: str | None = None) -> list[tuple[str, str, Geparseerd]]:
    """Verdragen hebben per taalversie een eigen `<verdrag>` met een `<verdragtekst>`: (taal, soort, Geparseerd) per versie.

    Een versie zonder artikelnummers wordt één teksteenheid met het BWB-id als nummer: de citatie is dan het verdrag zelf,
    zonder verzonnen artikelnummer (#376)."""
    root = ET.fromstring(xml_bytes)
    _schoon(root)
    verdragen = list(root.iter("verdrag"))
    if not verdragen:
        return [("nl", "authentiek", parse(xml_bytes, wet_id, bron_url))]
    titel, versie = _titel_en_versie(root, wet_id)
    nummer = next((el.get("verdragnummer", "").strip() for el in root.iter() if el.get("verdragnummer")), None)
    uit: list[tuple[str, str, Geparseerd]] = []
    for verdrag in verdragen:
        taal = verdrag.get(_XML_LANG, "")
        soort = verdrag.get("tekst", "")
        wettekst = verdrag.find(".//wettekst")
        artikelen = _artikelen(wettekst if wettekst is not None else verdrag)
        if not artikelen and (tekst := _doorlopende_tekst(verdrag)):
            artikelen = [Artikel(nummer=wet_id, tekst=tekst)]
        g = Geparseerd(wet_id=wet_id, titel=titel, versie=versie, bron_url=bron_url, artikelen=artikelen, ruw=xml_bytes, ruw_extensie="xml",
                       verdragnummer=nummer or None)
        uit.append((taal, soort, g))
    return uit


def haal_op(wet_id: str) -> Geparseerd:
    with client() as c:
        pagina = c.get(f"{BASIS}/{wet_id}/")
        pagina.raise_for_status()
        pad = pagina.url.path.rstrip("/")
        if pad.count("/") == 2:  # /BWBR…/datum → /BWBR…/datum/0
            pad += "/0"
        r = c.post(
            BASIS + pad,
            data={"hiddenBWBId": wet_id, "hfExportOnderdeelID": pad, "exportopties": "rbXml", "exportopties2": "rbZonderAfbeeldingen", "btnExporteerOK": "Exporteer"},
        )
        r.raise_for_status()
        if not r.content.lstrip().startswith(b"<?xml"):
            raise ValueError(f"wetten.overheid.nl gaf geen XML voor {wet_id} ({r.headers.get('content-type')})")
    return parse(r.content, wet_id, f"{BASIS}{pad}")


# --- alle geldende regelingen (bulk en bijwerken) ---------------------------------------------
#
# De lijst komt uit de SRU-zoekdienst van het BWB (zoekservice.overheid.nl, open, geen sleutel): per regeling de
# geldende toestand met haar begindatum en de URL van de XML in de repository van officiële overheidspublicaties. Die
# toestand-XML is hetzelfde formaat als de export van wetten.overheid.nl, maar statisch (één verzoek, ETag), en de
# begindatum = de versie die `parse` uit de wortel leest. Een wet waarvan de datum niet veranderde, hoeft dus niet
# opnieuw te worden opgehaald. De citeerafkorting (Awb, Wft) staat bovenaan het WTI-bestand; dat kan tientallen MB
# zijn, dus alleen de eerste kilobytes.

SRU = "https://zoekservice.overheid.nl/sru/Search"
REPOSITORY = "https://repository.officiele-overheidspublicaties.nl/bwb"
SOORTEN = ("wet", "rijkswet", "AMvB", "rijksAMvB")
_SRU_NS = {"sru": "http://docs.oasis-open.org/ns/search-ws/sruResponse", "dcterms": "http://purl.org/dc/terms/",
           "overheidbwb": "http://standaarden.overheid.nl/bwb/terms/"}


@dataclass(frozen=True)
class Regeling:
    id: str
    titel: str
    soort: str
    versie: str  # begindatum van de geldende toestand
    url: str  # toestand-XML in de repository


def parse_sru(xml_bytes: bytes) -> tuple[list[Regeling], int | None]:
    """Eén pagina van de SRU-respons: de regelingen en de volgende startpositie (None = klaar)."""
    root = ET.fromstring(xml_bytes)
    uit = []
    for rec in root.iterfind(".//sru:record", _SRU_NS):
        def veld(pad: str) -> str:
            el = rec.find(pad, _SRU_NS)
            return (el.text or "").strip() if el is not None else ""
        bwb_id = veld(".//dcterms:identifier")
        url = veld(".//overheidbwb:locatie_toestand")
        if bwb_id and url:
            uit.append(Regeling(bwb_id, veld(".//dcterms:title"), veld(".//dcterms:type"),
                                veld(".//overheidbwb:geldigheidsperiode_startdatum")[:10], url))
    volgende = root.find("sru:nextRecordPosition", _SRU_NS)
    tekst = (volgende.text or "").strip() if volgende is not None else ""
    return uit, int(tekst) if tekst.isdigit() else None


class OnvolledigeLijst(RuntimeError):
    """De zoekdienst bleef een lege, te korte of herhaalde bladzijde geven."""


_WACHT_SRU = (2.0, 10.0, 30.0)  # seconden vóór poging 2, 3 en 4


def _tel_sru(xml_bytes: bytes) -> tuple[int, int | None]:
    """Hoeveel records er op deze bladzijde staan, en hoeveel het er volgens de zoekdienst in totaal zijn."""
    root = ET.fromstring(xml_bytes)
    totaal = (root.findtext("sru:numberOfRecords", "", _SRU_NS) or "").strip()
    return sum(1 for _ in root.iterfind(".//sru:record", _SRU_NS)), int(totaal) if totaal.isdigit() else None


def _sru_bladzijde(c, soort: str, peil: str, start: int, per_pagina: int, gezien: set[str]) -> tuple[list[Regeling], int | None]:
    """Eén volledige bladzijde; `gezien` zijn de id's van de vorige bladzijden van deze soort. De zoekdienst geeft soms een
    bladzijde zonder records (met wel een totaal en een volgende positie), of een eerdere bladzijde nog eens met nieuwe
    positienummers (beide gezien op 16-12-2026). Dan opnieuw vragen, en uiteindelijk een fout in plaats van een halve lijst.
    Een enkel dubbel id is normaal: een regeling kan twee toestanden op één dag hebben."""
    for wacht in (0.0, *_WACHT_SRU):
        if wacht:
            time.sleep(wacht)
        # Zonder Accept-kop antwoordt de SRU-dienst met 406 (wel met de XML erbij).
        r = c.get(SRU, headers={"Accept": "application/xml"}, params={"operation": "searchRetrieve", "version": "2.0", "x-connection": "BWB", "startRecord": start,
                               "maximumRecords": per_pagina, "query": f"overheidbwb.geldigheidsdatum=={peil} and dcterms.type=={soort}"})
        # De zoekdienst antwoordt met status 406 en toch een volledige, geldige respons (2026); daarom op de inhoud.
        if r.status_code != 406 or b"searchRetrieveResponse" not in r.content[:2000]:
            r.raise_for_status()
        aantal, totaal = _tel_sru(r.content)
        if totaal is not None and aantal >= min(per_pagina, totaal - start + 1):
            regelingen, volgende = parse_sru(r.content)
            herhaald = aantal == per_pagina and {reg.id for reg in regelingen} <= gezien
            if not herhaald and (volgende is not None or start + aantal > totaal):
                return regelingen, volgende
    raise OnvolledigeLijst(f"BWB-zoekdienst: {soort} vanaf {start} leeg, te kort of herhaald ({aantal} records, totaal {totaal})")


def geldende(c=None, peildatum: date | None = None, soorten: tuple[str, ...] = SOORTEN, per_pagina: int = 500) -> list[Regeling]:
    """Alle regelingen van deze soorten die op de peildatum gelden (±4.400 voor wet, rijkswet, AMvB, rijksAMvB)."""
    eigen = c is None
    c = c or client(timeout=120.0)
    peil = (peildatum or date.today()).isoformat()
    gezien: dict[str, Regeling] = {}
    try:
        for soort in soorten:
            start: int | None = 1
            van_soort: set[str] = set()
            while start:
                pagina, start = _sru_bladzijde(c, soort, peil, start, per_pagina, van_soort)
                van_soort |= {reg.id for reg in pagina}
                for reg in pagina:
                    gezien.setdefault(reg.id, reg)
    finally:
        if eigen:
            c.close()
    return sorted(gezien.values(), key=lambda x: x.id)


def geldende_toestand(wet_id: str, c, peildatum: date | None = None) -> Regeling:
    """De nu geldende toestand van één regeling, uit dezelfde zoekdienst als `geldende`."""
    peil = (peildatum or date.today()).isoformat()
    r = c.get(SRU, headers={"Accept": "application/xml"}, params={
        "operation": "searchRetrieve", "version": "2.0", "x-connection": "BWB", "maximumRecords": 10,
        "query": f"dcterms.identifier=={wet_id} and overheidbwb.geldigheidsdatum=={peil}"})
    if r.status_code != 406 or b"searchRetrieveResponse" not in r.content[:2000]:  # zie `_sru_bladzijde`
        r.raise_for_status()
    regeling = next((x for x in parse_sru(r.content)[0] if x.id == wet_id), None)
    if regeling is None:
        raise RuntimeError(f"BWB-zoekdienst: geen geldende toestand van {wet_id} op {peil}")
    return regeling


def haal_toestand(url: str, wet_id: str, c=None) -> Geparseerd:
    eigen = c is None
    c = c or client(timeout=120.0)
    try:
        r = c.get(url)
        r.raise_for_status()
    finally:
        if eigen:
            c.close()
    return parse(r.content, wet_id, f"{BASIS}/{wet_id}/")


def afkorting(wet_id: str, c=None) -> str | None:
    """Officiële afkorting uit de kop van het WTI-bestand, of None."""
    eigen = c is None
    c = c or client(timeout=60.0)
    kop = b""
    try:
        with c.stream("GET", f"{REPOSITORY}/{wet_id}/{wet_id}.WTI") as r:
            if r.status_code != 200:
                return None
            for stuk in r.iter_bytes():
                kop += stuk
                if b"</afkortingen>" in kop or b"<citeertitel" in kop or len(kop) > 16384:
                    break
    except Exception:  # alleen een gemak; de wet zelf komt er ook zonder
        return None
    finally:
        if eigen:
            c.close()
    m = re.search(rb"<afkorting>([^<]{1,60})</afkorting>", kop)
    return m.group(1).decode("utf-8", "replace").strip() if m else None

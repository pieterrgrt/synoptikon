"""Stelsels zonder bron: wat eraan te doen is, en bronnen die de beheerder zelf aandraagt (#365, /dekking?hulp=…).

De inventaris (importers/bronnen_wereld.py) zegt per stelsel waarom er geen bron is; hier staat wat daaruit volgt voor
wie wil helpen. Een stelsel dat intussen een importer of een plan heeft, valt vanzelf weg. Een nieuw stelsel zonder bron
dat hier nog niet staat, komt onder `zoeken`.

Een aangedragen bron is alleen een verwijzing: de server haalt het adres niet op."""
from __future__ import annotations

import re
from datetime import date
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import BronTip

# Soort → (naam, uitleg); vertaald bij het tonen. De eerste drie zijn iets voor een mens.
SOORTEN = {
    "openen": ("Zelf openen", "De site weert onze server, maar opent waarschijnlijk wel in een gewone browser. Lees daar eerst of hergebruik mag."),
    "sleutel": ("Sleutel aanvragen", "De tekst is er wel, maar pas met een account of sleutel."),
    "toestemming": ("Toestemming vragen", "De site verbiedt hergebruik of automatisch ophalen. Zelf downloaden lost dat niet op."),
    "scan": ("Alleen scans", "De tekst is niet betrouwbaar uit het bestand te lezen."),
    "storing": ("Storing of niets vindbaar", "De site was niet bereikbaar, had een ongeldig certificaat of toonde geen wetten. Later opnieuw proberen."),
    "zoeken": ("Geen open bron gevonden", "Een andere bron is hier welkom."),
    "selectie": ("Blijft een selectie", "Automatisch inlezen geeft hier geen volledig register. Een hele wet zelf toevoegen kan wel."),
}
HULP = ("openen", "sleutel", "toestemming")

_CODES = {
    "openen": "HU IS SG UA MD GG IM AE IQ IR KG TD CU GT AZ AU-NSW AU-ACT CA-NB CA-NS CA-NU CA-YT US-AL US-ID US-IL US-MA "
              "US-MI US-NE US-NV US-NH US-NJ US-NM US-NC US-OH US-OR US-RI US-WI",
    "sleutel": "KR US-NY BA MK",
    "toestemming": "CY ME KZ CN BH CO SR BB KN TV KE UG MW LS SZ MR TG AU-VIC CA-BC CA-PE US-AK US-OK US-PR",
    "scan": "AG GY CM GM LR SO LA MM LK OHADA",
    "storing": "IN BD AF SA KW JO TN SD SS CI NE MZ BW ST VE PY HT GD TT VC PG CA-AB CA-NT",
}
SOORT = {code: soort for soort, codes in _CODES.items() for code in codes.split()}

# Het adres uit de inventaris werkt hier niet zonder www of met https (verbinding nagegaan op 23-12-2026).
_ADRES = {
    "CO": "http://www.secretariasenado.gov.co", "CU": "https://www.gacetaoficial.gob.cu", "KI": "https://www.parliament.gov.ki",
    "KP": "http://www.naenara.com.kp", "LA": "https://www.laoofficialgazette.gov.la", "NE": "https://www.gouv.ne",
    "TN": "http://www.legislation.tn", "VE": "http://www.gacetaoficial.gob.ve",
    "US-GA": "https://www.legis.ga.gov", "US-ID": "http://www.legislature.idaho.gov", "US-TN": "http://www.capitol.tn.gov",
}

_DOMEIN = re.compile(r"\b(?:[a-z0-9-]+\.)+[a-z]{2,}\b(?:/[\w./-]*)?")


def soort(code: str) -> str:
    return SOORT.get(code, "zoeken")


def hulp_soort(code: str) -> str:
    """De groep op /dekking?hulp=… waar dit stelsel staat: een stelsel met een bron staat onder `selectie`."""
    from ..importers import bronnen_wereld

    b = bronnen_wereld.per_code().get(code)
    return soort(code) if b is None or bronnen_wereld.status(b) == "geen_bron" else "selectie"


def kan_helpen(db: Session, code: str) -> bool:
    """Een stelsel zonder bron of waarvan alleen een selectie staat: daar mag de beheerder een bron aandragen."""
    from ..importers import bronnen_wereld
    from ..models import Dekking

    b = bronnen_wereld.per_code().get(code)
    if b is None:
        return False
    d = db.get(Dekking, code)
    return bronnen_wereld.status(b) == "geen_bron" or (d is not None and d.methode == "selectie")


def site(code: str, bron: str | None) -> str | None:
    """Het adres van de eerste site die de inventaris noemt ("Laws of X (laws.gov.x)")."""
    if code in _ADRES:
        return _ADRES[code]
    m = _DOMEIN.search(bron or "")
    return f"https://{m.group(0).rstrip('./')}" if m else None


def groepen(regels: list) -> dict[str, list]:
    """Regels van het wereldoverzicht (dekking.wereld) zonder bron of met alleen een selectie, per soort en op naam. Lege soorten vallen weg."""
    uit: dict[str, list] = {s: [] for s in SOORTEN}
    for r in regels:
        if r.status == "geen_bron":
            uit[soort(r.code)].append(r)
        elif r.meting is not None and r.meting.methode == "selectie" and r.status == "importer":
            uit["selectie"].append(r)  # er is wel een importer, maar die leest niet het hele register (#516)
    return {s: sorted(rs, key=lambda r: r.naam) for s, rs in uit.items() if rs}


def tips(db: Session) -> dict[str, list[BronTip]]:
    uit: dict[str, list[BronTip]] = {}
    for t in db.scalars(select(BronTip).order_by(BronTip.id)):
        uit.setdefault(t.stelsel_code, []).append(t)
    return uit


def lees_url(url: str) -> str | None:
    """Een gewoon webadres zonder inloggegevens, of None."""
    url = url.strip()
    if "://" not in url:
        url = f"https://{url}"
    try:
        d = urlsplit(url)
        goed = d.scheme in ("http", "https") and re.search(r"\w\.\w", d.hostname or "") and d.username is None and d.port != 0
    except ValueError:  # ook bij een onmogelijke poort
        return None
    return url if goed and len(url) <= 1000 and not re.search(r"\s", url) else None


def draag_aan(db: Session, code: str, url: str, naam: str, versie: str, voorwaarden: str) -> bool:
    """Bewaart een bron; False als het adres of de datum niet klopt. Hetzelfde adres bij een stelsel: bijwerken."""
    adres = lees_url(url)
    try:
        datum = date.fromisoformat(versie) if versie.strip() else None
    except ValueError:
        return False
    if adres is None:
        return False
    t = db.scalar(select(BronTip).where(BronTip.stelsel_code == code, BronTip.url == adres))
    if t is None:
        t = BronTip(stelsel_code=code, url=adres)
        db.add(t)
    t.naam, t.versie, t.voorwaarden = naam.strip()[:300] or None, datum, voorwaarden.strip()[:2000] or None
    db.commit()
    return True

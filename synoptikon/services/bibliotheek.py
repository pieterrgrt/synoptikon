"""Wat er aan wetteksten in de kast staat: de bibliotheek, per rechtsfamilie en per stelsel.

Dit voedt het overzicht op de hoofdpagina (`templates/_bibliotheek.html`): een boekenkast met een schap per
rechtsfamilie en een rug per wet, en een wereldkaart waarin elk stelsel getint is naar hoeveel ervan is opgeslagen.

Twee dingen om in het oog te houden.

* **De verdeling is extreem scheef.** EU 17.589 wetten tegenover 31 voor de hele Romaanse familie, terwijl Frankrijk
  met 3 wetten meer artikelen heeft dan Nederland met 642. Daarom is de maat **artikelen**, niet wetten, en loopt de
  breedte van een rug met de *wortel* van het aantal artikelen: anders is één rug het hele schap en zijn de andere
  onzichtbaar.
* **EU-wetten staan er in meer talen.** `Wettekst.wet_id` zonder punt is de hoofdversie, met punt (`12016E.nl`) een
  taalvariant van dezelfde handeling. Die tellen niet mee, anders staan de drie verdragen er zesmaal in.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import verborgen
from ..i18n import _, vt
from ..models import RECHTSFAMILIES, Dekking, Stelsel, Wettekst, WettekstArtikel
from .artikelen import wet_kort

# Zoveel ruggen per schap; wat er niet op past wordt één '+ N meer'-rug.
RUGGEN = 14
# De grootste wetten op de hoofdpagina, over alle stelsels heen.
GROOTSTE = 8
# Zoveel wetten per stelsel in het paneel dat de kaart opent.
TOP_PER_LAND = 6
# Vanaf deze dekking (aanwezig / totaal, gemeten tegen een register of de beste bron) geldt een stelsel als volledig.
VOLLEDIG_VANAF = 0.9
GEMETEN = ("register", "beste_bron")


def bepaal_stand(artikelen: int, methode: str | None, aanwezig: int = 0, totaal: int = 0) -> str:
    """`volledig` · `kernwetten` · `leeg`, afgeleid uit de dekkingsmeting (`models.Dekking`).

    Volledig: gemeten tegen een register of de beste bron en minstens `VOLLEDIG_VANAF` aanwezig. Kernwetten: wel tekst,
    maar een eigen selectie, minder dan die drempel of nog geen meting. Leeg: geen tekst."""
    if artikelen <= 0:
        return "leeg"
    if methode in GEMETEN and totaal and aanwezig / totaal >= VOLLEDIG_VANAF:
        return "volledig"
    return "kernwetten"


def _hoofdversies():
    """Alleen de hoofdversie van een wet: EU-taalvarianten (`12016E.nl`) zijn dezelfde handeling."""
    return (Wettekst.stelsel_code != "EU") | ~Wettekst.wet_id.like("%.%")


@dataclass
class Rug:
    """Eén wet in de kast."""

    stelsel: str
    wet_id: str
    naam: str          # de afkorting als die er is, anders de titel
    titel: str
    artikelen: int
    wettekst_id: int
    breedte: float = 0.0   # breedte van de rug in rem, door `_bouw` gezet

    @property
    def url(self) -> str:
        return f"/wetteksten/{self.wettekst_id}"


@dataclass
class Schap:
    """Eén rechtsfamilie."""

    sleutel: str
    naam_nl: str
    omschrijving_nl: str
    stelsels: list[str] = field(default_factory=list)
    wetten: int = 0
    artikelen: int = 0
    ruggen: list[Rug] = field(default_factory=list)

    # Vertaald bij het weergeven, niet bij het bouwen: het overzicht blijft tien minuten in de cache staan en wordt
    # gedeeld door bezoekers met verschillende interfacetalen.
    @property
    def naam(self) -> str:
        return _(self.naam_nl)

    @property
    def omschrijving(self) -> str:
        return _(self.omschrijving_nl)

    @property
    def rest(self) -> int:
        """Wetten die niet als rug op het schap passen."""
        return max(0, self.wetten - len(self.ruggen))


@dataclass
class Land:
    """Eén stelsel, voor de wereldkaart en de legenda."""

    code: str
    naam: str
    familie: str | None
    familie_naam: str
    wetten: int
    artikelen: int
    tint: float = 0.0      # hoe vol op de kaart, 0..1
    stand: str = "leeg"    # volledig · kernwetten · leeg (`bepaal_stand`)
    procent: float | None = None   # dekking uit de meting, alleen bij een gemeten methode
    methode: str | None = None
    aanwezig: int = 0
    totaal: int = 0
    top: list[Rug] = field(default_factory=list)   # de grootste wetten, voor het paneel op de kaart

    @property
    def leeg(self) -> bool:
        return self.artikelen == 0


@dataclass
class Overzicht:
    wetten: int = 0
    artikelen: int = 0
    stelsels: int = 0          # stelsels met tekst
    stelsels_totaal: int = 0
    volledig: int = 0          # stelsels per stand; samen met `leeg_aantal` het totaal
    kernwetten: int = 0
    leeg_aantal: int = 0
    schappen: list[Schap] = field(default_factory=list)
    landen: list[Land] = field(default_factory=list)
    grootste: list[Rug] = field(default_factory=list)

    @property
    def leeg(self) -> bool:
        return self.artikelen == 0

    # --- voor de bol (`static/js/bol.js`) en de Kast-figuur (`static/js/hairline/kast.js`) ---
    # Eigenschappen, geen velden: ze worden per weergave in de taal van de bezoeker opgemaakt.

    @property
    def landen_json(self) -> dict:
        """Per stelsel wat het paneel op de kaart toont."""
        return {l.code: dict(
            naam=vt(l.naam), familie=l.familie or "overig", familie_naam=_(RECHTSFAMILIES.get(l.familie or "", ("Overig", ""))[0]),
            wetten=l.wetten, artikelen=l.artikelen, tint=l.tint, stand=l.stand,
            procent=l.procent, aanwezig=l.aanwezig, totaal=l.totaal,
            top=[dict(naam=r.naam, titel=r.titel, artikelen=r.artikelen, url=r.url) for r in l.top],
        ) for l in self.landen}

    @property
    def families_json(self) -> dict:
        """Per rechtsfamilie haar naam en stelsels, gevulde eerst."""
        uit: dict[str, dict] = {}
        for l in self.landen:
            sleutel = l.familie or "overig"
            f = uit.setdefault(sleutel, dict(naam=_(RECHTSFAMILIES.get(sleutel, ("Overig", ""))[0]), stelsels=[]))
            f["stelsels"].append(l.code)
        return uit

    @property
    def kast_json(self) -> list[dict]:
        """Eén deel per gevulde rechtsfamilie, in de volgorde van de schappen."""
        return [dict(sleutel=s.sleutel, naam=s.naam, artikelen=s.artikelen, stelsels=len(s.stelsels))
                for s in self.schappen]


_cache: dict = {}  # per verborgen.nu(): de beheerder ziet andere stelsels dan de rest


def overzicht(db: Session, vernieuw: bool = False) -> Overzicht:
    """De hele bibliotheek in één keer. Tellen over 350.000 artikelen kost te veel voor elke paginaweergave, dus het
    blijft staan tot er een wet of artikel bijkomt (de hoogste id's) of na tien minuten — net als `stelselkeuze`."""
    bewaard = _cache.setdefault(verborgen.nu(), {})
    sleutel = (db.scalar(select(func.max(Wettekst.id))), db.scalar(select(func.max(WettekstArtikel.id))))
    if not vernieuw and bewaard.get("sleutel") == sleutel and time.monotonic() - bewaard.get("tijd", 0) < 600:
        return bewaard["waarde"]
    waarde = _bouw(db)
    bewaard.update(sleutel=sleutel, tijd=time.monotonic(), waarde=waarde)
    return waarde


def _bouw(db: Session) -> Overzicht:
    stelsels = {s.code: s for s in db.scalars(select(Stelsel)).all()}
    metingen = {d.stelsel_code: d for d in db.scalars(select(Dekking)).all()}

    # Per wet: hoeveel artikelen, en welke wettekst om naar te verwijzen.
    rijen = db.execute(
        select(Wettekst.stelsel_code, Wettekst.wet_id, Wettekst.wet, Wettekst.titel,
               func.min(Wettekst.id), func.count(WettekstArtikel.id))
        .join(WettekstArtikel, WettekstArtikel.wettekst_id == Wettekst.id)
        .where(_hoofdversies())
        .group_by(Wettekst.stelsel_code, Wettekst.wet_id)).all()

    per_stelsel: dict[str, list[Rug]] = {}
    for code, wet_id, wet, titel, wtid, n in rijen:
        naam = wet_kort(code, wet) or (titel or wet_id)
        per_stelsel.setdefault(code, []).append(
            Rug(stelsel=code, wet_id=wet_id, naam=naam, titel=titel or naam, artikelen=n, wettekst_id=wtid))

    uit = Overzicht(stelsels_totaal=len(stelsels))
    for code, ruggen in per_stelsel.items():
        uit.wetten += len(ruggen)
        uit.artikelen += sum(r.artikelen for r in ruggen)
    uit.stelsels = sum(1 for ruggen in per_stelsel.values() if ruggen)

    # Landen: alle stelsels, ook de lege — op de kaart zijn die een omtrek zonder vulling.
    for code, s in sorted(stelsels.items(), key=lambda kv: -sum(r.artikelen for r in per_stelsel.get(kv[0], []))):
        ruggen = per_stelsel.get(code, [])
        artikelen = sum(r.artikelen for r in ruggen)
        m = metingen.get(code)
        stand = bepaal_stand(artikelen, m.methode if m else None, m.aanwezig if m else 0, m.totaal if m else 0)
        uit.landen.append(Land(code=code, naam=s.naam, familie=s.familie, familie_naam=s.familie_naam,
                               wetten=len(ruggen), artikelen=artikelen, stand=stand,
                               procent=m.procent if m and m.methode in GEMETEN else None,
                               methode=m.methode if m else None,
                               aanwezig=m.aanwezig if m else 0, totaal=m.totaal if m else 0,
                               top=sorted(ruggen, key=lambda r: -r.artikelen)[:TOP_PER_LAND]))

    uit.volledig = sum(1 for l in uit.landen if l.stand == "volledig")
    uit.kernwetten = sum(1 for l in uit.landen if l.stand == "kernwetten")
    uit.leeg_aantal = sum(1 for l in uit.landen if l.stand == "leeg")

    # Schappen in de orde van de taxonomie, niet op grootte: een boekenkast is geen ranglijst.
    for sleutel, (naam, omschrijving) in RECHTSFAMILIES.items():
        codes = [c for c, s in stelsels.items() if s.familie == sleutel]
        ruggen = sorted((r for c in codes for r in per_stelsel.get(c, [])), key=lambda r: -r.artikelen)
        if not ruggen:
            continue
        uit.schappen.append(Schap(
            sleutel=sleutel, naam_nl=naam, omschrijving_nl=omschrijving,
            stelsels=[c for c in codes if per_stelsel.get(c)],
            wetten=len(ruggen), artikelen=sum(r.artikelen for r in ruggen), ruggen=ruggen[:RUGGEN]))

    alle = [r for rs in per_stelsel.values() for r in rs]
    uit.grootste = sorted(alle, key=lambda r: -r.artikelen)[:GROOTSTE]

    # Maten voor de weergave hier, niet in de template: die hoeft niet te rekenen.
    grootste_wet = max((r.artikelen for r in alle), default=0)
    for r in alle:
        r.breedte = rugbreedte(r.artikelen, grootste_wet)
    # De tint normeren op het grootste *land*, niet op de EU: die is supranationaal en staat op de kaart als ring
    # om de lidstaten, niet als gevuld land. Normeren op 147.301 EU-artikelen zou elk land te licht maken.
    grootste_land = max((l.artikelen for l in uit.landen if l.familie != "supranationaal"), default=0)
    for l in uit.landen:
        l.tint = tint(l.artikelen, grootste_land)
    return uit


# --- maten voor de weergave ---------------------------------------------------------------------------------------


def bol() -> dict:
    """De wereldbol: `{bron, eu, landen: {code: [[lon, lat, …], …]}, ankers}`, gebouwd door `scripts/bouw_wereldbol.py`.

    De browser haalt het bestand zelf op (`static/js/bol.js`); de server leest het alleen om te weten of het er is,
    en voor de tests. Ontbreekt het, dan laat de template de bol weg; de boekenkast werkt dan nog.
    """
    bestand = Path(__file__).resolve().parents[1] / "static" / "kaart" / "bol.json"
    try:
        return json.loads(bestand.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return dict(landen={})


@lru_cache(maxsize=1)
def bol_aanwezig() -> bool:
    return bool(bol().get("landen"))


def rugbreedte(artikelen: int, grootste: int, min_rem: float = 1.6, max_rem: float = 5.0) -> float:
    """De breedte van een rug in rem: met de wortel van het aantal artikelen, zodat de staart zichtbaar blijft.

    Code de commerce (7.254 artikelen) is 2.300 keer zo groot als een wet van 3 artikelen; lineair zou de kleine een
    haarlijn zijn. Met de wortel wordt dat een factor 49, en met de ondergrens erbij blijft elke rug leesbaar.
    """
    if artikelen <= 0 or grootste <= 0:
        return min_rem
    deel = (artikelen / grootste) ** 0.5
    return round(min_rem + (max_rem - min_rem) * deel, 2)


# Onder deze dekking is een land op papier niet meer van leeg te onderscheiden.
TINT_ONDER = 0.2


def tint(artikelen: int, grootste: int) -> float:
    """Hoe vol een land op de kaart is, 0..1, op de wortel. Precies 0 betekent: niets opgeslagen.

    Alles wat er wél is krijgt minstens `TINT_ONDER`: Engeland & Wales (595 artikelen naast Duitsland met 107.000)
    zou anders een tint van 0,07 krijgen en op de kaart niet te onderscheiden zijn van een leeg stelsel — terwijl
    juist dat onderscheid de kaart moet laten zien.
    """
    if artikelen <= 0 or grootste <= 0:
        return 0.0
    return round(max(TINT_ONDER, min(1.0, (artikelen / grootste) ** 0.5)), 3)

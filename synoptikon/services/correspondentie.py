"""Gegevens voor de artikelpagina, de themapagina en de knooppagina.

Alles leest uit de database en is per verzoek opgebouwd; de aantallen zijn
klein (honderden thema's, enkele duizenden knopen en bronnen), dus volledige
lijsten in het geheugen zijn eenvoudiger dan slimme SQL op nummerbereiken.
"""
from __future__ import annotations

import re
from collections import OrderedDict
from dataclasses import dataclass, field

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from ..i18n import rechtstaal
from ..models import AntwoordBron, Bron, Concordantie, Correspondentie, CorrespondentieArtikel, Systematiek, Uitspraak, Wettekst, WettekstArtikel
from . import uitspraken, wetboek
from .artikelen import REGELS, Plaatser, Ref, herken, kale_nummers, noemt_wet, plaatser, ref_bevat, ref_uit_bron, sleutel

FR_CODE_CIVIL = "LEGITEXT000006070721"


@dataclass
class Tekst:
    """De tekst van een artikel zoals Synoptikon hem kent: uit een bron of een geïmporteerde wet."""

    tekst: str
    opschrift: str | None
    herkomst: str  # "bron" | "wettekst"
    url: str  # interne link
    officieel: str | None = None  # externe link


@dataclass
class Lid:
    """Eén artikel (of leading case) binnen een thema, verrijkt voor weergave."""

    artikel: CorrespondentieArtikel
    pad: list = field(default_factory=list)
    tekst: Tekst | None = None

    @property
    def ref(self) -> Ref:
        return self.artikel.ref

    @property
    def naam(self) -> str:
        return self.artikel.uitspraak.citatie if self.artikel.uitspraak else self.ref.citeer


class Context:
    """Per verzoek: plaatsers per stelsel en een index van wetsbronnen."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self._plaatsers: dict[tuple[str, str | None], Plaatser] = {}
        self._bronnen: dict[tuple, list[Bron]] | None = None
        self._zaakpaden: dict[str, dict[str, list[list]]] = {}

    def zaakpaden(self, u: Uitspraak) -> list[list]:
        """De plaatsen van een leading case in de systematiek: per blad `zaak:<citatie>` het pad tot het leerstuk."""
        if u.stelsel_code not in self._zaakpaden:
            per_zaak = self._zaakpaden[u.stelsel_code] = {}
            for k in self.db.scalars(select(Systematiek).where(Systematiek.stelsel_code == u.stelsel_code, Systematiek.bereik.like("zaak:%"))
                                     .order_by(Systematiek.id)):
                per_zaak.setdefault(uitspraken.normaliseer(k.zaak), []).append(k.pad()[:-1])
        per_zaak = self._zaakpaden[u.stelsel_code]
        return [pad for s in sorted(uitspraken.sleutels(u)) for pad in per_zaak.get(s, [])]

    def paden(self, a: CorrespondentieArtikel) -> list[list]:
        """Waar een lid in de systematiek staat: een artikel op één plaats, een zaak bij elk leerstuk dat zij draagt."""
        if a.uitspraak is not None:
            return self.zaakpaden(a.uitspraak)
        return [self.plaatser(a.stelsel_code, a.wet).pad(a.nummer)] if a.nummer else []

    def plaatser(self, stelsel: str, wet: str | None = None) -> Plaatser:
        if (stelsel, wet) not in self._plaatsers:
            # De knopen één keer per stelsel laden, ook als er plaatsers voor meer wetten van dat stelsel nodig zijn.
            knopen = next((p.alle for (st, _w), p in self._plaatsers.items() if st == stelsel), None)
            self._plaatsers[(stelsel, wet)] = plaatser(self.db, stelsel, wet, knopen)
        return self._plaatsers[(stelsel, wet)]

    def pad(self, ref: Ref) -> list:
        if ref.nummer is None:
            return []
        return self.plaatser(ref.stelsel, ref.wet).pad(ref.nummer)

    def bronnen_voor(self, stelsel: str, nummer: str, wet: str | None = None) -> list[Bron]:
        if self._bronnen is None:
            self._bronnen = {}
            for b in self.db.scalars(select(Bron).where(Bron.soort == "wet")).all():
                r = ref_uit_bron(b)
                if r:
                    self._bronnen.setdefault((r.stelsel, r.wet, r.nummer), []).append(b)
        return self._bronnen.get((stelsel, wet, nummer), [])

    def tekst(self, ref: Ref) -> Tekst | None:
        """De tekst van een artikel: een zelf bewaarde wetsbron gaat voor, maar niet in de verkeerde taal.

        Staat er een bron in een andere taal dan de rechtstaal terwijl de wettekst er wél in die taal is, dan wint de
        wettekst: anders leert iemand met rechtstaal Duits art. 49 AEUV uit een Nederlandse bron die er een keer bij
        is bewaard. Een tekst zonder taal (de nationale wetten) telt als passend.
        """
        if ref.nummer is None:
            return None
        t = rechtstaal()
        bronnen = [b for b in self.bronnen_voor(ref.stelsel, ref.nummer, ref.wet) if b.tekst and b.is_geldig]

        def uit_bron(b: Bron) -> Tekst:
            return Tekst(b.tekst, b.titel, "bron", f"/bronnen/{b.id}", b.url)

        for b in bronnen:
            if (b.taal or t) == t:
                return uit_bron(b)
        wa = wettekst_artikel(self.db, ref)
        if wa and wa.tekst and (wa.wettekst.taal or t) == t:
            return Tekst(wa.tekst, wa.opschrift, "wettekst", f"/wetteksten/{wa.wettekst_id}#{wa.nummer}", wa.wettekst.bron_url)
        if bronnen:
            return uit_bron(bronnen[0])
        if wa:
            return Tekst(wa.tekst, wa.opschrift, "wettekst", f"/wetteksten/{wa.wettekst_id}#{wa.nummer}", wa.wettekst.bron_url)
        return None

    def lid(self, a: CorrespondentieArtikel) -> Lid:
        if a.uitspraak is not None:
            return Lid(a, next(iter(self.zaakpaden(a.uitspraak)), []))
        return Lid(a, self.pad(a.ref), self.tekst(a.ref))


def _zelfde_wet(wet: str):
    """De afkorting zonder op hoofdletters te letten: de BWB schrijft "GW" en "FW", men citeert "Gw" en "Fw"."""
    return or_(Wettekst.wet == wet, func.lower(Wettekst.wet) == wet.lower())


def wettekst_artikel(db: Session, ref: Ref) -> WettekstArtikel | None:
    """Het artikel uit de meest recent geïmporteerde versie van de passende wet.

    Een wettekst draagt de afkorting waaronder ze geciteerd wordt (`Wettekst.wet`,
    None voor de hoofdcodificatie); de hoofdcodificatie kan uit meer wetteksten
    bestaan (de boeken van het BW, NL en BE). Oudere imports zonder afkorting
    tellen als hoofdcodificatie.
    """
    if ref.nummer is None:
        return None
    q = select(WettekstArtikel).join(Wettekst).where(Wettekst.stelsel_code == ref.stelsel, WettekstArtikel.nummer == ref.nummer)
    q = q.where(_zelfde_wet(ref.wet)) if ref.wet else q.where(Wettekst.wet.is_(None))
    if ref.stelsel == "FR" and not ref.wet:
        q = q.where(Wettekst.wet_id == FR_CODE_CIVIL)
    if ref.stelsel == "EU":
        # De verdragen staan er in zes talen: die van de rechtstaal (standaard de interface), anders Duits
        # (de taal van de rest van de EU-teksten).
        t = rechtstaal()
        return db.scalars(q.order_by((Wettekst.taal == t).desc(), (Wettekst.taal == "de").desc(), Wettekst.opgehaald.desc(),
                                     Wettekst.id.desc())).first()
    # Zonder afkorting: de hoofdcodificatie (`kern`) vóór een later opgehaalde bulkwet met hetzelfde nummer.
    eerst = () if ref.wet else (Wettekst.kern.desc(),)
    return db.scalars(q.order_by(*eerst, Wettekst.opgehaald.desc(), Wettekst.id.desc())).first()


def taalversies(db: Session, ref: Ref) -> list[WettekstArtikel]:
    """Hetzelfde EU-artikel in elke ingelezen taal (één per taal, de laatst opgehaalde), in de volgorde nl de fr it en es."""
    if ref.stelsel != "EU" or ref.nummer is None or not ref.wet:
        return []
    q = (select(WettekstArtikel).join(Wettekst).where(Wettekst.stelsel_code == "EU", _zelfde_wet(ref.wet), WettekstArtikel.nummer == ref.nummer)
         .options(selectinload(WettekstArtikel.wettekst)).order_by(Wettekst.opgehaald.desc()))
    per_taal: dict[str, WettekstArtikel] = {}
    for wa in db.scalars(q):
        per_taal.setdefault(wa.wettekst.taal or "de", wa)
    orde = ["nl", "de", "fr", "it", "en", "es"]
    return sorted(per_taal.values(), key=lambda wa: orde.index(wa.wettekst.taal) if wa.wettekst.taal in orde else 9)


def zoek_artikel(db: Session, q: str, stelsel: str | None = None, stelsels: list[str] | None = None) -> list[tuple[Ref, WettekstArtikel | None]]:
    """Artikelen die bij de invoer passen, met hun tekst als die geïmporteerd is.

    Noemt de invoer geen wet ("929", "art. 1101", "L217-3"), dan tellen ook alle
    geïmporteerde wetten mee waarin dat nummer bestaat. Zijn er meer kandidaten,
    dan vallen de verwijzingen af naar een wet waarvan de tekst er wel is maar
    het artikel niet (§ 1337 BGB is vervallen). `stelsels` beperkt tot die stelsels (None of leeg = alle).
    """
    uit = [(r, wettekst_artikel(db, r)) for r in herken(q, stelsel) if not stelsels or r.stelsel in stelsels]
    if not noemt_wet(q) and (nummers := kale_nummers(q)):
        # "art. 1469 bis" is niet art. 1469 C. civ.
        uit = [(r, wa) for r, wa in uit if r.nummer in nummers]
        if "§" in q and not stelsel:
            stelsel = "DE"
        gezien = {(r.stelsel, r.wet, r.nummer) for r, _ in uit}
        # Een kaal nummer zoeken we alleen in de wetten uit het register, niet in alle 6.000 Duitse wetten (§ 1 staat overal).
        stmt = select(WettekstArtikel).join(Wettekst).where(WettekstArtikel.nummer.in_(nummers), Wettekst.kern.is_(True)).options(selectinload(WettekstArtikel.wettekst))
        if stelsel:
            stmt = stmt.where(Wettekst.stelsel_code == stelsel)
        elif stelsels:
            stmt = stmt.where(Wettekst.stelsel_code.in_(stelsels))
        extra = []
        for wa in db.scalars(stmt.order_by(Wettekst.opgehaald.desc())).all():
            w = wa.wettekst
            if w.stelsel_code == "FR" and not w.wet and w.wet_id != FR_CODE_CIVIL:
                continue
            r = wetboek.ref(w, wa.nummer)
            if (r.stelsel, r.wet, r.nummer) not in gezien:
                gezien.add((r.stelsel, r.wet, r.nummer))
                extra.append((r, wa))
        orde = list(REGELS)
        extra.sort(key=lambda p: (orde.index(p[0].stelsel) if p[0].stelsel in orde else 99, p[0].wet is not None, p[0].wet or ""))
        uit += extra
    if len(uit) > 1 and any(wa for _, wa in uit):
        def met_tekst(r: Ref) -> bool:
            wet = _zelfde_wet(r.wet) if r.wet else Wettekst.wet.is_(None)
            return db.scalar(select(Wettekst.id).where(Wettekst.stelsel_code == r.stelsel, wet).limit(1)) is not None

        uit = [(r, wa) for r, wa in uit if wa or not met_tekst(r)]
    return [(wetboek.met_stijl(r, wa) if wa else r, wa) for r, wa in uit]


def alle_correspondenties(db: Session) -> list[Correspondentie]:
    return list(
        db.scalars(select(Correspondentie).options(selectinload(Correspondentie.artikelen).selectinload(CorrespondentieArtikel.uitspraak)).order_by(Correspondentie.rechtsgebied, Correspondentie.titel)).all()
    )


def thema_s_voor(db: Session, stelsel: str, nummer: str, wet: str | None = None) -> list[tuple[Correspondentie, list[CorrespondentieArtikel]]]:
    """Thema's waarin dit artikel staat, met de leden die het (ook via een bereik) dekken."""
    uit = []
    for c in alle_correspondenties(db):
        eigen = [a for a in c.artikelen if ref_bevat(a.ref, stelsel, nummer, wet)]
        if eigen:
            uit.append((c, eigen))
    return uit


def per_stelsel(ctx: Context, c: Correspondentie, codes: list[str], behalve: CorrespondentieArtikel | None = None) -> "OrderedDict[str, list[Lid]]":
    kolommen: OrderedDict[str, list[Lid]] = OrderedDict((code, []) for code in codes)
    for a in c.artikelen:
        if a is behalve:
            continue
        kolommen.setdefault(a.stelsel_code, []).append(ctx.lid(a))
    return kolommen


def concordanties_voor(db: Session, stelsel: str, nummer: str) -> list[Concordantie]:
    patroon = re.compile(rf"(?<![\d:\-]){re.escape(nummer)}(?![\d\-a-z])")
    return [c for c in db.scalars(select(Concordantie).where(Concordantie.stelsel_code == stelsel)).all() if patroon.search(c.oud) or (c.nieuw and patroon.search(c.nieuw))]


def gebruik(ctx: Context, ref: Ref) -> list[AntwoordBron]:
    """Koppelingen bron → vraag voor dit artikel (via de wetsbronnen)."""
    uit: list[AntwoordBron] = []
    for b in ctx.bronnen_voor(ref.stelsel, ref.nummer, ref.wet) if ref.nummer else []:
        uit.extend(b.antwoorden)
    return uit


# --- knopen ---------------------------------------------------------------------


@dataclass
class Tegenhanger:
    """Een plaats in een ander stelsel waar artikelen uit een knoop naartoe wijzen."""

    pad: list
    thema_s: list[Correspondentie] = field(default_factory=list)
    leden: list[Lid] = field(default_factory=list)


def leden_in_knoop(ctx: Context, knoop: Systematiek) -> list[tuple[Correspondentie, CorrespondentieArtikel]]:
    """Correspondentieleden van dit stelsel waarvan het artikel onder deze knoop valt (ook via de wetten eronder)."""
    uit = []
    for c in alle_correspondenties(ctx.db):
        for a in c.artikelen:
            if a.stelsel_code == knoop.stelsel_code and any(knoop in pad for pad in ctx.paden(a)):
                uit.append((c, a))
    return uit


def tegenhangers(ctx: Context, knoop: Systematiek, codes: list[str]) -> "OrderedDict[str, list[Tegenhanger]]":
    """Per ander stelsel: de diepste knopen waarin de corresponderende artikelen staan.

    Zo zie je dat BW Boek 3 Titel 4 Afdeling 2 in DE uiteenvalt over het
    Sachenrecht (§§ 929 ff.) en het Schuldrecht (§ 433, § 812), en in FR in
    het contractenrecht (art. 1196) terechtkomt.
    """
    gezien: set[tuple[int, int]] = set()
    uit: OrderedDict[str, OrderedDict] = OrderedDict((code, OrderedDict()) for code in codes if code != knoop.stelsel_code)
    for c, _eigen in leden_in_knoop(ctx, knoop):
        for a in c.artikelen:
            if a.stelsel_code == knoop.stelsel_code or a.stelsel_code not in uit or (c.id, a.id) in gezien:
                continue
            gezien.add((c.id, a.id))
            lid = ctx.lid(a)
            sleutel_ = lid.pad[-1].id if lid.pad else ("los", a.wet or "", a.nummer is None and a.uitspraak is None)
            t = uit[a.stelsel_code].setdefault(sleutel_, Tegenhanger(lid.pad))
            if c not in t.thema_s:
                t.thema_s.append(c)
            t.leden.append(lid)
    resultaat: OrderedDict[str, list[Tegenhanger]] = OrderedDict()
    for code, groepen in uit.items():
        lijst = list(groepen.values())
        lijst.sort(key=lambda t: _padsleutel(code, t))
        resultaat[code] = lijst
    return resultaat


def _padsleutel(stelsel: str, t: Tegenhanger) -> tuple:
    nummers = [l.artikel.nummer for l in t.leden if l.artikel.nummer]
    sleutels = [sleutel(stelsel, n) for n in nummers]
    sleutels = [s for s in sleutels if s is not None]
    return (0 if t.pad else 1, min(sleutels) if sleutels else ())


def tellingen(ctx: Context, stelsel: str) -> dict[int, int]:
    """Aantal thema's per knoop (inclusief onderliggende knopen), voor de boomweergave."""
    per_knoop: dict[int, set[int]] = {}
    for c in alle_correspondenties(ctx.db):
        for a in c.artikelen:
            if a.stelsel_code == stelsel:
                for k in (k for pad in ctx.paden(a) for k in pad):
                    per_knoop.setdefault(k.id, set()).add(c.id)
    return {k: len(v) for k, v in per_knoop.items()}

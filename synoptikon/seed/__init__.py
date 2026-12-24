"""Voorbeeldinhoud: stelsels, systematiek, twee uitgewerkte vragen, begrippen, concordanties, omzettingstabel.

De wetteksten zijn de geldende officiële teksten zoals gepubliceerd op
wetten.overheid.nl, gesetze-im-internet.de, legifrance.gouv.fr en EUR-Lex;
versiedatum en link staan bij elke bron. Rechtspraak is beperkt tot de
kernoverweging; dat staat in `opmerking`. Vertalingen zijn eigen werk-
vertalingen (herkomst "eigen") en als zodanig gemarkeerd.
"""
from __future__ import annotations

from datetime import date

from sqlalchemy import select, update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session, selectinload

from ..models import (
    Antwoord,
    AntwoordBron,
    Begrip,
    BegripRelatie,
    Bron,
    Concordantie,
    Correspondentie,
    CorrespondentieArtikel,
    Stelsel,
    Systematiek,
    Vertaling,
    Vraag,
    VraagBegrip,
)
from ..services import leading_cases as zaken
from . import data_eigendom, data_precontractueel
from .correspondenties import CORRESPONDENTIES
from .nagekeken import NAGEKEKEN
from .stelsels import CONCORDANTIES, SOORT, STELSELS, SYSTEMATIEK, VERVALLEN
from .systematiek_fr import HERNOEMD


def _stelsels(db: Session) -> None:
    """Nieuwe stelsels erbij; bestaande zonder rechtsfamilie (van vóór de indeling in families)
    krijgen familie, volgorde, naam en toelichting uit de seed en worden aangezet."""
    for i, (code, naam, taal, toelichting, actief, familie) in enumerate(STELSELS):
        s = db.get(Stelsel, code)
        if s is None:
            db.add(Stelsel(code=code, naam=naam, taal=taal, volgorde=(i + 1) * 10, actief=actief, toelichting=toelichting, familie=familie, soort=SOORT.get(code)))
        elif s.familie is None:
            s.familie, s.volgorde, s.naam, s.toelichting, s.actief = familie, (i + 1) * 10, naam, toelichting, actief
    db.flush()


def ontbrekende_stelsels(db: Session) -> list[str]:
    """Stelsels uit de seed die nog geen rij hebben, en de toelichting van bestaande rijen gelijk aan de seed.

    De toelichting zegt welke wetten er zijn en is in de app niet te wijzigen; zonder bijwerken bleef er "geen bron
    bereikbaar" staan bij een stelsel dat inmiddels een importer heeft. De vertalingen uit de seed gaan mee. De andere velden van een bestaande rij blijven.

    Loopt bij elke start (db.init_db): zonder rij weigert de database elke wettekst van een nieuw stelsel
    (FOREIGN KEY constraint failed) en komt een nieuwe importer nooit in de nachtronde binnen.
    """
    bestaand = dict(db.execute(select(Stelsel.code, Stelsel.toelichting)).all())
    nieuw = []
    teksten = set()  # nieuwe of gewijzigde toelichtingen: daar horen nieuwe vertalingen bij (gekoppeld aan de tekst)
    for i, (code, naam, taal, toelichting, actief, familie) in enumerate(STELSELS):
        if bestaand.get(code) != toelichting:
            teksten.add(toelichting)
        if code not in bestaand:
            # Webapp en nachttaak kunnen tegelijk starten: wie tweede is, slaat de rij over.
            db.execute(insert(Stelsel).values(
                code=code, naam=naam, taal=taal, volgorde=(i + 1) * 10, actief=actief, toelichting=toelichting,
                familie=familie, soort=SOORT.get(code)).on_conflict_do_nothing())
            nieuw.append(code)
        elif bestaand[code] != toelichting:
            db.execute(update(Stelsel).where(Stelsel.code == code).values(toelichting=toelichting))
    if teksten:
        from ..services.vertalen import laad_seed

        laad_seed(db, teksten)
    return nieuw


def _systematiek(db: Session) -> dict[str, Systematiek]:
    """Legt de systematiekbomen aan of werkt ze bij.

    Knopen worden op code herkend; label, bereik, ouder en volgorde volgen de
    seed, zodat een bestaande database bij een nieuwe `synoptikon seed` de
    volledige boom krijgt. Zelf toegevoegde knopen (andere codes) blijven
    staan, net als de bronnen die aan een knoop hangen.
    """
    index: dict[str, Systematiek] = {k.code: k for k in db.scalars(select(Systematiek)).all()}
    for oud, nieuw in HERNOEMD.items():
        if oud in index and nieuw not in index:
            index[nieuw] = index.pop(oud)
            index[nieuw].code = nieuw

    for code, knopen in SYSTEMATIEK.items():
        _voeg_knopen_toe(db, index, code, knopen, None, None)
    db.flush()
    _ruim_vervallen_op(db, index)
    return index


def _voeg_knopen_toe(db: Session, index: dict[str, Systematiek], code: str, knopen: list, parent: Systematiek | None, wet: str | None) -> None:
    for i, (kcode, label, bereik, kinderen, *eigen_wet) in enumerate(knopen):
        knoop = index.get(kcode)
        if knoop is None:
            knoop = Systematiek(stelsel_code=code, code=kcode)
            db.add(knoop)
            index[kcode] = knoop
        knoop.parent, knoop.label, knoop.bereik, knoop.volgorde = parent, label, bereik or None, (i + 1) * 10
        knoop.wet = eigen_wet[0] if eigen_wet else wet
        _voeg_knopen_toe(db, index, code, kinderen, knoop, knoop.wet)


def leerstukken(db: Session) -> None:
    """Alleen de takken *Leerstukken* (code eindigt op `-LEER`) aanleggen of bijwerken: onder hun bestaande rubriek, of
    als eigen rubriek (VS). De volgorde van de knopen ernaast volgt de seed, zodat de nieuwe tak op zijn plek komt."""
    index: dict[str, Systematiek] = {k.code: k for k in db.scalars(select(Systematiek).where(Systematiek.stelsel_code.in_(("EN", "US"))))}
    for stelsel in ("EN", "US"):
        rubrieken = SYSTEMATIEK[stelsel]
        for ouder, knopen in [(None, rubrieken), *((r[0], r[3]) for r in rubrieken if r[0] in index)]:
            takken = [k for k in knopen if k[0].endswith("-LEER")]
            if not takken:
                continue
            _voeg_knopen_toe(db, index, stelsel, takken, index[ouder] if ouder else None, None)
            for i, k in enumerate(knopen):
                if k[0] in index:
                    index[k[0]].volgorde = (i + 1) * 10
    db.flush()


def _ruim_vervallen_op(db: Session, index: dict[str, Systematiek]) -> None:
    from ..services.artikelen import Plaatser, ref_uit_bron

    weg = [index.pop(c) for c in VERVALLEN if c in index]
    if not weg:
        return
    weg_ids = {k.id for k in weg}
    for k in weg:
        for kind in list(k.kinderen):  # eigen knopen eronder: naar de ouder
            if kind.id not in weg_ids:
                kind.parent = k.parent
        knopen = [x for x in index.values() if x.stelsel_code == k.stelsel_code]
        for bron in list(k.bronnen):
            ref = ref_uit_bron(bron)
            pad = Plaatser(k.stelsel_code, knopen, ref.wet).pad(ref.nummer) if ref else []
            bron.systematiek = pad[-1] if pad else k.parent
    db.flush()
    for k in weg:
        db.delete(k)
    db.flush()


def _concordanties(db: Session) -> None:
    bestaand = {(c.stelsel_code, c.wet, c.oud) for c in db.scalars(select(Concordantie)).all()}
    for code, wet, oud, nieuw, datum, grond, toelichting in CONCORDANTIES:
        if (code, wet, oud) in bestaand:
            continue
        db.add(Concordantie(stelsel_code=code, wet=wet, oud=oud, nieuw=nieuw, datum=date.fromisoformat(datum) if datum else None, grond=grond, toelichting=toelichting))
    db.flush()


def _correspondenties(db: Session) -> None:
    """Thema's met corresponderende artikelen; aanvullend, nooit overschrijvend.

    Bestaande thema's (zelfde titel) krijgen alleen artikelen erbij die er nog
    niet in staan, zodat eigen aanpassingen blijven staan.
    """
    bestaand = set(db.scalars(select(Correspondentie.titel)))
    for spec in CORRESPONDENTIES:
        if spec["titel"] not in bestaand:
            db.add(Correspondentie(titel=spec["titel"], rechtsgebied=spec.get("rechtsgebied"), toelichting=spec.get("toelichting")))
    db.flush()
    zaken.zorg(db)
    for c, leden in thema_s_met_leden(db):
        c.artikelen.extend(leden)
    db.flush()
    markeer_nagekeken(db)


def markeer_nagekeken(db: Session) -> None:
    """Zet `geverifieerd` bij de leden uit `nagekeken.py` (idempotent; haalt nooit een vinkje weg)."""
    from ..services.artikelen import lees

    for c in db.scalars(select(Correspondentie).where(Correspondentie.titel.in_(NAGEKEKEN)).options(selectinload(Correspondentie.artikelen))):
        refs = {lees(stelsel, verwijzing) for stelsel, verwijzing in NAGEKEKEN[c.titel]}
        for a in c.artikelen:
            if a.uitspraak_id is None and a.ref in refs:
                a.geverifieerd = True
    db.flush()


def thema_s_met_leden(db: Session) -> list[tuple[Correspondentie, list[CorrespondentieArtikel]]]:
    """Per bestaand thema uit de seed de leden die er nog niet in staan (nog niet aan het thema gehangen).

    Een verwijzing `zaak:<citatie>` wijst naar een uitspraak uit `leading_cases.py`, de rest leest `artikelen.lees`."""
    from ..services.artikelen import Ref, lees

    ids: dict[tuple[str, str], int] = {}  # (stelsel, verwijzing) → uitspraak
    bestaand = {c.titel: c for c in db.scalars(select(Correspondentie).options(selectinload(Correspondentie.artikelen)))}
    uit = []
    for spec in CORRESPONDENTIES:
        c = bestaand.get(spec["titel"])
        if c is None:
            continue
        aanwezig = {(a.stelsel_code, a.wet, a.nummer, a.tot, a.uitspraak_id) for a in c.artikelen}
        leden = []
        for i, lid in enumerate(spec["artikelen"]):
            stelsel, verwijzing, rol, opmerking = (*lid, None, None)[:4]
            zaak = None
            if verwijzing.startswith(zaken.PREFIX):
                if (stelsel, verwijzing) not in ids:
                    u = zaken.vind(db, stelsel, verwijzing.removeprefix(zaken.PREFIX))
                    if u is None:
                        raise ValueError(f"Onbekende zaak in correspondentie {spec['titel']!r}: {stelsel} {verwijzing}")
                    ids[(stelsel, verwijzing)] = u.id
                zaak, ref = ids[(stelsel, verwijzing)], Ref(stelsel, None)
            else:
                ref = lees(stelsel, verwijzing)
            if ref is None:
                raise ValueError(f"Onleesbare verwijzing in correspondentie {spec['titel']!r}: {stelsel} {verwijzing}")
            if (stelsel, ref.wet, ref.nummer, ref.tot, zaak) in aanwezig:
                continue
            leden.append(CorrespondentieArtikel(
                stelsel_code=stelsel, wet=ref.wet, nummer=ref.nummer, tot=ref.tot, detail=ref.detail, uitspraak_id=zaak,
                rol=rol, opmerking=opmerking, volgorde=(i + 1) * 10))
        uit.append((c, leden))
    return uit


def _bron(db: Session, systematiek: dict[str, Systematiek], spec: dict) -> Bron:
    bestaand = db.scalar(select(Bron).where(Bron.stelsel_code == spec["stelsel"], Bron.citeertitel == spec["citeertitel"]))
    if bestaand:
        return bestaand
    b = Bron(
        stelsel_code=spec["stelsel"],
        soort=spec["soort"],
        citeertitel=spec["citeertitel"],
        titel=spec.get("titel"),
        tekst=spec.get("tekst"),
        taal=spec["taal"],
        vindplaats_type=spec.get("vindplaats_type"),
        vindplaats=spec.get("vindplaats"),
        url=spec.get("url"),
        geldig_van=date.fromisoformat(spec["geldig_van"]) if spec.get("geldig_van") else None,
        geldig_tot=date.fromisoformat(spec["geldig_tot"]) if spec.get("geldig_tot") else None,
        opmerking=spec.get("opmerking"),
        systematiek=systematiek.get(spec["systematiek"]) if spec.get("systematiek") else None,
    )
    for taal, tekst in (spec.get("vertalingen") or {}).items():
        b.vertalingen.append(Vertaling(taal=taal, tekst=tekst, herkomst="eigen"))
    db.add(b)
    db.flush()
    return b


def _begrip(db: Session, spec: dict) -> Begrip:
    bestaand = db.scalar(select(Begrip).where(Begrip.stelsel_code == spec["stelsel"], Begrip.term == spec["term"]))
    if bestaand:
        return bestaand
    g = Begrip(stelsel_code=spec["stelsel"], term=spec["term"], taal=spec["taal"], definitie=spec.get("definitie"), vindplaats=spec.get("vindplaats"))
    db.add(g)
    db.flush()
    return g


def _vraag(db: Session, systematiek: dict[str, Systematiek], spec: dict, overschrijf: bool) -> Vraag | None:
    bestaand = db.scalar(select(Vraag).where(Vraag.slug == spec["slug"]))
    if bestaand:
        if not overschrijf:
            return None
        db.delete(bestaand)
        db.flush()
    v = Vraag(slug=spec["slug"], titel=spec["titel"], omschrijving=spec.get("omschrijving"), rechtsgebied=spec.get("rechtsgebied"), tags=spec.get("tags"))
    db.add(v)
    for code, a_spec in spec["antwoorden"].items():
        a = Antwoord(stelsel_code=code, kern=a_spec.get("kern"), analyse=a_spec.get("analyse"))
        v.antwoorden.append(a)
        for i, b_spec in enumerate(a_spec.get("bronnen", [])):
            b = _bron(db, systematiek, b_spec)
            a.bronnen.append(AntwoordBron(bron=b, volgorde=i * 10, rol=b_spec.get("rol"), notitie=b_spec.get("notitie")))
    begrippen: dict[str, Begrip] = {}
    for g_spec in spec.get("begrippen", []):
        g = _begrip(db, g_spec)
        begrippen[g_spec["sleutel"]] = g
        if not any(vb.begrip_id == g.id for vb in v.begrippen):
            v.begrippen.append(VraagBegrip(begrip=g))
    for van, naar, typ, toelichting in spec.get("relaties", []):
        a_, b_ = begrippen[van], begrippen[naar]
        bestaande = db.scalar(
            select(BegripRelatie).where(
                ((BegripRelatie.van_id == a_.id) & (BegripRelatie.naar_id == b_.id)) | ((BegripRelatie.van_id == b_.id) & (BegripRelatie.naar_id == a_.id))
            )
        )
        if bestaande is None:
            db.add(BegripRelatie(van=a_, naar=b_, type=typ, toelichting=toelichting))
    db.flush()
    return v


def _begrippen_overig(db: Session) -> None:
    """Begrippen van de overige stelsels (seed/begrippen.py), gekoppeld aan hun vraag als die er is."""
    from .begrippen import BEGRIPPEN, BESTAAND, RELATIES

    per_sleutel: dict[str, Begrip] = {}
    for sleutel_, (stelsel, term) in BESTAAND.items():
        g = db.scalar(select(Begrip).where(Begrip.stelsel_code == stelsel, Begrip.term == term))
        if g:
            per_sleutel[sleutel_] = g
    vragen = {v.slug: v for v in db.scalars(select(Vraag)).all()}
    for spec in BEGRIPPEN:
        g = _begrip(db, spec)
        per_sleutel[spec["sleutel"]] = g
        v = vragen.get(spec["vraag"])
        if v is not None and not any(vb.begrip_id == g.id for vb in v.begrippen):
            v.begrippen.append(VraagBegrip(begrip=g))
    for van, naar, typ, toelichting in RELATIES:
        a_, b_ = per_sleutel.get(van), per_sleutel.get(naar)
        if a_ is None or b_ is None:
            continue
        bestaande = db.scalar(
            select(BegripRelatie).where(
                ((BegripRelatie.van_id == a_.id) & (BegripRelatie.naar_id == b_.id)) | ((BegripRelatie.van_id == b_.id) & (BegripRelatie.naar_id == a_.id))
            )
        )
        if bestaande is None:
            db.add(BegripRelatie(van=a_, naar=b_, type=typ, toelichting=toelichting))
    db.flush()


def seed(db: Session, overschrijf: bool = False) -> int:
    _stelsels(db)
    systematiek = _systematiek(db)
    _concordanties(db)
    _correspondenties(db)
    from ..services.eu import laad_omzettingen

    laad_omzettingen(db)
    n = 0
    for spec in (data_eigendom.VRAAG, data_precontractueel.VRAAG):
        if _vraag(db, systematiek, spec, overschrijf) is not None:
            n += 1
    _begrippen_overig(db)
    from .casussen import laad as laad_casussen

    laad_casussen(db, overschrijf)  # voorbeeldcasussen voor de Klausurtrainer
    db.flush()
    from ..services.vertalen import laad_seed

    laad_seed(db)  # machinevertalingen van de standaardinhoud; eigen vertalingen blijven staan
    return n

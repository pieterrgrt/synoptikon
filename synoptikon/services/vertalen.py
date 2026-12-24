"""Vertaalgeheugen voor eigen inhoud: welke teksten zijn er, wat is vertaald, wat ontbreekt.

Elke tekst die de app via `vt()` toont, staat hier in `bronteksten`, met
een label, een link naar de plek waar hij staat en de taal waarin hij
geschreven is: Nederlands, tenzij `InhoudTaal` anders zegt. De vertalingen
worden op de hash van de brontekst bewaard (zie `i18n.py`); dezelfde tekst
op twee plekken (een rol als "hoofdregel") wordt dus één keer vertaald.
Een tekst wordt in alle talen vertaald behalve die waarin hij geschreven is:
een Duitse tekst dus ook in het Nederlands.

Uitwisselen gaat als JSON {brontekst: vertaling}: leesbaar, onafhankelijk
van database-id's, en te gebruiken als seed (`seed/vertalingen/<taal>.json`).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import event, inspect, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session, selectinload

from ..i18n import BRONTAAL, TALEN, geheugen, sleutel
from ..models import (
    Antwoord,
    AntwoordBron,
    Begrip,
    BegripRelatie,
    Bron,
    Concordantie,
    Correspondentie,
    CorrespondentieArtikel,
    InhoudTaal,
    InhoudVertaling,
    Notitie,
    Omzetting,
    Stelsel,
    Uitspraak,
    Vraag,
)
from .wijzigingen import huidige_auteur

DOELTALEN = [t for t in TALEN if t != BRONTAAL]  # voor Nederlandse tekst; zie `doeltalen` voor de rest
SEED = Path(__file__).resolve().parents[1] / "seed" / "vertalingen"


@dataclass
class Brontekst:
    hash: str
    tekst: str
    soort: str  # "vraag", "analyse", "definitie" …
    waar: str  # korte aanduiding: vraagtitel, term, stelsel
    url: str
    taal: str = BRONTAAL  # waarin de tekst geschreven is (InhoudTaal)


def bronteksten(db: Session) -> list[Brontekst]:
    """Alle vertaalbare eigen inhoud, één keer per unieke tekst, in een vaste volgorde."""
    uit: dict[str, Brontekst] = {}
    talen = dict(db.execute(select(InhoudTaal.hash, InhoudTaal.taal)).all())

    def neem(tekst: str | None, soort: str, waar: str, url: str) -> None:
        if tekst and tekst.strip():
            h = sleutel(tekst)
            uit.setdefault(h, Brontekst(h, tekst.replace("\r\n", "\n").strip(), soort, waar, url, talen.get(h, BRONTAAL)))

    for s in db.scalars(select(Stelsel).order_by(Stelsel.volgorde)):
        neem(s.naam, "stelsel", s.code, f"/stelsels/{s.code}")
        neem(s.toelichting, "stelsel", s.code, f"/stelsels/{s.code}")
    for v in db.scalars(select(Vraag).order_by(Vraag.id).options(selectinload(Vraag.notities))):
        url = f"/vragen/{v.slug}"
        neem(v.titel, "vraag", v.titel, url)
        neem(v.rechtsgebied, "rechtsgebied", v.titel, url)
        for t in v.tag_list:
            neem(t, "tag", v.titel, url)
        neem(v.omschrijving, "omschrijving", v.titel, url)
        for n in v.notities:
            neem(n.tekst, "notitie", v.titel, url)
    for a in db.scalars(select(Antwoord).order_by(Antwoord.vraag_id, Antwoord.stelsel_code).options(selectinload(Antwoord.vraag))):
        url = f"/vragen/{a.vraag.slug}#{a.stelsel_code}"
        neem(a.kern, "kern", f"{a.stelsel_code} · {a.vraag.titel}", url)
        neem(a.analyse, "analyse", f"{a.stelsel_code} · {a.vraag.titel}", url)
    for ab in db.scalars(select(AntwoordBron).order_by(AntwoordBron.id).options(selectinload(AntwoordBron.bron), selectinload(AntwoordBron.antwoord).selectinload(Antwoord.vraag))):
        url = f"/vragen/{ab.antwoord.vraag.slug}#bron-{ab.id}"
        neem(ab.rol, "rol", ab.bron.citeertitel, url)
        neem(ab.notitie, "annotatie", ab.bron.citeertitel, url)
    for b in db.scalars(select(Bron).where(Bron.opmerking.is_not(None)).order_by(Bron.id)):
        neem(b.opmerking, "opmerking", b.citeertitel, f"/bronnen/{b.id}")
    for g in db.scalars(select(Begrip).order_by(Begrip.stelsel_code, Begrip.term)):
        neem(g.definitie, "definitie", f"{g.stelsel_code} · {g.term}", f"/begrippen/{g.id}")
    for r in db.scalars(select(BegripRelatie).order_by(BegripRelatie.id).options(selectinload(BegripRelatie.van), selectinload(BegripRelatie.naar))):
        neem(r.toelichting, "relatie", f"{r.van.term} ↔ {r.naar.term}", f"/begrippen/{r.van_id}")
    for c in db.scalars(select(Correspondentie).order_by(Correspondentie.id)):
        url = f"/artikelen/thema/{c.id}"
        neem(c.titel, "thema", c.titel, url)
        neem(c.rechtsgebied, "rechtsgebied", c.titel, url)
        neem(c.toelichting, "thema", c.titel, url)
    for ca in db.scalars(select(CorrespondentieArtikel).order_by(CorrespondentieArtikel.id)):
        url = f"/artikelen/thema/{ca.correspondentie_id}"
        neem(ca.rol, "rol", ca.stelsel_code, url)
        neem(ca.opmerking, "opmerking", ca.stelsel_code, url)
    for u in db.scalars(select(Uitspraak).where(Uitspraak.id.in_(
            select(CorrespondentieArtikel.uitspraak_id).where(CorrespondentieArtikel.uitspraak_id.is_not(None)))).order_by(Uitspraak.id)):
        neem(u.samenvatting, "leading case", u.citatie, f"/uitspraken/{u.id}")
    for o in db.scalars(select(Omzetting).order_by(Omzetting.id)):
        neem(o.opmerking, "omzetting", o.celex, f"/eu/{o.celex}#omzetting")
    for c in db.scalars(select(Concordantie).order_by(Concordantie.id)):
        neem(c.toelichting, "concordantie", f"{c.oud} {c.wet}", "/concordantie")
    return list(uit.values())


# Per model de velden die `bronteksten` neemt: daarvan wordt bij het opslaan de taal van de schrijver vastgelegd.
TALIGE_VELDEN: dict[type, tuple[str, ...]] = {
    Stelsel: ("naam", "toelichting"),
    Vraag: ("titel", "rechtsgebied", "tags", "omschrijving"),
    Notitie: ("tekst",),
    Antwoord: ("kern", "analyse"),
    AntwoordBron: ("rol", "notitie"),
    Bron: ("opmerking",),
    Begrip: ("definitie",),
    BegripRelatie: ("toelichting",),
    Correspondentie: ("titel", "rechtsgebied", "toelichting"),
    CorrespondentieArtikel: ("rol", "opmerking"),
    Omzetting: ("opmerking",),
    Concordantie: ("toelichting",),
}


def _teksten(veld: str, waarde: str) -> list[str]:
    return [t.strip() for t in waarde.split(",") if t.strip()] if veld == "tags" else [waarde]


@event.listens_for(Session, "after_flush")
def _taal_na_flush(session: Session, _ctx) -> None:
    """Wat een redacteur met een andere inhoudstaal dan het Nederlands opslaat, krijgt die taal in `InhoudTaal`.

    Alleen nieuwe en gewijzigde velden; Nederlands wordt niet vastgelegd (dat is de standaard). Zonder auteur (CLI,
    seed) of als Claude schrijft (in het Nederlands, services/onderzoek.py) gebeurt er niets.
    """
    auteur = huidige_auteur()
    taal = auteur and auteur.taal
    if not taal or taal == BRONTAAL or taal not in TALEN:
        return
    hashes = set()
    for obj in (*session.new, *session.dirty):
        velden = TALIGE_VELDEN.get(type(obj))
        if not velden:
            continue
        staat = inspect(obj)
        for v in velden:
            waarde = getattr(obj, v)
            if isinstance(waarde, str) and waarde.strip() and (obj in session.new or staat.attrs[v].history.has_changes()):
                hashes.update(sleutel(t) for t in _teksten(v, waarde))
    if hashes:
        stmt = sqlite_insert(InhoudTaal.__table__).values([{"hash": h, "taal": taal} for h in sorted(hashes)])
        session.connection().execute(stmt.on_conflict_do_update(index_elements=["hash"], set_={"taal": taal}))
        geheugen.bron.update(dict.fromkeys(hashes, taal))
        session.info["inhoud_taal"] = True


@event.listens_for(Session, "after_commit")
def _taal_na_commit(session: Session) -> None:
    # Een herlaadbeurt tussen flush en commit kon de nieuwe talen nog missen.
    if session.info.pop("inhoud_taal", False):
        geheugen.ongeldig()


def vertalingen(db: Session, taal: str) -> dict[str, InhoudVertaling]:
    return {v.hash: v for v in db.scalars(select(InhoudVertaling).where(InhoudVertaling.taal == taal))}


def te_vertalen(items: list[Brontekst], taal: str) -> list[Brontekst]:
    """De teksten die in `taal` een vertaling nodig hebben: alle behalve die in `taal` geschreven zijn."""
    return [b for b in items if b.taal != taal]


def doeltalen(items: list[Brontekst]) -> list[str]:
    """Talen waarin iets te vertalen is: de vijf naast het Nederlands, en het Nederlands zodra er tekst in een andere
    taal is."""
    return [t for t in TALEN if t != BRONTAAL or any(b.taal != BRONTAAL for b in items)]


def stand(db: Session, items: list[Brontekst] | None = None) -> dict[str, tuple[int, int]]:
    """Per doeltaal: (vertaald, totaal) voor de huidige inhoud."""
    items = bronteksten(db) if items is None else items
    uit = {}
    for t in doeltalen(items):
        hashes = {b.hash for b in te_vertalen(items, t)}
        klaar = set(db.scalars(select(InhoudVertaling.hash).where(InhoudVertaling.taal == t)).all())
        uit[t] = (len(hashes & klaar), len(hashes))
    return uit


def zet(db: Session, taal: str, brontekst: str, vertaling: str | None, herkomst: str = "eigen") -> None:
    """Vertaling opslaan, of verwijderen als `vertaling` leeg is."""
    h = sleutel(brontekst)
    v = db.get(InhoudVertaling, (h, taal))
    if not (vertaling or "").strip():
        if v is not None:
            db.delete(v)
    elif v is None:
        db.add(InhoudVertaling(hash=h, taal=taal, tekst=vertaling.strip(), herkomst=herkomst))
    else:
        v.tekst, v.herkomst = vertaling.strip(), herkomst
    geheugen.ongeldig()
    # Nog eens na de commit (_taal_na_commit): wie tussen nu en de commit laadt, ziet de nieuwe vertaling nog niet.
    db.info["inhoud_taal"] = True


def ontbrekend(db: Session, taal: str) -> dict[str, str]:
    """{brontekst: ""} voor alles wat in `taal` nog ontbreekt; om te vertalen en terug te lezen.

    De bronteksten kunnen in verschillende talen staan (bij `taal="nl"` per definitie niet in het Nederlands); wie ze
    vertaalt, herkent de taal aan de tekst zelf.
    """
    klaar = vertalingen(db, taal)
    return {b.tekst: "" for b in te_vertalen(bronteksten(db), taal) if b.hash not in klaar}


def laad(db: Session, taal: str, paren: dict[str, str], herkomst: str = "claude", overschrijf: bool = False) -> int:
    """{brontekst: vertaling} opslaan. Bestaande vertalingen blijven staan, tenzij `overschrijf`.

    Een zelf ingevoerde of nagekeken vertaling ("eigen") wordt nooit door een machinevertaling overschreven, en een
    tekst krijgt geen 'vertaling' in de taal waarin hij geschreven is.
    """
    eigen_taal = {r.hash for r in db.scalars(select(InhoudTaal).where(InhoudTaal.taal == taal))}
    n = 0
    for bron, vertaling in paren.items():
        if not (bron or "").strip() or not (vertaling or "").strip():
            continue
        h = sleutel(bron)
        if h in eigen_taal or (taal == BRONTAAL and db.get(InhoudTaal, h) is None):
            continue
        v = db.get(InhoudVertaling, (h, taal))
        if v is not None and (not overschrijf or (v.herkomst == "eigen" and herkomst != "eigen")):
            continue
        zet(db, taal, bron, vertaling, herkomst)
        n += 1
    return n


def laad_seed(db: Session, alleen: set[str] | None = None) -> dict[str, int]:
    """Machinevertalingen uit de seed; met `alleen` enkel die van deze bronteksten."""
    uit = {}
    for t in DOELTALEN:
        pad = SEED / f"{t}.json"
        if pad.exists():
            paren = json.loads(pad.read_text(encoding="utf-8"))
            uit[t] = laad(db, t, paren if alleen is None else {b: v for b, v in paren.items() if b in alleen})
    return uit

"""Uitspraken als eigen gegevens: verwijzingen herkennen en opslaan, het citatienetwerk opbouwen en opvragen.

Een uitspraak verwijst naar andere uitspraken (ECLI, neutrale en reporter-citaties uit de common-law-stelsels,
zaaknummer van het Hof van Justitie) en naar wetsartikelen (via `citaties.refs`). Elke verwijzing wordt een
`Verwijzing`, met waar mogelijk de behandeling van het precedent (followed, distinguished, overruled …); wijst ze naar
een uitspraak die al in de database staat (ook via een parallelle citatie), dan komt die id erbij (`koppel`), anders
alleen de citatie, die later alsnog wordt gekoppeld als de uitspraak binnenkomt.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from ..models import Gerecht, Uitspraak, Verwijzing
from . import citaties

ECLI = re.compile(r"\bECLI:[A-Z]{2}:[A-Z0-9]{1,7}:\d{4}:[A-Z0-9.]{1,25}", re.I)

# Britse neutrale citaties: [2020] UKSC 1 · [2019] EWCA Civ 123 · [2018] EWHC 456 (Ch) · [2021] UKUT 1 (AAC) …
_UK_NEUTRAAL_CODES = (
    r"UKSC|UKPC|UKHL|UKUT|UKFTT|EWFC|EWCOP|UKEAT|CSIH|CSOH|NICA|NIQB|EWCA\s+(?:Civ|Crim)|EWHC"
)
UK_NEUTRAAL = re.compile(
    r"\[(\d{4})\]\s+(" + _UK_NEUTRAAL_CODES + r")\s+(\d+)"
    r"(?:\s+\((?:Ch|QB|KB|Comm|Fam|Admin|TCC|Pat|IPEC|Mercantile|Costs|SCCO|Admlty|Insolvency|Companies|AAC|IAC|TC|GRC|HESC|DECC|[A-Z])\))?"
)

# Canadese provinciale neutral citations, Australische, Nieuw-Zeelandse, Ierse, Singaporese, Hongkongse en Zuid-Afrikaanse codes.
_CA_CODES = (
    "SCC|FCA|FC|TCC|ONCA|ONSC|ONSCDC|ONCJ|BCCA|BCSC|ABCA|ABQB|ABKB|SKCA|SKQB|SKKB|MBCA|MBQB|MBKB|"
    "NSCA|NSSC|NBCA|NBQB|NBKB|PECA|PEISC|NLCA|NLSC|NWTCA|NWTSC|NUCA|NUCJ|YKCA|YKSC"
)
_AU_CODES = (
    "HCA|FCAFC|FCA|NSWCA|NSWSC|NSWLEC|VSCA|VSC|QCA|QSC|SASC|SASCFC|WACA|WASC|TASCA|TASSC|"
    "NTCA|NTSC|ACTCA|ACTSC|FamCA|FamCAFC|FCCA"
)
_OVERIGE_NEUTRAAL_CODES = (
    "NZSC|NZCA|NZHC|NZFC|NZDC|NZEmpC|NZEnvC|NZTT|"
    "IESC|IECA|IEHC|"
    "SGCA|SGHC|SGHCF|SGDC|SGIC|"
    "HKCFA|HKCA|HKCFI|HKDC|HKFC|HKMC|"
    "ZACC|ZASCA|ZAGPJHC|ZAWCHC|ZAGPPHC|ZAKZPHC|ZAFSHC|ZAECGHC|ZALAC|ZALCJHB|ZAECPEHC|"
    "INSC"
)
# Canada schrijft de neutrale citatie ook zonder haken: 2019 SCC 65 · 2020 ONCA 123.
NEUTRAAL = re.compile(
    r"(?:\[(\d{4})\]\s+|\b(\d{4})\s+)(" + _CA_CODES + "|" + _AU_CODES + "|" + _OVERIGE_NEUTRAAL_CODES + r")\s+(\d+)\b"
)

# Reporter-citaties voor oudere zaken: [1932] AC 562 · [1990] 2 AC 605 · [1998] 1 WLR 896 · [1990] 1 SCR 1 ·
# (1854) 9 Exch 341 · (1992) 175 CLR 1 · (2017) 10 SCC 1.
REPORTER = re.compile(
    r"(?:\[(\d{4})\]|\((\d{4})\))\s+(?:(\d+)\s+)?"
    r"(All ER|WLR|AC|QB|KB|Ch|Fam|Exch|ER|Cr App R|BCLC|ICR|STC|SCR|SCC|CLR|FCR|Lloyd's Rep)\s+(\d+)\b"
)

# Amerikaanse reporter-citaties: 347 U.S. 483 · 123 F.3d 456 · 141 S. Ct. 1 · 12 N.E.2d 34 · 45 So. 3d 6 · 100 Cal. Rptr. 2d 1.
US_REPORTER = re.compile(
    r"\b(\d{1,4})\s+("
    r"U\.\s?S\.(?:\s+\(\d+\s+[A-Z][a-z]+\.?\))?|S\.\s?Ct\.|F\.\s?(?:2d|3d|4th)|F\.\s?Supp\.(?:\s?[23]d)?|"
    r"A\.(?:2d|3d)|N\.E\.(?:2d|3d)?|N\.W\.(?:2d)?|P\.(?:2d|3d)|So\.(?:\s?3d)?|"
    r"S\.E\.(?:2d)?|S\.W\.(?:2d|3d)?|Cal\.\s?Rptr\.(?:\s?[23]d)?|N\.Y\.(?:2d)?|L\.\s?Ed\.(?:\s?2d)?"
    r")\s+(\d{1,5})\b"
)

# India: AIR 1973 SC 1461 (de (2017) 10 SCC 1-vorm loopt via REPORTER).
INDIA_AIR = re.compile(r"\bAIR\s+(\d{4})\s+([A-Z]{2,4})\s+(\d+)\b")

# C-26/62 · T-201/04 (HvJ/Gerecht, zonder ECLI)
HVJ_ZAAK = re.compile(r"\b(?:zaak|case|affaire|Rs\.|Rechtssache)\s+([CT])-(\d{1,4})/(\d{2})\b", re.I)

# Behandeling van een eerder precedent; sterkste signaal eerst.
BEHANDELINGEN: list[tuple[str, re.Pattern[str]]] = [
    ("overruled", re.compile(
        r"\b(?:overrul(?:ed|es|ing|e)?|disapprov(?:ed|es|ing)|departed\s+from|departing\s+from)\b", re.I)),
    ("not followed", re.compile(
        r"\b(?:not\s+(?:be(?:en)?\s+)?follow(?:ed|ing|s)?|refus(?:ed|es|ing)\s+to\s+follow)\b", re.I)),
    ("doubted", re.compile(r"\b(?:doubt(?:ed|s|ing)?|questioned)\b", re.I)),
    ("distinguished", re.compile(r"\bdistinguish(?:ed|es|ing)?\b", re.I)),
    ("followed", re.compile(r"\bfollow(?:ed|s|ing)?\b", re.I)),
    ("applied", re.compile(r"\bappl(?:ied|ies|ying|y)\b", re.I)),
    ("approved", re.compile(r"\bapprov(?:ed|es|ing|al)?\b", re.I)),
    ("considered", re.compile(r"\bconsider(?:ed|s|ing)?\b", re.I)),
]


# "The court overruled the objection", "motion for a new trial overruled": een beslissing in de procedure; en "we decline
# to overrule Roe": juist niet. Geen van beide zegt dat het precedent opzij is gezet.
# De punt in een woord telt mee ("Mr. Smith's objection"), maar niet waar een nieuwe zin begint: "We overrule Smith. The
# motion is granted." is wel een overruling. Ook "holding", "rule" (niet "Rule 29 motion") en "that a …" sluiten de
# uitsluiting af: "we overrule Smith's holding that a motion is required".
_GEEN_OVERRULING = re.compile(
    r"\boverrul(?:ed|es|ing|e)\s+(?:(?!(?:insofar|to|in|as|and|but|because|which|holding(?!\s+compan))\b|rule\b(?!\s+\d)"
    r"|that\s+(?:a|an|the|any|such|no(?!-))\b)"
    r"(?:[\w'’-]|\([\w]+\)|\.(?!\s+(?:The|This|That|We|It|He|She|They|His|Her|Its|Their|In|Accordingly|There|However|Thus|Because"
    r"|Our|Both|Here|Appellants?|Appellees?|Defendants?|Plaintiffs?|Petitioners?|Respondents?)\b))+\s+){0,4}?"
    r"(?:objections?|motions?|demurrers?|exceptions?|pleas?|requests?|assignments?)\b"
    r"|\b(?:objections?|motions?|demurrers?|exceptions|pleas?|assignments?)\s+(?:[\w'’-]+\s+){0,6}?overruled\b"
    r"|\b(?:not|never)\s+(?:to\s+)?overrul\w*"
    r"|\b(?:cannot|can\s+not|can(?:'|’)t|(?:no|without)\s+(?:the\s+)?(?:authority|power)\s+to|(?:has|have)\s+(?:not|never)\s+been)\s+(?:be\s+)?overrul\w*"
    r"|\b(?:declin\w+|refus\w+|not\s+(?:inclined|prepared|willing)|(?:ask|urg|invit)\w*\s+us)\s+to\s+overrul\w*", re.I)


def normaliseer(citatie: str) -> str:
    """Kanonieke vorm om citaties te vergelijken: één spatie, S.Ct. → S. Ct., en U. S. → U.S. en F. 3d → F.3d zoals het
    Supreme Court ze zelf schrijft (ook voor parallelle vindplaatsen)."""
    s = re.sub(r"\s+", " ", citatie).strip()
    s = re.sub(r"\bS\.\s*Ct\.", "S. Ct.", s)
    s = re.sub(r"\bCal\.\s*Rptr\.", "Cal. Rptr.", s)
    s = re.sub(r"\bU\.\s+S\.", "U.S.", s)
    s = re.sub(r"(\bU\.S\.)\s+\(\d+\s+[A-Z][a-z]+\.?\)", r"\1", s)  # 5 U.S. (1 Cranch) 137
    s = re.sub(r"\bF\.\s+(2d|3d|4th)\b", r"F.\1", s)
    s = re.sub(r"^(\d{4})\s+([A-Z]{2,8}(?:\s+(?:Civ|Crim))?(?:\s+\d+)?)$", r"[\1] \2", s)
    return s


def _kandidaten(tekst: str) -> list[tuple[int, int, str]]:
    """Alle citaties van uitspraken met positie (start, eind, genormaliseerd)."""
    uit: list[tuple[int, int, str]] = []
    for m in ECLI.finditer(tekst):
        uit.append((m.start(), m.end(), m.group(0).upper().rstrip(".")))
    for regex in (UK_NEUTRAAL, NEUTRAAL, REPORTER, US_REPORTER, INDIA_AIR):
        for m in regex.finditer(tekst):
            uit.append((m.start(), m.end(), normaliseer(m.group(0))))
    for m in HVJ_ZAAK.finditer(tekst):
        uit.append((m.start(), m.end(), f"{m.group(1).upper()}-{m.group(2)}/{m.group(3)}"))
    uit.sort()
    return uit


def uitspraak_citaties(tekst: str) -> list[str]:
    """Alle citaties van uitspraken in een tekst, genormaliseerd en zonder dubbelen, in volgorde van voorkomen."""
    uit, gezien = [], set()
    for _, _, c in _kandidaten(tekst):
        if c not in gezien:
            gezien.add(c)
            uit.append(c)
    return uit


def behandeling_van(tekst: str, start: int, eind: int, venster: int = 150) -> str | None:
    """De sterkste behandelingsaanduiding in een venster rond de citatie, of None."""
    rondom = _GEEN_OVERRULING.sub(" ", tekst[max(0, start - venster):min(len(tekst), eind + venster)])
    for naam, patroon in BEHANDELINGEN:
        if patroon.search(rondom):
            return naam
    return None


def verwijzingen_van(tekst: str, stelsel: str, eigen: str | None = None, wetten: bool = True) -> list[Verwijzing]:
    """Verwijzingen (nog zonder van_id) uit een tekst: eerst uitspraken, dan wetsartikelen. `eigen` = de eigen
    citatie/ECLI, die wordt overgeslagen. Met `wetten=False` alleen uitspraken."""
    eigen_norm = normaliseer(eigen).upper() if eigen else None
    uit: list[Verwijzing] = []
    gezien: set[str] = set()
    for start, eind, c in _kandidaten(tekst):
        if c in gezien or (eigen_norm and c.upper() == eigen_norm):
            continue
        gezien.add(c)
        uit.append(Verwijzing(soort="uitspraak", naar_citatie=c, behandeling=behandeling_van(tekst, start, eind)))
    for r in citaties.refs(tekst, stelsel) if wetten else ():
        if r.nummer:
            uit.append(Verwijzing(soort="wet", naar_stelsel=r.stelsel, naar_wet=r.wet, naar_nummer=r.nummer))
    return uit


def lees_parallel(parallel: str | None) -> list[str]:
    """De genormaliseerde vindplaatsen uit de kolom `parallel`; leeg bij onleesbare JSON."""
    if not parallel:
        return []
    try:
        data = json.loads(parallel)
    except (ValueError, TypeError):
        return []
    if isinstance(data, str):
        data = [data]
    elif isinstance(data, dict):
        data = list(data.values())
    if not isinstance(data, list):
        return []
    return [normaliseer(x) for x in data if isinstance(x, str) and x.strip()]


def parallellen(u: Uitspraak) -> list[str]:
    """De genormaliseerde vindplaatsen uit `Uitspraak.parallel` (JSON-lijst)."""
    return lees_parallel(u.parallel)


def sleutels(u: Uitspraak) -> set[str]:
    """Alle genormaliseerde citaties waaronder een uitspraak bekend is: de eigen id en de parallelle vindplaatsen."""
    return {normaliseer(u.bron_id)} | set(parallellen(u))


def _vindplaatsen(db: Session, citaties_: set[str]) -> dict[str, int]:
    """De uitspraak bij elke genormaliseerde citatie (in hoofdletters als sleutel). Eerst op `bron_id`, met de index; de
    parallelle vindplaatsen (JSON, zonder index) alleen voor wat dan nog open is en geen ECLI is. Van de VS kunnen er
    een miljoen staan (#323): daar zoekt de database, en alleen naar Amerikaanse citaties."""
    ids = {b.upper(): i for i, b in db.execute(select(Uitspraak.id, Uitspraak.bron_id).where(
        Uitspraak.bron_id.in_(citaties_ | {c.upper() for c in citaties_})))}
    open_ = {c for c in citaties_ if c.upper() not in ids and not c.upper().startswith("ECLI:")}
    vs = sorted(c for c in open_ if US_REPORTER.fullmatch(c))
    gezocht = {c.upper() for c in open_}
    kolommen = select(Uitspraak.id, Uitspraak.bron_id, Uitspraak.parallel)
    vragen = [kolommen.where(Uitspraak.stelsel_code != "US")] if gezocht else []
    vragen += [kolommen.where(Uitspraak.stelsel_code == "US", or_(*(Uitspraak.parallel.contains(f'"{c}"') for c in vs[k:k + 100])))
               for k in range(0, len(vs), 100)]
    for vraag in vragen:
        for xid, bron_id, parallel in db.execute(vraag):
            for c in ({normaliseer(bron_id).upper()} | {p.upper() for p in lees_parallel(parallel)}) & gezocht:
                ids.setdefault(c, xid)
    return ids


def bewaar_verwijzingen(db: Session, u: Uitspraak, verwijzingen: list[Verwijzing]) -> None:
    """Vervangt de verwijzingen van `u` en koppelt ze aan uitspraken die er al zijn (ook via een parallelle citatie)."""
    vervang_verwijzingen(db, u, verwijzingen)
    ids = _vindplaatsen(db, {normaliseer(v.naar_citatie) for v in verwijzingen if v.naar_citatie})
    for v in verwijzingen:
        if v.naar_citatie:
            v.naar_uitspraak_id = ids.get(normaliseer(v.naar_citatie).upper())


def koppel_uitgaand(db: Session, van_ids: list[int]) -> int:
    """De losse verwijzingen van deze uitspraken koppelen, na `vervang_verwijzingen`. Voor een hele reeks tegelijk, want de
    parallelle vindplaatsen hebben geen index: `bewaar_verwijzingen` leest ze per uitspraak."""
    los = db.execute(select(Verwijzing.id, Verwijzing.van_id, Verwijzing.naar_citatie).where(
        Verwijzing.van_id.in_(van_ids), Verwijzing.naar_uitspraak_id.is_(None), Verwijzing.naar_citatie.is_not(None))).all()
    ids = _vindplaatsen(db, {normaliseer(v.naar_citatie) for v in los}) if los else {}
    raak = [{"id": v.id, "naar_uitspraak_id": doel} for v in los
            if (doel := ids.get(normaliseer(v.naar_citatie).upper())) and doel != v.van_id]
    if raak:
        db.execute(update(Verwijzing), raak)
    return len(raak)


def vervang_verwijzingen(db: Session, u: Uitspraak, verwijzingen: list[Verwijzing]) -> None:
    """Als `bewaar_verwijzingen`, maar zonder te koppelen: voor een import van veel uitspraken, die daarna `koppel_uitgaand`
    of `koppel_alle` aanroept."""
    db.query(Verwijzing).filter(Verwijzing.van_id == u.id).delete()
    for v in verwijzingen:
        v.van_id = u.id
        db.add(v)


def koppel_alle(db: Session, portie: int = 20_000) -> int:
    """Alle nog losse verwijzingen aan uitspraken koppelen, met een commit per portie: zo blijft het geheugen klein en
    houdt de import de database niet lang bezet. De eigen citatie van een uitspraak gaat voor een parallelle; staat een
    parallelle vindplaats bij meer uitspraken, dan is niet te zeggen welke bedoeld is."""
    eigen: dict[str, int] = {}
    ook: dict[str, int | None] = {}
    for xid, bron_id, parallel in db.execute(select(Uitspraak.id, Uitspraak.bron_id, Uitspraak.parallel)
                                             .execution_options(yield_per=10_000)):
        eigen[normaliseer(bron_id).upper()] = xid
        for c in {p.upper() for p in lees_parallel(parallel)}:
            ook[c] = None if c in ook else xid
    aantal = laatste = 0
    while losse := db.execute(select(Verwijzing.id, Verwijzing.van_id, Verwijzing.naar_citatie).where(
            Verwijzing.id > laatste, Verwijzing.naar_uitspraak_id.is_(None), Verwijzing.naar_citatie.is_not(None))
            .order_by(Verwijzing.id).limit(portie)).all():
        laatste = losse[-1].id
        raak = []
        for vid, van_id, citatie in losse:
            sleutel = normaliseer(citatie).upper()
            doel = eigen.get(sleutel) or ook.get(sleutel)
            if doel and doel != van_id:
                raak.append({"id": vid, "naar_uitspraak_id": doel})
        if raak:
            db.execute(update(Verwijzing), raak)
        db.commit()
        aantal += len(raak)
    return aantal


def koppel(db: Session, u: Uitspraak) -> int:
    """Bestaande verwijzingen naar de citatie (of een parallelle citatie) van `u` krijgen alsnog zijn id."""
    doelen = sleutels(u)
    # Citaties staan genormaliseerd in de tabel (`verwijzingen_van`), dus de index op naar_citatie volstaat. `coalesce` in
    # plaats van `IS NULL`: anders kiest SQLite de index op naar_uitspraak_id en leest hij alle losse verwijzingen.
    r = db.execute(update(Verwijzing).where(
        func.coalesce(Verwijzing.naar_uitspraak_id, 0) == 0, Verwijzing.naar_citatie.in_(doelen | {d.upper() for d in doelen}))
        .values(naar_uitspraak_id=u.id).execution_options(synchronize_session="fetch"))
    return r.rowcount or 0


def status(db: Session, u: Uitspraak) -> str | None:
    """`overruled` als hetzelfde of een hoger gerecht hem met `overruled` citeert, anders None. Van een ander gerecht op
    gelijke hoogte telt het alleen bovenaan (UKSC over UKHL): het ene Circuit kan het andere niet opzijzetten."""
    if not u.gerecht_code:
        return None
    eigen = db.get(Gerecht, u.gerecht_code)
    if eigen is None:
        return None
    q = (select(Uitspraak.gerecht_code).join(Verwijzing, Verwijzing.van_id == Uitspraak.id)
         .where(Verwijzing.naar_uitspraak_id == u.id, Verwijzing.behandeling == "overruled"))
    for code in db.scalars(q).unique():
        if not code:
            continue
        g = db.get(Gerecht, code)
        if code == u.gerecht_code or (g is not None and (g.niveau < eigen.niveau or g.niveau == eigen.niveau == 1)):
            return "overruled"
    return None


@dataclass
class Netwerk:
    verwijst_naar: list[tuple[str, Uitspraak | None]]  # (citatie, uitspraak als die er is)
    geciteerd_door: list[Uitspraak]
    wetten: list[Verwijzing]


def netwerk(db: Session, u: Uitspraak, maximum: int = 200) -> Netwerk:
    vw = list(db.scalars(select(Verwijzing).where(Verwijzing.van_id == u.id).order_by(Verwijzing.id)))
    doel_ids = [v.naar_uitspraak_id for v in vw if v.naar_uitspraak_id]
    doelen = {x.id: x for x in db.scalars(select(Uitspraak).where(Uitspraak.id.in_(doel_ids)))} if doel_ids else {}
    naar = [(v.naar_citatie, doelen.get(v.naar_uitspraak_id)) for v in vw if v.soort == "uitspraak"]
    door = list(db.scalars(select(Uitspraak).join(Verwijzing, Verwijzing.van_id == Uitspraak.id)
                           .where(Verwijzing.naar_uitspraak_id == u.id).distinct()
                           .order_by(Uitspraak.datum.desc()).limit(maximum)))
    return Netwerk(naar, door, [v for v in vw if v.soort == "wet"])


def bij_artikel(db: Session, stelsel: str, nummer: str, wet: str | None = None, maximum: int = 20) -> list[Uitspraak]:
    """Uitspraken die een artikel noemen, nieuwste eerst."""
    q = select(Uitspraak).join(Verwijzing, Verwijzing.van_id == Uitspraak.id).where(
        Verwijzing.soort == "wet", Verwijzing.naar_stelsel == stelsel, Verwijzing.naar_nummer == nummer)
    q = q.where(Verwijzing.naar_wet == wet) if wet else q.where(Verwijzing.naar_wet.is_(None))
    return list(db.scalars(q.distinct().order_by(Uitspraak.datum.desc()).limit(maximum)))


def meest_geciteerd(db: Session, stelsel: str | None = None, maximum: int = 20) -> list[tuple[Uitspraak, int]]:
    """De uitspraken die binnen de database het vaakst worden geciteerd (kandidaat-leading cases)."""
    n = func.count(Verwijzing.id).label("n")
    q = select(Uitspraak, n).join(Verwijzing, Verwijzing.naar_uitspraak_id == Uitspraak.id)
    if stelsel:
        q = q.where(Uitspraak.stelsel_code == stelsel)
    return [(u, k) for u, k in db.execute(q.group_by(Uitspraak.id).order_by(n.desc()).limit(maximum)).all()]


def lijst(db: Session, stelsel: str | None = None, gerecht: str | None = None, q: str = "", pagina: int = 1,
          per: int = 50) -> tuple[list[Uitspraak], int]:
    s = select(Uitspraak)
    if stelsel:
        s = s.where(Uitspraak.stelsel_code == stelsel)
    if gerecht:
        s = s.where(Uitspraak.gerecht_code == gerecht)
    if q:
        term = f"%{q}%"
        s = s.where((Uitspraak.bron_id.ilike(term)) | (Uitspraak.titel.ilike(term)) | (Uitspraak.samenvatting.ilike(term))
                    | (Uitspraak.zaaknummer.ilike(term)))
    totaal = db.scalar(select(func.count()).select_from(s.subquery())) or 0
    rijen = list(db.scalars(s.order_by(Uitspraak.datum.desc(), Uitspraak.id.desc()).offset((pagina - 1) * per).limit(per)))
    return rijen, totaal


def gerechten_per_stelsel(db: Session) -> dict[str, list[tuple[Gerecht, int]]]:
    n = dict(db.execute(select(Uitspraak.gerecht_code, func.count()).group_by(Uitspraak.gerecht_code)).all())
    uit: dict[str, list[tuple[Gerecht, int]]] = {}
    for g in db.scalars(select(Gerecht).order_by(Gerecht.stelsel_code, Gerecht.niveau, Gerecht.code)):
        uit.setdefault(g.stelsel_code, []).append((g, n.get(g.code, 0)))
    return uit

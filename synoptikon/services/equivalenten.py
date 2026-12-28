"""Equivalenten: bij één artikel de tegenhangers in een ander stelsel laten zoeken, op verzoek.

De correspondentietabel (`services/correspondentie.py`) dekt alleen wat in een thema staat. Voor elk ander artikel zoekt
Claude hier per gekozen stelsel in de geïmporteerde wetteksten (geen web). Elk artikel dat Claude noemt, wordt in de
database opgezocht: wat daar niet staat, komt niet als equivalent op de pagina maar apart, als niet gevonden.

De uitkomst is een voorstel. Alleen de beheerder ziet en start dit (besluit 22-12-2026: andere profielen zien geen
kandidaten); wat klopt, zet hij met één tik in een thema (`routes/artikelen.py`), en dan ziet iedereen het.
"""
from __future__ import annotations

import logging
import threading
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .. import verborgen
from ..models import CorrespondentieArtikel, Equivalent, Stelsel, Wettekst, now
from . import claude, wetboek
from .artikelen import Ref, herken, ref_bevat
from .correspondentie import Context, thema_s_voor, wettekst_artikel

log = logging.getLogger(__name__)

MAX_STELSELS = 5  # per keer; elk stelsel is een eigen zoektocht met eigen kosten
VASTGELOPEN = timedelta(minutes=30)  # langer bezig: de container is intussen herstart
SOORTEN = ("zelfde regel", "zelfde functie", "deels", "faux ami")

SYSTEEM = """Je zoekt voor Synoptikon, een rechtsvergelijkingsapp, de equivalenten van één wetsartikel in een ander \
rechtsstelsel. Werk volgens de functionele methode: bepaal eerst welk probleem het artikel oplost en welk rechtsgevolg \
het geeft, en zoek dan de bepalingen die in het doelstelsel datzelfde probleem oplossen, ook als ze in een andere wet, \
een ander rechtsgebied of onder een andere naam staan.

Werkwijze:
- Zoek met `wetteksten_doorzoeken` in de taal van het doelstelsel en altijd met de code van dat stelsel. Probeer een \
paar verschillende termen, ook de vaktermen die je uit dat recht kent.
- Lees elk artikel dat je noemt met `artikel_lezen`. Noem niets wat je niet gelezen hebt, en baseer je op de gelezen \
tekst, niet op je geheugen.
- Hooguit vijf artikelen, het dichtstbijzijnde eerst. Liever één goed equivalent dan vijf zwakke. Is er geen, geef dan \
een lege lijst en zeg in `samenvatting` hoe het stelsel het probleem wel oplost, bijvoorbeeld in rechtspraak.

Velden:
- `verwijzing`: precies de `citeer` die `artikel_lezen` teruggaf, eventueel met het lid erbij.
- `soort`: `zelfde regel` (zelfde voorwaarden en rechtsgevolg), `zelfde functie` (zelfde probleem, andere constructie), \
`deels` (dekt een deel), `faux ami` (lijkt erop maar doet iets anders; alleen als de verwarring voor de hand ligt).
- `toelichting`: één of twee zinnen in het Nederlands: wat komt overeen en wat is het belangrijkste verschil.
- `samenvatting`: één of twee zinnen in het Nederlands over hoe dit stelsel het probleem regelt. Wat niet uit de \
gelezen teksten volgt, markeer je met (niet geverifieerd).
- `thema`: de functionele vraag achter het artikel in een paar woorden, in het Nederlands, zonder begrippen van één \
stelsel ("vereisten voor overdracht van roerende zaken")."""

_TEKST = {"type": "string"}
SCHEMA = {
    "type": "object",
    "properties": {
        "thema": _TEKST,
        "samenvatting": _TEKST,
        "equivalenten": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"verwijzing": _TEKST, "soort": {"type": "string", "enum": list(SOORTEN)}, "toelichting": _TEKST},
                "required": ["verwijzing", "soort", "toelichting"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["thema", "samenvatting", "equivalenten"],
    "additionalProperties": False,
}


def met_tekst(db: Session) -> set[str]:
    """De stelsels met ingelezen wetten: alleen daarin valt te zoeken."""
    return set(db.scalars(select(Wettekst.stelsel_code).distinct()))


def _voor(ref: Ref):
    return select(Equivalent).where(Equivalent.stelsel_code == ref.stelsel, Equivalent.nummer == ref.nummer,
                                    Equivalent.wet == ref.wet if ref.wet else Equivalent.wet.is_(None))


def voor_artikel(db: Session, ref: Ref) -> list[Equivalent]:
    return list(db.scalars(_voor(ref).order_by(Equivalent.id)))


def loopt(e: Equivalent) -> bool:
    return e.status in ("wacht", "bezig") and e.gestart > now().replace(tzinfo=None) - VASTGELOPEN


def start(db: Session, profiel_id: int | None, ref: Ref, codes: list[str], achtergrond: bool = True) -> list[int]:
    """Zet per stelsel een zoektocht klaar en laat ze na elkaar lopen. Een eerdere uitkomst voor dat stelsel wordt
    vervangen; wat al loopt, start niet nog eens."""
    ids = []
    for code in codes:
        e = db.scalar(_voor(ref).where(Equivalent.naar == code))
        if e is None:
            e = Equivalent(stelsel_code=ref.stelsel, wet=ref.wet, nummer=ref.nummer, naar=code)
            db.add(e)
        elif loopt(e):
            continue
        e.profiel_id, e.status, e.fout, e.gestart = profiel_id, "wacht", None, now().replace(tzinfo=None)
        db.flush()
        ids.append(e.id)
    db.commit()
    if ids and achtergrond:
        threading.Thread(target=verborgen.mee(_draai), args=(ids,), daemon=True).start()
    elif ids:
        _draai(ids, db)
    return ids


def _draai(ids: list[int], db: Session | None = None) -> None:
    from ..db import session_factory

    eigen = db is None
    db = db or session_factory()()
    try:
        for k, i in enumerate(ids):
            # De klok van `loopt` telt vanaf de laatste voortgang, ook voor wat nog op zijn beurt wacht.
            db.execute(update(Equivalent).where(Equivalent.id.in_(ids[k:])).values(gestart=now().replace(tzinfo=None)))
            e = db.get(Equivalent, i)
            if e is None:
                continue
            e.status = "bezig"
            db.commit()
            try:
                r, usd = claude.loop(db, "equivalenten", SYSTEEM, _prompt(db, e), SCHEMA, effort="medium", max_rondes=10,
                                     max_zoekacties=0, max_tokens=16000, profiel_id=e.profiel_id)
                e.resultaat, e.usd, e.status = _controleer(db, e, r), usd, "klaar"
            except claude.ClaudeFout as f:
                e.status, e.fout = "fout", str(f)
            except Exception as f:  # netwerk, API
                log.exception("equivalenten")
                db.rollback()
                e.status, e.fout = "fout", f"{type(f).__name__}: {f}"
            db.commit()
    finally:
        if eigen:
            db.close()


def _prompt(db: Session, e: Equivalent) -> str:
    ctx = Context(db)
    ref, tekst = e.ref, ctx.tekst(e.ref)
    wa = wettekst_artikel(db, ref)
    if wa is not None:
        ref = wetboek.met_stijl(ref, wa)
    namen = {s.code: s.naam for s in db.scalars(select(Stelsel).where(Stelsel.code.in_([ref.stelsel, e.naar])))}
    delen = [f"# Artikel\n\n{ref.citeer} ({ref.stelsel}, {namen.get(ref.stelsel, ref.stelsel)})"]
    if wa is not None:
        delen.append(f"Wet: {wetboek.toon_titel(wa.wettekst)}")
    if plaats := (wa.pad if wa is not None else None) or " › ".join(k.label for k in ctx.pad(ref)):
        delen.append(f"Plaats: {plaats}")
    if tekst is not None:
        delen.append((f"Opschrift: {tekst.opschrift}\n\n" if tekst.opschrift else "")
                     + f"<wettekst>\n{tekst.tekst[:claude.MAX_TEKST]}\n</wettekst>")
    delen.append(f"# Doelstelsel\n\n{e.naar}: {namen.get(e.naar, e.naar)}")
    bekend = [f"{c.titel}: {a.ref.citeer}" for c, _eigen in thema_s_voor(db, ref.stelsel, ref.nummer, ref.wet)
              for a in c.artikelen if a.stelsel_code == e.naar and a.nummer]
    if bekend:
        delen.append("# Al vastgelegd in de correspondentietabel\n\n" + "\n".join(f"- {b}" for b in bekend))
    return "\n\n".join(delen)


def _controleer(db: Session, e: Equivalent, r: dict) -> dict:
    """Houdt over wat in de ingelezen wetten van het doelstelsel staat; de rest komt met naam in `niet_gevonden`."""
    uit, niet_gevonden, gezien = [], [], set()
    for x in r.get("equivalenten") or []:
        verwijzing = (x.get("verwijzing") or "").strip()
        ref = next((k for k in herken(verwijzing, e.naar) if k.stelsel == e.naar and wettekst_artikel(db, k) is not None), None)
        if ref is None:
            if verwijzing:
                niet_gevonden.append(verwijzing[:120])
            continue
        if (ref.wet, ref.nummer) in gezien:
            continue
        gezien.add((ref.wet, ref.nummer))
        uit.append({"wet": ref.wet, "nummer": ref.nummer, "detail": ref.detail,
                    "soort": x.get("soort") if x.get("soort") in SOORTEN else "deels", "toelichting": x.get("toelichting") or ""})
    return {"thema": (r.get("thema") or "").strip()[:200], "samenvatting": r.get("samenvatting") or "",
            "equivalenten": uit, "niet_gevonden": niet_gevonden}


def als_lid(e: Equivalent, x: dict) -> CorrespondentieArtikel:
    """Een gevonden artikel in de vorm van een themalid; hoort nog bij geen thema en staat dus niet in de database."""
    return CorrespondentieArtikel(stelsel_code=e.naar, wet=x["wet"], nummer=x["nummer"], detail=x["detail"], rol=x["soort"],
                                  opmerking=x["toelichting"] or None, geverifieerd=False)


def weergave(ctx: Context, zoektochten: list[Equivalent], thema_s: list) -> list[dict]:
    """Per doelstelsel de zoektocht met haar artikelen: [{e, loopt, leden: [(index, Lid, staat al in een thema)]}]."""
    uit = []
    for e in zoektochten:
        leden = []
        for i, x in enumerate((e.resultaat or {}).get("equivalenten") or []):
            gekoppeld = any(ref_bevat(a.ref, e.naar, x["nummer"], x["wet"]) for c in thema_s for a in c.artikelen if a.nummer)
            leden.append((i, ctx.lid(als_lid(e, x)), gekoppeld))
        uit.append({"e": e, "loopt": loopt(e), "leden": leden})
    return uit

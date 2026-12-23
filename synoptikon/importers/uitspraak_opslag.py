"""Gedeeld door de importers van hoogste common-law-rechters met een pdf per uitspraak (insc, zacc, nzsc; #327).

De bronmodule levert `Gelezen`-regels (nieuwste eerst) uit de lijst van de bron; hier wordt per uitspraak de pdf
opgehaald, in alinea's gezet en als `Uitspraak` met zijn verwijzingen bewaard. Wat er al staat, kost geen verzoek.
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Uitspraak, Verwijzing, now
from ..services import gegevensbronnen, gerechten
from ..services import uitspraken as dienst
from . import http, pdftekst


@dataclass
class Gelezen:
    bron_id: str  # neutrale citatie
    titel: str
    datum: date | None
    pdf_url: str
    bron_url: str
    zaaknummer: str | None = None
    samenvatting: str | None = None
    parallel: list[str] = field(default_factory=list)
    citatie_id: str | None = None  # zoals men citeert, als dat afwijkt van bron_id ("2024 INSC 735")


@dataclass
class Resultaat:
    bekeken: int = 0
    nieuw: int = 0
    overgeslagen: int = 0
    fouten: int = 0


def datum(tekst: str | None, *vormen: str) -> date | None:
    """'22 December 2026' (of een andere vorm van strptime) → datum; None als het niet te lezen is."""
    for vorm in vormen or ("%d %B %Y",):
        try:
            return datetime.strptime(" ".join((tekst or "").split()), vorm).date()
        except ValueError:
            continue
    return None


def alineas(regels: Iterable[str], begin: re.Pattern[str], ruis: re.Pattern[str] | None = None) -> str | None:
    """Pdf-regels als alinea's: een nieuwe alinea bij een regel die op `begin` past; `ruis` (kop- en voetregels) valt weg."""
    uit: list[str] = []
    for regel in (" ".join(r.split()) for r in regels):
        if not regel or re.fullmatch(r"[\d_\s]+", regel) or (ruis and ruis.search(regel)):
            continue
        if uit and not begin.match(regel):
            uit[-1] += " " + regel
        else:
            uit.append(regel)
    return "\n\n".join(uit) or None


def citatie(g: Gelezen) -> str:
    """'Shepstone and Wylie Attorneys v De Witt [2025] ZACC 14'; een lange zaaknaam wordt ingekort (kolom van 200)."""
    wat = g.citatie_id or g.bron_id
    ruimte = 199 - len(wat)
    titel = g.titel if len(g.titel) <= ruimte else g.titel[:ruimte - 1].rstrip() + "…"
    return f"{titel} {wat}".strip()


def bewaar(db: Session, stelsel: str, gerecht: str, g: Gelezen, tekst: str,
           verwijzingen: Callable[[str, str], list[Verwijzing]] | None = None) -> Uitspraak:
    u = db.scalar(select(Uitspraak).where(Uitspraak.bron_id == g.bron_id)) or Uitspraak(bron_id=g.bron_id, stelsel_code=stelsel)
    u.gerecht_code = gerecht
    u.citatie = citatie(g)
    u.parallel = json.dumps(g.parallel, ensure_ascii=False) if g.parallel else None
    u.datum, u.zaaknummer, u.titel = g.datum, (g.zaaknummer or "")[:120] or None, g.titel[:400] or None
    u.samenvatting, u.tekst, u.taal, u.bron_url, u.opgehaald = g.samenvatting, tekst, "en", g.bron_url, now()
    db.add(u)
    db.flush()
    vw = verwijzingen(tekst, g.bron_id) if verwijzingen else dienst.verwijzingen_van(tekst, stelsel, eigen=g.bron_id)
    dienst.bewaar_verwijzingen(db, u, vw)
    dienst.koppel(db, u)
    return u


def importeer(db: Session, stelsel: str, gerecht: str, lijst: Callable[..., Iterable[Gelezen]],
              tekst: Callable[[list[str]], str | None], limiet: int | None = None, opnieuw: bool = False,
              melding: Callable[[str], None] = print, c=None,
              verwijzingen: Callable[[str, str], list[Verwijzing]] | None = None) -> Resultaat:
    """`lijst(client)` doorlopen en van elke nieuwe uitspraak de pdf inlezen; per uitspraak een commit."""
    gerechten.zorg(db)
    db.commit()
    res = Resultaat()
    eigen = c is None
    c = c or http.client()
    try:
        bestaand = set(db.scalars(select(Uitspraak.bron_id).where(Uitspraak.stelsel_code == stelsel)))
        gezien: set[str] = set()  # dezelfde zaak kan twee keer in de lijst staan
        for g in lijst(c):
            if limiet and res.bekeken >= limiet:
                break
            if g.bron_id in gezien:
                continue
            gezien.add(g.bron_id)
            res.bekeken += 1
            if g.bron_id in bestaand and not opnieuw:
                res.overgeslagen += 1
                continue
            try:
                if not gegevensbronnen.mag_importeren(g.pdf_url, commercieel=False):
                    raise RuntimeError("de bron staat importeren niet toe (gegevensbronnen.py)")
                r = c.get(g.pdf_url)
                r.raise_for_status()
                t = tekst([regel for pagina in pdftekst.regels(r.content) for regel in pagina])
                if not t:
                    raise ValueError("pdf zonder tekstlaag")
                bewaar(db, stelsel, gerecht, g, t, verwijzingen)
                db.commit()
                res.nieuw += 1
            except Exception as e:  # noqa: BLE001 — één kapotte uitspraak mag de rest niet tegenhouden
                db.rollback()
                res.fouten += 1
                melding(f"  {g.bron_id}: {e}")
                continue
            if res.nieuw % 50 == 0:
                melding(f"  {res.bekeken} bekeken, {res.nieuw} nieuw")
    finally:
        if eigen:
            c.close()
    return res

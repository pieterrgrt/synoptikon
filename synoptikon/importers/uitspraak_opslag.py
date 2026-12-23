"""Gedeeld door de importers van hoogste common-law-rechters met een pdf per uitspraak (insc, zacc, nzsc; #327).

De bronmodule levert `Gelezen`-regels (nieuwste eerst) uit de lijst van de bron; hier wordt per uitspraak de pdf
opgehaald, in alinea's gezet en als `Uitspraak` met zijn verwijzingen bewaard. Wat er al staat, kost geen verzoek.
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

import httpx
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..models import Uitspraak, Verwijzing, ZonderTekst, now
from ..services import gegevensbronnen, gerechten
from ..services import uitspraken as dienst
from . import http, pdftekst

KOPPEL_PER = 200  # uitspraken per keer koppelen
MAX_FOUTEN = 25  # per nacht: dan ligt de bron er waarschijnlijk uit
OVERSLAAN = timedelta(days=30)  # zo lang blijft een pdf die ontbreekt of niet te lezen is buiten beschouwing
_SLOT = re.compile(r"Solicitors?\s*:")  # de advocaten staan bij NZ in kleine letter onder de slotalinea; geen voetnoot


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


class Noot(str):
    """Een voetnoot tussen de regels; `alineas` zet haar als eigen alinea achter de alinea waarin de bladzijde eindigt."""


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
    """Pdf-regels als alinea's: een nieuwe alinea bij een regel die op `begin` past; `ruis` (kop- en voetregels) valt weg.
    Een `Noot` onderbreekt de lopende alinea niet."""
    uit: list[str] = []
    noten: list[str] = []
    for r in regels:
        if isinstance(r, Noot):
            noten.append(str(r))
            continue
        regel = " ".join(r.split())
        if not regel or re.fullmatch(r"[\d_\s]+", regel) or (ruis and ruis.search(regel)):
            continue
        if uit and not begin.match(regel):
            uit[-1] += " " + regel
        else:
            uit += [*noten, regel]
            noten = []
    return "\n\n".join(uit + noten) or None


def _blijvend(e: Exception) -> bool:
    """Of een fout aan deze ene pdf ligt (ontbreekt, niet te lezen) en niet aan de verbinding, de server of de vergunning."""
    if isinstance(e, httpx.HTTPStatusError):
        return e.response.status_code in (404, 410)
    return not isinstance(e, (httpx.HTTPError, PermissionError, MemoryError, SQLAlchemyError))


def _regels(data: bytes, noten: bool) -> list[str]:
    if not noten:
        return [regel for pagina in pdftekst.regels(data) for regel in pagina]
    uit: list[str] = []
    noten_op_vorige = False
    for regels, voet in pdftekst.regels_en_noten(data):
        uit += regels
        vervolg, noten_op_vorige = noten_op_vorige, bool(voet)
        for nummer, tekst in voet:
            if nummer is None and (not vervolg or _SLOT.match(tekst)):
                uit.append(tekst)  # klein gedrukt, maar geen noot
            elif nummer is None and (k := next((i for i in range(len(uit) - 1, -1, -1) if isinstance(uit[i], Noot)), None)) is not None:
                uit[k] = Noot(f"{uit[k]} {tekst}")  # loopt door van de vorige bladzijde
            else:
                uit.append(Noot(f"fn {nummer}: {tekst}" if nummer else tekst))
    return uit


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
    dienst.vervang_verwijzingen(db, u, vw)  # koppelen gaat per reeks, in `importeer`
    dienst.koppel(db, u)
    return u


def importeer(db: Session, stelsel: str, gerecht: str, lijst: Callable[..., Iterable[Gelezen]],
              tekst: Callable[[list[str]], str | None], limiet: int | None = None, opnieuw: bool = False,
              melding: Callable[[str], None] = print, c=None,
              verwijzingen: Callable[[str, str], list[Verwijzing]] | None = None, noten: bool = False,
              max_nieuw: int | None = None, bewaak: Callable[[], None] | None = None) -> Resultaat:
    """`lijst(client)` doorlopen en van elke nieuwe uitspraak de pdf inlezen; per uitspraak een commit.

    `noten`: voetnoten uit de bladzijde halen (`pdftekst.regels_en_noten`). Voor de nachtronde: `max_nieuw` begrenst wat
    erbij komt (niet wat bekeken wordt, zodat de achterstand elke nacht kleiner wordt) en `bewaak` mag met `Stop` afbreken."""
    gerechten.zorg(db)
    db.commit()
    res = Resultaat()
    # Opgeslagen, verwijzingen nog niet gekoppeld. Begint met die van de laatste dagen, voor als de vorige ronde hard gestopt is.
    los: list[int] = list(db.scalars(select(Uitspraak.id).where(
        Uitspraak.stelsel_code == stelsel, Uitspraak.opgehaald >= now() - timedelta(days=2))))

    def koppel() -> None:
        while los:
            dienst.koppel_uitgaand(db, los[:KOPPEL_PER])
            db.commit()
            del los[:KOPPEL_PER]

    eigen = c is None
    c = c or http.client()
    try:
        bestaand = set(db.scalars(select(Uitspraak.bron_id).where(Uitspraak.stelsel_code == stelsel)))
        mislukt = set() if opnieuw else set(db.scalars(select(ZonderTekst.wet_id).where(
            ZonderTekst.stelsel_code == stelsel, ZonderTekst.gezien >= now() - OVERSLAAN)))
        gezien: set[str] = set()  # dezelfde zaak kan twee keer in de lijst staan
        for g in lijst(c):
            if limiet and res.bekeken >= limiet:
                break
            if max_nieuw and res.nieuw >= max_nieuw:
                break
            if max_nieuw and res.fouten >= MAX_FOUTEN:
                melding(f"  gestopt na {res.fouten} fouten")
                break
            if g.bron_id in gezien:
                continue
            gezien.add(g.bron_id)
            res.bekeken += 1
            if g.bron_id in bestaand and not opnieuw:
                res.overgeslagen += 1
                continue
            if f"uitspraak:{g.bron_id}"[:80] in mislukt:
                res.overgeslagen += 1
                continue
            if bewaak:
                bewaak()
            try:
                if not gegevensbronnen.mag_importeren(g.pdf_url, commercieel=False):
                    raise PermissionError("de bron staat importeren niet toe (gegevensbronnen.py)")
                r = c.get(g.pdf_url)
                r.raise_for_status()
                t = tekst(_regels(r.content, noten))
                if not t:
                    raise ValueError("pdf zonder tekstlaag")
                u = bewaar(db, stelsel, gerecht, g, t, verwijzingen)
                db.commit()
                los.append(u.id)
                res.nieuw += 1
            except Exception as e:  # noqa: BLE001 — één kapotte uitspraak mag de rest niet tegenhouden
                db.rollback()
                res.fouten += 1
                if _blijvend(e):
                    db.merge(ZonderTekst(stelsel_code=stelsel, wet_id=f"uitspraak:{g.bron_id}"[:80], titel=g.titel[:300], gezien=now()))
                    db.commit()
                melding(f"  {g.bron_id}: {e}")
                continue
            if len(los) >= KOPPEL_PER:
                koppel()
            if res.nieuw % 50 == 0:
                melding(f"  {res.bekeken} bekeken, {res.nieuw} nieuw")
    finally:
        koppel()  # ook als `bewaak` de ronde stopt
        if eigen:
            c.close()
    return res

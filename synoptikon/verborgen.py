"""Stelsels die alleen de beheerder ziet (config.verborgen_stelsels), zolang de voorwaarden van hun bron niet zijn
nagekeken.

De middleware (main.AuthMiddleware) zet per verzoek of ze verborgen zijn; daarna laat elke ORM-query hun wetteksten,
systematiek, begrippen, antwoorden, notities en de geschiedenis daarvan weg, dus ook in keuzelijsten, zoeken en export. Zelf erop letten moet:
* SQL als tekst (`text(...)`): daar geldt het filter niet; zie zoeken.wetsartikelen;
* een cache over profielen heen: neem `nu()` op in de sleutel;
* een thread: die begint zonder verborgen stelsels; start hem met `mee(functie)`.
De CLI en de nachtronde zien alles. Een verdragspagina noemt deze staten nog wel als partij: dat komt uit de bron van
het verdrag."""
from __future__ import annotations

from collections.abc import Callable
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps

from sqlalchemy import and_, event, func, or_, select
from sqlalchemy.orm import ORMExecuteState, Session, with_loader_criteria

from .config import settings

# Stand-in in `nu()` voor wetten die de beheerder zelf toevoegde en nog niet vrijgaf (#516): het is geen stelselcode, dus
# de filters op stelsel_code laten het ongemoeid, terwijl elke cache die al op `nu()` sleutelt vanzelf twee varianten houdt.
EIGEN = "*eigen"

_nu: ContextVar[tuple[str, ...]] = ContextVar("verborgen", default=())


def voor_anderen() -> tuple[str, ...]:
    """Wat iedereen behalve de beheerder niet ziet: de verborgen stelsels en de niet vrijgegeven eigen wetten."""
    return (*settings.verborgen_stelsels, EIGEN)


def eigen_weg() -> bool:
    return EIGEN in nu()


def nu() -> tuple[str, ...]:
    """De stelselcodes die in dit verzoek verborgen zijn; leeg voor de beheerder en buiten een verzoek."""
    return _nu.get()


def zet(ziet_alles: bool) -> None:
    _nu.set(() if ziet_alles else voor_anderen())


@contextmanager
def als(codes: tuple[str, ...]):
    """Binnen dit blok zijn `codes` verborgen (leeg: alles zichtbaar), bijvoorbeeld om een cache op te warmen."""
    token = _nu.set(tuple(codes))
    try:
        yield
    finally:
        _nu.reset(token)


def mee(functie: Callable) -> Callable:
    """`functie` met de verborgen stelsels van nu, voor een thread die namens dit verzoek verder werkt."""
    codes = nu()

    @wraps(functie)
    def uit(*args, **kwargs):
        token = _nu.set(codes)
        try:
            return functie(*args, **kwargs)
        finally:
            _nu.reset(token)
    return uit


def _criteria(codes: tuple[str, ...]) -> list:
    from . import models as m

    per_stelsel = (m.Antwoord, m.Bron, m.Begrip, m.Systematiek, m.Concordantie, m.CorrespondentieArtikel, m.Wettekst,
                   m.Gerecht, m.Uitspraak, m.Dekking, m.ZonderTekst, m.Omzetting)

    # De tabel in plaats van het model: op een model in de subquery zou dit filter zelf ook gelden.
    def ids(model):
        t = model.__table__
        waar = t.c.stelsel_code.in_(codes)
        if model is m.Wettekst:  # ook de eigen wetten die nog niet vrij zijn
            waar = or_(waar, and_(t.c.eigen.is_(True), t.c.vrij.is_(False)))
        return select(t.c.id).where(waar)

    paren = [(m.Stelsel, m.Stelsel.code.not_in(codes)), *((k, k.stelsel_code.not_in(codes)) for k in per_stelsel)]
    if EIGEN in codes:
        paren.append((m.Wettekst, or_(m.Wettekst.eigen.is_(False), m.Wettekst.vrij.is_(True))))
    # Wat eraan hangt, zodat er geen artikel, relatie of koppeling overblijft die naar niets verwijst.
    paren += [(m.WettekstArtikel, m.WettekstArtikel.wettekst_id.not_in(ids(m.Wettekst))),
              (m.BegripRelatie, m.BegripRelatie.van_id.not_in(ids(m.Begrip)) & m.BegripRelatie.naar_id.not_in(ids(m.Begrip))),
              (m.VraagBegrip, m.VraagBegrip.begrip_id.not_in(ids(m.Begrip))),
              (m.AntwoordBron, m.AntwoordBron.bron_id.not_in(ids(m.Bron)))]
    # Eigen inhoud die een stelsel kan noemen: zonder stelsel blijft ze zichtbaar.
    paren += [(k, or_(k.stelsel_code.is_(None), k.stelsel_code.not_in(codes)))
              for k in (m.Notitie, m.Kaart, m.LeessetOnderdeel, m.CasusProbleem)]
    # Een onderzoek van Claude vergelijkt in één tekst, dus helemaal weg zodra er een verborgen stelsel in zit.
    paren.append((m.Onderzoek, and_(*(~("," + m.Onderzoek.stelsels + ",").contains(f",{c},") for c in codes))))
    # De geschiedenis bewaart de inhoud als JSON. Bij een bronkoppeling staat het stelsel er niet in: die telt alleen mee
    # als haar antwoord nog bestaat en zichtbaar is.
    antwoord, w = m.Antwoord.__table__, m.Wijziging

    def uit_json(kolom, veld):
        return func.coalesce(func.json_extract(kolom, f"$.{veld}"), "")

    zichtbaar = select(antwoord.c.id).where(antwoord.c.stelsel_code.not_in(codes))
    paren.append((w, and_(
        *(uit_json(k, "stelsel_code").not_in(codes) for k in (w.oud, w.nieuw)),
        *(uit_json(k, "bron_id").not_in(ids(m.Bron)) for k in (w.oud, w.nieuw)),
        or_(w.soort != "antwoord_bron", uit_json(w.nieuw, "antwoord_id").in_(zichtbaar), uit_json(w.oud, "antwoord_id").in_(zichtbaar)))))
    return [with_loader_criteria(model, regel, include_aliases=True) for model, regel in paren]


_opties: dict[tuple[str, ...], list] = {}


@event.listens_for(Session, "do_orm_execute")
def _filter(stand: ORMExecuteState) -> None:
    codes = nu()
    # Relaties krijgen het filter van de query waar ze bij horen (propagate_to_loaders).
    if codes and stand.is_select and not stand.is_column_load and not stand.is_relationship_load:
        if codes not in _opties:
            _opties[codes] = _criteria(codes)
        stand.statement = stand.statement.options(*_opties[codes])

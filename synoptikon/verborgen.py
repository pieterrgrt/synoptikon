"""Stelsels die alleen de beheerder ziet (config.verborgen_stelsels), zolang de voorwaarden van hun bron niet zijn
nagekeken.

De middleware (main.AuthMiddleware) zet per verzoek of ze verborgen zijn; daarna laat elke ORM-query hun wetteksten,
systematiek, begrippen en antwoorden weg, dus ook in keuzelijsten, zoeken en export. Zelf erop letten moet:
* SQL als tekst (`text(...)`): daar geldt het filter niet; zie zoeken.wetsartikelen;
* een cache over profielen heen: neem `nu()` op in de sleutel;
* een thread: die begint zonder verborgen stelsels; start hem met `mee(functie)`.
De CLI en de nachtronde zien alles. Een verdragspagina noemt deze staten nog wel als partij: dat komt uit de bron van
het verdrag."""
from __future__ import annotations

from collections.abc import Callable
from contextvars import ContextVar
from functools import wraps

from sqlalchemy import event, select
from sqlalchemy.orm import ORMExecuteState, Session, with_loader_criteria

from .config import settings

_nu: ContextVar[tuple[str, ...]] = ContextVar("verborgen", default=())


def nu() -> tuple[str, ...]:
    """De stelselcodes die in dit verzoek verborgen zijn; leeg voor de beheerder en buiten een verzoek."""
    return _nu.get()


def zet(ziet_alles: bool) -> None:
    _nu.set(() if ziet_alles else settings.verborgen_stelsels)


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
        return select(t.c.id).where(t.c.stelsel_code.in_(codes))

    paren = [(m.Stelsel, m.Stelsel.code.not_in(codes)), *((k, k.stelsel_code.not_in(codes)) for k in per_stelsel)]
    # Wat eraan hangt, zodat er geen artikel, relatie of koppeling overblijft die naar niets verwijst.
    paren += [(m.WettekstArtikel, m.WettekstArtikel.wettekst_id.not_in(ids(m.Wettekst))),
              (m.BegripRelatie, m.BegripRelatie.van_id.not_in(ids(m.Begrip)) & m.BegripRelatie.naar_id.not_in(ids(m.Begrip))),
              (m.VraagBegrip, m.VraagBegrip.begrip_id.not_in(ids(m.Begrip))),
              (m.AntwoordBron, m.AntwoordBron.bron_id.not_in(ids(m.Bron)))]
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

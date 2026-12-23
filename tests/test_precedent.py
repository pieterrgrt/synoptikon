"""Gerechtenhiërarchie en bindende werking (stare decisis) in de common-law-stelsels."""
from datetime import date

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from synoptikon.db import session
from synoptikon.models import Base, Gerecht, Stelsel, Uitspraak
from synoptikon.seed.stelsels import STELSELS
from synoptikon.services import gerechten, precedent


def _u(gerecht_code: str | None, stelsel_code: str = "EN", datum: date | None = None) -> Uitspraak:
    return Uitspraak(
        stelsel_code=stelsel_code,
        gerecht_code=gerecht_code,
        bron_id="test-precedent",
        citatie="test",
        datum=datum,
    )


def test_werking_binnen_engeland():
    with session() as s:
        gerechten.zorg(s)
        # EWCA bindt EWHC (en UKSC bindt alle lagere Engelse gerechten).
        assert precedent.werking(s, _u("EN-EWCA"), "EN-EWHC") == "bindend"
        assert precedent.werking(s, _u("EN-UKSC"), "EN-EWHC") == "bindend"
        assert precedent.werking(s, _u("EN-EWCA"), "EN-CC") == "bindend"
        # De EWCA bindt zichzelf (Young v Bristol Aeroplane); de UKSC doet dat niet (Practice Statement 1966).
        assert precedent.werking(s, _u("EN-EWCA"), "EN-EWCA") == "bindend"
        assert precedent.werking(s, _u("EN-UKSC"), "EN-UKSC") == "overtuigend"
        assert precedent.werking(s, _u("EN-EWHC"), "EN-UKSC") == "overtuigend"
        # Historische House of Lords bond lagere Engelse gerechten.
        assert precedent.werking(s, _u("EN-UKHL"), "EN-EWHC") == "bindend"


def test_werking_tussen_common_law_stelsels():
    with session() as s:
        gerechten.zorg(s)
        # HCA-uitspraak overtuigt in Nieuw-Zeeland, maar bindt binnen Australië.
        assert precedent.werking(s, _u("AU-HCA", "AU"), "NZ-SC") == "overtuigend"
        assert precedent.werking(s, _u("AU-HCA", "AU"), "AU-NSWCA") == "bindend"
        # Geen stelsel in Synoptikon gaat nog naar de Privy Council: een UKPC-uitspraak overtuigt daar alleen.
        assert precedent.PRIVY_COUNCIL_STELSELS == []
        assert precedent.werking(s, _u("EN-UKPC"), "AU-HCA") == "overtuigend"
        # UKHL-uitspraak uit 1980 is voor een Australisch gerecht nu overtuigend (sinds 1986 geen beroep op Londen).
        ukhl = _u("EN-UKHL", datum=date(1980, 1, 1))
        assert precedent.werking(s, ukhl, "AU-HCA") == "overtuigend"
        assert precedent.werking(s, ukhl, "AU-NSWCA") == "overtuigend"
        # Provinciale hoven in Canada binden zichzelf; het federale hof doet dat ook; SCC niet.
        assert precedent.werking(s, _u("CA-ONCA", "CA"), "CA-ONCA") == "bindend"
        assert precedent.werking(s, _u("CA-ONCA", "CA"), "CA-BCCA") == "overtuigend"
        assert precedent.werking(s, _u("CA-SCC", "CA"), "CA-SCC") == "overtuigend"
        assert precedent.werking(s, _u("CA-SCC", "CA"), "CA-ONCA") == "bindend"


def test_ukpc_bindt_stelsel_uit_lijst(monkeypatch):
    with session() as s:
        gerechten.zorg(s)
        monkeypatch.setitem(precedent.BUITENLANDS_BOVEN, "EN-UKPC", ["AU"])
        assert precedent.werking(s, _u("EN-UKPC"), "AU-HCA") == "bindend"
        assert precedent.werking(s, _u("EN-UKPC"), "NZ-SC") == "overtuigend"


def test_werking_civil_law_en_onbekend():
    with session() as s:
        gerechten.zorg(s)
        assert precedent.werking(s, _u("EN-UKSC"), "NL-HR") == "geen"
        assert precedent.werking(s, _u("NL-HR", "NL"), "EN-EWHC") == "geen"
        assert precedent.werking(s, _u(None), "EN-EWHC") == "onbekend"
        assert precedent.werking(s, _u("EN-EWCA"), "bestaat-niet") == "onbekend"


def test_werking_overzicht_groepeert_alle_gerechten():
    with session() as s:
        gerechten.zorg(s)
        overzicht = precedent.werking_overzicht(s, _u("EN-UKSC"))
        assert set(overzicht) == {"bindend", "overtuigend", "geen", "onbekend"}
        totaal = sum(len(v) for v in overzicht.values())
        assert totaal == len(s.scalars(select(Gerecht)).all())
        assert any(g.code == "EN-EWHC" for g in overzicht["bindend"])
        assert any(g.code == "EN-UKSC" for g in overzicht["overtuigend"])
        assert any(g.code == "NL-HR" for g in overzicht["geen"])
        assert not overzicht["onbekend"]


def test_zorg_voegt_nieuwe_gerechten_toe_zonder_fk_fout(tmp_path):
    """Op een schone database met alleen de stelsels: zorg voegt de nieuwe gerechten toe en is idempotent."""
    eng = create_engine(f"sqlite:///{tmp_path}/schoon.db")
    Base.metadata.create_all(eng)
    with Session(eng) as s:
        for code, naam, taal, *_ in STELSELS:
            s.add(Stelsel(code=code, naam=naam, taal=taal))
        s.commit()
        stelsels = {r[0] for r in STELSELS}
        verwacht = sum(1 for g in gerechten.GERECHTEN if g[1] in stelsels)
        assert gerechten.zorg(s) == verwacht
        s.commit()
        assert gerechten.zorg(s) == 0
        s.commit()
        assert s.get(Gerecht, "EN-EWCA") is not None
        assert s.get(Gerecht, "EN-UKHL").niveau == 1
        assert s.get(Gerecht, "CA-SCC").stelsel_code == "CA"
        assert s.get(Gerecht, "AU-HCA").stelsel_code == "AU"
        assert s.get(Gerecht, "NZ-SC").stelsel_code == "NZ"
        assert s.get(Gerecht, "IE-SC").stelsel_code == "IE"
        assert s.get(Gerecht, "HK-CFA").stelsel_code == "HK"
        assert s.get(Gerecht, "ZA-ZACC").stelsel_code == "ZA"
        # SG en IN hebben nog geen stelselrij en hun gerechten zijn daarom weggelaten.
        assert s.get(Gerecht, "SG-SC") is None
        assert s.get(Gerecht, "IN-SC") is None


def test_gerechten_staan_er_maar_een_keer_in():
    """Twee PR's met hetzelfde gerecht mogen elkaar na de merge niet stil overlappen."""
    codes = [g[0] for g in gerechten.GERECHTEN]
    assert len(codes) == len(set(codes))
    hoven = [(g[1], g[3]) for g in gerechten.GERECHTEN]
    assert len(hoven) == len(set(hoven))

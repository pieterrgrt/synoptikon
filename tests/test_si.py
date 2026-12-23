"""SI: importer voor PISRS met verzonnen blokken (geen netwerk), register, bronregel en citeerwijze (#181, #316)."""
import pytest
from sqlalchemy import select

from synoptikon.db import session
from synoptikon.importers import bronnen_wereld, pisrs, register
from synoptikon.models import Profiel, Stelsel
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken


def _blok(soort, tekst):
    return {"struktura": soort, "vsebina": tekst}


def test_opschrift_voor_of_na_het_nummer_en_geschrapte_artikelen():
    a = pisrs.artikelen([
        _blok("del", "PRVI DEL"), _blok("clen", "Naslov spredaj"), _blok("clen", "1.\xa0člen"),
        _blok("odstavek", "Prvi <a href='x'>odstavek</a>."), _blok("alinea", "- točka;"),
        _blok("poglavje", "I. poglavje"), _blok("clen", "3.a člen"), _blok("clen", "(naslov zadaj)"),
        _blok("tabela", "<table><tr><td>ena</td><td>dve</td></tr></table>"),
        _blok("clen", "4. člen"), _blok("clen", '<div><b>(črtan)</b></div>'),
        _blok("odsek", "Naslov odseka"), _blok("odstavek", "hoort nergens bij")])
    assert [(x.nummer, x.opschrift, x.tekst) for x in a] == [
        ("1", "Naslov spredaj", "Prvi odstavek.\n\n- točka;"), ("3a", "naslov zadaj", "ena dve"), ("4", None, "(črtan)")]
    assert (a[0].pad, a[1].pad) == ("PRVI DEL", "PRVI DEL › I. poglavje")


def test_opschrift_in_hetzelfde_blok():
    a = pisrs.artikelen([
        _blok("clen", "14. člen (označevanje cen)"), _blok("odstavek", "Tekst."),
        _blok("clen", "15. člen (prenehal veljati)"), _blok("odstavek", "weg"),
        _blok("clen", "98.a člen (pojem)"), _blok("odstavek", "Nog tekst.")])
    assert [(x.nummer, x.opschrift, x.tekst) for x in a] == [("14", "označevanje cen", "Tekst."), ("98a", "pojem", "Nog tekst.")]


def test_hoogste_versie_en_ongeldig_id():
    kaart = {"data": {"datoteke": [{"npbVerzija": {"id": i, "naziv": n}} for i, n in
                                   [(9, "Osnovni"), (5, "NPB 2"), (3, "NPB 10")]]}}
    assert pisrs.laatste_versie(kaart) == (3, "NPB 10")
    with pytest.raises(ValueError):
        pisrs.haal_op("../x")


def test_register_bron_inventaris_en_citeerwijze():
    assert [(w.wet, w.id) for w in register.WETTEN if w.stelsel == "SI"] == [
        (None, "ZAKO1263"), ("Ustava", "USTA1"), ("ZGD-1", "ZAKO4291"), ("ZVPot", "ZAKO7054"), ("ZPP", "ZAKO1212")]
    assert bronnen_wereld.status(bronnen_wereld.per_code()["SI"]) == "importer"
    bron = gegevensbronnen.van("https://pisrs.si/pregledPredpisa?id=ZAKO1263")
    assert bron is not None and bron.stelsel == "SI" and bron.hergebruik == "onbekend"
    # OZ is ook de Tsjechische Občanský zákoník; zoals bij andere gedeelde afkortingen zijn beide geldig.
    assert ("SI", "5", None) in [(r.stelsel, r.nummer, r.wet) for r in herken("art. 5 OZ")]
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("art. 10 ZVPot")] == [("SI", "10", "ZVPot")]
    with session() as s:
        assert s.get(Stelsel, "SI") is not None
        assert all("SI" not in (p.stelsels or "").split(",") for p in s.scalars(select(Profiel)))

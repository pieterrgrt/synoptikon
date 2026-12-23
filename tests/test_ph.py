"""PH: Lawphil (Grondwet, Civil Code, Revised Penal Code; fixtures zonder netwerk) (#247)."""
from pathlib import Path

from sqlalchemy import delete, select

from synoptikon import db as database
from synoptikon.importers import bronnen_wereld, lawphil, register, store
from synoptikon.models import Profiel, Stelsel, Wettekst
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def _parse(naam: str):
    return lawphil.parse((FIX / f"ph_{naam}_kort.html").read_bytes(), naam)


def test_grondwet_nummers_en_koppen():
    g = _parse("grondwet")
    nummers = [a.nummer for a in g.artikelen]
    assert nummers[:3] == ["I", "II.1", "II.2"] and g.titel.startswith("1987 CONSTITUTION")
    per = {a.nummer: a for a in g.artikelen}
    assert per["II.1"].tekst.startswith("The Philippines is a democratic and republican State")
    assert per["II.1"].pad.startswith("ARTICLE II. DECLARATION OF PRINCIPLES")
    assert per["I"].tekst.startswith("The national territory comprises")


def test_civil_code_artikelen_en_alinea():
    g = _parse("cc")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "7", "1156"]
    per = {a.nummer: a for a in g.artikelen}
    assert "\n\n" in per["7"].tekst and per["7"].tekst.endswith("shall be void.")
    assert per["1156"].pad == "BOOK IV Obligations and Contracts › TITLE I OBLIGATIONS"
    assert per["1"].pad == "PRELIMINARY TITLE › CHAPTER 1 Effect and Application of Laws"


def test_penal_code_opschrift_letternummer_en_lijst():
    g = _parse("rpc")
    per = {a.nummer: a for a in g.artikelen}
    assert list(per) == ["1", "2", "2-A"]
    assert per["1"].opschrift == "Time when Act takes effect"
    assert per["2"].opschrift == "Application of its provisions" and "2. Should forge" in per["2"].tekst
    assert per["2"].pad.startswith("BOOK ONE. GENERAL PROVISIONS › TITLE ONE.")


def test_lokale_import_van_fixture():
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "PH"))
        s.commit()
    with database.session() as s:
        w = store.sla_op(s, "PH", _parse("rpc"))
        assert (w.stelsel_code, w.aantal, len(w.artikelen)) == ("PH", 3, 3)
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "PH"))
        s.commit()


def test_register_bron_en_inventaris():
    ph = [w for w in register.WETTEN if w.stelsel == "PH"]
    assert [(w.wet, w.importer) for w in ph] == [(None, "lawphil"), ("Const", "lawphil"), ("RPC", "lawphil"), ("RCC", "lawphil")]
    bron = gegevensbronnen.van("https://lawphil.net/consti/cons1987.html")
    assert bron is not None and bron.stelsel == "PH" and bron.hergebruik == "nee"
    inv = bronnen_wereld.per_code()
    assert bronnen_wereld.status(inv["PH"]) == "importer" and "CC BY-NC" in inv["PH"].reden


def test_my_en_bd_geen_bron_met_reden():
    inv = bronnen_wereld.per_code()
    assert bronnen_wereld.status(inv["MY"]) == "geen_bron" and "processFile.php" in inv["MY"].reden
    assert bronnen_wereld.status(inv["BD"]) == "geen_bron" and "zonder licentie" in inv["BD"].reden


def test_ph_staat_in_stelsels_en_in_geen_profiel():
    with database.session() as s:
        assert s.get(Stelsel, "PH") is not None
        for p in s.scalars(select(Profiel)):
            assert "PH" not in (p.stelsels or "").split(",")


def test_filipijnse_verwijzing():
    def vind(tekst):
        return [(r.stelsel, r.nummer, r.wet) for r in herken(tekst)]
    assert vind("art. 2-A RPC") == [("PH", "2-A", "RPC")]
    assert vind("art. II.1 Const") == [("PH", "II.1", "Const")]

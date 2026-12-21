"""BG: Държавен вестник, КМЧП-fixture en beperkt register (#182)."""
from pathlib import Path

from sqlalchemy import delete

from synoptikon import db as database
from synoptikon.importers import bronnen_wereld, dv_parliament, register, store
from synoptikon.models import Wettekst
from synoptikon.services import dekking, gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def test_parse_kmpp_artikelen_koppen_en_slotbepalingen():
    g = dv_parliament.parse((FIX / "bg_kmpp_kort.html").read_bytes(), "292")
    assert (g.wet_id, g.versie, g.ruw_extensie) == ("292", "DV 42/2005", "html")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "111", "124"]
    per = {a.nummer: a for a in g.artikelen}
    assert per["1"].opschrift == "Предмет"
    assert per["1"].pad == "ЧАСТ ПЪРВА · ОСНОВНИ РАЗПОРЕДБИ › Глава първа · ОБХВАТ НА КОДЕКСА"
    assert per["1"].tekst.startswith("(1) Разпоредбите") and "\n\n(2)" in per["1"].tekst
    assert per["2"].opschrift == "Принцип на най-тясната връзка"  # ook <i>, niet alleen <em>
    assert per["111"].pad.endswith("Раздел II · Неоснователно обогатяване. Водене на чужда работа без пълномощие")
    assert "§ 1" not in per["124"].tekst and "отменя" not in per["124"].tekst


def test_lokale_import_van_fixture():
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "BG"))
        s.commit()
    g = dv_parliament.parse((FIX / "bg_kmpp_kort.html").read_bytes(), "292")
    with database.session() as s:
        w = store.sla_op(s, "BG", g, wet="КМЧП")
        assert (w.stelsel_code, w.aantal, len(w.artikelen)) == ("BG", 4, 4)
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "BG"))
        s.commit()


def test_register_bron_inventaris_en_dekking_bg():
    bg = [w for w in register.WETTEN if w.stelsel == "BG"]
    assert len(bg) == 1
    assert (bg[0].wet, bg[0].importer, bg[0].id) == ("КМЧП", "dv_parliament", "292")
    bron = gegevensbronnen.van("https://dv.parliament.bg/DVWeb/showMaterialDV.jsp?idMat=292")
    assert bron is not None and bron.stelsel == "BG" and bron.hergebruik == "onbekend"
    inv = bronnen_wereld.per_code()["BG"]
    assert bronnen_wereld.status(inv) == "importer" and "overige" in inv.reden
    assert dekking._selectie("BG").methode == "selectie" and len(dekking._selectie("BG").officieel) == 1


def test_bulgaarse_verwijzing():
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("art. 1 КМЧП")] == [("BG", "1", "КМЧП")]

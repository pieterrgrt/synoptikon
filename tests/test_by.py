"""BY: pravo.by (fixture zonder netwerk); AD, VA, XK gepland, MC en SM geen_bron, TW al importer (#234)."""
from pathlib import Path

from sqlalchemy import delete, select

from synoptikon import db as database
from synoptikon.importers import bronnen_wereld, pravo_by, register, store
from synoptikon.models import Profiel, Stelsel, Wettekst
from synoptikon.services import dekking, gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def _parse():
    return pravo_by.parse((FIX / "by_gk_kort.html").read_bytes(), "hk9800218")


def test_artikelen_koppen_en_versie():
    g = _parse()
    assert (g.ruw_extensie, g.versie, g.titel) == ("html", "2026-03-16", "Гражданский кодекс Республики Беларусь")
    assert g.bron_url == "https://pravo.by/document/?guid=3871&p0=hk9800218"
    assert [a.nummer for a in g.artikelen] == ["1", "39-1", "40", "2", "3"]
    per = {a.nummer: a for a in g.artikelen}
    assert per["1"].opschrift == "Отношения, регулируемые гражданским законодательством"
    assert per["1"].pad == "РАЗДЕЛ I – ОБЩИЕ ПОЛОЖЕНИЯ › ПОДРАЗДЕЛ 1 – ОСНОВНЫЕ ПОЛОЖЕНИЯ › ГЛАВА 1 – ГРАЖДАНСКОЕ ЗАКОНОДАТЕЛЬСТВО"
    assert len(per["1"].tekst.split("\n\n")) == 4 and "Сноска" not in per["1"].tekst
    assert per["2"].pad.endswith("ГЛАВА 2 – ГРАЖДАНЕ") and "ГЛАВА 1" not in per["2"].pad
    assert per["39-1"].opschrift == "Особый порядок"
    assert per["40"].tekst == "Утратила силу"
    assert per["3"].tekst.split("\n\n") == ["Первая алинея в строке заголовка.", "Вторая алинея."]
    # Het overzicht vooraan en de bijlage met eigen nummering blijven buiten beeld.
    assert not any("оглавлении" in a.tekst or "приложения" in (a.opschrift or "") for a in g.artikelen)


def test_lokale_import_van_fixture():
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "BY"))
        s.commit()
    with database.session() as s:
        w = store.sla_op(s, "BY", _parse())
        assert (w.stelsel_code, w.aantal, len(w.artikelen)) == ("BY", 5, 5)
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "BY"))
        s.commit()


def test_register_bron_inventaris_en_dekking_by():
    by = [w for w in register.WETTEN if w.stelsel == "BY"]
    assert [(w.wet, w.id) for w in by] == [(None, "hk9800218"), ("ГПК РБ", "hk9900238"), ("ЗоЗПП", "H10200090"), ("Конст. РБ", "V19402875")]
    assert all(w.importer == "pravo_by" for w in by)
    bron = gegevensbronnen.van("https://pravo.by/document/?guid=3871&p0=hk9800218")
    assert bron is not None and bron.stelsel == "BY"
    inv = bronnen_wereld.per_code()["BY"]
    assert bronnen_wereld.status(inv) == "importer" and "22-12-2026" in inv.reden
    assert dekking._selectie("BY").methode == "selectie" and len(dekking._selectie("BY").officieel) == 4


def test_by_staat_in_stelsels_en_in_geen_profiel():
    with database.session() as s:
        assert s.get(Stelsel, "BY") is not None
        for p in s.scalars(select(Profiel)):
            assert "BY" not in (p.stelsels or "").split(",")


def test_wit_russische_verwijzing():
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("art. 39-1 ГК РБ")] == [("BY", "39-1", None)]  # hoofdwet
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("art. 5 ГПК РБ")] == [("BY", "5", "ГПК РБ")]


def test_inventaris_overige_stelsels():
    per = bronnen_wereld.per_code()
    for c in ("AD", "VA", "XK"):
        assert bronnen_wereld.status(per[c]) == "gepland" and per[c].bron and "22-12-2026" in per[c].reden, c
    for c, woord in (("MC", "time-out"), ("SM", "ClaudeBot")):
        inv = per[c]
        assert bronnen_wereld.status(inv) == "geen_bron" and woord in inv.reden and "22-12-2026" in inv.reden
        m = dekking._geen_bron(c)
        assert (m.methode, m.officieel) == ("geen_bron", set()) and woord in m.reden
    assert bronnen_wereld.status(per["TW"]) == "importer"

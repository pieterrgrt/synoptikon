"""TJ: ncz.tj (#311), fixture zonder netwerk."""
from pathlib import Path

from synoptikon import db as database
from synoptikon.importers import bronnen_wereld, ncz_tj, register
from synoptikon.models import Stelsel
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def test_burgerlijk_wetboek():
    g = ncz_tj.parse((FIX / "tj_gk_kort.html").read_bytes(), "gk")
    # de inhoudsopgave (ook een kop met losse regel erachter) telt niet mee
    assert [a.nummer for a in g.artikelen] == ["1", "2", "1351"]
    assert g.versie == "2025-05-14"
    assert g.artikelen[0].opschrift == "Гражданское законодательство"
    assert g.artikelen[0].pad.endswith("ГЛАВА 1. ГРАЖДАНСКОЕ ЗАКОНОДАТЕЛЬСТВО")
    assert "Рахмон" not in g.artikelen[-1].tekst and "Президент" not in g.artikelen[-1].tekst


def test_nummers_koppen_en_einde():
    pagina = """<div class="field-name-body"><div>(от 22 мая 2016 г.)</div><div>Глава первая</div><div>ОСНОВЫ</div>
    <div>Статья 1</div><div>Текст.</div><div>Президент</div><div>Статья 64(1). Имя (в редакции Закона)</div><p>Ещё.</p>
    <div>Статья 235.1. Другое</div><div>Текст два.</div><div>ПЕРЕХОДНЫЕ ПОЛОЖЕНИЯ</div><div>Хвост.</div></div></article>"""
    g = ncz_tj.parse(pagina.encode(), "x")
    assert [(a.nummer, a.opschrift) for a in g.artikelen] == [("1", None), ("64-1", "Имя"), ("235.1", "Другое")]
    assert g.artikelen[0].pad == "Глава первая ОСНОВЫ" and g.versie == "2016-05-22"
    assert g.artikelen[-1].tekst == "Текст два."


def test_register_stelsel_en_verwijzing():
    tj = {w.id for w in register.WETTEN if w.stelsel == "TJ"}
    assert tj == set(ncz_tj.PAGINAS)
    assert bronnen_wereld.status(bronnen_wereld.per_code()["TJ"]) == "importer"
    assert gegevensbronnen.van(ncz_tj.BASIS + "x").stelsel == "TJ"
    with database.session() as s:
        assert s.get(Stelsel, "TJ") is not None
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("art. 12 ГК РТ")] == [("TJ", "12", None)]  # None: het wetboek zelf

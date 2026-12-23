"""TM: importer voor de codes van de Mejlis (kleine fixture, geen netwerk), registerregels en citeerregels (#317)."""
from pathlib import Path

from synoptikon.importers import bronnen_wereld, mejlis, register
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def test_code_zonder_invoeringswet_met_superschriften():
    g = mejlis.parse((FIX / "mejlis_kort.html").read_bytes(), "12", titel="Трудовой кодекс")
    assert [a.nummer for a in g.artikelen] == ["1", "91", "91-1", "92-1"]
    a = g.artikelen[0]
    assert a.opschrift == "Цели и задачи трудового законодательства"
    assert a.pad == "РАЗДЕЛ I ОБЩИЕ ПОЛОЖЕНИЯ › Глава 1. Общие положения"
    assert a.tekst.startswith("1. Целями") and "\n\n2. Задачами" in a.tekst
    assert "voet" not in g.artikelen[-1].tekst


def test_register_bron_en_inventaris():
    w = [w for w in register.WETTEN if w.stelsel == "TM"]
    assert [x.id for x in w] == ["6", "23", "12", "16"] and all(x.importer == "mejlis" for x in w)
    assert any(b.stelsel == "TM" for b in gegevensbronnen.BRONNEN)
    assert bronnen_wereld.status(bronnen_wereld.per_code()["TM"]) == "importer"


def test_citeerregel():
    assert [(r.stelsel, r.wet, r.nummer) for r in herken("ст. 91-1 ГК ТМ")] == [("TM", None, "91-1")]  # None: het hoofdwetboek
    assert [(r.stelsel, r.wet, r.nummer) for r in herken("статья 12 ТК ТМ")] == [("TM", "ТК ТМ", "12")]


def test_kop_zonder_spatie_kleine_niveaus_en_bijlage():
    regels = ["РАЗДЕЛ VIII. ПРИМЕНЕНИЕ", "Статья 1. Утвердить кодекс.", "раздел I. ОБЩИЕ ПОЛОЖЕНИЯ", "Статья 1. Основные понятия", "Текст кодекса и ещё текст кодекса.",
              "Статья 2.Право прокурора", "Прокурор вправе.", "Приложение № 1", "ПОЛОЖЕНИЕ О СУДЕ"]
    a = mejlis.artikelen(regels)
    assert [(x.nummer, x.opschrift) for x in a] == [("1", "Основные понятия"), ("2", "Право прокурора")]
    assert a[0].pad == "раздел I. ОБЩИЕ ПОЛОЖЕНИЯ" and a[1].tekst == "Прокурор вправе."

"""Rusland (#310): parser van kremlin.ru, register en citeerwijze."""
from __future__ import annotations

from synoptikon.importers import bronnen_wereld, kremlin, register
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken


def _parse(tekst: str, wet_id: str = "7279"):
    return kremlin.parse(tekst.encode(), wet_id)


def test_koppen_lid_en_ondertekening():
    g = _parse("<h4>Раздел I. Общие положения</h4><p>Глава 1. Законодательство</p><p>Статья 1. Начала</p>"
               "<p>1.&nbsp;Первая часть.</p><p>Президент Российской Федерации назначает.</p>"
               "<p>Президент Российской Федерации Б.Ельцин</p><p>Москва, Кремль</p>")
    [a] = g.artikelen
    assert (a.nummer, a.opschrift, a.pad) == ("1", "Начала", "Раздел I. Общие положения › Глава 1. Законодательство")
    assert a.tekst == "1. Первая часть.\n\nПрезидент Российской Федерации назначает."


def test_verdwenen_superscript_wordt_een_onderverdeling():
    koppen = ["8", "81", "9", "65", "1061", "1062", "107", "123", "1237-1", "124"]
    g = _parse("".join(f"<p>Статья {n}. X</p><p>Tekst.</p>" for n in koppen))
    assert [a.nummer for a in g.artikelen] == ["8", "8.1", "9", "65", "106.1", "106.2", "107", "123", "123.7-1", "124"]


def test_grondwet_superscript_in_de_html():
    g = _parse('<div itemprop="articleBody"><h3><span>Статья 67</span></h3><p>Tekst.</p>'
               '<h3><span>Статья 67<sup>1</sup></span></h3><p>Tekst.</p></div></article>', kremlin.GRONDWET_ID)
    assert [a.nummer for a in g.artikelen] == ["67", "67.1"]
    assert g.bron_url == kremlin.GRONDWET


def test_register_bron_en_citeren_ru():
    ru = [w for w in register.WETTEN if w.stelsel == "RU"]
    assert [(w.wet, w.id) for w in ru] == [(None, "7279"), (None, "8804"), (None, "17547"), (None, "24743"), ("Закон об ООО", "11994"), ("ГПК РФ", "18837"), ("АПК РФ", "18937"),
                                                   ("Конституция РФ", "constitution")]
    for w in ("Закон об ООО", "ГПК РФ", "АПК РФ"):
        assert w in {x.wet for x in ru}
    assert bronnen_wereld.status(bronnen_wereld.per_code()["RU"]) == "importer"
    bron = gegevensbronnen.van(kremlin.BASIS + "7279")
    assert bron is not None and bron.stelsel == "RU" and bron.hergebruik == "open"
    assert [(r.stelsel, r.nummer) for r in herken("ст. 123.7-1 ГК РФ")] == [("RU", "123.7-1")]
    assert [(r.stelsel, r.nummer) for r in herken("ст. 15 ГПК РФ")] == [("RU", "15")]
    assert [(r.stelsel, r.nummer) for r in herken("ст. 9 Закон об ООО")] == [("RU", "9")]


def test_naad_tussen_twee_stukken_en_tussenkopjes():
    heel = kremlin.plak(["<p>Статья 41. Патронаж над совершеннолетни</p>", "<p>ми</p><p>Догов</p>",
                         "<p>ор.</p><p>8. Производственные кооперативы</p><p>(Дополнение подпараграфом - закон)</p>"
                         "<p>Статья 42. X</p><p>2. Утратил силу. (В редакции закона)</p>"])
    a, b = _parse(heel).artikelen
    assert (a.opschrift, a.tekst) == ("Патронаж над совершеннолетними", "Договор.")
    assert b.tekst == "2. Утратил силу. (В редакции закона)"
    assert b.pad == "8. Производственные кооперативы"


def test_alinea_die_met_razdel_begint_is_geen_kop():
    g = _parse("<p>Раздел III. Общая часть</p><p>Статья 1050. Раздел</p><p>Раздел имущества производится.</p>"
               "<p>Статья 1051. X</p><p>Tekst.</p><p>Раздел второй</p><p>Статья 1052. Y</p><p>Tekst.</p>")
    assert g.artikelen[0].tekst == "Раздел имущества производится."
    assert [a.pad for a in g.artikelen] == ["Раздел III. Общая часть"] * 2 + ["Раздел второй"]


def test_ao_wet_en_consumentenwet_hebben_geen_registerregel():
    """#498: geen vrije officiële bron; de citeerregels blijven, maar er is niets om te importeren."""
    assert not {w.wet for w in register.WETTEN if w.stelsel == "RU"} & {"Закон об АО", "ЗоЗПП"}
    assert "208-ФЗ" in gegevensbronnen.van(kremlin.BASIS + "7279").toelichting

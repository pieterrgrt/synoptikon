"""Oman (qanoon.om) en Qatar (Al Meezan), #272, zonder netwerk."""
from pathlib import Path

from synoptikon import db as database
from synoptikon.importers import al_meezan, bronnen_wereld, om, register
from synoptikon.models import Stelsel, Wettekst
from synoptikon.services import gegevensbronnen, wetboek
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def test_oman_artikelen_en_koppen():
    g = om.parse((FIX / "om_basis_kort.html").read_bytes(), "2021/l2021006")
    assert (g.versie, g.bron_url) == ("2021", "https://qanoon.om/p/2021/l2021006/")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3"]
    assert g.artikelen[0].tekst.startswith("سلطنة عمان")
    assert g.artikelen[0].pad == "الباب الأول · الدولة ونظام الحكم"


def test_oman_herhaald_artikel_voetnoot_en_nummer_achteraan():
    pagina = ('<div class="entry-content"><p>المادة (١)</p><p>أول.[١]</p><p>المادة (١) مكررا</p><p>مضاف.</p>'
              '<p>الفصل الثاني المادة (٢)</p><p>ثان كما في المادة (١)</p>'
              '<p>[١] معدل بموجب المرسوم السلطاني رقم ٥ / ٢٠٢٢.</p></div><!-- .entry-content -->').encode()
    g = om.parse(pagina, "2008/rd2008068")
    assert [a.nummer for a in g.artikelen] == ["1", "1 مكررا", "2"]
    assert g.artikelen[0].tekst == "أول."
    assert g.artikelen[2].tekst == "ثان كما في المادة (١)"  # een verwijzing is geen nieuw artikel
    assert g.versie == "2022"


def test_oman_koppen_per_niveau_en_geen_zoekwoorden():
    pagina = ('<div class="entry-content"><p>الباب الأول<br>أ<br><br>الفصل الأول<br>ب[٧]</p><p>المادة (١)</p><p>أول.</p>'
              '<p>الفصل الثاني<br>ج</p><p>المادة (٢)</p><p>ثان.</p><p>2013/29 29/2013 ٢٠١٣/٢٩</p>'
              '<p>الفرع الأول<br>القانون<br>المادة (٣)</p><p>ثالث.</p></div><!-- .entry-content -->').encode()
    g = om.parse(pagina, "2013/rd2013029")
    assert [a.pad for a in g.artikelen] == [
        "الباب الأول · أ › الفصل الأول · ب", "الباب الأول · أ › الفصل الثاني · ج",
        "الباب الأول · أ › الفصل الثاني · ج › الفرع الأول · القانون"]
    assert g.artikelen[1].tekst == "ثان."


def test_qatar_artikelen_uit_de_boom():
    g = al_meezan.parse((FIX / "qa_penal_kort.json").read_bytes(), "415d8273")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3", "4", "9", "10", "11", "12"]
    assert g.versie == "2020-01-19"
    assert all(a.tekst and a.pad and "<" not in a.tekst for a in g.artikelen)


def test_qatar_ingetrokken_invoering_en_herhaald():
    artikel = lambda titel, tekst="نص.", weg=False: {"title": titel, "description": tekst, "isCancel": weg}
    data = {"data": {"title": "ق", "publishDate": "2004-01-01T00:00:00", "sections": [{"title": "الباب", "almawad": [
        artikel("مادة 1 (إصدار)"), artikel("مادة 1  معدلة", "<div>أ<br>ب</div>"), artikel("مادة 2", weg=True),
        artikel("مادة 3 ملغاة"), artikel("مادة 77 (77 مكرراً)"), artikel("مادة 77 (77 مكرراً 2)")]}]}}
    import json
    g = al_meezan.parse(json.dumps(data).encode(), "x")
    assert [a.nummer for a in g.artikelen] == ["1", "77 مكرر", "77 مكرر 2"]
    assert g.artikelen[0].tekst == "أ\n\nب"


def test_register_inventaris_bron_en_verwijzing():
    per = bronnen_wereld.per_code()
    with database.session() as s:
        for code in ("OM", "QA"):
            assert s.get(Stelsel, code) is not None
            assert bronnen_wereld.status(per[code]) == "importer"
    assert len([w for w in register.WETTEN if w.stelsel == "OM"]) == 9
    assert len([w for w in register.WETTEN if w.stelsel == "QA"]) == 8
    assert gegevensbronnen.is_tweede("https://qanoon.om/p/2021/l2021006/")
    assert not gegevensbronnen.is_tweede(al_meezan.PAGINA)
    assert gegevensbronnen.mag_importeren(al_meezan.PAGINA)
    w = Wettekst(bron_url="https://qanoon.om/p/2021/l2021006/", versie="2021")
    assert wetboek.peil(w) == "tekst uit een tweede bron, bijgewerkt tot 2021"
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("art. 2 Basic")] == [("OM", "2", "Basic")]

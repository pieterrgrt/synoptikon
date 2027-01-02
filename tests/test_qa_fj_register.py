"""QA en FJ: lijst van alle geldende wetten, dekking en nachtronde (#571), zonder netwerk."""
import pytest

from synoptikon.importers import Geparseerd, al_meezan, almeezan_register as qa, bijwerken, legfiji, legfiji_register as fj
from synoptikon.services import dekking


def _w(i, titel, status="قيد التطبيق"):
    return {"id": i, "title": titel, "status": status}


PAGINAS = {
    ("قانون", 1): {"data": [_w("a", "قانون رقم (2) لسنة 1961   قانون الجنسية"), _w("b", "قانون رقم (9) لسنة 2008 بتعديل بعض أحكام قانون"),
                            _w("c", "قانون رقم (1) لسنة 1961 بإنشاء جريدة", "ملغى")], "hasNextPage": True},
    ("قانون", 2): {"data": [_w("d", "قانون رقم (1) لسنة 1999 بشأن كذا")], "hasNextPage": False},
    ("مرسوم بقانون", 1): {"data": [_w("e", "مرسوم بقانون رقم (5) لسنة 2001 بشأن كذا")], "hasNextPage": False},
    ("دستور", 1): {"data": [_w("f", "دستور قطر الدائم")], "hasNextPage": False},
}


@pytest.fixture
def klein(monkeypatch):
    monkeypatch.setattr(qa, "MINSTENS", 1)
    monkeypatch.setattr(qa, "TITELS", {})
    monkeypatch.setattr(fj, "MINSTENS", 1)
    monkeypatch.setattr(fj, "TITELS", {})
    monkeypatch.setattr(fj, "BIJGEWERKT", {})


def test_qa_alleen_geldende_wetten_zonder_wijzigingswetten(klein):
    uit = qa.wetten(lambda soort, nr: PAGINAS[(soort, nr)])
    assert uit == {"a": "قانون رقم (2) لسنة 1961 قانون الجنسية", "d": "قانون رقم (1) لسنة 1999 بشأن كذا",
                   "e": "مرسوم بقانون رقم (5) لسنة 2001 بشأن كذا", "f": "دستور قطر الدائم"}
    assert qa.TITELS == uit


def test_qa_te_korte_lijst_geeft_een_fout(monkeypatch):
    monkeypatch.setattr(qa, "MINSTENS", 10)
    with pytest.raises(RuntimeError, match="maar 4 geldende wetten"):
        qa.wetten(lambda soort, nr: PAGINAS[(soort, nr)])


def test_qa_volgorde_is_oudste_eerst(klein, monkeypatch):
    lijst = qa.wetten(lambda s, n: PAGINAS[(s, n)])
    monkeypatch.setattr(qa, "wetten", lambda: lijst)
    assert qa.aan_te_vullen() == ["a", "d", "e", "f"]


ACTS = [
    {"ActId": "3062", "ActName": "2024–2025 APPROPRIATION ACT 2024", "IsPrincipal": "1", "LastUpdated": "", "Status": "Active"},
    {"ActId": "3144", "ActName": "ADOPTION  ACT 2020", "IsPrincipal": "1", "LastUpdated": "2026-08-10 13:54:59.39", "Status": "Active"},
    {"ActId": "361", "ActName": "AGRICULTURAL LANDLORD AND TENANT ACT 1966", "IsPrincipal": "1", "LastUpdated": "", "Status": "Active"},
    {"ActId": "9", "ActName": "OUDE ACT", "IsPrincipal": "1", "LastUpdated": "", "Status": "Repealed"},
]


def test_fj_zonder_begrotingswetten(klein):
    uit = fj.wetten(lambda: ACTS)
    assert uit == {"3144": "ADOPTION ACT 2020", "361": "AGRICULTURAL LANDLORD AND TENANT ACT 1966"}
    assert fj.BIJGEWERKT == {"3144": "2026-08-10", "361": ""}
    assert fj.aan_te_vullen.__name__ == "aan_te_vullen"


def test_fj_te_korte_lijst_geeft_een_fout(monkeypatch):
    monkeypatch.setattr(fj, "MINSTENS", 10)
    with pytest.raises(RuntimeError, match="maar 2 geldende Acts"):
        fj.wetten(lambda: ACTS)


def test_fj_gewijzigd_alleen_bij_andere_datum(klein):
    fj.wetten(lambda: ACTS)
    assert fj.gewijzigd({"3144": "bijgewerkt 1 May 2026; lijst: 2026-05-01", "361": "geldende tekst", "onbekend": "x"}) == {"3144"}
    assert fj.gewijzigd({"3144": "bijgewerkt 10 August 2026; lijst: 2026-08-10"}) == set()


def test_fj_lijstdatum_komt_in_de_versie():
    import json
    act = {"ActId": "1", "ActName": "A ACT", "Sections": [{"SectionData": [
        {"Title": "[A 1] s 1 Titel", "LegalId": "L1"}]}]}
    data = json.dumps({"act": act, "secties": {"L1": {"section_html": "<div>Tekst</div>", "act_last_updated": "10 August 2026"}}}).encode()
    assert legfiji.parse(data, "1", lijst="2026-08-10").versie == "bijgewerkt 10 August 2026; lijst: 2026-08-10"
    assert legfiji.parse(data, "1").versie == "bijgewerkt 10 August 2026"


def test_aansluiting_op_dekking_en_nachtronde(monkeypatch):
    for code in ("QA", "FJ"):
        assert code in dekking.REGISTERS and code in bijwerken.AANVULLEN_STELSELS
    assert bijwerken._aanvullen_bron("QA")[0] is qa.aan_te_vullen
    assert bijwerken._aanvullen_bron("FJ")[0] is fj.aan_te_vullen


def test_haal_geeft_titel_en_lijstdatum(monkeypatch):
    monkeypatch.setattr(qa, "TITELS", {"a": "Titel A"})
    monkeypatch.setattr(fj, "BIJGEWERKT", {"3144": "2026-08-10", "361": ""})
    gezien = []

    def nep(*args):
        gezien.append(args)
        return Geparseerd(wet_id=args[0], titel="", versie="v", bron_url="u", artikelen=[])

    monkeypatch.setattr(al_meezan, "haal_op", nep)
    monkeypatch.setattr(legfiji, "haal_op", nep)
    bijwerken._aanvullen_bron("QA")[1]("a")
    bijwerken._aanvullen_bron("FJ")[1]("3144")
    bijwerken._aanvullen_bron("FJ")[1]("361")
    assert gezien == [("a", "Titel A"), ("3144", None, "2026-08-10"), ("361", None, None)]

"""RS: registerlezer uit de rubriekenboom en ELI-pad via de guid, zonder netwerk (#550)."""
import pytest

from synoptikon.importers import bijwerken, pisrs_register as pr, pisrs_rs, register
from synoptikon.services import dekking

API = pr.API


def test_titel_en_sleutel():
    assert pr.titel_en_sleutel("Закон о јавној својини: 72/2011-114, 88/2013-3, 94/2024-259") == (
        "Закон о јавној својини", "2011/72")
    assert pr.sleutel("  Устав Републике Србије:  98/2006-3, 115/2021-3 (Амандмани I-XXIX) ") == "2006/98"
    assert pr.sleutel("Законик о кривичном поступку: 72/2011-3, 101/2011-272") == "2011/72"
    assert pr.sleutel("Уредба о нечему: 12/2020-4") is None
    assert pr.sleutel("Законик о кривичном поступку: 72/2011-3") == "2011/72"
    assert pr.titel_en_sleutel("Зaкoн o eлeктрoнскoм фaктурисaњу: 44/2021-4, 80/2026-197") == (
        "Зaкoн o eлeктрoнскoм фaктурисaњу", "2021/44")
    assert pr.titel_en_sleutel("Закон о нечему: 72/2011") == ("Закон о нечему", "2011/72")
    assert pr.sleutel("Уставни закон за спровођење Устава: 98/2006-29") is None
    assert pr.sleutel("Закон без броја") is None


def _boom():
    return {
        f"{API}/regAreas?parentId=458": [
            {"k": "196", "l": "СВОЈИНСКИ И ОБЛИГАЦИОНИ ОДНОСИ"},
        ],
        f"{API}/regAreas?parentId=196": [],
        f"{API}/lawsAndSubareas/196": [
            {"name": "Закон о јавној својини: 72/2011-114, 88/2013-3", "url": "g1", "regId": 1},
            {"name": "Закон о парничном поступку: 72/2011-73, 55/2014-53", "url": "g2", "regId": 2},
            {"name": "Уредба о нечему: 12/2020-4", "url": "g3", "regId": 3},
            {"name": "Уставни закон за спровођење Устава: 98/2006-29", "url": "g4", "regId": 4},
            {"name": "Устав Републике Србије: 98/2006-3, 115/2021-3", "url": "g5", "regId": 5},
            {"name": "Законик о кривичном поступку: 72/2011-3", "url": "g6", "regId": 6},
            {"name": "Закон без ЕЛИ: 1/1990-1", "url": "g7", "regId": 7},
        ],
        f"{API}/GetEliInfoByGuid?guid=g1": {"hasEli": True, "eliLink": "eli/rep/sgrs/skupstina/zakon/2011/72/1/reg"},
        f"{API}/GetEliInfoByGuid?guid=g2": {"hasEli": True, "eliLink": "eli/rep/sgrs/skupstina/zakon/2011/72/2/reg"},
        f"{API}/GetEliInfoByGuid?guid=g5": {"hasEli": True, "eliLink": "eli/rep/sgrs/skupstina/ustav/2006/98/1/reg"},
        f"{API}/GetEliInfoByGuid?guid=g6": {"hasEli": True, "eliLink": "eli/rep/slsfrj/skupstina/zakon/2011/72/5/reg"},
        f"{API}/GetEliInfoByGuid?guid=g7": {"hasEli": False, "eliLink": None},
    }


def test_geldende_wetten_loopt_de_boom_af_en_geeft_unieke_eli_paden(monkeypatch):
    monkeypatch.setattr(pr, "MINSTENS", 1)
    monkeypatch.setattr(pr, "TITELS", {})
    boom = _boom()
    gezien = []

    def haal(url):
        gezien.append(url)
        return boom[url]

    uit = pr.geldende_wetten(haal)
    assert uit == {
        "/eli/rep/sgrs/skupstina/zakon/2011/72/1",
        "/eli/rep/sgrs/skupstina/zakon/2011/72/2",
        "/eli/rep/sgrs/skupstina/ustav/2006/98/1",
        "/eli/rep/slsfrj/skupstina/zakon/2011/72/5",
        "g7",
    }
    assert pr.TITELS["/eli/rep/sgrs/skupstina/zakon/2011/72/2"] == "Закон о парничном поступку"
    assert not any("g3" in u or "g4" in u for u in gezien)  # verordening en Уставни закон: geen wet, geen ELI-verzoek
    assert any(u.endswith("lawsAndSubareas/196") for u in gezien)


def test_te_korte_lijst_geeft_een_fout(monkeypatch):
    monkeypatch.setattr(pr, "MINSTENS", 100)
    with pytest.raises(RuntimeError, match="maar 5 wetten"):
        pr.geldende_wetten(_boom().__getitem__)


def test_kernwetten_passsen_bij_de_registerlijst():
    kern = {w.id for w in register.WETTEN if w.stelsel == "RS"}
    assert kern == {
        "/eli/rep/slsfrj/skupstina/zakon/1978/29/1",
        "/eli/rep/sgrs/skupstina/ustav/2006/98/1",
        "/eli/rep/sgrs/skupstina/zakon/2011/36/1",
        "/eli/rep/sgrs/skupstina/zakon/2021/88/1",
        "/eli/rep/sgrs/skupstina/zakon/2011/72/2",
    }
    assert all(pisrs_rs._ID.fullmatch(i) for i in kern)


def test_rs_heeft_register_en_wordt_aangevuld(monkeypatch):
    assert "RS" in dekking.REGISTERS and "RS" in bijwerken.AANVULLEN_STELSELS
    monkeypatch.setattr(pr, "geldende_wetten", lambda: {"/eli/rep/sgrs/skupstina/zakon/2011/72/1"})
    m = dekking.REGISTERS["RS"](None)
    assert m.methode == "register" and m.officieel == {
        "/eli/rep/sgrs/skupstina/zakon/2011/72/1",
        "/eli/rep/slsfrj/skupstina/zakon/1978/29/1",
        "/eli/rep/sgrs/skupstina/ustav/2006/98/1",
        "/eli/rep/sgrs/skupstina/zakon/2011/36/1",
        "/eli/rep/sgrs/skupstina/zakon/2021/88/1",
        "/eli/rep/sgrs/skupstina/zakon/2011/72/2",
    }
    lijst, haal = bijwerken._aanvullen_bron("RS")
    assert lijst() == ["/eli/rep/sgrs/skupstina/zakon/2011/72/1"] and haal is pisrs_rs.haal_op


class _Antwoord:
    def __init__(self, data):
        self._data = data
        self.content = data if isinstance(data, bytes) else b""

    def raise_for_status(self):
        pass

    def json(self):
        return self._data


def test_haal_op_met_guid_zoekt_het_eli_pad(monkeypatch):
    html = '<p class="clan">Члан 1.</p><p>Текст.</p>'
    guid = "ff7a2508-60fe-41f6-a66b-b538c3d17021"
    eli = "/eli/rep/sgrs/skupstina/zakon/2011/72/2"
    antwoorden = {
        f"https://slgl.pravno-informacioni-sistem.rs/api/prins{eli}/": {"lawAdActGuid": guid},
    }

    class NepClient:
        def __init__(self, **kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get(self, url, params=None, **kw):
            if url.startswith(pisrs_rs._REG_API):
                if "GetEliInfoByGuid" in url:
                    assert params == {"guid": guid}
                    return _Antwoord({"hasEli": True, "eliLink": "eli/rep/sgrs/skupstina/zakon/2011/72/2/reg"})
                if "GetLawActViewByLawAdActGuid" in url:
                    return _Antwoord({"hm": "12345678-1234-1234-1234-123456789abc", "id": "42", "baseTitle": "Test"})
                return _Antwoord(html.encode())
            return _Antwoord(antwoorden[url])

    monkeypatch.setattr(pisrs_rs, "client", NepClient)
    g = pisrs_rs.haal_op(guid)
    assert g.wet_id == eli and g.titel == "Test" and len(g.artikelen) == 1


def test_haal_op_met_guid_zonder_eli_pad_gebruikt_het_document_direct(monkeypatch):
    html = '<p class="clan">Члан 1.</p><p>Текст.</p>'
    guid = "85e1dfc9-ef74-40eb-bb0c-c8710851ff50"

    class NepClient:
        def __init__(self, **kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get(self, url, params=None, **kw):
            if "GetEliInfoByGuid" in url:
                assert params == {"guid": guid}
                return _Antwoord({"hasEli": False, "eliLink": None})
            if "GetLawActViewByGuid" in url:
                assert params == {"guid": guid}
                return _Antwoord({"hm": "12345678-1234-1234-1234-123456789abc", "id": "42", "baseTitle": "Порез"})
            return _Antwoord(html.encode())

    monkeypatch.setattr(pisrs_rs, "client", NepClient)
    g = pisrs_rs.haal_op(guid)
    assert g.wet_id == guid and g.titel == "Порез" and len(g.artikelen) == 1


def test_register_rs_gebruikt_dezelfde_eli_vorm():
    assert pisrs_rs._ID.fullmatch("/eli/rep/sgrs/skupstina/zakon/2011/72/2")

import json
from pathlib import Path

import pytest

from synoptikon.importers import register, sejm
from synoptikon.importers.bijwerken import _wet_id

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def kc():
    return sejm.parse(
        (FIX / "pl_kc_kort.pdf").read_bytes(),
        "DU/1964/93",
        bron_url="https://isap.sejm.gov.pl/isap.nsf/DocDetails.xsp?id=WDU20260000795",
        titel="Kodeks cywilny",
    )


def test_parse_artikelen_koppen_en_metadata(kc):
    per = {a.nummer: a for a in kc.artikelen}
    assert per["1"].tekst.startswith("Kodeks niniejszy reguluje stosunki cywilnoprawne")
    assert per["1"].pad == "KSIĘGA PIERWSZA · CZĘŚĆ OGÓLNA › TYTUŁ I · Przepisy wstępne"
    assert per["2"].tekst == "(uchylony)"
    assert per["22^1"].tekst.startswith("Za konsumenta uważa się")
    assert kc.versie == "2026-05-19"
    assert kc.titel == "Kodeks cywilny"
    assert kc.ruw_extensie == "pdf" and kc.ruw.startswith(b"%PDF")
    assert kc.stijl == "Art"
    assert kc.bron_url.endswith("WDU20260000795")


def test_parse_alineas_afbrekingen_en_opschoning(kc):
    per = {a.nummer: a for a in kc.artikelen}
    alineas = per["14"].tekst.split("\n\n")
    assert len(alineas) == 2
    assert alineas[0].startswith("§ 1.") and alineas[1].startswith("§ 2.")
    assert "zawieranych" in per["14"].tekst
    assert all("Dziennik Ustaw" not in a.tekst for a in kc.artikelen)
    assert all("Niniejsza ustawa w zakresie" not in a.tekst for a in kc.artikelen)


def test_superscript_wordt_citeernummer():
    assert sejm._nummer("449[1]") == "449^1"


def test_isap_adres_heeft_zeven_cijfers_voor_de_positie():
    assert sejm._isap_url("DU/2026/795").endswith("WDU20260000795")


def test_laatste_tekst_jednolity_kiest_nieuwste_van_de_juiste_wet(monkeypatch):
    gezien = []

    def haal(url, **params):
        gezien.append((url, params))
        return (FIX / "pl_zoek_kc.json").read_bytes()

    monkeypatch.setattr(sejm, "_haal", haal)
    assert sejm.laatste_tekst_jednolity("DU/1964/93") == "DU/2026/795"
    assert gezien == [(sejm.ZOEK, {"title": "Kodeks cywilny", "type": "Obwieszczenie", "limit": 500})]


def test_zonder_zoektitel_is_de_oorspronkelijke_tekst_de_fallback(monkeypatch):
    monkeypatch.setattr(sejm, "_haal", lambda *a, **kw: pytest.fail("onverwacht netwerkverzoek"))
    assert sejm.laatste_tekst_jednolity("DU/1997/483") is None


def test_haal_op_gebruikt_metadata_en_behoudt_oorspronkelijke_eli(monkeypatch):
    metadata = {
        "address": "WDU20260000795",
        "announcementDate": "2026-05-27",
        "title": "Obwieszczenie w sprawie Kodeksu cywilnego",
    }
    gezien = []

    def haal(url, **params):
        gezien.append(url)
        if url == sejm.ZOEK:
            return (FIX / "pl_zoek_kc.json").read_bytes()
        if url == f"{sejm.API}/DU/2026/795":
            return json.dumps(metadata).encode()
        if url == f"{sejm.API}/DU/2026/795/text.pdf":
            return (FIX / "pl_kc_kort.pdf").read_bytes()
        raise AssertionError(url)

    monkeypatch.setattr(sejm, "_haal", haal)
    g = sejm.haal_op("DU/1964/93", titel="Kodeks cywilny")
    assert g.wet_id == "DU/1964/93"
    assert g.titel == "Kodeks cywilny"
    assert g.versie == "2026-05-19"  # de peildatum in de pdf gaat vóór announcementDate
    assert g.bron_url.endswith("WDU20260000795")
    assert gezien == [sejm.ZOEK, f"{sejm.API}/DU/2026/795", f"{sejm.API}/DU/2026/795/text.pdf"]


def test_parse_zonder_bijlage_gebruikt_metadataversie(monkeypatch):
    monkeypatch.setattr(sejm.pdftekst, "regels", lambda data: [[
        "Konstytucja", "Art. 1.", "Rzeczpospolita Polska jest dobrem wspólnym.", "Art. 2.", "Drugi artykuł.",
    ]])
    g = sejm.parse(b"pdf", "DU/1997/483", versie="1997-04-02")
    assert g.versie == "1997-04-02"
    assert [(a.nummer, a.tekst) for a in g.artikelen] == [
        ("1", "Rzeczpospolita Polska jest dobrem wspólnym."), ("2", "Drugi artykuł."),
    ]


def test_register_heeft_negen_poolse_kernwetten():
    pl = [w for w in register.WETTEN if w.stelsel == "PL"]
    assert len(pl) == 9
    assert [w.id for w in pl] == [
        "DU/1964/93", "DU/1997/483", "DU/1964/296", "DU/1964/59", "DU/2000/1037",
        "DU/1997/553", "DU/1997/555", "DU/1974/141", "DU/2011/432",
    ]
    assert all(w.importer == "sejm" for w in pl)
    assert all(_wet_id(w) == w.id for w in pl)

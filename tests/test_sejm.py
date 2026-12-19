import json
from pathlib import Path

import httpx
import pytest
from sqlalchemy import delete

from synoptikon import db as database
from synoptikon.importers import Artikel, Geparseerd, bulk, http, register, sejm, sejm_register
from synoptikon.importers.bijwerken import _wet_id
from synoptikon.models import Wettekst, ZonderTekst

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture
def pl_schoon():
    def opruimen():
        with database.session() as s:
            s.execute(delete(Wettekst).where(Wettekst.wet_id.like("DU/2099/%")))
            s.execute(delete(ZonderTekst).where(ZonderTekst.wet_id.like("DU/2099/%")))
            s.commit()
    opruimen()
    yield
    opruimen()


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


def test_haal_op_gebruikt_actmetadata_en_slaat_dezelfde_versie_voor_de_pdf_over(monkeypatch):
    basis = {
        "address": "WDU20200000123",
        "announcementDate": "2020-01-01",
        "title": "Ustawa testowa",
        "references": {"Inf. o tekście jednolitym": [{"id": "DU/2025/900"}, {"id": "DU/2026/100"}]},
    }
    consolidatie = {
        "address": "WDU20260000100",
        "announcementDate": "2026-02-01",
        "legalStatusDate": "2026-01-15",
        "title": "Obwieszczenie w sprawie ustawy testowej",
        "textPDF": True,
    }
    gezien = []

    def haal(url, **params):
        gezien.append(url)
        if url == f"{sejm.API}/DU/2020/123":
            return json.dumps(basis).encode()
        if url == f"{sejm.API}/DU/2026/100":
            return json.dumps(consolidatie).encode()
        if url == f"{sejm.API}/DU/2026/100/text.pdf":
            return b"pdf"
        raise AssertionError(url)

    monkeypatch.setattr(sejm, "_haal", haal)
    with pytest.raises(http.Ongewijzigd):
        sejm.haal_op("DU/2020/123", titel="Ustawa testowa", bestaande_versie="2026-01-15")
    assert gezien == [f"{sejm.API}/DU/2020/123", f"{sejm.API}/DU/2026/100"]

    monkeypatch.setattr(sejm.pdftekst, "regels", lambda data: [["Art. 1. Tekst."]])
    g = sejm.haal_op("DU/2020/123", titel="Ustawa testowa", bestaande_versie="2025-01-01")
    assert (g.wet_id, g.titel, g.versie) == ("DU/2020/123", "Ustawa testowa", "2026-01-15")
    assert g.bron_url.endswith("WDU20260000100") and len(g.artikelen) == 1
    assert gezien[-1] == f"{sejm.API}/DU/2026/100/text.pdf"


def test_pdf_grenswachter_controleert_header_en_gestreamde_omvang(monkeypatch):
    def dienst(verzoek):
        if str(verzoek.url).endswith("header.pdf"):
            return httpx.Response(200, headers={"Content-Length": str(sejm.MAX_PDF_BYTES + 1)})
        antwoord = httpx.Response(200, content=b"123456")
        del antwoord.headers["Content-Length"]  # forceer de aftak zonder bekende omvang
        return antwoord

    monkeypatch.setattr(sejm, "client", lambda **kw: httpx.Client(transport=httpx.MockTransport(dienst)))
    with pytest.raises(sejm.PdfTeGroot, match="maximaal 30 MB"):
        sejm._haal("https://api.sejm.gov.pl/header.pdf", max_bytes=sejm.MAX_PDF_BYTES)
    with pytest.raises(sejm.PdfTeGroot, match="groter dan"):
        sejm._haal("https://api.sejm.gov.pl/stroom.pdf", max_bytes=5)


def test_pdf_zonder_tekstlaag_of_artikelen_blijft_leeg(monkeypatch):
    monkeypatch.setattr(sejm.pdftekst, "regels", lambda data: [["", "Alleen een titel"], []])
    g = sejm.parse(b"pdf", "DU/2020/123", titel="Ustawa testowa", versie="2020-01-01")
    assert g.artikelen == [] and g.titel == "Ustawa testowa" and g.versie == "2020-01-01"


def test_bulk_polen_slaat_dezelfde_versie_en_eerdere_lege_pdfs_over(pl_schoon, monkeypatch):
    regelingen = [sejm_register.Ustawa(f"DU/2099/{i}", f"Ustawa {i}") for i in (1, 2, 3)]
    monkeypatch.setattr(sejm_register, "geldende", lambda: regelingen)
    gezien = []
    meldingen = []

    def haal(wet_id, titel=None, *, bestaande_versie=None):
        gezien.append((wet_id, bestaande_versie))
        if bestaande_versie:
            raise http.Ongewijzigd(wet_id)
        if wet_id == "DU/2099/3":
            raise sejm.PdfTeGroot("pdf 31,0 MB (maximaal 30 MB)")
        return Geparseerd(
            wet_id=wet_id,
            titel=titel or wet_id,
            versie="2026-01-01",
            bron_url=None,
            artikelen=[] if wet_id == "DU/2099/2" else [Artikel("1", "Tekst.")],
        )

    monkeypatch.setattr(sejm, "haal_op", haal)
    tel = bulk.polen(database.session_factory(), limiet=3, melder=meldingen.append)
    assert tel == {"nieuw": 1, "overgeslagen": 0, "fout": 0, "zonder_tekst": 2}
    assert gezien == [("DU/2099/1", None), ("DU/2099/2", None), ("DU/2099/3", None)]
    assert any("overgeslagen" in m for m in meldingen)
    with database.session() as s:
        assert s.get(ZonderTekst, ("PL", "DU/2099/2")) is not None
        assert s.get(ZonderTekst, ("PL", "DU/2099/3")) is not None
        assert s.get(ZonderTekst, ("PL", "DU/2099/1")) is None

    gezien.clear()
    tel = bulk.polen(database.session_factory(), limiet=3, melder=meldingen.append)
    assert tel == {"nieuw": 0, "overgeslagen": 1, "fout": 0, "zonder_tekst": 0}
    assert gezien == [("DU/2099/1", "2026-01-01")]


def test_parse_zonder_bijlage_gebruikt_metadataversie(monkeypatch):
    monkeypatch.setattr(sejm.pdftekst, "regels", lambda data: [[
        "Konstytucja", "Art. 1.", "Rzeczpospolita Polska jest dobrem wspólnym.", "Art. 2.", "Drugi artykuł.",
    ]])
    g = sejm.parse(b"pdf", "DU/1997/483", versie="1997-04-02")
    assert g.versie == "1997-04-02"
    assert [(a.nummer, a.tekst) for a in g.artikelen] == [
        ("1", "Rzeczpospolita Polska jest dobrem wspólnym."), ("2", "Drugi artykuł."),
    ]


def test_cli_import_bulk_pl_geeft_limiet_en_opnieuw_door(monkeypatch):
    from synoptikon import cli
    from synoptikon.importers import bulk

    gezien = {}

    def polen(sessie, **kw):
        gezien.update(kw)
        return {"nieuw": 0}

    monkeypatch.setattr(bulk, "polen", polen)
    assert cli.main(["import-bulk", "pl", "--limiet", "3", "--opnieuw"]) == 0
    assert gezien["limiet"] == 3 and gezien["opnieuw"] is True and "parallel" not in gezien


def test_register_heeft_negen_poolse_kernwetten():
    pl = [w for w in register.WETTEN if w.stelsel == "PL"]
    assert len(pl) == 9
    assert [w.id for w in pl] == [
        "DU/1964/93", "DU/1997/483", "DU/1964/296", "DU/1964/59", "DU/2000/1037",
        "DU/1997/553", "DU/1997/555", "DU/1974/141", "DU/2011/432",
    ]
    assert all(w.importer == "sejm" for w in pl)
    assert all(_wet_id(w) == w.id for w in pl)

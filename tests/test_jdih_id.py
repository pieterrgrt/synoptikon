import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from synoptikon import cli
from synoptikon.importers import ImportOvergeslagen, bronnen_wereld, jdih_id, register, setneg_register
from synoptikon.importers.bijwerken import _wet_id
from synoptikon.services import gegevensbronnen

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture
def geparseerd(monkeypatch):
    paginas = json.loads((FIX / "jdih_id_paginas.json").read_text())
    monkeypatch.setattr(jdih_id.pdftekst, "regels", lambda data: paginas)
    return jdih_id.parse(
        b"pdf",
        "uu/2026/99",
        bron_url="https://jdih.setneg.go.id/api/hukumproduk/pdf?voorbeeld",
        titel="Wet voorbeeld",
        versie="2026-01-02",
    )


def test_parse_artikelen_pad_en_metadata(geparseerd):
    per = {a.nummer: a for a in geparseerd.artikelen}
    assert list(per) == ["1", "2", "3", "4"]
    assert per["1"].pad == "BAB I · KETENTUAN UMUM › Bagian Pertama · Definities › Paragraf 1 · Begrippen"
    assert per["2"].pad == per["1"].pad
    assert per["3"].pad == "BAB I · KETENTUAN UMUM › Bagian Kedua · Rechten"
    assert per["4"].pad == "BAB II · HOOFDREGELS"
    assert geparseerd.wet_id == "uu/2026/99"
    assert geparseerd.titel == "Wet voorbeeld"
    assert geparseerd.versie == "2026-01-02"
    assert geparseerd.bron_url.endswith("?voorbeeld")
    assert geparseerd.ruw == b"pdf" and geparseerd.ruw_extensie == "pdf"
    assert geparseerd.stijl == "Art"


def test_parse_leden_afbrekingen_en_paginaopschoning(geparseerd):
    per = {a.nummer: a for a in geparseerd.artikelen}
    assert per["1"].tekst == (
        "(1) Eerste lid loopt verder.\n\n"
        "(2) Tweede lid met afgebroken woord. Doorloop opnieuw volledig."
    )
    assert per["2"].tekst == (
        "(1) Het tweede artikel. Pasal 5 ayat (1) wordt hier alleen aangehaald.\n\n"
        "(2) Tweede lid van het tweede artikel."
    )
    assert per["4"].tekst == "(1) Laatste artikel."
    teksten = "\n".join(a.tekst for a in geparseerd.artikelen)
    for vervuiling in ("PRESIDEN", "BLIK INDONESIA", "SK No", "Doorloop . . .", "BAB IX", "Disahkan", "Cukup jelas"):
        assert vervuiling not in teksten


@pytest.mark.parametrize(("token", "nummer"), [
    ("1", "1"), ("I", "1"), ("1O", "10"), ("7O", "70"), ("T2", "72"), ("12a", "12A"),
])
def test_pasal_nummer_normaliseert_alleen_tekstlaagcijfers(token, nummer):
    assert nummer in jdih_id._lezingen(token)


def test_pasal_nummer_weigert_gewoon_woord():
    assert jdih_id._lezingen("Ayat") == set()


def test_scan_zonder_tekstlaag_wordt_gemeld(monkeypatch):
    monkeypatch.setattr(jdih_id.pdftekst, "regels", lambda data: [["PRESIDEN", "REPUBLIK INDONESIA"], [""]])
    with pytest.raises(ImportOvergeslagen, match="tekstlaag.*geen OCR"):
        jdih_id.parse(b"scan", "uu/2026/99")


def test_vind_uu_gebruikt_offline_json():
    data = json.dumps({"data": [
        {"idperaturan": "P1", "no_peraturan": "8", "tahun": "1999"},
        {"idperaturan": "P2", "no_peraturan": "40", "tahun": "2007"},
    ]}).encode()
    assert setneg_register.vind_uu("UU/2007/40", data)["idperaturan"] == "P2"
    assert setneg_register.vind_uu("uu/2004/37", data) is None


def test_pdf_url_gebruikt_files_en_idperaturan():
    url = jdih_id.pdf_url({"idperaturan": "P19522", "files": "Salinan UU Nomor 27 Tahun 2022.pdf"})
    assert urlparse(url).path == "/api/hukumproduk/pdf"
    assert parse_qs(urlparse(url).query) == {
        "l": ["uploads"], "f": ["Salinan UU Nomor 27 Tahun 2022.pdf"], "fl": ["P19522"],
    }


def test_pdf_zonder_bestand_wordt_overgeslagen():
    with pytest.raises(ImportOvergeslagen, match="geen downloadbare pdf"):
        jdih_id.pdf_url({"idperaturan": "P1", "files": ""})


def test_haal_op_koppelt_metadata_download_en_parser(monkeypatch):
    rij = {
        "idperaturan": "P01039",
        "no_peraturan": "8",
        "tahun": "1999",
        "tentang": "PERLINDUNGAN KONSUMEN",
        "files": "UU081999.pdf",
        "tgl_di": "1999-04-20T00:00:00.000Z",
    }
    gezien = []

    def vind(wet_id):
        gezien.append(wet_id)
        return rij

    def haal(url):
        gezien.append(url)
        return b"pdf"

    monkeypatch.setattr(jdih_id.setneg_register, "vind_uu", vind)
    monkeypatch.setattr(jdih_id, "_haal", haal)
    monkeypatch.setattr(jdih_id.pdftekst, "regels", lambda data: [[
        "PRESIDEN", "REPUBLIK INDONESIA", "- 1 -", "BAB I", "KETENTUAN UMUM",
        "Pasal 1", "Tekst.", "Agar setiap orang mengetahuinya.",
    ]])

    g = jdih_id.haal_op("UU/1999/8")
    assert g.wet_id == "uu/1999/8"
    assert g.titel == "UU 8/1999 — PERLINDUNGAN KONSUMEN"
    assert g.versie == "1999-04-20"
    assert [(a.nummer, a.tekst) for a in g.artikelen] == [("1", "Tekst.")]
    assert gezien == ["uu/1999/8", g.bron_url]


def test_register_heeft_vijf_verifieerbare_indonesische_kernwetten():
    id_wetten = [w for w in register.WETTEN if w.stelsel == "ID"]
    assert [w.id for w in id_wetten] == [
        "uu/2023/1", "uu/1999/8",
        "uu/1999/30", "uu/2003/13", "uu/2008/11",
    ]
    assert all(w.importer == "jdih_id" for w in id_wetten)
    assert all(w.wet == f"UU {w.id.rsplit('/', 1)[1]}/{w.id.split('/')[1]}" for w in id_wetten)
    assert all(_wet_id(w) == w.id for w in id_wetten)
    assert "uu/2004/37" not in {w.id for w in id_wetten}


def test_bronnen_vermelden_salinan_en_importerstatus():
    bron = gegevensbronnen.van("https://jdih.setneg.go.id/api/hukumproduk/pdf?l=uploads")
    assert bron.soort == "wetgeving"
    assert "salinan" in bron.naam and "niet geconsolideerd" in bron.naam
    inventaris = bronnen_wereld.per_code()["ID"]
    assert bronnen_wereld.status(inventaris) == "importer"
    assert "niet geconsolideerd" in inventaris.bron
    assert "UUD 1945" in inventaris.reden and "UU 37/2004" in inventaris.reden


def test_cli_accepteert_id_voor_losse_import(monkeypatch):
    gezien = {}

    def importeer(args):
        gezien.update(stelsel=args.stelsel, wet_id=args.id, wet=args.wet)
        return 0

    monkeypatch.setattr(cli, "cmd_import", importeer)
    assert cli.main(["import", "id", "uu/1999/8", "--wet", "UU 8/1999"]) == 0
    assert gezien == {"stelsel": "id", "wet_id": "uu/1999/8", "wet": "UU 8/1999"}


# --- beschadigde tekstlaag, bestandskeuze en aanvullen (#469) ---

SLOT = "Disahkan di Jakarta"


def _parse(monkeypatch, *regels):
    monkeypatch.setattr(jdih_id.pdftekst, "regels", lambda data: [list(regels)])
    return {a.nummer: a.tekst for a in jdih_id.parse(b"pdf", "uu/2026/99").artikelen}


@pytest.mark.parametrize("kop", ["pasal 2", "Pasai 2", "Pasa! 2", "Pasat2", "Pasqal 2", ". Pasal 2", "Pasal 2 .", "Pasa] 2", "PasaL 2", "Pasl 2", "Pasal Z", "Pasal 5t]"])
def test_beschadigde_kop_telt_als_hij_in_de_reeks_past(monkeypatch, kop):
    assert _parse(monkeypatch, "Pasal 1", "Een.", kop, "Twee.", "Pasal 3", "Drie.", SLOT) == {"1": "Een.", "2": "Twee.", "3": "Drie."}


def test_cijfers_met_spatie(monkeypatch):
    regels = [r for n in range(1, 11) for r in (f"Pasal {n}", f"T{n}.")]
    assert list(_parse(monkeypatch, *regels, "Pasal 1 1", "T11.", "Pasal I2", "T12.", SLOT))[-2:] == ["11", "12"]


def test_verwijzing_op_eigen_regel_is_geen_kop(monkeypatch):
    uit = _parse(monkeypatch, "Pasal 1", "Lihat ketentuan sebagaimana dimaksud dalam", "Pasal 2", "ayat (1) berlaku.", "Pasal 2", "Twee.", SLOT)
    assert uit == {"1": "Lihat ketentuan sebagaimana dimaksud dalam Pasal 2 ayat (1) berlaku.", "2": "Twee."}


def test_kop_na_losgeraakt_woord(monkeypatch):
    uit = _parse(monkeypatch, "Pasal 1", "Een.", "dalam", "Pasal 2", "(1) Twee.", "Pasal 3", "Drie.", SLOT)
    assert list(uit) == ["1", "2", "3"]


def test_herhaalde_kop_onderaan_de_pagina(monkeypatch):
    assert _parse(monkeypatch, "Pasal 1", "Een.", "Pasal 2", "Pasal 2", "Twee.", "Pasal", "Pasal 3", "Drie.", SLOT) == {"1": "Een.", "2": "Twee.", "3": "Drie."}


@pytest.mark.parametrize(("regels", "melding"), [
    (["Pasal 1", "Een.", "Pasal 3", "Drie.", SLOT], "1 Pasal-nummers ontbreken"),
    (["Pasal 1", "Een.", "Pasal 3", "Drie.", "Pasal 2", "Twee.", SLOT], "ontbreken"),  # koppen niet op volgorde
    (["Pasal 1", "Een.", "Pasal 2", "Pasal 3", "Twee. Drie.", SLOT], "Pasal 2 zonder tekst"),
    (["Pasal 1", "Een.", "Pasal 2", "Twee."], "geen slotformule"),
])
def test_onbetrouwbare_tekstlaag_wordt_geweigerd(monkeypatch, regels, melding):
    with pytest.raises(ImportOvergeslagen, match=melding):
        _parse(monkeypatch, *regels)


def test_beschadigde_lidnummers(monkeypatch):
    assert _parse(monkeypatch, "Pasal 1", "(1) Een.", "(21 Twee.", "(3) Drie.", "(4) Vier.", "(s) Vijf.", SLOT)["1"] == "(1) Een.\n\n(2) Twee.\n\n(3) Drie.\n\n(4) Vier.\n\n(5) Vijf."


@pytest.mark.parametrize(("nr", "jaar", "namen", "goed"), [
    ("52", "2008", ["Lampiran Peta 52.pdf", "UU Nomor 52 Tahun 2008.pdf"], "UU Nomor 52 Tahun 2008.pdf"),
    ("15", "2008", ["Dokumen Perjanjian uu No.15.pdf", "UU Nomor 15 Tahun 2008.pdf"], "UU Nomor 15 Tahun 2008.pdf"),
    ("4", "2010", ["Salinan UU Nomor 4 Thn.2010.pdf", "perjanjian uu 4 2010.pdf"], "Salinan UU Nomor 4 Thn.2010.pdf"),
    ("24", "2007", ["1. UU Nomor 24 Tahun 2007.pdf", "2. UU Nomor 24 Tahun 2007 English Version.pdf"], "1. UU Nomor 24 Tahun 2007.pdf"),
    ("9", "2009", ["Lampiran UU 9 Tahun 2009.pdf"], None),
])
def test_hoofdbestand(nr, jaar, namen, goed):
    assert jdih_id.hoofdbestand(namen, {"no_peraturan": nr, "tahun": jaar}) == goed


def test_aanvullen_haalt_de_lijst_een_keer_op_en_kiest_de_wet_zelf(monkeypatch):
    from synoptikon.importers import bijwerken

    rijen = json.loads((FIX / "setneg_uu.json").read_text())["data"]
    keren, urls = [], []
    monkeypatch.setattr(setneg_register, "_alle_uu", lambda: keren.append(1) or [r | {"file_jj": 2, "files": "Lampiran.pdf"} for r in rijen])
    monkeypatch.setattr(setneg_register, "bestanden", lambda rij: ["Lampiran.pdf", f"UU Nomor {rij['no_peraturan']} Tahun {rij['tahun']}.pdf"])
    monkeypatch.setattr(jdih_id, "_haal", lambda url: urls.append(url) or b"pdf")
    monkeypatch.setattr(jdih_id.pdftekst, "regels", lambda data: [["Pasal 1", "Een.", SLOT]])
    lijst, haal = bijwerken._aanvullen_bron("ID")
    assert set(lijst()) == {"uu/2023/1", "uu/2003/13", "uu/2026/28"}
    assert [haal(i).wet_id for i in ("uu/2023/1", "uu/2003/13")] == ["uu/2023/1", "uu/2003/13"]
    assert keren == [1] and "UU+Nomor+1+Tahun+2023.pdf" in urls[0]


def test_pagina_meldt_dat_latere_wijzigingen_ontbreken():
    from datetime import datetime

    from synoptikon.models import Wettekst
    from synoptikon.services.wetboek import peil

    w = Wettekst(stelsel_code="ID", versie="1999-04-20", opgehaald=datetime(2026, 12, 25), bron_url="https://jdih.setneg.go.id/api/hukumproduk/pdf?x")
    assert "latere wijzigingen ontbreken" in peil(w) and "geldend sinds" not in peil(w)
    w.versie = ""  # 2 van de 676 wetten hebben geen datum in het register
    assert peil(w).startswith("oorspronkelijke publicatie: latere wijzigingen ontbreken")


@pytest.mark.parametrize("regels, reden", [
    # een ingevoegd artikel of een verwijzing wordt nooit de ontbrekende kop
    (["Pasal 1", "Een.", "Pasal 2", "Twee.", "Pasal 2A", "Ingevoegd.", "Pasal 4", "Vier."], "1 Pasal-nummers ontbreken"),
    (["Pasal 1", "Een.", "Pasal 2", "Twee, zie", "pasal 45.", "Meer twee.", "Pasal 4", "Vier."], "1 Pasal-nummers ontbreken"),
    # de laatste kop is onleesbaar
    (["Pasal 1", "Een.", "Pasal 2", "Twee.", "Pasal B?", "Drie."], "na Pasal 2 staat nog een onleesbare"),
    # een verwijzing op een eigen regel vóór de echte kop
    (["Pasal 1", "Een.", "Pasal 2", "Barang siapa melanggar", "Pasal 3", "dipidana.", "Pasal 3", "Drie.", "Pasal 4", "Vier."], "Pasal 3 staat er twee keer"),
    # hetzelfde bij het laatste artikel, waar geen volgende kop meer komt
    (["Pasal 1", "Een.", "Pasal 2", "Dikenai sanksi berdasarkan ketentuan ini", "Pasal 3", "dikenai sanksi.", "Pasal 3", "Drie."], "Pasal 3 staat er twee keer"),
    # de echte kop is beschadigd, de verwijzing ervoor niet
    (["Pasal 1", "Barang siapa melanggar", "Pasal 2", "dipidana.", "Pasa! 2", "Twee.", "Pasal 3", "Drie."], "Pasal 2 staat er twee keer"),
    # het laatste cijfer is als kleine letter gelezen
    (["Pasal 1", "Een.", "Pasal 2", "Twee.", "Pasal 3r", "Drie."], "na Pasal 2 staat nog een onleesbare"),
])
def test_bij_twijfel_over_een_kop_wordt_de_wet_overgeslagen(monkeypatch, regels, reden):
    monkeypatch.setattr(jdih_id.pdftekst, "regels", lambda data: [[*regels, "Disahkan di Jakarta"]])
    with pytest.raises(ImportOvergeslagen, match=reden):
        jdih_id.parse(b"pdf", "uu/2026/99")


@pytest.mark.parametrize("zin", ["ditetapkan di ibu kota.", "disahkan di hadapan notaris.", "Ditetapkan di daerah masing-masing."])
@pytest.mark.parametrize("slot", ["Disahkan di Jakarta", "Disalkan dl Jakafia", "Agar setiap orang mengetahuinya"])
def test_een_zin_die_op_de_slotformule_lijkt_kapt_de_wet_niet_af(monkeypatch, zin, slot):
    monkeypatch.setattr(jdih_id.pdftekst, "regels", lambda data: [["Pasal 1", "Rapat yang", zin, "Pasal 2", "Twee.", "Pasal 3", "Pasal ini", "berlaku.", slot, "pada tanggal"]])
    g = jdih_id.parse(b"pdf", "uu/2026/99")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3"] and g.artikelen[-1].tekst == "Pasal ini berlaku."


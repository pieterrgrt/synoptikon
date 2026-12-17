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
    assert jdih_id._pasal_nummer(token) == nummer


def test_pasal_nummer_weigert_gewoon_woord():
    assert jdih_id._pasal_nummer("Ayat") is None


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


def test_register_heeft_zeven_verifieerbare_indonesische_kernwetten():
    id_wetten = [w for w in register.WETTEN if w.stelsel == "ID"]
    assert [w.id for w in id_wetten] == [
        "uu/2023/1", "uu/2007/40", "uu/1999/8", "uu/2022/27",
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

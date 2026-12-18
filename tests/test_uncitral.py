"""UNCITRAL (#81): pdf-import, vast register, bronnen en dekking."""
import json
from pathlib import Path

FIX = Path(__file__).parent / "fixtures"


def _paginas():
    return json.loads((FIX / "uncitral_cisg_paginas.json").read_text(encoding="utf-8"))


def test_uncitral_parse_artikelen_koppen_en_opschoning(monkeypatch):
    from synoptikon.importers import pdftekst, uncitral

    monkeypatch.setattr(pdftekst, "regels", lambda data: _paginas())
    g = uncitral.parse(b"%PDF-1.7", "cisg", titel="CISG")

    assert g.wet_id == "cisg" and g.titel == "CISG"
    assert (g.versie, g.stijl, g.ruw_extensie) == ("1980-04-11", "Art", "pdf")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3"]
    a1, a2, a3 = g.artikelen
    assert a1.pad == "CHAPTER I" and a3.pad == "CHAPTER II"
    assert a2.opschrift == "Definitions"
    assert "places of business are in different States" in a1.tekst
    assert '"Breach of contract" means any failure' in a2.tekst
    assert "validity of the contract" in a3.tekst
    assert all("United Nations" not in a.tekst and "A/CN.9/XXXX" not in a.tekst for a in g.artikelen)
    assert all("Explanatory note" not in a.tekst and "Resolution adopted" not in a.tekst for a in g.artikelen)
    assert all("V.19-09951" not in a.tekst for a in g.artikelen)


def test_uncitral_haal_op_kiest_engelse_pdf(monkeypatch):
    from synoptikon.importers import pdftekst, uncitral

    pagina = uncitral.BASIS + uncitral.PADEN["cisg"]
    gezien = []

    def haal(url):
        gezien.append(url)
        if url == pagina:
            return (
                b'<a href="/files/19-09951_f.pdf">Frans</a>'
                b'<a href="/files/19-09951_e_ebook.pdf">Engels</a>'
            )
        if url.endswith("/files/19-09951_e_ebook.pdf"):
            return b"%PDF-1.7"
        raise AssertionError(url)

    monkeypatch.setattr(uncitral, "_haal", haal)
    monkeypatch.setattr(pdftekst, "regels", lambda data: _paginas())
    g = uncitral.haal_op("cisg", titel="CISG")

    assert g.bron_url.endswith("/files/19-09951_e_ebook.pdf")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3"]
    assert gezien == [pagina, uncitral.BASIS + "/files/19-09951_e_ebook.pdf"]


def test_uncitral_register_heeft_dertien_tekstinstrumenten():
    from synoptikon.importers import register

    regels = [w for w in register.WETTEN if w.stelsel == "UNCITRAL"]
    assert len(regels) == 13
    assert sum(1 for w in regels if w.id.startswith("model-")) == 6
    assert {w.id for w in regels} >= {
        "cisg", "limitation", "electronic-communications", "rotterdam-rules",
        "new-york-convention", "singapore-mediation", "judicial-sale-ships",
    }
    assert all(w.importer == "uncitral" for w in regels)


def test_uncitral_dekking_met_register():
    from synoptikon.db import session
    from synoptikon.services import dekking

    with session() as s:
        r = dekking.meet(s, "UNCITRAL")
        assert (r.methode, r.totaal) == ("register", 13)
        assert "zonder" in r.bron
        s.rollback()


def test_uncitral_bron_en_inventaris():
    from synoptikon.importers import bronnen_wereld
    from synoptikon.services import gegevensbronnen

    b = gegevensbronnen.van("https://uncitral.un.org/en/texts/salegoods/conventions/sale_of_goods/cisg")
    assert b is not None
    assert (b.stelsel, b.hergebruik, b.geverifieerd) == ("UNCITRAL", "nee", True)
    assert gegevensbronnen.mag_importeren("https://uncitral.un.org/en/texts")
    assert not gegevensbronnen.mag_importeren("https://uncitral.un.org/en/texts", commercieel=True)
    s = bronnen_wereld.per_code()["UNCITRAL"]
    assert bronnen_wereld.status(s) == "importer" and s.bron == "uncitral.un.org texts"

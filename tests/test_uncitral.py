"""UNCITRAL (#81): pdf-import, vast register, bronnen en dekking."""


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

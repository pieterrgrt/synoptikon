"""NO: Lovdata-dataset "Gjeldende lover"."""
from synoptikon.importers import lovdata


def test_geldende_ids_uit_de_dataset(monkeypatch):
    monkeypatch.setattr(lovdata, "_dataset", lambda: {
        "nl/nl-19180531-004.xml": b"",
        "nl/nl-18140517-000.xml": b"",
        "sf/sf-20200101-001.xml": b"",
    })
    assert lovdata.geldende_ids() == {"1918-05-31-4", "1814-05-17-0"}


def _wet(*koppen: str) -> bytes:
    return ("<html><body><main>" + "".join(
        f'<article class="legalArticle"><h3 class="legalArticleHeader"><span class="legalArticleValue">{k}</span></h3>'
        f'<article class="legalP">Tekst {k}.</article></article>' for k in koppen) + "</main></body></html>").encode()


def test_verdrag_met_artikelen_in_plaats_van_paragrafen():
    g = lovdata.parse(_wet("Artikkel 1", "Art. 2", "Art 3 a", "Artikel 4"), "1934-11-19-0")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3 a", "4"]
    assert g.stijl == "Art" and g.artikelen[1].tekst == "Tekst Art. 2."


def test_artikelen_van_een_bijlage_botsen_niet_met_de_wet():
    g = lovdata.parse(_wet("§ 1", "§ 2", "Artikkel 1"), "1999-05-21-30")
    assert [a.nummer for a in g.artikelen] == ["1", "2"] and g.stijl is None

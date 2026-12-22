"""De bronnenkaart is volledig: elk stelsel is onderzocht en heeft een bron en een reden (#62, tweede ronde)."""
from synoptikon.importers import bronnen_wereld as bw


def test_alleen_de_ouder_gb_is_niet_onderzocht():
    assert [s.code for s in bw.INVENTARIS if bw.status(s) == "onbekend"] == ["GB"]


def test_elk_stelsel_zonder_importer_heeft_bron_en_gedateerde_reden():
    for s in bw.INVENTARIS:
        if bw.status(s) in ("gepland", "geen_bron"):
            assert s.bron and s.reden and "-12-2026" in s.reden, s.code

"""De bronnenkaart is volledig: elk stelsel is onderzocht en heeft een bron en een reden (#62, tweede ronde)."""
from synoptikon.importers import bronnen_wereld as bw


def test_alleen_de_ouder_gb_is_niet_onderzocht():
    assert [s.code for s in bw.INVENTARIS if bw.status(s) == "onbekend"] == ["GB"]


def test_elk_stelsel_zonder_importer_heeft_bron_en_gedateerde_reden():
    for s in bw.INVENTARIS:
        if bw.status(s) in ("gepland", "geen_bron"):
            assert s.bron and s.reden and "-12-2026" in s.reden, s.code


def test_gepland_zegt_of_er_tekst_gelezen_is():
    for s in bw.INVENTARIS:
        if bw.status(s) == "gepland":
            assert s.reden.startswith(("tekst gelezen", "tekst nog niet gelezen")), s.code


def test_onleesbare_of_voorbehouden_bronnen_zijn_geen_bron():
    """Een 5xx op robots.txt, een verbod of een Content-Signal use=reference: geen importer zonder besluit."""
    per = bw.per_code()
    for c in ("TT", "ME", "US-AK", "US-OK", "US-PR", "MR", "TG"):
        assert bw.status(per[c]) == "geen_bron", c


def test_be_en_pt_blijven_een_selectie_met_de_reden_erbij():
    """Geen toegestane volledige bron voor BE en PT (#527): de kaart zegt waarom er geen register is."""
    from synoptikon.services import dekking

    per = bw.per_code()
    for c in ("BE", "PT"):
        assert c not in dekking.REGISTERS, c
        assert per[c].reden and "02-01-2027" in per[c].reden and "selectie" in per[c].reden, c


def test_sk_si_en_lv_blijven_een_selectie_met_de_reden_erbij():
    """Geen toegestane lijst van geldende wetten voor SK, SI en LV (#528): de kaart zegt waarom er geen register is."""
    from synoptikon.services import dekking

    per = bw.per_code()
    for c in ("SK", "SI", "LV"):
        assert c not in dekking.REGISTERS, c
        assert per[c].reden and "02-01-2027" in per[c].reden and "selectie" in per[c].reden, c


def test_li_en_ge_hebben_een_register_en_rs_blijft_een_selectie_met_de_reden_erbij():
    """LI en GE meten tegen alle geldende wetten (#529); RS heeft alleen een rubriekenboom zonder ELI en blijft een selectie."""
    from synoptikon.services import dekking

    per = bw.per_code()
    assert "LI" in dekking.REGISTERS and "GE" in dekking.REGISTERS
    assert "RS" not in dekking.REGISTERS
    assert per["RS"].reden and "02-01-2027" in per["RS"].reden and "selectie" in per["RS"].reden

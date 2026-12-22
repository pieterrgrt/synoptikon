"""De wereldvelden (soort, ouder, iso) van bestaande stelsels vullen uit de inventaris (#99)."""
from sqlalchemy import select

from synoptikon.db import _stelsel_wereld, session
from synoptikon.models import Stelsel

CODES = ("QC", "US", "HK", "EN")


def _stand() -> dict:
    with session() as s:
        return {st.code: (st.soort, st.ouder, st.iso) for st in s.scalars(select(Stelsel)).all()}


def _herstel(bewaard: dict) -> None:
    with session() as s:
        for code, (soort, ouder, iso) in bewaard.items():
            st = s.get(Stelsel, code)
            st.soort, st.ouder, st.iso = soort, ouder, iso


def test_qc_us_hk_en_krijgen_verwachte_waarden():
    bewaard = _stand()
    try:
        with session() as s:
            for code in CODES:
                st = s.get(Stelsel, code)
                st.soort = st.ouder = st.iso = None
        with session() as s:
            _stelsel_wereld(s)
        stand = _stand()
        assert stand["QC"] == ("deelstaat", "CA", "CA-QC")
        assert stand["US"] == ("staat", None, None)
        assert stand["HK"] == ("gebied", "CN", None)
        assert stand["EN"] == ("deelstaat", "GB", "GB-ENG")
    finally:
        _herstel(bewaard)


def test_gevulde_waarde_blijft_staan():
    bewaard = _stand()
    try:
        with session() as s:
            st = s.get(Stelsel, "QC")
            st.soort, st.ouder, st.iso = "eigen", "ZZ", "ZZ-QC"
        with session() as s:
            _stelsel_wereld(s)
        assert _stand()["QC"] == ("eigen", "ZZ", "ZZ-QC")
    finally:
        _herstel(bewaard)


def test_tweede_keer_geen_wijziging():
    bewaard = _stand()
    try:
        with session() as s:
            for code in CODES:
                st = s.get(Stelsel, code)
                st.soort = st.ouder = st.iso = None
        with session() as s:
            _stelsel_wereld(s)
        eerste = _stand()
        with session() as s:
            _stelsel_wereld(s)
        assert _stand() == eerste
    finally:
        _herstel(bewaard)


def test_golf_6_gulf_en_balkan_hebben_status_met_reden():
    from synoptikon.importers.bronnen_wereld import per_code

    bronnen = per_code()
    for code in ("SA", "JO", "KW", "BH", "MK"):
        assert bronnen[code].status == "geen_bron" and "21-12-2026" in bronnen[code].reden
    for code in ("BA", "ME", "AL"):
        assert bronnen[code].reden and "21-12-2026" in bronnen[code].reden
    for code in ("QA", "OM", "LB", "RS"):  # bijgewerkt in #245
        assert bronnen[code].reden and "22-12-2026" in bronnen[code].reden
    assert bronnen["RS"].status == "geen_bron"

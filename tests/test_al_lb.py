"""Albanië (qbz.gov.al) en Libanon (Legiliban), #272, zonder netwerk."""
from pathlib import Path

from synoptikon import db as database
from synoptikon.importers import bronnen_wereld, fletorja, legiliban, register
from synoptikon.models import Stelsel
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def test_albanie_artikelen_koppen_en_tikfout():
    g = fletorja.parse((FIX / "al_civil_kort.docx").read_bytes(), "ligj/1994/07/29/7850", versie="2026-07-23")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3", "1005", "1006", "1007"]  # "Neni l006" in de bron
    assert (g.versie, g.ruw_extensie) == ("2026-07-23", "docx")
    assert g.bron_url == "https://qbz.gov.al/eli/ligj/1994/07/29/7850"
    assert g.artikelen[0].tekst.startswith("Çdo person fizik")
    assert g.artikelen[0].pad == ("TITULLI I · SUBJEKTET E SË DREJTËS CIVILE › KREU I · PERSONAT FIZIKË")
    assert all(a.tekst and "Neni" not in a.tekst.split()[0] for a in g.artikelen)


def test_libanon_artikelen_zonder_franse_vertaling():
    g = legiliban.parse((FIX / "lb_penal_kort.html").read_bytes(), "244611")
    nummers = [a.nummer for a in g.artikelen]
    assert nummers[:3] == ["1", "2", "3"] and "200" in nummers
    assert "118" not in nummers  # ingetrokken: alleen een kop
    assert all(a.tekst and "Art." not in a.tekst and a.pad for a in g.artikelen)
    assert "عدلت" not in g.artikelen[2].tekst  # de wijzigingsnoot hoort bij de kop
    assert int(g.versie) >= 1948


def test_register_inventaris_bron_en_verwijzing():
    per = bronnen_wereld.per_code()
    with database.session() as s:
        for code in ("AL", "LB"):
            assert s.get(Stelsel, code) is not None
            assert bronnen_wereld.status(per[code]) == "importer"
    assert len([w for w in register.WETTEN if w.stelsel == "AL"]) == 7
    assert len([w for w in register.WETTEN if w.stelsel == "LB"]) == 5
    assert gegevensbronnen.is_tweede(legiliban.URL.format("244226"))
    assert not gegevensbronnen.is_tweede("https://qbz.gov.al/eli/ligj/1994/07/29/7850")
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("art. 2 KPen")] == [("AL", "2", "KPen")]

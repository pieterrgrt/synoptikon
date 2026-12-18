"""SK: Slov-Lex-pagina's parsen (fixture, geen netwerk), register, inventaris en dekking."""
from pathlib import Path

import pytest

from synoptikon.db import session
from synoptikon.importers import bronnen_wereld, register, slovlex, slovlex_register
from synoptikon.importers.http import Ongewijzigd
from synoptikon.services import artikelen, dekking, gegevensbronnen

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def oz():
    return slovlex.parse((FIX / "sk_oz.html").read_text(encoding="utf-8"), "1964/40",
                         titel="Občiansky zákonník")


def test_parse_paragrafen_koppen_en_versie(oz):
    assert oz.titel == "Občiansky zákonník"
    assert oz.versie == "2026-07-31"
    assert [a.nummer for a in oz.artikelen] == ["1", "2", "3", "4", "5", "6"]
    a1 = oz.artikelen[0]
    assert a1.opschrift is None
    assert a1.pad == "PRVÁ ČASŤ · VŠEOBECNÉ USTANOVENIA › Prvá hlava · OBČIANSKOPRÁVNE VZŤAHY A ICH OCHRANA"
    assert a1.tekst.startswith("(1) Úprava občianskoprávnych vzťahov prispieva")
    assert "\n\n(2) Občiansky zákonník upravuje majetkové vzťahy" in a1.tekst
    assert a1.tekst.endswith("neupravujú iné zákony.")  # voetnootverwijzing 1) valt weg
    assert "1)" not in a1.tekst.replace("(1)", "")
    assert oz.artikelen[1].tekst.startswith("(1) Občianskoprávne vzťahy vznikajú z právnych úkonov")
    assert oz.artikelen[5].pad == "PRVÁ ČASŤ · VŠEOBECNÉ USTANOVENIA › Prvá hlava · OBČIANSKOPRÁVNE VZŤAHY A ICH OCHRANA"


def test_parse_artikel_met_opschrift_en_wijzigingswet():
    html = ('<div id="predpis"><div class="cast Skupina"><div class="castOznacenie">PRVÁ ČASŤ</div>'
            '<div class="paragraf Skupina"><div class="paragrafOznacenie">§ 1</div>'
            '<div class="paragrafNadpis NADPIS">Definícia</div>'
            '<div class="odsek Skupina"><div class="odsekOznacenie">(1)</div>'
            '<div class="text">A</div></div></div></div></div>')
    g = slovlex.parse(html, "1964/40", titel="t")
    assert g.artikelen[0].opschrift == "Definícia"
    assert g.artikelen[0].pad == "PRVÁ ČASŤ"
    assert g.artikelen[0].tekst == "(1) A"
    # Een gemengde wijzigingswet: alleen Čl. I met eigen delen telt, Čl. II (wijzigingen) niet.
    verboden = ('<div id="predpis"><div class="clanok Skupina"><div class="clanokOznacenie">Čl. I</div>'
                '<div class="cast Skupina"><div class="castOznacenie">PRVÁ ČASŤ</div>'
                '<div class="paragraf Skupina"><div class="paragrafOznacenie">§ 1</div>'
                '<div class="text">A</div></div></div></div>'
                '<div class="clanok Skupina"><div class="clanokOznacenie">Čl. II</div>'
                '<div class="paragraf Skupina"><div class="paragrafOznacenie">§ 1</div>'
                '<div class="text">B</div></div></div></div>')
    g2 = slovlex.parse(verboden, "2024/108", titel="t")
    assert [a.nummer for a in g2.artikelen] == ["1"]
    assert g2.artikelen[0].tekst == "A"


def test_haal_op_gebruikt_znenie_en_statische_portal(monkeypatch):
    gezien = []

    def haal(url, params=None):
        gezien.append((url, params))
        if url == slovlex.ZOEK:
            return b'{"docs":[{"iri":"/SK/ZZ/1964/40/20260731"}]}'
        return (FIX / "sk_oz.html").read_bytes()

    monkeypatch.setattr(slovlex, "_haal", haal)
    g = slovlex.haal_op("1964/40", titel="Občiansky zákonník")
    assert g.versie == "2026-07-31" and len(g.artikelen) == 6
    assert gezien[0] == (slovlex.ZOEK, {"zodpovedajucaUcinnost": slovlex.date.today().isoformat(),
                                        "predpis": "/SK/ZZ/1964/40"})
    assert gezien[1][0] == "https://static.slov-lex.sk/static/SK/ZZ/1964/40/20260731.portal"
    with pytest.raises(Ongewijzigd):
        slovlex.haal_op("1964/40", bestaande_versie="2026-07-31")


def test_geldende_zakony_filtert_novelen_en_ustavne_zakony():
    pages = {
        ("Zakon", 0): {"numFound": 3, "docs": [
            {"iri": "/SK/ZZ/1964/40/20260731", "nazov": "Občiansky zákonník"},
            {"iri": "/SK/ZZ/2026/331/20270101", "nazov": "Zákon, ktorým sa mení zákon č. 385/2008 Z. z."},
            {"iri": "/SK/ZZ/2024/108/20260927", "nazov": "Zákon o ochrane spotrebiteľa a o zmene a doplnení niektorých zákonov"},
        ]},
        ("UstavnyZakon", 0): {"numFound": 1, "docs": [
            {"iri": "/SK/ZZ/1992/460/20251101", "nazov": "Ústava Slovenskej republiky"},
        ]},
    }
    assert slovlex_register.geldende_zakony(lambda typ, start: pages[(typ, start)], rows=500) == {
        "1964/40", "2024/108", "1992/460",
    }


def test_register_inventaris_en_citeren():
    wetten = [w for w in register.WETTEN if w.stelsel == "SK"]
    assert [(w.id, w.wet) for w in wetten][:2] == [("1964/40", None), ("1992/460", "Ústava SR")]
    assert all(w.importer == "slovlex" for w in wetten)
    assert {w.wet for w in wetten if w.wet} <= set(artikelen.ANDERE_WETTEN["SK"])
    assert artikelen.citeer("SK", "40", None) == "§ 40 OZ"
    assert ("SK", "40", None) in {(r.stelsel, r.nummer, r.wet) for r in artikelen.herken("§ 40 OZ")}

    inv = bronnen_wereld.per_code()["SK"]
    assert bronnen_wereld.status(inv) == "importer" and "slov-lex" in inv.bron.lower()
    bron = gegevensbronnen.van("https://www.slov-lex.sk/ezbierky/pravne-predpisy/SK/ZZ/1964/40/20260731")
    assert bron.stelsel == "SK" and gegevensbronnen.mag_importeren(bron.licentie_url or "https://www.slov-lex.sk/")


def test_dekking_sk_tegen_register(monkeypatch):
    monkeypatch.setattr(slovlex_register, "geldende_zakony", lambda: {"1964/40", "1992/460"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"1964/40"})
    with session() as s:
        r = dekking.meet(s, "SK")
        assert r.methode == "register"
        assert (r.totaal, r.aanwezig) == (2, 1)
        assert r.bron.startswith("Slov-Lex")
        s.rollback()

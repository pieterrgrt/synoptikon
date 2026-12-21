"""SK: Slov-Lex-parser met offline fixtures, register, bron en citeerregels (#181)."""
from pathlib import Path

from sqlalchemy import delete

from synoptikon import db as database
from synoptikon.importers import bronnen_wereld, register, slovlex, store
from synoptikon.models import Systematiek, Wettekst
from synoptikon.services import dekking, gegevensbronnen
from synoptikon.services.artikelen import Plaatser, formatteer_bereik, herken, lees, parse_bereik, sleutel
from synoptikon.services.systematiek import bouw_uit_wettekst

FIX = Path(__file__).parent / "fixtures"


def test_parse_ipr_artikelen_pad_en_alineas():
    g = slovlex.parse((FIX / "sk_ipr_kort.html").read_bytes(), "1963/97")
    assert (g.wet_id, g.versie, g.ruw_extensie, g.stijl) == ("SK/ZZ/1963/97", "2026-07-15", "html", "§")
    assert g.titel == "o medzinárodnom práve súkromnom a procesnom"
    assert g.bron_url == "https://static.slov-lex.sk/static/SK/ZZ/1963/97/20260715.html"
    assert [a.nummer for a in g.artikelen] == ["1", "5", "37a"]
    per = {a.nummer: a for a in g.artikelen}
    assert per["1"].opschrift == "Účel zákona" and per["1"].pad == "Úvodné ustanovenia"
    assert per["5"].pad == "ČASŤ I · USTANOVENIA KOLÍZNE › Oddiel 1 · Kolízne ustanovenia › Vecné práva"
    assert per["37a"].tekst.startswith("Právomoc slovenského súdu je daná aj\n\na) ")
    assert "b) vo veciach" in per["37a"].tekst and "1)" not in per["37a"].tekst
    assert "Deze voetnoot" not in per["37a"].tekst


def test_parse_grondwet_behoudt_clanak_nummer_en_pad():
    g = slovlex.parse((FIX / "sk_ustava_kort.html").read_bytes(), "SK/ZZ/1992/460")
    assert g.versie == "2025-11-01" and [a.nummer for a in g.artikelen] == ["Čl. 1", "Čl. 2"]
    a1 = g.artikelen[0]
    assert a1.pad == "PRVÁ HLAVA › Prvý oddiel · ZÁKLADNÉ USTANOVENIA"
    assert a1.tekst.startswith("(1) Slovenská republika") and "\n\n(2) Neviaže" in a1.tekst


def test_clanak_adressering_en_systematiek():
    for invoer in ("Čl. 1 CSP", "čl. 1 CSP", "Čl.1 CSP"):
        r = lees("SK", invoer)
        assert (r.nummer, r.wet, r.citeer) == ("Čl. 1", "CSP", "Čl. 1 CSP")
    for invoer in ("Čl. 1 Ústava", "art. 1 Ústava", "Čl.1 Ústava", "čl.1 Ústava"):
        r = lees("SK", invoer)
        assert (r.nummer, r.wet, r.citeer) == ("Čl. 1", "Ústava", "Čl. 1 Ústava")
    assert sleutel("SK", "Čl. 1") is not None
    assert sleutel("SK", "Čl. 1") != sleutel("SK", "1")  # geen § 1 CSP bij een Čl.-verwijzing
    assert parse_bereik("SK", "Čl. 1–2") == (sleutel("SK", "Čl. 1"), sleutel("SK", "Čl. 2"))
    assert formatteer_bereik("SK", ["Čl. 1", "Čl. 2"]) == "Čl. 1–2"
    assert formatteer_bereik("SK", ["Čl. 1", "1"]) == ""

    class K:
        wet = None

        def __init__(self, id, parent_id, code, bereik):
            self.id, self.parent_id, self.code, self.bereik, self.label = id, parent_id, code, bereik, code

    p = Plaatser("SK", [K(1, None, "X", None), K(2, 1, "X-1", "§§ 1–10")])
    assert [k.code for k in p.pad("1")] == ["X", "X-1"]
    assert p.pad("Čl. 1") == []
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "SK"))
        s.execute(delete(Systematiek).where(Systematiek.stelsel_code == "SK"))
        g = slovlex.parse((FIX / "sk_ustava_kort.html").read_bytes(), "1992/460")
        w = store.sla_op(s, "SK", g, wet="Ústava")
        resultaat = bouw_uit_wettekst(s, w)
        assert resultaat.artikelen == 2  # beide Čl.-artikelen, geen overgeslagen nummers
        s.execute(delete(Systematiek).where(Systematiek.stelsel_code == "SK"))
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "SK"))
        s.commit()


def test_parse_consumentenwet_neemt_alleen_eigen_clanak():
    g = slovlex.parse((FIX / "sk_consument_kort.html").read_bytes(), "2024/108")
    assert [a.nummer for a in g.artikelen] == ["1"]
    a = g.artikelen[0]
    assert a.opschrift == "Predmet a pôsobnosť zákona" and a.pad == "PRVÁ ČASŤ · ZÁKLADNÉ USTANOVENIA"
    assert "a) práva" in a.tekst and "andere wet" not in a.tekst


def test_parse_csp_houdt_clanak_en_paragraf_uit_elkaar():
    g = slovlex.parse((FIX / "sk_csp_kort.html").read_bytes(), "2015/160")
    assert [a.nummer for a in g.artikelen] == ["Čl. 1", "1"]
    assert g.artikelen[0].pad is None
    assert g.artikelen[1].pad == "PRVÁ ČASŤ · VŠEOBECNÉ USTANOVENIA › PRVÁ HLAVA · PREDMET ZÁKONA"


def test_kies_versie_en_haal_op_gebruiken_geldende_historierij(monkeypatch):
    historie = (FIX / "sk_historie.portal").read_bytes()
    assert slovlex.kies_versie(historie, "2026-12-21") == "20260715"
    assert slovlex.kies_versie(historie, "2026-01-01") == "20250101"
    assert slovlex.kies_versie(historie, "2024-01-01") is None
    gezien = []

    def haal(url):
        gezien.append(url)
        return historie if url.endswith("index.portal") else (FIX / "sk_ipr_kort.html").read_bytes()

    monkeypatch.setattr(slovlex, "_haal", haal)
    g = slovlex.haal_op("1963/97", datum="2026-12-21")
    assert g.versie == "2026-07-15" and len(g.artikelen) == 3
    assert gezien == [
        "https://static.slov-lex.sk/static/SK/ZZ/1963/97/index.portal",
        "https://static.slov-lex.sk/static/SK/ZZ/1963/97/20260715.html",
    ]


def test_lokale_import_van_fixture():
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "SK"))
        s.commit()
    g = slovlex.parse((FIX / "sk_ipr_kort.html").read_bytes(), "1963/97")
    with database.session() as s:
        w = store.sla_op(s, "SK", g, wet="ZMPS")
        assert (w.stelsel_code, w.aantal, len(w.artikelen)) == ("SK", 3, 3)
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "SK"))
        s.commit()


def test_register_bron_inventaris_en_dekking_sk():
    sk = [w for w in register.WETTEN if w.stelsel == "SK"]
    assert len(sk) == 6 and all(w.importer == "slovlex" for w in sk)
    assert {w.id for w in sk} == {
        "SK/ZZ/1964/40", "SK/ZZ/1992/460", "SK/ZZ/1991/513", "SK/ZZ/2024/108", "SK/ZZ/2015/160", "SK/ZZ/1963/97",
    }
    assert next(w for w in sk if w.wet is None).titel == "Občiansky zákonník"
    bron = gegevensbronnen.van("https://static.slov-lex.sk/static/SK/ZZ/1963/97/20260715.html")
    assert bron is not None and bron.stelsel == "SK" and bron.hergebruik == "open" and bron.geverifieerd
    inv = bronnen_wereld.per_code()["SK"]
    assert bronnen_wereld.status(inv) == "importer" and "Slov-Lex" in inv.bron
    assert dekking._selectie("SK").methode == "selectie" and len(dekking._selectie("SK").officieel) == 6


def test_slowaakse_verwijzingen():
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("§ 5 ObčZ")] == [("SK", "5", None)]
    # ZMPS bestaat ook in CZ; beide verwijzingen zijn zonder extra context geldig.
    assert ("SK", "37a", "ZMPS") in [(r.stelsel, r.nummer, r.wet) for r in herken("§ 37a ZMPS")]

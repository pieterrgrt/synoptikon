"""Dekking: officieel register tegenover wat er in Synoptikon staat."""
import json

from synoptikon.db import session
from synoptikon.importers import register
from synoptikon.importers.bijwerken import _wet_id
from synoptikon.models import Dekking
from synoptikon.services import dekking
from synoptikon.services.dekking import Meting


def test_wet_id_zoals_de_importer_het_opslaat():
    def w(importer, id):
        return register.Wet("XX", None, importer, id, "t")
    assert _wet_id(w("gii", "BGB")) == "bgb"
    assert _wet_id(w("fedlex", "cc/24/233_245_233")) == "eli/cc/24/233_245_233"
    assert _wet_id(w("riksdagen", "1915:218")) == "sfs-1915-218"
    assert _wet_id(w("riksdagen", "sfs-1915-218")) == "sfs-1915-218"
    assert _wet_id(w("bwb", "BWBR0005291")) == "BWBR0005291"


def test_meten_tegen_een_register(monkeypatch, client):
    echt = ["BWBR0000001", "BWBR0000002", "BWBR0000003"]
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: set(echt) | {"BWBR0000004-niet-in-register"})
    with session() as s:
        monkeypatch.setitem(dekking.REGISTERS, "NL", lambda db: Meting("register", "test", set(echt) | {"BWBR9999999"}))
        r = dekking.meet(s, "NL")
        s.commit()
        assert (r.totaal, r.aanwezig, r.procent) == (4, 3, 75.0)
        assert json.loads(r.ontbrekend) == ["BWBR9999999"]
    html = client.get("/dekking").text
    assert "75.0<small>&nbsp;%</small>" in html and "BWBR9999999" in html  # getal en teken blijven bij elkaar (#68)
    assert "75.0" in client.get("/stelsels").text


def test_meten_tegen_lovdata_register(monkeypatch):
    from synoptikon.importers import lovdata

    monkeypatch.setattr(lovdata, "geldende_ids", lambda: {"1918-05-31-4", "1814-05-17-0", "2005-06-17-90"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"1918-05-31-4"})
    with session() as s:
        r = dekking.meet(s, "NO")
        assert r.methode == "register" and r.totaal == 3 and r.aanwezig == 1
        s.rollback()


def test_meten_tegen_egov_register(monkeypatch):
    from synoptikon.importers import egov

    monkeypatch.setattr(egov, "geldende_wetten", lambda: {"129AC0000000089", "132AC0000000048", "321CONSTITUTION"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"129AC0000000089"})
    with session() as s:
        r = dekking.meet(s, "JP")
        assert r.methode == "register" and r.totaal == 3 and r.aanwezig == 1
        s.rollback()


def test_fout_bij_meten_houdt_oude_cijfers(monkeypatch):
    def kapot(db):
        raise OSError("bron weg")
    monkeypatch.setitem(dekking.REGISTERS, "DE", kapot)
    with session() as s:
        s.merge(Dekking(stelsel_code="DE", methode="register", totaal=10, aanwezig=9))
        s.commit()
        r = dekking.meet(s, "DE")
        assert r.fout and "bron weg" in r.fout and (r.totaal, r.aanwezig) == (10, 9)


def test_oude_cijfers_met_fout_tonen_de_reden(client):
    with session() as s:
        s.merge(Dekking(stelsel_code="RO", methode="register", totaal=11350, aanwezig=7, fout="403"))
        s.commit()
    assert "de teksten worden niet ververst" in client.get("/dekking").text


def test_zonder_register_eigen_selectie():
    with session() as s:
        r = dekking.meet(s, "BE")
        assert r.methode == "selectie"


def test_honderd_procent_alleen_als_er_niets_ontbreekt():
    def p(aanwezig, totaal):
        return Dekking(stelsel_code="XX", methode="register", aanwezig=aanwezig, totaal=totaal).procent
    assert p(2149, 2150) == 99.9
    assert p(76, 76) == 100.0
    assert p(0, 0) is None


def test_raster_volledig_en_zonder_bron(client):
    with session() as s:
        s.merge(Dekking(stelsel_code="FR", methode="register", totaal=76, aanwezig=76))
        s.merge(Dekking(stelsel_code="NL", methode="register", totaal=2150, aanwezig=2149))
        s.merge(Dekking(stelsel_code="PL", methode="selectie", totaal=0, aanwezig=0))
        s.commit()
    html = client.get("/dekking").text
    assert 'class="dekking-cel dekking-vol" href="#dekking-FR"' in html
    assert 'class="dekking-cel" href="#dekking-NL"' in html
    assert 'class="dekking-cel dekking-geen" href="#dekking-PL"' in html
    assert "0 / 0" not in html


def test_regeling_met_alleen_een_titel_telt_niet_mee(monkeypatch):
    from synoptikon.importers import gii
    from synoptikon.models import ZonderTekst

    monkeypatch.setattr(gii, "toc", lambda c=None: [("A", "A_2026"), ("B", "b"), ("C", "c")])
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"a_2026"})
    with session() as s:
        s.merge(ZonderTekst(stelsel_code="DE", wet_id="b", titel="B"))
        s.flush()
        r = dekking.meet(s, "DE")
        assert (r.totaal, r.aanwezig, json.loads(r.ontbrekend)) == (2, 1, ["c"])
        assert "1 met alleen een titel" in r.bron
        s.rollback()


def test_eu_alleen_scan_telt_niet_mee():
    from synoptikon.models import EuHandeling, ZonderTekst
    from synoptikon.services import dekking
    with session() as s:
        s.add(EuHandeling(celex="31962R9999", soort="verordening", variant="basis", titel="scan"))
        s.merge(ZonderTekst(stelsel_code="EU", wet_id="31962R9999", titel="scan"))
        s.flush()
        m = dekking._eu(s)
        assert "31962R9999" not in m.officieel and "1 die er alleen als scan zijn" in m.bron
        s.rollback()


def test_hk_dekking_tegen_register(monkeypatch):
    from synoptikon.importers import hkel

    monkeypatch.setattr(hkel, "geldende_ordinances", lambda zips=None: {"cap26", "cap71"})
    with session() as s:
        r = dekking.meet(s, "HK")
        assert r.methode == "register" and r.totaal == 2
        s.rollback()


def test_inventaris_alle_staten_en_unieke_codes():
    from collections import Counter

    from synoptikon.importers import bronnen_wereld as bw
    from synoptikon.seed.regios import regio

    codes = Counter(s.code for s in bw.INVENTARIS)
    assert not [c for c, n in codes.items() if n > 1]
    assert sum(1 for s in bw.INVENTARIS if s.soort == "staat") == 193 + 4  # VN, waarnemers, Taiwan en Kosovo
    assert all(s.status in bw.STATUSSEN and s.soort in bw.SOORTEN and len(s.code) <= 8 for s in bw.INVENTARIS)
    assert all(regio(s.code) != "overig" for s in bw.INVENTARIS)
    assert {"US-LA", "QC", "SC", "GB-NIR", "HK", "MO", "ES-CT", "JE"} <= set(codes)
    assert bw.status(bw.per_code()["DE"]) == "importer" and bw.status(bw.per_code()["CY"]) == "geen_bron"


def test_zonder_selectie_geen_bron_met_reden():
    with session() as s:
        r = dekking.meet(s, "HU")
        assert (r.methode, r.procent) == ("geen_bron", None) and "njt.hu" in r.reden


def test_rve_beste_bron():
    from synoptikon.importers import bronnen_wereld as bw

    rve = bw.per_code()["RVE"]
    assert rve.status == "importer" and "Cloudflare" in rve.reden
    with session() as s:
        r = dekking.meet(s, "RVE")
        assert (r.methode, r.totaal) == ("beste_bron", 233) and "Wikidata" in r.bron


def test_kz_cn_ae_geen_bron():
    from synoptikon.importers import bronnen_wereld as bw

    per_code = bw.per_code()
    for c, woord in (("KZ", "robots.txt"), ("CN", "robots.txt"), ("AE", "Cloudflare")):
        assert per_code[c].status == "geen_bron"
        with session() as s:
            r = dekking.meet(s, c)
            assert r.methode == "geen_bron" and woord in r.reden
    assert per_code["ID"].status == "importer"


def test_cy_geen_bron():
    from synoptikon.importers import bronnen_wereld as bw, register
    from synoptikon.services import gegevensbronnen

    per_code = bw.per_code()
    assert per_code["CY"].status == "geen_bron"
    with session() as s:
        r = dekking.meet(s, "CY")
        assert r.methode == "geen_bron" and "Cloudflare" in r.reden
    bron = gegevensbronnen.van("https://www.cylaw.org/nomoi/")
    assert bron.hergebruik == "nee" and bron.geverifieerd
    assert not any(w.stelsel == "CY" for w in register.WETTEN)


def test_is_geen_bron():
    from synoptikon.importers import bronnen_wereld as bw, register
    from synoptikon.services import gegevensbronnen

    per_code = bw.per_code()
    assert per_code["IS"].status == "geen_bron"
    with session() as s:
        r = dekking.meet(s, "IS")
        assert r.methode == "geen_bron" and "Cloudflare" in r.reden
    bron = gegevensbronnen.van("https://www.althingi.is/lagasafn/")
    assert bron.stelsel == "IS" and not bron.geverifieerd
    assert not any(w.stelsel == "IS" for w in register.WETTEN)


def test_wereldoverzicht_per_werelddeel_en_familie(client, monkeypatch):
    from dataclasses import replace

    from synoptikon.importers import bronnen_wereld as bw

    monkeypatch.setattr(bw, "INVENTARIS", [replace(x, status="onbekend", reden=None) if x.code == "BI" else x for x in bw.INVENTARIS])
    with session() as s:
        s.merge(Dekking(stelsel_code="RU", methode="geen_bron", totaal=0, aanwezig=0, reden="pravo.gov.ru weigert"))
        s.commit()
        groepen = {g.sleutel: g for g in dekking.wereld(s)}
        assert sum(len(g.regels) for g in groepen.values()) >= 280
        assert "US-CA" in {r.code for r in groepen["noord_amerika"].regels}
        assert "SYC" in {r.code for r in groepen["afrika"].regels}
    html = client.get("/dekking").text
    assert 'class="dekking-cel dekking-geen" href="#dekking-RU"' in html and "pravo.gov.ru weigert" in html
    assert 'class="dekking-cel dekking-open" title="Burundi"' in html  # nog niet onderzocht: geen link, geen regel
    assert 'id="dekking-BI"' not in html
    familie = client.get("/dekking?per=familie").text
    assert "Nog niet ingedeeld" in familie and "Post-Sovjet" in familie


def test_oost_europa_en_kaukasus_golf_5():
    from synoptikon.importers import bronnen_wereld as bw

    per_code = bw.per_code()
    for c, woord in (("UA", "WAF"), ("AZ", "naamserver")):
        assert per_code[c].status == "geen_bron" and woord in per_code[c].reden
    assert per_code["AM"].status == "importer"
    assert per_code["GE"].status == "importer" and "matsne.gov.ge" in per_code["GE"].bron


def test_tellingen_per_werelddeel_en_kaart(client):
    """#187: per werelddeel landen per stand; een deelstaat telt bij zijn ouder en de kaart linkt naar die regel."""
    from synoptikon.services.dekking import Groep, Regel, standen

    regels = [Regel("US", "Verenigde Staten", "onbekend"), Regel("US-PA", "Pennsylvania", "importer", ouder="US"),
              Regel("CA", "Canada", "geen_bron"), Regel("MX", "Mexico", "onbekend"),
              Regel("PL", "Polen", "importer", meting=Dekking(stelsel_code="PL", methode="selectie", totaal=0, aanwezig=0))]
    standen(regels)
    assert (regels[0].land, regels[0].doel) == ("selectie", "US-PA") and regels[1].land is None
    assert regels[4].land == "geen_bron"  # eigen keuze zonder wetten: niets om te tonen
    assert Groep("x", "x", regels).tellingen == {"gemeten": 0, "selectie": 1, "geen_bron": 2, "open": 1}
    with session() as s:
        s.merge(Dekking(stelsel_code="FR", methode="register", totaal=76, aanwezig=70))
        s.commit()
        groepen = {g.sleutel: g for g in dekking.wereld(s)}
        tel = groepen["europa_west"].tellingen
        assert tel["gemeten"] >= 1 and sum(tel.values()) == sum(1 for r in groepen["europa_west"].regels if r.land)
    html = client.get("/dekking").text
    assert '<a href="#dekking-FR"><title>' in html and 'class="kaart-gemeten"' in html
    assert 'class="dekking-balken"' in html and "nog niet onderzocht" in html

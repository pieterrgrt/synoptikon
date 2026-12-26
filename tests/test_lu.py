"""LU: Legilux (parsertest met fixture, register, dekking en verwijzingen)."""
from pathlib import Path

import httpx
import pytest

from synoptikon.importers import bronnen_wereld, legilux, legilux_register, register
from synoptikon.services import dekking, gegevensbronnen

FIX = Path(__file__).parent / "fixtures"


def _herken(t: str) -> list[tuple]:
    from synoptikon.services.artikelen import herken

    return [(r.stelsel, r.nummer, r.wet) for r in herken(t)]


@pytest.fixture(scope="module")
def cc():
    return legilux.parse((FIX / "lu_civil_kort.xml").read_bytes(), "code/civil")


def test_parse_luxemburgs_code_civil(cc):
    assert cc.wet_id == "code/civil"
    assert cc.titel == "Code civil"
    assert cc.versie == "2026-12-01"
    assert cc.bron_url == "https://legilux.public.lu/eli/etat/leg/code/civil"
    assert cc.ruw_extensie == "xml" and cc.ruw.startswith(b"<?xml")
    per = {a.nummer: a for a in cc.artikelen}
    assert set(per) == {"1er", "6-1", "9", "10", "99-1", "516"}
    a1 = per["1er"]
    assert a1.opschrift is None
    assert a1.pad == "TITRE PRELIMINAIRE · De la publication, des effets et de l'application des lois en général"
    assert a1.tekst.startswith("Les lois sont exécutoires dans tout le territoire luxembourgeois")
    assert "\n\nElles seront exécutées dans chaque partie du Grand-Duché" in a1.tekst
    assert "Décrété le 5 mars 1803" not in a1.pad and "Promulgation des lois" not in a1.tekst
    assert per["9"].tekst == "Abrogés (L. 23 avril 1934)" == per["10"].tekst
    a99 = per["99-1"]
    assert a99.tekst.startswith("(1) Les titulaires de l'autorité parentale")
    assert "(2) Les principaux de ces faits non cumulatifs peuvent être :" in a99.tekst
    assert "de se présenter publiquement comme appartenant au sexe revendiqué ;" in a99.tekst
    assert "L. du 10 août 2018" not in a99.tekst
    a516 = per["516"]
    assert a516.pad == "Livre II · Des biens et des différentes modifications de la propriété › Chapitre Ier · Des immeubles"
    assert a516.tekst == "Tous les biens sont meubles ou immeubles."


def test_haal_op_kiest_laatste_stand_en_haalt_via_legilux(monkeypatch):
    gezien = []
    xml = (FIX / "lu_civil_kort.xml").read_bytes()

    def dienst(verzoek):
        gezien.append((verzoek.method, str(verzoek.url)))
        if "sparqlendpoint" in str(verzoek.url):
            return httpx.Response(200, json={"results": {"bindings": [
                {"d": {"value": "2099-01-01"}, "f": {"value": "http://data.legilux.public.lu/filestore/eli/etat/leg/code/civil/20990101/fr/xml/verkeerd.xml"}, "t": {"value": "Toekomst"}},
                {"d": {"value": "2026-12-01"}, "f": {"value": "http://data.legilux.public.lu/filestore/eli/etat/leg/code/civil/20261201/fr/xml/eli-etat-leg-code-civil-20261201-fr-xml.xml"}, "t": {"value": "Code civil"}},
            ]}})
        return httpx.Response(200, content=xml)

    monkeypatch.setattr(legilux, "client", lambda **kw: httpx.Client(transport=httpx.MockTransport(dienst)))
    g = legilux.haal_op("code/civil")
    assert g.titel == "Code civil" and g.versie == "2026-12-01"
    assert gezien[0][0] == "GET" and "sparqlendpoint" in gezien[0][1]
    assert gezien[1][0] == "GET"
    assert gezien[1][1].startswith("https://legilux.public.lu/filestore/eli/etat/leg/code/civil/20261201/")
    assert "data.legilux.public.lu/filestore" not in gezien[1][1]


def test_register_lu_heeft_vier_codes():
    lu = [w for w in register.WETTEN if w.stelsel == "LU"]
    assert len(lu) == 4
    assert all(w.importer == "legilux" for w in lu)
    assert [w.id for w in lu] == ["code/civil", "code/commerce", "code/consommation", "code/procedure_civile"]
    assert next(w for w in lu if w.wet is None).titel == "Code civil"


def test_sleutels_en_geldende_wetten_luxemburg():
    assert legilux_register._sleutel("http://data.legilux.public.lu/eli/etat/leg/code/civil/20261201") == "code/civil"
    assert legilux_register._sleutel("http://data.legilux.public.lu/eli/etat/leg/loi/2009/05/29/n2/consolide/20111107") == "loi/2009/05/29/n2"
    assert legilux_register._sleutel("http://data.legilux.public.lu/eli/etat/leg/rgd/2017/02/17/a208/consolide/20180603") == "rgd/2017/02/17/a208"
    uris = [
        "http://data.legilux.public.lu/eli/etat/leg/code/civil/20261201",
        "http://data.legilux.public.lu/eli/etat/leg/code/civil/20251226",
    ]
    assert legilux_register.geldende_wetten(haal=lambda: uris) == {"code/civil"}


def test_dekking_lu_tegen_register(monkeypatch):
    monkeypatch.setattr(legilux_register, "geldende_wetten", lambda: {"code/civil", "code/commerce"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"code/civil"})
    from synoptikon.db import session

    with session() as s:
        r = dekking.meet(s, "LU")
        assert r.methode == "register"
        assert r.bron == "Legilux (SPARQL): geldende consolidaties (inForceStatus applicable)"
        assert (r.totaal, r.aanwezig) == (2, 1)
        assert '"code/commerce"' in r.ontbrekend
        s.rollback()


def test_bronnen_en_inventaris_lu():
    for url in ("https://legilux.public.lu/eli/etat/leg/code/civil",
                "https://legilux.public.lu/filestore/eli/etat/leg/code/civil/20261201/fr/xml/x.xml"):
        bron = gegevensbronnen.van(url)
        assert bron is not None and bron.stelsel == "LU" and bron.hergebruik == "open"
    data = gegevensbronnen.van("https://data.legilux.public.lu/sparqlendpoint")
    assert data is not None and data.stelsel == "LU" and data.soort == "catalogus"
    assert gegevensbronnen.mag_importeren("https://legilux.public.lu/eli/etat/leg/code/civil", commercieel=True)
    inv = bronnen_wereld.per_code()["LU"]
    assert inv.bron == "Legilux (legilux.public.lu, Akoma Ntoso-XML)"
    assert bronnen_wereld.status(inv) == "importer"


def test_luxemburgse_verwijzingen():
    assert _herken("art. 1134 C. civ. lux.") == [("LU", "1134", "C. civ. lux.")]
    assert _herken("art. L. 212-1 C. consom. lux.") == [("LU", "L212-1", "C. consom. lux.")]
    assert _herken("art. 1 NCPC lux.") == [("LU", "1", "NCPC lux.")]
    # "C. civ." zonder lux. blijft FR
    assert _herken("art. 1240 C. civ.") == [("FR", "1240", None)]


# --- volledig register (#468) -------------------------------------------------------------

def test_stand_en_haal_stand(monkeypatch):
    from synoptikon.importers import ImportOvergeslagen

    basis = "http://data.legilux.public.lu/eli/etat/"
    bestand = "http://data.legilux.public.lu/filestore/eli/etat/leg/loi/2000/01/01/n1/x.xml"
    rij = lambda c, d, f=None: {k: {"value": v} for k, v in  # noqa: E731
                                {"c": basis + c, "d": d, "t": "Version consolidée applicable au 01/02/2020 : Loi du 1er janvier 2000.", "f": f}.items() if v}
    monkeypatch.setattr(legilux_register, "_vraag", lambda q: [
        rij("leg/loi/2000/01/01/n1/consolide/20200201", "2020-02-01", bestand), rij("leg/rgd/2001/01/01/n1/consolide/20200201", "2020-02-01"),
        rij("adm/pa/2020/01/01/b1/consolide/20200201", "2020-02-01", bestand)])
    legilux_register.stand.cache_clear()
    stand = legilux_register.stand()
    legilux_register.stand.cache_clear()
    gezien = []

    def dienst(verzoek):
        gezien.append(str(verzoek.url))
        return httpx.Response(200, content=(FIX / "lu_civil_kort.xml").read_bytes())

    monkeypatch.setattr(legilux, "client", lambda **kw: httpx.Client(transport=httpx.MockTransport(dienst)))
    g = legilux.haal_stand("loi/2000/01/01/n1", stand["loi/2000/01/01/n1"])
    assert gezien == ["https://legilux.public.lu/filestore/eli/etat/leg/loi/2000/01/01/n1/x.xml"]
    assert (g.titel, g.versie, len(g.artikelen)) == ("Loi du 1er janvier 2000.", "2020-02-01", 6)
    with pytest.raises(ImportOvergeslagen, match="alleen een pdf"):
        legilux.haal_stand("x", stand["rgd/2001/01/01/n1"])
    with pytest.raises(ImportOvergeslagen, match="robots.txt"):
        legilux.haal_stand("x", next(s for s in stand.values() if "/adm/" in s.uri))
    monkeypatch.setattr(legilux, "MAX_XML", 10)
    with pytest.raises(ImportOvergeslagen, match="verzamelbundel"):
        legilux.haal_stand("x", stand["loi/2000/01/01/n1"])


def test_bereik_met_tussennummers():
    import xml.etree.ElementTree as ET

    art = ET.fromstring(f'<article xmlns="{legilux.NS[1:-1]}"><num>Art. 181. à Art. 192-2.</num></article>')
    assert legilux._nummers(art) == ["181 à 192-2"]

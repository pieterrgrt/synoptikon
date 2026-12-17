"""HUDOC (EHRM): lijst en tekst lezen, citeren en importeren."""
from pathlib import Path

import httpx

from synoptikon.db import session
from synoptikon.importers import hudoc
from synoptikon.models import Uitspraak
from synoptikon.services import gerechten

FIX = Path(__file__).parent / "fixtures"
LIJST = FIX / "hudoc_lijst.json"
TEKST = FIX / "hudoc_001-252214.html"


def test_gerecht_uit_ecli_ehrm():
    assert gerechten.uit_ecli("ECLI:CE:ECHR:2026:0825JUD000217024") == "RVE-EHRM"


def test_lees_lijst():
    totaal, items = hudoc.lees(LIJST.read_bytes())
    assert totaal == 1115
    assert [i.itemid for i in items] == ["001-252214", "001-251808"]
    assert items[0].ecli == "ECLI:CE:ECHR:2026:0825JUD000217024"
    assert items[0].datum.isoformat() == "2026-08-25"
    assert items[0].appno == "2170/24"
    assert items[1].docname == "CASE OF ALEKSIEVA AND OTHERS v. BULGARIA"
    assert items[0].samenvatting and "Article 10" in items[0].samenvatting


def test_tekst_zonder_css_en_met_alineas():
    t = hudoc.tekst(TEKST.read_bytes())
    assert ".s800EAC49" not in t and "font-size" not in t and "{" not in t
    assert "<" not in t
    alineas = t.split("\n\n")
    assert len(alineas) >= 20
    assert alineas[0] == "GRAND CHAMBER"
    assert "CASE OF KAVALA v. TÜRKİYE (No. 2)" in alineas
    assert any("JUDGMENT" in a for a in alineas)
    assert any("Art 35" in a for a in alineas)


def test_citatie():
    _, items = hudoc.lees(LIJST.read_bytes())
    assert hudoc.citatie(items[0]) == (
        "Kavala v. Türkiye (No. 2), EHRM 25 augustus 2026, nr. 2170/24, "
        "ECLI:CE:ECHR:2026:0825JUD000217024")
    assert hudoc.citatie(items[1]) == (
        "Aleksieva and Others v. Bulgaria, EHRM 25 augustus 2026, nr. 30915/23, "
        "ECLI:CE:ECHR:2026:0825JUD003091523")
    items[0].appno = "2170/24 1234/25"
    assert "nr. 2170/24 e.a.," in hudoc.citatie(items[0])


def _transport():
    def h(req: httpx.Request):
        if req.url.path.endswith("/query/results"):
            return httpx.Response(200, content=LIJST.read_bytes())
        return httpx.Response(200, content=TEKST.read_bytes())
    return httpx.MockTransport(h)


def test_import_en_netwerk():
    with session() as s:
        gerechten.zorg(s)
        with httpx.Client(transport=_transport()) as c:
            r = hudoc.importeer(s, limiet=1, c=c, melding=lambda m: None)
        assert (r.totaal_bron, r.bekeken, r.nieuw, r.overgeslagen, r.fouten) == (1115, 1, 1, 0, 0)
        u = s.query(Uitspraak).filter_by(bron_id="ECLI:CE:ECHR:2026:0825JUD000217024").one()
        assert u.stelsel_code == "RVE" and u.gerecht_code == "RVE-EHRM"
        assert u.taal == "en" and u.zaaknummer == "2170/24"
        assert u.titel == "CASE OF KAVALA v. TÜRKİYE (No. 2)"
        assert u.datum.isoformat() == "2026-08-25"
        assert u.samenvatting and "Article 10" in u.samenvatting
        assert u.tekst and "GRAND CHAMBER" in u.tekst and ".s800EAC49" not in u.tekst
        assert u.bron_url == "https://hudoc.echr.coe.int/eng?i=001-252214"
        assert u.citatie.startswith("Kavala v. Türkiye (No. 2), EHRM 25 augustus 2026")
        # Tweede keer: al aanwezig.
        with httpx.Client(transport=_transport()) as c:
            r2 = hudoc.importeer(s, limiet=1, c=c, melding=lambda m: None)
        assert r2.overgeslagen == 1 and r2.nieuw == 0

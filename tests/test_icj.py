"""ICJ: lijst van zaken en arresten lezen en importeren (zonder pdf's)."""
from datetime import date
from pathlib import Path

import httpx
from sqlalchemy import select

from synoptikon.db import session
from synoptikon.importers import icj
from synoptikon.models import Gerecht, Uitspraak

FIX = Path(__file__).parent / "fixtures"
LIJST = FIX / "icj_lijst.html"
ARRESTEN = FIX / "icj_178_judgments.html"


def test_lees_lijst():
    zaken = icj.lees_lijst(LIJST.read_bytes())
    per_nummer = {z.nummer: z.naam for z in zaken}
    assert per_nummer["178"] == ("Application of the Convention on the Prevention and Punishment of the Crime of "
                                 "Genocide (The Gambia v. Myanmar: 11 States intervening)")
    assert per_nummer["199"] == "Kohler and Paris (France v. Islamic Republic of Iran)"
    assert len(zaken) == len(per_nummer)


def test_lees_arresten():
    arresten = icj.lees_arresten(ARRESTEN.read_bytes())
    assert len(arresten) == 1
    a = arresten[0]
    assert a.datum == date(2022, 7, 22)
    assert a.deel == "01"
    assert a.url == ("https://www.icj-cij.org/sites/default/files/case-related/178/"
                     "178-20220722-jud-01-00-en.pdf")
    assert a.bron_id == "ICJ-178-20220722-01"
    assert not any("jud-01-01" in x.url or "-fr.pdf" in x.url or "-bi.pdf" in x.url for x in arresten)


def test_citatie():
    assert icj.citatie("Genocide (The Gambia v. Myanmar)", date(2022, 7, 22)) == (
        "Genocide (The Gambia v. Myanmar), IGH 22 juli 2022")


def _transport():
    leeg = b"<html><body><div class='cases-documents'></div></body></html>"

    def h(req: httpx.Request):
        if req.url.path.endswith("/list-of-all-cases"):
            return httpx.Response(200, content=LIJST.read_bytes())
        if req.url.path.endswith("/case/178/judgments"):
            return httpx.Response(200, content=ARRESTEN.read_bytes())
        if req.url.path.endswith("/judgments"):
            return httpx.Response(200, content=leeg)
        return httpx.Response(404)
    return httpx.MockTransport(h)


def test_import_en_netwerk():
    with session() as s:
        with httpx.Client(transport=_transport()) as c:
            r = icj.importeer(s, c=c, melding=lambda m: None)
        assert (r.bekeken, r.nieuw, r.fouten) == (1, 1, 0)
        u = s.scalar(select(Uitspraak).where(Uitspraak.bron_id == "ICJ-178-20220722-01"))
        assert u is not None
        assert u.stelsel_code == "UN" and u.gerecht_code == "UN-IGH"
        assert s.get(Gerecht, "UN-IGH").naam == "Internationaal Gerechtshof"
        assert u.zaaknummer == "178" and u.datum == date(2022, 7, 22)
        assert u.taal == "en" and u.tekst is None and u.samenvatting is None
        assert u.titel == ("Application of the Convention on the Prevention and Punishment of the Crime of "
                          "Genocide (The Gambia v. Myanmar: 11 States intervening)")
        assert u.citatie == f"{u.titel}, IGH 22 juli 2022"
        assert u.bron_url.endswith("178-20220722-jud-01-00-en.pdf")
        # Tweede keer: al aanwezig.
        with httpx.Client(transport=_transport()) as c:
            r2 = icj.importeer(s, c=c, melding=lambda m: None)
        assert r2.overgeslagen == 1 and r2.nieuw == 0
        assert s.query(Uitspraak).filter_by(bron_id="ICJ-178-20220722-01").count() == 1

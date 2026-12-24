"""Find Case Law (VK): Atom-feed en Akoma Ntoso-XML lezen, importeren en de vergunninggrens."""
from datetime import date
from pathlib import Path

import httpx
import pytest
from sqlalchemy import delete, select

from synoptikon import cli
from synoptikon import db as database
from synoptikon.importers import bijwerken, find_case_law
from synoptikon.models import Gerecht, Uitspraak, Verwijzing
from synoptikon.services import gegevensbronnen

FIX = Path(__file__).parent / "fixtures"
FEED_UKSC = FIX / "find_case_law_feed_uksc.xml"
FEED_EWCA = FIX / "find_case_law_feed_ewca.xml"
XML_UKSC = FIX / "find_case_law_uksc_2020_1.xml"
XML_EWCA = FIX / "find_case_law_ewca_2026_1673.xml"
BRON_IDS = ("[2020] UKSC 1", "[2026] EWCA Civ 1673")


def _ruim_op():
    with database.session() as s:
        ids = list(s.scalars(select(Uitspraak.id).where(Uitspraak.bron_id.in_(BRON_IDS))))
        if ids:
            s.execute(delete(Verwijzing).where(Verwijzing.van_id.in_(ids)))
            s.execute(delete(Uitspraak).where(Uitspraak.id.in_(ids)))
            s.commit()


@pytest.fixture
def opgeruimd():
    _ruim_op()  # test_uitspraken laat "[2020] UKSC 1" achter
    yield
    _ruim_op()


def _feed_transport(verzoeken: list | None = None):
    def h(req: httpx.Request):
        if verzoeken is not None:
            verzoeken.append(req)
        if req.url.path == "/atom.xml":
            court = req.url.params.get("court")
            if court == "uksc":
                return httpx.Response(200, content=FEED_UKSC.read_bytes())
            if court == "ewca/civ":
                return httpx.Response(200, content=FEED_EWCA.read_bytes())
            return httpx.Response(404)
        if req.url.path == "/uksc/2020/1/data.xml":
            return httpx.Response(200, content=XML_UKSC.read_bytes())
        if req.url.path == "/ewca/civ/2026/1673/data.xml":
            return httpx.Response(200, content=XML_EWCA.read_bytes())
        return httpx.Response(404)
    return httpx.MockTransport(h)


def test_lees_feed():
    uk = find_case_law.lees_feed(FEED_UKSC.read_bytes(), "uksc")
    assert len(uk) == 1
    assert uk[0].bron_id == "[2020] UKSC 1"
    assert uk[0].titel == "FMX Food Merchants Import Export Co Ltd v Commissioners for Her Majesty’s Revenue and Customs"
    assert uk[0].datum == date(2020, 1, 29)
    assert uk[0].gerecht_code == "EN-UKSC"
    assert uk[0].bron_url == "https://caselaw.nationalarchives.gov.uk/uksc/2020/1"
    assert uk[0].xml_url == "https://caselaw.nationalarchives.gov.uk/uksc/2020/1/data.xml"
    ew = find_case_law.lees_feed(FEED_EWCA.read_bytes(), "ewca/civ")
    assert ew[0].bron_id == "[2026] EWCA Civ 1673" and ew[0].gerecht_code == "EN-EWCA"


def test_lees_uksc_xml():
    g = find_case_law.lees(XML_UKSC.read_bytes(), hof="uksc")
    assert g is not None and g.bron_id == "[2020] UKSC 1"
    assert g.titel == "FMX Food Merchants Import Export Co Ltd v Commissioners for Her Majesty’s Revenue and Customs"
    assert find_case_law.citatie(g) == (
        "FMX Food Merchants Import Export Co Ltd v Commissioners for Her Majesty’s Revenue and Customs [2020] UKSC 1")
    assert g.gerecht_code == "EN-UKSC" and g.datum == date(2020, 1, 29)
    assert g.bron_url == "https://caselaw.nationalarchives.gov.uk/uksc/2020/1"
    assert g.tekst and g.tekst.startswith("[1] The main issue in this appeal")
    assert g.tekst.count("[1] ") == 1
    assert all(f"[{i}] " in g.tekst for i in range(1, 70))
    assert len(g.tekst.split("\n\n")) == 69  # twee decisions samen, zonder ingebedde geciteerde alinea's
    assert "Article 221" in g.tekst and "[5] Returning to article 221" in g.tekst


def test_lees_ewca_xml():
    g = find_case_law.lees(XML_EWCA.read_bytes(), hof="ewca/civ")
    assert g is not None and g.bron_id == "[2026] EWCA Civ 1673"
    assert g.gerecht_code == "EN-EWCA" and g.datum == date(2026, 12, 21)
    assert g.tekst and g.tekst.startswith("[1] On 31 July 2026 we handed down our judgments")
    assert len(g.tekst.split("\n\n")) == 20 and "[20] " in g.tekst


def test_importeer_met_vergunning(monkeypatch, opgeruimd):
    """Simuleert dat de vergunning er is: feed en XML worden ingelezen en gekoppeld."""
    monkeypatch.setattr(find_case_law.gegevensbronnen, "mag_importeren", lambda url, commercieel=False: True)
    with database.session() as s:
        with httpx.Client(transport=_feed_transport()) as c:
            r = find_case_law.importeer(s, hof="uksc", c=c, melding=lambda m: None)
        assert (r.bekeken, r.nieuw, r.overgeslagen, r.fouten) == (1, 1, 0, 0)
        u = s.scalar(select(Uitspraak).where(Uitspraak.bron_id == "[2020] UKSC 1"))
        assert u is not None
        assert u.stelsel_code == "EN" and u.gerecht_code == "EN-UKSC"
        assert s.get(Gerecht, "EN-UKSC") is not None
        assert u.titel == "FMX Food Merchants Import Export Co Ltd v Commissioners for Her Majesty’s Revenue and Customs"
        assert u.citatie == f"{u.titel} [2020] UKSC 1"
        assert u.datum == date(2020, 1, 29) and u.taal == "en"
        assert u.bron_url == "https://caselaw.nationalarchives.gov.uk/uksc/2020/1"
        assert u.tekst and u.tekst.startswith("[1] ") and "[69] " in u.tekst
        vw = list(s.scalars(select(Verwijzing).where(Verwijzing.van_id == u.id)))
        uitspraken = {v.naar_citatie for v in vw if v.soort == "uitspraak"}
        assert {"[2012] UKSC 19", "[2008] UKHL 2", "[2016] EWCA Civ 1015"} <= uitspraken
        assert "[2020] UKSC 1" not in uitspraken  # eigen citatie telt niet
        assert any(v.soort == "wet" and v.naar_stelsel == "EN" and v.naar_nummer == "221" for v in vw)

        with httpx.Client(transport=_feed_transport()) as c:
            r = find_case_law.importeer(s, hof="ewca/civ", c=c, melding=lambda m: None)
        assert (r.bekeken, r.nieuw, r.overgeslagen, r.fouten) == (1, 1, 0, 0)
        u = s.scalar(select(Uitspraak).where(Uitspraak.bron_id == "[2026] EWCA Civ 1673"))
        assert u is not None and u.gerecht_code == "EN-EWCA" and s.get(Gerecht, "EN-EWCA") is not None
        assert u.titel == "Next Generation Holdings Limited & Anor v Alec Finch & Anor"
        assert u.citatie == "Next Generation Holdings Limited & Anor v Alec Finch & Anor [2026] EWCA Civ 1673"
        assert u.datum == date(2026, 12, 21) and u.taal == "en"
        assert u.bron_url == "https://caselaw.nationalarchives.gov.uk/ewca/civ/2026/1673"
        assert u.tekst and len(u.tekst.split("\n\n")) == 20
        vw = list(s.scalars(select(Verwijzing).where(Verwijzing.van_id == u.id)))
        uitspraken = {v.naar_citatie for v in vw if v.soort == "uitspraak"}
        assert uitspraken == {"[2026] EWCA Civ 1015", "[2014] UKSC 58", "[2013] UKSC 8", "[1996] AC 421"}
        assert "[2026] EWCA Civ 1673" not in uitspraken

        # Tweede keer: al aanwezig, dus niets nieuws en geen XML-verzoek.
        verzoeken: list[httpx.Request] = []
        with httpx.Client(transport=_feed_transport(verzoeken)) as c:
            r = find_case_law.importeer(s, hof="uksc", c=c, melding=lambda m: None)
        assert (r.bekeken, r.nieuw, r.overgeslagen, r.fouten) == (1, 0, 1, 0)
        assert all(not str(v.url).endswith("/data.xml") for v in verzoeken)


def test_zonder_vergunning_geen_verzoek():
    assert not gegevensbronnen.mag_importeren(find_case_law.FEED)
    verzoeken: list[httpx.Request] = []
    boodschappen: list[str] = []

    def h(req: httpx.Request):
        verzoeken.append(req)
        return httpx.Response(500)

    with database.session() as s, httpx.Client(transport=httpx.MockTransport(h)) as c:
        r = find_case_law.importeer(s, hof="uksc", c=c, melding=boodschappen.append)
    assert verzoeken == []
    assert (r.bekeken, r.nieuw, r.overgeslagen, r.fouten) == (0, 0, 0, 0)
    assert boodschappen == [find_case_law.GEEN_VERGUNNING]

    with httpx.Client(transport=httpx.MockTransport(h)) as c:
        with pytest.raises(RuntimeError, match="Find Case Law: vergunning"):
            list(find_case_law.lijst(c, "uksc"))
        with pytest.raises(RuntimeError, match="Find Case Law: vergunning"):
            find_case_law.haal_xml(c, "https://caselaw.nationalarchives.gov.uk/uksc/2020/1/data.xml")
    assert verzoeken == []


def test_cli_uitspraken_find_case_law_zonder_vergunning(capsys):
    rc = cli.main(["uitspraken", "--bron", "find-case-law", "--hof", "uksc", "--limiet", "3"])
    uit = capsys.readouterr().out
    assert rc == 0 and find_case_law.GEEN_VERGUNNING in uit and "0 bekeken" in uit


def test_nachtronde_slaat_stil_over_zonder_vergunning(monkeypatch):
    assert "find-case-law" in bijwerken.BRONNEN and "find-case-law" in bijwerken.BRON_TAKEN

    def geen_client():
        raise AssertionError("zonder vergunning geen netwerk")

    monkeypatch.setattr(find_case_law.http, "client", geen_client)
    r = bijwerken.Ronde(database.session_factory(), bronnen=["find-case-law"], melder=lambda t: None)
    assert list(bijwerken.BRON_TAKEN["find-case-law"](r)) == []
    assert r.tellingen == []

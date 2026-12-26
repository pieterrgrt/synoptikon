"""EN, SC en GB-NIR: dekkingsmeting tegen de Atom-feeds van legislation.gov.uk."""
import json
from pathlib import Path

import pytest

from synoptikon.db import session
from synoptikon.importers import afbakening, legislation_uk
from synoptikon.importers.afbakening import Selectie
from synoptikon.importers import legislation_uk_register as uk_register
from synoptikon.services import dekking

FIX = Path(__file__).parent / "fixtures"


def _lezer(paren: dict[str, Path]):
    def haal(url: str) -> str:
        return paren[url].read_text()
    return haal


def test_ukpga_feed_pagineert():
    paren = {
        "https://www.legislation.gov.uk/ukpga/data.feed?results-count=100": FIX / "legislation_uk_ukpga_p1.feed",
        "https://www.legislation.gov.uk/ukpga/data.feed?page=2": FIX / "legislation_uk_ukpga_p2.feed",
    }
    ids = uk_register.geldende_wetten("EN", _lezer(paren))
    assert ids == {"ukpga/2026/31", "ukpga/2026/30", "ukpga/2026/29", "ukpga/2026/28"}


def test_asp_feed():
    ids = uk_register.geldende_wetten("SC", _lezer({
        "https://www.legislation.gov.uk/asp/data.feed?results-count=100": FIX / "legislation_uk_asp.feed",
    }))
    assert ids == {"asp/2026/19", "asp/2026/18"}


def test_nia_en_nisi_feeds():
    ids = uk_register.geldende_wetten("GB-NIR", _lezer({
        "https://www.legislation.gov.uk/nia/data.feed?results-count=100": FIX / "legislation_uk_nia.feed",
        "https://www.legislation.gov.uk/nisi/data.feed?results-count=100": FIX / "legislation_uk_nisi.feed",
    }))
    assert ids == {"nia/2026/11", "nia/2026/10", "nisi/1989/2405", "nisi/1996/1919"}


def test_crawl_delay_van_legislation_gov_uk():
    from synoptikon.importers import http

    assert http.HOST_TUSSENTIJD["www.legislation.gov.uk"] == 5.0


def test_dekking_en_tegen_register(monkeypatch):
    monkeypatch.setattr(uk_register, "afgebakend", lambda: Selectie({"ukpga/1979/54", "ukpga/2015/15"}))
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"ukpga/1979/54"})
    with session() as s:
        r = dekking.meet(s, "EN")
        assert r.methode == "beste_bron"
        assert "ukpga" in r.bron and "extent" in r.bron
        assert (r.totaal, r.aanwezig) == (2, 1)
        assert json.loads(r.ontbrekend) == ["ukpga/2015/15"]
        s.rollback()


def test_dekking_sc_tegen_register(monkeypatch):
    monkeypatch.setattr(uk_register, "geldende_wetten", lambda st: {"asp/2000/4", "asp/2006/2"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"asp/2006/2"})
    with session() as s:
        r = dekking.meet(s, "SC")
        assert r.methode == "beste_bron"
        assert "asp" in r.bron and "extent" in r.bron
        assert (r.totaal, r.aanwezig) == (2, 1)
        assert json.loads(r.ontbrekend) == ["asp/2000/4"]
        s.rollback()


def test_dekking_gb_nir_tegen_register(monkeypatch):
    monkeypatch.setattr(uk_register, "geldende_wetten", lambda st: {"nia/2016/18", "nisi/1989/2405"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"nisi/1989/2405"})
    with session() as s:
        r = dekking.meet(s, "GB-NIR")
        assert r.methode == "beste_bron"
        assert "nia" in r.bron and "nisi" in r.bron and "extent" in r.bron
        assert (r.totaal, r.aanwezig) == (2, 1)
        assert json.loads(r.ontbrekend) == ["nia/2016/18"]
        s.rollback()


def test_en_afgebakend_alleen_pdf_en_titels():
    def item(nr, titel, xml=True):
        soort = 'rel="alternate" type="application/xml"' if xml else 'rel="http://purl.org/dc/terms/tableOfContents" type="application/xml"'
        return (f"<entry><id>http://www.legislation.gov.uk/id/ukpga/{nr}</id><title>{titel}</title>"
                f'<link {soort} href="http://www.legislation.gov.uk/ukpga/{nr}/data.xml"/></entry>')

    feed = ('<feed xmlns="http://www.w3.org/2005/Atom">' + item("1979/54", "Sale of Goods Act 1979")
            + item("1800/1", "Old Act 1800", xml=False) + item("2000/2", "Finance (Amendment) Act 2000") + "</feed>")
    sel = uk_register.afgebakend(lambda url: feed)
    assert sel.binnen == {"ukpga/1979/54"}
    assert sel.redenen == {"geen XML-tekst (alleen pdf)": 1, "intrekken en wijzigen zonder eigen inhoud": 1}


@pytest.mark.parametrize("titel, reden", [
    ("Rent Act 1977 (repealed 1.1.1990)", "volgens de titel ingetrokken"),
    ("Appropriation Act 2020", "begroting en jaarlijks"),
    ("Statute Law (Repeals) Act 2013", "intrekken en wijzigen zonder eigen inhoud"),
    ("Education (Scotland) Act 1980", "alleen Schotland, Ierland of overzee"),
    ("Sale of Goods Act 1979", None),
    ("Consumer Rights Act 2015", None),
])
def test_en_titelregels(titel, reden):
    assert afbakening.buiten("EN", titel, None) == reden


def test_clml_parts_in_een_group():
    xml = ('<Legislation xmlns="http://www.legislation.gov.uk/namespaces/legislation"><Primary><Body><Group><Title>G</Title><Part>'
           "<Title>P</Title><P1group><Title>Kop.</Title><P1><Pnumber>1</Pnumber><P1para><Text>Tekst.</Text></P1para></P1>"
           "</P1group></Part></Group></Body></Primary></Legislation>").encode()
    g = legislation_uk.parse(xml, "ukpga/2020/17")
    assert [(a.nummer, a.pad) for a in g.artikelen] == [("1", "G › P")]


def _feed(*items):
    entries = "".join(
        f'<entry><id>http://www.legislation.gov.uk/id/{i}</id><title>{t}</title>'
        + ('<link rel="alternate" type="application/xml" href="x"/>' if xml else "") + "</entry>" for i, t, xml in items)
    return f'<feed xmlns="http://www.w3.org/2005/Atom">{entries}</feed>'


def test_aan_te_vullen_zonder_ingetrokken_en_zonder_pdf():
    """De nieuwste eerst; `(Repeal)` in een titel is geen intrekking van die wet zelf (#467)."""
    feeds = {
        "nia": _feed(("nia/2011/3", "Allowances (Repeal) Act 2011", True), ("nia/2016/9", "Budget Act 2016 (repealed)", True)),
        "nisi": _feed(("nisi/1986/1034", "Insider Dealing Order 1986", False), ("nisi/2005/3423", "Legal Aid Order 2005 (REVOKED)", True),
                      ("nisi/2006/611", "Rates Order 2006", True), ("nisi/2006/1916", "Water Order 2006", True)),
    }
    ids = uk_register.aan_te_vullen("GB-NIR", lambda url: feeds[url.split("/")[3]])
    assert ids == ["nia/2011/3", "nisi/2006/1916", "nisi/2006/611"]


_ORDER = """<Legislation xmlns="http://www.legislation.gov.uk/namespaces/legislation">
<ukm:Metadata xmlns:ukm="http://www.legislation.gov.uk/namespaces/metadata"><ukm:DocumentStatus Value="final"/><ukm:Made Date="1998-11-17"/></ukm:Metadata>
<Secondary><SecondaryPrelims><Title>The Example (Northern Ireland) Order 1998</Title></SecondaryPrelims><Body>
<P1group><Title>Interpretation</Title><P1><Pnumber>2</Pnumber><P1para>
<P2><Pnumber>1</Pnumber><P2para><Text>In this Order—</Text><UnorderedList Decoration="none" Class="Definition">
<ListItem><Para><Text>“board” means—</Text><OrderedList Type="alpha" Decoration="parens"><ListItem><Para><Text>one; or</Text></Para></ListItem>
<ListItem NumberOverride="aa"><Para><Text>two;</Text></Para></ListItem></OrderedList></Para></ListItem></UnorderedList></P2para></P2>
<P2><Pnumber>2</Pnumber><P2para><Text>Where—</Text><P3><Pnumber>a</Pnumber><P3para><Text>first, or</Text></P3para></P3>
<P3><Pnumber>b</Pnumber><P3para><Text>second,</Text></P3para></P3><Text>the board shall insert—</Text>
<BlockAmendment Format="double"><P1group><Title>New</Title><P1><Pnumber>5A</Pnumber><P1para><P2><Pnumber>1</Pnumber><P2para><Text>Text of 5A.</Text></P2para></P2></P1para></P1></P1group></BlockAmendment><AppendText>.</AppendText></P2para></P2>
</P1para></P1></P1group></Body></Secondary></Legislation>"""


def test_clml_definities_slottekst_en_invoeging_in_volgorde_van_de_bron():
    g = legislation_uk.parse(_ORDER.encode(), "nisi/1998/1")
    assert (g.titel, g.versie) == ("The Example (Northern Ireland) Order 1998", "oorspronkelijke tekst (1998-11-17)")
    [artikel] = g.artikelen
    assert [r.strip() for r in artikel.tekst.split("\n\n")] == [
        "(1) In this Order—", "“board” means—", "(a) one; or", "(aa) two;",
        "(2) Where—", "(a) first, or", "(b) second,", "the board shall insert—", "“New", "5A (1) Text of 5A.”."]


def test_clml_lid_met_alleen_ingevoegde_tekst_houdt_zijn_nummer():
    """Het nummer van het lid staat vóór het aanhalingsteken, niet erin."""
    kaal = _ORDER.replace("<Text>Where—</Text>", "").replace("<Text>the board shall insert—</Text>", "")
    kaal = kaal[:kaal.index("<P3>")] + kaal[kaal.index("<BlockAmendment"):]
    [artikel] = legislation_uk.parse(kaal.encode(), "nisi/1998/1").artikelen
    assert [r.strip() for r in artikel.tekst.split("\n\n")][4:] == ["(2)", "“New", "5A (1) Text of 5A.”."]


def test_peil_noemt_een_oorspronkelijke_tekst_geen_geldende():
    from synoptikon.models import Wettekst
    from synoptikon.services.wetboek import peil

    tekst = peil(Wettekst(stelsel_code="GB-NIR", wet_id="nisi/1998/1", titel="x", versie="oorspronkelijke tekst (1998-11-17)", bron_url="https://www.legislation.gov.uk/x"))
    assert "latere wijzigingen ontbreken" in tekst and "17-11-1998" in tekst and "geldend sinds" not in tekst


def test_tekst_die_nog_gemaakt_wordt_is_een_netwerkfout(monkeypatch):
    import httpx
    import pytest

    antwoorden = [httpx.Response(202), httpx.Response(200, content=_ORDER.encode())]
    vast = httpx.MockTransport(lambda req: antwoorden.pop(0) if antwoorden else httpx.Response(202))
    monkeypatch.setattr(legislation_uk, "client", lambda **kw: httpx.Client(transport=vast))
    monkeypatch.setattr(legislation_uk.time, "sleep", lambda s: None)
    assert legislation_uk.haal_op("nisi/1998/1").artikelen
    with pytest.raises(httpx.TransportError):
        legislation_uk.haal_op("nisi/1998/1")

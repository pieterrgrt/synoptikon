"""US-TX, US-SC, US-IN, US-CT, US-CO, US-MN, US-SD, US-VT, US-UT, US-ND, US-IA, US-WY, US-VA, US-WV, US-MO, US-MD, US-WA, US-HI, US-KS, US-KY, US-ME, US-MT en US-DC: één importer voor tweeëntwintig staten en D.C. (#280), fixtures en inventaris."""
import io
import zipfile
from datetime import date
from pathlib import Path

import httpx
import pytest
from sqlalchemy import delete

from synoptikon import db as database
from synoptikon.importers import Artikel, bronnen_wereld, register, store, us_staten
from synoptikon.importers.http import HOST_TUSSENTIJD
from synoptikon.importers.register_us_staten import WACHT
from synoptikon.models import Leerlijst, Wettekst
from synoptikon.services import gegevensbronnen, wetboek
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"
STATEN = ("US-TX", "US-SC", "US-IN", "US-CT", "US-CO", "US-MN", "US-SD", "US-VT", "US-UT", "US-ND", "US-IA", "US-WY", "US-MO", "US-DC", "US-VA", "US-WV", "US-MD", "US-WA", "US-HI", "US-KS", "US-KY", "US-ME", "US-MT")


def _lees(naam: str) -> bytes:
    return (FIX / f"{naam}_kort.html").read_bytes()


def _per(g) -> dict[str, Artikel]:
    return {a.nummer: a for a in g.artikelen}


def _op(monkeypatch, vandaag: date) -> None:
    class Dag(date):
        @classmethod
        def today(cls):
            return vandaag

    monkeypatch.setattr(us_staten, "date", Dag)


def test_texas_section_opschrift_en_subchapter():
    g = us_staten.parse(_lees("us_tx_bc2"), "TX:BC.2")
    assert g.bron_url == "https://tcss.legis.texas.gov/resources/BC/htm/BC.2.htm"
    assert [a.nummer for a in g.artikelen] == ["2.101", "2.201"]
    a = _per(g)["2.201"]
    assert a.opschrift == "FORMAL REQUIREMENTS; STATUTE OF FRAUDS"
    assert a.pad == "Subchapter B. Form, Formation and Readjustment of Contract"
    assert a.tekst.startswith("(a) Except as otherwise provided") and "\n\n(b) " in a.tekst
    assert "Acts 1967" not in a.tekst  # vindplaatsen vallen weg


def test_texas_modelformulier_en_twee_wetten():
    pagina = """<p class="center" style="font-weight:bold;">BUSINESS AND COMMERCE CODE</p>
<p class="left"><a style="font-weight:bold;">Sec. 17.42.  WAIVERS.</a>  (c) in substantially the following form:</p>
<p class="center">"I waive my rights."</p><p class="left">(d) The waiver may be modified.</p>
<p class="left">Added by Acts 1973, 63rd Leg., p. 322, ch. 143.</p>
<p class="center">Text of section as amended by Acts 1995, 74th Leg., ch. 138, Sec. 7.</p>
<p class="left"><a style="font-weight:bold;">Sec. 17.56.  VENUE.</a>  Eerste versie.</p><p class="left">Amended by Acts 1995.</p>
<p class="center">Text of section as amended by Acts 1995, 74th Leg., ch. 414, Sec. 9.</p>
<p class="left"><a style="font-weight:bold;">Sec. 17.56.  VENUE.</a>  Tweede versie:</p>
<p class="center">Text of subsection as added by Acts 2025, Ch. 21</p><p class="left">(c) Lid.</p>""".encode()
    a, b = us_staten.parse(pagina, "TX:BC.17").artikelen
    assert a.tekst.split("\n\n") == ["(c) in substantially the following form:", '"I waive my rights."', "(d) The waiver may be modified."]
    assert b.tekst.split("\n\n") == [
        "[Text of section as amended by Acts 1995, 74th Leg., ch. 138, Sec. 7]", "Eerste versie.",
        "[Text of section as amended by Acts 1995, 74th Leg., ch. 414, Sec. 9]", "Tweede versie:",
        "[Text of subsection as added by Acts 2025, Ch. 21]", "(c) Lid."]


def test_south_carolina_zonder_geschiedenis():
    g = us_staten.parse(_lees("us_sc_36_2"), "SC:36.2")
    assert g.bron_url == "https://www.scstatehouse.gov/code/t36c002.php"
    assert [a.nummer for a in g.artikelen] == ["36-2-101", "36-2-102"]
    a = g.artikelen[0]
    assert (a.opschrift, a.pad) == ("Short title", "Part 1. Short Title, General Construction and Subject Matter")
    assert a.tekst == "This Chapter shall be known and may be cited as Uniform Commercial Code—Sales."


def test_south_carolina_toelichting_valt_weg():
    pagina = _lees("us_sc_36_2").replace(
        b"</body>", b"SOUTH CAROLINA REPORTERS' COMMENTS<br /><br />Een toelichting van de redactie.<br /><br /></body>")
    assert "redactie" not in us_staten.parse(pagina, "SC:36.2").artikelen[-1].tekst


@pytest.mark.parametrize("vandaag, tekst", [
    (date(2025, 12, 31), "means the office (in or out"), (date(2026, 1, 1), "has the meaning set forth")])
def test_indiana_neemt_de_versie_die_nu_geldt(monkeypatch, vandaag, tekst):
    _op(monkeypatch, vandaag)
    g = us_staten.parse(_lees("us_in_23_1"), "IN:23-1")
    assert [a.nummer for a in g.artikelen] == ["23-1-20-18", "23-1-20-19"]
    a = g.artikelen[1]
    assert (a.opschrift, a.pad) == ('"Principal office"', "Chapter 20. General Definitions")
    assert a.tekst.startswith('"Principal office"') and tekst in a.tekst
    assert "P.L." not in a.tekst and "Note:" not in a.tekst


def test_connecticut_supplement_vervangt_de_herziening():
    hoofd, aanvulling = _lees("us_ct_735a"), _lees("us_ct_735a_supplement")
    oud = _per(us_staten.parse(hoofd, "CT:chap_735a"))
    g = us_staten.parse(hoofd, "CT:chap_735a", supplement=aanvulling)
    nieuw = _per(g)
    assert list(nieuw) == list(oud) == ["42-110j", "42-110k"]
    assert nieuw["42-110j"].tekst != oud["42-110j"].tekst and nieuw["42-110k"].tekst == oud["42-110k"].tekst
    assert aanvulling in g.ruw
    assert not any(ruis in a.tekst for a in g.artikelen for ruis in ("P.A. ", "History:", "Return to"))


def test_connecticut_nieuwe_section_op_volgorde():
    uit = us_staten.met_supplement([Artikel("42-9", "a", None, "I"), Artikel("42-110", "c", None, "II")],
                                   [Artikel("42-9a", "b")])
    assert [(a.nummer, a.pad) for a in uit] == [("42-9", "I"), ("42-9a", "I"), ("42-110", "II")]


def test_colorado_kop_over_twee_regels():
    g = us_staten.parse(_lees("us_co_4_2"), "CO:4-2")
    assert [a.nummer for a in g.artikelen] == ["4-2-101", "4-2-102", "4-2-201"]
    a = _per(g)["4-2-201"]
    assert a.opschrift == "Formal requirements - statute of frauds"
    assert a.pad == "Part 2. Form, Formation, and Readjustment of Contract"
    assert "Source:" not in a.tekst and "L. 65" not in a.tekst


_CO_VERSIES = """<p><strong>6-1-105. Practices. </strong>(1) A person:</p><p>(a) Lies;</p>
<p>(b) [Editor's note: Subsection (1)(b) is effective January 1, 2027.] Violates part 17:</p><p>(I) Onderdeel;</p>
<p>(2) [Editor's note: This version of subsection (2) is effective until January 1, 2027.] Oud lid.</p>
<p>(2) [Editor's note: This version of subsection (2) is effective January 1, 2027.]</p><p>(a) Nieuw lid.</p>
<p>(3) [Editor's note: For the applicability of this subsection (3), see part 17.] Slot.</p>
<p><strong>6-1-1701. Oud. </strong></p><p><strong>[Editor's note: This version of this section is effective until January 1, 2027.]</strong> Oud.</p>
<p><strong>6-1-1701. Nieuw. </strong></p><p><strong>[Editor's note: This version of this section is effective January 1, 2027.]</strong> Nieuw.</p>
<p><strong>6-1-1709. Later. [Editor's note: This section is effective January 1, 2027.] </strong>Later.</p>""".encode()


_SLOT = "(3) [Editor's note: For the applicability of this subsection (3), see part 17.] Slot."


def test_colorado_neemt_de_versie_die_nu_geldt(monkeypatch):
    _op(monkeypatch, date(2026, 12, 31))
    oud = _per(us_staten.parse(_CO_VERSIES, "CO:6-1"))
    assert oud["6-1-105"].tekst.split("\n\n") == ["(1) A person:", "(a) Lies;", "(2) Oud lid.", _SLOT]
    assert list(oud) == ["6-1-105", "6-1-1701"] and (oud["6-1-1701"].opschrift, oud["6-1-1701"].tekst) == ("Oud", "Oud.")
    _op(monkeypatch, date(2027, 1, 1))
    nieuw = _per(us_staten.parse(_CO_VERSIES, "CO:6-1"))
    assert nieuw["6-1-105"].tekst.split("\n\n") == [
        "(1) A person:", "(a) Lies;", "(b) Violates part 17:", "(I) Onderdeel;", "(2)", "(a) Nieuw lid.", _SLOT]
    assert [(a.opschrift, a.tekst) for a in list(nieuw.values())[1:]] == [("Nieuw", "Nieuw."), ("Later", "Later.")]


def test_colorado_nieuwe_aanhef_laat_de_onderdelen_staan(monkeypatch):
    _op(monkeypatch, date(2026, 12, 31))
    noot = "[Editor's note: This version of the introductory portion to subsection (1) is effective {}January 1, 2027.]"
    pagina = (f"<p><strong>13-80-101. Limits. </strong>(1) {noot.format('until ')} Oud:</p><p>(1) {noot.format('')} Nieuw:</p>"
              "<p>(a) Onderdeel.</p>").encode()
    assert us_staten.parse(pagina, "CO:13-80").artikelen[0].tekst == "(1) Oud:\n\n(a) Onderdeel."


def test_colorado_noot_zonder_datum_blijft_staan():
    noot = "[Editor's note: This version of subsection (1) is effective ninety days following certification.]"
    pagina = f"<p><strong>13-80-101. Limits. </strong>(1) {noot} Tekst.</p>".encode()
    assert us_staten.parse(pagina, "CO:13-80").artikelen[0].tekst == f"(1) {noot} Tekst."


def test_connecticut_jaar_van_het_supplement_uit_de_titellijst():
    paginas = {"/current/pub/titles.htm": b'<a href ="/2026/sup/titles.htm">', "/2026/sup/art_009.htm": b"supplement"}

    def antwoord(r):
        return httpx.Response(200, content=paginas[r.url.path]) if r.url.path in paginas else httpx.Response(404)

    with httpx.Client(transport=httpx.MockTransport(antwoord)) as c:
        assert us_staten._supplement(c, "art_009") == ("2026", b"supplement")
        assert us_staten._supplement(c, "chap_1") == ("2026", None)
        paginas["/current/pub/titles.htm"] = b"net herzien"
        assert us_staten._supplement(c, "art_009") == (None, None)


_MN_UCC = """<div class="sr" id="stat.336.1-102">336.1-102 [Repealed, 2004 c 162 art 1 s 26]</div>
<h1 class="fgh">Article 1<br/>GENERAL PROVISIONS</h1><div class="sr">336.1-101 MS 2002 [Repealed, 2004 c 162 art 1 s 26]</div>
<div class="section" id="stat.336.1-101"><h1 class="shn">336.1-101 SHORT TITLES.</h1><p>Eerste artikel.</p></div>
<div class="history"><h2>History: </h2><p class="first">1965 c 811 s 336.1-101</p></div>
<h1 class="fgh">Article 2<br/>SALES<br/>Part 1<br/>SHORT TITLE AND SUBJECT MATTER</h1>
<div class="section" id="stat.336.2-101"><h1 class="shn">336.2-101 SHORT TITLE.</h1><p>This article is cited as Sales.</p></div>
<div class="history"><h2>History: </h2><p class="first">1965 c 811 s 336.2-101</p></div>
<h1 class="fgh">Part 2<br/>FORM OF CONTRACT</h1>
<div class="section" id="stat.336.2-201"><h1 class="shn">336.2-201 STATUTE OF FRAUDS.</h1><p>(1) Een lid.</p><p>(2) Nog een lid.</p></div>
<div class="history"><h2>History: </h2><p class="first">1965 c 811 s 336.2-201</p></div>
<h1 class="fgh">Article 2A<br/>LEASES</h1>
<div class="section" id="stat.336.2A-101"><h1 class="shn">336.2A-101 SHORT TITLE.</h1><p>Leases.</p></div>""".encode()


def test_minnesota_alleen_het_article_met_de_koppen():
    g = us_staten.parse(_MN_UCC, "MN:336.2")
    assert g.bron_url == "https://www.revisor.mn.gov/statutes/cite/336/full"
    assert us_staten.parse(_MN_UCC, "MN:336.1").artikelen[0].pad == "Article 1. General Provisions"
    assert [(a.nummer, a.opschrift, a.pad, a.tekst) for a in g.artikelen] == [
        ("336.2-101", "SHORT TITLE", "Article 2. Sales › Part 1. Short Title and Subject Matter", "This article is cited as Sales."),
        ("336.2-201", "STATUTE OF FRAUDS", "Article 2. Sales › Part 2. Form of Contract", "(1) Een lid.\n\n(2) Nog een lid.")]


def test_minnesota_koppen_uit_de_inhoudsopgave_tellen_niet():
    pagina = """<table><tr><td>541.01</td><td>APPLICATION.</td></tr></table><h1 class="fgh">CONFLICT OF LAWS ACT</h1>
<table><tr><td>541.30</td><td>TITLE.</td></tr></table><div class="section"><h1 class="shn">541.01 APPLICATION.</h1><p>Eerst.</p></div>
<h1 class="fgh">Part 1<br/>GENERAL PROVISIONS<br/>SUBPART 1.<br/>SHORT TITLE</h1><h1 class="shn">541.30 TITLE.</h1><p>Dan.</p>
<h1 class="fgh">SUBPART 2. SCOPE</h1><h1 class="shn">541.31 SCOPE.</h1><p>Slot.</p>""".encode()
    assert [(a.nummer, a.pad) for a in us_staten.parse(pagina, "MN:541").artikelen] == [
        ("541.01", None), ("541.30", "Part 1. General Provisions › Subpart 1. Short Title"),
        ("541.31", "Part 1. General Provisions › Subpart 2. Scope")]


def test_minnesota_leden_en_noten():
    pagina = """<h1 class="fgh">CONSUMER FRAUD</h1><div class="section"><h1 class="shn">325F.69 UNLAWFUL PRACTICES.</h1>
<div class="subd"><a class="permalink" href="#x">§</a><h2 class="subd_no">Subdivision 1.<span class="headnote">Fraud.</span></h2>
<p>Verboden.</p><p class="see_note">[See Note.]</p></div>
<div class="subd"><a class="permalink" href="#x">§</a><h2 class="subd_no">Subd. 2.</h2><p>Zonder kop.</p></div></div>
<div class="history"><h2>History: </h2><p class="first">1963 c 827 s 2</p></div>
<p><b>NOTE: </b>The amendment to subdivision 1 is effective upon federal approval.</p>
<p><b>NOTE: </b>This section was found preempted in Deford v. Soo Line.</p>""".encode()
    a, = us_staten.parse(pagina, "MN:325F").artikelen
    assert a.pad == "Consumer Fraud"
    assert a.tekst.split("\n\n") == ["Subdivision 1. Fraud.", "Verboden.", "Subd. 2. Zonder kop.",
                                     "[NOTE: The amendment to subdivision 1 is effective upon federal approval.]"]


def test_south_dakota_utf16_en_koppen_uit_de_inhoudsopgave():
    pagina = """<html><p>CHAPTER 47-34A</p><p>ARTICLE I. GENERAL PROVISIONS.</p><p>47-34A-101 Definitions.</p>
<p>ARTICLE VII. SERIES.</p><p>47-34A-701 Series permitted.</p><p>47-34A-108 47-34A-108 to 47-34A-111. Repealed by SL 2008.</p></html>
<html><p>47-34A-101. Definitions--Terms.</p><p>(1) Een lid.</p><p>Source: SL 1998, ch 272, § 101.</p></html>
<html><p>47-34A-701 . Series permitted.</p><p>Toegestaan.</p></html>
<html><p>47-34A-108 to 47-34A-111. Repealed by SL 2008, ch 275, § 74.</p></html>
<html><p>47-34A-1010. Repealed by SL 2008, ch 275, § 90.</p></html>""".encode("utf-16-le")
    g = us_staten.parse(pagina, "SD:47-34A")
    assert g.bron_url == "https://sdlegislature.gov/api/Statutes/47-34A.html?all=true"
    assert [(a.nummer, a.pad, a.tekst) for a in g.artikelen] == [
        ("47-34A-101", "Article I. General Provisions", "(1) Een lid."), ("47-34A-701", "Article VII. Series", "Toegestaan."),
        ("47-34A-1010", None, "(repealed)")]
    assert g.artikelen[0].opschrift == "Definitions--Terms"


_VT = """<p>NOTE: The Vermont Statutes Online is an unofficial copy.</p><p><b>Subchapter 003: Fair Credit</b></p>
<p><b>§ 2—201. Statute of frauds</b></p><p>(1) Een lid (zie § 2—202).</p><p>(2) Slot. (Added 1966, No. 29; amended 2015, No. 51 (Adj. Sess.), § 2.)</p>
<p><b>§§ 1—207-1—209. Repealed. 2007, No. 99 (Adj. Sess.), § 2.</b></p>
<p><b>§ 2479f. Tickets [Repealed effective July 1, 2028]</b></p><p>Kaartjes.</p>
<p><b>§ 2480d. Oud [Effective until July 1, 2028]</b></p><p>Oude tekst.</p>
<p><b>§ 2480d. Nieuw [Effective July 1, 2028]</b></p><p>Nieuwe tekst.</p><div class="header">Noteworthy</div><p>Announcements</p>""".encode()


@pytest.mark.parametrize("vandaag, later", [
    (date(2028, 6, 30), [("2479f", "Tickets", "Kaartjes."), ("2480d", "Oud", "Oude tekst.")]),
    (date(2028, 7, 1), [("2480d", "Nieuw", "Nieuwe tekst.")])])
def test_vermont_geldende_versie_zonder_geschiedenis(monkeypatch, vandaag, later):
    _op(monkeypatch, vandaag)
    g = us_staten.parse(_VT, "VT:09.063")
    assert g.bron_url == "https://legislature.vermont.gov/statutes/fullchapter/09/063"
    assert {a.pad for a in g.artikelen} == {"Subchapter 003: Fair Credit"}
    assert [(a.nummer, a.opschrift, a.tekst) for a in g.artikelen] == [
        ("2-201", "Statute of frauds", "(1) Een lid (zie § 2—202).\n\n(2) Slot."), *later]


_UT = b"""<chapter number="70A-9a"><catchline>Secured</catchline><part number="70A-9a-1"><catchline>General Provisions</catchline>
<section number="70A-9a-102"><enddate type="SC">5/5/2027</enddate><histories><history>Amended by Chapter 322</history></histories>
<catchline>Oud.</catchline><tab/>In this chapter:<subsection number="70A-9a-102(1)">"Lien" (see <xref refnumber="x">Section 2</xref>) means:
<subsection number="70A-9a-102(1)(a)">one; or</subsection><subsection number="70A-9a-102(1)(b)">two.</subsection></subsection></section>
<section number="70A-9a-102"><effdate>5/5/2027</effdate><catchline>Nieuw.</catchline>Nieuwe tekst.<eol/>Tweede regel.</section></part>
<section number="70A-9a-901"><effdate>5/5/2027</effdate><catchline>Coercion.</catchline>Later.</section></chapter>"""


@pytest.mark.parametrize("vandaag, verwacht", [
    (date(2027, 5, 4), [("70A-9a-102", "Oud", "Part 1. General Provisions",
                         'In this chapter:\n\n(1) "Lien" (see Section 2) means:\n\n(a) one; or\n\n(b) two.')]),
    (date(2027, 5, 5), [("70A-9a-102", "Nieuw", "Part 1. General Provisions", "Nieuwe tekst.\n\nTweede regel."),
                        ("70A-9a-901", "Coercion", None, "Later.")])])
def test_utah_xml_met_de_geldende_versie(monkeypatch, vandaag, verwacht):
    _op(monkeypatch, vandaag)
    g = us_staten.parse(_UT, "UT:70A-9a")
    assert (g.bron_url, g.ruw_extensie) == ("https://le.utah.gov/xcode/Title70A/Chapter9a/70A-9a.html", "xml")
    assert [(a.nummer, a.opschrift, a.pad, a.tekst) for a in g.artikelen] == verwacht


def test_utah_modelformulier_in_format():
    """70A-9a-613 en 614: de tekst van het formulier staat in en na `format`, tussen losse witregels."""
    a, = us_staten.parse(b"""<chapter number="70A-9a"><section number="70A-9a-614"><catchline>Form.</catchline>
<subsection number="70A-9a-614(3)">This form suffices:<format><eol/><tab/>]<eol/>(Date)<eol/>NOTICE<eol/><tab/></format>To: (Name)<eol/>[End]</subsection>
<subsection number="70A-9a-614(4)">Slot.</subsection></section></chapter>""", "UT:70A-9a").artikelen
    assert a.tekst.split("\n\n") == ["(3) This form suffices:", "(Date)", "NOTICE", "To: (Name)", "[End]", "(4) Slot."]


def test_utah_haalt_de_xml_van_de_geldende_versie(monkeypatch):
    paginas = {"/xcode/Title70A/Chapter9a/70A-9a.html": b'var versionDefault="C70A-9a_18000101";',
               "/xcode/Title70A/Chapter9a/C70A-9a_18000101.xml": _UT}
    monkeypatch.setattr(us_staten, "client", lambda **kw: httpx.Client(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, content=paginas[r.url.path]))))
    g = us_staten.haal_op("UT:70A-9a")
    assert g.ruw == _UT and g.bron_url.endswith("C70A-9a_18000101.xml")


def test_north_dakota_alineas_uit_de_plaats_op_de_regel(monkeypatch):
    def r(x, tekst, vet=False, lid=False):
        return us_staten._Regel(x, vet, tekst, lid)

    monkeypatch.setattr(us_staten, "_pdf_regels", lambda data: [
        r(260, "CHAPTER 9-03", True), r(290, "CONSENT", True),
        r(92, "9-03-01. (2-101) Requisites of consent of the", True), r(72, "parties.", True),
        r(92, "The consent must be free, and given under section"), r(72, "9-03-02. It is not free when:"),
        r(94, "1. Obtained through duress as meant in subsection", lid=True), r(118, "2. of the next section; or"),
        r(118, "a. By menace; or", lid=True), r(118, "b. By fraud,", lid=True), r(142, "actual or constructive,"),
        r(118, "unless the court"), r(118, "decides otherwise."), r(92, "Een alinea."), r(92, "Nog een alinea."),
        r(92, "9-03-04. Repealed by S.L. 1965, ch. 296, § 32.", True)])
    g = us_staten.parse(b"%PDF", "ND:9-03")
    assert (g.bron_url, g.ruw_extensie) == ("https://ndlegis.gov/cencode/t09c03.pdf", "pdf")
    a, b = g.artikelen
    assert (a.nummer, a.opschrift) == ("9-03-01", "(2-101) Requisites of consent of the parties")
    assert a.tekst.split("\n\n") == [
        "The consent must be free, and given under section 9-03-02. It is not free when:",
        "1. Obtained through duress as meant in subsection 2. of the next section; or", "a. By menace; or",
        "b. By fraud, actual or constructive,", "unless the court decides otherwise.", "Een alinea.", "Nog een alinea."]
    assert (b.nummer, b.tekst) == ("9-03-04", "(repealed)")
    assert us_staten._splits("ND:10-19.1")[0].urls("10-19.1", 2026).endswith("/t10c19-1.pdf")


@pytest.mark.parametrize("teken, los, vast", [
    ("1.", True, False), ("(a)", True, False), ("a.", True, False), ("iiii.", True, True), ("fee.", False, False), ("time.", False, False)])
def test_north_dakota_teken_van_een_lid(teken, los, vast):
    """`fee.` als eerste woord op een regel is geen lid; `iiii.` staat in 41-09-02 vast aan de tekst."""
    assert (bool(us_staten._ND_LID.fullmatch(teken)), bool(us_staten._ND_LID_VAST.match(f"{teken} Tekst"))) == (los, vast)


def test_north_dakota_uit_de_pdf_zelf():
    g = us_staten.parse((FIX / "us_nd_9_06.pdf").read_bytes(), "ND:9-06")
    assert len(g.artikelen) == 11
    a = _per(g)["9-06-04"]
    assert a.opschrift == "Contracts invalid unless in writing - Statute of frauds"
    assert [p[:2] for p in a.tekst.split("\n\n")][1:] == ["1.", "2.", "3.", "4.", "5."]


_MT = """<div class="mca-content mca-toc"><h1>Montana Code Annotated 2025</h1><h2 class="section-part-title">{deel}</h2>
<h1 class="section-section-title">{kop}</h1><div class="section-content"><p class="line-indent">
<span class="catchline"><span class="citation">{nr}</span>.&#8195;{kop}.</span> {tekst}</p></div>
<div class="history-content"><p class="line-indent"><span class="header">History:</span>&#8195;En. Sec. 1, Ch. 264, L. 1963.</p></div></div>"""


def test_montana_een_pagina_per_section(monkeypatch):
    """Alleen part 1 van chapter 9A: de index, de lijst van dat deel en vier sections; menu en voettekst vallen weg."""
    basis, gevraagd = "/bills/mca/title_0300/chapter_009A/", []
    def sec(nr, kop, tekst):
        return "<nav>MCA Contents</nav>" + _MT.format(deel="Part 1. General Provisions", nr=nr, kop=kop, tekst=tekst) + "<footer>Disclaimer</footer>"
    paginas = {
        "parts_index.html": '<div class="mca-content"><a href="./part_0010/sections_index.html">1</a><a href="./part_0100/sections_index.html">10</a></div>',
        "part_0010/sections_index.html": '<div class="mca-content"><a href="./section_0010/0300-009A-0010-0010.html">a</a><a href="./section_0020/0300-009A-0010-0020.html">b</a>'
                                         '<a href="./section_0030/0300-009A-0010-0030.html">c</a><a href="./section_0040/0300-009A-0010-0040.html">d</a></div>',
        "part_0010/section_0010/0300-009A-0010-0010.html": sec("30-9A-101", "Short title", 'Zie <span class="citation">30-1-101</span>.</p><p class="line-indent">(2)\tLid.'),
        "part_0010/section_0020/0300-009A-0010-0020.html": sec("30-9A-102", "Repealed", "Sec. 90, Ch. 575, L. 2005."),
        "part_0010/section_0030/0300-009A-0010-0030.html": sec("30-9A-103", "Renumbered 30-9A-201", "Code Commissioner, 2017."),
        "part_0010/section_0040/0300-009A-0010-0040.html": sec("30-9A-104", "x", "").replace("</span>.&#8195;x.", '</span> through <span class="citation">30-9A-110</span> reserved.')}

    def antwoord(r):
        gevraagd.append(r.url.path.removeprefix(basis))
        return httpx.Response(200, text=paginas[gevraagd[-1]])
    monkeypatch.setattr(us_staten, "client", lambda **kw: httpx.Client(transport=httpx.MockTransport(antwoord)))
    g = us_staten.haal_op("MT:30-9A.1")
    assert gevraagd == list(paginas) and g.bron_url == "https://mca.legmt.gov" + basis + "parts_index.html"
    assert b"<nav>" not in g.ruw and b"<footer>" not in g.ruw
    assert [(a.nummer, a.opschrift, a.pad, a.tekst) for a in g.artikelen] == [
        ("30-9A-101", "Short title", "Part 1. General Provisions", "Zie 30-1-101.\n\n(2) Lid."),
        ("30-9A-102", "Repealed", "Part 1. General Provisions", "(repealed)"),
        ("30-9A-103", "Renumbered 30-9A-201", "Part 1. General Provisions", "Renumbered 30-9A-201")]


def _rtf_alinea(tekst, opmaak=""):
    return r"{\pard\plain\fs18" + opmaak + "{" + tekst + r"}\par}"


def test_iowa_uit_rtf():
    lid = r"{\~\~}"
    data = (r"{\rtf1{\fonttbl{\f1 arial;}}" + "".join([
        _rtf_alinea("CHAPTER 554", r"\qc"), _rtf_alinea("ARTICLE 2", r"\qc"), _rtf_alinea("SALES IN GENERAL", r"\qc"),
        _rtf_alinea("SUBPART A", r"\qc"), _rtf_alinea("FORM", r"\qc"), _rtf_alinea("Referred to in 554.1", r"\fs12\qc"),
        _rtf_alinea(r"{\b 554.2201}{\*\bkmkstart x}{\b\~\~}{\b Terms \u8212\'3f notice.}"),
        _rtf_alinea(lid + r"1." + lid + r"Buyer\u8217\'3fs duty under"),
        _rtf_alinea(r'{\field{\*\fldinst HYPERLINK "https://x.test" }{\fldrslt  2024 Acts, ch. 1023}}', r"\cf5"),
        _rtf_alinea(", has not ended for"), _rtf_alinea("each:"),
        _rtf_alinea("NOTICE", r"\qc\li1084"), _rtf_alinea("(Date)", r"\li1084"), _rtf_alinea(r"\{1\} Restatement of", r"\li1084"),
        _rtf_alinea(r"articles" + lid + "$" + lid + "50", r"\li1084"),
        _rtf_alinea("2024 Acts, ch 1023, 126", r"\fi180"), _rtf_alinea("Former 554.2201 transferred"),
        _rtf_alinea(r"{\b 554.2202\~\~Old.}" + lid + "Repealed by "), _rtf_alinea("2007 Acts, ch 41"), _rtf_alinea("."),
        _rtf_alinea(r"{\b 554.2203 through 554.2300}Reserved."),
        _rtf_alinea(r"{\b 554.12201\~\~Ander artikel.}"), _rtf_alinea(lid + "Niet van artikel 2."),
    ]) + "}").encode("ascii")
    g = us_staten.parse(data, "IA:554.2")
    assert (g.bron_url, g.ruw_extensie) == ("https://www.legis.iowa.gov/docs/code/554.rtf", "rtf")
    assert [(a.nummer, a.opschrift, a.tekst.split("\n\n")) for a in g.artikelen] == [
        ("554.2201", "Terms — notice", ["1. Buyer’s duty under 2024 Acts, ch. 1023, has not ended for each:", "NOTICE", "(Date)",
                                        "{1} Restatement of articles $50"]),
        ("554.2202", "Old", ["Repealed by 2007 Acts, ch 41."])]
    assert g.artikelen[0].pad == "Article 2. Sales in General › Subpart A. Form"


def test_iowa_en_wyoming_uit_het_bestand_zelf():
    g = us_staten.parse((FIX / "us_ia_714h.rtf").read_bytes(), "IA:714H")
    assert [a.nummer for a in g.artikelen] == [f"714H.{n}" for n in range(1, 9)]
    a = _per(g)["714H.3"]
    assert (a.opschrift, a.tekst.split("\n\n")[2:4]) == ("Prohibited practices and acts", ["a. Section 321.69.", "b. Section 321.71A."])
    assert "2009 Acts" not in "".join(a.tekst for a in g.artikelen)
    g = us_staten.parse((FIX / "us_wy_1_3.pdf").read_bytes(), "WY:1-3")
    assert (len(g.artikelen), g.artikelen[0].nummer, g.artikelen[-1].nummer) == (19, "1-3-101", "1-3-119")
    assert _per(g)["1-3-105"].tekst.split("\n\n")[1] == "(i) Within ten (10) years, an action upon a specialty or any contract, agreement or promise in writing;"


def test_wyoming_alineas_en_koppen(monkeypatch):
    def r(x, tekst="", vet=False):
        return us_staten._Regel(x, vet, tekst, False)

    def kop(tekst):
        return r(306 - len(tekst) * 3.6, tekst)

    monkeypatch.setattr(us_staten, "_pdf_regels", lambda data, leeg=False: [
        kop("REVISED ARTICLE - 2 - SALES"), r(72), kop("PART 1"), r(72, "FORM AND"), kop("FORMATION"),
        r(108, "34.1-2-101. Short title; other", True), r(72, "matters.", True), r(72),
        r(72, "This article applies to transactions under W.S."), r(72, "34.1-2-102. It does not apply:"),
        r(108, "(a) To non-"), r(72, "profit gifts, pre- and"), r(72, "postnatal, under W.S. 40-"), r(72, "12-106; or"), r(144, "(i) To land."), r(72), r(72, "Unless agreed."), r(72),
        r(108, "34.1-2-103. Repealed by Laws 2015, ch. 124, § 3.", True), r(72),
        kop("ARTICLE 2.A - LEASES"), r(72), r(108, "34.1-2.A-101. Short title.", True), r(72), r(72, "Lease.")])
    g = us_staten.parse(b"%PDF", "WY:34.1-2")
    assert g.bron_url == "https://wyoleg.gov/statutes/compress/title34.1.pdf"
    a, b = g.artikelen
    assert (a.nummer, a.opschrift, a.pad) == ("34.1-2-101", "Short title; other matters", "Article 2. Sales › Part 1. Form and Formation")
    assert a.tekst.split("\n\n") == ["This article applies to transactions under W.S. 34.1-2-102. It does not apply:",
                                     "(a) To non-profit gifts, pre- and postnatal, under W.S. 40-12-106; or", "(i) To land.", "Unless agreed."]
    assert (b.nummer, b.tekst) == ("34.1-2-103", "(repealed)")
    assert us_staten._splits("WY:1-3")[0].urls("1-3", 2026).endswith("/title01.pdf")


def test_missouri():
    def s(nr, tekst, datum="8/28/2014", noot=""):
        return (f'<div class="norm"><p class="norm"><span class="bold">{nr}.<span>  </span>Kop \u2014 meer. \u2014 </span>{tekst}</p>'
                f'<div class="foot"><p>\xad\xad--------</p><p class="norm">(L. 1963 p. 503)</p><p>{noot}</p></div></div>'
                f"<p>----------------- {nr.strip('*')} {datum} -----------------</p>")
    data = ("<p>Menu 400.2-999</p>" + s("400.1-201", "Ander artikel.") + s("*400.2-101", '1. <span class="bold">"Goods"</span>, alles:</p>'
            '<p>(1) een; <p class="tiny">\xad\xad<p>\xad</p>of anders.</p>', noot="*Declared unconstitutional in X v. Y, see 2016 annotation below.</p><p>Contingent expiration date, see § 400.2-9 ")
            + s("400.2-102", "Later.", "8/28/2199") + s("400.2A-101", "Lease.")).encode()
    a, = us_staten.parse(data, "MO:400.2").artikelen
    assert (a.nummer, a.opschrift, a.pad) == ("400.2-101", "Kop — meer", None)
    assert a.tekst.split("\n\n") == ['1. "Goods", alles:', "(1) een;", "of anders.", "[Declared unconstitutional in X v. Y]",
                                       "[Contingent expiration date, see § 400.2-9]"]


_DC_XML = """<container xmlns="https://code.dccouncil.us/schemas/dc-library" xmlns:xi="http://www.w3.org/2001/XInclude"><num>28</num>
<container><prefix>Article</prefix><num>2</num><heading>Sales.</heading><container><prefix>Part</prefix><num>I</num><heading>General.</heading>
<xi:include href="./sections/28~2-101.xml"/></container><xi:include href="./sections/28~2-102.xml"/></container>
<container><prefix>Chapter</prefix><num>2</num><heading>Ander.</heading><xi:include href="./sections/28-201.xml"/></container></container>"""
_DC_SECTIONS = {
    "28~2-101": """<num>28:2-101</num><heading>Short title.</heading><text>*NOTE: This section will expire.*</text>
<para><num>(a)</num><heading>Kop.</heading><text>Zie <cite path="x">§ 28:2-102</cite>:</text><para><num>(1)</num><para><num>(A)</num><text>een;</text></para></para>
<aftertext>slot.</aftertext></para><include><text>Bord.</text></include><annotations><text>Commentaar.</text></annotations>""",
    "28~2-102": "<num>28:2-102</num><reason>Repealed</reason><heading>Oud.</heading><text>Repealed.</text>"
    '<c:annotation xmlns:c="https://code.dccouncil.us/schemas/codify" type="Applicability">Not <cite>implemented</cite>.</c:annotation>'
    '<c:annotation xmlns:c="https://code.dccouncil.us/schemas/codify" type="Emergency Legislation">Zie elders.</c:annotation>'}


def test_district_of_columbia_uit_de_laatste_publicatie(monkeypatch):
    refs = (f"003f{'a' * 40} refs/heads/main\n" + "".join(f"005a{c * 40} refs/heads/publication/{t}\n" for c, t in (
        ("b", "2026-05-23.2026-11-30-01"), ("d", "2026-05-23.2026-12-20"), ("c", "2026-05-23.2026-12-17"))) + "0000")
    basis = f"/DCCouncil/law-xml-codified/{'d' * 40}/us/dc/council/code/titles/28/"
    paginas = {"/DCCouncil/law-xml-codified.git/info/refs": refs, basis + "index.xml": _DC_XML,
               **{f"{basis}sections/{n}.xml": f'<section xmlns="https://code.dccouncil.us/schemas/dc-library">{x}</section>' for n, x in _DC_SECTIONS.items()}}
    monkeypatch.setattr(us_staten, "client", lambda **kw: httpx.Client(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, text=paginas[r.url.path]))))
    g = us_staten.haal_op("DC:28:2")
    assert (g.versie, g.bron_url) == ("2026-12-20", "https://code.dccouncil.gov/us/dc/council/code/titles/28/subtitles/I/articles/2")
    a, b = g.artikelen
    assert (a.nummer, a.opschrift, a.pad) == ("28:2-101", "Short title", "Part I. General")
    assert a.tekst.split("\n\n") == ["[This section will expire.]", "(a) Kop. Zie § 28:2-102:", "(1)", "(A) een;", "slot.", "Bord."]
    assert (b.nummer, b.pad, b.tekst) == ("28:2-102", None, "[Not implemented.]\n\nRepealed.")
    assert us_staten.parse(g.ruw, "DC:28:2").artikelen == g.artikelen
    assert us_staten.dc_publicatie(f"005a{'e' * 40} refs/heads/publication/2027-01-09\n{refs}".encode()) == ("e" * 40, "2027-01-09")
    with pytest.raises(RuntimeError, match="Chapter 3"):
        us_staten.dc_bundel(_DC_XML.encode(), "28-3", lambda pad: b"")


def test_maryland_uit_een_echte_pdf():
    """Bladzijden 35 tot en met 37 van Corporations and Associations; van § 1-401 staat er een oude en een nieuwe versie."""
    g = us_staten.parse((FIX / "us_md_gca_1.pdf").read_bytes(), "MD:gca.1-3")
    assert [a.nummer for a in g.artikelen] == ["1-303", "1-304", "1-401", "1-402", "1-403"]
    a = _per(g)["1-401"]
    assert a.pad == "Title 1" and "limited worker cooperative association" in a.tekst.split("\n\n")[0] and "TAKES EFFECT" not in a.tekst
    assert [p[:3] for p in _per(g)["1-403"].tekst.split("\n\n")] == ["(a)", "(b)", "(2)", "(3)", "(c)"]
    assert not any("- 3" in b.tekst for b in g.artikelen)


def test_maryland_versies(monkeypatch):
    regels = [(72, "§1-999."), (72, "Ander."), None, (72, "§2-101. IN EFFECT"), None, (108, "Oud"), (72, "en door."), None,
              (72, "§2-101. ** TAKES EFFECT OCTOBER 1, 2025 PER CHAPTER 1"), (72, "OF 2025 **"), None, (108, "(a) Nieuw, § 2–"), (72, "612 en purchase-"), (72, "money, one-"), (72, "to four-family:"), None, (72, "slot."),
              (72, "§2-101. // EFFECTIVE JUNE 30, 2199 PER CHAPTER 2 OF 2025 //"), (108, "Later."), None,
              (72, "§2-101. // EFFECTIVE JUNE 30, 2025 PER CHAPTER 2 //"), None, (108, "// EFFECTIVE UNTIL JUNE 30, 2029 PER CHAPTER 2 AND"), (72, "CHAPTER 3 //"), None, (108, "Tussen."), None,
              (72, "§2-102. NOT IN EFFECT"), None, (108, "** TAKES EFFECT JUNE 1, 2026 PER CHAPTER 3 **"), None, (108, "Geldt."), None,
              (72, "§2-103. ** CONTINGENCY - NOT IN EFFECT - CHAPTER 4 **"), (108, "Geldt niet."), (72, "§3-101."), (108, "Title 3.")]
    monkeypatch.setattr(us_staten, "_md_regels", lambda data: iter(regels))
    assert [(a.nummer, a.opschrift, a.pad, a.tekst) for a in us_staten.parse(b"", "MD:gcl.2").artikelen] == [
        ("2-101", None, None, "(a) Nieuw, § 2-612 en purchase-money, one- to four-family:\n\nslot."), ("2-102", None, None, "Geldt.")]
    assert [a.pad for a in us_staten.parse(b"", "MD:gcl.2-3").artikelen] == ["Title 2", "Title 2", "Title 3"]


def test_washington_uit_de_mappen(monkeypatch):
    def lijst(*namen):
        return "".join(f'<A HREF="{n}">x</A>' for n in ("/law/", *namen))

    def veld(naam, tekst):
        return f"<h3><!-- field: {naam} -->{tekst}<!-- field: --></h3>"

    def s(nr, kop, tekst):
        return "\ufeff<html><body><div>" + veld("Citations", f"RCW  <a href='x'>{nr}</a>") + veld("CaptionsTitles", kop) + veld(
            "Text", tekst + "<!-- TextEnd -->") + veld("History", "<div>[ 1965 c 1.]</div>") + veld("Notes", "<div>Noot</div>") + "</body></html>"
    t = "/law/RCW/RCW%20%2062A%20TITLE/"
    h = t + "RCW%20%2062A.%20%202%20%20CHAPTER/"
    paginas = {"/law/RCW/": lijst("/law/RCW/RCW%20%20%202%20%20TITLE/", t), t: lijst(t + "RCW%20%2062A%20%20TITLE/", h, t + "RCW%20%2062A.%20%202A%20CHAPTER/"),
               h: lijst(*(f"{h}RCW%20%2062A.%20%202%20{n}.htm" for n in ("%20CHAPTER", "-100999", "-101", "-102"))),
               "%20CHAPTER": "<html><body>" + veld("Citations", "Chapter 62A.2 RCW") + veld("CaptionsTitles", "SALES") + "</body></html>",
               "-100999": "<html><body><div>PART 1</div><div>SHORT TITLE</div><div>SUBPART 1</div><div>SCOPE</div></body></html>",
               "-101": s("62A.2-101", "Short title.", "<div>(1) Een:</div><table><tr><td><div>Goods.</div></td><td><div>RCW 62A.2-105.</div></td></tr></table>"),
               "-102": s("62A.2-102", "Scope.", "<div>Twee.</div>")}

    def antwoord(r):
        pad = r.url.raw_path.decode()
        return httpx.Response(200, text=paginas[pad] if pad in paginas else paginas[pad.removesuffix(".htm").removeprefix(h + "RCW%20%2062A.%20%202%20")])
    monkeypatch.setattr(us_staten, "client", lambda **kw: httpx.Client(transport=httpx.MockTransport(antwoord)))
    g = us_staten.haal_op("WA:62A.2")
    assert g.bron_url == "https://app.leg.wa.gov/RCW/default.aspx?cite=62A.2"
    assert [(a.nummer, a.opschrift, a.pad, a.tekst) for a in g.artikelen] == [
        ("62A.2-101", "Short title", "Part 1. Short Title › Subpart 1. Scope", "(1) Een:\n\nGoods. RCW 62A.2-105."), ("62A.2-102", "Scope", "Part 1. Short Title › Subpart 1. Scope", "Twee.")]
    assert us_staten.parse(g.ruw, "WA:62A").artikelen[0].pad == "Chapter 62A.2. Sales › Part 1. Short Title › Subpart 1. Scope"
    with pytest.raises(RuntimeError, match="62A.3"):
        us_staten.haal_op("WA:62A.3")


def _op_pad(monkeypatch, paginas):
    monkeypatch.setattr(us_staten, "client", lambda **kw: httpx.Client(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, text=paginas[r.url.path]))))


def test_hawaii_uit_de_mappen(monkeypatch):
    def lijst(*namen):
        return "".join(f'<A HREF="{n}">x</A>' for n in ("/", *namen))

    def p(tekst, klas="RegularParagraphs", extra=""):
        return f"<p class={klas} {extra}>{tekst}</p>"
    kop = "align=center style='text-align:center'"
    v = "/hrscurrent/Vol11_Ch0476-0490/"
    h = v + "HRS0490/HRS_0490-"
    paginas = {"/hrscurrent/": lijst("/hrscurrent/Vol10_Ch0436-0474/", v), v + "HRS0490/": lijst(h + ".htm", h + "0002-.htm", h + "0002-0101.htm", h + "0002-0208.htm", h + "0002A-0101.htm"),
               h + "0002-.htm": p("<b>TITLE 23. CORPORATIONS AND</b>", extra=kop) + p("<b>PARTNERSHIPS</b>", extra=kop) + p("<b>ARTICLE 2</b>", extra=kop) + p("<b>[OLD] SALES</b>", extra=kop) + p("<b>§§490:2-101 to 490:2-107</b> REPEALED. L 2004, c 1, §1."),
               h + "0002-0101.htm": p("<b>ARTICLE 2.  SALES</b>", extra=kop) + p("<b>PART 1.<br>SHORT TITLE</b>", extra=kop) + p("Case Notes", "XNotesHeading")
               + p("&nbsp;&nbsp; <b>[§490:2-101]&nbsp; Short title.</b>&nbsp; (a)&nbsp; Een [sic]:") + p("(1)  twee. [L 1965, c 208, §2-101; HRS §490:2-101; am L 2023, c 132, §8]", "aPenalBlock")
               + p("Note", "XNotesHeading") + p("Een noot.", "XNotes") + "<div>Previous</div>",
               h + "0002-0208.htm": p("<b>§§490:2-208 and 490:2-209</b>  REPEALED.  L 2004, c 162, §18.") + p("<b>§§490:2-313.1, 313.2</b>  REPEALED.  L 1992, c 314, §§2, 3.")}
    _op_pad(monkeypatch, paginas)
    g = us_staten.haal_op("HI:490:2")
    assert g.bron_url == f"https://data.capitol.hawaii.gov{h}.htm"
    assert [(a.nummer, a.opschrift, a.tekst) for a in g.artikelen] == [
        ("490:2-101", "Short title", "(a) Een [sic]:\n\n(1) twee."), ("490:2-208", "Repealed", "(repealed)"), ("490:2-209", "Repealed", "(repealed)"),
        ("490:2-313.1", "Repealed", "(repealed)"), ("490:2-313.2", "Repealed", "(repealed)")]
    assert g.artikelen[0].pad == "Article 2. Sales › Part 1. Short Title"
    with pytest.raises(RuntimeError, match="414"):
        us_staten.haal_op("HI:414")


def test_kansas_uit_de_index(monkeypatch):
    def li(nr, pad, kop):
        return f'<li>\n {nr}\n <a href="/statutes/chapters/{pad}.html">\n {kop}\n </a></li>'

    def pagina(nr, kop, tekst):
        return (f'<div>Statutes &gt;&gt; Back</div><div id="print">\n<div><p class="ksa_stat"><span class="stat_number">{nr}.</span>\n<span class="stat_caption">{kop}</span>\n{tekst}</p>'
                '<p class="ksa_stat">(2) Twee.</p><p class="ksa_stat_hist"><span class="history">History:</span> L. 1965.</p>\n</div>\n</div>'
                '<p class="ksa_8pt_ca">KANSAS COMMENT, 1996</p><p class="ksa_8pt_body">Uitleg.</p><div>Next</div>')
    paginas = {"/statutes/ksa_ch17.html": '<title>Chapter 17.</title><a href="/ksa.html">Statutes</a>' + "".join((
                   '<a role="button">\n Article 60.\u2014FORMATION OF CORPORATIONS\n </a>', li("17-6001", "ch17/017_060_0001", "Een."), li("17-6002, 17-6003a", "ch17/x", "Repealed."), li("17-6004 through 17-6006", "ch17/x", "Repealed."),
                   '<a role="button">Article 76.\u2014LIMITED LIABILITY COMPANIES</a>', li("17-7600", "ch17/y", "Revisor's Note"), li("17-76,100", "ch17/017_076_0100", "Twee."), li("17-76,137", "ch17/017_076_0137", "Reserved power of state to alter or repeal act."),
                   '<a role="button">Article 76a.\u2014ANDERS</a>', li("17-76a01", "ch17/z", "Drie."))),
               "/statutes/chapters/ch17/017_060_0001.html": pagina("17-6001", "Een.", "(1) Tekst."),
               "/statutes/chapters/ch17/017_076_0100.html": pagina("17-76,100", "Twee.", "Zie Article 60."),
               "/statutes/chapters/ch17/017_076_0137.html": pagina("17-76,137", "Reserved power of state to alter or repeal act.", "De wet.")}
    _op_pad(monkeypatch, paginas)
    g = us_staten.haal_op("KS:17-60/75")
    assert g.bron_url == "https://ksrevisor.gov/statutes/ksa_ch17.html"
    assert [(a.nummer, a.opschrift, a.pad, a.tekst) for a in g.artikelen] == [
        ("17-6001", "Een", "Article 60. Formation of Corporations", "(1) Tekst.\n\n(2) Twee.")] + [
        (n, "Repealed", "Article 60. Formation of Corporations", "(repealed)") for n in ("17-6002", "17-6003a", "17-6004", "17-6005", "17-6006")]
    a, macht = us_staten.haal_op("KS:17-76").artikelen
    assert (macht.nummer, macht.opschrift, macht.tekst) == ("17-76,137", "Reserved power of state to alter or repeal act", "De wet.\n\n(2) Twee.")
    assert (a.nummer, a.pad, a.tekst) == ("17-76,100", None, "Zie Article 60.\n\n(2) Twee.")
    with pytest.raises(RuntimeError, match="17-9"):
        us_staten.haal_op("KS:17-9")


def test_kentucky_uit_de_lijst_en_de_pdfs(monkeypatch):
    def st(id_, tekst):
        return f'<li><p><a class="statute" href="statute.aspx?id={id_}">{tekst} </a></p></li>'
    pad = "/law/statutes/"
    index = """<a class="chapter" href="chapter.aspx?id=1">CHAPTER 271B BUSINESS CORPORATIONS </a><a class="subchapter" href="chapter.aspx?id=2">Subtitle 1 General Provisions </a>
        <a class="chapter" href="chapter.aspx?id=3">CHAPTER 355 UNIFORM COMMERCIAL CODE </a><a class="subchapter" href="chapter.aspx?id=4">Article 2 Sales </a>
        <a class="chapter" href="chapter.aspx?id=5">Article 2A Leases </a><a class="chapter" href="chapter.aspx?id=6">CHAPTER 367 CONSUMER PROTECTION </a>"""
    paginas = {"": index, "chapter.aspx?id=2": '<div class="heading_text">Part 1. Naam </div>' + st(20, ".1-010 Kop."),
               "chapter.aspx?id=4": '<div class="heading_text">Part 1. Short Title -- Scope Subpart 1. Begin </div>' + st(40, ".2-101 Short title.") + st(41, ".2-102 Repealed, 2006 .") + st(42, ".2-103 Not yet utilized."),
               "chapter.aspx?id=6": st(60, ".100 Ervoor.") + st(61, ".110 Oud. (Effective until July 1, 2026)") + st(62, ".110 Nieuw. (Effective July 1, 2026)")
               + st(63, ".1101 Nu. (Effective until July 1, 2199)") + st(64, ".1101 Later. (Effective July 1, 2199)") + st(65, ".300 Laatste.") + st(66, ".301 Erna.")}
    gehaald = []

    def antwoord(r):
        naam = r.url.raw_path.decode().removeprefix(pad)
        gehaald.append(naam)
        return httpx.Response(200, content=paginas[naam].encode() if naam in paginas else naam.encode())
    monkeypatch.setattr(us_staten, "client", lambda **kw: httpx.Client(transport=httpx.MockTransport(antwoord)))
    monkeypatch.setattr(us_staten, "_ky_alineas", lambda data: iter([f"Tekst {data.decode().partition('=')[2]}.", "(1) Een."]))
    uit = lambda i: [(a.nummer, a.opschrift, a.pad, a.tekst) for a in us_staten.haal_op(i).artikelen]  # noqa: E731
    assert uit("KY:355.2") == [("355.2-101", "Short title", "Part 1. Short Title; Scope › Subpart 1. Begin", "Tekst 40.\n\n(1) Een."),
                               ("355.2-102", "Repealed", "Part 1. Short Title; Scope › Subpart 1. Begin", "(repealed)")]
    assert uit("KY:271B") == [("271B.1-010", "Kop", "Subtitle 1. General Provisions › Part 1. Naam", "Tekst 20.\n\n(1) Een.")]
    gehaald.clear()
    assert [(n, k) for n, k, _, _ in uit("KY:367.110-300")] == [("367.110", "Nieuw"), ("367.1101", "Nu"), ("367.300", "Laatste")]
    assert [g for g in gehaald if g.startswith("statute")] == [f"statute.aspx?id={n}" for n in (62, 63, 65)]
    for fout in ("KY:355.3", "KY:35"):
        with pytest.raises(RuntimeError, match="staat niet in de index"):
            us_staten.haal_op(fout)


def test_kentucky_alineas_uit_een_echte_pdf():
    """KRS 371.010."""
    a = list(us_staten._ky_alineas((FIX / "us_ky_371_010.pdf").read_bytes()))
    assert a[0] == "No action shall be brought to charge any person:" and len(a) == 11
    assert a[1].startswith("(1) For any") and a[1].endswith("thereby credit, money, or goods;") and a[10].startswith("unless the promise") and a[10].endswith("other evidence.")


@pytest.mark.parametrize("fout", ["US:BC.2", "TX:2", "SC:36", "IN:26", "CT:742", "CO:4-2/../x", "BC.2", "MN:336/x", "SD:57A", "VT:9A.2", "UT:70A", "ND:09-01", "IA:554.2309", "WY:34.1", "MO:4000", "MD:gcl", "WA:x", "HI:x", "KS:84", "KY:x", "MT:30", "ME:11", "DC:28"])
def test_ongeldig_id(fout):
    with pytest.raises(ValueError):
        us_staten.parse(b"", fout)


def test_adres_van_vorig_jaar_en_controlepagina():
    antwoord = {"/2026": 404, "/2025": 200, "/2024": 200, "/wacht": 202}
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(antwoord[r.url.path], content=r.url.path))) as c:
        assert us_staten._haal(c, iter(["https://x.test/2026", "https://x.test/2025"])).url.path == "/2025"
        # Indiana geeft voor een jaar dat er nog niet is een lege app-pagina met status 200
        assert us_staten._haal(c, ["https://x.test/2025", "https://x.test/2024"], b"2024").url.path == "/2024"
        with pytest.raises(RuntimeError, match="geen wettekst"):
            us_staten._haal(c, ["https://x.test/2025"], b"2024")
        with pytest.raises(RuntimeError, match="202"):
            us_staten._haal(c, iter(["https://x.test/wacht"]))
        with pytest.raises(httpx.HTTPStatusError):
            us_staten._haal(c, iter(["https://x.test/2026"]))


_VA = """<nav><b>Menu</b></nav><span id='va_code'><h2>Chapter 9. Virginia Stock Corporation Act.</h2><h2>Part 1. General Provisions.</h2>
<h3>Article 1.1. Ratification.</h3><section><b>§ 13.1-601. Short title.</b><p>(1) Eerste lid.</p><p>1990 was a year, c. 5.</p>
<p>Code 1950, § 13.1-1; 1985, c. <a href='x'>522</a>.</p></section>
<b>§ 13.1-602. (Effective July 1, 2027) Nieuw.</b><p>Nieuwe tekst.</p><p>1985, c. 522; 2026, c. 7.</p>
<b>§ 13.1-602. (Effective until July 1, 2027) Oud.</b><p>Oude tekst.</p><p>1985, c. 522.</p>
<b>§ 13.1-603. (Effective upon certification) Later.</b><p>Tekst.</p><p>2020, Sp. Sess. I, c. 4.</p>
<h2>Part 2. Fees.</h2><b>§ 13.1-617. Repealed.</b><p>Repealed by Acts 2007, c. 771, cl. 2.</p></span><nav><p>Voettekst</p></nav>""".encode()


@pytest.mark.parametrize("vandaag, versie", [(date(2027, 6, 30), "Oud"), (date(2027, 7, 1), "Nieuw")])
def test_virginia(monkeypatch, vandaag, versie):
    _op(monkeypatch, vandaag)
    g = us_staten.parse(_VA, "VA:13.1/9")
    assert g.bron_url == "https://law.lis.virginia.gov/vacodefull/title13.1/chapter9/"
    deel1 = "Part 1. General Provisions › Article 1.1. Ratification"
    assert [(a.nummer, a.opschrift, a.pad, a.tekst) for a in g.artikelen] == [
        ("13.1-601", "Short title", deel1, "(1) Eerste lid.\n\n1990 was a year, c. 5."),
        ("13.1-602", versie, deel1, f"{versie}e tekst." if versie == "Oud" else "Nieuwe tekst."),
        ("13.1-603", "Later", deel1, "[Effective upon certification]\n\nTekst."),
        ("13.1-617", "Repealed", "Part 2. Fees", "Repealed by Acts 2007, c. 771, cl. 2.")]
    assert us_staten.STATEN["VA"].urls("8.2", 2026) == "https://law.lis.virginia.gov/vacodefull/title8.2/"


def test_virginia_verlopen_versie(monkeypatch):
    pagina = b"<b>\xc2\xa7 11-1. (Expires July 1, 2027) Tijdelijk.</b><p>Tekst.</p><b>\xc2\xa7 11-2. Vast.</b><p>Tekst.</p>"
    _op(monkeypatch, date(2027, 6, 30))
    assert [(a.nummer, a.tekst) for a in us_staten.parse(pagina, "VA:11/1").artikelen] == [("11-1", "Tekst."), ("11-2", "Tekst.")]
    _op(monkeypatch, date(2027, 7, 1))
    assert [a.nummer for a in us_staten.parse(pagina, "VA:11/1").artikelen] == ["11-2"]


def test_west_virginia_uit_een_echte_pdf():
    """Bladzijden 1 tot en met 5 van chapter 46, article 1."""
    g = us_staten.parse((FIX / "us_wv_46_1.pdf").read_bytes(), "WV:46-1")
    assert (g.bron_url, g.ruw_extensie) == ("https://code.wvlegislature.gov/pdf/46-1/", "pdf")
    assert [a.nummer for a in g.artikelen][:2] == ["46-1-101", "46-1-102"]
    assert {a.pad for a in g.artikelen} == {"Part 1. General Provisions"}
    assert not any("Legislature" in a.tekst or "Page " in a.tekst for a in g.artikelen)


def test_west_virginia_koppen_en_paginas(monkeypatch):
    k, t = True, False
    paginas = [
        [(708, k, "PART 1. SHORT TITLE, RESERVATION OF POWERS AND"), (680, k, "CONSTRUCTION OF CHAPTER."), (653, t, "§31D-1-101. Short title."),
         (626, t, "(a) Perfection of a letter-"), (611, t, "of-credit right, and")],
        [(710, t, "nog steeds lid a."), (683, t, "(b) Lid b:")],
        [(710, t, "Een nieuwe alinea.")],
        [(708, k, "Part 2. fees"), (680, k, "Subpart 1. In General"), (653, k, "§31D-2–201. Incorporators."), (626, t, "§31D-1-101. is een verwijzing"), (611, t, "in de tekst.")],
        [(710, k, "§31D-2-202."), (683, t, "Repealed.")]]
    monkeypatch.setattr(us_staten, "_wv_paginas", lambda data: iter(paginas))
    assert [(a.nummer, a.opschrift, a.pad, a.tekst) for a in us_staten.west_virginia(b"", "31D")] == [
        ("31D-1-101", "Short title", "Article 1 › Part 1. Short Title, Reservation of Powers and Construction of Chapter",
         "(a) Perfection of a letter-of-credit right, and nog steeds lid a.\n\n(b) Lid b:\n\nEen nieuwe alinea."),
        ("31D-2-201", "Incorporators", "Article 2 › Part 2. Fees › Subpart 1. In General", "§31D-1-101. is een verwijzing in de tekst."),
        ("31D-2-202", None, "Article 2 › Part 2. Fees › Subpart 1. In General", "Repealed.")]


def test_lokale_import():
    with database.session() as s:
        w = store.sla_op(s, "US-CO", us_staten.parse(_lees("us_co_4_2"), "CO:4-2"), wet="CO UCC 2")
        assert (w.stelsel_code, w.aantal) == ("US-CO", 3)
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "US-CO", Wettekst.wet == "CO UCC 2"))
        s.commit()


def test_register_bronnen_en_inventaris():
    wetten = [w for w in register.WETTEN if w.importer == "us_staten"]
    assert {w.stelsel for w in wetten} == set(STATEN) - WACHT and len(wetten) == 171
    per = bronnen_wereld.per_code()
    for w in wetten:
        staat, deel = us_staten._splits(w.id)
        assert w.stelsel == "US-" + w.id[:2]
        assert gegevensbronnen.van(staat.urls(deel, 2026)).stelsel == w.stelsel
        assert bronnen_wereld.status(per[w.stelsel]) == "importer"
    assert HOST_TUSSENTIJD["iga.in.gov"] == 5.0 and HOST_TUSSENTIJD["legislature.vermont.gov"] == 30.0
    assert HOST_TUSSENTIJD["le.utah.gov"] == HOST_TUSSENTIJD["law.lis.virginia.gov"] == 10.0


def _me_docx(*alineas: str, sluit: bool = True) -> bytes:
    """Een Word-bestand zoals de site het geeft; `^` vooraan betekent gecentreerd."""
    if sluit:
        alineas += ("The State of Maine claims a copyright in its codified statutes.", _ME_EIS.replace("2026. The", "2026\n      . The"), "PLEASE NOTE: x")
    p = "".join(f'<w:p><w:pPr><w:jc w:val="{"center" if a[0] == "^" else "both"}"/></w:pPr><w:r><w:t>{a.lstrip("^")}</w:t></w:r></w:p>' for a in alineas)
    uit = io.BytesIO()
    with zipfile.ZipFile(uit, "w") as z:
        z.writestr("word/document.xml", f'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>{p}</w:body></w:document>')
    return uit.getvalue()


_ME_EIS = ("All copyrights and other rights to statutory text are reserved by the State of Maine. The text included in this publication reflects "
           "changes made through the Second Regular Session of the 132nd Maine Legislature and is current through October 1, 2026. The text is subject to change without notice.")
_ME_WET = _me_docx("^ARTICLE 2", "^SALES", "^PART 1", "^SHORT TITLE", "§2-103.  Definitions", "(1).   In this Article:", '(a).  Buyer. "Buyer" means a person.',
                   "(b).    [PL 2009, c. 325, Pt. B, §4 (RP); PL 2009, c. 325, Pt. B, §27 (AFF).]", "[PL 2009, c. 325, Pt. B, §4 (AMD).]", "SECTION HISTORY",
                   "PL 2009, c. 325, Pt. B, §4 (AMD).", "^PART 2", "^RIGHTS OF 3RD PARTIES", "§2-104.  Merchant", "Tekst.  [PL 1987, c. 1, §1 (NEW).]", '^"NOTICE', "Formulier.", "^[End of Form]")


def test_maine_word_bestand_en_vermelding():
    g = us_staten.parse(_ME_WET, "ME:11/2")
    assert [(a.nummer, a.opschrift, a.pad) for a in g.artikelen] == [("2-103", "Definitions", "Part 1. Short Title"), ("2-104", "Merchant", "Part 2. Rights of 3rd Parties")]
    assert g.artikelen[0].tekst == '(1) In this Article:\n\n(a) Buyer. "Buyer" means a person.\n\n(b) (repealed)'
    assert g.artikelen[1].tekst == 'Tekst.\n\n"NOTICE\n\nFormulier.\n\n[End of Form]'
    assert (g.voorbehoud, g.versie) == (_ME_EIS, "2026-10-01")
    with pytest.raises(RuntimeError, match="verplichte vermelding"):
        us_staten.parse(_me_docx("§1.  Kop", "Tekst.", sluit=False), "ME:11/2")


def test_maine_vermelding_bij_de_tekst_en_in_wat_de_app_verlaat(client):
    from synoptikon.importers.bijwerken import vergelijk
    from synoptikon.models import Antwoord, AntwoordBron, Bron, Vraag

    with database.session() as s:
        w = store.sla_op(s, "US-ME", us_staten.parse(_ME_WET, "ME:11/2"), wet="ME UCC 2")
        later = us_staten.parse(_ME_WET, "ME:11/2")
        later.voorbehoud = _ME_EIS.replace("October 1", "October 2")
        assert vergelijk(s, "US-ME", later, "ME UCC 2", w, kern=True, historie=True)[0] == "ongewijzigd" and "October 2" in w.voorbehoud
        w.voorbehoud = _ME_EIS
        assert "tekst bijgewerkt tot" in wetboek.peil(w) and "geldend sinds" not in wetboek.peil(w)
        v = s.query(Vraag).filter_by(slug="eigendomsoverdracht-roerende-zaken").one()
        a = Antwoord(vraag_id=v.id, stelsel_code="US-ME", kern="UCC")
        b = Bron(stelsel_code="US-ME", soort="wet", taal="en", titel="UCC", citeertitel="§ 2-104 ME UCC 2", tekst="Tekst.")
        s.add_all([a, b])
        s.flush()
        s.add(AntwoordBron(antwoord_id=a.id, bron_id=b.id))
        wid, aid, bid = w.id, a.id, b.id
        s.commit()
    try:
        slug = "/vragen/eigendomsoverdracht-roerende-zaken"
        for pad in (f"/stelsels/US-ME/wet/{wid}", slug + "/export.md", slug + "/print", slug + "/synopsisblad?stelsels=NL,US-ME",
                    slug + "?stelsels=NL,US-ME", f"/bronnen/{bid}", f"/stelsels/US-ME/wet/{wid}?artikel=2-104"):
            r = client.get(pad)
            assert r.status_code == 200 and _ME_EIS in r.text, pad
        assert _ME_EIS not in client.get(slug + "/synopsisblad?stelsels=NL,DE").text
        client.post("/leren/nieuw", data={"lijst": "nieuw", "nieuwe_lijst": "Maine-proef", "stelsel": "US-ME", "nummer": "2-104", "wet": "ME UCC 2", "soort": "artikel"})
        with database.session() as s:
            lijst = s.query(Leerlijst).filter_by(naam="Maine-proef").one().id
        assert client.get(f"/leren/{lijst}/export.md").text.count(_ME_EIS) == 1
    finally:
        with database.session() as s:
            if lijst := s.query(Leerlijst).filter_by(naam="Maine-proef").first():
                s.delete(lijst)
            s.delete(s.get(Antwoord, aid))
            s.flush()
            s.delete(s.get(Bron, bid))
            s.delete(s.get(Wettekst, wid))
            s.commit()


def test_virginia_wacht_op_de_voorwaarden():
    assert not [w for w in register.WETTEN if w.stelsel == "US-VA"]
    assert bronnen_wereld.status(bronnen_wereld.per_code()["US-VA"]) == "gepland"


@pytest.mark.parametrize("bron, stelsel, nummer, wet", [
    ("§ 2.201 TX UCC 2", "US-TX", "2.201", "TX UCC 2"),
    ("§ 36-2-201 SC UCC 2", "US-SC", "36-2-201", "SC UCC 2"),
    ("§ 26-1-1.5-2 IN UCC", "US-IN", "26-1-1.5-2", "IN UCC"),
    ("§ 42a-2-201 CT UCC 2", "US-CT", "42a-2-201", "CT UCC 2"),
    ("§ 42-110b CUTPA", "US-CT", "42-110b", "CUTPA"),
    ("§ 4-2-201 CO UCC 2", "US-CO", "4-2-201", "CO UCC 2"),
    ("§ 7-80-700.3 CO LLC", "US-CO", "7-80-700.3", "CO LLC"),
    ("§ 336.2-201 MN UCC 2", "US-MN", "336.2-201", "MN UCC 2"),
    ("§ 325F.69 MN Cons.", "US-MN", "325F.69", "MN Cons."),
    ("§ 57A-2-201 SD UCC 2", "US-SD", "57A-2-201", "SD UCC 2"),
    ("§ 15-2-14.1 SD Lim.", "US-SD", "15-2-14.1", "SD Lim."),
    ("§ 2-201 VT UCC 2", "US-VT", "2-201", "VT UCC 2"),
    ("§ 9-103A VT UCC 9", "US-VT", "9-103A", "VT UCC 9"),
    ("§ 70A-1a-201 UT UCC 1", "US-UT", "70A-1a-201", "UT UCC 1"),
    ("§ 78B-2-307.5 UT Lim.", "US-UT", "78B-2-307.5", "UT Lim."),
    ("§ 10-19.1-00.1 ND Corp.", "US-ND", "10-19.1-00.1", "ND Corp."),
    ("§ 9-03-07 ND Contr. 3", "US-ND", "9-03-07", "ND Contr. 3"),
    ("§ 554.2309 IA UCC 2", "US-IA", "554.2309", "IA UCC 2"),
    ("§ 714H.5 IA Cons.", "US-IA", "714H.5", "IA Cons."),
    ("§ 34.1-9-103A WY UCC 9", "US-WY", "34.1-9-103A", "WY UCC 9"),
    ("§ 1-3-105 WY Lim.", "US-WY", "1-3-105", "WY Lim."),
    ("§ 355.2-201 KY UCC 2", "US-KY", "355.2-201", "KY UCC 2"),
    ("§ 271B.1-200 KY Corp.", "US-KY", "271B.1-200", "KY Corp."),
    ("§ 371.010 KY Form", "US-KY", "371.010", "KY Form"),
    ("§ 490:2-201 HI UCC 2", "US-HI", "490:2-201", "HI UCC 2"),
    ("§ 480-13.3 HI UDAP", "US-HI", "480-13.3", "HI UDAP"),
    ("§ 84-2-201 KS UCC 2", "US-KS", "84-2-201", "KS UCC 2"),
    ("§ 17-76,100 KS LLC", "US-KS", "17-76,100", "KS LLC"),
    ("§ 2-201 MD UCC 2", "US-MD", "2-201", "MD UCC 2"),
    ("§ 4A-12A-01 MD LLC", "US-MD", "4A-12A-01", "MD LLC"),
    ("§ 13-101.1 MD CPA", "US-MD", "13-101.1", "MD CPA"),
    ("§ 62A.2-201 WA UCC 2", "US-WA", "62A.2-201", "WA UCC 2"),
    ("§ 62A.9A-102 WA UCC 9A", "US-WA", "62A.9A-102", "WA UCC 9A"),
    ("§ 23B.01.400 WA Corp.", "US-WA", "23B.01.400", "WA Corp."),
    ("§ 400.2-201 MO UCC 2", "US-MO", "400.2-201", "MO UCC 2"),
    ("§ 407.020 MO Merch.", "US-MO", "407.020", "MO Merch."),
    ("§ 28:2-201 DC UCC 2", "US-DC", "28:2-201", "DC UCC 2"),
    ("§ 28:9-105A DC UCC 9", "US-DC", "28:9-105A", "DC UCC 9"),
    ("§ 28-3904 DC CPPA", "US-DC", "28-3904", "DC CPPA"),
    ("§ 8.2-201 VA UCC 2", "US-VA", "8.2-201", "VA UCC 2"),
    ("§ 8.9A-102 VA UCC 9", "US-VA", "8.9A-102", "VA UCC 9"),
    ("§ 13.1-722.12 VA Corp.", "US-VA", "13.1-722.12", "VA Corp."),
    ("§ 46-2-201 WV UCC 2", "US-WV", "46-2-201", "WV UCC 2"),
    ("§ 31D-14-1422 WV Corp.", "US-WV", "31D-14-1422", "WV Corp."),
    ("§ 55-2-6a WV Lim.", "US-WV", "55-2-6a", "WV Lim."),
    ("§ 2-725 ME UCC 2", "US-ME", "2-725", "ME UCC 2"),
    ("§ 752-A ME Lim.", "US-ME", "752-A", "ME Lim."),
    ("§ 30-9A-102 MT UCC 9A", "US-MT", "30-9A-102", "MT UCC 9A"),
    ("§ 27-2-202 MT Lim.", "US-MT", "27-2-202", "MT Lim."),
    ("§ 2451a VT Cons.", "US-VT", "2451a", "VT Cons.")])
def test_verwijzingen(bron, stelsel, nummer, wet):
    assert [(r.stelsel, r.nummer, r.wet) for r in herken(bron)] == [(stelsel, nummer, wet)]

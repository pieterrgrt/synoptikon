"""US-TX, US-SC, US-IN, US-CT en US-CO: één importer voor vijf staten (#280), fixtures en inventaris."""
from datetime import date
from pathlib import Path

import httpx
import pytest
from sqlalchemy import delete

from synoptikon import db as database
from synoptikon.importers import Artikel, bronnen_wereld, register, store, us_staten
from synoptikon.importers.http import HOST_TUSSENTIJD
from synoptikon.models import Wettekst
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"
STATEN = ("US-TX", "US-SC", "US-IN", "US-CT", "US-CO")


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


@pytest.mark.parametrize("fout", ["US:BC.2", "TX:2", "SC:36", "IN:26", "CT:742", "CO:4-2/../x", "BC.2"])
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


def test_lokale_import():
    with database.session() as s:
        w = store.sla_op(s, "US-CO", us_staten.parse(_lees("us_co_4_2"), "CO:4-2"), wet="CO UCC 2")
        assert (w.stelsel_code, w.aantal) == ("US-CO", 3)
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "US-CO", Wettekst.wet == "CO UCC 2"))
        s.commit()


def test_register_bronnen_en_inventaris():
    wetten = [w for w in register.WETTEN if w.importer == "us_staten"]
    assert {w.stelsel for w in wetten} == set(STATEN) and len(wetten) == 31
    per = bronnen_wereld.per_code()
    for w in wetten:
        staat, deel = us_staten._splits(w.id)
        assert w.stelsel == "US-" + w.id[:2]
        assert gegevensbronnen.van(staat.urls(deel, 2026)).stelsel == w.stelsel
        assert bronnen_wereld.status(per[w.stelsel]) == "importer"
    assert HOST_TUSSENTIJD["iga.in.gov"] == 5.0


@pytest.mark.parametrize("bron, stelsel, nummer, wet", [
    ("§ 2.201 TX UCC 2", "US-TX", "2.201", "TX UCC 2"),
    ("§ 36-2-201 SC UCC 2", "US-SC", "36-2-201", "SC UCC 2"),
    ("§ 26-1-1.5-2 IN UCC", "US-IN", "26-1-1.5-2", "IN UCC"),
    ("§ 42a-2-201 CT UCC 2", "US-CT", "42a-2-201", "CT UCC 2"),
    ("§ 42-110b CUTPA", "US-CT", "42-110b", "CUTPA"),
    ("§ 4-2-201 CO UCC 2", "US-CO", "4-2-201", "CO UCC 2"),
    ("§ 7-80-700.3 CO LLC", "US-CO", "7-80-700.3", "CO LLC")])
def test_verwijzingen(bron, stelsel, nummer, wet):
    assert [(r.stelsel, r.nummer, r.wet) for r in herken(bron)] == [(stelsel, nummer, wet)]

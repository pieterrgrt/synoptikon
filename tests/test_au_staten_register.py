"""AU-QLD, AU-TAS, AU-WA en AU-NT: lijst van geldende Acts, dekking, nachtronde en wat de parsers eerder misten (#513)."""
import json

import pytest
from sqlalchemy import delete, select

from synoptikon import db as database
from synoptikon.importers import Artikel, Geparseerd, ImportOvergeslagen, au_staten_register as lijst, bijwerken, legislation_qld, legnt, legsa, legtas, legwa, ruimte
from synoptikon.models import Wettekst
from synoptikon.services import dekking, gegevensbronnen

STATEN = ("AU-QLD", "AU-TAS", "AU-WA", "AU-NT", "AU-SA")


@pytest.fixture
def klein(monkeypatch):
    monkeypatch.setattr(lijst, "MINSTENS", dict.fromkeys(STATEN, 1))


def _rij(i):
    return {"id": {"__type__": "UniString", "__value__": i}}


def test_qld_en_tas_pagineren_per_eeuw(klein, monkeypatch):
    monkeypatch.setattr(lijst, "PAGINA", 2)
    bladen = {("1", 1): [_rij("act-1974-075"), _rij("act-1995-lra")], ("1", 3): _rij("act-1896-006"), ("2", 1): []}
    vragen = []

    def haal(url, params):
        vragen.append((url, params))
        eeuw = "1" if "Year=1?" in params["expression"] else "2"
        return {"data": bladen[eeuw, params["start"]]}

    assert lijst.geldende_acts("AU-QLD", haal) == {"act-1974-075", "act-1995-lra", "act-1896-006"}
    assert [p["start"] for _, p in vragen] == [1, 3, 1]
    assert all("Repealed=N" in p["expression"] and "PitValid=@pointInTime(" in p["expression"] for _, p in vragen)
    lijst.geldende_acts("AU-TAS", haal)
    assert vragen[-1][0].startswith("https://www.legislation.tas.gov.au/") and "Amending<>pure" in vragen[-1][1]["expression"]


def test_wa_lijst_per_letter(klein):
    paginas = {"a": "<tr><td><a href='law_a1.html&amp;view=consolidated' class='citation alive'>Aboriginal Affairs Act 1972</a></td></tr>",
               "s": "<tr><td><a href='law_a726.html&amp;view=consolidated'>Sale of Goods Act 1895</a></td></tr><a href='law_s99.html'>regels</a>"}
    gezien = []

    def haal(url):
        gezien.append(url)
        return paginas.get(url.rsplit("_", 1)[-1][0], "")

    assert lijst.geldende_acts("AU-WA", haal) == {"a1", "a726"}
    assert len(gezien) == 26


def test_nt_lijst_zonder_wat_geen_act_is(klein):
    pagina = ('<a href="/en/Legislation/SALE-OF-GOODS-ACT-1972">Sale of Goods Act 1972</a>'
              '<a href="/en/Legislation/ADMINISTRATIVE-ARRANGEMENTS-ORDER">Administrative Arrangements Order</a>'
              '<a href="/en/LegislationPortal/Acts">Acts</a>')
    assert lijst.geldende_acts("AU-NT", lambda url: pagina) == {"sale-of-goods-act-1972"}


def test_te_korte_lijst_is_een_fout():
    with pytest.raises(RuntimeError, match="verwacht minstens"):
        lijst.geldende_acts("AU-NT", lambda url: "<html>onderhoud</html>")


def test_nieuwste_eerst(monkeypatch):
    monkeypatch.setattr(lijst, "geldende_acts", lambda st: {"act-1896-006", "act-2024-001", "act-1995-lra"})
    assert lijst.aan_te_vullen("AU-QLD") == ["act-2024-001", "act-1995-lra", "act-1896-006"]


@pytest.mark.parametrize("stelsel", STATEN)
def test_dekking_meet_tegen_de_lijst(monkeypatch, stelsel):
    monkeypatch.setattr(lijst, "geldende_acts", lambda st: {f"{st}-1", f"{st}-2"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {f"{st}-1"})
    with database.session() as s:
        r = dekking.meet(s, stelsel)
        assert (r.methode, r.totaal, r.aanwezig, json.loads(r.ontbrekend)) == ("register", 2, 1, [f"{stelsel}-2"])
        s.rollback()


@pytest.mark.parametrize("stelsel,importer,buiten,kern", [
    ("AU-QLD", legislation_qld, "act-2099-001", "act-1896-006"),
    ("AU-TAS", legtas, "act-2099-001", "act-1896-014"),
    ("AU-WA", legwa, "a999999", "a726"),
    ("AU-NT", legnt, "test-act-2099", "sale-of-goods-act-1972"),
    ("AU-SA", legsa, "test-act-2099", "sale-of-goods-act-1895"),
])
def test_nachtronde_haalt_wat_buiten_de_kern_valt(monkeypatch, stelsel, importer, buiten, kern):
    def weg():
        with database.session() as s:
            s.execute(delete(Wettekst).where(Wettekst.stelsel_code == stelsel, Wettekst.wet_id.in_([buiten, kern])))
            s.commit()
        bijwerken._aanvullen_bestand().unlink(missing_ok=True)

    weg()
    gehaald = []

    def haal_op(i, titel=None):
        gehaald.append(i)
        return Geparseerd(wet_id=i, titel="Test Act 2099", versie="2099-01-01", bron_url="https://example.org", ruw=b"x", ruw_extensie="html",
                          artikelen=[Artikel(nummer="1", tekst="This Act may be cited as the Test Act 2099.")])

    monkeypatch.setattr(lijst, "geldende_acts", lambda st: {buiten, kern})
    monkeypatch.setattr(importer, "haal_op", haal_op)
    monkeypatch.setattr(ruimte, "controleer", lambda: None)
    monkeypatch.setattr(ruimte, "data_gb", lambda: 1.0)
    bijwerken.Ronde(database.session_factory(), bronnen=["aanvullen"], stelsels=[stelsel], melder=lambda t: None).draai()
    assert gehaald == [buiten]  # de kernwet loopt via `register`
    with database.session() as s:
        assert s.scalars(select(Wettekst).where(Wettekst.stelsel_code == stelsel, Wettekst.wet_id == buiten)).one()
    weg()


def test_ids_zonder_gewoon_nummer():
    assert legislation_qld._id("act-1995-lra") == "act-1995-lra"
    assert legtas._id("act-2011-48A") == "act-2011-48A"
    for importer, fout in ((legislation_qld, "act-1995-../x"), (legtas, "act-2011-48a/x")):
        with pytest.raises(ValueError):
            importer._id(fout)


def test_qld_hergebruikt_nummer_alleen_de_geldende_section():
    def sectie(nr, kop, tekst):
        return f'<P class="HeadingParagraph"><B class="HeadingStyle">{nr}</B><span class="HeadingName">{kop}</span></P><p>{tekst}</p>'

    h = ('<h1 class="title">Test Act 2006</h1><div id="fragview">' + sectie("392", "[Expired]", "") + sectie("393", "[Expired]", "")
         + sectie("393", "Confidential information", "This section applies.") + '<div id="push"></div>')
    g = legislation_qld.parse(h.encode(), "act-2006-012")
    assert [(a.nummer, a.opschrift) for a in g.artikelen] == [("392", "[Expired]"), ("393", "Confidential information")]


def test_tas_leest_door_na_een_strafbepaling_en_een_tabel():
    h = ('<div class="content"><span class=\'TopHeadingSpan\'>Juries Act 2003</span>'
         '<P class="HeadingParagraph"><B>20.</B> <B>Jury list</B></P><BLOCKQUOTE class="Paragraph">(4B) A person must not fail to comply.'
         '<DIV class="Paragraph">Penalty: Fine not exceeding 30 penalty units.</DIV></BLOCKQUOTE>'
         '<BLOCKQUOTE class="Paragraph">(5) The Sheriff may amend a jury list.</BLOCKQUOTE>'
         '<div class="table-responsive"><table><tr><td>Column 1</td><td>Column 2</td></tr></table></div>'
         '<BLOCKQUOTE class="Paragraph">(6) A jury list has effect.</BLOCKQUOTE>'
         '<blockquote class="PartHeadingParagraph">SCHEDULE 1 - Persons</blockquote><P>Bijlage</P>'
         '</div><div id="push"></div><footer>You are directed to a disclaimer</footer>')
    (a,) = legtas.parse(h.encode(), "act-2003-048").artikelen
    assert a.tekst.split("\n\n") == ["(4B) A person must not fail to comply.", "Penalty: Fine not exceeding 30 penalty units.",
                                     "(5) The Sheriff may amend a jury list.", "Column 1", "Column 2", "(6) A jury list has effect."]


def test_tas_geciteerde_section_is_geen_eigen_artikel():
    def sectie(anker, nr, tekst):
        return f'<P class="HeadingParagraph"><a name="{anker}"></a><B>{nr}.</B> <B>Kop</B></P><BLOCKQUOTE>{tekst}</BLOCKQUOTE>'

    h = ('<div class="content">' + sectie("GS1@EN", "1", "Na section 5 komt:") + sectie("GS1@Je@GS5A@EN", "5A", "Ingevoegd.")
         + sectie("GS2@EN", "2", "Slot.") + sectie("JS1@Ja6@GC1@Je@GS162A@EN", "162A", "Bijlage.") + "</div>")
    a = legtas.parse(h.encode(), "act-2011-002").artikelen
    assert [(x.nummer, x.tekst) for x in a] == [("1", "Na section 5 komt:\n\n5A. Kop\n\nIngevoegd."), ("2", "Slot.")]


def test_tas_sections_van_een_bijlage_zoals_het_criminal_code():
    def sectie(anker, nr):
        return f'<P class="HeadingParagraph"><a name="{anker}"></a><B>{nr}.</B> <B>Kop</B></P><BLOCKQUOTE>Tekst {nr}.</BLOCKQUOTE>'

    def kop(anker, tekst):
        return f'<blockquote class="PartHeadingParagraph"><a name="{anker}"></a><b>{tekst}</b></blockquote>'

    h = ('<div class="content">' + sectie("GS1@EN", "1") + kop("JS1@EN", "SCHEDULE 1") + kop("JS1@HPI@EN", "PART I - Introductory")
         + sectie("JS1@GS1@EN", "1") + sectie("JS1@GS1A@EN", "1A") + "</div>")
    a = legtas.parse(h.encode(), "act-1924-069").artikelen
    assert [(x.nummer, x.pad) for x in a] == [("1", None), ("Sch 1 s 1", "SCHEDULE 1 › PART I - Introductory"),
                                              ("Sch 1 s 1A", "SCHEDULE 1 › PART I - Introductory")]


def test_qld_sections_van_een_bijlage_zoals_het_criminal_code():
    def sectie(anker, nr):
        return f'<P class="HeadingParagraph"><a name="{anker}"></a><B class="HeadingStyle">{nr}</B><span class="HeadingName">Kop</span></P><p>Tekst.</p>'

    def kop(soort, anker, tekst):
        return f'<p class="{soort}HeadingParagraph"><a name="{anker}"></a>{tekst}</p>'

    h = ('<div id="fragview">' + sectie("sec.1", "1") + kop("Schedule", "sch.1", "Schedule 1 The Criminal Code") + kop("Part", "sch.1-pt.1", "Part 1")
         + kop("Chapter", "sch.1-pt.1-ch.1", "Chapter 1") + sectie("sch.1-sec.1", "1") + kop("Chapter", "sch.1-pt.1-ch.2", "Chapter 2")
         + sectie("sch.1-sec.2", "2") + sectie("sch.1-sec.1-oc.2", "1")
         + '<P class="HeadingParagraph"><a name="sch.1-sec"></a><span class="HeadingName">Punishment</span></P><p>Life.</p>'
         + kop("Schedule", "sch.2", "Attachment 2 Oaths") + '<P class="HeadingParagraph"><a name="sch.2-sec-oc.1"></a>Oath</P><p>I swear.</p>' + '<div id="push"></div>')
    a = legislation_qld.parse(h.encode(), "act-1899-009").artikelen
    assert [(x.nummer, x.pad) for x in a] == [("1", None), ("Sch 1 s 1", "Schedule 1 The Criminal Code › Part 1 › Chapter 1"),
                                              ("Sch 1 s 2", "Schedule 1 The Criminal Code › Part 1 › Chapter 2"), ("Att 2", "Attachment 2 Oaths")]
    # clausules en koppen zonder eigen nummer blijven bij het artikel waar ze onder staan
    assert [x.tekst for x in a] == ["Tekst.", "Tekst.", "Tekst.\n1 Kop\nTekst.\nPunishment\nLife.", "Oath\nI swear."]


def test_wa_definities_straf_en_tabel_horen_bij_de_tekst_en_een_bijlage_niet():
    def p(klasse, tekst):
        return f"<p class={klasse}>{tekst}</p>"

    h = "<body>" + "".join([
        p("TOC8", "1.Short title"), p("Heading5", "4.Terms used"), p("Defstart", "axle group means —"), p("Defpara", "(a) a single axle group; or"),
        p("Defsubpara", "(i) two axles;"), p("Penstart", "Penalty: a fine of $2 500."), p("TableNAm", "24 PU"), p("Footnotesection", "[Section 4 amended]"),
        p("Ednotesection", "[5.Deleted]"), p("yScheduleHeading", "Schedule 1"), p("Normal", "J.D. STEWART"), p("nHeading2", "Notes"), p("Normal", "na de tekst")])
    (a,) = legwa.parse(h.encode(), "a1").artikelen
    assert a.tekst.split("\n\n") == ["axle group means —", "    (a) a single axle group; or", "        (i) two axles;",
                                     "Penalty: a fine of $2 500.", "24 PU"]


def test_licenties_zijn_nagelezen():
    for host in ("www.legislation.qld.gov.au", "www.legislation.tas.gov.au", "www.legislation.wa.gov.au", "legislation.sa.gov.au"):
        b = gegevensbronnen.van(f"https://{host}/x")
        assert b.licentie.startswith("CC BY 4.0") and b.hergebruik == "open"


def _sa_rij(pad, titel, rest=""):
    return (f'<tr><td><a href="https://www.legislation.sa.gov.au/s/redirect?x=1" '
            f'title="https://www.legislation.sa.gov.au/lz?path=/c/a/{pad}">\n  {titel}\n </a>{rest}</td></tr>')


def test_sa_lijst_zonder_ceased_en_wijzigingswetten(klein):
    s = _sa_rij("sale%20of%20goods%20act%201895", "Sale of Goods Act 1895")
    s += _sa_rij("salaries%20adjustment%20(public%20offices)%20act%201976", "Salaries Adjustment (Public Offices) Act 1976")
    s += _sa_rij("sale%20of%20fruit%20act%201915", "Sale of Fruit Act 1915", "&nbsp;-&nbsp;Ceased")
    s += _sa_rij("statutes%20amendment%20(advisory%20panels%20repeal)%20act%202008", "Statutes Amendment (Advisory Panels Repeal) Act 2008")
    s += _sa_rij("seeds%20act%20repeal%20act%202002", "Seeds Act Repeal Act 2002")
    s += _sa_rij("the%20settled%20estates%20act%20amendment%20act%201889", "The Settled Estates Act Amendment Act 1889")
    s += _sa_rij("children%27s%20protection%20act%201993", "Children's Protection Act 1993", "&nbsp;-&nbsp;Act of limited application")
    gezien = []

    def haal(url):
        gezien.append(url)
        return s if url.endswith("=S") else ""

    assert lijst.geldende_acts("AU-SA", haal) == {"sale-of-goods-act-1895", "salaries-adjustment-public-offices-act-1976",
                                                  "the-settled-estates-act-amendment-act-1889", "childrens-protection-act-1993"}
    assert len(gezien) == 26 and all(u.startswith("https://www.legislation.sa.gov.au/legislation/acts/consolidated?") for u in gezien)
    assert legsa.PADEN["salaries-adjustment-public-offices-act-1976"] == "salaries%20adjustment%20(public%20offices)%20act%201976"


def test_sa_haal_op_gebruikt_het_pad_uit_de_lijst(monkeypatch):
    opgehaald = []

    class Antwoord:
        def __init__(self, tekst="", content=b""):
            self.text, self.content = tekst, content

        def raise_for_status(self):
            pass

    class Client:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get(self, url, **kw):
            opgehaald.append(url)
            return Antwoord('<a href="/_legislation-documents/lz/c/a/salaries-adjustment-public-offices-act-1976/current/1976.37.auth.pdf">pdf</a>'
                            if "lz?path" in url else "", b"%PDF")

    monkeypatch.setattr(legsa, "client", lambda **kw: Client())
    monkeypatch.setattr(legsa, "parse", lambda data, wet_id, bron_url, titel: (wet_id, bron_url))
    monkeypatch.setitem(legsa.PADEN, "salaries-adjustment-public-offices-act-1976", "salaries%20adjustment%20(public%20offices)%20act%201976")
    legsa.haal_op("salaries-adjustment-public-offices-act-1976")
    assert opgehaald == ["https://legislation.sa.gov.au/lz?path=/c/a/salaries%20adjustment%20(public%20offices)%20act%201976",
                         "https://www.legislation.sa.gov.au/_legislation-documents/lz/c/a/salaries-adjustment-public-offices-act-1976/current/1976.37.auth.pdf"]


def test_sa_wijzigingswet_zonder_pdf_heeft_geen_tekst(monkeypatch):
    class Client:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get(self, url, **kw):
            class A:
                text = '<a href="/lz/c/a/x-act-1889/principalamending.htm">x</a> <a href="/lz/c/a/x-act-1889/see.htm">y</a>'

                def raise_for_status(self):
                    pass
            return A()

    monkeypatch.setattr(legsa, "client", lambda **kw: Client())
    with pytest.raises(ImportOvergeslagen, match="de bron geeft geen tekst"):
        legsa.haal_op("the-settled-estates-act-amendment-act-1889")


def test_sa_wachttijd_volgt_robots_txt():
    from synoptikon.importers import http

    assert http._tussentijd("legislation.sa.gov.au") >= 10 and http._tussentijd("www.legislation.sa.gov.au") >= 10

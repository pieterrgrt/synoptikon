"""UNCITRAL (#81): pdf-import, vast register, bronnen en dekking."""
import io


def _pdf(*paginas):
    """Een kleine pdf; per regel (tekst, letter) met R gewoon, I cursief, K klein (voetnoot)."""
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    w = PdfWriter()
    fonts = DictionaryObject()
    for naam, basis in (("/R", "/Times-Roman"), ("/I", "/Times-Italic")):
        fonts[NameObject(naam)] = w._add_object(DictionaryObject({
            NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject(basis), NameObject("/Encoding"): NameObject("/WinAnsiEncoding")}))
    for regels in paginas:
        pagina = w.add_blank_page(width=500, height=800)
        pagina[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): fonts})
        inhoud, y = [], 780
        for tekst, letter in regels:
            corps, font = (7, "R") if letter == "K" else (11, letter)
            veilig = tekst.replace("(", "\\(").replace(")", "\\)")
            inhoud.append(f"BT /{font} {corps} Tf 1 0 0 1 20 {y} Tm ({veilig}) Tj ET")
            y -= 15
        stroom = DecodedStreamObject()
        stroom.set_data("\n".join(inhoud).encode("cp1252"))
        pagina[NameObject("/Contents")] = w._add_object(stroom)
    uit = io.BytesIO()
    w.write(uit)
    return uit.getvalue()


INHOUD = [("Contents", "I"), ("Article 1. Scope . . . . . 3", "R"), ("Article 2. Definitions . . . . . 4", "R"), ("Resolution adopted by the General Assembly", "R"),
          ("Recalling its earlier resolution, the Assembly decides as follows.", "R")]
TEKST = [("United Nations Convention 3", "K"), ("CHAPTER I. GENERAL", "R"), ("PROVISIONS", "R"), ("Article 1. Scope of the", "I"), ("Convention", "I"),
         ("1. This Convention applies to con-", "R"), ("tracts between parties in different States:", "R"), ("(a) when both are Contracting States; or", "R"),
         ("(b) when the rules lead to that law.", "R"), ("* A footnote.", "K"), ("17", "R"),
         ("CHAPTER II. OTHER RULES", "R"), ("Article 2 bis. Definitions", "I"), ("Option A", "I"), ("Words have the meaning of", "R"),
         ("Article 1 of this Convention.", "R"), ("Option B", "I"), ("Words have no meaning.", "R"), ("DONE at Vienna, this day.", "R")]
TOELICHTING = [("Explanatory note", "I"), ("Article 1. Scope of the Convention", "I"), ("This long comment is not the text of the Convention, but explains it.", "R")]


def test_uncitral_leest_de_tekst_en_niet_de_inhoudsopgave_of_de_toelichting():
    from synoptikon.importers import uncitral

    g = uncitral.parse(_pdf(INHOUD, TEKST, TOELICHTING), "cisg", titel="CISG")

    assert (g.wet_id, g.titel, g.versie, g.stijl, g.ruw_extensie) == ("cisg", "CISG", "1980-04-11", "Art", "pdf")
    assert [a.nummer for a in g.artikelen] == ["1", "2 bis"]
    een, twee = g.artikelen
    assert (een.opschrift, een.pad) == ("Scope of the Convention", "CHAPTER I. GENERAL PROVISIONS")
    assert een.tekst.split("\n\n") == ["1. This Convention applies to contracts between parties in different States:",
                                       "(a) when both are Contracting States; or", "(b) when the rules lead to that law."]
    assert (twee.opschrift, twee.pad) == ("Definitions", "CHAPTER II. OTHER RULES")
    # "Article 1" midden in een zin opent geen artikel; varianten blijven bij elkaar
    assert twee.tekst.split("\n\n") == ["Option A", "Words have the meaning of Article 1 of this Convention.", "Option B", "Words have no meaning."]


def _lees(*regels):
    from synoptikon.importers import uncitral
    return uncitral.lees([(t, {"I": uncitral.KOP, "B": uncitral.BEGIN, "R": ""}[letter]) for t, letter in regels])


def test_uncitral_regeling_in_een_artikel_krijgt_eigen_nummers():
    a = _lees(("Article 1. Scope", "I"), ("This Law applies.", "R"), ("Article 2. The Registry", "I"), ("A registry is established.", "R"),
              ("Model Registry Provisions", "I"), ("Article 1. Definitions", "I"), ("Registry means the registry.", "R"),
              ("Chapter V. Priority", "I"), ("Article 3. Priority", "I"), ("The first has priority.", "R"))
    assert [x.nummer for x in a] == ["1", "2", "MRP 1", "3"]
    assert a[1].tekst == "A registry is established." and a[3].pad == "Chapter V. Priority"


def test_uncitral_invulplek_in_het_opschrift_en_tweede_variant():
    a = _lees(("Article 1. Authorization of [insert the title", "I"), ("under the law] to act", "R"),
              ("A body is authorized.", "R"), ("Option I", "I"), ("Article 2. Form", "I"), ("In writing.", "R"),
              ("Option II", "I"), ("Article 2. Definition", "I"), ("An agreement.", "R"))
    assert a[0].opschrift == "Authorization of [insert the title under the law] to act" and a[0].tekst == "A body is authorized."
    assert [x.nummer for x in a] == ["1", "2"]
    assert a[1].tekst.split("\n\n") == ["Option I", "In writing.", "Option II · Definition", "An agreement."]


def test_uncitral_herstelt_bekende_fouten_in_de_tekstlaag():
    from synoptikon.importers.uncitral import _herstel, _herstel_regel

    ny = "new-york-convention"
    regels = [". 1 .. Each. Contracting. State. shall,. if. asked,. act.", ". on. the. basis. of. reciprocity..", ". declare. that. it. is. legal ..It. may. also..", ". withdraw.."]
    assert _herstel(" ".join(_herstel_regel(r, ny) for r in regels), ny) == \
        "1. Each Contracting State shall, if asked, act on the basis of reciprocity declare that it is legal. It may also withdraw."
    assert _herstel("the specifed feld and the identifer certifcate, benefts", "model-secured-transactions") == \
        "the specified field and the identifier certificate, benefits"
    goed = "different from life, before the fee is satisfied after transfer"
    assert _herstel(goed, "model-secured-transactions") == goed
    assert _herstel("F or the purposes of this, w ithout more", "rotterdam-rules") == "For the purposes of this, without more"


def test_uncitral_koppelteken_nootverwijzing_en_dubbele_letters():
    from synoptikon.importers.uncitral import _lijm, _schoon

    assert _lijm("a foreign non-", "main proceeding") == "a foreign non-main proceeding"
    assert _lijm("the insol-", "vency") == "the insolvency"
    assert _schoon("commercial**** activities [by the State];2") == "commercial activities [by the State];"
    a = _lees(("Article 1. Definitions", "I"), ("In this Law:", "R"), (_schoon("( f) First;"), "R"), ("(aa) Second.", "R"))
    assert a[0].tekst.split("\n\n") == ["In this Law:", "(f) First;", "(aa) Second."]


def test_uncitral_haal_op_kiest_engelse_pdf(monkeypatch):
    from synoptikon.importers import uncitral

    pagina = uncitral.BASIS + uncitral.PADEN["cisg"]
    gezien = []

    def haal(url):
        gezien.append(url)
        if url == pagina:
            return (
                b'<a href="/files/en/cisg_digest_2016.pdf">Digest: tekst met rechtspraak</a>'
                b'<a href="/files/19-09951_f.pdf">Frans</a>'
                b'<a href="/files/19-09951_e_ebook.pdf">Engels</a>'
            )
        if url.endswith("/files/19-09951_e_ebook.pdf"):
            return _pdf(INHOUD, TEKST)
        raise AssertionError(url)

    monkeypatch.setattr(uncitral, "_haal", haal)
    g = uncitral.haal_op("cisg", titel="CISG")

    assert g.bron_url.endswith("/files/19-09951_e_ebook.pdf")
    assert [a.nummer for a in g.artikelen] == ["1", "2 bis"]
    assert gezien == [pagina, uncitral.BASIS + "/files/19-09951_e_ebook.pdf"]


def test_uncitral_register_heeft_dertien_tekstinstrumenten():
    from synoptikon.importers import register

    regels = [w for w in register.WETTEN if w.stelsel == "UNCITRAL"]
    assert len(regels) == 13
    assert sum(1 for w in regels if w.id.startswith("model-")) == 6
    assert {w.id for w in regels} >= {
        "cisg", "limitation", "electronic-communications", "rotterdam-rules",
        "new-york-convention", "singapore-mediation", "judicial-sale-ships",
    }
    assert all(w.importer == "uncitral" for w in regels)


def test_uncitral_dekking_met_register():
    from synoptikon.db import session
    from synoptikon.services import dekking

    with session() as s:
        r = dekking.meet(s, "UNCITRAL")
        assert (r.methode, r.totaal) == ("register", 13)
        assert "zonder" in r.bron
        s.rollback()


def test_uncitral_bron_en_inventaris():
    from synoptikon.importers import bronnen_wereld
    from synoptikon.services import gegevensbronnen

    b = gegevensbronnen.van("https://uncitral.un.org/en/texts/salegoods/conventions/sale_of_goods/cisg")
    assert b is not None
    assert (b.stelsel, b.hergebruik, b.geverifieerd) == ("UNCITRAL", "nee", True)
    assert gegevensbronnen.mag_importeren("https://uncitral.un.org/en/texts")
    assert not gegevensbronnen.mag_importeren("https://uncitral.un.org/en/texts", commercieel=True)
    s = bronnen_wereld.per_code()["UNCITRAL"]
    assert bronnen_wereld.status(s) == "importer" and s.bron == "uncitral.un.org texts"

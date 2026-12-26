"""MC en MO: importers op een klein stuk pagina (geen netwerk), registerregels, bronnen en citeerregels (#62)."""
from synoptikon.importers import bronnen_wereld, legimonaco, macau, register
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken, sleutel

MC = """<html><body><i data-l10n-date="2025-09-30">30 septembre 2025</i>
<section class="section legContainer"><h2 class="section_ti "><span class="title_co"><span class="title_text">Livre I*[2]</span>
<span class="title_tools"><button>Copier</button></span></span></h2><div class="section_co ">
<section class="section art" data-title="Article 1"><h3 class="section_ti ">Article 1</h3><div class="section_co ">
<aside class="histo"><p>Loi n° 803</p></aside><div class="text "><p>Les lois acquièrent
force*[1].</p><p>Second alinéa.</p></div></div></section>
<section class="section art" data-title="Article 8"><div class="section_co "><p>Abrogé par la loi n° 1.155.</p></div></section>
<section class="section art" data-title="Article 4 bis"><div class="section_co "><div class="text "><p>Bis.</p></div></div></section>
<section class="section art" data-title="Article 410-21°"><div class="section_co "><div class="text "><p>Texte.</p></div></div></section>
</div></section></body></html>"""

MO = """<html><body><h2>CÓDIGO CIVIL</h2><h2><a name="l1">LIVRO I</a></h2><h2>PARTE GERAL</h2>
<h3><a name="a1">Artigo 1.º</a></h3><h3>(Fontes imediatas)</h3><p>1. São fontes imediatas do direito as leis.</p>
<p>2. Consideram-se leis.*</p><p><font color="#FF0000"><b>* Alterado - Consulte também: </b></font><a>Lei n.º 19/2024</a></p>
<h3><a>Artigo 2.º a Artigo 3.º</a><font><b>*</b></font></h3><p><b>* Revogado - Consulte também: </b><a>Lei n.º 14/2017</a></p>
<h3><a>Artigo 937.º-A</a></h3><h3>(Âmbito)</h3><p>Texto.</p><hr><h3><a href="default.asp">[ ^ ]</a></h3><p>Rodapé.</p>
</body></html>"""


def test_monaco_artikelen_pad_en_versie():
    g = legimonaco.parse(MC.encode(), "code-civil", titel="Code civil (Monaco)")
    assert [a.nummer for a in g.artikelen] == ["1", "4bis", "410-21"] and g.versie == "2025-09-30"
    assert g.artikelen[0].tekst == "Les lois acquièrent force.\n\nSecond alinéa." and g.artikelen[0].pad == "Livre I"


def test_macau_zonder_noten_en_ingetrokken_artikelen():
    g = macau.parse(MO.encode("cp1252"), "99/31/codcivpt/codciv0001")
    a, b = g.artikelen
    assert (a.nummer, a.opschrift, a.pad) == ("1", "Fontes imediatas", "LIVRO I — PARTE GERAL")
    assert a.tekst == "1. São fontes imediatas do direito as leis.\n\n2. Consideram-se leis."
    assert (b.nummer, b.tekst) == ("937-A", "Texto.")
    assert g.versie == "gewijzigd t/m Lei n.º 19/2024"


def test_monegaskische_nummers_worden_niet_afgekapt():
    for nummer in ("77-2-1", "410-4-1", "410-21", "4bis", "22 ancien"):
        assert [r.nummer for r in herken(f"art. {nummer} CCMC")] == [nummer], nummer
        assert sleutel("MC", nummer) is not None, nummer


def test_register_bron_inventaris_en_citeerregel():
    for stelsel, importer in (("MC", "legimonaco"), ("MO", "macau")):
        assert {w.importer for w in register.WETTEN if w.stelsel == stelsel} == {importer}
        assert any(b.stelsel == stelsel for b in gegevensbronnen.BRONNEN)
        assert bronnen_wereld.status(bronnen_wereld.per_code()[stelsel]) == "importer"
    assert [(r.stelsel, r.nummer) for r in herken("art. 1229 CCMC")] == [("MC", "1229")]
    assert [(r.stelsel, r.nummer) for r in herken("art. 937-A CCM")] == [("MO", "937-A")]
    for code in ("SM", "CA-MB", "CA-SK"):
        assert bronnen_wereld.status(bronnen_wereld.per_code()[code]) == "geen_bron"


def test_monaco_adressen_van_code_wet_en_grondwet():
    assert legimonaco.adres("code-civil") == "https://legimonaco.mc/code/code-civil/"
    assert legimonaco.adres("tnc/loi/2024/12-03-1.565") == "https://legimonaco.mc/tnc/loi/2024/12-03-1.565/"
    assert [legimonaco._nummer(n) for n in ("1er", "O.524-4", "L. 110-1", "11")] == ["1", "O. 524-4", "L. 110-1", "11"]
    assert legimonaco.adres("constitution") == "https://legimonaco.mc/constitution/"
    assert [(r.stelsel, r.wet, r.nummer) for r in herken("art. L. 110-1 CMerMC")] == [("MC", "CMerMC", "L. 110-1")]
    assert [(r.stelsel, r.wet, r.nummer) for r in herken("art. 12 CDIPMC")] == [("MC", "CDIPMC", "12")]

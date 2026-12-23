"""LC: Revised Laws of Saint Lucia (#311), fixtures zonder netwerk."""
from pathlib import Path

from synoptikon import db as database
from synoptikon.importers import bronnen_wereld, laws_lc, register
from synoptikon.models import Stelsel
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def test_beide_paginavormen():
    paginas = [(FIX / f).read_text() for f in ("lc_sectie_kort.html", "lc_hoofdstuk_kort.html")]
    g = laws_lc.parse(paginas, "civil-code-of-saint-lucia")
    assert [(a.nummer, a.opschrift) for a in g.artikelen] == [("1", "Short title"), ("23", None)]
    assert g.artikelen[1].pad == "CHAPTER SECOND THE LOSS OF CIVIL RIGHTS"
    assert g.versie == "2023-12-31"


def test_opsommingen_en_oudere_nummers_beginnen_geen_artikel():
    pagina = ('<section id="document"><h3>CHAPTER X</h3><p>989N.   Eerste.</p><p>1.   punt</p><p>990.</p>'
              '<p>(1) Tekst.</p></section>')
    assert [(a.nummer, a.tekst) for a in laws_lc.artikelen([pagina])] == [("989N", "Eerste.\n\n1.   punt".replace("   ", " ")),
                                                                        ("990", "(1) Tekst.")]


def test_inhoudsopgave_zonder_bijlagen_en_regelingen():
    index = "".join(f'<a href="/laws-of-saint-lucia/evidence-act/{p}">x</a>' for p in
                    ("act", "section-1", "schedule-1", "section-2", "subsidiary-legislation", "section-1-01"))
    assert laws_lc.onderdelen(index, "evidence-act") == ["section-1", "section-2"]


def test_register_stelsel_en_verwijzing():
    assert [w.wet for w in register.WETTEN if w.stelsel == "LC"][0] == "CC"
    assert bronnen_wereld.status(bronnen_wereld.per_code()["LC"]) == "importer"
    assert gegevensbronnen.van(laws_lc.BASIS + "x").stelsel == "LC"
    with database.session() as s:
        assert s.get(Stelsel, "LC") is not None
    assert [(r.stelsel, r.nummer) for r in herken("art. 917A CC", "LC")] == [("LC", "917A")]

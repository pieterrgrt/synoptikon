"""Argentinië (#310): parser van argentina.gob.ar, register en citeerwijze."""
from __future__ import annotations

from synoptikon.importers import argentina, bronnen_wereld, register
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken


def _pagina(*alineas: str) -> bytes:
    return ('<article><div class="infoleg-norma-body infoleg-mode-actualizado">'
            + "".join(f"<p>{a}</p>" for a in alineas)
            + "<details><summary>Antecedentes</summary><div><p>ARTICULO 9.- Oude tekst.</p></div></details></div></article>").encode()


def test_codigo_alleen_anexo_i_met_koppen_en_tikfouten_van_de_bron():
    g = argentina.parse(_pagina(
        "ARTICULO 1° — Apruébase el Código.", "ANEXO I", "TITULO PRELIMINAR", "CAPITULO 1", "Derecho",
        "ARTICULO 1°.- Fuentes.", "Segundo párrafo.", "ARTICULO 2,- Interpretación.",
        "<i>(Nota)</i> ARTICULO 3.- Deber.", "ANEXO II", "Artículo 1°.- Habrá sociedad."), argentina.CODIGO)
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3"]
    assert g.artikelen[0].tekst == "Fuentes.\n\nSegundo párrafo."
    assert g.artikelen[0].pad == "TITULO PRELIMINAR › CAPITULO 1: Derecho"
    assert "Oude tekst" not in " ".join(a.tekst for a in g.artikelen)


def test_grondwet_zonder_de_artikelen_van_de_afkondigingswet():
    g = argentina.parse(_pagina(
        "CONSTITUCION DE LA NACION ARGENTINA", "ARTICULO 1º.- Ordénase la publicación.", "CONSTITUCION DE LA NACION ARGENTINA",
        "Artículo 14 bis.- El trabajo.", "Disposiciones Transitorias", "Primera. La Nación."), argentina.GRONDWET)
    assert [(a.nummer, a.tekst) for a in g.artikelen] == [("14 bis", "El trabajo.")]


def test_register_bron_en_citeren_ar():
    assert [(w.wet, w.importer) for w in register.WETTEN if w.stelsel == "AR"] == [(None, "argentina"), ("CN", "argentina"), ("LDC", "argentina")]
    assert bronnen_wereld.status(bronnen_wereld.per_code()["AR"]) == "importer"
    assert bronnen_wereld.status(bronnen_wereld.per_code()["CU"]) == "geen_bron"
    bron = gegevensbronnen.van(argentina.BASIS + argentina.GRONDWET)
    assert bron is not None and bron.stelsel == "AR" and bron.hergebruik == "open"
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("art. 14 bis CN")] == [("AR", "14 bis", "CN")]


def test_parte_general_als_naam_en_quater_zonder_accent():
    g = argentina.parse(_pagina("LIBRO PRIMERO", "PARTE GENERAL", "ARTICULO 10 quáter.- Tekst."), "x/texto")
    assert [(a.nummer, a.pad) for a in g.artikelen] == [("10 quater", "LIBRO PRIMERO: PARTE GENERAL")]

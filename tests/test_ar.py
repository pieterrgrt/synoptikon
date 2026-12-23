"""Argentinië (#310): parser van argentina.gob.ar, register en citeerwijze."""
from __future__ import annotations

from synoptikon.importers import argentina, bronnen_wereld, register
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import citeer, herken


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
    assert [(a.nummer, a.tekst) for a in g.artikelen] == [("14 bis", "El trabajo."), ("transitoria 1", "La Nación.")]


def test_register_bron_en_citeren_ar():
    assert [(w.wet, w.importer) for w in register.WETTEN if w.stelsel == "AR"] == [(None, "argentina"), ("CN", "argentina"), ("LDC", "argentina"), ("LGS", "argentina"), ("CPCCN", "argentina")]
    assert bronnen_wereld.status(bronnen_wereld.per_code()["AR"]) == "importer"
    assert bronnen_wereld.status(bronnen_wereld.per_code()["CO"]) == "geen_bron"
    bron = gegevensbronnen.van(argentina.BASIS + argentina.GRONDWET)
    assert bron is not None and bron.stelsel == "AR" and bron.hergebruik == "open"
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("art. 14 bis CN")] == [("AR", "14 bis", "CN")]


def test_parte_general_als_naam_en_quater_zonder_accent():
    g = argentina.parse(_pagina("LIBRO PRIMERO", "PARTE GENERAL", "ARTICULO 10 quáter.- Tekst."), "x/texto")
    assert [(a.nummer, a.pad) for a in g.artikelen] == [("10 quater", "LIBRO PRIMERO: PARTE GENERAL")]


def test_kopjes_worden_het_opschrift_van_het_volgende_artikel():
    g = argentina.parse(_pagina("CAPITULO I - COMPETENCIA", "CARACTER", "Art. 1° - La competencia es improrrogable.",
                                "PRORROGA EXPRESA O TACITA", "Art. 2° - La prórroga se operará."), argentina.PROCESRECHT)
    assert [(a.opschrift, a.tekst, a.pad) for a in g.artikelen] == [
        ("CARACTER", "La competencia es improrrogable.", "CAPITULO I - COMPETENCIA"),
        ("PRORROGA EXPRESA O TACITA", "La prórroga se operará.", "CAPITULO I - COMPETENCIA")]
    g = argentina.parse(_pagina("CAPITULO IV", "De la sociedad", "Concepto.", "ARTICULO 1º — Habrá sociedad.", "Sujeto de derecho.",
                                "ARTICULO 2º — La sociedad es un sujeto de derecho.", "2º. Del capital y de las cuotas sociales.",
                                "División en cuotas.", "ARTICULO 3º — El capital se divide."), argentina.VENNOOTSCHAPPEN)
    assert [(a.opschrift, a.tekst) for a in g.artikelen] == [
        ("Concepto.", "Habrá sociedad."), ("Sujeto de derecho.", "La sociedad es un sujeto de derecho."),
        ("División en cuotas.", "El capital se divide.")]
    assert g.artikelen[2].pad == "CAPITULO IV: De la sociedad › 2º. Del capital y de las cuotas sociales."


def test_grondwet_met_preambule_en_overgangsbepalingen():
    g = argentina.parse(_pagina("CONSTITUCION DE LA NACION ARGENTINA", "PREÁMBULO", "Nos los representantes.",
                                "Artículo 1º.- La Nación adopta.", "DISPOSICIONES TRANSITORIAS", "Primera. La Nación ratifica.",
                                "(Corresponde al Artículo 37)", "Segunda. Las acciones positivas.", "DADA EN LA SALA DE SESIONES",
                                "ARTICULO 3º.- Publíquese."), argentina.GRONDWET)
    assert [a.nummer for a in g.artikelen] == ["Preámbulo", "1", "transitoria 1", "transitoria 2"]
    assert g.artikelen[2].tekst == "La Nación ratifica.\n\n(Corresponde al Artículo 37)"
    assert citeer("AR", "transitoria 2", "CN") == "transitoria 2 CN"
    assert citeer("AR", "Preámbulo", "CN") == "Preámbulo CN"


def test_procesrecht_afwijkende_artikelregels_en_kopjes():
    g = argentina.parse(_pagina(
        "LIBRO SEGUNDO", "Art. 268. - Sorteo.", "LIBRO DE SORTEOS", "Art. 269. - La secretaría llevará un libro.",
        "SECCION 8ª - Recurso de inaplicabilidad de la ley.", "Admisibilidad", "Art. 288: Sólo será admisible.",
        "Plazo. Fundamentación", "Art 684. - Cuando la notificación se cumpla.", "B) CONSTITUCION DE DOMICILIO", "DOMICILIO DEL COMPRADOR",
        "Art. 637 QUINTER. - Todas las cuestiones."), argentina.PROCESRECHT)
    assert [(a.nummer, a.opschrift) for a in g.artikelen] == [
        ("268", None), ("269", "LIBRO DE SORTEOS"), ("288", "Admisibilidad"), ("684", "Plazo. Fundamentación"),
        ("637 quinter", "B) CONSTITUCION DE DOMICILIO · DOMICILIO DEL COMPRADOR")]
    assert g.artikelen[1].pad == "LIBRO SEGUNDO" and g.artikelen[1].tekst == "La secretaría llevará un libro."
    assert g.artikelen[2].pad == "LIBRO SEGUNDO › SECCION 8ª - Recurso de inaplicabilidad de la ley."
    assert [(r.stelsel, r.nummer) for r in herken("art. 637 quinter CPCCN")] == [("AR", "637 quinter")]

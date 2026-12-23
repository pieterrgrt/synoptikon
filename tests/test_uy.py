"""UY: IMPO-Constitución (kleine fixture, geen netwerk), citeerregels en inventaris van UY, PY, BO, EC, VE en CR (#224)."""
from pathlib import Path

from synoptikon.importers import bronnen_wereld, impo, register
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def test_impo_artikelen_koppen_en_leden():
    g = impo.parse((FIX / "uy_constitucion_kort.html").read_bytes(), "constitucion/1967-1967")
    assert (g.ruw_extensie, g.versie) == ("html", "1967-02-02")
    assert g.bron_url == "https://www.impo.com.uy/bases/constitucion/1967-1967"
    assert [a.nummer for a in g.artikelen] == ["1", "2", "7", "332"]
    per = {a.nummer: a for a in g.artikelen}
    assert per["1"].tekst == "La República Oriental del Uruguay es la asociación política de todos los habitantes comprendidos dentro de su territorio."
    assert "Notas" not in per["1"].tekst and "Ver en esta norma" not in per["1"].tekst  # noten vallen weg
    assert per["1"].pad == "SECCION I - DE LA NACION Y SU SOBERANIA › CAPITULO I"
    assert per["7"].pad == "SECCION I - DE LA NACION Y SU SOBERANIA › CAPITULO II"  # nieuw hoofdstuk, zelfde sectie
    assert per["332"].pad == "SECCION II - DERECHOS, DEBERES Y GARANTIAS › CAPITULO UNICO"
    assert per["332"].tekst.split("\n\n")[1:] == ["A) Conocer en todo lo relacionado con los actos electorales.", "B) Ejercer la superintendencia."]


def test_register_en_bron():
    w = [w for w in register.WETTEN if w.stelsel == "UY"]
    assert [(x.wet, x.importer, x.id) for x in w] == [("CRU", "impo", "constitucion/1967-1967")]
    assert any(b.domein == "www.impo.com.uy" for b in gegevensbronnen.BRONNEN)


def test_citeerregel_uruguay():
    assert {(r.stelsel, r.nummer, r.wet) for r in herken("art. 7 CRU")} == {("UY", "7", "CRU")}


def test_inventaris_golf_5_latijns_amerika():
    inv = bronnen_wereld.per_code()
    assert bronnen_wereld.status(inv["UY"]) == "importer"
    assert bronnen_wereld.status(inv["CR"]) == "importer"  # sinds #253
    for c in ("BO",):
        assert bronnen_wereld.status(inv[c]) == "gepland" and inv[c].bron
    for c in ("PY", "VE"):  # sinds #319 een tweede bron
        assert bronnen_wereld.status(inv[c]) == "importer" and "23-12-2026" in inv[c].reden
    for c in ("UY", "BO", "CR"):  # EC sinds #315 met importer
        assert "22-12-2026" in inv[c].reden

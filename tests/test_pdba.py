"""Grondwetten uit de Political Database of the Americas (#319), zonder netwerk."""
from pathlib import Path

from sqlalchemy import delete

from synoptikon import db as database
from synoptikon.importers import bronnen_wereld, pdba, register, store
from synoptikon.models import Stelsel, Wettekst
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"
CODES = ("GT", "PY", "VE", "SR", "HT")


def _parse(naam, wet_id):
    return pdba.parse((FIX / f"pdba_{naam}_kort.html").read_bytes(), wet_id)


def test_guatemala_koppen_en_artikelen():
    g = _parse("gt", "Guate/guate93")
    assert (g.versie, g.bron_url) == ("1993-11-17", "https://pdba.georgetown.edu/Constitutions/Guate/guate93.html")
    assert [a.nummer for a in g.artikelen][:3] == ["1", "2", "3"]
    een = g.artikelen[0]
    assert een.tekst.startswith("Protección a la Persona.")
    assert een.pad == "TÍTULO I · LA PERSONA HUMANA, FINES Y DEBERES DEL ESTADO › CAPÍTULO ÚNICO"
    assert all(a.tekst for a in g.artikelen)


def test_suriname_tikfouten_in_de_kopjes():
    g = _parse("sr", "Suriname/dutch")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "83", "84", "85"]  # 84 heet in de bron "Atikel"
    assert g.artikelen[0].tekst.startswith("1. De republiek Suriname")


def test_haiti_ondernummers():
    g = _parse("ht", "Haiti/haiti1987fr")
    assert [a.nummer for a in g.artikelen] == ["1", "1-1", "2", "3", "4", "4-1", "5"]
    assert "sans l'amendement de 2011" in g.titel


def test_overgangsbepalingen_tellen_niet_mee():
    pagina = ("<p>Artículo 1. Texto uno.</p><p>Artículo 2. Texto dos.</p><p>DISPOSICIONES TRANSITORIAS</p>"
              "<p>Artículo 3. Transitorio.</p>").encode("cp1252")
    assert [a.nummer for a in pdba.parse(pagina, "Venezuela/vigente").artikelen] == ["1", "2"]


def test_import_register_inventaris_en_verwijzing():
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "SR"))
        w = store.sla_op(s, "SR", _parse("sr", "Suriname/dutch"), wet="GwSr")
        assert w.aantal == 5
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "SR"))
        s.commit()
        assert all(s.get(Stelsel, c) is not None for c in CODES)
    per = bronnen_wereld.per_code()
    for c in CODES:
        wetten = [w for w in register.WETTEN if w.stelsel == c]
        assert len(wetten) == 1 and wetten[0].importer == "pdba"
        assert bronnen_wereld.status(per[c]) == "importer" and "tweede bron" in per[c].bron
    assert gegevensbronnen.van(_parse("gt", "Guate/guate93").bron_url).hergebruik == "nee"
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("art. 2 CRBV")] == [("VE", "2", "CRBV")]

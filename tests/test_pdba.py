"""Grondwetten uit de Political Database of the Americas (#319), zonder netwerk."""
from pathlib import Path

from sqlalchemy import delete

from synoptikon import db as database
from synoptikon.importers import bronnen_wereld, pdba, register, store
from synoptikon.models import Stelsel, Wettekst
from synoptikon.services import gegevensbronnen, wetboek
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


def test_koppen_met_ondertitel_en_overgangsbepalingen():
    pagina = "".join(f"<p>{r}</p>" for r in (
        "TÍTULO I", "DE LOS DERECHOS", "Capítulo I", "Sección Segunda: de la Ciudadanía", "Artículo 1. Uno.",
        "ZESDE AFDELING A", "Artículo 2. Dos.", "ELFDE AFDELING", "Rechten van vakverenigingen en",
        "hun leden", "Artículo 3. Tres.", "ARTICLE 3:", "Vier.", "DISPOSICIÓN DEROGATORIA",
        "Única. Weg.")).encode("cp1252")
    g = pdba.parse(pagina, "Venezuela/vigente")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3"]
    assert g.artikelen[0].tekst == "Uno."
    assert g.artikelen[0].pad.endswith("Sección Segunda: de la Ciudadanía")
    assert g.artikelen[2].pad.endswith("ELFDE AFDELING · Rechten van vakverenigingen en hun leden")
    assert g.artikelen[2].tekst == "Tres.\n\nVier."


def test_pagina_noemt_tweede_bron():
    assert gegevensbronnen.is_tweede("https://pdba.georgetown.edu/Constitutions/Guate/guate93.html")
    assert not gegevensbronnen.is_tweede("https://lex.uz/docs/6445145")
    w = Wettekst(bron_url="https://pdba.georgetown.edu/Constitutions/Haiti/haiti1987fr.html", versie="1987-03-29")
    assert wetboek.peil(w).startswith("tekst uit een tweede bron, bijgewerkt tot")


def test_suriname_hoofdstuk_zonder_nummer():
    pagina = "".join(f"<p>{r}</p>" for r in (
        "HOOFDSTUK V", "GRONDRECHTEN", "Artikel 1", "Een.", "SOCIALE, CULTURELE EN ECONOMISCHE",
        "RECHTEN EN PLICHTEN", "EERSTE AFDELING", "RECHT OP ARBEID", "Artikel 2", "Twee.")).encode("cp1252")
    g = pdba.parse(pagina, "Suriname/dutch")
    assert g.artikelen[1].pad == ("SOCIALE, CULTURELE EN ECONOMISCHE RECHTEN EN PLICHTEN › "
                                  "EERSTE AFDELING · RECHT OP ARBEID")


def _pagina(*regels: str) -> bytes:
    return "".join(regels).encode("cp1252")


def test_antigua_nummer_op_eigen_regel_en_kopjes_in_h3():
    pagina = _pagina(
        "<p>SCHEDULE 2 TO THE ORDER</p>", "<h1>CHAPTER I<br>THE STATE AND THE CONSTITUTION</h1>",
        "<h3>THE STATE AND ITS TERRITORY.</h3>", "<p><b>1.-</b></p>",
        "<ol type=1><li>Antigua and Barbuda shall be a State.<li>The territory is the islands.</li></ol>",
        "<h3>CONSTITUTION IS SUPREME LAW.</h3>", "<p><b>2.- </b>This Constitution is the supreme law.</p>",
        "<p>SCHEDULE 1 TO THE CONSTITUTION</p>", "<p>3.- Hoort niet meer bij de tekst.</p>")
    g = pdba.parse(pagina, "Antigua/antigua-barbuda")
    assert [a.nummer for a in g.artikelen] == ["1", "2"]
    een, twee = g.artikelen
    assert een.opschrift == "THE STATE AND ITS TERRITORY"
    assert een.pad == "CHAPTER I THE STATE AND THE CONSTITUTION"
    assert een.tekst.startswith("(1) Antigua and Barbuda shall be a State.\n\n(2) The territory")
    assert (twee.opschrift, twee.tekst) == ("CONSTITUTION IS SUPREME LAW", "This Constitution is the supreme law.")


def test_kitts_kantlijnkop_zonder_vet():
    pagina = _pagina(
        "<p>NOW THEREFORE, the following provisions shall have effect as the Constitution of Saint Christopher and Nevis:-</p>",
        "<p>CHAPTER I</p>", "<p>THE FEDERATION AND THE CONSTITUTION</p>", "<p>The Federation and its territory.</p>",
        "<p>1.- (1) The island of Saint Christopher shall be a federal state.</p>", "<p>(2) The territory is the islands.</p>",
        "<p>Constitution is supreme law.</p>", "<p>2.- This Constitution is the supreme law.</p>", "<p>SCHEDULE 1</p>")
    g = pdba.parse(pagina, "Kitts/kitts83")
    assert [a.nummer for a in g.artikelen] == ["1", "2"]
    assert g.artikelen[0].opschrift == "The Federation and its territory"
    assert g.artikelen[0].tekst == "(1) The island of Saint Christopher shall be a federal state.\n\n(2) The territory is the islands."
    assert g.artikelen[1].opschrift == "Constitution is supreme law"
    assert g.artikelen[1].pad == "CHAPTER I THE FEDERATION AND THE CONSTITUTION"


def test_guyana_nummers_en_ledennummers_op_eigen_regel():
    pagina = _pagina(
        "<p>CONSTITUTION OF THE CO-OPERATIVE REPUBLIC OF GUYANA</p>", "<p>CHAPTER I</p>", "<p>THE STATE AND THE CONSTITUTION</p>",
        "<p>1.</p>", "<p>Guyana is an indivisible state.</p>", "<p>2.</p>", "<p>(1)</p>", "<p>The territory is the areas.</p>",
        "<p>(2)</p>", "<p>The capital is Georgetown.</p>", "<p>*3.</p>", "<p>Later ingevoegd.</p>", "<p>SCHEDULE</p>", "<p>4.</p>", "<p>Eed.</p>")
    g = pdba.parse(pagina, "Guyana/guyana96")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3"]
    assert g.artikelen[1].tekst == "(1) The territory is the areas.\n\n(2) The capital is Georgetown."
    assert g.artikelen[1].pad == "CHAPTER I THE STATE AND THE CONSTITUTION"


def test_antigua_kitts_guyana_in_register_en_inventaris():
    per = bronnen_wereld.per_code()
    for c in ("AG", "KN", "GY"):
        wetten = [w for w in register.WETTEN if w.stelsel == c]
        assert len(wetten) == 1 and wetten[0].importer == "pdba"
        assert bronnen_wereld.status(per[c]) == "importer" and "tweede bron" in per[c].bron
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("art. 2 CoKN")] == [("KN", "2", "CoKN")]

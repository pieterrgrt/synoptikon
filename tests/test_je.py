"""JE: jerseylaw.je (geconsolideerde HTML, zoek-API), register, dekking en inventaris (#216)."""
import json
from pathlib import Path

from synoptikon.db import session
from synoptikon.importers import bronnen_wereld, jersey, jersey_register, register
from synoptikon.importers.bijwerken import _wet_id
from synoptikon.services import artikelen, dekking, gegevensbronnen

FIX = Path(__file__).parent / "fixtures"


def test_jersey_artikelen_koppen_en_leden():
    g = jersey.parse((FIX / "je_wills.html").read_bytes(), "L_18_1993")
    assert g.titel == "Wills and Successions (Jersey) Law 1993"
    assert g.versie == "2026-06-12"
    assert g.bron_url == "https://www.jerseylaw.je/laws/current/L_18_1993"
    assert g.ruw_extensie == "html"
    assert [a.nummer for a in g.artikelen] == ["1", "2", "7"]  # schedule en eindnoten tellen niet mee
    per = {a.nummer: a for a in g.artikelen}
    assert per["1"].opschrift == "Interpretation"
    assert per["1"].pad == "PART 1 › PRELIMINARY"
    assert per["1"].tekst.startswith("(1) In this Law, unless the context otherwise requires –")
    assert "\n    (a) that is a bien-fonds owned by that person" in per["1"].tekst
    assert "\n        (i) all the issued and outstanding shares, or" in per["1"].tekst
    assert "\n\n(2) In this Law, any reference" in per["1"].tekst
    assert per["2"].opschrift == "Représentation"  # eindnootverwijzing [3] weg
    assert per["2"].pad == "PART 2 › SUCCESSION ON INTESTACY"
    assert per["2"].tekst.startswith("In every collateral succession on intestacy")
    assert per["7"].opschrift == "Devolution of movable estate"
    assert per["7"].pad == "PART 3 › RIGHTS OF SURVIVING SPOUSE OR SURVIVING CIVIL PARTNER AND ISSUE › Division 2 – Rights to succeed"
    assert "and the issue shall take the other half" in per["7"].tekst
    assert all(not any(f"[{n}]" in a.tekst for n in range(1, 80)) for a in g.artikelen)  # eindnoten weg


def test_jersey_sluit_bij_endnotes():
    data = (
        '<p class="LawEffectiveDates"></p>'
        '<a name="Start_Body"></a>'
        '<p class="iLAWS300Article"><span class="iLAWS914ArticleNumber">1</span>'
        '<span>Short title</span></p>'
        '<p class="iLAWS310Paragraph">This Law may be cited as the Test (Jersey) Law 2020.</p>'
        '<a name="Endnotes"></a>'
        '<p class="iLAWS300Article"><span class="iLAWS914ArticleNumber">2</span>'
        '<span>Endnote that must not be parsed</span></p>'
    ).encode("utf-8")
    g = jersey.parse(data, "L_1_2020")
    assert [a.nummer for a in g.artikelen] == ["1"]
    assert g.artikelen[0].opschrift == "Short title"


def test_jersey_haal_op_gebruikt_de_current_law_url(monkeypatch):
    gezien = []

    def haal(url):
        gezien.append(url)
        return (FIX / "je_wills.html").read_bytes()

    monkeypatch.setattr(jersey, "_haal", haal)
    g = jersey.haal_op("L_18_1993", titel="Wills and Successions (Jersey) Law 1993")
    assert gezien == ["https://www.jerseylaw.je/laws/current/L_18_1993"]
    assert len(g.artikelen) == 3
    assert g.titel == "Wills and Successions (Jersey) Law 1993"


def test_register_jersey_en_citeerregels():
    wetten = [w for w in register.WETTEN if w.stelsel == "JE"]
    assert len(wetten) == 15
    assert all(w.importer == "jersey" and w.systematiek for w in wetten)
    assert len({w.id for w in wetten}) == 15 and len({w.wet for w in wetten}) == 15
    assert all(_wet_id(w) == w.id for w in wetten)
    assert {w.wet for w in wetten} <= set(artikelen.ANDERE_WETTEN["JE"])
    assert artikelen.citeer("JE", "2", "WSL 1993") == "s 2 WSL 1993"
    assert [(r.stelsel, r.nummer, r.wet) for r in artikelen.herken("s 2 WSL 1993")] == [("JE", "2", "WSL 1993")]
    assert [(r.stelsel, r.nummer, r.wet) for r in artikelen.herken("s 6 SoJL 2005")] == [("JE", "6", "SoJL 2005")]


def test_inventaris_en_bronvoorwaarden():
    inv = bronnen_wereld.per_code()
    assert bronnen_wereld.status(inv["JE"]) == "importer"
    assert "jerseylaw.je" in inv["JE"].bron and "22-12-2026" in inv["JE"].reden

    bron = gegevensbronnen.van("https://www.jerseylaw.je/laws/current/L_18_1993")
    assert bron.stelsel == "JE" and bron.geverifieerd and bron.hergebruik == "open"
    assert gegevensbronnen.mag_importeren("https://www.jerseylaw.je/laws/current/L_18_1993", commercieel=True)

    from synoptikon.seed import stelsels_jersey

    je = next(s for s in stelsels_jersey.STELSELS if s[0] == "JE")
    assert je[1] == "Jersey" and je[5] == "common_law" and stelsels_jersey.SOORT["JE"] == "gebied"


def test_geldende_wetten_uit_zoek_api():
    data = json.loads((FIX / "jersey_search.json").read_text(encoding="utf-8"))
    rows = data["d"]["query"]["PrimaryQueryResult"]["RelevantResults"]["Table"]["Rows"]["results"]
    gezien = []

    def haal(startrow):
        gezien.append(startrow)
        return {
            "d": {"query": {"PrimaryQueryResult": {"RelevantResults": {
                "TotalRows": len(rows), "RowCount": 2,
                "Table": {"Rows": {"results": rows[startrow:startrow + 2]}},
            }}}}
        }

    assert jersey_register.geldende_wetten(haal, per_pagina=2) == {"L_8_1990", "L_18_1993", "L_8_2005"}
    assert gezien == [0, 2, 4]  # duplicaat en RO_/OinC_ vallen weg, en de laatste pagina stopt


def test_dekking_je_tegen_register(monkeypatch):
    monkeypatch.setattr(jersey_register, "geldende_wetten", lambda: {"L_18_1993", "L_8_2005"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, stelsel: {"L_18_1993"})
    with session() as s:
        rij = dekking.meet(s, "JE")
        assert rij.methode == "register"
        assert "jerseylaw.je" in rij.bron and "Current Laws" in rij.bron
        assert (rij.totaal, rij.aanwezig) == (2, 1)
        assert "L_8_2005" in rij.ontbrekend

"""Israël, Egypte, Marokko en Nigeria (#203): importers met kleine voorbeelden (geen netwerk), register en citeerregels."""
import json
from pathlib import Path

import httpx
import pytest

from synoptikon import db as database
from synoptikon.importers import adala, bronnen_wereld, manshurat, placng, register, wikisource_he
from synoptikon.models import Stelsel
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def test_israel_artikelen_koppen_vervallen_en_geen_bijlage():
    g = wikisource_he.parse((FIX / "il_kort.html").read_bytes(), "חוק החברות")
    assert (g.titel, g.versie) == ("חוק החברות, התשנ״ט–1999", "2026-12-14")
    een, twee, vervallen = g.artikelen  # de vierde bijlage (תוספת) heeft eigen nummers en telt niet mee
    assert (een.nummer, een.opschrift, een.pad) == ("1", "הגדרות", "חלק ראשון: פרשנות")
    assert een.tekst.startswith("בחוק זה –\n\n”איגרת חוב“") and "תיקון" not in een.tekst
    assert twee.opschrift == "זכות ההתאגדות"
    assert (vervallen.nummer, vervallen.tekst, vervallen.opschrift) == ("45", "(בוטל).", None)


def test_israel_onderdelen_en_adres():
    data = ('<div id="law-content"><div class="law-number" id="סעיף_14ג"><a>14ג.</a></div><div class="law-main">'
            '<div class="law-number2">(א) </div><div class="law-content2">ראשון</div>'
            '<div class="law-content2"><span class="law-note">פורסמו תקנות.</span></div></div></div>').encode()
    a, = wikisource_he.parse(data, "x").artikelen
    assert (a.nummer, a.tekst) == ("14ג", "(א) ראשון")
    assert wikisource_he.url("חוק המכר").endswith("/wiki/%D7%97%D7%95%D7%A7_%D7%94%D7%9E%D7%9B%D7%A8")


def test_egypte_splitst_artikel_midden_in_een_alinea():
    g = manshurat.parse((FIX / "eg_const_kort.html").read_bytes(), "14675")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3", "4", "5", "254"]
    assert g.artikelen[3].tekst.startswith("السيادة للشعب وحده")
    assert g.artikelen[0].pad == "الباب الأول · الدولة"
    assert "عدلي منصور" not in g.artikelen[-1].tekst and "حذف" not in g.artikelen[-1].tekst


def test_egypte_zonder_tekst_is_een_fout():
    with pytest.raises(ValueError):
        manshurat.parse(b"<html>alleen een pdf</html>", "69432")


STREEP = " " * 40


def test_marokko_voetnootcijfer_aan_nummer_en_vervallen_artikelen():
    a = adala.artikelen([
        ["Article premier", "Est promulguée la loi."],
        ["- 2 -", "TTIITTRREE  IIII  ::  DDEESS  EEFFFFEETTSS", "Article premier", "La vente1 est", "parfaite.", "Elle oblige.", "Article 22", STREEP,
         "suite d'une note précédente", "1- Voir article 31 du décret.", "Article 31 :", "« citation »", "2- L'article 2 a été abrogé."],
        ["Article 3", "Trois :", "1 – un tiers ;", "2 – un autre.", "Articles 4 à 63", STREEP, "3 - Articles 4 à 6 abrogés."],
        ["Article 7 bis", "Sept."],
    ])
    assert [x.nummer for x in a] == ["1", "2", "3", "4", "5", "6", "7bis"]
    assert a[0].tekst == "La vente est parfaite.\n\nElle oblige." and a[0].pad == "TITRE II :: DES EFFETS".replace("::", ":")
    assert a[1].tekst == "[L'article 2 a été abrogé.]"
    assert a[2].tekst == "Trois :\n\n1 – un tiers ;\n\n2 – un autre."
    assert a[4].tekst == "[Articles 4 à 6 abrogés.]"


def test_marokko_article_premier_met_hoofdletter():
    assert [x.nummer for x in adala.artikelen([["Article Premier", "Un.", "Article 2", "Deux."]])] == ["1", "2"]


def test_marokko_noot_aan_ingevoegd_artikel():
    a = adala.artikelen([["Article 1", "Un.", "Article 1-1238", "Un bis.", "Article 1-2", "Un ter.", "Article 2", "Deux."]])
    assert [x.nummer for x in a] == ["1", "1-1", "1-2", "2"]


def test_marokko_versie_en_bestand():
    assert adala._versie([["Version consolidée en date du 19 décembre 2019"]]) == "geconsolideerd tot 19 décembre 2019"
    assert adala._versie([["Dahir n° 1-11-03 du 14 rabii I 1432 (18 février 2011)"]]) == "zoals afgekondigd op 18 février 2011"
    pagina = '<script id="__NEXT_DATA__" type="application/json">%s</script>' % json.dumps(
        {"files": [{"id": 7, "path": "uploads/2024/Code civil.pdf"}, {"id": 8, "name": "zonder bestand"}]})
    assert adala.bestand(pagina, 7) == "https://adala.justice.gov.ma/api/uploads/2024/Code%20civil.pdf"
    with pytest.raises(ValueError):
        adala.bestand(pagina, 8)


def test_nigeria_html():
    data = ('<div class="field-item even"><p>PART I</p><ol><li>Short title</li></ol>'
            '<p><strong>1. Short title</strong></p><p>This Act may be cited.</p>'
            '<ol><li value="2"><strong>Interpretation</strong></li></ol><p>(1) In this Act--</p><p>SCHEDULE</p><p>9. Form</p></div>')
    a = placng.parse(data.encode(), "sn-50").artikelen
    assert [(x.nummer, x.opschrift, x.tekst, x.pad) for x in a] == [
        ("1", "Short title", "This Act may be cited.", "PART I"), ("2", "Interpretation", "(1) In this Act--", "PART I")]


def test_nigeria_pdf_inhoudsopgave_en_doorlopend_opschrift(monkeypatch):
    monkeypatch.setattr(placng.pdftekst, "regels", lambda data: [
        ["ARRANGEMENT OF SECTIONS", "1. Control of credit‐sale", "2. Short title", "An Act"],
        ["1. Control of credit‐sale transac‐", "tions", "The Minister may by regulations published in the Gazette make provi‐", "sion:",
         "(a) for sums;", "2. Short title", "This Act.", "FIRST SCHEDULE", "3. Form"]])
    a = placng.parse(b"%PDF-1.4", "H4.pdf").artikelen
    assert [(x.nummer, x.opschrift) for x in a] == [("1", "Control of credit‐sale transactions"), ("2", "Short title")]
    assert a[0].tekst == "The Minister may by regulations published in the Gazette make provision:\n\n(a) for sums;"


def test_nigeria_pdf_paginaranden_tussenkoppen_en_bijlage(monkeypatch):
    monkeypatch.setattr(placng.pdftekst, "regels", lambda data: [
        ["ARRANGEMENT OF SECTIONS", "1. Use of forms", "2. Form of grant", "3. Interpretation", "An Act"],
        ["CAP.Ll", "1. Use of forms", "The forms contained in the instructions and in every other part of the", "[Issue 1] Ll-5"],
        ["CAP.Ll", "First Schedule to this Act may be used.", "General provisions", "Form of grant", "A patent shall be granted.",
         "3. Interpretation (1) In this Act-", "(2) Two.", "FIRST SCHEDULE-continued", "4. Form"]])
    a = placng.parse(b"%PDF-1.4", "L1.pdf").artikelen
    assert [(x.nummer, x.opschrift, x.pad) for x in a] == [
        ("1", "Use of forms", None), ("2", "Form of grant", "General provisions"), ("3", "Interpretation", "General provisions")]
    assert a[0].tekst == "The forms contained in the instructions and in every other part of the First Schedule to this Act may be used."
    assert a[2].tekst == "(1) In this Act-\n\n(2) Two."


@pytest.mark.parametrize("code,aantal,tweede", [("IL", 30, True), ("EG", 1, True), ("MA", 15, False), ("NG", 9, True)])
def test_register_inventaris_en_bron(code, aantal, tweede):
    assert len([w for w in register.WETTEN if w.stelsel == code]) == aantal
    assert bronnen_wereld.status(bronnen_wereld.per_code()[code]) == "importer"
    assert [b.tweede for b in gegevensbronnen.BRONNEN if b.stelsel == code] == [tweede]
    with database.session() as s:
        assert s.get(Stelsel, code) is not None


@pytest.mark.parametrize("tekst,verwacht", [
    ("s 14ג ConsumerL", ("IL", "ConsumerL", "14ג")), ("s 3 BEA", ("NG", "BEA", "3")), ("art. 41 bis LSA", ("MA", "LSA", "41bis"))])
def test_citeerregels(tekst, verwacht):
    assert [(r.stelsel, r.wet, r.nummer) for r in herken(tekst)] == [verwacht]


@pytest.mark.parametrize("naam", ["art. 40 Constitution", "s 5 Trade Marks Act 1994", "s 5 Interpretation Act 1978"])
def test_algemene_wetsnaam_wordt_geen_marokkaanse_of_nigeriaanse_wet(naam):
    assert not {r.stelsel for r in herken(naam)} & {"MA", "NG"}


def test_wikimedia_krijgt_een_user_agent_met_contactadres():
    from synoptikon.importers import http

    gezien = {}

    def antwoord(request):
        gezien[request.url.host] = request.headers["user-agent"]
        return httpx.Response(200)

    with http.client(transport=httpx.MockTransport(antwoord)) as c:
        c.get("https://he.wikisource.org/wiki/x")
        c.get("https://example.org/x")
    assert gezien["he.wikisource.org"] == http.UA_WIKIMEDIA
    assert "https://synoptikon.regoort.me" in http.UA_WIKIMEDIA
    assert gezien["example.org"] == http.UA

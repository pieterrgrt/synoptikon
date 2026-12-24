"""Uitspraken: verwijzingen herkennen, citatienetwerk en de import uit data.rechtspraak.nl."""
from pathlib import Path

import httpx
from sqlalchemy import select

from synoptikon.db import session
from synoptikon.importers import rechtspraak_nl
from synoptikon.models import Gerecht, Uitspraak, Verwijzing
from synoptikon.services import gerechten, uitspraken

FIX = Path(__file__).parent / "fixtures" / "rechtspraak_hr_2026_2109.xml"


def test_citaties_van_uitspraken():
    t = ("Zie HR 1 januari 2020, ECLI:NL:HR:2020:1, en [2020] UKSC 12; ook Brown v Board, 347 U.S. 483 (1954), "
         "123 F.3d 456 en zaak C-26/62 (Van Gend & Loos). Nogmaals ECLI:NL:HR:2020:1.")
    assert uitspraken.uitspraak_citaties(t) == ["ECLI:NL:HR:2020:1", "[2020] UKSC 12", "347 U.S. 483", "123 F.3d 456", "C-26/62"]
    assert uitspraken.uitspraak_citaties("[2019] EWCA Civ 123 en [2018] EWHC 456 (Ch)") == ["[2019] EWCA Civ 123", "[2018] EWHC 456 (Ch)"]


def test_gerecht_uit_ecli():
    assert gerechten.uit_ecli("ECLI:NL:HR:2026:2109") == "NL-HR"
    assert gerechten.uit_ecli("ECLI:NL:GHSHE:2023:2778") == "NL-HOF"
    assert gerechten.uit_ecli("ECLI:NL:RBAMS:2022:1") == "NL-RB"
    assert gerechten.uit_ecli("ECLI:EU:C:1963:1") == "EU-HVJ"
    assert gerechten.uit_ecli("geen") is None


def test_lees_uitspraak_hoge_raad():
    g = rechtspraak_nl.lees(FIX.read_bytes())
    assert g.ecli == "ECLI:NL:HR:2026:2109" and g.instantie == "Hoge Raad"
    assert g.datum.isoformat() == "2026-12-11"
    assert "ECLI:NL:GHSHE:2023:2778" in g.relaties and "ECLI:NL:PHR:2025:1336" in g.relaties
    assert g.samenvatting and g.tekst and len(g.tekst) > 2000
    # nummers van overwegingen, regelovergangen en voetnoten blijven staan
    assert "\n\n1.1 Belanghebbende, vertegenwoordigd" in g.tekst and "deel uit.\nDe Staatssecretaris" in g.tekst
    assert "nr. 22/00305,[1] op het hoger beroep" in g.tekst and "\n\n[1] ECLI:NL:GHSHE:2023:2778." in g.tekst
    assert "\n\n1 Geding in cassatie\n\n" in g.tekst and "\ue000" not in g.tekst + (g.samenvatting or "")
    assert rechtspraak_nl.citatie(g, "NL-HR") == "HR 11 december 2026, ECLI:NL:HR:2026:2109"


def _transport():
    feed = (b'<feed xmlns="http://www.w3.org/2005/Atom"><subtitle>Aantal gevonden ECLI\'s: 51476</subtitle>'
            b'<entry><id>ECLI:NL:HR:2026:2109</id></entry></feed>')

    def h(req: httpx.Request):
        if req.url.path.endswith("/zoeken"):
            return httpx.Response(200, content=feed)
        return httpx.Response(200, content=FIX.read_bytes())
    return httpx.MockTransport(h)


def test_import_en_netwerk(client):
    with session() as s:
        # Een eerdere uitspraak die de HR-uitspraak citeert, vóór die er is: wordt bij de import alsnog gekoppeld.
        gerechten.zorg(s)
        oud = Uitspraak(stelsel_code="NL", gerecht_code="NL-HR", bron_id="ECLI:NL:HR:2027:1", citatie="HR 2027/1")
        s.add(oud)
        s.flush()
        uitspraken.bewaar_verwijzingen(s, oud, uitspraken.verwijzingen_van("Zie ECLI:NL:HR:2026:2109.", "NL"))
        s.commit()
        with httpx.Client(transport=_transport()) as c:
            r = rechtspraak_nl.importeer(s, "HR", limiet=5, c=c, melding=lambda m: None)
        assert (r.totaal_bron, r.nieuw, r.fouten) == (51476, 1, 0)
        u = s.query(Uitspraak).filter_by(bron_id="ECLI:NL:HR:2026:2109").one()
        assert u.gerecht_code == "NL-HR" and s.get(Gerecht, "NL-HR").niveau == 1
        n = uitspraken.netwerk(s, u)
        assert "ECLI:NL:GHSHE:2023:2778" in [c for c, _ in n.verwijst_naar]
        assert [d.id for d in n.geciteerd_door] == [oud.id]
        assert any(v.soort == "wet" for v in s.query(Verwijzing).filter_by(van_id=u.id))
        # Tweede keer: al aanwezig.
        with httpx.Client(transport=_transport()) as c:
            assert rechtspraak_nl.importeer(s, "HR", c=c, melding=lambda m: None).overgeslagen == 1
        uid = u.id
    html = client.get(f"/uitspraken/{uid}").text
    assert "HR 11 december 2026" in html and "HR 2027/1" in html and "ECLI:NL:GHSHE:2023:2778" in html
    lijst = client.get("/uitspraken?q=2109").text
    assert f"/uitspraken/{uid}" in lijst
    assert client.get("/uitspraken/999999").status_code == 404


def test_genormaliseerde_citaties_uit_alle_common_law_stelsels():
    # VK: neutrale citaties (ook de nieuwe gerechten en alle divisies van EWHC).
    assert uitspraken.uitspraak_citaties("[2021] UKUT 60 (AAC) en [2020] UKFTT 12 (TC)") == [
        "[2021] UKUT 60 (AAC)", "[2020] UKFTT 12 (TC)"]
    assert uitspraken.uitspraak_citaties("[2019] EWFC 3 en [2020] EWCOP 7") == ["[2019] EWFC 3", "[2020] EWCOP 7"]
    assert uitspraken.uitspraak_citaties("[2015] UKEAT 12 en [2013] CSIH 4") == ["[2015] UKEAT 12", "[2013] CSIH 4"]
    assert uitspraken.uitspraak_citaties("[2014] CSOH 9, [2012] NICA 5 en [2011] NIQB 8") == [
        "[2014] CSOH 9", "[2012] NICA 5", "[2011] NIQB 8"]
    assert uitspraken.uitspraak_citaties("[2018] EWHC 456 (Ch)", ) == ["[2018] EWHC 456 (Ch)"]
    assert uitspraken.uitspraak_citaties("[2018] EWHC 456 (Comm)", ) == ["[2018] EWHC 456 (Comm)"]
    assert uitspraken.uitspraak_citaties("[2018] EWHC 456 (Admin)", ) == ["[2018] EWHC 456 (Admin)"]
    # Canada (met en zonder haken, provinciale codes).
    assert uitspraken.uitspraak_citaties("[2019] SCC 65 en 2019 SCC 65") == ["[2019] SCC 65"]
    assert uitspraken.uitspraak_citaties("2020 ONCA 123", ) == ["[2020] ONCA 123"]
    assert uitspraken.uitspraak_citaties("2018 BCCA 45", ) == ["[2018] BCCA 45"]
    assert uitspraken.uitspraak_citaties("[2017] ABCA 9 en [2016] SKCA 3") == ["[2017] ABCA 9", "[2016] SKCA 3"]
    # Australië.
    assert uitspraken.uitspraak_citaties("[1992] HCA 23", ) == ["[1992] HCA 23"]
    assert uitspraken.uitspraak_citaties("[2005] FCAFC 10", ) == ["[2005] FCAFC 10"]
    assert uitspraken.uitspraak_citaties("[2010] NSWCA 5 en [2011] VSCA 7") == ["[2010] NSWCA 5", "[2011] VSCA 7"]
    # Nieuw-Zeeland, Ierland, Singapore, Hongkong, India en Zuid-Afrika.
    assert uitspraken.uitspraak_citaties("[2020] NZSC 12 en [2019] NZCA 4") == ["[2020] NZSC 12", "[2019] NZCA 4"]
    assert uitspraken.uitspraak_citaties("[2018] IESC 5 en [2017] IEHC 9") == ["[2018] IESC 5", "[2017] IEHC 9"]
    assert uitspraken.uitspraak_citaties("[2015] SGCA 33 en [2016] SGHC 8") == ["[2015] SGCA 33", "[2016] SGHC 8"]
    assert uitspraken.uitspraak_citaties("[2019] HKCFA 4 en [2018] HKCA 2") == ["[2019] HKCFA 4", "[2018] HKCA 2"]
    assert uitspraken.uitspraak_citaties("(2017) 10 SCC 1 en AIR 1973 SC 1461") == ["(2017) 10 SCC 1", "AIR 1973 SC 1461"]
    assert uitspraken.uitspraak_citaties("[2005] ZACC 19 en [2014] ZASCA 12") == ["[2005] ZACC 19", "[2014] ZASCA 12"]


def test_reporter_citaties_oude_zaken():
    # VK.
    assert uitspraken.uitspraak_citaties("[1932] AC 562 en [1964] AC 465") == ["[1932] AC 562", "[1964] AC 465"]
    assert uitspraken.uitspraak_citaties("[1990] 2 AC 605 en [2001] QB 1") == ["[1990] 2 AC 605", "[2001] QB 1"]
    assert uitspraken.uitspraak_citaties("[1998] 1 WLR 896 en [1999] 1 All ER 1") == ["[1998] 1 WLR 896", "[1999] 1 All ER 1"]
    assert uitspraken.uitspraak_citaties("(1854) 9 Exch 341", ) == ["(1854) 9 Exch 341"]
    # VS: federale en regionale/staatsreporters.
    assert uitspraken.uitspraak_citaties("123 N.E.2d 456 en 45 P.3d 67") == ["123 N.E.2d 456", "45 P.3d 67"]
    assert uitspraken.uitspraak_citaties("12 So. 3d 34 en 98 A.2d 7") == ["12 So. 3d 34", "98 A.2d 7"]
    assert uitspraken.uitspraak_citaties("100 Cal. Rptr. 2d 1 en 55 N.Y.2d 9") == ["100 Cal. Rptr. 2d 1", "55 N.Y.2d 9"]
    assert uitspraken.uitspraak_citaties("99 L. Ed. 2d 5", ) == ["99 L. Ed. 2d 5"]
    # Canada en Australië.
    assert uitspraken.uitspraak_citaties("[1990] 1 SCR 1", ) == ["[1990] 1 SCR 1"]
    assert uitspraken.uitspraak_citaties("(1992) 175 CLR 1", ) == ["(1992) 175 CLR 1"]


def test_geen_citatie_zonder_hof():
    assert uitspraken.uitspraak_citaties("Zie [2020] 12 en (2019) 5.") == []
    assert uitspraken.uitspraak_citaties("[2021] en [2018] 1234") == []
    assert uitspraken.uitspraak_citaties("Een jaartal [2019] tussen haken.") == []


def test_normaliseer():
    assert uitspraken.normaliseer("  141  S.Ct.  1 ") == "141 S. Ct. 1"
    assert uitspraken.normaliseer("141 S. Ct. 1") == "141 S. Ct. 1"
    assert uitspraken.normaliseer("2019 SCC 65") == "[2019] SCC 65"
    assert uitspraken.normaliseer("100 Cal.Rptr. 2d 1") == "100 Cal. Rptr. 2d 1"


def test_parallelle_citatie_koppelt():
    with session() as s:
        b = Uitspraak(stelsel_code="EN", bron_id="[1990] UKHL 902", citatie="Caparo",
                      parallel='["[1990] 2 AC 9605", "[1990] 3 WLR 1"]')
        a = Uitspraak(stelsel_code="EN", bron_id="TEST-A-321", citatie="A")
        s.add_all([b, a])
        s.flush()
        uitspraken.bewaar_verwijzingen(
            s, a, uitspraken.verwijzingen_van("Zoals eerder beslist in [1990] 2 AC 9605.", "EN"))
        s.flush()
        v = s.query(Verwijzing).filter_by(van_id=a.id, naar_citatie="[1990] 2 AC 9605").one()
        assert v.naar_uitspraak_id == b.id
        # En andersom: een bestaande verwijzing wordt bij `koppel` aan de parallelle uitspraak gehangen.
        c = Uitspraak(stelsel_code="EN", bron_id="TEST-C-321", citatie="C")
        s.add(c)
        s.flush()
        uitspraken.bewaar_verwijzingen(s, c, uitspraken.verwijzingen_van("Zie [1998] 1 WLR 9896.", "EN"))
        s.flush()
        vc = s.query(Verwijzing).filter_by(van_id=c.id, naar_citatie="[1998] 1 WLR 9896").one()
        assert vc.naar_uitspraak_id is None
        d = Uitspraak(stelsel_code="EN", bron_id="[1998] UKHL 901", citatie="D",
                      parallel='["[1998] 1 WLR 9896"]')
        s.add(d)
        s.flush()
        assert uitspraken.koppel(s, d) == 1
        s.flush()
        assert s.get(Verwijzing, vc.id).naar_uitspraak_id == d.id


def test_behandeling_signalen():
    def b(text, c):
        return next(v.behandeling for v in uitspraken.verwijzingen_van(text, "EN") if v.naar_citatie == c)

    assert b("Anns v Merton London Borough Council [1978] AC 728 was overruled", "[1978] AC 728") == "overruled"
    assert b("The House overruling [1978] AC 728 held", "[1978] AC 728") == "overruled"
    assert b("The decision was disapproved in [1978] AC 728", "[1978] AC 728") == "overruled"
    assert b("The court departed from [1978] AC 728", "[1978] AC 728") == "overruled"
    assert b("The earlier authority [1978] AC 728 was not followed", "[1978] AC 728") == "not followed"
    assert b("The court doubted [1978] AC 728", "[1978] AC 728") == "doubted"
    assert b("The court, distinguishing Caparo Industries plc v Dickman [1990] 2 AC 605, held", "[1990] 2 AC 605") == "distinguished"
    assert b("The rule in [1990] 2 AC 605 was followed", "[1990] 2 AC 605") == "followed"
    assert b("The principle in [2019] UKSC 12 was applied", "[2019] UKSC 12") == "applied"
    assert b("The reasoning in [2019] UKSC 12 was approved", "[2019] UKSC 12") == "approved"
    assert b("The court considered [2019] UKSC 12 but decided otherwise", "[2019] UKSC 12") == "considered"
    # Alleen Engels: Nederlands, Duits en Frans blijven leeg.
    assert b("De Hoge Raad week af van [1990] 2 AC 605; dit arrest werd niet gevolgd.", "[1990] 2 AC 605") is None
    assert b("Das Gericht folgte [1990] 2 AC 605 nicht.", "[1990] 2 AC 605") is None
    assert b("La Cour a écarté [1990] 2 AC 605.", "[1990] 2 AC 605") is None


def test_status_overruled_alleen_door_gelijk_of_hoger_gerecht():
    import json
    from synoptikon.models import Stelsel

    with session() as s:
        gerechten.zorg(s)
        if not s.get(Stelsel, "EN"):
            s.add(Stelsel(code="EN", naam="Engeland & Wales", taal="en"))
            s.flush()
        doel = Uitspraak(stelsel_code="EN", gerecht_code="EN-EWCA", bron_id="STATUS-DOEL", citatie="Doel")
        hoger = Uitspraak(stelsel_code="EN", gerecht_code="EN-UKSC", bron_id="STATUS-HOGER", citatie="Hoger")
        lager = Uitspraak(stelsel_code="EN", gerecht_code="EN-EWHC", bron_id="STATUS-LAGER", citatie="Lager")
        s.add_all([doel, hoger, lager])
        s.flush()
        uitspraken.bewaar_verwijzingen(s, lager, [Verwijzing(soort="uitspraak", naar_citatie=doel.bron_id,
                                                             behandeling="overruled")])
        s.flush()
        assert uitspraken.status(s, doel) is None
        uitspraken.bewaar_verwijzingen(s, hoger, [Verwijzing(soort="uitspraak", naar_citatie=doel.bron_id,
                                                             behandeling="overruled")])
        s.flush()
        # naar_uitspraak_id moet gezet zijn voor status; koppel wat de verwijzing nog mist.
        s.query(Verwijzing).filter(Verwijzing.naar_citatie == doel.bron_id).update({"naar_uitspraak_id": doel.id})
        assert uitspraken.status(s, doel) == "overruled"


def _common_law_set(s):
    from datetime import date
    gerechten.zorg(s)
    bestaand = s.scalar(select(Uitspraak).where(Uitspraak.bron_id == "[1932] UKHL 900"))
    if bestaand is not None:
        return bestaand.id, s.scalar(select(Uitspraak.id).where(Uitspraak.bron_id == "[2020] UKSC 1"))
    oud = Uitspraak(stelsel_code="EN", gerecht_code="EN-UKHL", bron_id="[1932] UKHL 900", citatie="[1932] UKHL 900",
                    titel="Oud v Ouder", parallel='["[1932] AC 9562"]', datum=date(1932, 5, 26))
    nieuw = Uitspraak(stelsel_code="EN", gerecht_code="EN-UKSC", bron_id="[2020] UKSC 1", citatie="[2020] UKSC 1",
                      titel="Nieuw v Oud", datum=date(2020, 1, 1))
    s.add_all([oud, nieuw])
    s.flush()
    s.add(Verwijzing(van_id=nieuw.id, soort="uitspraak", naar_citatie=oud.citatie, naar_uitspraak_id=oud.id,
                     behandeling="overruled"))
    s.commit()
    return oud.id, nieuw.id


def test_uitspraakpagina_common_law(client):
    with session() as s:
        oud, nieuw = _common_law_set(s)
    h = client.get(f"/uitspraken/{oud}").text
    assert "<em>Oud v Ouder</em>" in h and "[1932] AC 9562" in h
    assert "Overruled door" in h and f'/uitspraken/{nieuw}' in h
    assert "Bindend voor" in h
    assert "?b=overruled" in h
    assert f"/uitspraken/{nieuw}" in client.get(f"/uitspraken/{oud}?b=overruled").text
    assert "Nieuw v Oud" not in client.get(f"/uitspraken/{oud}?b=followed").text


def test_uitspraakpagina_civil_law_blijft(client):
    with session() as s:
        gerechten.zorg(s)
        u = Uitspraak(stelsel_code="NL", gerecht_code="NL-HR", bron_id="ECLI:NL:HR:2030:1", citatie="HR 2030/1")
        s.add(u)
        s.commit()
        uid = u.id
    h = client.get(f"/uitspraken/{uid}").text
    assert "HR 2030/1" in h and "Bindend voor" not in h and "<em>" not in h.split("<h1>")[1].split("</h1>")[0]


def test_overzicht_common_law(client):
    with session() as s:
        _common_law_set(s)
    h = client.get("/uitspraken?stelsel=EN").text
    assert "Meest geciteerd" in h and "UKHL" in h and "stelsel=EN&gerecht=EN-UKHL" in h
    assert client.get("/uitspraken?stelsel=NL").status_code == 200

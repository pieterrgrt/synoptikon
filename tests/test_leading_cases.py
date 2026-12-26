"""Leading cases (#325): de seed klopt, de thema's en leerstukken verwijzen naar bestaande zaken, en de pagina's tonen ze."""
import json
import re
from datetime import date

import pytest
from sqlalchemy import event, func, select

from synoptikon import db as database
from synoptikon.models import Correspondentie, CorrespondentieArtikel, Systematiek, Uitspraak
from synoptikon.seed.correspondenties import CORRESPONDENTIES
from synoptikon.seed.leading_cases import LEADING_CASES
from synoptikon.seed.stelsels import SYSTEMATIEK
from synoptikon.services import correspondentie, gerechten, leading_cases, uitspraken

CITATIES = {(z["stelsel"], c) for z in LEADING_CASES for c in (z["bron_id"], *z["parallel"])}


def _zaken_in_themas():
    return [(lid[0], lid[1][5:]) for c in CORRESPONDENTIES for lid in c["artikelen"] if lid[1].startswith("zaak:")]


def _bladen(knopen):
    for code, label, bereik, kinderen, *_ in knopen:
        if bereik.startswith("zaak:"):
            yield code, label, bereik[5:], kinderen
        yield from _bladen(kinderen)


def test_elk_zaaklid_staat_in_de_seed():
    assert _zaken_in_themas()
    assert [z for z in _zaken_in_themas() if z not in CITATIES] == []


def test_elk_thema_heeft_een_engels_en_een_amerikaans_lid():
    """Een zaak of een wettelijke bepaling, of `—` met in de opmerking waarom er geen tegenhanger is."""
    mist = []
    for c in CORRESPONDENTIES:
        for stelsel in ("EN", "US"):
            leden = [lid for lid in c["artikelen"] if lid[0] == stelsel]
            if not leden or any(lid[1] == "—" and not (len(lid) > 3 and lid[3].strip()) for lid in leden):
                mist.append((c["titel"], stelsel))
    assert mist == []


@pytest.mark.parametrize("z", LEADING_CASES, ids=lambda z: z["titel"])
def test_zaak_is_volledig(z):
    assert z["bron_url"].startswith("https://")
    assert z["samenvatting"].strip() and len(z["samenvatting"]) < 700
    assert re.fullmatch(r"\d{4}(-\d\d-\d\d)?", z["datum"])
    assert z["gerecht"] in {g[0] for g in gerechten.GERECHTEN if g[1] == z["stelsel"]}
    assert z["bron_id"] == uitspraken.normaliseer(z["bron_id"])
    assert len(leading_cases.citatie(z)) <= 200


def test_citaties_zijn_uniek():
    alle = [(z["stelsel"], c) for z in LEADING_CASES for c in (z["bron_id"], *z["parallel"])]
    assert len(alle) == len(set(alle))


@pytest.mark.parametrize("stelsel", ["EN", "US"])
def test_leerstukken_verwijzen_naar_zaken(stelsel):
    titels = {(z["stelsel"], z["bron_id"]): z["titel"] for z in LEADING_CASES}
    for code, label, citatie, kinderen in _bladen(SYSTEMATIEK[stelsel]):
        assert titels.get((stelsel, citatie)) == label, code
        assert kinderen == []


def test_geladen_met_metadata_en_zonder_tekst():
    with database.session() as s:
        leading_cases.zorg(s)  # andere testbestanden halen uitspraken weg uit de gedeelde database
        for z in LEADING_CASES:
            u = leading_cases.vind(s, z["stelsel"], z["bron_id"])
            assert u is not None and u.tekst is None and u.bron_url == z["bron_url"]
        u = leading_cases.vind(s, "EN", "[1932] UKHL 100")  # ook via de parallelle citatie
        assert u.citatie == "Donoghue v Stevenson [1932] AC 562" and u.gerecht.code == "EN-UKHL"
        assert leading_cases.vind(s, "US", "248 N.Y. 339").citatie == "Palsgraf v. Long Island Railroad Co., 248 N.Y. 339 (1928)"
        assert leading_cases.vind(s, "EN", "[1932] AC 56") is None


def _thema(s, begin):
    return s.scalar(select(Correspondentie).where(Correspondentie.titel.startswith(begin)))


def test_themapagina_toont_zaak(client):
    with database.session() as s:
        cid = _thema(s, "Onrechtmatige daad: algemene").id
        uid = leading_cases.vind(s, "EN", "[1932] AC 562").id
    html = client.get(f"/artikelen/thema/{cid}").text
    assert f'href="/uitspraken/{uid}"' in html and "<em>Donoghue v Stevenson</em> [1932] AC 562" in html
    assert "House of Lords" in html and "neighbour principle" in html and "Duty of care" in html
    assert "zaak:" not in re.sub(r'placeholder="[^"]*"', "", html)
    html = client.get(f"/uitspraken/{uid}").text
    assert "neighbour principle" in html and "Samenvatting van Synoptikon" in html and "Inhoudsindicatie" not in html
    assert "⚖ Donoghue v Stevenson" in client.get("/artikelen?ook=EN").text


def test_leerstuk_in_de_systematiek(client):
    with database.session() as s:
        blad = s.scalar(select(Systematiek).where(Systematiek.code == "EN-Z-DONOGHUE-STEVENSON"))
        duty, uid = blad.parent, leading_cases.vind(s, "EN", "[1932] AC 562").id
        ctx = correspondentie.Context(s)
        assert "Onrechtmatige daad: algemene grondslag" in {c.titel for c, _a in correspondentie.leden_in_knoop(ctx, duty)}
        assert correspondentie.tellingen(ctx, "EN")[duty.id] >= 1
        blad_id, duty_id = blad.id, duty.id
    r = client.get(f"/stelsels/EN/knoop/{blad_id}", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == f"/uitspraken/{uid}"
    html = client.get(f"/stelsels/EN/knoop/{duty_id}").text
    assert "Donoghue v Stevenson" in html and "zaak:" not in html and "6:162" in html
    html = client.get("/stelsels/EN").text
    assert "Donoghue v Stevenson" in html and "zaak:" not in html


def test_start_legt_ontbrekende_leerstukken_aan():
    """Ook de Amerikaanse tak, die een eigen rubriek is; de volgorde wordt die van de seed."""
    with database.session() as s:
        def rubrieken(stelsel):
            return [(k.code, k.volgorde) for k in s.scalars(
                select(Systematiek).where(Systematiek.stelsel_code == stelsel, Systematiek.parent_id.is_(None)).order_by(Systematiek.volgorde))]

        def takken():
            return set(s.scalars(select(Systematiek.code).where(Systematiek.code.like("%-LEER%") | Systematiek.code.like("%-Z-%"))))

        vooraf = rubrieken("US"), rubrieken("EN"), takken()
        assert "US-LEER" in dict(vooraf[0])

        def weg(k):
            for kind in list(k.kinderen):
                weg(kind)
            s.delete(k)

        for k in s.scalars(select(Systematiek).where(Systematiek.code.like("%-LEER"))).all():
            weg(k)
        s.flush()
        s.expire_all()
        for i, k in enumerate(s.scalars(select(Systematiek).where(Systematiek.stelsel_code == "US", Systematiek.parent_id.is_(None)).order_by(Systematiek.volgorde))):
            k.volgorde = (i + 1) * 10  # zoals een database van vóór de leerstukken
        s.flush()
        assert "US-LEER" not in dict(rubrieken("US")) and takken() < vooraf[2]
        leading_cases.bij_start(s)
        assert (rubrieken("US"), rubrieken("EN"), takken()) == vooraf
        s.rollback()


def test_start_vult_aan_zonder_verwijderde_leden_terug_te_zetten():
    with database.session() as s:
        c = _thema(s, "Onrechtmatige daad: algemene")
        aantal = len(c.artikelen)
        weg = next(a for a in c.artikelen if a.uitspraak and a.uitspraak.titel.startswith("Caparo"))
        s.delete(weg)
        s.flush()
        s.expire(c)
        leading_cases.bij_start(s)
        assert len(c.artikelen) == aantal - 1  # een beheerder haalde Caparo eruit: dat blijft zo
        for a in [a for a in c.artikelen if a.stelsel_code == "US"]:
            s.delete(a)
        s.flush()
        s.expire(c)
        leading_cases.bij_start(s)
        assert not c.voor("US")  # ook het laatste lid van een stelsel blijft weg
        s.scalar(select(Systematiek).where(Systematiek.code == leading_cases.EERSTE_KEER)).code = "OUD"
        s.flush()
        leading_cases.bij_start(s)
        assert c.voor("US")  # een database van vóór de leading cases: aanvullen
        rijen = s.scalar(select(func.count()).select_from(CorrespondentieArtikel))
        leading_cases.bij_start(s)
        assert s.scalar(select(func.count()).select_from(CorrespondentieArtikel)) == rijen
        s.rollback()


def test_ingelezen_uitspraak_blijft_van_de_importer():
    with database.session() as s:
        u = leading_cases.vind(s, "EN", "[2018] UKSC 4")
        u.tekst, u.titel, u.samenvatting = "[1] …", "Robinson (Appellant) v Chief Constable", "Inhoudsindicatie van de bron."
        s.flush()
        leading_cases.zorg(s)
        assert u.titel == "Robinson (Appellant) v Chief Constable" and "Caparo" in u.samenvatting
        s.rollback()


def test_bestaande_uitspraak_met_de_zaak_als_parallelle_vindplaats():
    """Staat de zaak er al onder een andere citatie, dan komt er geen tweede rij."""
    with database.session() as s:
        for citatie in ("[2018] UKSC 4", "[1932] AC 562"):  # zonder en met een parallelle vindplaats in de seed
            u = leading_cases.vind(s, "EN", citatie)
            u.bron_id, u.parallel = "ANDERE-ID", json.dumps([citatie])
            s.flush()
            assert leading_cases.zorg(s) == []
            assert leading_cases.vind(s, "EN", citatie) is u
        s.rollback()


def test_andere_zaak_op_dezelfde_bladzijde_maakt_plaats():
    with database.session() as s:
        leading_cases.zorg(s)
        u = leading_cases.vind(s, "US", "503 U.S. 318")
        u.titel, u.tekst, u.samenvatting, u.bron_url = "Iets v. Anders", "x", "Syllabus.", "https://www.courtlistener.com/opinion/77/iets/"
        u.datum = date(1992, 3, 25)  # een dag later: niet dezelfde zaak
        s.flush()
        assert [n.titel for n in leading_cases.zorg(s)] == ["Nationwide Mutual Insurance Co. v. Darden"]
        assert (u.bron_id, u.samenvatting) == ("CourtListener 77", "Syllabus.")
        s.rollback()


def test_andere_schrijfwijze_van_dezelfde_zaak_blijft_staan():
    """De naam bij CourtListener kan afwijken; de dag van de uitspraak is dan dezelfde."""
    with database.session() as s:
        leading_cases.zorg(s)
        u = leading_cases.vind(s, "US", "503 U.S. 318")
        u.titel, u.tekst, u.bron_url = "Nationwide Mutual v. R. T. Darden", "x", "https://www.courtlistener.com/opinion/77/iets/"
        assert u.datum
        s.flush()
        assert leading_cases.zorg(s) == []
        assert leading_cases.vind(s, "US", "503 U.S. 318") is u and u.titel == "Nationwide Mutual v. R. T. Darden"
        s.rollback()


def test_zaak_onder_haar_nummer_schuift_door_naar_haar_vindplaats():
    """CourtListener stond er eerder dan de seed, en een andere zaak op die bladzijde had de vindplaats al."""
    with database.session() as s:
        leading_cases.zorg(s)
        eigen = leading_cases.vind(s, "US", "503 U.S. 318")
        eigen.bron_id, eigen.parallel = "CourtListener 78", '["503 U.S. 318", "112 S. Ct. 1344"]'
        eigen.tekst, eigen.bron_url = "x", "https://www.courtlistener.com/opinion/78/darden/"
        s.flush()
        ander = Uitspraak(stelsel_code="US", bron_id="503 U.S. 318", citatie="y", titel="Iets v. Anders", tekst="y", parallel='["1 S. Ct. 1"]',
                          bron_url="https://www.courtlistener.com/opinion/77/iets/")
        derde = Uitspraak(stelsel_code="US", bron_id="CourtListener 76", citatie="z", titel="Nog v. Iemand", tekst="z",
                          parallel='["503 U.S. 318"]', bron_url="https://www.courtlistener.com/opinion/76/nog/")
        s.add_all([ander, derde])
        s.flush()
        for _ in range(2):
            assert leading_cases.zorg(s) == []
            assert (eigen.bron_id, uitspraken.parallellen(eigen)) == ("503 U.S. 318", ["112 S. Ct. 1344"])
            assert (ander.bron_id, uitspraken.parallellen(ander)) == ("CourtListener 77", ["503 U.S. 318", "1 S. Ct. 1"])
            assert derde.bron_id == "CourtListener 76"
        s.rollback()


def test_start_zoekt_de_zaken_op_met_de_index():
    """Met honderdduizenden Amerikaanse uitspraken mag een start ze niet allemaal lezen."""
    vragen = []
    with database.session() as s:
        leading_cases.zorg(s)
        luister = lambda c, cur, sql, par, ctx, many: vragen.append((sql, par))  # noqa: E731
        event.listen(s.get_bind(), "before_cursor_execute", luister)
        try:
            leading_cases.zorg(s)
        finally:
            event.remove(s.get_bind(), "before_cursor_execute", luister)
        plannen = [r[3] for sql, par in vragen if "FROM uitspraak" in sql
                   for r in s.connection().exec_driver_sql("EXPLAIN QUERY PLAN " + sql, par)]
        assert plannen and all("bron_id=?" in p for p in plannen if "uitspraak" in p), plannen
        s.rollback()


def test_zaak_met_de_hand_toevoegen(client):
    with database.session() as s:
        cid = _thema(s, "Stichting").id
        assert "Donoghue v Stevenson" not in {a.uitspraak.titel for a in s.get(Correspondentie, cid).artikelen if a.uitspraak}
    client.post(f"/artikelen/thema/{cid}/artikel", data={"stelsel_code": "EN", "verwijzing": "zaak:[1932] UKHL 100"})
    with database.session() as s:
        a = next(a for a in s.get(Correspondentie, cid).artikelen if a.uitspraak and a.uitspraak.titel == "Donoghue v Stevenson")
        s.delete(a)
    assert client.post(f"/artikelen/thema/{cid}/artikel", data={"stelsel_code": "EN", "verwijzing": "zaak:[1900] AC 1"}).status_code == 400

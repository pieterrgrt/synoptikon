"""Unierecht: catalogus, werking per soort, omzetting en de koppeling met nationale artikelen."""
from datetime import date

from synoptikon import db as database
from synoptikon.models import EuHandeling, EuNim, Omzetting
from synoptikon.services.artikelen import Ref, lees, sleutel
from synoptikon.services.eu import omzettingen_voor_artikel
from synoptikon.services.eu_logica import status


def test_seed_legt_omzettingen_en_roepnamen_vast():
    with database.session() as s:
        h = s.get(EuHandeling, "32019L0771")
        assert h.roepnaam == "Richtlijn verkoop van goederen"
        nl = [o for o in h.omzettingen if o.stelsel_code == "NL"]
        assert {(o.nummer, o.tot) for o in nl} >= {("7:5", "7:25"), ("7:18a", None)}
        assert all(not o.geverifieerd for o in h.omzettingen)


def test_artikel_vindt_zijn_richtlijn_via_bereik():
    with database.session() as s:
        celexen = {o.celex for o in omzettingen_voor_artikel(s, Ref("NL", "7:18a"))}
        assert "32019L0771" in celexen
        assert {o.celex for o in omzettingen_voor_artikel(s, Ref("DE", "307"))} == {"31993L0013"}
        assert omzettingen_voor_artikel(s, Ref("DE", "929")) == []


def test_werking_richtlijn_en_status():
    h = EuHandeling(celex="32019L0771", soort="richtlijn", variant="basis", titel="x", omzettingstermijn=date(2021, 7, 1))
    st = status(h, {"NL": 1}, {"NL": 2}, vandaag=date(2026, 1, 1))
    assert st.termijn_verstreken is True
    assert any("Faccini Dori" in (r.bron or "") for r in st.werking)
    assert st.harmonisatie[0] == "maximum"
    assert st.per_stelsel["NL"].startswith("1 omzettingsmaatregel gemeld")
    assert "verstreken" in st.per_stelsel["FR"]
    assert "Brexit" in st.per_stelsel["EN"]  # termijn na 31-12-2020 en geen Britse maatregel
    assert "geen lidstaat" in st.per_stelsel["CH"]


def test_werking_verordening_kent_geen_omzetting():
    h = EuHandeling(celex="32016R0679", soort="verordening", variant="basis", titel="x", in_werking=date(2016, 5, 24))
    st = status(h, {"DE": 3}, {}, vandaag=date(2026, 1, 1))
    assert st.termijn_verstreken is None
    assert any("Variola" in (r.bron or "") for r in st.werking)
    assert st.per_stelsel["DE"] == "rechtstreeks toepasselijk; 3 uitvoeringsmaatregelen gemeld"
    assert "assimilated law" in st.per_stelsel["EN"]


def test_italiaanse_rangtelwoorden():
    assert lees("IT", "art. 135-vicies-ter c. cons.").nummer == "135-vicies-ter"
    volgorde = sorted(["135-vicies-ter", "135-vicies", "135-bis", "135-duodevicies", "135"], key=lambda n: sleutel("IT", n))
    assert volgorde == ["135", "135-bis", "135-duodevicies", "135-vicies", "135-vicies-ter"]


def test_eu_paginas(client):
    with database.session() as s:
        s.add(EuNim(celex="32019L0771", land="NLD", nim_id="72019L0771NLD_1", titel="Implementatiewet Richtlijn verkoop van goederen", soort_akte="Wet"))
    r = client.get("/eu/32019L0771")
    assert r.status_code == 200
    assert "Richtlijn verkoop van goederen" in r.text and "Faccini Dori" in r.text
    assert "art. 7:18a BW" in r.text and "Implementatiewet Richtlijn verkoop van goederen" in r.text
    assert "niet geverifieerd" in r.text
    r = client.get("/eu?q=verkoop")
    assert r.status_code == 200 and "/eu/32019L0771" in r.text
    r = client.get("/eu/omzetting")
    assert r.status_code == 200 and "Uitvoeringswet Algemene verordening gegevensbescherming" in r.text
    assert client.get("/eu/32099R9999").status_code == 404


def test_artikelpagina_toont_europese_herkomst(client):
    r = client.get("/artikelen/NL/7:18a")
    assert r.status_code == 200
    assert "Europese herkomst" in r.text and "/eu/32019L0771" in r.text


def test_koppeling_toevoegen_en_verifieren(client):
    r = client.post("/eu/32019L0771/omzetting", data={"stelsel_code": "DE", "verwijzing": "§ 477 BGB", "eu_artikel": "11", "soort": "omzetting"},
                    follow_redirects=False)
    assert r.status_code == 303
    with database.session() as s:
        o = s.query(Omzetting).filter_by(celex="32019L0771", stelsel_code="DE", nummer="477").one()
        assert o.geverifieerd and o.eu_artikel == "11"
        oid = o.id
    client.post(f"/eu/32019L0771/omzetting/{oid}/geverifieerd")
    with database.session() as s:
        assert s.get(Omzetting, oid).geverifieerd is False
    assert client.post("/eu/32019L0771/omzetting", data={"stelsel_code": "DE", "verwijzing": "", "wet_titel": ""}).status_code == 400


def _cellar_handeling(celex, datum):
    from synoptikon.importers.cellar import Handeling
    return Handeling(celex=celex, soort="verordening", variant="basis", nummer=None, titel=celex, datum=datum, in_werking=None, toepassing=None,
                     geldig_tot=None, omzettingstermijn=None, eer=False, eli=None)


def test_datums_worden_als_tekst_geaggregeerd():
    """MIN/MAX over xsd:date geeft in Cellar willekeurige datums (december 2026)."""
    from synoptikon.importers import cellar
    for naam in ("datum", "in", "tot", "omz"):
        assert "STR(?v)" in cellar._EIGENSCHAPPEN[naam][1]
    assert cellar._EIGENSCHAPPEN["tot"][1].startswith("MAX")  # 2011/83: 2021-12-31 én 9999-12-31, dus onbepaald


def test_catalogus_met_foute_datums_wordt_geweigerd():
    import pytest

    from synoptikon.importers import cellar
    goed = [_cellar_handeling(f"32016R{i:04}", date(2016, 4, 27)) for i in range(200)]
    cellar.controleer_datums(goed + [_cellar_handeling("32015R0001", date(2018, 1, 1))])  # een enkele uitzondering mag
    with pytest.raises(cellar.OnbetrouwbareDatums, match="32016R0679"):
        cellar.controleer_datums(goed[:5] + [_cellar_handeling("32016R0679", date(2023, 10, 4))])


def test_versie_volgt_de_herstelde_datum():
    from synoptikon.models import Wettekst
    from synoptikon.services.eu import _herstel_versies
    with database.session() as s:
        for celex in ("32018R9991", "32018R9992"):
            s.add(EuHandeling(celex=celex, soort="verordening", variant="basis", titel="x", datum=date(2018, 11, 28)))
        s.add(Wettekst(stelsel_code="EU", wet_id="32018R9991", titel="x", versie="2026-10-07"))
        s.add(Wettekst(stelsel_code="EU", wet_id="32018R9992", titel="x", versie="2024-01-01 (konsolidiert)"))
        s.flush()
        _herstel_versies(s)
        s.flush()
        versies = {w.wet_id: w.versie for w in s.query(Wettekst).filter(Wettekst.wet_id.like("32018R999%"))}
        assert versies == {"32018R9991": "2018-11-28", "32018R9992": "2024-01-01 (konsolidiert)"}
        s.rollback()


def test_catalogusimport_wist_oude_nummers_bij_haakjes(monkeypatch):
    """Een bestaande rij met een CELEX met haakjes houdt geen oud nummer na de catalogusimport (review #66)."""
    from contextlib import nullcontext

    from sqlalchemy import select

    from synoptikon.importers import cellar
    from synoptikon.services.eu import werk_catalogus_bij

    with database.session() as s:
        s.add(EuHandeling(celex="31958R0001(01)", soort="verordening", variant="basis", nummer="1958/1", titel="oud"))
        s.add(EuHandeling(celex="32000Y1114(01)", soort="verordening", variant="basis", nummer="2000/1114", titel="oud"))
        s.add(Omzetting(celex="32000Y1114(01)", stelsel_code="DE", wet="BGB", nummer="1"))
        s.flush()
        monkeypatch.setattr(cellar, "verbinding", lambda: nullcontext(object()))
        monkeypatch.setattr(cellar, "repertorium", lambda c: [("13.30", "x", None)])
        monkeypatch.setattr(cellar, "rubrieken", lambda c: {})
        monkeypatch.setattr(cellar, "handelingen", lambda c: [_cellar_handeling("31958R0001(01)", date(1958, 1, 1))])
        werk_catalogus_bij(s, nims=False)
        over = s.execute(select(EuHandeling.celex, EuHandeling.nummer).where(EuHandeling.celex.like("%(%"), EuHandeling.nummer.is_not(None))).all()
        assert over == []
        assert s.get(EuHandeling, "31958R0001(01)").nummer is None
        assert s.get(EuHandeling, "32000Y1114(01)").nummer is None
        s.rollback()


def test_oude_catalogus_wacht_niet_op_deel_1(monkeypatch):
    from datetime import datetime

    from synoptikon.importers import bijwerken, cellar
    from synoptikon.services import eu
    gedraaid = []
    monkeypatch.setattr(eu, "werk_catalogus_bij", lambda s, nims: gedraaid.append(1) or dict(handelingen=1, nieuw=0, vervallen=0, rubrieken=0, nims=0))

    def ronde():
        bijwerken.Ronde(database.session_factory(), bronnen=["eu-catalogus"], deel=(4, 7), melder=lambda t: None).draai()

    monkeypatch.setattr(cellar, "DATUMS_SINDS", datetime(2000, 1, 1))
    ronde()
    assert not gedraaid
    monkeypatch.setattr(cellar, "DATUMS_SINDS", datetime(2100, 1, 1))
    ronde()
    assert gedraaid


def test_mede_omzettingen_overlap_geen_overlap_en_onbekend():
    from synoptikon.services.eu import _artikelbereik, mede_omzettingen

    assert _artikelbereik("5") == (5, 5) and _artikelbereik("10–12") == (10, 12) and _artikelbereik("x") is None
    celex = "39999L0001"
    with database.session() as s:
        s.add(EuHandeling(celex=celex, soort="richtlijn", variant="basis", titel="Proefrichtlijn"))
        s.flush()
        eigen = Omzetting(celex=celex, eu_artikel="5", stelsel_code="NL", nummer="1:1", soort="omzetting")
        s.add_all([
            eigen,
            Omzetting(celex=celex, eu_artikel="4–6", stelsel_code="DE", nummer="1", soort="omzetting"),  # overlap
            Omzetting(celex=celex, eu_artikel="9", stelsel_code="FR", nummer="2", soort="omzetting"),  # geen overlap
            Omzetting(celex=celex, eu_artikel=None, stelsel_code="IT", nummer="3", soort="uitvoering"),  # onbekend
            Omzetting(celex=celex, eu_artikel="5", stelsel_code="ES", nummer="4", soort="verwijzing"),  # andere soort
        ])
        s.flush()
        uit = mede_omzettingen(s, [eigen], ["NL", "DE", "FR", "IT", "ES"])
        assert len(uit) == 1
        assert [(m.omzetting.stelsel_code, m.artikel_onbekend) for m in uit[0][1]] == [("DE", False), ("IT", True)]
        assert mede_omzettingen(s, [eigen], ["NL", "DE"])[0][1][0].omzetting.stelsel_code == "DE"
        s.rollback()


def test_artikel_toont_zelfde_handeling_in_andere_stelsels(client):
    r = client.get("/artikelen/NL/6:185")
    assert r.status_code == 200
    assert "Zelfde handeling in andere stelsels" in r.text and "ProdHaftG" in r.text and "C. civ." in r.text

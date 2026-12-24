"""Het vinkje "nagekeken" bij de leden van de correspondentietabel."""
from sqlalchemy import select, text

from synoptikon import db as database
from synoptikon.config import settings
from synoptikon.models import Correspondentie, CorrespondentieArtikel, Systematiek
from synoptikon.seed import markeer_nagekeken
from synoptikon.seed.nagekeken import NAGEKEKEN
from synoptikon.services.artikelen import Ref, lees
from synoptikon.services.leren import Bouwer


def _thema(s, titel):
    return s.scalar(select(Correspondentie).where(Correspondentie.titel == titel))


def test_elke_nagekeken_verwijzing_staat_in_de_tabel():
    """Een verwijzing die niet meer klopt (thema hernoemd, bereik veranderd) mag niet stil wegvallen."""
    assert len(NAGEKEKEN) == 30
    with database.session() as s:
        for titel, refs in NAGEKEKEN.items():
            geverifieerd = {a.ref for a in _thema(s, titel).artikelen if a.geverifieerd}
            assert geverifieerd == {lees(*r) for r in refs}, titel


def test_alleen_wat_is_nagekeken_krijgt_het_vinkje():
    with database.session() as s:
        c = _thema(s, "Handelingsbekwaamheid")
        assert {a.stelsel_code for a in c.artikelen if a.geverifieerd} == {"NL", "DE", "FR"}
        # Een later toegevoegd artikel lift niet mee met het thema.
        nieuw = CorrespondentieArtikel(stelsel_code="NL", nummer="3:33", volgorde=999)
        c.artikelen.append(nieuw)
        s.flush()
        markeer_nagekeken(s)
        assert nieuw.geverifieerd is False
        s.rollback()
        assert not any(a.geverifieerd for a in _thema(s, "Misbruik van recht").artikelen)


def test_bestaande_database_krijgt_de_kolom_en_de_vinkjes():
    telling = "SELECT count(*), sum(geverifieerd) FROM correspondentie_artikel"
    with database.engine().begin() as conn:
        voor = tuple(conn.execute(text(telling)).one())
        conn.execute(text("ALTER TABLE correspondentie_artikel DROP COLUMN geverifieerd"))
    database.init_db()
    with database.engine().begin() as conn:
        assert tuple(conn.execute(text(telling)).one()) == voor


def test_label_op_de_pagina_s(client):
    with database.session() as s:
        ids = {t: _thema(s, t).id for t in ("Vruchtgebruik", "Misbruik van recht")}
    assert "niet geverifieerd" in client.get(f"/artikelen/thema/{ids['Misbruik van recht']}").text
    html = client.get(f"/artikelen/thema/{ids['Vruchtgebruik']}").text
    assert "art. 3:201 BW" in html and "niet geverifieerd" not in html.split("art. 3:201 BW")[1].split("§ 1030 BGB")[0]
    assert "koppelingen zijn nagekeken" in client.get("/artikelen").text


def test_zelf_toegevoegd_telt_als_nagekeken_alleen_bij_de_beheerder(client, monkeypatch):
    from synoptikon.routes import artikelen

    def maak(titel):
        r = client.post("/artikelen/thema", data={"titel": titel, "stelsel_code": "NL", "verwijzing": "6:162"}, follow_redirects=False)
        cid = int(r.headers["location"].rsplit("/", 1)[-1])
        client.post("/artikelen/koppel", data={"thema_id": cid, "stelsel_code": "DE", "verwijzing": "§ 826"})
        with database.session() as s:
            uit = [a.geverifieerd for a in s.get(Correspondentie, cid).artikelen]
        client.post(f"/artikelen/thema/{cid}/verwijderen")
        return uit

    assert maak("Vinkje beheerder") == [True, True]
    monkeypatch.setattr(artikelen, "is_beheerder", lambda request: False)
    assert maak("Vinkje redacteur") == [False, False]


def test_label_op_de_systematiekpagina(client):
    with database.session() as s:
        kid = s.scalar(select(Systematiek.id).where(Systematiek.code == "BW-3-4-2"))
    regels = client.get(f"/stelsels/NL/knoop/{kid}").text.split("<li>")
    nagekeken = [r for r in regels if "· Overdracht tot zekerheid en fiducie" in r]
    assert any("§ 930 BGB" in r and "niet geverifieerd" not in r for r in nagekeken)
    assert any("§ 929 BGB" in r and "niet geverifieerd" in r for r in regels)
    with database.session() as s:
        boek = s.scalar(select(Systematiek.id).where(Systematiek.code == "BW-3"))
    html = client.get(f"/stelsels/NL/knoop/{boek}").text  # hier heeft een thema meer artikelen, met een komma ertussen
    assert "</a>, <a" in html and "</a> ," not in html


def test_wunderkammer_krijgt_het_vinkje(anoniem, monkeypatch):
    monkeypatch.setattr(settings, "wk_token", "t" * 32)
    data = anoniem.get("/api/wk/themen", headers={"Authorization": "Bearer " + "t" * 32}).json()
    leden = {c["titel"]: c["artikelen"] for c in data["correspondenties"]}
    assert {a["stelsel"] for a in leden["Vruchtgebruik"] if a["geverifieerd"]} == {"NL", "DE", "FR"}
    assert not any(a["geverifieerd"] for a in leden["Misbruik van recht"])
    with database.session() as s:
        t = {x["citeer"]: x["geverifieerd"] for x in Bouwer(s).tegenhangers(Ref("NL", "3:201"))}
    assert t["§ 1030 BGB"] is True

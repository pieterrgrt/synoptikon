"""Stelsels zonder nagekeken bronvoorwaarden (config.verborgen_stelsels) ziet alleen de beheerder."""
import threading

import pytest
from sqlalchemy import func, select

from synoptikon import db as database, verborgen
from synoptikon.config import settings
from synoptikon.models import Antwoord, AntwoordBron, Begrip, BegripRelatie, Bron, Kaart, Leerlijst, Notitie, Onderzoek, Profiel, Stelsel, Systematiek, Vraag, VraagBegrip, Wettekst, Wijziging, WettekstArtikel
from synoptikon.services import bibliotheek, claude, stelselkeuze, tellingen, zoeken

from test_nieuw_account import lezer  # noqa: F401

WOORD = "verborgentestwoord"


@pytest.fixture
def grieks():
    """Een Griekse wet, een bron, een antwoord en een begrip met een relatie naar een zichtbaar begrip."""
    with database.session() as s:
        w = Wettekst(stelsel_code="GR", wet_id="verborgen-test", titel="Verborgen wet GR", versie="1", taal="el", kern=True,
                     bron_url="https://www.lawspot.gr/x")
        w.artikelen = [WettekstArtikel(nummer="1", tekst=f"Tekst {WOORD}", volgorde=1)]
        b = Bron(stelsel_code="GR", soort="wet", citeertitel=f"art. 1 {WOORD}", tekst=WOORD, taal="el")
        g = Begrip(stelsel_code="GR", term=f"{WOORD}-gr", taal="el")
        nl = Begrip(stelsel_code="NL", term="zichtbaar-verborgentest", taal="nl")
        v = Vraag(slug="verborgen-test", titel="Vraag bij verborgen stelsel")
        s.add_all([w, b, g, nl, v])
        s.flush()
        a = Antwoord(vraag_id=v.id, stelsel_code="GR", kern=f"Kern {WOORD}")
        s.add_all([a, BegripRelatie(van_id=nl.id, naar_id=g.id, type="verwant"), VraagBegrip(vraag_id=v.id, begrip_id=g.id)])
        s.flush()
        s.add(AntwoordBron(antwoord_id=a.id, bron_id=b.id, rol="hoofdregel"))
        ids = dict(wet=w.id, artikel=w.artikelen[0].id, bron=b.id, begrip=g.id, nl=nl.id)
    tellingen._cache.clear()
    bibliotheek._cache.clear()
    yield ids
    tellingen._cache.clear()
    bibliotheek._cache.clear()
    with database.session() as s:
        s.delete(s.query(Vraag).filter_by(slug="verborgen-test").one())
        s.flush()
        for model, i in ((Wettekst, "wet"), (Begrip, "begrip"), (Begrip, "nl"), (Bron, "bron")):
            s.delete(s.get(model, ids[i]))


@pytest.fixture
def als_ander():
    token = verborgen._nu.set(settings.verborgen_stelsels)
    yield
    verborgen._nu.reset(token)


def _paden(ids):
    return ["/stelsels/GR", "/stelsels/GR/wetten", f"/stelsels/GR/wet/{ids['wet']}", f"/bronnen/{ids['bron']}", f"/begrippen/{ids['begrip']}"]


def test_adressen_bestaan_niet_voor_een_lezer(lezer, grieks):  # noqa: F811
    for pad in _paden(grieks):
        assert lezer.get(pad).status_code == 404, pad


def test_beheerder_ziet_ze_wel(client, grieks):
    for pad in _paden(grieks):
        assert client.get(pad).status_code == 200, pad
    assert WOORD in client.get("/opzoeken", params={"q": WOORD}).text


def test_overzichten_en_zoeken_van_een_lezer(lezer, grieks):  # noqa: F811
    for pad in ("/", "/stelsels", "/wetteksten", "/begrippen", "/bronnen", "/artikelen", "/profiel", "/welkom", "/bewaard",
                "/vragen/verborgen-test", f"/begrippen/{grieks['nl']}", "/begrippen/export.json"):
        r = lezer.get(pad)
        assert r.status_code == 200, pad
        assert WOORD not in r.text and "/stelsels/GR" not in r.text and "Verborgen wet GR" not in r.text, pad
    # de zoekterm zelf staat in het zoekveld, het fragment niet
    for pad, q in (("/opzoeken", {"q": WOORD}), ("/opzoeken", {"q": WOORD, "stelsel": "GR"}), ("/artikelen", {"q": WOORD})):
        r = lezer.get(pad, params=q)
        assert r.status_code == 200, pad
        assert "lawspot" not in r.text and f"<mark>{WOORD}" not in r.text and "Verborgen wet GR" not in r.text


@pytest.fixture
def eigen_inhoud(grieks):
    """Notities, een onderzoek en de geschiedenis ervan: tekst van een redacteur die een verborgen stelsel noemt."""
    from synoptikon.services import wijzigingen

    token = wijzigingen._auteur.set(wijzigingen.Auteur(1, "Beheerder"))
    try:
        with database.session() as s:
            v = s.query(Vraag).filter_by(slug="verborgen-test").one()
            a = v.antwoorden[0]
            a.kern = f"Nieuwe kern {WOORD}"
            a.bronnen[0].notitie = f"Annotatie {WOORD}"
            n = Notitie(vraag_id=v.id, stelsel_code="GR", tekst=f"Notitie {WOORD}")
            s.add_all([n, Notitie(vraag_id=v.id, tekst="Algemene notitie blijft"),
                       Onderzoek(vraag_id=v.id, stelsels="NL,GR", status="klaar",
                                 resultaat={"synthese": f"Synthese {WOORD}", "stelsels": []})])
            s.flush()
            ids = dict(antwoord=a.id, antwoord_bron=a.bronnen[0].id, notitie=n.id)
    finally:
        wijzigingen._auteur.reset(token)
    yield ids
    with database.session() as s:
        for w in s.scalars(select(Wijziging)):
            if WOORD in str((w.oud, w.nieuw)) or "Algemene notitie blijft" in str(w.nieuw):
                s.delete(w)


def test_notities_onderzoek_en_geschiedenis(lezer, grieks, eigen_inhoud):  # noqa: F811
    for pad in ("/vragen/verborgen-test", "/vragen/verborgen-test/export.md", "/vragen/verborgen-test/print", "/wijzigingen"):
        r = lezer.get(pad)
        assert r.status_code == 200, pad
        assert WOORD not in r.text, pad
    assert "Algemene notitie blijft" in lezer.get("/vragen/verborgen-test/export.md").text
    assert "Algemene notitie blijft" in lezer.get("/wijzigingen").text
    # ook als het id eerder van een zichtbare, verwijderde rij was
    with database.session() as s:
        s.add(Wijziging(soort="antwoord", rij_id=eigen_inhoud["antwoord"], actie="verwijderd",
                        oud={"stelsel_code": "NL", "kern": f"Oude rij {WOORD}"}))
    for soort, i in eigen_inhoud.items():
        assert lezer.get(f"/geschiedenis/{soort}/{i}").status_code == 404, soort


def test_beheerder_ziet_notities_en_geschiedenis(client, grieks, eigen_inhoud):
    assert WOORD in client.get("/vragen/verborgen-test").text
    assert f"Notitie {WOORD}" in client.get("/vragen/verborgen-test/export.md").text
    for soort, i in eigen_inhoud.items():
        r = client.get(f"/geschiedenis/{soort}/{i}")
        assert r.status_code == 200 and WOORD in r.text, soort


def test_kaarten_in_een_gedeelde_lijst(grieks, als_ander):
    with database.session() as s:
        lijst = Leerlijst(profiel_id=1, naam="verborgen-kaarten")
        lijst.kaarten = [Kaart(uid=f"verborgen-{c}", soort="artikel", stelsel_code=c) for c in ("GR", "NL", None)]
        s.add(lijst)
        s.commit()
        s.expunge_all()
        lijst = s.scalar(select(Leerlijst).where(Leerlijst.naam == "verborgen-kaarten"))
        assert [k.stelsel_code for k in lijst.kaarten] == ["NL", None]
        s.delete(lijst)  # ook met een kaart die dit profiel niet ziet


def test_elke_query(grieks, als_ander):
    with database.session() as s:
        assert s.get(Stelsel, "GR") is None and s.get(Stelsel, "NL") is not None
        assert s.get(WettekstArtikel, grieks["artikel"]) is None
        assert s.scalar(select(func.count(Wettekst.id)).where(Wettekst.stelsel_code.in_(("GR", "TR")))) == 0
        assert s.scalar(select(func.count()).select_from(Systematiek).where(Systematiek.stelsel_code == "GR")) == 0
        assert zoeken.wetsartikelen(s, WOORD) == [] == zoeken.wetsartikelen(s, WOORD, "GR")
        assert zoeken.zoek(s, WOORD).aantal == 0
        assert claude.voer_uit(s, "wetteksten_doorzoeken", {"zoektermen": WOORD}) == {"treffers": []}
        assert claude.voer_uit(s, "eigen_bronnen_doorzoeken", {"zoektermen": WOORD}) == {"bronnen": []}


def test_cache_niet_gedeeld_met_de_beheerder(grieks):
    with database.session() as s:
        assert "GR" in stelselkeuze.aantallen(s)
        assert "GR" in {l.code for l in bibliotheek.overzicht(s).landen}
        token = verborgen._nu.set(settings.verborgen_stelsels)
        try:
            assert "GR" not in stelselkeuze.aantallen(s)
            assert "GR" not in {l.code for l in bibliotheek.overzicht(s).landen}
        finally:
            verborgen._nu.reset(token)
        assert "GR" in stelselkeuze.aantallen(s)


def test_thread_neemt_het_mee(als_ander):
    gezien = []
    for functie in (verborgen.mee(lambda: gezien.append(verborgen.nu())), lambda: gezien.append(verborgen.nu())):
        t = threading.Thread(target=functie)
        t.start()
        t.join()
    assert gezien == [settings.verborgen_stelsels, ()]


def test_eerdere_keuze_van_een_profiel(als_ander):
    assert Profiel(stelsels="NL,GR,DE").stelsel_codes == ["NL", "DE"]


def test_een_dollar_per_nieuwe_gebruiker():
    assert settings.llm_profiel_usd == 1.0
    assert claude.grens(Profiel(rol="lezer")) == 1.0 and claude.grens(Profiel(rol="beheerder")) is None

"""De taal van eigen inhoud (Profiel.inhoudstaal): wat een redacteur in het Duits schrijft, is geen 'vertaling'.

Een Duitse lezer ziet de tekst zoals hij geschreven is; een Nederlandse lezer de vertaling als die er is, anders het
Duits. Wie in het Nederlands schrijft, merkt niets: dat blijft de standaard.
"""
from sqlalchemy import select

from synoptikon import db as database
from synoptikon import i18n
from synoptikon.models import InhoudTaal, Profiel, Vraag
from synoptikon.services import vertalen

TITEL = "Wann geht das Eigentum an einer beweglichen Sache über?"


def _profiel(client, inhoudstaal):
    return client.post("/profiel/gegevens", data={"naam": "Beheerder", "taal": "nl", "inhoudstaal": inhoudstaal},
                       follow_redirects=False)


def test_duits_geschreven_inhoud_krijgt_de_taal_van_de_schrijver(client):
    assert _profiel(client, "de").status_code == 303
    r = client.post("/vragen/nieuw", data={"titel": TITEL, "tags": "Sachenrecht, Übereignung"}, follow_redirects=False)
    assert r.status_code == 303
    _profiel(client, "nl")
    with database.session() as s:
        assert s.get(Profiel, 1).inhoudstaal is None  # Nederlands wordt niet opgeslagen: dat is de standaard
        v = s.scalar(select(Vraag).where(Vraag.titel == TITEL))
        slug = v.slug
        talen = {r.hash: r.taal for r in s.scalars(select(InhoudTaal))}
        assert talen[i18n.sleutel(TITEL)] == "de"
        assert talen[i18n.sleutel("Übereignung")] == "de"  # tags apart, zoals vt ze toont
        vertalen.zet(s, "nl", TITEL, "Wanneer gaat de eigendom van een roerende zaak over?")
        vertalen.zet(s, "de", TITEL, "Dit mag nooit verschijnen")  # een 'vertaling' in de eigen taal telt niet

    i18n.geheugen.ongeldig()
    # Nederlandse lezer: de vertaling.
    assert "Wanneer gaat de eigendom" in client.get(f"/vragen/{slug}").text
    # Duitse lezer: zoals geschreven.
    client.post("/taal", data={"taal": "de", "terug": "/"})
    html = client.get(f"/vragen/{slug}").text
    assert TITEL in html and "Dit mag nooit" not in html
    # Franse lezer zonder vertaling: het Duits.
    client.post("/taal", data={"taal": "fr", "terug": "/"})
    assert TITEL in client.get(f"/vragen/{slug}").text
    client.post("/taal", data={"taal": "nl", "terug": "/"})


def test_nederlandse_redacteur_legt_niets_vast(client):
    _profiel(client, "nl")
    titel = "Wanneer is een overeenkomst nietig wegens strijd met de goede zeden?"
    client.post("/vragen/nieuw", data={"titel": titel}, follow_redirects=False)
    with database.session() as s:
        assert s.get(InhoudTaal, i18n.sleutel(titel)) is None


def test_vt_zonder_andere_talen_raakt_niets():
    i18n.zet_taal("nl")
    assert i18n.vt("Een tekst") == "Een tekst" and not i18n.is_vertaald("Een tekst")


def test_vertaalgeheugen_gaat_uit_van_de_taal_van_elke_tekst(client):
    """/vertalingen, export en import: een Duitse tekst heeft het Nederlands als doeltaal en het Duits niet."""
    _profiel(client, "de")
    titel = "Wann ist ein Vertrag wegen Sittenwidrigkeit nichtig?"
    client.post("/vragen/nieuw", data={"titel": titel}, follow_redirects=False)
    _profiel(client, "nl")
    nl_titel = "Wanneer verjaart een vordering uit onrechtmatige daad?"
    client.post("/vragen/nieuw", data={"titel": nl_titel}, follow_redirects=False)
    with database.session() as s:
        items = {b.tekst: b for b in vertalen.bronteksten(s)}
        assert items[titel].taal == "de" and items[nl_titel].taal == "nl"
        assert titel in vertalen.ontbrekend(s, "nl") and nl_titel not in vertalen.ontbrekend(s, "nl")
        assert titel not in vertalen.ontbrekend(s, "de") and nl_titel in vertalen.ontbrekend(s, "de")
        stand = vertalen.stand(s)
        assert "nl" in stand and stand["nl"][1] < stand["de"][1]
        # Import: geen 'vertaling' in de eigen taal, en geen Nederlandse 'vertaling' van Nederlandse tekst.
        n = vertalen.laad(s, "de", {titel: "Fout", nl_titel: "Eine Frage"})
        assert n == 1
        assert vertalen.laad(s, "nl", {titel: "Wanneer is een overeenkomst nietig?", nl_titel: "Fout"}) == 1
        nl = vertalen.vertalingen(s, "nl")
        assert nl[i18n.sleutel(titel)].tekst == "Wanneer is een overeenkomst nietig?" and i18n.sleutel(nl_titel) not in nl

    h = i18n.sleutel(titel)
    html = client.get("/vertalingen?doel=nl&toon=alles").text
    assert f'id="v-{h}"' in html and 'lang="de"' in html
    assert f'id="v-{h}"' not in client.get("/vertalingen?doel=de&toon=alles").text
    r = client.post("/vertalingen", data={"doel": "de", "h": h, "tekst": "Fout"}, follow_redirects=False)
    assert r.status_code == 400
    r = client.post("/vertalingen", data={"doel": "nl", "h": h, "tekst": "Wanneer is een overeenkomst nietig?"},
                    follow_redirects=False)
    assert r.status_code == 303
    with database.session() as s:
        assert vertalen.vertalingen(s, "nl")[h].herkomst == "eigen"


def test_nederlands_is_alleen_doeltaal_als_er_tekst_in_een_andere_taal_is():
    nl = vertalen.Brontekst("a", "Een tekst", "vraag", "", "/")
    de = vertalen.Brontekst("b", "Ein Text", "vraag", "", "/", "de")
    assert vertalen.doeltalen([nl]) == vertalen.DOELTALEN
    assert vertalen.doeltalen([nl, de]) == list(i18n.TALEN)
    assert vertalen.te_vertalen([nl, de], "nl") == [de] and vertalen.te_vertalen([nl, de], "de") == [nl]

from pathlib import Path

from sqlalchemy import select

from synoptikon import db as database
from synoptikon.importers import bwb, store
from synoptikon.models import Correspondentie, Systematiek
from synoptikon.seed import seed
from synoptikon.services.artikelen import Plaatser, Ref, herken, lees, parse_bereik, plaatser, sleutel
from synoptikon.services.systematiek import bouw_uit_wettekst

FIX = Path(__file__).parent / "fixtures"


def test_herkennen_van_verwijzingen():
    def een(t, stelsel=None):
        (r,) = herken(t, stelsel)
        return r.stelsel, r.nummer, r.wet, r.tot, r.detail

    assert een("3:84") == ("NL", "3:84", None, None, None)
    assert een("art. 3:44 lid 4 BW") == ("NL", "3:44", None, None, "lid 4")
    assert een("§ 812 Abs. 1 S. 1 BGB") == ("DE", "812", None, None, "Abs. 1 S. 1")
    assert een("art. 1112-1 C. civ.") == ("FR", "1112-1", None, None, None)
    assert een("art. L217-3 C. consom.") == ("FR", "L217-3", "C. consom.", None, None)
    assert een("§ 1 ProdHaftG") == ("DE", "1", "ProdHaftG", None, None)
    assert een("art. 1132–1136") == ("FR", "1132", None, "1136", None)
    assert een("7A:1655") == ("NL", "7A:1655", None, None, None)
    assert {r.stelsel for r in herken("929")} == {"DE", "FR"}  # kaal nummer: dubbelzinnig
    assert herken("culpa in contrahendo") == [] and herken("ECLI:NL:HR:2005:AT7337") == []
    assert lees("FR", "—").nummer is None
    assert lees("NL", "3:84").citeer == "art. 3:84 BW" and lees("DE", "§§ 203–213").citeer == "§§ 203–213 BGB"


def test_nederlandse_wetten_buiten_het_bw():
    """Rv, Sv, Sr, Gw en Awb nummeren niet als het BW (boek:nummer), maar door of per hoofdstuk."""
    assert herken("art. 12 Rv") == [Ref("NL", "12", "Rv")]
    assert herken("art. 27 Sv") == [Ref("NL", "27", "Sv")]
    assert herken("art. 310 Sr") == [Ref("NL", "310", "Sr")]
    assert herken("art. 92 Gw") == [Ref("NL", "92", "Gw")]
    assert herken("art. 3:40 Awb") == [Ref("NL", "3:40", "Awb")]
    assert herken("art. 6 Rome I") == [Ref("EU", "6", "Rome I")]


def test_onbekende_wet_geeft_geen_artikel_uit_een_andere_wet():
    """"art. 3:40 Xyz" is niet art. 3:40 BW."""
    from synoptikon.services.artikelen import onbekende_wet

    assert herken("art. 3:40 Xyz") == [] and onbekende_wet("art. 3:40 Xyz") == "Xyz"
    for q in ("6:162 BW", "§ 823 Abs. 1", "art. L217-3", "art. 1240 C. civ.", "6:162 lid 2", "art. 6:162 BW (oud)"):
        assert onbekende_wet(q) is None, q


def test_sleutels_en_bereiken():
    assert sleutel("NL", "6:230a") > sleutel("NL", "6:230")
    assert sleutel("DE", "312k") > sleutel("DE", "312")
    assert sleutel("FR", "1231-7") > sleutel("FR", "1231") > sleutel("FR", "1112-2")
    lo, hi = parse_bereik("FR", "art. 1101–1231-7")
    assert lo <= sleutel("FR", "1196") <= hi
    assert parse_bereik("NL", "art. 6:212") == (("6", 212, ""), ("6", 212, ""))


def test_plaatsen_in_de_systematiek():
    with database.session() as s:
        assert [k.code for k in plaatser(s, "NL").pad("3:84")] == ["BW-3", "BW-3-4", "BW-3-4-2"]
        assert plaatser(s, "DE").pad("929")[-1].code == "BGB-3-3-3-1"
        assert plaatser(s, "DE").pad("812")[-1].code == "BGB-2-8-26"
        assert plaatser(s, "FR").pad("1112-1")[-1].code == "CC-III-III-I-2-1-1"
        assert plaatser(s, "FR").pad("2276")[-1].code == "CC-III-XXI-II-3"
        assert [k.code for k in plaatser(s, "NL").pad("8:1")][0] == "BW-8"
        assert plaatser(s, "NL").pad("7A:1655")[0].code == "BW-7A"
        assert plaatser(s, "NL").pad("onzin") == []


def test_boekknoop_zonder_bereik_bevat_het_hele_boek():
    class K:
        def __init__(self, id, parent_id, code, bereik):
            self.id, self.parent_id, self.code, self.bereik, self.label = id, parent_id, code, bereik, code

    assert [k.code for k in Plaatser("NL", [K(1, None, "BW-9", None)]).pad("9:123")] == ["BW-9"]


def test_seed_ruimt_vervallen_knopen_op():
    from synoptikon.models import Bron

    with database.session() as s:
        boek = s.scalar(select(Systematiek).where(Systematiek.code == "BW-7A"))
        oud = Systematiek(stelsel_code="NL", parent=boek, code="BW-7A-MAATSCHAP", label="Maatschap", bereik="art. 7A:1655–7A:1688")
        bron = Bron(stelsel_code="NL", soort="wet", citeertitel="art. 7A:1655 BW", taal="nl", systematiek=oud)
        s.add_all([oud, bron])
    with database.session() as s:
        seed(s)
        assert s.scalar(select(Systematiek).where(Systematiek.code == "BW-7A-MAATSCHAP")) is None
        bron = s.scalar(select(Bron).where(Bron.citeertitel == "art. 7A:1655 BW"))
        assert any("maatschap" in k.label.lower() for k in bron.systematiek.pad())
        s.delete(bron)


def test_plaatser_leidt_bereik_af_van_kinderen():
    class K:
        def __init__(self, id, parent_id, code, bereik):
            self.id, self.parent_id, self.code, self.bereik, self.label = id, parent_id, code, bereik, code

    p = Plaatser("DE", [K(1, None, "X", None), K(2, 1, "X-1", "§§ 1–10"), K(3, 1, "X-2", "§§ 11–20")])
    assert [k.code for k in p.pad("15")] == ["X", "X-2"]
    assert p.pad("25") == []


def test_artikelpagina_toont_corresponderende_artikelen(client):
    r = client.get("/artikelen/NL/3:84")
    assert r.status_code == 200
    html = r.text
    # plaats in de eigen systematiek
    assert "Titel 4 · Verkrijging en verlies van goederen" in html and "Afdeling 2" in html
    # corresponderende artikelen, elk met hun plaats in hun eigen systematiek
    assert "§ 929 BGB" in html and "Untertitel 1 · Übertragung" in html
    assert "art. 1196 C. civ." in html and "Sous-section 2 · Effet translatif" in html
    # tekst uit de bron, concordantie
    assert "Voor overdracht van een goed" in html and "art. 639 BW (oud)" in html


def test_artikel_opzoeken(client):
    r = client.get("/artikelen", params={"q": "art. 3:84 BW"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/artikelen/NL/3:84"
    r = client.get("/artikelen", params={"q": "929"})
    assert "/artikelen/DE/929" in r.text and "/artikelen/FR/929" in r.text
    # Opzoeken: het artikel bovenaan, met link naar de vergelijking; /zoeken stuurt door.
    html = client.get("/zoeken", params={"q": "§ 823"}).text
    assert "/artikelen/DE/823" in html and 'class="opzoek-veld"' in html
    assert "art. 6:162 BW" in client.get("/artikelen/DE/823").text
    # niet-hoofdwet
    assert "art. 6:185 BW" in client.get("/artikelen/DE/1", params={"wet": "ProdHaftG"}).text


def test_correspondentietabel_en_knoop(client):
    html = client.get("/artikelen").text
    assert "Correspondentietabel" in html and "Onrechtmatige daad: algemene grondslag" in html
    with database.session() as s:
        kid = s.scalar(select(Systematiek.id).where(Systematiek.code == "BW-3-4-2"))
    html = client.get(f"/stelsels/NL/knoop/{kid}").text
    # Afdeling 2 valt in DE uiteen over Sachenrecht én Schuldrecht.
    assert "Buch 3 · Sachenrecht" in html and "Buch 2 · Recht der Schuldverhältnisse" in html
    html = client.get("/stelsels/NL", params={"artikel": "3:84"}).text
    assert "bevat-markering" in html and f"/stelsels/NL/knoop/{kid}" in html


def test_thema_aanmaken_en_bewerken(client):
    r = client.post("/artikelen/thema", data={"titel": "Testthema", "rechtsgebied": "Test", "stelsel_code": "NL", "verwijzing": "6:162"}, follow_redirects=False)
    url = r.headers["location"]
    cid = int(url.rsplit("/", 1)[-1])
    client.post(f"/artikelen/thema/{cid}/artikel", data={"stelsel_code": "DE", "verwijzing": "§ 826", "rol": "deels"})
    client.post("/artikelen/koppel", data={"thema_id": cid, "stelsel_code": "FR", "verwijzing": "art. 1240", "terug": "/artikelen/FR/1240"})
    html = client.get(url).text
    assert "art. 6:162 BW" in html and "§ 826 BGB" in html and "art. 1240 C. civ." in html
    assert "Testthema" in client.get("/artikelen/DE/826").text
    assert client.post(f"/artikelen/thema/{cid}/artikel", data={"stelsel_code": "NL", "verwijzing": "geen nummer"}).status_code == 400
    client.post(f"/artikelen/thema/{cid}/verwijderen")
    assert client.get(url).status_code == 404


def test_seed_is_herhaalbaar_en_hernoemt():
    with database.session() as s:
        n = len(s.scalars(select(Correspondentie)).all())
        # Simuleer een oude database: de sectie met de oude code.
        k = s.scalar(select(Systematiek).where(Systematiek.code == "CC-III-XXI-II-3"))
        k.code = "CC-III-XXI-III-3"
    with database.session() as s:
        seed(s)
        assert len(s.scalars(select(Correspondentie)).all()) == n
        k = s.scalar(select(Systematiek).where(Systematiek.code == "CC-III-XXI-II-3"))
        assert k is not None and k.parent.code == "CC-III-XXI-II" and k.bronnen
        assert s.scalar(select(Systematiek).where(Systematiek.code == "CC-III-XXI-III-3")) is None


def test_systematiek_uit_wettekst():
    g = bwb.parse((FIX / "bwb_boek3.xml").read_bytes(), "BWBR0005291")
    g.artikelen[0].pad = g.artikelen[0].pad.replace("Afdeling 2 Overdracht", "Afdeling 2 Overdracht › Paragraaf 1 Proef")
    with database.session() as s:
        voor = {k.id: (k.bereik, k.volgorde) for k in s.scalars(select(Systematiek).where(Systematiek.stelsel_code == "NL"))}
        w = store.sla_op(s, "NL", g)
        r = bouw_uit_wettekst(s, w)
        assert r.nieuw == 1  # alleen de paragraaf; Boek 3, Titel 4 en Afdeling 2 bestonden al
        k = s.scalar(select(Systematiek).where(Systematiek.code == "BW-3-4-2-1"))
        assert k.label == "Paragraaf 1 · Proef" and k.bereik == "art. 3:84"
        assert s.scalar(select(Systematiek).where(Systematiek.code == "BW-3-4-2")).bereik == "art. 3:84–3:90"
        assert plaatser(s, "NL").pad("3:84")[-1].code == "BW-3-4-2-1"
        # Opruimen voor de andere tests.
        s.delete(k)
        s.delete(w)
        for knoop in s.scalars(select(Systematiek).where(Systematiek.id.in_(voor))):
            knoop.bereik, knoop.volgorde = voor[knoop.id]


def test_nummering_van_de_nieuwe_stelsels():
    def een(t):
        (r,) = herken(t)
        return r.stelsel, r.nummer, r.wet, r.detail, r.citeer

    assert een("art. 5.69 BW") == ("BE", "5.69", None, None, "art. 5.69 BW")
    assert een("art. 1382 oud BW") == ("BE", "1382", "oud BW", None, "art. 1382 oud BW")
    assert een("art. 2:56 WVV")[:3] == ("BE", "2:56", "WVV")
    assert een("Art. 41 Abs. 1 OR") == ("CH", "41", "OR", "Abs. 1", "Art. 41 Abs. 1 OR")
    assert een("art. 1469 bis c.c.")[:2] == ("IT", "1469-bis")
    assert een("s 2(1)(a) SGA 1979") == ("EN", "2", "SGA 1979", "(1)(a)", "s 2(1)(a) SGA 1979")
    assert een("UCC § 2-207(2)") == ("US", "2-207", "UCC", "(2)", "UCC § 2-207(2)")
    assert een("La. C.C. art. 2315")[4] == "La. C.C. art. 2315"  # niet het Italiaanse c.c.
    assert een("s 18 ACL")[:3] == ("AU", "18", "ACL")
    assert een("DCFR VIII.–2:101")[:3] == ("EU", "VIII.-2:101", "DCFR")
    assert {r.stelsel for r in herken("art. 1902 CC")} >= {"ES", "FR"}  # "CC" is dubbelzinnig (ook CL en andere regio-stelsels)
    assert lees("ES", "artículo 94 bis").nummer == "94 bis" and lees("BE", "art. 2262 bis oud BW").nummer == "2262bis"
    assert sleutel("IT", "1469-bis") < sleutel("IT", "1469-ter") < sleutel("IT", "1470")
    assert sleutel("CH", "40") < sleutel("CH", "40a") < sleutel("CH", "41")
    assert sleutel("US", "2-401") < sleutel("US", "2-725") < sleutel("US", "9-101")


def test_plaatsen_per_wet():
    with database.session() as s:
        assert plaatser(s, "BE").pad("5.69")[-1].label.startswith("Onderafdeling 1 · Bindende kracht")
        assert plaatser(s, "BE", "oud BW").pad("1582")[-1].code == "BE-OBW-III-6"
        assert plaatser(s, "BE").pad("1582") == []  # oud BW valt niet in het nieuwe BW
        assert plaatser(s, "CH", "OR").pad("41")[0].code == "CH-OR"
        assert plaatser(s, "CH").pad("714")[0].code == "CH-ZGB"
        assert [k.code for k in plaatser(s, "EN", "SGA 1979").pad("17")] == ["EN-CONTRACT", "EN-SGA1979", "EN-SGA1979-III"]
        assert plaatser(s, "US", "UCC").pad("2-401")[-1].code == "US-UCC-2-4"
        assert plaatser(s, "US", "Rest. 2d Torts").pad("402A")[-1].code == "US-REST2T"  # wetwortel zonder bereik
        assert plaatser(s, "IT").pad("1469-bis")[-1].code == "IT-IV-II-XIVBIS"
        assert plaatser(s, "EU", "Rome I").pad("6")[-1].code == "EU-ROME1"


def test_stelsels_per_rechtsfamilie():
    from synoptikon.services.helpers import actieve_stelsels, per_familie

    with database.session() as s:
        families = per_familie(actieve_stelsels(s))
        sleutels = [f.sleutel for f in families]  # stelsels uit seed/stelsels_<regio>.py kunnen families toevoegen
        assert [f for f in sleutels if f in ("romaans", "germaans", "common_law", "supranationaal")] == ["romaans", "germaans", "common_law", "supranationaal"]
        assert [x.code for x in families[sleutels.index("common_law")].stelsels][:3] == ["EN", "US", "AU"]


def test_volledige_wetsnamen_en_kale_nummers():
    from synoptikon.services.artikelen import kale_nummers, noemt_wet

    def een(t):
        (r,) = herken(t)
        return r.stelsel, r.nummer, r.wet

    assert een("art. 33 Codice del consumo") == ("IT", "33", "c. cons.")
    assert een("art. 2 Code civil suisse") == ("CH", "2", None)
    assert een("s 2 Limitation Act 1980") == ("EN", "2", "LA 1980")
    assert een("L110-1 Code de commerce") == ("FR", "L110-1", "C. com.")
    assert noemt_wet("929 BGB") and not noemt_wet("art. 929")
    assert kale_nummers("art. L. 217-3") == {"L217-3"}
    assert kale_nummers("art. 1469 bis") == {"1469bis", "1469 bis", "1469-bis"}
    assert kale_nummers("dwaling") == set()


def test_eu_namen_per_taal_en_bij_invoer():
    """Eén sleutel ("VWEU", "Verordening 2016/679"), getoond in de taal van de interface, herkend in elke schrijfwijze."""
    from synoptikon.i18n import zet_taal
    from synoptikon.services import eunamen
    from synoptikon.services.artikelen import Ref

    eunamen.laad([("32016R0679", "verordening", "2016/679"), ("32008R0593", "verordening", "593/2008"),
                  ("31993L0013", "richtlijn", "93/13")])
    for invoer, wet in [("Art. 34 AEUV", "VWEU"), ("art. 101 TFUE", "VWEU"), ("Art. 6 DSGVO", "Verordening 2016/679"),
                        ("art. 6 AVG", "Verordening 2016/679"), ("Art. 4 Verordnung (EG) Nr. 593/2008", "Rome I"),
                        ("Art. 3 Richtlinie 93/13/EWG", "Richtlijn 93/13"), ("Art. 47 GRCh", "Handvest")]:
        refs = [r for r in herken(invoer) if r.stelsel == "EU"]
        assert refs and refs[0].wet == wet, invoer
    try:
        zet_taal("de")
        assert Ref("EU", "34", "VWEU").citeer == "Art. 34 AEUV"
        assert Ref("EU", "6", "Verordening 2016/679").citeer == "Art. 6 DSGVO"
        assert Ref("EU", "3", "Richtlijn 93/13").citeer == "Art. 3 RL 93/13"
        zet_taal("fr")
        assert Ref("EU", "34", "VWEU").citeer == "art. 34 TFUE"
    finally:
        zet_taal("nl")
    assert Ref("EU", "34", "VWEU").citeer == "art. 34 VWEU"


def test_alle_duitse_wetten_herkennen_en_doorzoeken(client):
    """Een wet uit de bulkimport: herkend aan haar afkorting, niet in het overzicht, wel te vinden en te lezen."""
    from synoptikon.importers import Artikel, Geparseerd
    from synoptikon.services import artikelen as art
    from synoptikon.services import wetboek

    g = Geparseerd(wet_id="patg", titel="Patentgesetz", versie="2025-01-01", bron_url=None,
                   artikelen=[Artikel("1", "Patente werden für Erfindungen erteilt.", "Patentfähige Erfindungen", "Erster Abschnitt Das Patent")])
    with database.session() as s:
        w = store.sla_op(s, "DE", g, "PatG", kern=False)
        art.laad_wetnamen(s)
        wid = w.id
        assert [(r.stelsel, r.nummer, r.wet) for r in herken("§ 1 PatG")] == [("DE", "1", "PatG")]
        # een afkorting met een kleine beginletter (eWpG) is geen § 2 BGB
        e = Geparseerd(wet_id="ewpg", titel="Gesetz über elektronische Wertpapiere", versie="2026-05-06", bron_url=None,
                       artikelen=[Artikel("2", "Ein Wertpapier kann auch als elektronisches Wertpapier begeben werden.", "Elektronisches Wertpapier", None)])
        store.sla_op(s, "DE", e, "eWpG", kern=False)
        art.laad_wetnamen(s)
        assert [(r.stelsel, r.nummer, r.wet) for r in herken("§ 2 Abs. 1 eWpG")] == [("DE", "2", "eWpG")]
        assert w not in wetboek.wetten(s, "DE") and w in wetboek.wetten(s, "DE", alle=True)
        assert wetboek.zoek_wetten(s, "DE", "patg")[0][0].id == wid
    r = client.get("/stelsels/DE/wetten?q=PatG", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == f"/stelsels/DE/wet/{wid}"
    assert "Patente werden für Erfindungen erteilt" in client.get(f"/stelsels/DE/wet/{wid}?deel=Erster Abschnitt Das Patent").text
    assert "Patente werden" in client.get("/artikelen/DE/1?wet=PatG").text


def test_duitse_wetten_met_artikelen():
    from synoptikon.services.artikelen import Ref

    assert Ref("DE", "1", "GG").citeer == "Art. 1 GG"
    assert Ref("DE", "1", "PatG").citeer == "§ 1 PatG"


def test_artikelpagina_met_ingelezen_wet_peil_buren_en_niet_bestaand(client):
    """Met BW Boek 3 ingelezen: peildatum bij de tekst, alle artikelen van de afdeling bij 'Verder in', en een nummer
    dat er niet in staat (3:89) bestaat niet, met de buren ervoor en erna."""
    g = bwb.parse((FIX / "bwb_boek3.xml").read_bytes(), "BWBR0005291")
    with database.session() as s:
        wid = store.sla_op(s, "NL", g).id
    try:
        html = client.get("/artikelen/NL/3:85").text
        assert "tekst geldend sinds" in html and "vergeleken met de bron op" in html
        verder = html.split("Verder in")[1]
        assert "art. 3:84 BW" in verder and "art. 3:90 BW" in verder
        r = client.get("/artikelen/NL/3:89")
        assert r.status_code == 404 and "Dit artikel bestaat niet in" in r.text
        assert "/artikelen/NL/3:85" in r.text and "/artikelen/NL/3:90" in r.text
        assert "Aan een thema koppelen" not in r.text and 'action="/leren/snel"' not in r.text
    finally:
        with database.session() as s:
            from synoptikon.models import Wettekst

            s.delete(s.get(Wettekst, wid))


def test_aangehaald_lid_uitgelicht():
    from synoptikon import md

    nl = "1. Hij die jegens een ander.\n\n2. Als onrechtmatige daad.\n\n3. Toerekening."
    html = str(md.render_lid(nl, "lid 2"))
    assert html.count('class="lid-blok gekozen"') == 1 and "Als onrechtmatige daad" in html.split("gekozen")[1].split("</div>")[0]
    de = "(1) Zur Begründung.\n\n(2) Ein Schuldverhältnis entsteht auch durch\n\n1. die Aufnahme,\n\n(3) Dritte."
    html = str(md.render_lid(de, "Abs. 2 Nr. 1"))
    gekozen = html.split('class="lid-blok gekozen"')[1].split('<div class="lid-blok">')[0]
    assert "Ein Schuldverhältnis" in gekozen and "die Aufnahme" in gekozen and "Dritte" not in gekozen
    assert str(md.render_lid(de, None)) == str(md.render_wet(de))
    assert str(md.render_lid("Eén alinea.", "lid 1")) == str(md.render_wet("Eén alinea."))
    assert Ref("DE", "823", detail="Abs. 1").url == "/artikelen/DE/823?lid=Abs.%201"

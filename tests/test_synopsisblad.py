"""Het synopsisblad: hooguit drie stelsels op één liggend A4, met wettekst die alleen op een zinsgrens wordt ingekort."""
from synoptikon.services import export
from synoptikon.services.synopsisblad import KNIP, inkorten

SLUG = "/vragen/eigendomsoverdracht-roerende-zaken"


def test_inkorten_op_lid_en_zin():
    leden = "1. Eerste lid over de koop.\n\n2. Tweede lid over de levering."
    assert inkorten(leden, None, 500) == (leden, None, False)
    assert inkorten(leden, None, 40) == ("1. Eerste lid over de koop." + KNIP, None, True)
    # past ook het eerste lid niet, dan op zinnen; "Abs." en "art." zijn geen einde van een zin
    lang = "Der Käufer kann nach Abs. Eins zurücktreten. Dies gilt nicht nach art. A. Danach endet das Recht."
    assert inkorten(lang, None, 60)[0] == "Der Käufer kann nach Abs. Eins zurücktreten." + KNIP
    assert inkorten("Eén zin die veel te lang is voor het vak.", None, 5) == ("Eén zin die veel te lang is voor het vak.", None, False)


def test_geen_knip_na_een_afkorting():
    for zin in ("Nach §§ 929 ff. BGB gilt dies.", "Die sog. Vindikation gilt.", "Selon l'art. L. Le texte.", "Cass. Civ. Paris décide.",
                "Der Käufer gem. Absatz eins haftet.", "Siehe Buchst. A dort.", "Smith Co. Ltd. Is bound; However not here."):
        assert inkorten(zin, None, 3) == (zin, None, False), zin
    assert inkorten("Dat is zo.\n  \"Dit\" ook.", None, 500)[0] == "Dat is zo.\n  \"Dit\" ook.", "regeleinden blijven staan"


def test_vertaling_los_geknipt_wordt_gemeld():
    tekst, vertaling, kort = inkorten("Een zin.", "La première phrase. La deuxième phrase.", 25)
    assert (tekst, vertaling, kort) == ("Een zin.", "La première phrase." + KNIP, True)


def test_vertaling_stopt_bij_dezelfde_zin():
    """Ook als de vertaling de leden aan elkaar schrijft."""
    tekst, vertaling, kort = inkorten("La vente est parfaite.\n\nLe prix est dû.", "De koop is volmaakt. De prijs is verschuldigd.", 30)
    assert (tekst, vertaling, kort) == ("La vente est parfaite." + KNIP, "De koop is volmaakt." + KNIP, True)


def test_keuze_volgorde_en_hooguit_drie(client):
    html = client.get(SLUG + "/synopsisblad", params={"stelsels": "FR,nl"}).text
    assert html.index(">Frankrijk<") < html.index(">Nederland<") and ">Duitsland<" not in html
    assert "art. 1196 C. civ." in html and "art. 3:84 BW" in html
    alles = client.get(SLUG + "/synopsisblad", params={"stelsels": "NL,DE,FR,EU"}).text
    assert alles.count('<th scope="col">') == 3
    # onbekende stelsels en een lege keuze: de eerste drie met inhoud
    assert client.get(SLUG + "/synopsisblad", params={"stelsels": "XX"}).text.count('<th scope="col">') == 3
    assert client.get("/vragen/bestaat-niet/synopsisblad").status_code == 404


def test_een_stelsel_zonder_vertaling_en_lege_vraag(client):
    een = client.get(SLUG + "/synopsisblad", params={"stelsels": "DE", "vertaling": ""}).text
    assert een.count('<th scope="col">') == 1 and 'class="vertaling"' not in een
    client.post("/vragen/nieuw", data={"titel": "Synopsisblad zonder bronnen?"})
    leeg = client.get("/vragen/synopsisblad-zonder-bronnen/synopsisblad")
    assert leeg.status_code == 200 and "<table>" not in leeg.text
    client.post("/vragen/synopsisblad-zonder-bronnen/verwijderen")


def test_pdf_kort_in_tot_het_past(client, monkeypatch):
    """Zolang het document meer dan één pagina is, wordt er opnieuw en korter opgemaakt."""
    gezien = []

    class Document:
        def __init__(self, html):
            gezien.append(html)
            self.pages = [1] if len(gezien) == 2 else [1, 2]

        def write_pdf(self):
            return b"%PDF-"

    monkeypatch.setattr(export, "html_naar_document", lambda html, base_url: Document(html))
    r = client.get(SLUG + "/synopsisblad.pdf", params={"stelsels": "NL,DE,FR"})
    assert r.status_code == 200 and r.content == b"%PDF-"
    assert len(gezien) == 2 and len(gezien[1]) < len(gezien[0]) and " krap" in gezien[1]


def test_in_het_exportmenu(client):
    assert SLUG + '/synopsisblad"' in client.get(SLUG).text

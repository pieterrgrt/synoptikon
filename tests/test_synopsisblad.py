"""Het synopsisblad: hooguit drie stelsels op één liggend A4, met wettekst die alleen op een zinsgrens wordt ingekort."""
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


def test_pdf(client):
    r = client.get(SLUG + "/synopsisblad.pdf", params={"stelsels": "NL,DE,FR"})
    assert r.status_code in (200, 501)
    if r.status_code == 200:
        assert r.content[:5] == b"%PDF-"


def test_in_het_exportmenu(client):
    assert SLUG + '/synopsisblad"' in client.get(SLUG).text

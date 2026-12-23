"""Wettekst is geen Markdown: nummers, tabellen en inspringing komen op het scherm zoals ze in de bron staan."""
from synoptikon import md
from synoptikon.services import markeringen


def test_nummers_en_regels_blijven_staan():
    html = str(md.render_wet("De rechter kan:\na. bevelen;\n1. informatie;\n2. bedenktijd;\nb. weigeren.\n1. eerst;\n2. dan."))
    assert "<ol" not in html and "<li" not in html
    assert html.count("<br>") == 6 and "b. weigeren.<br>\n1. eerst;<br>\n2. dan.</p>" in html


def test_tabel_houdt_elke_cel():
    # Art. 2.10 Wet IB 2001: de eerste cel is een streepje
    html = str(md.render_wet("1. Het tarief:\n\n- | € 38.883 | – | 8,10%\n€ 38.883 | € 78.426 | € 3.149 | 37,48%"))
    assert "<p>- | € 38.883 | – | 8,10%<br>\n€ 38.883 | € 78.426" in html


def test_onderdeel_c_blijft_c():
    assert "(c) Works (r) (tm)" in str(md.render_wet("(c) Works (r) (tm)"))
    assert "(c) Works" in str(md.render("(c) Works")) and "©" not in str(md.render("(C) (c) (r)"))
    assert "a… b" in str(md.render("a... b")) and "“x”" in str(md.render('"x"'))  # de rest van de typografie blijft


def test_inspringen_en_tekens():
    html = str(md.render_wet("Act includes\n\n    (a) an Act;\n        (i) a <b>rule</b> & more\nslot\n"))
    assert "<code" not in html and '<p><span class="trap trap-1">(a) an Act;</span>\n<span class="trap trap-2">(i) a &lt;b&gt;rule' in html
    assert "&amp; more</span>\nslot</p>" in html
    assert "(1<sup>1</sup>)" in str(md.render_wet("(1<sup>1</sup>) x")) and "<sup o" not in str(md.render_wet("<sup onclick=x>"))
    assert str(md.render_wet(None)) == str(md.render_wet(" \n\n ")) == ""


def test_bron_naar_soort():
    assert "<strong>" in str(md.render_bron("**kern**", "rechtspraak"))
    assert "**kern**" in str(md.render_bron("**kern**", "wet"))


def test_markering_over_onderdelen_heen():
    from synoptikon.models import Markering

    m = Markering(id=1, quote="bevelen;\n1. informatie;", voor="", na="", soort="kern")
    html = md.render_wet("De rechter kan:\na. bevelen;\n1. informatie;")
    assert markeringen.verweesd(html, [m]) == set() and str(markeringen.markeer_html(html, [m])).count("<mark") == 2


def test_opzoeking_toont_lokale_wettekst_letterlijk():
    from types import SimpleNamespace

    from synoptikon.main import templates

    bron = templates.env.loader.get_source(templates.env, "_opzoeking.html")[0]
    regel = next(r for r in bron.splitlines() if "r.tekst | md" in r).split("{% if groot and r.tekst %}")[1]
    toon = templates.env.from_string(regel)
    tekst = "a. x\n1. y\n- | € 1"
    assert "- | € 1" in toon.render(r=SimpleNamespace(tekst=tekst, tekst_herkomst="lokaal"))
    assert "<strong>k</strong>" in toon.render(r=SimpleNamespace(tekst="**k**", tekst_herkomst="web"))


def test_html_in_markdown_verschijnt_als_tekst():
    html = str(md.render('**Vet** <img src="https://x.test/a.png"> <b onclick="x()">b</b>\n\n<script>alert(1)</script>\n\n<form action="/x">'))
    assert "<strong>Vet</strong>" in html
    assert not any(tag in html for tag in ("<img", "<b ", "<script", "<form")) and "&lt;script&gt;" in html
    assert "<img" not in str(md.render_inline('<img src="x">')) and "href" not in str(md.render("[x](javascript:alert(1))"))
    assert "§ 1<sup>1</sup>" in str(md.render("§ 1<sup>1</sup>"))  # Estland: het artikelnummer op een leerkaart
    assert 'title="&lt;sup&gt;"' in str(md.render('[x](u "<sup>")'))  # niet in een attribuut
    assert md.platte_tekst("<b>AG</b> **München**") == "AG München"

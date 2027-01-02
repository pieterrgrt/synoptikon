"""GE: lijst van geldende wetten uit de zoekfunctie van Matsne, zonder netwerk."""
from synoptikon.importers import matsne_register
from synoptikon.services import dekking


def _pagina(*ids):
    blokken = "".join(f'<li><div class="panel document-search-result-item"><a href="/ka/document/view/{i}">t</a>'
                      f'<a href="/ka/document/view/{i}">nog eens</a></div></li>' for i in ids)
    return f'<ul class="list-unstyled document-search-result-items">{blokken}</ul>'


def test_lees_pagina_geeft_elk_id_een_keer():
    assert matsne_register.lees_pagina(_pagina(31702, 30346)) == ["31702", "30346"]


def test_geldende_wetten_pagineert_tot_een_korte_pagina(monkeypatch):
    monkeypatch.setattr(matsne_register, "PER_PAGINA", 2)
    paginas = {1: _pagina(1, 2), 2: _pagina(3, 4), 3: _pagina(5)}
    gezien = []

    def haal(n):
        gezien.append(n)
        return paginas[n]

    assert matsne_register.geldende_wetten(haal) == {"1", "2", "3", "4", "5"}
    assert gezien == [1, 2, 3]


def test_geldende_wetten_stopt_als_een_pagina_niets_nieuws_geeft(monkeypatch):
    monkeypatch.setattr(matsne_register, "PER_PAGINA", 2)
    assert matsne_register.geldende_wetten(lambda n: _pagina(1, 2)) == {"1", "2"}


def test_ge_heeft_register_en_wordt_aangevuld(monkeypatch):
    from synoptikon.importers import bijwerken

    assert "GE" in dekking.REGISTERS and "GE" in bijwerken.AANVULLEN_STELSELS
    monkeypatch.setattr(matsne_register, "geldende_wetten", lambda: {"31702", "16426"})
    m = dekking.REGISTERS["GE"](None)
    assert m.methode == "register" and m.officieel == {"31702", "16426"}
    lijst, haal = bijwerken._aanvullen_bron("GE")
    assert lijst() == ["16426", "31702"] and haal.__module__.endswith("matsne")


def test_wet_zonder_opmaakklassen_geeft_toch_artikelen():
    """Wetten van bijv. de autonome republieken hebben gewone `<p>`'s met een vette kop "მუხლი N" (#529)."""
    from synoptikon.importers import matsne

    html = ("<title>t | Matsne</title><div class='WordSection1'><p><b>wet</b></p><p><b>მუხლი 1</b></p><p>Eerste tekst.</p>"
            "<p><b>მუხლი 2</b></p><p>Tweede <sup>1</sup> tekst.</p><p>Nog een alinea.</p><p>დანართი 1</p><p>Bijlage.</p></div>")
    g = matsne.parse(html.encode(), "1")
    assert [(a.nummer, a.tekst) for a in g.artikelen] == [("1", "Eerste tekst."), ("2", "Tweede ^1 tekst.\n\nNog een alinea.")]


def test_wet_met_artikelankers_geeft_artikelen():
    from synoptikon.importers import matsne

    def art(n, kop, tekst):
        return (f"<a name='DOCUMENT:1;ARTICLE:{n};' id='x'></a><table id='DOCUMENT:1;ARTICLE:{n};_Title'><tr><td><b>{kop}</b></td></tr></table>"
                f"<table id='DOCUMENT:1;ARTICLE:{n};_Content'><tr><td><span>{tekst}</span></td></tr></table>")

    html = ("<title>t</title><a name='DOCUMENT:1;CHAPTER:1;' id='h'></a><table><tr><td><b>თავი I</b></td></tr></table>"
            + art(1, "მუხლი 1", "1. Eerste&nbsp;tekst.") + art(2, "მუხლი 2. Begrippen", "Tweede tek&shy;st.")
            + "<a name='DOCUMENT:1;ANNEX:1;' id='b'></a><table><tr><td><b>დანართი</b></td></tr></table>Bijlage")
    g = matsne.parse(html.encode(), "1")
    assert [(a.nummer, a.opschrift, a.tekst) for a in g.artikelen] == [("1", None, "1. Eerste tekst."), ("2", "Begrippen", "Tweede tekst.")]

"""FI: lijst van geldende wetten uit de Finlex-API, zonder netwerk."""
from synoptikon.importers import finlex_register
from synoptikon.services import dekking

PAD = "/akn/fi/act/statute-consolidated/"


def _akn(jaar, nr, geldt):
    return (f'<akomaNtoso xmlns="http://docs.oasis-open.org/legaldocml/ns/akn/3.0" xmlns:finlex="http://data.finlex.fi/schema/finlex">'
            f'<act><meta><identification><FRBRWork><FRBRthis value="{PAD}{jaar}/{nr}/!main"/>'
            f'<FRBRuri value="{PAD}{jaar}/{nr}"/></FRBRWork></identification>'
            f'<proprietary><finlex:isInForce value="{str(geldt).lower()}"/></proprietary></meta></act></akomaNtoso>')


def _pagina(*rijen):
    return "<AknXmlList><Results>" + "".join(_akn(*r) for r in rijen) + "</Results></AknXmlList>"


def test_lees_pagina():
    assert finlex_register.lees_pagina(_pagina((1999, 731, True), (1920, 17, False))) == [("1999/731", True), ("1920/17", False)]


def test_geldende_wetten_pagineert_met_lastseen(monkeypatch):
    monkeypatch.setattr(finlex_register, "PER_PAGINA", 2)
    paginas = {
        None: _pagina((1920, 1, True), (1920, 2, False)),
        PAD + "1920/2": _pagina((1920, 2, False), (1921, 3, True)),
        PAD + "1921/3": _pagina((1921, 3, True)),
    }
    gezien = []

    def haal(laatste):
        gezien.append(laatste)
        return paginas[laatste]

    assert finlex_register.geldende_wetten(haal) == {"1920/1", "1921/3"}
    assert gezien == [None, PAD + "1920/2", PAD + "1921/3"]


def test_geldende_wetten_stopt_bij_korte_pagina():
    assert finlex_register.geldende_wetten(lambda laatste: _pagina((2000, 1, True))) == {"2000/1"}


def test_fi_heeft_register_en_wordt_aangevuld(monkeypatch):
    from synoptikon.importers import bijwerken

    assert "FI" in dekking.REGISTERS and "FI" in bijwerken.AANVULLEN_STELSELS
    monkeypatch.setattr(finlex_register, "geldende_wetten", lambda: {"1999/731"})
    m = dekking.REGISTERS["FI"](None)
    assert m.methode == "register" and m.officieel == {"1999/731"}
    lijst, haal = bijwerken._aanvullen_bron("FI")
    assert lijst() == ["1999/731"] and haal.__module__.endswith("finlex")

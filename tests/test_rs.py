"""RS: importer voor PIS met verzonnen HTML (geen netwerk), register, bronregel en citeerwijze (#316)."""
import pytest

from synoptikon.db import session
from synoptikon.importers import bronnen_wereld, pisrs_rs, register
from synoptikon.models import Stelsel
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

HTML = """<body><p class="centar">Део први</p><p class="bold">Глава I</p><p class="italik">Предмет</p>
<p class="clan">Члан 1.</p><p>Прва* реченица.</p><p>*Службени лист СРЈ, број 31/1993</p>
<p class="hide-change">Члан 2.</p><p class="clan">Члан 3а</p><p class="v2-clan-left-1">1) тачка;</p>
<p>Чл. 4–9.</p><p class="bold">ОДРЕДБЕ КОЈЕ НИСУ УНЕТЕ У "ПРЕЧИШЋЕН ТЕКСТ"</p><p>Члан 23.</p><p>Прелазна.</p></body>"""


def test_artikelen_indeling_noten_en_slot():
    a = pisrs_rs.artikelen(HTML)
    assert [(x.nummer, x.opschrift, x.tekst) for x in a] == [
        ("1", "Предмет", "Прва реченица."), ("3а", None, "1) тачка;\n\nЧл. 4–9.")]
    assert a[0].pad == a[1].pad == "Део први › Глава I"
    with pytest.raises(ValueError):
        pisrs_rs.haal_op("/eli/rep/../x")


def test_register_bron_inventaris_en_citeerwijze():
    assert [w.wet for w in register.WETTEN if w.stelsel == "RS"] == [None, "Ustav", "ZPD", "ZZP", "ZPP"]
    assert bronnen_wereld.status(bronnen_wereld.per_code()["RS"]) == "importer"
    bron = gegevensbronnen.van("https://pravno-informacioni-sistem.rs/eli/rep/sgrs/skupstina/zakon/2011/36/1")
    assert bron is not None and bron.stelsel == "RS"
    assert ("RS", "10", "ZPD") in [(r.stelsel, r.nummer, r.wet) for r in herken("art. 10 ZPD")]
    with session() as s:
        assert s.get(Stelsel, "RS") is not None

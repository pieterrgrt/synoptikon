"""De openbare voorkant: de wereldbol met ringen van echte artikelen, één ring per laag van het recht."""
import json
import re

from synoptikon.db import session
from synoptikon.services import voorkant


def test_ringen_uit_de_database():
    voorkant._cache.clear()
    with session() as s:
        r = voorkant.ringen(s)
    assert "internationaal" not in r  # die laag bestaat nog niet: geen ring, geen voorbeeldtekst
    for laag, kaarten in r.items():
        assert laag in ("nationaal", "europees") and kaarten
        for k in kaarten:
            assert k["ref"] and k["regel"] and k["tekst"] and len(k["regel"]) <= voorkant._LENGTE + 2


def test_voorkant_toont_bol_en_ringen(anoniem):
    voorkant._cache.clear()
    html = anoniem.get("/wachtlijst").text
    if "data-bol" not in html:  # zonder bol.json (bouw_wereldbol.py) geen bol en geen ringen
        return
    assert "data-ringen" in html and "/static/js/ringen.js" in html and "data-atlas-paneel" in html
    data = json.loads(re.search(r'<script type="application/json" id="ringen-data">(.*?)</script>', html, re.S).group(1))
    assert set(data) - {"tekst"} <= {"nationaal", "europees", "internationaal"}
    assert "Naar het stelsel" not in html  # het paneel verwijst niet naar pagina's achter de login

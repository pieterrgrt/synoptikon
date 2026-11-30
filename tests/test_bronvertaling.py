"""Een bron door Claude laten vertalen: opgeslagen als 'claude', gemarkeerd, en nooit over een eigen vertaling heen."""
import json
from types import SimpleNamespace as NS

from synoptikon import db as database
from synoptikon.config import settings
from synoptikon.models import Bron, Vertaling
from synoptikon.services import claude

TEKST = "(1) Wer vorsätzlich oder fahrlässig das Leben, den Körper … eines anderen widerrechtlich verletzt, ist … verpflichtet."


class _Stream:
    def __init__(self, tekst):
        self.tekst = tekst

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get_final_message(self):
        return NS(content=[NS(type="text", text=self.tekst)], stop_reason="end_turn",
                  usage=NS(input_tokens=500, output_tokens=100, cache_creation_input_tokens=0, cache_read_input_tokens=0,
                           server_tool_use=None))


def _nep(monkeypatch, vertaling):
    verzoeken = []
    monkeypatch.setattr(settings, "anthropic_api_key", "sk-test")

    def stream(**params):
        verzoeken.append(params)
        return _Stream(json.dumps({"vertaling": vertaling}))

    monkeypatch.setattr(claude, "client_factory", lambda key: NS(beta=NS(messages=NS(stream=stream))))
    return verzoeken


def _bron():
    with database.session() as s:
        b = Bron(stelsel_code="DE", soort="wet", citeertitel="§ 823 BGB (proef)", taal="de", tekst=TEKST)
        s.add(b)
        s.flush()
        return b.id


def test_claude_vertaalt_een_bron_en_dat_staat_er_gemarkeerd(client, monkeypatch):
    verzoeken = _nep(monkeypatch, "(1) Wie opzettelijk of uit nalatigheid het leven, het lichaam … van een ander onrechtmatig schendt, is … verplicht.")
    bid = _bron()
    assert 'action="/bronnen/%d/vertaling/claude"' % bid in client.get(f"/bronnen/{bid}").text
    r = client.post(f"/bronnen/{bid}/vertaling/claude", data={"taal": "nl"}, follow_redirects=False)
    assert r.status_code == 303
    assert len(verzoeken) == 1 and TEKST in verzoeken[0]["messages"][0]["content"]
    assert verzoeken[0]["tool_choice"] == {"type": "none"}
    with database.session() as s:
        v = s.get(Bron, bid).vertaling("nl")
        assert v.herkomst == "claude" and v.tekst.startswith("(1) Wie opzettelijk")
    html = client.get(f"/bronnen/{bid}").text
    assert "Wie opzettelijk" in html and "niet geverifieerd" in html


def test_eigen_vertaling_wordt_niet_vervangen_en_eigen_taal_kan_niet(client, monkeypatch):
    verzoeken = _nep(monkeypatch, "Fout")
    bid = _bron()
    with database.session() as s:
        s.add(Vertaling(bron_id=bid, taal="nl", tekst="Eigen vertaling", herkomst="eigen"))
    r = client.post(f"/bronnen/{bid}/vertaling/claude", data={"taal": "nl"})
    assert r.status_code == 200 and "wordt niet vervangen" in r.text
    r = client.post(f"/bronnen/{bid}/vertaling/claude", data={"taal": "de"})
    assert "Kies een andere taal" in r.text
    assert verzoeken == []
    with database.session() as s:
        assert s.get(Bron, bid).vertaling("nl").tekst == "Eigen vertaling"

"""NZ: de controle op automatische verzoeken van legislation.govt.nz wordt gemeld, niet omzeild (#389)."""
import httpx
import pytest

from synoptikon.importers import legislation_nz


def test_waf_controle_geeft_een_duidelijke_reden(monkeypatch):
    def antwoord(request):
        return httpx.Response(202, headers={"x-amzn-waf-action": "challenge"})

    monkeypatch.setattr(legislation_nz, "client", lambda **kw: httpx.Client(transport=httpx.MockTransport(antwoord), **kw))
    with pytest.raises(RuntimeError, match="AWS WAF"):
        legislation_nz.haal_op("act_public_2017_5")

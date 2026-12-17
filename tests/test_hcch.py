"""HCCH: Haagse verdragen met artikelen, register en dekking."""
from pathlib import Path

FIX = Path(__file__).parent / "fixtures"


def test_hcch_parse_verdrag_van_2005():
    from synoptikon.importers import hcch

    g = hcch.parse((FIX / "hcch_98.html").read_bytes(), "98")
    assert g.titel == "Convention of 30 June 2005 on Choice of Court Agreements"
    assert g.versie == "2005-06-30"
    assert (g.wet_id, g.afkorting, g.stijl, g.ruw_extensie) == ("98", "HCCH 37", "Art", "html")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3"]
    a1, a2 = g.artikelen[0], g.artikelen[1]
    assert a1.opschrift == "Scope"
    assert "scope and definitions" in a1.pad.lower()
    assert (a2.opschrift, a2.pad) == ("Exclusions from scope", "CHAPTER I - SCOPE AND DEFINITIONS")
    assert "a consumer" in a2.tekst
    assert "Desiring to promote" not in "\n".join(a.tekst for a in g.artikelen)
    slottekst = g.artikelen[-1].tekst
    assert "In witness whereof" not in slottekst and "Done at" not in slottekst


def test_hcch_lijst_volgt_secties_een_keer(monkeypatch):
    import httpx

    from synoptikon.importers import hcch

    gezien: list[str] = []

    def antwoord(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        gezien.append(url)
        if "/specialised-sections/" in url:
            return httpx.Response(200, text=(FIX / "hcch_sectie.html").read_text(encoding="utf-8"))
        return httpx.Response(200, text=(FIX / "hcch_lijst.html").read_text(encoding="utf-8"))

    monkeypatch.setattr(hcch, "client", lambda **kw: httpx.Client(transport=httpx.MockTransport(antwoord)))
    assert hcch.lijst() == {"133", "31", "98"}
    assert sum("choice-of-court" in u for u in gezien) == 1
    assert not any("the-old-conventions" in u for u in gezien)


def test_hcch_register_heeft_39_verdragen():
    from synoptikon.importers.register import WETTEN

    rijen = [w for w in WETTEN if w.stelsel == "HCCH"]
    assert len(rijen) == 39
    assert len({w.id for w in rijen}) == 39
    assert all(w.wet for w in rijen) and all(w.importer == "hcch" for w in rijen)
    assert {w.id for w in rijen[:16]} == {
        "40", "41", "17", "80", "82", "24", "91", "59", "69", "70", "71", "72", "98", "131", "133", "137",
    }


def test_dekking_hcch_gebruikt_register(monkeypatch):
    from synoptikon import db as database
    from synoptikon.importers import hcch
    from synoptikon.services import dekking

    monkeypatch.setattr(hcch, "lijst", lambda: {"98", "41"})
    with database.session() as s:
        r = dekking.meet(s, "HCCH")
        assert r.methode == "register"
        assert "hcch.net" in r.bron and r.totaal == 2
        s.rollback()

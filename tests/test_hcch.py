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


def test_hcch_statustabel():
    from datetime import date

    from synoptikon.importers import hcch

    rijen = hcch.statustabel((FIX / "hcch_status_41.html").read_bytes(), hcch.STATUS.format(cid="41"))
    per_code = {r.stelsel_code: r for r in rijen}
    assert set(per_code) == {"AL", "AG", "AR", "AT", "CN", "BE", "DE"}
    al = per_code["AL"]
    assert (al.staat, al.ondertekend, al.geratificeerd, al.in_werking, al.handeling, al.voorbehouden) == (
        "Albania", None, date(2003, 9, 3), date(2004, 5, 9), "toetreding", None,
    )
    assert per_code["AG"].handeling == "opvolging"
    assert per_code["AT"].handeling == "ratificatie"
    # De telling achter D ("13") hoort niet in de korte aanduiding.
    assert per_code["AR"].voorbehouden == "D"
    assert per_code["DE"].voorbehouden == "D,N"
    assert per_code["CN"].stelsel_code == "CN"
    # De legenda kent ook goedkeuring en aanvaarding.
    assert hcch._handeling("Ap") == "goedkeuring"
    assert hcch._handeling("At") == "aanvaarding"
    assert hcch._datum("1-IX-2018") == date(2018, 9, 1)


def test_hcch_partijen_import_idempotent(monkeypatch):
    import httpx
    from sqlalchemy import delete, select

    from synoptikon import db as database
    from synoptikon.importers import hcch
    from synoptikon.models import Partij, Wettekst

    def antwoord(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, request=req, content=(FIX / "hcch_status_41.html").read_bytes())

    monkeypatch.setattr(hcch, "client", lambda **kw: httpx.Client(transport=httpx.MockTransport(antwoord)))
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "HCCH", Wettekst.wet_id == "TEST79"))
        w = Wettekst(stelsel_code="HCCH", wet_id="TEST79", wet="HCCH 79", titel="Testverdrag", versie="1961-10-05")
        s.add(w)
        s.flush()
        wid = w.id
    try:
        with database.session() as s:
            r = hcch.importeer_partijen(s, melding=lambda _: None)
        assert r.bekeken == 1
        assert (r.nieuw, r.bijgewerkt, r.verwijderd, r.overgeslagen, r.fouten) == (7, 0, 0, 0, 0)
        with database.session() as s:
            at = s.scalar(select(Partij).where(Partij.wettekst_id == wid, Partij.stelsel_code == "AT"))
            assert at.handeling == "ratificatie" and at.voorbehouden == "D"
            assert at.bron_url == hcch.STATUS.format(cid="TEST79")
            assert at.ondertekend.isoformat() == "1961-10-05"
            # Een verouderde rij verdwijnt bij de volgende ronde.
            s.add(Partij(wettekst_id=wid, stelsel_code="ZZ"))
        with database.session() as s:
            r = hcch.importeer_partijen(s, melding=lambda _: None)
        assert (r.nieuw, r.bijgewerkt, r.verwijderd, r.fouten) == (0, 0, 1, 0)
        with database.session() as s:
            r = hcch.importeer_partijen(s, melding=lambda _: None)
        assert (r.nieuw, r.bijgewerkt, r.verwijderd, r.fouten) == (0, 0, 0, 0)
    finally:
        with database.session() as s:
            s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "HCCH", Wettekst.wet_id == "TEST79"))


def test_partijen_blok_op_verdragspagina(client):
    from datetime import date

    from sqlalchemy import delete

    from synoptikon import db as database
    from synoptikon.models import Partij, Profiel, Wettekst

    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "HCCH", Wettekst.wet_id.like("P79%")))
        w = Wettekst(stelsel_code="HCCH", wet_id="P79", wet="HCCH 12", titel="Testverdrag Apostille", versie="1961-10-05")
        leeg = Wettekst(stelsel_code="HCCH", wet_id="P79-leeg", wet=None, titel="Testverdrag zonder partijen", versie="1961-10-05")
        s.add_all([w, leeg])
        s.flush()
        s.add_all([
            Partij(wettekst_id=w.id, stelsel_code="AL", geratificeerd=date(2003, 9, 3), in_werking=date(2004, 5, 9)),
            Partij(wettekst_id=w.id, stelsel_code="NL", ondertekend=date(1961, 10, 5), in_werking=date(1965, 1, 24)),
        ])
        wid, leeg_id = w.id, leeg.id
        profiel = s.get(Profiel, 1)
        oude_stelsels = profiel.stelsels
        profiel.stelsels = "NL"
    try:
        for pad in (f"/stelsels/HCCH/wet/{wid}", f"/wetteksten/{wid}"):
            html = client.get(pad).text
            assert 'id="partijen"' in html and "Partijen" in html
            assert html.index("Nederland") < html.index("Albanië")
            assert "24-01-1965" in html
        leeg_html = client.get(f"/stelsels/HCCH/wet/{leeg_id}").text
        assert 'id="partijen"' not in leeg_html
    finally:
        with database.session() as s:
            s.get(Profiel, 1).stelsels = oude_stelsels
            s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "HCCH", Wettekst.wet_id.like("P79%")))

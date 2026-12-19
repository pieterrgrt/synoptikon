"""VN-verdragen (MTDSG): lijst lezen, XML lezen, importeren en dekkingsmeting."""
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from sqlalchemy import select

from synoptikon.db import session
from synoptikon.importers import mtdsg
from synoptikon.models import Partij, Wettekst
from synoptikon.services import dekking

FIX = Path(__file__).parent / "fixtures"
HOOFDSTUK_10 = FIX / "mtdsg_hoofdstuk_10.html"
XML_X10 = FIX / "mtdsg_X-10.xml"


def test_lijst_html_geeft_nummers_titels_en_plaats_datum():
    verdragen = mtdsg.lijst_html(HOOFDSTUK_10.read_text(encoding="utf-8"))
    nrs = [nr for nr, _, _ in verdragen]
    assert len(nrs) == len(set(nrs))
    assert "X-1-a" in nrs and "X-10" in nrs
    x10 = next(v for v in verdragen if v[0] == "X-10")
    assert x10 == ("X-10", "United Nations Convention on Contracts for the International Sale of Goods",
                   "Vienna, 11 April 1980")
    x1a = next(v for v in verdragen if v[0] == "X-1-a")
    assert x1a == ("X-1-a", "General Agreement on Tariffs and Trade", "Geneva, 30 October 1947")


def test_lees_xml_conclusie_en_partijen():
    v = mtdsg.lees_xml(XML_X10.read_bytes())
    assert v.titel == "United Nations Convention on Contracts for the International Sale of Goods"
    assert v.conclusie == date(1980, 4, 11)
    assert v.inwerkingtreding == "1 January 1988, in accordance with article 99(1)."
    assert (v.ondertekenaars, v.partijen) == (18, 97)


def test_lees_xml_deelnemerstabel_met_elke_handeling():
    v = mtdsg.lees_xml(XML_X10.read_bytes())
    deelnemers = {d.naam.split("<superscript>")[0]: d for d in v.deelnemers}

    albanie = deelnemers["Albania"]
    assert (albanie.geratificeerd, albanie.handeling) == (date(2009, 5, 13), "toetreding")
    oostenrijk = deelnemers["Austria"]
    assert (oostenrijk.ondertekend, oostenrijk.geratificeerd, oostenrijk.handeling) == (
        date(1980, 4, 11), date(1987, 12, 29), "ratificatie")
    nederland = deelnemers["Netherlands (Kingdom of the)"]
    assert (nederland.ondertekend, nederland.geratificeerd, nederland.handeling) == (
        date(1981, 5, 29), date(1990, 12, 13), "aanvaarding")
    china = deelnemers["China"]
    assert (china.geratificeerd, china.handeling) == (date(1986, 12, 11), "goedkeuring")
    bosnie = deelnemers["Bosnia and Herzegovina"]
    assert (bosnie.geratificeerd, bosnie.handeling) == (date(1994, 1, 12), "opvolging")
    ghana = deelnemers["Ghana"]
    assert (ghana.ondertekend, ghana.geratificeerd, ghana.handeling) == (date(1980, 4, 11), None, None)


def _transport():
    html = HOOFDSTUK_10.read_bytes()
    xml = XML_X10.read_bytes()

    def h(req: httpx.Request):
        if req.url.path.endswith("/Treaties.aspx"):
            q = parse_qs(urlparse(str(req.url)).query)
            if q.get("id") == ["10"]:
                return httpx.Response(200, content=html)
            return httpx.Response(200, content=b"<html><body></body></html>")
        if req.url.path.endswith("X-10.en.xml"):
            return httpx.Response(200, content=xml)
        return httpx.Response(404)
    return httpx.MockTransport(h)


def test_import_maakt_wettekst_en_geen_dubbel():
    ids = ("X-1-a", "X-1-b", "X-9", "X-10")
    with session() as s:
        for wid in ids:
            for w in s.scalars(select(Wettekst).where(Wettekst.stelsel_code == "UN", Wettekst.wet_id == wid)):
                s.delete(w)
        s.commit()
        with httpx.Client(transport=_transport()) as c:
            r = mtdsg.importeer(s, limiet=4, c=c, melding=lambda m: None)
        assert (r.bekeken, r.nieuw, r.bijgewerkt, r.fouten) == (4, 4, 0, 0)
        w = s.scalar(select(Wettekst).where(Wettekst.stelsel_code == "UN", Wettekst.wet_id == "X-10"))
        assert w is not None
        assert (w.wet, w.titel, w.versie, w.taal, w.kern, w.aantal) == (
            None, "United Nations Convention on Contracts for the International Sale of Goods",
            "1980-04-11", "en", False, 0)
        assert w.bestand is None
        assert w.bron_url == ("https://treaties.un.org/Pages/ViewDetails.aspx?src=TREATY&mtdsg_no=X-10"
                              "&chapter=10&clang=_en")
        # Een verdrag zonder XML (404): alleen wat de lijst gaf.
        x9 = s.scalar(select(Wettekst).where(Wettekst.stelsel_code == "UN", Wettekst.wet_id == "X-9"))
        assert (x9.titel, x9.versie) == ("Constitution of the United Nations Industrial Development Organization",
                                         "onbekend")
        # Tweede keer: bijwerken, geen dubbele rij.
        with httpx.Client(transport=_transport()) as c:
            r2 = mtdsg.importeer(s, limiet=4, c=c, melding=lambda m: None)
        assert (r2.bekeken, r2.nieuw, r2.bijgewerkt, r2.fouten) == (4, 0, 4, 0)
        assert len(s.scalars(select(Wettekst).where(Wettekst.stelsel_code == "UN", Wettekst.wet_id == "X-10")).all()) == 1
        for wid in ids:
            for w in s.scalars(select(Wettekst).where(Wettekst.stelsel_code == "UN", Wettekst.wet_id == wid)):
                s.delete(w)
        s.commit()


def test_dekking_un_tegen_mtdsg_lijst(monkeypatch):
    monkeypatch.setattr(mtdsg, "hoofdstuk_nummers", lambda c=None: {"X-1-a", "X-10", "X-9999"})
    with session() as s:
        if not s.scalar(select(Wettekst).where(Wettekst.stelsel_code == "UN", Wettekst.wet_id == "X-10")):
            s.add(Wettekst(stelsel_code="UN", wet_id="X-10", titel="CISG", versie="1980-04-11",
                           bron_url=mtdsg.WEB.format(nr="X-10", id=10), aantal=0, kern=False, taal="en"))
            s.commit()
        r = dekking.meet(s, "UN")
        s.commit()
        assert r.methode == "register"
        assert r.bron == "MTDSG: verdragen neergelegd bij de Secretaris-Generaal"
        assert (r.totaal, r.aanwezig) == (3, 1)
        assert "X-9999" in (r.ontbrekend or "")
        s.flush()
        for w in s.scalars(select(Wettekst).where(Wettekst.stelsel_code == "UN", Wettekst.wet_id == "X-10")):
            s.delete(w)
        s.commit()


def test_pdf_url_kiest_de_authentieke_tekst_van_de_viewdetails_pagina():
    html = (
        '<a href="/doc/source/guide_en.pdf">Website User Guide</a>'
        '<a id="ctl00_rptText_ctl00_hypCTC" href="/doc/Treaties/1988/Ch_X_10p.pdf">Certified true copy<br/><br/></a>'
    )
    assert mtdsg.pdf_url(html) == "https://treaties.un.org/doc/Treaties/1988/Ch_X_10p.pdf"
    assert mtdsg.pdf_url('<html><body><a href="/x.pdf">iets anders</a></body></html>') is None


def test_parse_pdf_knip_op_article_n(monkeypatch):
    monkeypatch.setattr(mtdsg.pdftekst, "regels", lambda data: [
        ["UNITED NATIONS", "Article 1", "Purpose", "The purpose is", "interna-", "tional.", "", "(1) First."],
        ["Article 2", "Second article.", "Article 10", "Tiende artikel."],
    ])
    g = mtdsg.parse(b"%PDF", "X-TEST", bron_url="https://treaties.un.org/x.pdf", titel="Verdrag", versie="1980-04-11")
    assert [(a.nummer, a.tekst) for a in g.artikelen] == [
        ("1", "Purpose The purpose is international.\n\n(1) First."),
        ("2", "Second article."),
        ("10", "Tiende artikel."),
    ]
    assert (g.titel, g.versie, g.stijl, g.ruw_extensie) == ("Verdrag", "1980-04-11", "Art", "pdf")


def test_parse_pdf_zonder_tekstlaag_of_artikelen_blijft_leeg(monkeypatch):
    monkeypatch.setattr(mtdsg.pdftekst, "regels", lambda data: [[], ["Alleen een omslag"]])
    g = mtdsg.parse(b"%PDF", "X-TEST", titel="Verdrag", versie="1980-04-11")
    assert g.artikelen == [] and g.titel == "Verdrag"


def _transport_met_tekst():
    html = HOOFDSTUK_10.read_bytes()
    xml = XML_X10.read_bytes()
    pagina = (b'<html><body><a id="ctl00_ContentPlaceHolder1_rptText_ctl00_hypCTC" '
              b'href="/doc/Treaties/1988/Ch_X_10p.pdf">Certified true copy<br/></a></body></html>')
    pdf = b"%PDF-1.4 nep"

    def h(req: httpx.Request):
        if req.url.path.endswith("/Treaties.aspx"):
            q = parse_qs(urlparse(str(req.url)).query)
            if q.get("id") == ["10"]:
                return httpx.Response(200, content=html)
            return httpx.Response(200, content=b"<html><body></body></html>")
        if req.url.path.endswith("X-10.en.xml"):
            return httpx.Response(200, content=xml)
        if req.url.path.endswith("/ViewDetails.aspx"):
            return httpx.Response(200, content=pagina)
        if req.url.path.endswith("Ch_X_10p.pdf"):
            return httpx.Response(200, content=pdf)
        return httpx.Response(404)
    return httpx.MockTransport(h)


def _ruim_un_op(ids):
    with session() as s:
        for wid in ids:
            for w in s.scalars(select(Wettekst).where(Wettekst.stelsel_code == "UN", Wettekst.wet_id == wid)):
                s.delete(w)
        s.commit()


def test_import_teksten_idempotent(monkeypatch):
    ids = ("X-1-a", "X-1-b", "X-9", "X-10")
    _ruim_un_op(ids)
    monkeypatch.setattr(mtdsg.pdftekst, "regels", lambda data: [
        ["Article 1", "The Convention applies.", "", "(1) First paragraph.", "Article 2", "Second article."],
    ])
    with session() as s:
        with httpx.Client(transport=_transport_met_tekst()) as c:
            r = mtdsg.importeer(s, limiet=4, c=c, melding=lambda m: None, teksten=True)
        assert (r.bekeken, r.nieuw, r.bijgewerkt, r.fouten, r.teksten) == (4, 4, 0, 0, 4)
        w = s.scalar(select(Wettekst).where(Wettekst.stelsel_code == "UN", Wettekst.wet_id == "X-10"))
        assert [a.nummer for a in w.artikelen] == ["1", "2"]
        assert w.artikelen[0].tekst == "The Convention applies.\n\n(1) First paragraph."
        assert (w.aantal, w.grootte, w.bestand) == (2, sum(len(a.tekst) for a in w.artikelen), None)
        artikel_ids = {a.nummer: a.id for a in w.artikelen}

        with httpx.Client(transport=_transport_met_tekst()) as c:
            r2 = mtdsg.importeer(s, limiet=4, c=c, melding=lambda m: None, teksten=True)
        assert (r2.bekeken, r2.nieuw, r2.bijgewerkt, r2.fouten, r2.teksten) == (4, 0, 4, 0, 4)
        s.expire_all()
        w = s.scalar(select(Wettekst).where(Wettekst.stelsel_code == "UN", Wettekst.wet_id == "X-10"))
        assert len(w.artikelen) == 2 and {a.nummer: a.id for a in w.artikelen} == artikel_ids
    _ruim_un_op(ids)


def test_import_teksten_scan_zonder_tekstlaag_is_geen_fout(monkeypatch):
    ids = ("X-1-a", "X-1-b", "X-9", "X-10")
    _ruim_un_op(ids)
    monkeypatch.setattr(mtdsg.pdftekst, "regels", lambda data: [[], ["Omslag zonder tekstlaag"]])
    with session() as s:
        with httpx.Client(transport=_transport_met_tekst()) as c:
            r = mtdsg.importeer(s, limiet=4, c=c, melding=lambda m: None, teksten=True)
        assert (r.bekeken, r.fouten, r.teksten) == (4, 0, 0)
        w = s.scalar(select(Wettekst).where(Wettekst.stelsel_code == "UN", Wettekst.wet_id == "X-10"))
        assert len(w.artikelen) == 0 and w.aantal == 0
    _ruim_un_op(ids)


def test_schrijf_partijen_idempotent_en_onbekende_staat():
    with session() as s:
        for w in s.scalars(select(Wettekst).where(Wettekst.stelsel_code == "UN", Wettekst.wet_id == "X-TEST")):
            s.delete(w)
        s.commit()
        w = Wettekst(stelsel_code="UN", wet_id="X-TEST", titel="Verdrag", versie="1980-04-11",
                     bron_url=mtdsg.WEB.format(nr="X-TEST", id=10), aantal=0, kern=False, taal="en")
        s.add(w)
        s.flush()
        deelnemers = (
            mtdsg.Deelnemer("Netherlands (Kingdom of the)", date(1981, 5, 29), date(1990, 12, 13), "aanvaarding"),
            mtdsg.Deelnemer("Albania", None, date(2009, 5, 13), "toetreding"),
            mtdsg.Deelnemer("Neverland", None, date(2020, 1, 1), "ratificatie"),
            mtdsg.Deelnemer("Ghana", date(1980, 4, 11), None, None),  # alleen ondertekend, nog geen partij
        )
        bron = mtdsg.WEB.format(nr="X-TEST", id=10)
        assert mtdsg._schrijf_partijen(s, w, deelnemers, bron) == (2, 1)
        s.commit()
        eerste = {p.stelsel_code: (p.id, p.ondertekend, p.geratificeerd, p.handeling)
                  for p in s.scalars(select(Partij).where(Partij.wettekst_id == w.id))}
        assert set(eerste) == {"NL", "AL"}
        assert eerste["NL"][1:] == (date(1981, 5, 29), date(1990, 12, 13), "aanvaarding")
        assert eerste["AL"][1:] == (None, date(2009, 5, 13), "toetreding")

        # Nog een keer: dezelfde rij-id's, geen dubbele partijen, onbekende staat opnieuw geteld en niet opgeslagen.
        assert mtdsg._schrijf_partijen(s, w, deelnemers, bron) == (2, 1)
        s.commit()
        tweede = {p.stelsel_code: (p.id, p.ondertekend, p.geratificeerd, p.handeling)
                  for p in s.scalars(select(Partij).where(Partij.wettekst_id == w.id))}
        assert tweede == eerste

        # Wat niet meer in de tabel staat, verdwijnt.
        assert mtdsg._schrijf_partijen(s, w, (deelnemers[1], deelnemers[2]), bron) == (1, 1)
        s.commit()
        over = list(s.scalars(select(Partij).where(Partij.wettekst_id == w.id)))
        assert [p.stelsel_code for p in over] == ["AL"]
        s.delete(w)
        s.commit()

"""Wetten die geen gewone artikelnummers hebben (#406): AT "Art. 1 § 5", NO Romeins, en SE/JP/NO als één teksteenheid."""
import json

import httpx
import pytest

from synoptikon import db as database
from synoptikon.importers import egov, lovdata, ris, riksdagen, store
from synoptikon.models import Wettekst, ZonderTekst, now
from synoptikon.services import dekking
from synoptikon.services.artikelen import citeer


def _at(*labels):
    return "".join(f'<div class="documentContent"><h2 class="onlyScreenreader">{x}</h2><div class="TextContainer"><p>Tekst {x}</p></div></div>'
                   for x in labels)


def test_at_artikel_met_paragraaf():
    g = ris.parse(_at("Art. 1 § 1", "Art. 2 § 4", "Art. 2 § 5a"), "1")
    assert [a.nummer for a in g.artikelen] == ["1", "4", "5a"] and g.stijl is None  # doorgeteld: § 4 DSG
    g = ris.parse(_at("Art. 1 § 1", "Art. 1 § 2", "Art. 4 § 1"), "1")
    assert [a.nummer for a in g.artikelen] == ["1 § 1", "1 § 2", "4 § 1"]
    assert citeer("AT", "4 § 1", "EuroGenBeG", stijl_wet=g.stijl) == "Art. 4 § 1 EuroGenBeG"


def test_at_overgangsbepalingen_blijven_weg():
    g = ris.parse(_at("§ 1", "§ 2", "Art. 10 § 1", "Art. 10 § 2"), "1")
    assert [a.nummer for a in g.artikelen] == ["1", "2"]


def _se(h, **uppgift):
    return json.dumps({"dokumentstatus": {"dokument": {"html": f"<b>SFS nr</b>: 1959:1<br /><hr /><div>{h}</div>", "titel": "Lag (1959:1)"},
                                          "dokuppgift": {"uppgift": [{"kod": k, "text": v} for k, v in uppgift.items()]}}}).encode()


def test_se_zonder_paragrafen():
    d = _se('<p><a name="S1"></a></p>Första stycket. <p><a name="S2"></a></p>Andra stycket.'
            '<h4 name="Övergångsbestämmelser "><a name="Ö">Övergångsbestämmelser </a></h4>1977:1001')
    [a] = riksdagen.parse(d, "sfs-1959-1").artikelen
    assert (a.nummer, a.tekst) == ("sfs-1959-1", "Första stycket.\n\nAndra stycket.")
    assert citeer("SE", a.nummer) == "SFS 1959:1"
    met = _se('Avtalet gäller. <h3 name="overgang"><a name="overgang">Övergångsbestämmelser</a></h3>2009:1<br />1. Kraft.'
              '<h4 name="Bilaga"><a name="Bilaga">Bilaga</a></h4><p><a name="S3"></a></p>AGREEMENT')
    assert riksdagen.parse(met, "sfs-1959-1").artikelen[0].tekst == "Avtalet gäller.\n\nBilaga\n\nAGREEMENT"
    assert riksdagen.parse(_se('<p><a name="S1"></a></p>'), "sfs-2006-909").artikelen == []


def test_se_ingetrokken_niet_ingelezen(monkeypatch):
    weg = _se("Tekst.", upphavd="1987-07-01 00:00:00")
    assert riksdagen.parse(weg, "sfs-1959-1").artikelen == [] and riksdagen.upphavd(weg) == "1987-07-01"
    assert len(riksdagen.parse(_se("Tekst.", upphavd="2999-01-01 00:00:00"), "sfs-1959-1").artikelen) == 1
    # met paragrafen blijft een ingetrokken wet zoals ze was
    assert len(riksdagen.parse(_se('<a class="paragraf" name="P1"><b>1 §</b></a> x', upphavd="1987-07-01"), "sfs-1959-1").artikelen) == 1


def test_se_successionsordning():
    d = _se('<a class="paragraf" name="P1"><b><p />\n\n§ 1. </b></a> Tronen.<p /><a class="paragraf" name="P2"><b><p />\n\n§ 2. </b></a> Rike.')
    assert [(a.nummer, a.tekst) for a in riksdagen.parse(d, "sfs-1810-0926").artikelen] == [("1", "Tronen."), ("2", "Rike.")]


def _jp(inhoud):
    return f'<r><Law Year="4"><LawBody><LawTitle>法</LawTitle><MainProvision>{inhoud}</MainProvision></LawBody></Law></r>'.encode()


def test_jp_alleen_leden():
    lid = "<Paragraph><ParagraphNum>{}</ParagraphNum><ParagraphSentence><Sentence>{}</Sentence></ParagraphSentence></Paragraph>"
    [a] = egov.parse(_jp(lid.format("", "本文。") + lid.format("２", "次項。")), "204AC0000000018").artikelen
    assert (a.nummer, a.tekst) == ("204AC0000000018", "本文。\n\n２ 次項。") and citeer("JP", a.nummer) == a.nummer
    tabel = ("<Paragraph><ParagraphNum/><ParagraphSentence><Sentence>次の表。</Sentence></ParagraphSentence><TableStruct><Table><TableRow>"
             "<TableColumn><Sentence>甲</Sentence></TableColumn><TableColumn><Sentence>一</Sentence></TableColumn></TableRow></Table></TableStruct>"
             "<List><ListSentence><Sentence>乙</Sentence></ListSentence></List></Paragraph>")
    assert egov.parse(_jp(tabel), "204AC0000000018").artikelen[0].tekst == "次の表。\n甲 | 一\n乙"
    assert egov.parse(_jp(""), "204AC0000000018").artikelen == []


def test_jp_serverfout_valt_terug_op_versie_1(monkeypatch):
    def antwoord(req):
        pad = req.url.path
        if "/2/law_data/" in pad:
            return httpx.Response(500, text="<ErrorInfo/>")
        if "/law_revisions/" in pad:
            return httpx.Response(200, json={"revisions": [
                {"current_revision_status": "UnEnforced", "amendment_enforcement_date": "2029-10-01"},
                {"current_revision_status": "CurrentEnforced", "amendment_enforcement_date": "2026-10-01"}]})
        return httpx.Response(200, content=_jp('<Article Num="1"><Paragraph><ParagraphSentence><Sentence>本文。</Sentence></ParagraphSentence></Paragraph></Article>'))

    monkeypatch.setattr(egov, "client", lambda **kw: httpx.Client(transport=httpx.MockTransport(antwoord)))
    g = egov.haal_op("211AC0000000070")
    assert g.versie == "2026-10-01" and [a.nummer for a in g.artikelen] == ["1"]


def _no(inhoud, titel="Lov om noe"):
    return f'<html><header><dd class="title">{titel}</dd></header><main><h1>{titel}</h1>{inhoud}</main></html>'.encode()


def _no_art(waarde):
    return (f'<article class="legalArticle"><h4 class="legalArticleHeader"><span class="legalArticleValue">{waarde}</span></h4>'
            '<article class="legalP">Tekst.</article></article>')


def test_no_romeinse_artikelen():
    g = lovdata.parse(_no(_no_art("Art I") + _no_art("Art VIII")), "1961-06-12-0")
    assert [a.nummer for a in g.artikelen] == ["I", "VIII"] and g.stijl == "Art"
    assert citeer("NO", "VIII", stijl_wet="Art", los=True) == "Art. VIII"


def test_no_als_geheel():
    g = lovdata.parse(_no('<section class="section"><h2>I.</h2><article class="legalP">Een.</article>'
                          '<article class="changesToParent">Endret ved lov</article></section>' + _no_art("15 Art")), "1951-06-29-34")
    [a] = g.artikelen
    assert (a.nummer, a.tekst) == ("1951-06-29-34", "I.\n\nEen.\n\n15 Art\n\nTekst.")
    assert citeer("NO", a.nummer) == "LOV-1951-06-29-34" and citeer("NO", "1687-04-15-0") == "LOV-1687-04-15"
    assert lovdata.parse(_no('<article class="changesToParent">Opphevet</article>'), "1951-06-29-34").artikelen == []


def test_no_wijzigingswetten_niet_in_het_register(monkeypatch):
    p = '<article class="legalP">Endres.</article>'
    monkeypatch.setattr(lovdata, "_dataset", lambda: {
        "nl/nl-20100101-001.xml": _no(p, "Lov om endringer i plan- og bygningsloven"),
        "nl/nl-20100101-002.xml": _no(p, "Lov om endringar i lov om kringkasting"),
        "nl/nl-20100101-003.xml": _no(_no_art("§ 1"), "Lov om endring i og tillegg til skatteloven"),
        "nl/nl-20100101-004.xml": _no(p, "Lov om Perlefiskeriet")})
    assert lovdata.geldende_ids() == {"2010-01-01-3", "2010-01-01-4"}


def test_dekking_telt_lege_en_ingetrokken_niet_mee(monkeypatch):
    monkeypatch.setattr(riksdagen, "geldende_wetten", lambda: {"sfs-1-1", "sfs-1-2", "sfs-1-3", "sfs-1-4"})
    reden = {"sfs-1-1": "ingetrokken per 1987-07-01", "sfs-1-2": "de bron geeft geen tekst", "sfs-1-3": "HTTP 500"}
    with database.session() as s:
        for i, r in reden.items():
            s.add(ZonderTekst(stelsel_code="SE", wet_id=i, titel=f"overgeslagen na 3 nachten: {r}", gezien=now()))
        s.flush()
        m = dekking._se(s)
        assert m.officieel == {"sfs-1-3", "sfs-1-4"} and "2 zonder tekst of ingetrokken" in m.bron
        s.rollback()


@pytest.mark.parametrize("stelsel,taal,g", [
    ("SE", "sv", lambda: riksdagen.parse(_se("Ved eller annat virke."), "sfs-1959-1")),
    ("NO", "no", lambda: lovdata.parse(_no('<article class="legalP">Ved eller annat virke.</article>'), "1951-06-29-34")),
    ("AT", "de", lambda: ris.parse(_at("Art. 1 § 1", "Art. 4 § 1").replace("Tekst Art. 4 § 1", "Ved eller annat virke."), "20001063"))])
def test_op_de_paginas(client, stelsel, taal, g):
    g = g()
    with database.session() as s:
        w = store.sla_op(s, stelsel, g, wet=None, taal=taal, kern=False, vervang=True)
        s.commit()
        wid = w.id
    try:
        nr = g.artikelen[-1].nummer
        for adres in (f"/wetteksten/{wid}", f"/stelsels/{stelsel}/wet/{wid}", f"/artikelen/{stelsel}/{nr}"):
            r = client.get(adres)
            assert r.status_code == 200 and "Ved eller annat virke" in r.text, adres
            assert (nr if adres.startswith("/wetteksten") else citeer(stelsel, nr, stijl_wet=g.stijl, los=True)) in r.text, adres
    finally:
        with database.session() as s:
            s.delete(s.get(Wettekst, wid))
            s.commit()

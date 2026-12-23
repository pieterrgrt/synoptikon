"""Supreme Court of India, Constitutional Court (ZA) en Supreme Court (NZ): lijsten lezen en importeren, zonder netwerk (#327)."""
import io
import json
import tarfile
from datetime import date

import httpx
import pytest
from sqlalchemy import delete, select

from synoptikon import cli
from synoptikon import db as database
from synoptikon.importers import insc, nzsc, pdftekst, zacc
from synoptikon.models import Uitspraak, Verwijzing
from synoptikon.services import gegevensbronnen, uitspraken

INSC_HTML = ("<button><font size='4'> <strong>VIJAY SINGH<span class='fst-italic'> versus </span>THE STATE OF BIHAR &amp; ANR. </strong>- "
             "<span class='escrText'>[2024] 10 S.C.R. 108</span><span class='ncDisplay'>2024 INSC 735</span></font><br>"
             "<span> Decision Date :</span><font color='green'> 25-09-2024</font><span> | Case No :</span>"
             "<font color='green'> CRIMINAL APPEAL No. 1031/2015</font>")


def _tar(*rijen: dict) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as t:
        for i, r in enumerate(rijen):
            data = json.dumps(r).encode()
            lid = tarfile.TarInfo(f"{i}.json")
            lid.size = len(data)
            t.addfile(lid, io.BytesIO(data))
    return buf.getvalue()


INSC_TAR = _tar({"raw_html": INSC_HTML, "path": "2024_10_108_125", "nc_display": "2024INSC735"},
                {"raw_html": INSC_HTML.replace("25-09-2024", "26-09-2024"), "path": "2024_9_1_2", "nc_display": ""},
                {"raw_html": "", "path": "leeg", "nc_display": ""})


def _veld(naam, *waarden):
    return f'<element name="{naam}"><element name="none">' + "".join(f'<field name="value">{w}</field>' for w in waarden) + "</element></element>"


def _record(nr, citatie, dag, link, *bestanden):
    b = "".join(f'<element name="bitstream"><field name="name">{n}</field><field name="url">https://collections.concourt.org.za/bitstreams/{nr}-{i}/download</field></element>'
                for i, n in enumerate(bestanden))
    return (f'<record><header><identifier>oai:collections.concourt.org.za:20.500.12144/{nr}</identifier></header><metadata>'
            f'<metadata xmlns="http://www.lyncode.com/xoai"><element name="dc">{_veld("title", "Brink v Kitshoff NO")}'
            f'<element name="identifier">{_veld("citation", citatie)}{_veld("casenumber", "CCT 15/95")}</element>'
            f'<element name="date">{_veld("judgment", dag)}</element><element name="link">{_veld("judgment", *link)}</element></element>'
            f'<element name="bundles"><element name="bundle"><field name="name">ORIGINAL</field><element name="bitstreams">{b}</element></element></element>'
            "</metadata></metadata></record>")


OAI = '<OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/">{}</OAI-PMH>'
ZA_LIJST = OAI.format("<ListRecords>"
    + _record(1, "[1996] ZACC 9; 1996 (4) SA 197 (CC)", "15 May 1996",
              ["https://x/bitstream/Full%20judgment%20Official%20version.pdf?sequence=1&amp;amp;isAllowed=y"],
              "Heads of argument.pdf", "Full judgment Official version.pdf")
    + _record(2, "[1996] ZACC 10", "16 May 1996", [], "Summary of judgment.pdf", "Earlier judgment SCA.pdf", "Full judgment (922 Kb).pdf")
    + _record(3, "[1996] ZACC 11", "17 May 1996", [], "Summary of judgment.pdf") + "</ListRecords>")
ZA_SETS = OAI.format("<ListSets>" + "".join(f"<set><setSpec>{s}</setSpec><setName>{n}</setName></set>"
                                            for s, n in (("col_a", "1995"), ("col_b", "Court Roll 2017"), ("col_c", "1996"))) + "</ListSets>")


def _rij(label, inhoud):
    return (f'<div class="judgment__label"><span class="judgment__text">{label}</span></div>'
            f'<div class="judgment__content">{inhoud}</div>')


NZ_PAGINA = ('<div class="judgment">' + _rij("Case name", '<a href="/assets/cases/2026/2026-NZSC-198.pdf"><span class="judgment__text">Apanui v Commissioner of Police</span></a>')
             + _rij("Case number", '<span class="judgment__text">[2026] NZSC 198</span>')
             + _rij("Date of Judgment", '<span class="judgment__text">22 December 2026</span>') + "</div>")


@pytest.fixture
def opgeruimd():
    yield
    with database.session() as s:
        ids = list(s.scalars(select(Uitspraak.id).where(Uitspraak.stelsel_code.in_(("IN", "ZA", "NZ")))))
        s.execute(delete(Verwijzing).where(Verwijzing.van_id.in_(ids)))
        s.execute(delete(Uitspraak).where(Uitspraak.id.in_(ids)))
        s.commit()


def test_insc_leest_de_jaargang_nieuwste_eerst():
    zonder_nummer, vijay = insc.lees_tar(INSC_TAR, 2024)
    assert zonder_nummer.bron_id == "[2024] 10 S.C.R. 108" and zonder_nummer.parallel == []
    assert (vijay.bron_id, vijay.citatie_id, vijay.parallel) == ("[2024] INSC 735", "2024 INSC 735", ["[2024] 10 S.C.R. 108"])
    assert vijay.titel == "VIJAY SINGH v. THE STATE OF BIHAR & ANR." and vijay.datum == date(2024, 9, 25)
    assert vijay.zaaknummer == "CRIMINAL APPEAL No. 1031/2015"
    assert vijay.pdf_url.endswith("/year=2024/english/2024_10_108_125_EN.pdf")


def test_insc_verwijzingen_naar_de_indiase_reeks():
    c = [v.naar_citatie for v in insc.verwijzingen("See [2007] 3 SCR 507, 2024 INSC 735 and 2023 INSC 1.", "[2024] INSC 735")]
    assert c == ["[2007] 3 S.C.R. 507", "[2023] INSC 1"]
    assert uitspraken.uitspraak_citaties("[1990] 1 SCR 1") == ["[1990] 1 SCR 1"]  # Canada blijft zonder punten


def test_insc_tekst_zonder_kopregels():
    kop = ["[2024] 10 S.C.R. 109", "Vijay Singh v. The State of Bihar"]
    t = insc.tekst(["4. Shorn of details, the", *kop, "facts reveal this.", *kop, "5. As per the case.", *kop, "Digital Supreme Court Reports"])
    assert t == "4. Shorn of details, the facts reveal this.\n\n5. As per the case."


def test_zacc_kiest_de_uitspraak_zelf():
    token, uit = zacc.lees(ZA_LIJST)
    assert token is None and [g.bron_id for g in uit] == ["[1996] ZACC 9", "[1996] ZACC 10"]  # ZACC 11 heeft alleen een samenvatting
    assert uit[0].pdf_url.endswith("/1-1/download") and uit[1].pdf_url.endswith("/2-2/download")
    assert uit[0].parallel == ["1996 (4) SA 197 (CC)"] and uit[0].datum == date(1996, 5, 15)
    assert zacc.jaarsets(ZA_SETS) == ["col_c", "col_a"]


def test_nzsc_leest_de_pagina_en_laat_voetregels_weg():
    (g,) = nzsc.lees(NZ_PAGINA)
    assert (g.bron_id, g.titel, g.datum) == ("[2026] NZSC 198", "Apanui v Commissioner of Police", date(2026, 12, 22))
    assert g.pdf_url == "https://www.courtsofnz.govt.nz/assets/cases/2026/2026-NZSC-198.pdf"
    assert nzsc.tekst(["[1] Section 364 allows", "APANUI v COMMISSIONER [2026] NZSC 198 [22 December 2026]", "12 ", "costs orders.", "[2] The appellant"]) \
        == "[1] Section 364 allows costs orders.\n\n[2] The appellant"


def _antwoord(req: httpx.Request) -> httpx.Response:
    u = str(req.url)
    if u.endswith("year=2024/metadata.tar"):
        return httpx.Response(200, content=INSC_TAR)
    if req.url.path == "/server/oai/request":
        if req.url.params["verb"] == "ListSets":
            return httpx.Response(200, text=ZA_SETS)
        return httpx.Response(200, text=ZA_LIJST if req.url.params["set"] == "col_c" else OAI.format(""))
    if u == nzsc.LIJST:
        return httpx.Response(200, text=NZ_PAGINA)
    if u.endswith((".pdf", "/download")):
        return httpx.Response(200, content=b"pdf")
    return httpx.Response(404)


@pytest.mark.parametrize("module, stelsel, gerecht, aantal", [(insc, "IN", "IN-INSC", 2), (zacc, "ZA", "ZA-ZACC", 2), (nzsc, "NZ", "NZ-NZSC", 1)])
def test_importeer_en_tweede_keer_overslaan(monkeypatch, opgeruimd, module, stelsel, gerecht, aantal):
    monkeypatch.setattr(pdftekst, "regels", lambda data: [["[1] We follow [1932] AC 562."]])
    verzoeken = []
    c = httpx.Client(transport=httpx.MockTransport(lambda r: verzoeken.append(str(r.url)) or _antwoord(r)))
    with database.session() as s:
        r = module.importeer(s, c=c)
        assert (r.bekeken, r.nieuw, r.fouten) == (aantal, aantal, 0)
        u = s.scalars(select(Uitspraak).where(Uitspraak.stelsel_code == stelsel)).first()
        assert u.gerecht_code == gerecht and u.tekst == "[1] We follow [1932] AC 562." and u.taal == "en"
        assert s.scalar(select(Verwijzing.naar_citatie).where(Verwijzing.van_id == u.id)) == "[1932] AC 562"
        verzoeken.clear()
        r = module.importeer(s, c=c)
        assert (r.nieuw, r.overgeslagen) == (0, aantal)
        assert not [v for v in verzoeken if v.endswith((".pdf", "/download"))]
        assert module.importeer(s, limiet=1, c=c).bekeken == 1


def test_pdf_zonder_tekst_telt_als_fout(monkeypatch, opgeruimd):
    monkeypatch.setattr(pdftekst, "regels", lambda data: [[""]])
    meldingen = []
    with database.session() as s:
        r = nzsc.importeer(s, c=httpx.Client(transport=httpx.MockTransport(_antwoord)), melding=meldingen.append)
    assert (r.nieuw, r.fouten) == (0, 1) and "zonder tekstlaag" in meldingen[0]


def test_cli_kiest_de_bron(monkeypatch, capsys):
    from synoptikon.importers.uitspraak_opslag import Resultaat

    monkeypatch.setattr(zacc, "importeer", lambda s, limiet, opnieuw: Resultaat(bekeken=limiet, nieuw=limiet))
    assert cli.main(["uitspraken", "--bron", "zacc", "--limiet", "3"]) == 0
    assert "zacc: 3 bekeken, 3 nieuw" in capsys.readouterr().out


def test_elk_stelsel_heeft_een_regel_voor_rechtspraak():
    met = {b.stelsel for b in gegevensbronnen.BRONNEN if b.soort == "rechtspraak"}
    assert {"CA", "AU", "NZ", "IE", "IN", "SG", "HK", "ZA"} <= met
    assert gegevensbronnen.mag_importeren(insc.META, commercieel=True)
    assert gegevensbronnen.mag_importeren(nzsc.LIJST) and not gegevensbronnen.mag_importeren(nzsc.LIJST, commercieel=True)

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
from synoptikon.importers import bijwerken, insc, nzsc, pdftekst, uitspraak_opslag, zacc
from synoptikon.importers.ruimte import Stop
from synoptikon.models import Bijwerking, Uitspraak, Verwijzing, ZonderTekst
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
        s.execute(delete(ZonderTekst).where(ZonderTekst.wet_id.like("uitspraak:%")))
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


@pytest.mark.parametrize("module, stelsel, gerecht, aantal", [(insc, "IN", "IN-INSC", 2), (zacc, "ZA", "ZA-ZACC", 2), (nzsc, "NZ", "NZ-SC", 1)])
def test_importeer_en_tweede_keer_overslaan(monkeypatch, opgeruimd, module, stelsel, gerecht, aantal):
    monkeypatch.setattr(pdftekst, "regels", lambda data: [["[1] We follow [1932] AC 562."]])
    monkeypatch.setattr(pdftekst, "regels_en_noten", lambda data: [(["[1] We follow [1932] AC 562."], [])])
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
    monkeypatch.setattr(pdftekst, "regels_en_noten", lambda data: [([""], [])])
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


# --- nachtronde, koppelen en voetnoten (#363) ---------------------------------------------

@pytest.fixture
def nacht(monkeypatch, opgeruimd):
    """Een ronde zonder netwerk; geeft (maak, verzoeken)."""
    monkeypatch.setattr(pdftekst, "regels", lambda data: [["1. See [2024] 9 SCR 1 and [2007] 3 SCR 507."]])
    monkeypatch.setattr(pdftekst, "regels_en_noten", lambda data: [(["[1] We follow [1932] AC 562."], [])])
    monkeypatch.setattr(insc, "jaren", lambda tot=None: list(range(2026, 2009, -1)))
    verzoeken = []
    monkeypatch.setattr(uitspraak_opslag.http, "client", lambda: httpx.Client(
        transport=httpx.MockTransport(lambda r: verzoeken.append(str(r.url)) or _antwoord(r))))
    def maak(**kw):
        return bijwerken.Ronde(database.session_factory(), melder=lambda t: None, **kw)
    yield maak, verzoeken
    with database.session() as s:
        s.execute(delete(Bijwerking).where(Bijwerking.bron.in_(("insc", "zacc", "nzsc"))))


@pytest.mark.parametrize("bron, stelsel, aantal", [("insc", "IN", 2), ("zacc", "ZA", 2), ("nzsc", "NZ", 1)])
def test_nachtronde_leest_nieuwe_uitspraken(nacht, bron, stelsel, aantal):
    maak, _ = nacht
    for nieuw in (aantal, 0):  # de tweede nacht is er niets nieuws
        (t,) = maak(bronnen=[bron]).draai()
        assert (t.bron, t.stelsel, t.nieuw, t.fouten) == (bron, stelsel, nieuw, 0)
    with database.session() as s:
        assert [b.nieuw for b in s.scalars(select(Bijwerking).where(Bijwerking.bron == bron).order_by(Bijwerking.id))] == [aantal, 0]


def test_nachtlimiet_telt_alleen_wat_nieuw_is(nacht, monkeypatch):
    maak, _ = nacht
    monkeypatch.setitem(bijwerken.HOOGSTE_PER_NACHT, "zacc", 1)
    assert [maak(bronnen=["zacc"]).draai()[0].nieuw for _ in range(3)] == [1, 1, 0]


def test_nachtronde_slaat_over_bij_droog_en_ander_stelsel(nacht):
    maak, verzoeken = nacht
    assert maak(bronnen=["insc"], stelsels=["DE"]).draai() == []
    assert maak(bronnen=["nzsc"], droog=True).draai()[0].nieuw == 0
    assert verzoeken == []


def test_india_per_nacht_twee_nieuwste_jaren_en_een_deel_van_de_rest(nacht):
    maak, verzoeken = nacht
    per_nacht = []
    for k in range(1, 8):
        verzoeken.clear()
        maak(bronnen=["insc"], deel=(k, 7)).draai()
        per_nacht.append({int(v.split("year=")[1][:4]) for v in verzoeken if v.endswith("metadata.tar")})
    assert all({2026, 2025} <= n for n in per_nacht)
    assert set.union(*per_nacht) == set(range(2010, 2027)) and sum(len(n - {2026, 2025}) for n in per_nacht) == 15
    verzoeken.clear()
    r = maak(bronnen=["insc"])
    r.boven_plafond = True
    list(bijwerken.BRON_TAKEN["insc"](r))
    assert len([v for v in verzoeken if v.endswith("metadata.tar")]) == 2


def test_stop_bewaart_en_koppelt_wat_er_al_is(nacht, monkeypatch):
    maak, _ = nacht
    r, keer, gekoppeld = maak(bronnen=["insc"]), [], []

    def bewaak():
        keer.append(1)
        if len(keer) == 3:  # de bron zelf, de eerste en de tweede uitspraak
            raise Stop("schijf vol")

    monkeypatch.setattr(r, "bewaak", bewaak)
    monkeypatch.setattr(uitspraken, "koppel_uitgaand", lambda db, ids: gekoppeld.append(len(ids)))
    with pytest.raises(Stop):
        bijwerken.BRON_TAKEN["insc"](r)
    assert gekoppeld == [1] and r.tellingen[0].nieuw == 1 and r.tellingen[0].meldingen[0] == "gestopt: schijf vol"
    with database.session() as s:
        assert len(s.scalars(select(Uitspraak.id).where(Uitspraak.stelsel_code == "IN")).all()) == 1


def test_lijst_onbereikbaar_is_een_fout_van_de_bron(nacht, monkeypatch):
    maak, _ = nacht
    monkeypatch.setattr(nzsc, "lees", lambda pagina: 1 / 0)
    (t,) = maak(bronnen=["nzsc"]).draai()
    assert t.fouten == 1 and "ZeroDivisionError" in t.meldingen[0]


def test_koppelen_via_parallelle_vindplaats(nacht):
    """Een latere uitspraak citeert 2024 INSC 735 via haar vindplaats in de S.C.R."""
    maak, _ = nacht
    maak(bronnen=["insc"]).draai()
    with database.session() as s:
        per_id = {u.bron_id: u.id for u in s.scalars(select(Uitspraak).where(Uitspraak.stelsel_code == "IN"))}
        naar = dict(s.execute(select(Verwijzing.naar_citatie, Verwijzing.naar_uitspraak_id).where(Verwijzing.van_id == per_id["[2024] INSC 735"])).all())
        assert naar["[2007] 3 S.C.R. 507"] is None
        s.get(Uitspraak, per_id["[2024] INSC 735"]).parallel = '["[2024] 11 S.C.R. 5"]'
        u = Uitspraak(stelsel_code="IN", bron_id="[2025] INSC 1", citatie="X", taal="en")
        s.add(u)
        s.flush()
        uitspraken.vervang_verwijzingen(s, u, [Verwijzing(soort="uitspraak", naar_citatie="[2024] 11 S.C.R. 5")])
        s.flush()
        assert uitspraken.koppel_uitgaand(s, [u.id]) == 1
        s.expire_all()
        assert s.scalar(select(Verwijzing.naar_uitspraak_id).where(Verwijzing.van_id == u.id)) == per_id["[2024] INSC 735"]


def test_voetnoten_los_van_de_tekst():
    g, k, n = 12.0, 9.96, 6.48  # gewone tekst, voetnoot, nummer: de maten van het Supreme Court van NZ
    een = [("[1] The claim fails.", g), ("1", 8.04), (" It was", g), ("\n", g), (" \n", k), ("1", n), ("  Smith v Jones ", k), ("[2020] NZSC 7", k), (".\n", k),
           ("2", n), ("  See above n ", k), ("1", k), (", at", k)]
    twee = [("[12].\n", k), ("3", n), (" At [4].", k)]
    assert pdftekst._splits_noten(een, g) == (["[1] The claim fails.1 It was", "", ""], [("1", "Smith v Jones [2020] NZSC 7."), ("2", "See above n 1, at")])
    assert pdftekst._splits_noten([("out of time.", g), ("8", 8.04), (" \n", g)], g)[1] == []  # verwijzing aan het eind, geen noot
    assert pdftekst._splits_noten([("Alles even groot. 1 See", g)], g) == (["Alles even groot. 1 See"], [])
    assert pdftekst._splits_noten([("Tekst.\n", g), ("9  Sentencing remarks.\n", n), ("10  At [5].", n)], g)[1] == [("9", "Sentencing remarks."), ("10", "At [5].")]
    assert pdftekst._splits_noten(twee, g)[1] == [(None, "[12]."), ("3", "At [4].")]


def test_voetnoot_komt_achter_de_lopende_alinea(monkeypatch):
    monkeypatch.setattr(pdftekst, "regels_en_noten", lambda data: [
        (["[1] It was"], [("1", "See above, at")]), (["out of time.", "[2] Next."], [(None, "[12]."), ("2", "At [4].")])])
    assert nzsc.tekst(uitspraak_opslag._regels(b"", True)) == "[1] It was out of time.\n\nfn 1: See above, at [12].\n\n[2] Next.\n\nfn 2: At [4]."


def test_cli_bijwerken_kent_alle_bronnen(monkeypatch):
    gekozen = []
    monkeypatch.setattr(bijwerken.Ronde, "draai", lambda self: gekozen.append(self.bronnen) or [])
    cli.main(["bijwerken", "--bron", *bijwerken.BRONNEN])
    assert gekozen == [list(bijwerken.BRONNEN)] and set(bijwerken.BRONNEN) == set(bijwerken.BRON_TAKEN)


def _lijst(n):
    return lambda c: iter([uitspraak_opslag.Gelezen(f"[2020] ZACC {i}", f"A v {i}", None, f"https://collections.concourt.org.za/{i}/download", "u")
                           for i in range(n)])


def test_kapotte_pdfs_houden_de_rest_niet_tegen(nacht, monkeypatch):
    """25 kapotte vooraan: de eerste nacht stopt daar, de tweede slaat ze over en leest de goede."""
    maak, verzoeken = nacht
    monkeypatch.setattr(zacc, "lijst", _lijst(30))
    monkeypatch.setattr(uitspraak_opslag, "_regels", lambda data, noten: ["[1] Goed."] if int(verzoeken[-1].split("/")[-2]) >= 25 else [""])
    (een,), (twee,) = maak(bronnen=["zacc"]).draai(), maak(bronnen=["zacc"]).draai()
    assert (een.nieuw, een.fouten) == (0, 25) and "gestopt na 25 fouten" in een.meldingen
    assert (twee.nieuw, twee.fouten) == (5, 0)


def test_storing_bij_de_bron_wordt_niet_onthouden(nacht, monkeypatch):
    maak, _ = nacht
    monkeypatch.setattr(zacc, "lijst", _lijst(3))
    def storing(data, noten):
        raise httpx.ConnectError("weg")
    monkeypatch.setattr(uitspraak_opslag, "_regels", storing)
    assert maak(bronnen=["zacc"]).draai()[0].fouten == 3
    monkeypatch.setattr(uitspraak_opslag, "_regels", lambda data, noten: ["[1] Goed."])
    assert maak(bronnen=["zacc"]).draai()[0].nieuw == 3


def test_volgende_ronde_koppelt_wat_een_harde_stop_los_liet(nacht):
    maak, _ = nacht
    maak(bronnen=["insc"]).draai()
    with database.session() as s:
        ids = list(s.scalars(select(Uitspraak.id).where(Uitspraak.stelsel_code == "IN").order_by(Uitspraak.id)))
        s.add(Verwijzing(van_id=ids[1], soort="uitspraak", naar_citatie=s.get(Uitspraak, ids[0]).bron_id))
    maak(bronnen=["insc"]).draai()
    with database.session() as s:
        assert s.scalar(select(Verwijzing.id).where(Verwijzing.van_id == ids[1], Verwijzing.naar_uitspraak_id == ids[0]))


def test_advocaten_onder_de_slotalinea_zijn_geen_voetnoot(monkeypatch):
    monkeypatch.setattr(pdftekst, "regels_en_noten", lambda data: [
        (["[1] Text."], [("1", "At [39].")]), (["[2] We sustain the award."], [(None, "Solicitors: Crown Law Office"), ("2", "At [4].")])])
    assert nzsc.tekst(uitspraak_opslag._regels(b"", True)).split("\n\n") == [
        "[1] Text.", "fn 1: At [39].", "[2] We sustain the award.", "Solicitors: Crown Law Office", "fn 2: At [4]."]
    monkeypatch.setattr(pdftekst, "regels_en_noten", lambda data: [(["[1] Text."], [("1", "A.")]), (["more"], []), (["end"], [(None, "klein slot")])])
    assert uitspraak_opslag._regels(b"", True)[-1] == "klein slot"  # vorige bladzijde zonder noten: geen vervolg

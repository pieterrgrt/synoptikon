"""Federale rechtspraak van de VS uit de bulkbestanden van CourtListener (importers/courtlistener.py). De rijen zijn
nagemaakt in de vorm van versie 2026-09-30 (zelfde kolomnamen, quotes en escapes), met korte citaten uit de uitspraken."""
import bz2
import re
from datetime import date

import httpx
import pytest
from sqlalchemy import delete, func, select

from synoptikon.db import session
from synoptikon.importers import courtlistener as cl
from synoptikon.models import Gerecht, Uitspraak, Verwijzing
from synoptikon.seed.leading_cases import LEADING_CASES
from synoptikon.services import gegevensbronnen, gerechten, precedent, uitspraken

VERSIE = "2026-09-30"
OPINIE = ("id", "type", "author_str", "plain_text", "html", "html_lawbox", "html_columbia", "html_anon_2020", "xml_harvard",
          "xml_scan", "html_with_citations", "cluster_id")
ZAAK = ("id", "date_filed", "slug", "case_name_short", "case_name", "case_name_full", "syllabus", "citation_count",
        "precedential_status", "blocked", "docket_id")


def _csv(kop, *rijen) -> bytes:
    """Zoals PostgreSQL het schrijft: leeg = "", null = niets, en \\ voor quotes en backslashes in een veld."""
    def veld(v):
        return "" if v is None else '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'
    return "".join(",".join(r) + "\n" for r in [kop, *([veld(v) for v in rij] for rij in rijen)]).encode()


def _opinie(i, soort, zaak, html="", auteur="", **velden):
    rij = dict.fromkeys(OPINIE, "") | {"id": i, "type": soort, "cluster_id": zaak, "html_with_citations": html,
                                       "author_str": auteur} | velden
    return [rij[k] for k in OPINIE]


def _zaak(i, datum, naam, docket, geciteerd=0, status="Published", blocked="f", syllabus=""):
    return [i, datum, naam.lower().replace(" ", "-"), "", naam, "", syllabus, geciteerd, status, blocked, docket]


TABELLEN = {
    "dockets": _csv(("id", "docket_number", "court_id"), (1, "1", "scotus"), (2, "1 Misc.", "scotus"), (3, "95-1", "ca9"),
                    (4, "7", "nc"), (5, "9", "scotus"), (6, None, "scotus")),
    "opinion-clusters": _csv(
        ZAAK,
        _zaak(105221, "1954-05-17", "Brown v. Board of Education", 1, 900, syllabus="<p>Segregation of children</p>"),
        _zaak(105746, "1958-09-29", "Cooper v. Aaron", 2, 300),
        _zaak(3, "1997-02-03", "Doe v. \"Roe\"", 3, 5),
        _zaak(4, "1990-01-01", "State v. Other", 4),
        _zaak(5, "1990-01-01", "Afgeschermd v. X", 5, blocked="t"),
        _zaak(6, "1990-01-01", "Ongepubliceerd v. X", 5, status="Unpublished"),
        _zaak(7, "1954-05-17", "Small Order v. X", 6),
        _zaak(8, "1954-05-18", "Zonder Tekst v. X", 6)),
    "citations": _csv(
        ("id", "volume", "reporter", "page", "type", "cluster_id"),
        (1, "74", "S. Ct.", "686", 1, 105221), (2, "347", "U.S.", "483", 1, 105221), (3, "1954", "U.S. LEXIS", "2094", 6, 105221),
        (4, "358", "U.S.", "1", 1, 105746), (5, "123", "F.3d", "456", 1, 3), (6, "1", "N.C.", "1", 2, 4),
        (7, "347", "U.S.", "483", 1, 7)),
    "opinions": _csv(
        OPINIE,
        _opinie(1, "020lead", 105221, '<p>MR. CHIEF JUSTICE WARREN delivered the opinion.</p><p>In approaching this problem, we '
                '<span class="star-pagination">*492</span>cannot turn the clock back to 1868. See <em>Marbury</em>, 5 U.S. '
                '(1 Cranch) 137.</p>', "Warren"),
        _opinie(2, "010combined", 105746, plain_text="Alles nog eens samen."),
        _opinie(4, "030concurrence", 105746, "<p>I concur.</p>", "Frankfurter"),
        _opinie(3, "020lead", 105746, "<p>In <em>Brown</em> v. <em>Board of Education</em>, 347 U. S. 483, this Court decided "
                "C:\\pad. See also 123 F. 3d 456.</p>"),
        _opinie(5, "020lead", 3, plain_text="We follow 74 S.Ct.\n686 here.\n\nAFFIRMED."),
        _opinie(6, "020lead", 4, "<p>Staat</p>"), _opinie(7, "020lead", 5, "<p>Geheim</p>"),
        _opinie(8, "020lead", 7, "<p>Certiorari denied.</p>"), _opinie(9, "020lead", 8, "<p> </p>")),
}


class _Stroom(httpx.SyncByteStream):
    """Stuurt de data; met `breuk` verbreekt daarna de verbinding."""

    def __init__(self, data: bytes, breuk: bool = False) -> None:
        self.data, self.breuk = data, breuk

    def __iter__(self):
        yield self.data
        if self.breuk:
            raise httpx.ReadError("verbroken")


def _client(verzoeken, tabellen=TABELLEN, breuk=True, omvang=1000):

    def h(req: httpx.Request):
        if req.method == "HEAD":
            return httpx.Response(200, headers={"content-length": str(omvang)})
        if req.url.path == "/":
            tabel = req.url.params["prefix"]
            extra = f"<Key>{tabel}2026-12-31.csv.bz2</Key>" if "opinions" not in tabel else ""
            return httpx.Response(200, text=f"<Key>{tabel}{VERSIE}.csv.bz2</Key>{extra}")
        tabel = re.fullmatch(rf"/bulk-data/(.+)-{VERSIE}\.csv\.bz2", req.url.path).group(1)
        data = bz2.compress(tabellen[tabel][:200]) + bz2.compress(tabellen[tabel][200:])  # twee stromen achter elkaar
        verzoeken.append((tabel, req.headers.get("range"), req.headers.get("if-match")))
        if "range" in req.headers:
            begin = int(req.headers["range"][6:-1])
            return httpx.Response(206, stream=_Stroom(data[begin:]))
        kop = {"content-length": str(len(data)), "etag": '"abc"'}
        if breuk:
            return httpx.Response(200, headers=kop, stream=_Stroom(data[:150], True))
        return httpx.Response(200, headers=kop, stream=_Stroom(data))
    return httpx.Client(transport=httpx.MockTransport(h))


@pytest.fixture
def map_(client, tmp_path, monkeypatch):
    with session() as s:  # de testdatabase is gedeeld
        s.execute(delete(Uitspraak).where(Uitspraak.stelsel_code == "US"))
        s.commit()
    monkeypatch.setattr(cl.settings, "data_dir", tmp_path)
    monkeypatch.setattr(cl.time, "sleep", lambda s: None)
    return tmp_path


def test_import_met_netwerk(client, map_):
    verzoeken = []
    with session() as s, _client(verzoeken) as c:
        r = cl.importeer(s, ["scotus", "ca9"], c=c, melding=lambda m: None)
        assert (r.versie, r.bekeken, r.nieuw, r.zonder_tekst, r.fouten) == (VERSIE, 5, 4, 1, 0)
        assert ("opinions", "bytes=150-", '"abc"') in verzoeken  # hervat waar het brak, alleen bij hetzelfde bestand
        z = {u.bron_id: u for u in s.scalars(select(Uitspraak).where(Uitspraak.stelsel_code == "US"))}
        assert set(z) == {"347 U.S. 483", "358 U.S. 1", "123 F.3d 456", "CourtListener 7"}
        brown, cooper, doe = z["347 U.S. 483"], z["358 U.S. 1"], z["123 F.3d 456"]
        assert brown.citatie == "Brown v. Board of Education, 347 U.S. 483 (1954)"
        assert (brown.gerecht_code, brown.zaaknummer, brown.datum.isoformat()) == ("US-SCOTUS", "1", "1954-05-17")
        assert uitspraken.parallellen(brown) == ["74 S. Ct. 686"] and brown.samenvatting == "Segregation of children"
        assert "we cannot turn the clock back" in brown.tekst and brown.tekst.startswith("Opinion of the Court (Warren)\n\nMR.")
        assert doe.citatie == 'Doe v. "Roe", 123 F.3d 456 (9th Cir. 1997)' and doe.gerecht_code == "US-CA9"
        assert s.get(Gerecht, "US-CA9").boven == "US-SCOTUS"
        # Losse opinies in volgorde, de samengevoegde versie valt weg.
        assert cooper.tekst.startswith("Opinion of the Court\n\nIn Brown v.") and cooper.tekst.endswith("Concurring opinion (Frankfurter)\n\nI concur.")
        assert "C:\\pad" in cooper.tekst and "samen" not in cooper.tekst
        # Koppelen: U. S. en F. 3d zoals het hof ze schrijft, en via de parallelle vindplaats.
        assert {x.id for x in uitspraken.netwerk(s, brown).geciteerd_door} == {cooper.id, doe.id}
        assert [x.id for x in uitspraken.netwerk(s, doe).geciteerd_door] == [cooper.id]
        assert "5 U.S. 137" in [c for c, _ in uitspraken.netwerk(s, brown).verwijst_naar]

        # Nog eens: niets nieuws, en niets opnieuw opgehaald.
        verzoeken.clear()
        r = cl.importeer(s, ["ca9", "scotus"], c=c, melding=lambda m: None)
        assert (r.nieuw, r.bijgewerkt, r.overgeslagen) == (0, 0, 4) and verzoeken == []


def test_latere_vindplaats_maakt_geen_dubbele(client, map_):
    """Een zaak die eerst alleen een zaaknummer had, krijgt later zijn vindplaats in U.S. Reports."""
    zonder = TABELLEN | {"citations": _csv(("id", "volume", "reporter", "page", "type", "cluster_id"))}
    with session() as s:
        with _client([], zonder, breuk=False) as c:
            cl.importeer(s, limiet=1, c=c, melding=lambda m: None)
        u = s.scalar(select(Uitspraak).where(Uitspraak.bron_id == "CourtListener 105221"))
        assert u.citatie == "Brown v. Board of Education, No. 1 (1954)"
        (map_ / "courtlistener" / f"{VERSIE}-scotus.db").unlink()
        with _client([], breuk=False) as c:
            r = cl.importeer(s, limiet=1, c=c, melding=lambda m: None)
        assert (r.nieuw, r.bijgewerkt) == (0, 1)
        s.expire_all()
        assert s.get(Uitspraak, u.id).bron_id == "347 U.S. 483"
        assert s.scalar(select(func.count()).select_from(Uitspraak).where(Uitspraak.stelsel_code == "US")) == 1


def test_nieuwe_parallelle_vindplaats_wordt_bijgewerkt(client, map_):
    kop = ("id", "volume", "reporter", "page", "type", "cluster_id")
    with session() as s:
        for rijen, citatie in (((), "Cooper v. Aaron, No. 1 Misc. (1958)"),
                               (((1, "3", "L. Ed. 2d", "5", 1, 105746), (2, "78", "S. Ct.", "1401", 1, 105746)),
                                "Cooper v. Aaron, 78 S. Ct. 1401 (1958)")):
            with _client([], TABELLEN | {"citations": _csv(kop, *rijen)}, breuk=False) as c:
                cl.importeer(s, c=c, melding=lambda m: None)
            (map_ / "courtlistener" / f"{VERSIE}-scotus.db").unlink()
            assert s.scalar(select(Uitspraak.citatie).where(Uitspraak.bron_id == "CourtListener 105746")) == citatie


def test_leading_case_zonder_tekst_wordt_aangevuld(client, map_):
    """Een zaak uit seed/leading_cases.py staat er al met alleen metadata: geen tweede rij, en de eigen samenvatting blijft
    als de bron er geen heeft. Een andere zaak op dezelfde bladzijde is niet die leading case."""
    with session() as s:
        gerechten.zorg(s)
        for bron_id, titel in (("358 U.S. 1", "Cooper et al. v. Aaron et al."), ("347 U.S. 483", "Iets anders v. Heel Anders")):
            s.add(Uitspraak(stelsel_code="US", bron_id=bron_id, gerecht_code="US-SCOTUS", citatie=titel, titel=titel, taal="en",
                            samenvatting=LEADING_CASES[0]["samenvatting"], bron_url="https://static.case.law/x"))
        s.commit()
        ids = dict(s.execute(select(Uitspraak.bron_id, Uitspraak.id).where(Uitspraak.stelsel_code == "US")).all())
        with _client([], breuk=False) as c:
            cl.importeer(s, c=c, melding=lambda m: None)
        s.expire_all()
        cooper = s.get(Uitspraak, ids["358 U.S. 1"])
        assert cooper.tekst and cooper.samenvatting == LEADING_CASES[0]["samenvatting"] and "105746" in cooper.bron_url
        assert s.scalar(select(Uitspraak).where(Uitspraak.bron_id == "CourtListener 105746")) is None
        assert s.get(Uitspraak, ids["347 U.S. 483"]).tekst is None
        assert s.scalar(select(Uitspraak).where(Uitspraak.bron_id == "CourtListener 105221")).tekst


def test_leading_case_met_andere_schrijfwijze_wordt_op_datum_herkend(client, map_):
    """Klopt de naam niet, dan wel de dag; en de tweede zaak op die bladzijde (zelfde dag) krijgt een eigen rij, met de
    gedeelde vindplaats als parallelle."""
    with session() as s:
        gerechten.zorg(s)
        s.add(Uitspraak(stelsel_code="US", bron_id="347 U.S. 483", gerecht_code="US-SCOTUS", citatie="x", titel="Brown v. Topeka Board",
                        datum=date(1954, 5, 17), taal="en", bron_url="https://static.case.law/x"))
        s.commit()
        uid = s.scalar(select(Uitspraak.id).where(Uitspraak.bron_id == "347 U.S. 483"))
        with _client([], breuk=False) as c:
            r = cl.importeer(s, c=c, melding=lambda m: None)
            assert (r.nieuw, r.bijgewerkt) == (2, 1)
            s.expire_all()
            assert "turn the clock back" in s.get(Uitspraak, uid).tekst
            tweede = s.scalar(select(Uitspraak).where(Uitspraak.bron_id == "CourtListener 7"))
            assert tweede.tekst == "Certiorari denied." and uitspraken.parallellen(tweede) == ["347 U.S. 483"]
            r = cl.importeer(s, c=c, melding=lambda m: None)
        assert (r.nieuw, r.bijgewerkt, r.overgeslagen) == (0, 0, 3)


def test_leading_case_met_gelijke_citatie_krijgt_tekst_en_houdt_eigen_samenvatting(client, map_):
    """Zijn citatie en vindplaatsen al gelijk, dan is de zaak zonder tekst toch niet af; de syllabus vervangt de eigen
    samenvatting niet, ook niet bij opnieuw inlezen."""
    eigen = LEADING_CASES[0]["samenvatting"]
    with session() as s:
        gerechten.zorg(s)
        for bron_id, titel, jaar, parallel in (("358 U.S. 1", "Cooper v. Aaron", 1958, None),
                                               ("347 U.S. 483", "Brown v. Board of Education", 1954, '["74 S. Ct. 686"]')):
            s.add(Uitspraak(stelsel_code="US", bron_id=bron_id, gerecht_code="US-SCOTUS", citatie=f"{titel}, {bron_id} ({jaar})", titel=titel,
                            taal="en", samenvatting=eigen, parallel=parallel, bron_url="https://static.case.law/x"))
        s.commit()
        for opnieuw in (False, True):
            with _client([], breuk=False) as c:
                cl.importeer(s, c=c, opnieuw=opnieuw, melding=lambda m: None)
            s.expire_all()
            for bron_id in ("358 U.S. 1", "347 U.S. 483"):
                u = s.scalar(select(Uitspraak).where(Uitspraak.bron_id == bron_id))
                assert u.tekst and u.samenvatting == eigen


def test_afgekapt_bestand_telt_niet_als_klaar(client, map_):
    heel = bz2.compress(TABELLEN["dockets"])
    with pytest.raises(EOFError):
        list(cl.rijen([heel[:-20]]))
    kort = TABELLEN | {"citations": b"id,volume\n\"1\"\n"}
    with session() as s, _client([], kort, breuk=False) as c:
        with pytest.raises(ValueError, match="1 velden"):
            cl.importeer(s, c=c, melding=lambda m: None)
    with cl._werkbestand(map_ / "courtlistener" / f"{VERSIE}-scotus.db") as w:
        assert {x for (x,) in w.execute("SELECT stap FROM klaar")} == {"dockets", "opinion-clusters"}


def test_storing_bij_de_bron_halverwege(monkeypatch):
    """Een 503 bij het hervatten gaat voorbij; een ander bestand op dezelfde plek (412) niet."""
    monkeypatch.setattr(cl.time, "sleep", lambda s: None)
    codes = [503, 206]

    def h(req):
        if "range" not in req.headers:
            return httpx.Response(200, headers={"content-length": "6", "etag": '"abc"'}, stream=_Stroom(b"abc", True))
        code = codes.pop(0)
        return httpx.Response(code, stream=_Stroom(b"def" if code == 206 else b""))
    with httpx.Client(transport=httpx.MockTransport(h)) as c:
        assert b"".join(cl._brokken(c, "https://x/y")) == b"abcdef"
        codes[:] = [412]
        with pytest.raises(httpx.HTTPStatusError):
            list(cl._brokken(c, "https://x/y"))


def test_te_weinig_schijf_of_geheugen_stopt_vooraf(client, map_, monkeypatch, capsys):
    """Bij 55 GB aan opinies: eerst rekenen, en zonder genoeg ruimte geen enkel bestand lezen."""
    monkeypatch.setattr(cl.ruimte, "vrij_geheugen_gb", lambda: 16.0)
    monkeypatch.setattr(cl.ruimte, "vrij_gb", lambda p: 10.0)
    verzoeken = []
    with session() as s, _client(verzoeken, omvang=55 * 10**9) as c:
        with pytest.raises(cl.ruimte.Stop, match="te weinig schijf"):
            cl.importeer(s, c=c, melding=lambda m: None)
        monkeypatch.setattr(cl.ruimte, "vrij_gb", lambda p: 500.0)
        assert "500 GB vrij" in cl.controleer_ruimte(s, c, VERSIE, map_ / "x.db")
        monkeypatch.setattr(cl.ruimte, "vrij_geheugen_gb", lambda: 0.3)
        with pytest.raises(cl.ruimte.Stop, match="te weinig geheugen"):
            cl.importeer(s, c=c, melding=lambda m: None)
    assert verzoeken == [] and not (map_ / "courtlistener").exists()


def test_wat_er_al_is_telt_niet_nog_eens_mee(client, map_, monkeypatch):
    monkeypatch.setattr(cl.ruimte, "vrij_geheugen_gb", lambda: 16.0)
    monkeypatch.setattr(cl.ruimte, "vrij_gb", lambda p: 500.0)
    monkeypatch.setattr(cl, "WERK_PER_GB", 1e-6)
    monkeypatch.setattr(cl, "ZAKEN_PER_GB", 1)
    monkeypatch.setattr(cl, "DB_PER_GB", 1)
    werk = map_ / "werk.db"
    werk.write_bytes(b"x" * 100_000)
    with session() as s, _client([], omvang=4 * 10**9) as c:
        assert "werkbestand 0, database 4," in cl.controleer_ruimte(s, c, VERSIE, werk)
        s.add(Uitspraak(stelsel_code="US", bron_id="1 F.3d 1", citatie="x", bron_url="https://www.courtlistener.com/opinion/1/x/"))
        s.flush()
        assert "database 3," in cl.controleer_ruimte(s, c, VERSIE, werk)
        s.rollback()


def test_schijf_loopt_onderweg_vol(client, map_, monkeypatch):
    """Ook tijdens het opslaan: stoppen met wat er al staat, niet elke zaak als fout tellen."""
    monkeypatch.setattr(cl.ruimte, "vrij_geheugen_gb", lambda: 16.0)
    keren = []

    def controleer():
        keren.append(1)
        if len(keren) > 1:  # de eerste keer is bij het lezen van de opinies
            raise cl.ruimte.Stop("vol")
    monkeypatch.setattr(cl.ruimte, "controleer", controleer)
    with session() as s, _client([], breuk=False) as c, pytest.raises(cl.ruimte.Stop, match="vol"):
        cl.importeer(s, c=c, melding=lambda m: None)


def test_vrij_geheugen_is_het_minste_van_container_en_machine(monkeypatch, tmp_path):
    (tmp_path / "meminfo").write_text("MemTotal: 9 kB\nMemAvailable:    2000000 kB\n")
    monkeypatch.setattr(cl.ruimte, "_MEMINFO", tmp_path / "meminfo")
    monkeypatch.setattr(cl.ruimte, "_cgroup", lambda: None)
    assert cl.ruimte.vrij_geheugen_gb() == pytest.approx(2.048)
    monkeypatch.setattr(cl.ruimte, "_cgroup", lambda: (500_000_000, 2_000_000_000))
    assert cl.ruimte.vrij_geheugen_gb() == 1.5


def test_geen_wetsartikelen_uit_amerikaanse_opinies(client, map_):
    opinie = _csv(OPINIE, _opinie(1, "020lead", 105221, "<p>Under Article 4, Constitution of Missouri, and CPLR article 78. See 358 U.S. 1.</p>"))
    with session() as s, _client([], TABELLEN | {"opinions": opinie}, breuk=False) as c:
        cl.importeer(s, c=c, limiet=1, melding=lambda m: None)
        uid = s.scalar(select(Uitspraak.id).where(Uitspraak.bron_id == "347 U.S. 483"))
        assert s.execute(select(Verwijzing.soort, Verwijzing.naar_citatie).where(Verwijzing.van_id == uid)).all() == [("uitspraak", "358 U.S. 1")]


def test_onbekend_hof_en_licentie(client):
    with session() as s, pytest.raises(ValueError, match="ca12"):
        cl.importeer(s, ["ca12"])
    assert gegevensbronnen.mag_importeren(cl.BASIS + "/bulk-data/x", commercieel=True)


def test_opzijgezet_alleen_door_hetzelfde_of_een_hoger_hof(client):
    with session() as s:
        gerechten.zorg(s)
        negende = Uitspraak(stelsel_code="US", gerecht_code="US-CA9", bron_id="3 F.3d 3", citatie="x")
        assert [precedent.werking(s, negende, g) for g in ("US-CA9", "US-CA2", "US-SCOTUS")] == ["bindend", "overtuigend", "overtuigend"]
        u, door = (Uitspraak(stelsel_code="US", gerecht_code=g, bron_id=b, citatie=b) for g, b in
                   (("US-CA1", "1 F.3d 1"), ("US-CA2", "2 F.3d 2")))
        s.add_all([u, door])
        s.flush()
        s.add(Verwijzing(van_id=door.id, soort="uitspraak", naar_citatie="1 F.3d 1", behandeling="overruled"))
        s.flush()
        assert uitspraken.koppel_alle(s) == 1
        assert uitspraken.status(s, u) is None
        for hof in ("US-CA1", "US-SCOTUS"):
            door.gerecht_code = hof
            s.flush()
            assert uitspraken.status(s, u) == "overruled"


def test_overruled_in_procestaal_telt_niet():
    def b(t):
        return uitspraken.verwijzingen_van(t, "US")[0].behandeling
    for niet in ("The district court overruled the defendant's objection. See Smith, 1 F.3d 1.",
                 "His motion for a new trial was overruled. See Smith, 1 F.3d 1.", "We decline to overrule Smith, 1 F.3d 1.",
                 "The trial court overruled appellant's hearsay objection. 1 F.3d 1", "It overruled these objections. 1 F.3d 1",
                 "It overruled objections to the testimony. 1 F.3d 1", "Exceptions overruled. 1 F.3d 1",
                 "The exceptions to the master's report are overruled. 1 F.3d 1", "The plea was overruled. 1 F.3d 1",
                 "We are not inclined to overrule Smith, 1 F.3d 1.",
                 "A panel of this court cannot overrule 1 F.3d 1.", "We have no authority to overrule 1 F.3d 1.",
                 "1 F.3d 1 has never been overruled.", "The court overruled that objection. 1 F.3d 1",
                 "The court overruled his Rule 29 motion. 1 F.3d 1", "It overruled Mr. Doe's objection. 1 F.3d 1",
                 "The court overruled his Rule 29(a) motion. 1 F.3d 1", "It overruled the holding company's motion. 1 F.3d 1",
                 "It overruled that no-evidence objection. 1 F.3d 1", "A panel without power to overrule 1 F.3d 1.",
                 "A panel can't overrule 1 F.3d 1."):
        assert b(niet) != "overruled", niet
    for echt in ("Smith, 1 F.3d 1, is overruled.", "We therefore overrule Smith, 1 F.3d 1, on this point.",
                 "We do not hesitate to overrule 1 F.3d 1.", "Bowers was not correct and is overruled. 1 F.3d 1",
                 "Austin should not stand and is overruled. 1 F.3d 1", "The Roberts exception is overruled, 1 F.3d 1",
                 "1 F.3d 1 is overruled insofar as it permits such requests.",
                 "1 F.3d 1. We therefore overrule Smith. The motion is granted.",
                 "1 F.3d 1. We now overrule Jones. Defendant's objection was well taken.",
                 "1 F.3d 1. We overrule Smith's holding that a motion is required.",
                 "1 F.3d 1. We overrule Smith's rule governing objections.",
                 "1 F.3d 1. We overrule Smith. Appellants' motion is denied."):
        assert b(echt) == "overruled", echt


def test_koppel_gebruikt_de_index_op_de_citatie(client):
    from sqlalchemy import event
    vragen = []
    with session() as s:
        u = Uitspraak(stelsel_code="US", bron_id="8 F.3d 8", citatie="x", parallel='["9 S. Ct. 9"]')
        s.add(u)
        s.flush()
        motor = s.get_bind()
        event.listen(motor, "before_cursor_execute", hoor := lambda *a: vragen.append((a[2], a[3])))
        try:
            uitspraken.koppel(s, u)
        finally:
            event.remove(motor, "before_cursor_execute", hoor)
        vraag, waarden = next(v for v in vragen if v[0].startswith("UPDATE verwijzing"))
        plan = " ".join(r[3] for r in s.connection().exec_driver_sql("EXPLAIN QUERY PLAN " + vraag, waarden))
        assert "ix_verwijzing_naar_citatie" in plan, plan
        s.rollback()


def test_koppelen_van_andere_stelsels_raakt_de_vs_niet(client, map_):
    """Een Britse uitspraak die Brown via S. Ct. aanhaalt, en andersom een nieuwe uitspraak voor een losse verwijzing."""
    with session() as s, _client([], breuk=False) as c:
        cl.importeer(s, c=c, melding=lambda m: None)
        brown = s.scalar(select(Uitspraak).where(Uitspraak.bron_id == "347 U.S. 483"))
        uk = Uitspraak(stelsel_code="EN", bron_id="[2099] UKSC 1", citatie="X v Y [2099] UKSC 1")
        s.add(uk)
        s.flush()
        uitspraken.bewaar_verwijzingen(s, uk, uitspraken.verwijzingen_van("See 74 S.Ct. 686, 358 U. S. 1 and 9 F. 3d 9.", "EN"))
        s.flush()
        naar = dict(s.execute(select(Verwijzing.naar_citatie, Verwijzing.naar_uitspraak_id).where(Verwijzing.van_id == uk.id)).all())
        assert naar["74 S. Ct. 686"] == brown.id and naar["358 U.S. 1"] and naar["9 F.3d 9"] is None
        nieuw = Uitspraak(stelsel_code="US", bron_id="9 F.3d 9", citatie="Z")
        s.add(nieuw)
        s.flush()
        assert uitspraken.koppel(s, nieuw) == 1
        s.rollback()

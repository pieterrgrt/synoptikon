"""Register van bronnen en licenties (services/gegevensbronnen.py)."""
from synoptikon.services import gegevensbronnen as gb


def test_elke_bron_heeft_een_geldige_stand():
    domeinen = [b.domein for b in gb.BRONNEN]
    assert len(domeinen) == len(set(domeinen))
    for b in gb.BRONNEN:
        assert b.hergebruik in gb.HERGEBRUIK and b.licentie and b.soort in ("wetgeving", "rechtspraak", "catalogus", "register")
        if b.geverifieerd:
            assert b.hergebruik != "onbekend"


def test_bron_bij_url_en_mag_importeren():
    assert gb.van("https://eur-lex.europa.eu/legal-content/DE/TXT/?uri=CELEX:32016R0679").stelsel == "EU"
    assert gb.van("https://legislation.gov.uk/ukpga/1979/54").domein == "www.legislation.gov.uk"
    assert gb.van("https://example.org/x") is None
    assert gb.mag_importeren("https://www.legislation.gov.uk/x", commercieel=True)
    assert gb.mag_importeren("https://www.lawspot.gr/x") and not gb.mag_importeren("https://www.lawspot.gr/x", commercieel=True)
    assert not gb.mag_importeren("https://caselaw.nationalarchives.gov.uk/x")
    assert not gb.mag_importeren("https://example.org/x")


def test_licentiepagina_uit_het_register(anoniem):
    anoniem.post("/taal", data={"taal": "de", "terug": "/"})
    html = anoniem.get("/licenties").text
    assert "Lawspot" in html and "nur eigenes Studium" in html and "Open Government Licence v3.0" in html
    anoniem.post("/taal", data={"taal": "nl", "terug": "/"})


def test_gevraagde_bronvermelding_staat_op_de_licentiepagina(anoniem):
    html = anoniem.get("/licenties").text
    assert "Källa: Sveriges riksdag" in html and "出典：e-Gov法令検索" in html


def test_legi_stroom_onthoudt_geen_leden(tmp_path, monkeypatch):
    """Streamend uitpakken mag tar.members niet laten groeien (OOM bij de volledige LEGI-dump)."""
    import io
    import tarfile

    from synoptikon.importers import legi_dump

    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        for i in range(12000):
            info = tarfile.TarInfo(f"legi/global/x/{i}.txt")
            info.size = 1
            t.addfile(info, io.BytesIO(b"x"))
    data = buf.getvalue()

    class Antwoord:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def raise_for_status(self): pass
        def iter_bytes(self, n): return (data[i:i + n] for i in range(0, len(data), n))

    class Client:
        def stream(self, *a, **k): return Antwoord()

    gezien = []
    echt_open = tarfile.open

    def open_en_kijk(*a, **k):
        tar = echt_open(*a, **k)
        gezien.append(tar)
        return tar

    monkeypatch.setattr(legi_dump.tarfile, "open", open_en_kijk)
    monkeypatch.setattr(legi_dump.ruimte, "controleer_schijf", lambda: None)
    legi_dump._pak_uit(Client(), "x", tmp_path, lambda pad: False, print)
    assert len(gezien[0].members) < 5000

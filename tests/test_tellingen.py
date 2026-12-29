"""De telling per stelsel: dezelfde cijfers als de losse rijen, zonder de titel van elke wet te bewaren (#507)."""
import pytest

from synoptikon import db as database, verborgen
from synoptikon.models import Wettekst, WettekstArtikel
from synoptikon.services import bibliotheek, stelselkeuze, tellingen


@pytest.fixture
def wetten():
    """Meer Maltese wetten dan er bewaard worden, met twee versies van één wet, een lege wet en een EU-taalversie."""
    rijen = [(f"tel-mt-{i:02}", "MT", i) for i in range(1, tellingen.BEWAARD + 4)]
    rijen += [("tel-mt-01", "MT", 30), ("tel-mt-leeg", "MT", 0), ("tel-eu", "EU", 3), ("tel-eu.nl", "EU", 3)]

    def leeg():
        for c in (tellingen._cache, tellingen._zicht, bibliotheek._cache):
            c.clear()

    with database.session() as s:
        voor = {c: tellingen._tel(s, c) for c in ("MT", "EU")}
        ids = []
        for i, (wet_id, code, aantal) in enumerate(rijen):
            w = Wettekst(stelsel_code=code, wet_id=wet_id, titel=f"{wet_id} v{i}", versie=f"2026-01-{i + 1:02}", kern=False)
            s.add(w)
            s.flush()
            ids.append(w.id)
            s.add_all(WettekstArtikel(wettekst_id=w.id, nummer=str(n + 1), tekst="x", volgorde=n) for n in range(aantal))
    leeg()
    yield voor, ids
    with database.session() as s:
        for i in ids:
            s.delete(s.get(Wettekst, i))
    leeg()


def test_telling_per_stelsel(wetten):
    voor, ids = wetten
    n = tellingen.BEWAARD + 3
    with database.session() as s:
        na = tellingen.per_stelsel(s)
        aantallen = stelselkeuze.aantallen(s)
    mt, eu = na["MT"], na["EU"]

    def erbij(code, veld):
        return getattr(na[code], veld) - (getattr(voor[code], veld) if voor[code] else 0)

    assert (erbij("MT", "wetten_alle"), erbij("MT", "wetten")) == (n + 1, n), "een lege wet telt alleen in wetten_alle"
    assert erbij("MT", "artikelen") == erbij("MT", "artikelen_alle") == n * (n + 1) // 2 + 30
    assert (erbij("EU", "wetten"), erbij("EU", "artikelen"), erbij("EU", "artikelen_alle")) == (1, 3, 6)
    assert aantallen["EU"] == (eu.wetten_alle, eu.artikelen_alle)
    # Twee versies zijn samen één wet, met de titel van de oudste.
    eigen = next(w for w in mt.grootste if w.wet_id == "tel-mt-01")
    assert (eigen.artikelen, eigen.titel, eigen.wettekst_id) == (31, "tel-mt-01 v0", ids[0])


def test_alleen_de_grootste_wetten_worden_bewaard(wetten):
    with database.session() as s:
        telling = tellingen.per_stelsel(s)
        land = next(l for l in bibliotheek.overzicht(s).landen if l.code == "MT")
    maten = [w.artikelen for w in telling["MT"].grootste]
    assert len(maten) == tellingen.BEWAARD and maten == sorted(maten, reverse=True)
    assert all(len(t.grootste) <= tellingen.BEWAARD for t in telling.values())
    assert (land.wetten, land.artikelen) == (telling["MT"].wetten, telling["MT"].artikelen), "het land telt alle wetten"


def test_beide_varianten_delen_een_scan(wetten, monkeypatch):
    scans = []
    echt = tellingen._scan
    monkeypatch.setattr(tellingen, "_scan", lambda db: scans.append(verborgen.nu()) or echt(db))
    with database.session() as s:
        with verborgen.als(("MT",)):
            lezer = tellingen.per_stelsel(s)
            assert "MT" not in lezer and tellingen.per_stelsel(s) is lezer
        assert "MT" in tellingen.per_stelsel(s)
    assert scans == [()], "de scan ziet altijd alles, ook als een lezer hem start"

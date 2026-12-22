"""UZ: lex.uz (Konstitutsiya, fixture zonder netwerk); KG en MN gepland, TJ, NP en KH geen_bron (#226)."""
from pathlib import Path

from sqlalchemy import delete, select

from synoptikon import db as database
from synoptikon.importers import bronnen_wereld, lex_uz, register, store
from synoptikon.models import Profiel, Stelsel, Wettekst
from synoptikon.services import dekking, gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def _parse():
    return lex_uz.parse((FIX / "uz_konstitutsiya_kort.html").read_bytes(), "6445145")


def test_konstitutsiya_artikelen_en_koppen():
    g = _parse()
    assert (g.ruw_extensie, g.versie, g.bron_url) == ("html", "2023-04-30", "https://lex.uz/docs/6445145")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "7", "154", "155"]
    per = {a.nummer: a for a in g.artikelen}
    assert per["1"].pad == "БИРИНЧИ БЎЛИМ. АСОСИЙ ПРИНЦИПЛАР › I боб. Давлат суверенитети"
    assert per["1"].tekst.split("\n\n")[1].startswith("Давлатнинг «Ўзбекистон Республикаси»")
    assert per["7"].pad.endswith("II боб. Халқ ҳокимиятчилиги") and len(per["7"].tekst.split("\n\n")) == 3
    assert per["154"].pad == "ОЛТИНЧИ БЎЛИМ. КОНСТИТУЦИЯНИ ЎЗГАРТИРИШ ТАРТИБИ"
    # De preambule staat vóór het eerste artikel en valt weg.
    assert not any("Биз, Ўзбекистоннинг ягона халқи" in a.tekst for a in g.artikelen)


def test_lokale_import_van_fixture():
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "UZ"))
        s.commit()
    with database.session() as s:
        w = store.sla_op(s, "UZ", _parse(), wet="KUZ")
        assert (w.stelsel_code, w.wet, w.aantal, len(w.artikelen)) == ("UZ", "KUZ", 5, 5)
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "UZ"))
        s.commit()


def test_register_bron_inventaris_en_dekking_uz():
    uz = [w for w in register.WETTEN if w.stelsel == "UZ"]
    assert len(uz) == 1 and (uz[0].wet, uz[0].importer, uz[0].id) == ("KUZ", "lex_uz", "6445145") and uz[0].systematiek
    bron = gegevensbronnen.van("https://lex.uz/docs/6445145")
    assert bron is not None and bron.stelsel == "UZ" and bron.hergebruik == "onbekend"
    inv = bronnen_wereld.per_code()["UZ"]
    assert bronnen_wereld.status(inv) == "importer" and "155" in inv.reden and "22-12-2026" in inv.reden
    assert dekking._selectie("UZ").methode == "selectie" and len(dekking._selectie("UZ").officieel) == 1


def test_uz_staat_in_stelsels_en_in_geen_profiel():
    with database.session() as s:
        assert s.get(Stelsel, "UZ") is not None
        for p in s.scalars(select(Profiel)):
            assert "UZ" not in (p.stelsels or "").split(",")


def test_oezbeekse_verwijzing():
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("art. 154 KUZ")] == [("UZ", "154", "KUZ")]


def test_inventaris_gepland_en_geen_bron():
    per = bronnen_wereld.per_code()
    for c, woord in (("KG", "JavaScript"), ("MN", "/mn/law/")):
        assert bronnen_wereld.status(per[c]) == "gepland" and woord in per[c].reden and "22-12-2026" in per[c].reden
    for c, woord in (("TJ", "404"), ("NP", "time-out"), ("KH", "time-out")):
        inv = per[c]
        assert bronnen_wereld.status(inv) == "geen_bron" and inv.bron and woord in inv.reden and "22-12-2026" in inv.reden
        m = dekking._geen_bron(c)
        assert (m.methode, m.officieel) == ("geen_bron", set()) and woord in m.reden

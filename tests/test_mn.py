"""MN: legalinfo.mn (Grondwet en Burgerlijk Wetboek, fixtures zonder netwerk); KG zonder bron (#257, #62)."""
from pathlib import Path

from sqlalchemy import delete, select

from synoptikon import db as database
from synoptikon.importers import bronnen_wereld, legalinfo_mn, register, store
from synoptikon.models import Profiel, Stelsel, Wettekst
from synoptikon.services import dekking, gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def _uh():
    return legalinfo_mn.parse((FIX / "mn_uh_kort.html").read_bytes(), "367")


def _ih():
    return legalinfo_mn.parse((FIX / "mn_ih_kort.html").read_bytes(), "299")


def test_grondwet_rangtelwoorden_en_ingevoegd_artikel():
    g = _uh()
    assert (g.ruw_extensie, g.versie, g.bron_url) == ("html", "1992-01-13", "https://legalinfo.mn/mn/detail/367")
    nummers = [a.nummer for a in g.artikelen]
    assert nummers == [str(n) for n in range(1, 20)] + ["19-1", "20"]
    per = {a.nummer: a for a in g.artikelen}
    assert per["1"].pad == "НЭГДҮГЭЭР БҮЛЭГ. МОНГОЛ УЛСЫН БҮРЭН ЭРХТ БАЙДАЛ"
    assert per["1"].tekst.startswith("1.Монгол Улс бол тусгаар тогтносон") and len(per["2"].tekst.split("\n\n")) == 2
    # De preambule staat vóór het eerste artikel en valt weg.
    assert not any("Монголын ард түмэн бид" in a.tekst for a in g.artikelen)


def test_burgerlijk_wetboek_delen_en_ingevoegd_artikel():
    g = _ih()
    assert g.versie == "2002-01-10"
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3", "42", "42-1", "43", "44", "551", "552"]
    per = {a.nummer: a for a in g.artikelen}
    assert per["1"].pad == ("I ХЭСЭГ. ЕРӨНХИЙ ҮНДЭСЛЭЛ › I ДЭД ХЭСЭГ. ИРГЭНИЙ ЭРХ ЗҮЙН ХАРИЛЦАА, ХУУЛЬ ТОГТООМЖ"
                            " › НЭГДҮГЭЭР БҮЛЭГ. Нийтлэг үндэслэл")
    assert per["1"].tekst.split("\n\n")[0].startswith("1.1.Энэ хуулийн зорилт")
    assert "42-1" in per and per["42"].tekst != per["42-1"].tekst


def test_lokale_import_van_fixture():
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "MN"))
        s.commit()
    with database.session() as s:
        w = store.sla_op(s, "MN", _ih(), wet="IH")
        assert (w.stelsel_code, w.wet, w.aantal, len(w.artikelen)) == ("MN", "IH", 9, 9)
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "MN"))
        s.commit()


def test_register_bron_inventaris_en_dekking_mn():
    mn = {w.wet: w for w in register.WETTEN if w.stelsel == "MN"}
    assert {k: (v.importer, v.id) for k, v in mn.items()} == {"UH": ("legalinfo_mn", "367"), "IH": ("legalinfo_mn", "299")}
    bron = gegevensbronnen.van("https://legalinfo.mn/mn/detail/299")
    assert bron is not None and bron.stelsel == "MN" and bron.hergebruik == "onbekend"
    inv = bronnen_wereld.per_code()["MN"]
    assert bronnen_wereld.status(inv) == "importer" and "552" in inv.reden and "23-12-2026" in inv.reden
    assert dekking._selectie("MN").methode == "selectie" and len(dekking._selectie("MN").officieel) == 2


def test_kirgizie_geen_bron_met_reden():
    kg = bronnen_wereld.per_code()["KG"]
    assert bronnen_wereld.status(kg) == "geen_bron" and "403" in kg.reden and "23-12-2026" in kg.reden
    assert not [w for w in register.WETTEN if w.stelsel == "KG"]


def test_mn_staat_in_stelsels_en_in_geen_profiel():
    with database.session() as s:
        assert s.get(Stelsel, "MN") is not None
        for p in s.scalars(select(Profiel)):
            assert "MN" not in (p.stelsels or "").split(",")


def test_mongoolse_verwijzing():
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("art. 42-1 IH")] == [("MN", "42-1", "IH")]
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("art. 19 UH")] == [("MN", "19", "UH")]

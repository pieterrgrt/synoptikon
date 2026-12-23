"""AM: ARLIS (fixture zonder netwerk); BH en IR zonder bron (#310)."""
from pathlib import Path

from sqlalchemy import delete, select

from synoptikon import db as database
from synoptikon.importers import arlis, bronnen_wereld, register, store
from synoptikon.models import Profiel, Stelsel, Wettekst
from synoptikon.services import dekking, gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def _parse():
    return arlis.parse((FIX / "am_burgerlijk_wetboek_kort.html").read_bytes(), "74658")


def test_burgerlijk_wetboek_artikelen_opschriften_en_koppen():
    g = _parse()
    assert g.bron_url == "https://www.arlis.am/hy/acts/74658" and g.ruw_extensie == "html"
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3"]
    een, twee, _ = g.artikelen
    assert twee.opschrift == "Ձեռնարկատիրական գործունեություն"
    assert twee.tekst.startswith("Ձեռնարկատիրական է համարվում")
    assert een.pad.startswith("ԱՌԱՋԻՆ ԲԱԺԻՆ") and "Գ Լ ՈՒ Խ 1" in een.pad.replace("\xa0", " ")
    assert een.tekst.startswith("1. ")


def test_grondwet_binnen_de_wijzigingswet():
    """Art. 1 en 2 van de wijzigingswet horen niet bij de Grondwet; het slothaakje valt weg."""
    def p(t):
        return f"<p>{t}</p>"

    pagina = "".join(p(t) for t in ("Հոդված 1. Փոփոխել:", "Հոդված 1. Ա:", "Հոդված 2. Բ:", "Հոդված 3. Գ:»:", "Հոդված 2. Ուժի մեջ:"))
    # art. 2 van de Grondwet zelf telt; pas een tweede art. 2 ná meer dan twee artikelen sluit af
    g = arlis.parse(pagina.encode(), arlis.GRONDWET)
    assert [(a.nummer, a.tekst) for a in g.artikelen] == [("1", "Ա:"), ("2", "Բ:"), ("3", "Գ:")]


def test_register_bron_stelsel_en_citeren_am():
    am = [w for w in register.WETTEN if w.stelsel == "AM"]
    assert [(w.wet, w.importer, w.id) for w in am] == [("ՔՕ", "arlis", "74658"), ("ՍՀՄ", "arlis", "102510")]
    bron = gegevensbronnen.van("https://www.arlis.am/hy/acts/74658")
    assert bron is not None and bron.stelsel == "AM" and bron.hergebruik == "onbekend"
    assert bronnen_wereld.status(bronnen_wereld.per_code()["AM"]) == "importer"
    assert len(dekking._selectie("AM").officieel) == 2
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("art. 3 ՔՕ")] == [("AM", "3", "ՔՕ")]
    with database.session() as s:
        assert s.get(Stelsel, "AM") is not None
        assert all("AM" not in (p.stelsels or "").split(",") for p in s.scalars(select(Profiel)))
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "AM"))
        w = store.sla_op(s, "AM", _parse(), wet="ՔՕ")
        assert w.aantal == 3
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "AM"))
        s.commit()


def test_bahrein_en_iran_zonder_bron():
    per = bronnen_wereld.per_code()
    for c in ("BH", "IR"):
        assert bronnen_wereld.status(per[c]) == "geen_bron" and "23-12-2026" in per[c].reden


def test_superscript_wordt_een_onderverdeling():
    pagina = ("<table><tr><td><STRONG>Հոդված 204<FONT size=1><SUP><EM>1</EM></SUP></FONT>.</STRONG></td><td>Վերնագիր</td></tr></table>"
              "<p>3<sup>1</sup>. Տեքստ:</p>")
    [a] = arlis.parse(pagina.encode(), "x").artikelen
    assert (a.nummer, a.tekst) == ("204.1", "3.1. Տեքստ:")


def test_punt_voor_het_superscript():
    [a] = arlis.parse("<p>Հոդված 267.<sup>1</sup> Տեքստ:</p>".encode(), "x").artikelen
    assert a.nummer == "267.1"

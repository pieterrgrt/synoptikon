"""XK (gzk.rks-gov.net) en VA (vaticanstate.va): importers met fixture zonder netwerk; AD staat op geen_bron (#308)."""
from pathlib import Path

from sqlalchemy import delete, select

from synoptikon import db as database
from synoptikon.importers import bronnen_wereld, gzk_xk, register, store, vaticanstate
from synoptikon.models import Profiel, Stelsel, Wettekst
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def test_xk_wet_op_de_verbintenissen():
    g = gzk_xk.parse((FIX / "xk_detyrimet_kort.html").read_bytes(), "2828")
    assert (g.ruw_extensie, g.versie, g.titel) == ("html", "2012-06-19", "LIGJI NR. 04/L-077 PËR MARRËDHËNIET E DETYRIMEVE")
    assert g.bron_url == "https://gzk.rks-gov.net/ActDocumentDetail.aspx?ActID=2828"
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3"]
    per = {a.nummer: a for a in g.artikelen}
    assert per["1"].opschrift == "Fushë veprimtaria e ligjit"
    assert per["1"].pad == "LIBRI 1 – DISPOZITA TË PËRGJITHSHME › PJESA I – PARIMET THEMELORE"
    # Een alinea over twee regels wordt één alinea; het paginanummer " 2" valt weg.
    assert per["1"].tekst.split("\n\n") == [
        "1. Ky ligj përmban parimet themelore dhe rregullat e përgjithshme për të gjitha marrëdhëniet e detyrimeve.",
        "2. Dispozitat e këtij ligji zbatohen ndaj marrëdhënieve të detyrimeve të rregulluara me akte të tjera."]
    assert per["3"].pad.endswith("PJESA II – KRIJIMI I DETYRIMEVE")
    # De ondertekening achter het laatste artikel hoort niet bij de tekst.
    assert per["3"].tekst == "Ky ligj hyn në fuqi."


def test_xk_grondwet_kop_over_twee_regels_en_inhoudsopgave():
    g = gzk_xk.parse((FIX / "xk_kushtetuta_kort.html").read_bytes(), "3702")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3"]  # hoofdletter-inhoudsopgave telt niet mee
    per = {a.nummer: a for a in g.artikelen}
    assert per["2"].opschrift == "Zbatimi i drejtpërdrejtë i Marrëveshjeve dhe Instrumenteve Ndërkombëtare"
    assert per["1"].pad == "Kapitulli I – Dispozitat Themelore" and per["3"].pad == "Kapitulli II – Të Drejtat dhe Liritë Themelore"


def test_va_legge_fondamentale():
    g = vaticanstate.parse((FIX / "va_legge_fondamentale.pdf").read_bytes(), "315")
    assert (g.ruw_extensie, g.versie) == ("pdf", "2026-07-31")
    assert [a.nummer for a in g.artikelen] == [str(i) for i in range(1, 26)]
    per = {a.nummer: a for a in g.artikelen}
    assert per["1"].pad == "Titolo I – Disposizioni Generali" and per["1"].tekst.startswith("Il Sommo Pontefice, Sovrano")
    assert len(per["2"].tekst.split("\n\n")) == 3 and per["2"].tekst.startswith("1. Lo Stato")
    assert per["25"].pad.startswith("Titolo V") and "Comando che" not in per["25"].tekst and "LEONE" not in per["25"].tekst


def test_lokale_import_van_fixtures():
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code.in_(["XK", "VA"])))
        s.commit()
    with database.session() as s:
        w = store.sla_op(s, "XK", gzk_xk.parse((FIX / "xk_detyrimet_kort.html").read_bytes(), "2828"))
        assert (w.stelsel_code, w.aantal) == ("XK", 3)
        v = store.sla_op(s, "VA", vaticanstate.parse((FIX / "va_legge_fondamentale.pdf").read_bytes(), "315"))
        assert (v.stelsel_code, v.aantal) == ("VA", 25)
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code.in_(["XK", "VA"])))
        s.commit()


def test_register_bron_en_inventaris():
    xk = [w for w in register.WETTEN if w.stelsel == "XK"]
    assert [(w.wet, w.id) for w in xk][:2] == [("LMD", "2828"), ("KRK", "3702")]
    assert len(xk) == 10 and {w.importer for w in xk} == {"gzk_xk"}
    va = [w for w in register.WETTEN if w.stelsel == "VA"]
    assert [(w.wet, w.id, w.importer) for w in va] == [("LF", "315", "vaticanstate")]
    assert gegevensbronnen.van("https://gzk.rks-gov.net/ActDocumentDetail.aspx?ActID=2828").stelsel == "XK"
    assert gegevensbronnen.van(vaticanstate.BASIS.format(pagina="leggi-fondamentali-dello-stato", id="315")).stelsel == "VA"
    per = bronnen_wereld.per_code()
    for c in ("XK", "VA"):
        assert bronnen_wereld.status(per[c]) == "importer" and "23-12-2026" in per[c].reden, c
    assert bronnen_wereld.status(per["AD"]) == "geen_bron" and "23-12-2026" in per["AD"].reden


def test_stelsels_en_geen_profiel():
    with database.session() as s:
        for c in ("XK", "VA"):
            assert s.get(Stelsel, c) is not None
        for p in s.scalars(select(Profiel)):
            assert not {"XK", "VA"} & set((p.stelsels or "").split(","))


def test_verwijzingen():
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("neni 1054 LMD")] == [("XK", "1054", "LMD")]
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("art. 3 LF")] == [("VA", "3", "LF")]


def test_xk_kopjes_in_kapitalen_horen_niet_bij_het_artikel():
    regels = ["Neni 33", "Objekti", "Kontrata është nule.", "", "II. OBJEKTI", "Neni 34", "Objekti", "Objekti është i mundshëm.",
              "", "NËNKREU 3", "", "PËRGJEGJËSIA PËR TJETRIN", "", "1. KAPARI", "Neni 35", "Kapari", "1. Kapari jepet. NENKREU 4"]
    html = f'<span id="MainContent_txtDocument">{"<br />".join(regels)}</span>'
    g = gzk_xk.parse(html.encode(), "2828")
    per = {a.nummer: a for a in g.artikelen}
    assert per["33"].tekst == "Kontrata është nule."
    assert per["34"].tekst == "Objekti është i mundshëm." and per["34"].pad == "II. OBJEKTI"
    assert per["35"].pad == "NËNKREU 3 PËRGJEGJËSIA PËR TJETRIN › 1. KAPARI"
    assert per["35"].tekst == "1. Kapari jepet."


def _xk(regels: list[str]):
    return gzk_xk.parse(f'<span id="MainContent_txtDocument">{"<br>".join(regels)}</span>'.encode(), "1").artikelen


def test_xk_opschrift_boven_het_artikel():
    a = _xk(["K R E U I PARË", "DISPOZITA", "Objekti i Ligjit", "Neni 1", "1.1. Teksti i parë.", "1.2. Teksti i dytë.",
             "Zotësia për të", "trashëguar", "Neni 2", "2.1. Teksti."])
    assert [(x.nummer, x.opschrift) for x in a] == [("1", "Objekti i Ligjit"), ("2", "Zotësia për të trashëguar")]
    assert a[0].tekst == "1.1. Teksti i parë.\n\n1.2. Teksti i dytë." and a[0].pad == "KREU I PARË – DISPOZITA"


def test_xk_kopregels_tussenkop_en_nummer_met_l():
    a = _xk(["PJESA E PARË", "DISPOZITAT", "Neni l", "Qëllimi", "Teksti i parë.", "GAZETA ZYRTARE E REPUBLIKËS SË KOSOVËS / Nr. 9", "12",
             "DËNIMET KRYESORE", "Neni 2.", "Dënimi", "Teksti i dytë."])
    assert [(x.nummer, x.opschrift, x.tekst) for x in a] == [("1", "Qëllimi", "Teksti i parë."), ("2", "Dënimi", "Teksti i dytë.")]
    assert a[1].pad == "PJESA E PARË – DISPOZITAT › DËNIMET KRYESORE"

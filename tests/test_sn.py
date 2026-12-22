"""SN: Primature du Sénégal (grondwet, fixture zonder netwerk); CI, CM, DZ, TN en OHADA als geen_bron (#225)."""
from pathlib import Path

from sqlalchemy import delete, select

from synoptikon import db as database
from synoptikon.importers import bronnen_wereld, primature_sn, register, store
from synoptikon.models import Profiel, Stelsel, Wettekst
from synoptikon.seed.regios import regio
from synoptikon.services import dekking, gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def test_grondwet_artikelen_koppen_en_leden():
    g = primature_sn.parse((FIX / "sn_constitution_kort.html").read_bytes(), "loi-ndeg-2001-03-du-22-janvier-2001-portant-constitution-modifiee")
    assert (g.ruw_extensie, g.versie) == ("html", "2001-01-22")
    assert g.bron_url.endswith("/publications/lois-et-reglements/loi-ndeg-2001-03-du-22-janvier-2001-portant-constitution-modifiee")
    assert [a.nummer for a in g.artikelen] == ["1", "7", "17", "25", "25-1", "25-2", "49", "53", "66-1", "67", "87-1"]
    per = {a.nummer: a for a in g.artikelen}
    assert per["1"].pad == "TITRE PREMIER · DE L’ETAT ET DE LA SOUVERAINETE"
    assert "La langue officielle de la République du Sénégal est le Français." in per["1"].tekst
    assert per["7"].pad == "TITRE II · DES DROITS ET LIBERTES FONDAMENTAUX ET DES DEVOIRS DES CITOYENS"
    assert per["17"].pad.endswith(" › MARIAGE ET FAMILLE")
    assert per["25"].pad.endswith(" › TRAVAIL")
    assert per["25-1"].pad.endswith(" › TRAVAIL") and per["25-2"].pad.endswith(" › TRAVAIL")
    # Een vetgedrukte zin midden in een artikel blijft tekst; alleen koppen in kapitalen zijn koppen.
    assert "Sur proposition du Premier Ministre" in per["49"].tekst.split("\n\n")[1]
    assert per["53"].pad == "TITRE IV · DU GOUVERNEMENT"
    assert per["66-1"].pad == "TITRE VI BIS · DU HAUT CONSEIL DES COLLECTIVITES TERRITORIALES"
    assert per["67"].tekst.split("\n\n") == [
        "La loi fixe les règles concernant :",
        "les droits civiques et les garanties fondamentales accordées aux citoyens,",
        "le statut de l’opposition,",
    ]
    assert per["87-1"].pad == "TITRE VII-1 · DU CONSEIL ECONOMIQUE, SOCIAL ET ENVIRONNEMENTAL"
    assert "Article 5 de la loi constitutionnelle" not in per["87-1"].tekst
    assert "TITRE XIII" not in g.artikelen[-1].tekst and "104" not in per


def test_lokale_import_van_fixture():
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "SN"))
        s.commit()
    g = primature_sn.parse((FIX / "sn_constitution_kort.html").read_bytes(), "loi-ndeg-2001-03-du-22-janvier-2001-portant-constitution-modifiee")
    with database.session() as s:
        w = store.sla_op(s, "SN", g, wet="CSN")
        assert (w.stelsel_code, w.wet, w.aantal, len(w.artikelen)) == ("SN", "CSN", 11, 11)
        assert w.artikelen[0].nummer == "1" and w.artikelen[0].pad.startswith("TITRE PREMIER ·")
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "SN"))
        s.commit()


def test_register_bron_inventaris_en_dekking_sn():
    sn = [w for w in register.WETTEN if w.stelsel == "SN"]
    assert len(sn) == 1
    assert (sn[0].wet, sn[0].importer, sn[0].id) == (
        "CSN", "primature_sn", "loi-ndeg-2001-03-du-22-janvier-2001-portant-constitution-modifiee")
    assert sn[0].systematiek
    bron = gegevensbronnen.van("https://primature.sn/publications/lois-et-reglements/loi-ndeg-2001-03-du-22-janvier-2001-portant-constitution-modifiee")
    assert bron is not None and bron.stelsel == "SN" and bron.hergebruik == "onbekend"
    inv = bronnen_wereld.per_code()["SN"]
    assert bronnen_wereld.status(inv) == "importer" and "108" in inv.reden and "22-12-2026" in inv.reden
    assert dekking._selectie("SN").methode == "selectie" and len(dekking._selectie("SN").officieel) == 1


def test_sn_staat_in_stelsels_en_in_geen_profiel():
    with database.session() as s:
        assert s.get(Stelsel, "SN") is not None
        for p in s.scalars(select(Profiel)):
            assert "SN" not in (p.stelsels or "").split(",")


def test_senegalese_verwijzingen():
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("art. 1 CSN")] == [("SN", "1", "CSN")]
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("art. 25-1 CSN")] == [("SN", "25-1", "CSN")]


def test_inventaris_geen_bron_en_ohada():
    per = bronnen_wereld.per_code()
    for c, woord in (("CI", "TLS-certificaat"), ("CM", "tekstlaag"), ("DZ", "40 s"), ("TN", "503"), ("OHADA", "scans")):
        inv = per[c]
        assert bronnen_wereld.status(inv) == "geen_bron" and inv.bron
        assert woord in inv.reden and "22-12-2026" in inv.reden
    assert per["OHADA"].soort == "supranationaal" and regio("OHADA") == "supranationaal"
    with database.session() as s:
        st = s.get(Stelsel, "OHADA")
        assert st is not None and (st.familie, st.soort) == ("supranationaal", "supranationaal")
        for p in s.scalars(select(Profiel)):
            assert "OHADA" not in (p.stelsels or "").split(",")
    for url in ("https://www.ohada.org/droit-des-societes-commerciales-et-du-gie/", "https://biblio.ohada.org/pmb/opac_css/index.php?lvl=notice_display&id=2765"):
        bron = gegevensbronnen.van(url)
        assert bron is not None and bron.stelsel == "OHADA" and bron.hergebruik == "onbekend"


def test_dekking_geen_bron_met_reden():
    for c, woord in (("CI", "TLS-certificaat"), ("CM", "tekstlaag"), ("DZ", "40 s"), ("TN", "503")):
        m = dekking._geen_bron(c)
        assert (m.methode, m.officieel) == ("geen_bron", set()) and woord in m.reden
    with database.session() as s:
        r = dekking.meet(s, "OHADA")
        assert (r.methode, r.procent) == ("geen_bron", None) and "scans" in r.reden
        r = dekking.meet(s, "SN")
        assert (r.methode, r.totaal, r.aanwezig) == ("selectie", 1, 0)
        s.rollback()

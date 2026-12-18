"""LV: Letse kernwetten van likumi.lv (fixtures, geen netwerk)."""
from pathlib import Path

from sqlalchemy import delete

from synoptikon import db as database
from synoptikon.importers import likumi, register, store
from synoptikon.models import Wettekst

FIX = Path(__file__).parent / "fixtures"


def test_parse_pateretaju_likums_artikelen_opschriften_en_koppen():
    g = likumi.parse((FIX / "lv_pateretaju_kort.html").read_bytes(), "23309-pateretaju-tiesibu-aizsardzibas-likums")
    assert g.titel == "Patērētāju tiesību aizsardzības likums"
    assert g.versie == "2022-05-01"
    assert g.ruw_extensie == "html" and g.stijl == "Art"
    assert g.bron_url == "https://likumi.lv/ta/id/23309-pateretaju-tiesibu-aizsardzibas-likums"
    assert [a.nummer for a in g.artikelen] == ["1", "2.1", "3"]
    per = {a.nummer: a for a in g.artikelen}
    a1 = per["1"]
    assert a1.opschrift == "Likumā lietotie termini"
    assert a1.pad == "I nodaļa Vispārīgie noteikumi"
    assert a1.tekst.startswith("Likumā ir lietoti šādi termini:")
    assert "1) pakalpojums" in a1.tekst
    assert "Ar grozījumiem" not in a1.tekst and "Piezīme" not in a1.tekst and "Saeimas" not in a1.tekst
    a21 = per["2.1"]
    assert a21.opschrift == "Likuma piemērošanas joma"
    assert a21.tekst.startswith("(1) Šā likuma noteikumus piemēro")
    assert len(a21.tekst.split("\n\n")) == 2
    assert per["3"].opschrift == "Atšķirīgas attieksmes aizliegums"


def test_parse_satversme_zonder_opschrift_en_met_nodala():
    g = likumi.parse((FIX / "lv_satversme_kort.html").read_text(encoding="utf-8"), "57980-latvijas-republikas-satversme")
    assert g.versie == "2019-01-01"
    assert [a.nummer for a in g.artikelen] == ["1", "2", "5"]
    a1, a2, a5 = g.artikelen
    assert a1.opschrift is None
    assert a1.pad == "I nodaļa. Vispārējie noteikumi"
    assert a1.tekst == "Latvija ir neatkarīga demokrātiska republika."
    assert a2.tekst == "Latvijas valsts suverēnā vara pieder Latvijas tautai.\n\nOtrais teikums paliek pie panta."
    assert "likuma redakcijā" not in a2.tekst
    assert a5.pad == "II nodaļa. Saeima"
    assert a5.tekst == "Saeima sastāv no simts tautas priekšstāvjiem."


def test_haal_op_gebruikt_de_pagina(monkeypatch):
    gezien = []

    def haal(url):
        gezien.append(url)
        return (FIX / "lv_satversme_kort.html").read_bytes()

    monkeypatch.setattr(likumi, "_haal", haal)
    g = likumi.haal_op("57980-latvijas-republikas-satversme", titel="Satversme")
    assert gezien == ["https://likumi.lv/ta/id/57980-latvijas-republikas-satversme"]
    assert g.titel == "Satversme" and g.versie == "2019-01-01"
    assert [a.nummer for a in g.artikelen] == ["1", "2", "5"]


def test_lokale_import_van_een_wet():
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "LV"))
        s.commit()
    g = likumi.parse((FIX / "lv_satversme_kort.html").read_bytes(), "57980-latvijas-republikas-satversme",
                     titel="Latvijas Republikas Satversme")
    with database.session() as s:
        w = store.sla_op(s, "LV", g, wet="Satversme")
        assert (w.stelsel_code, w.aantal, len(w.artikelen)) == ("LV", 3, 3)
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "LV"))
        s.commit()


def test_register_lv_heeft_kernwetten():
    lv = [w for w in register.WETTEN if w.stelsel == "LV"]
    assert len(lv) == 9
    assert all(w.importer == "likumi" for w in lv)
    assert {w.wet for w in lv if w.wet is None} == {None}
    assert {w.id for w in lv} == {
        "90224-civillikums-ievads", "90223-civillikums-pirma-dala-gimenes-tiesibas",
        "90222-civillikums-otra-dala-mantojuma-tiesibas", "90221-civillikums-tresa-dala-lietu-tiesibas",
        "90220-civillikums-ceturta-dala-saistibu-tiesibas", "57980-latvijas-republikas-satversme",
        "5490-komerclikums", "23309-pateretaju-tiesibu-aizsardzibas-likums", "50500-civilprocesa-likums",
    }


def test_letse_verwijzingen():
    from synoptikon.services.artikelen import herken

    def _herken(t):
        return [(r.stelsel, r.nummer, r.wet) for r in herken(t)]

    assert _herken("art. 1401 CL") == [("LV", "1401", None)]
    assert _herken("Civillikuma 1401. pants") == [("LV", "1401", None)]
    assert _herken("Civillikuma 2.1 pants") == [("LV", "2.1", None)]
    assert _herken("art. 137 PTAL") == [("LV", "137", "PTAL")]
    assert ("LV", "4.1", "KL") in _herken("Komerclikuma 4.1 pants")  # KL is ook het Finse Kauppalaki
    assert _herken("Satversmes 5. pants") == [("LV", "5", "Satversme")]

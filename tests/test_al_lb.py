"""Albanië (qbz.gov.al) en Libanon (Legiliban), #272, zonder netwerk."""
import io
import zipfile
from pathlib import Path

from synoptikon import db as database
from synoptikon.importers import bronnen_wereld, fletorja, legiliban, register
from synoptikon.models import Stelsel
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def _docx(alineas):
    w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    body = "".join(f"<w:p><w:r><w:t>{a}</w:t></w:r></w:p>" for a in alineas)
    uit = io.BytesIO()
    with zipfile.ZipFile(uit, "w") as z:
        z.writestr("word/document.xml", f'<w:document xmlns:w="{w}"><w:body>{body}</w:body></w:document>')
    return uit.getvalue()


def test_albanie_artikelen_koppen_en_tikfout():
    g = fletorja.parse((FIX / "al_civil_kort.docx").read_bytes(), "ligj/1994/07/29/7850", versie="2026-07-23")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3", "1005", "1006", "1007"]  # "Neni l006" in de bron
    assert (g.versie, g.ruw_extensie) == ("2026-07-23", "docx")
    assert g.bron_url == "https://qbz.gov.al/eli/ligj/1994/07/29/7850"
    assert g.artikelen[0].tekst.startswith("Çdo person fizik")
    assert g.artikelen[0].pad == ("TITULLI I · SUBJEKTET E SË DREJTËS CIVILE › KREU I · PERSONAT FIZIKË")
    assert all(a.tekst and "Neni" not in a.tekst.split()[0] for a in g.artikelen)


def test_libanon_artikelen_zonder_franse_vertaling():
    g = legiliban.parse((FIX / "lb_penal_kort.html").read_bytes(), "244611")
    nummers = [a.nummer for a in g.artikelen]
    assert nummers[:3] == ["1", "2", "3"] and "200" in nummers
    assert "118" not in nummers  # ingetrokken: alleen een kop
    assert all(a.tekst and "Art." not in a.tekst and a.pad for a in g.artikelen)
    assert "عدلت" not in g.artikelen[2].tekst  # de wijzigingsnoot hoort bij de kop
    assert int(g.versie) >= 1948


def test_albanie_dubbele_schuine_streep_opschrift_over_twee_regels_en_tussenkop(tmp_path):
    g = fletorja.parse(_docx(["Neni 143/a/1", "Papajtueshmëria për shkak të", "pjesëmarrjes në procedim", "1. Teksti.",
                              "FUSHA E ZBATIMIT", "Neni 144", "Teksti dy.", "ANEKS", "Neni 145", "Nuk merret."]), "x")
    assert [a.nummer for a in g.artikelen] == ["143/a/1", "144"]
    assert g.artikelen[0].opschrift == "Papajtueshmëria për shkak të pjesëmarrjes në procedim"
    assert [a.tekst for a in g.artikelen] == ["1. Teksti.", "Teksti dy."]


def test_albanie_pdf_maakt_geen_opschrift_van_de_eerste_regel(monkeypatch):
    monkeypatch.setattr(fletorja, "_pdf_regels", lambda data: ["Neni 25", "Askujt nuk i nënshtrohet trajtimit", "poshtërues."])
    g = fletorja.parse(b"%PDF", "x")
    assert (g.artikelen[0].opschrift, g.artikelen[0].tekst) == (None, "Askujt nuk i nënshtrohet trajtimit poshtërues.")


def test_libanon_ingevoegd_artikel_met_volgnummer_en_ondertekening():
    pagina = ('<div id="divTreeDetails"><h2>المادة 586</h2><div><p>أول.</p></div><h2>المادة 586  - (1)</h2>'
              '<div><p>مضاف.</p><p>بيروت في 1 آذار 1943</p><p>الامضاء</p></div></form>').encode()
    g = legiliban.parse(pagina, "244611")
    assert [(a.nummer, a.tekst) for a in g.artikelen] == [("586", "أول."), ("586-1", "مضاف.")]
    assert [(r.stelsel, r.nummer) for r in herken("art. 586-1 CP") if r.stelsel == "LB"] in ([], [("LB", "586-1")])


def test_register_inventaris_bron_en_verwijzing():
    per = bronnen_wereld.per_code()
    with database.session() as s:
        for code in ("AL", "LB"):
            assert s.get(Stelsel, code) is not None
            assert bronnen_wereld.status(per[code]) == "importer"
    assert len([w for w in register.WETTEN if w.stelsel == "AL"]) == 7
    assert len([w for w in register.WETTEN if w.stelsel == "LB"]) == 5
    assert gegevensbronnen.is_tweede(legiliban.URL.format("244226"))
    assert not gegevensbronnen.is_tweede("https://qbz.gov.al/eli/ligj/1994/07/29/7850")
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("art. 2 KPen")] == [("AL", "2", "KPen")]


def test_albanie_opschrift_voor_neni_hoort_bij_het_volgende_artikel():
    vet = '<w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:r><w:rPr><w:{opmaak}/></w:rPr><w:t>{tekst}</w:t></w:r></w:p>'
    gewoon = "<w:p><w:r><w:t>{}</w:t></w:r></w:p>"
    body = "".join([gewoon.format("Neni 26"), gewoon.format("Personat e fitojnë personalitetin nga ligji."),
                    vet.format(opmaak="b", tekst="Emri i personit juridik"), gewoon.format("Neni 27"),
                    gewoon.format("Personi juridik ka emrin e tij."),
                    vet.format(opmaak="caps", tekst="Sigurimi i personit"), gewoon.format("Neni 28"),
                    gewoon.format("Personi sigurohet.")])
    w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    uit = io.BytesIO()
    with zipfile.ZipFile(uit, "w") as z:
        z.writestr("word/document.xml", f'<w:document xmlns:w="{w}"><w:body>{body}</w:body></w:document>')
    g = fletorja.parse(uit.getvalue(), "ligj/1994/07/29/7850")
    assert [(a.nummer, a.opschrift) for a in g.artikelen] == [
        ("26", None), ("27", "Emri i personit juridik"), ("28", "Sigurimi i personit")]
    assert g.artikelen[0].tekst == "Personat e fitojnë personalitetin nga ligji."


def test_albanie_overgangsrecht_na_het_laatste_artikel_blijft_staan():
    w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    gewoon = "<w:p><w:r><w:t>{}</w:t></w:r></w:p>"
    body = "".join([gewoon.format("Neni 1168"), gewoon.format("Ky Kod hyn në fuqi."),
                    '<w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:r><w:rPr><w:b/></w:rPr><w:t>Dispozitë kalimtare</w:t></w:r></w:p>',
                    gewoon.format("Dispozitat mbi agjencinë zbatohen pas hyrjes në fuqi.")])
    uit = io.BytesIO()
    with zipfile.ZipFile(uit, "w") as z:
        z.writestr("word/document.xml", f'<w:document xmlns:w="{w}"><w:body>{body}</w:body></w:document>')
    (a,) = fletorja.parse(uit.getvalue(), "ligj/1994/07/29/7850").artikelen
    assert a.tekst.endswith("zbatohen pas hyrjes në fuqi.") and "Dispozitë kalimtare" in a.tekst

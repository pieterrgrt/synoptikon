"""BS, TO, MH: lijst van alle geldende principal Acts, dekking en nachtronde (#569), zonder netwerk."""
import pytest

from synoptikon.importers import Geparseerd, bijwerken, legbs, pacleg, pacleg_register as pr, rmiparliament
from synoptikon.services import dekking

RIJ = '<a class="npWrap" href="/cms/images/LEGISLATION/PRINCIPAL/{j}/{nr}/{nr}_{v}.pdf" target="_blank" >{t}<div class="x">&nbsp;[{v}]</div>&nbsp;<i></i></a>'
BS = {
    "S": RIJ.format(j=1904, nr="1904-0037", v=1, t="Sale of Goods Act")
    + RIJ.format(j=1799, nr="1799-002A", v=1, t="Statute of Frauds")
    + '<a class="npWrap" href="/cms/images/LEGISLATION/AMENDING/2001/2001-0001/2001-0001.pdf">Wijziging</a>',
    "U": RIJ.format(j=2006, nr="2006-0001", v=1, t="Unfair Terms in Consumer Contracts Act"),
}
MH = (RIJ.format(j=1970, nr="1970-0032", v=1, t="Consumer Protection Act 1970")
      + RIJ.format(j=1970, nr="1970-0032", v=2, t="Consumer Protection Act 1970")
      + RIJ.format(j=2025, nr="2025-0036A", v=1, t="National Building Code Act 2025")
      + '<a class="npWrap" href="/cms/images/LEGISLATION/SUBORDINATE/2002/2002-0001/2002-0001_1.pdf">Regulation</a>')
TO = ('<a style="color:#ffffff;"href="/cms/images/LEGISLATION/PRINCIPAL/1995/1995-0014/CompaniesAct_2.pdf">oude geschiedenistabel</a>'
      '<a href="/cms/images/LEGISLATION/PRINCIPAL/1995/1995-0014/CompaniesAct_3.pdf" target="_blank" >Companies Act<div class="tt"> &nbsp;[3]</div>&nbsp;</a>'
      '<a href="/cms/images/LEGISLATION/PRINCIPAL/1995/1995-0014/LaoKamupaniTonga_3x.pdf" target="_blank" >Lao ki he Kamupani<div> &nbsp;[3]</div></a>'
      '<a href="/cms/images/LEGISLATION/PRINCIPAL/1988/1988-0002/Constitution_1.pdf" target="_blank" >Constitution of Tonga<div> &nbsp;[1]</div></a>')


def haal(stelsel, letter):
    if stelsel == "BS":
        return BS.get(letter, "")
    if stelsel == "TO":
        return TO if letter == "C" else ""
    return MH


@pytest.fixture(autouse=True)
def klein(monkeypatch):
    monkeypatch.setattr(pr, "MINSTENS", {"BS": 1, "TO": 1, "MH": 1})
    monkeypatch.setattr(pr, "TITELS", {})
    monkeypatch.setattr(pr, "PDF", {})


def test_bs_lijst_met_id_van_de_letter():
    uit = pr.lijst("BS", haal)
    assert uit == {"S-1904-0037": "Sale of Goods Act", "S-1799-002A": "Statute of Frauds",
                   "U-2006-0001": "Unfair Terms in Consumer Contracts Act"}  # amending valt af
    assert pr.PDF["S-1904-0037"] == "https://laws.bahamas.gov.bs/cms/images/LEGISLATION/PRINCIPAL/1904/1904-0037/1904-0037_1.pdf"
    for i in uit:
        legbs._id(i)


def test_mh_lijst_neemt_hoogste_versie_en_letterids():
    uit = pr.lijst("MH", haal)
    assert uit == {"1970-0032": "Consumer Protection Act 1970", "2025-0036A": "National Building Code Act 2025"}
    assert pr.PDF["1970-0032"].endswith("/1970-0032/1970-0032_2.pdf")
    for i in uit:
        rmiparliament._id(i)


def test_to_lijst_zonder_tongaans_en_geschiedenistabel():
    uit = pr.lijst("TO", haal)
    assert uit == {"TO-C-1995-0014": "Companies Act", "TO-C-1988-0002": "Constitution of Tonga"}
    assert pr.PDF["TO-C-1995-0014"].endswith("/CompaniesAct_3.pdf")
    for i in uit:
        pacleg._id(i)


def test_volgorde_is_op_jaar_en_nummer():
    assert pr.aan_te_vullen("BS", haal) == ["S-1799-002A", "S-1904-0037", "U-2006-0001"]
    assert pr.aan_te_vullen("MH", haal) == ["1970-0032", "2025-0036A"]


def test_te_korte_lijst_geeft_een_fout(monkeypatch):
    monkeypatch.setattr(pr, "MINSTENS", {"BS": 10, "TO": 10, "MH": 10})
    with pytest.raises(RuntimeError, match="maar 3 wetten"):
        pr.lijst("BS", haal)


@pytest.mark.parametrize("stelsel", ["BS", "TO", "MH"])
def test_aansluiting_op_dekking_en_nachtronde(stelsel, monkeypatch):
    assert stelsel in dekking.REGISTERS and stelsel in bijwerken.AANVULLEN_STELSELS
    monkeypatch.setattr(pr, "lijst", lambda s, haal=None: {"x-1": "t"})
    lijst, _ = bijwerken._aanvullen_bron(stelsel)
    assert lijst() == ["x-1"]


@pytest.mark.parametrize("stelsel,module,id_", [("BS", legbs, "S-1904-0037"), ("TO", pacleg, "TO-C-1995-0014"), ("MH", rmiparliament, "1970-0032")])
def test_wet_zonder_tekst_is_none_andere_fout_niet(stelsel, module, id_, monkeypatch):
    def geen(i, titel=None):
        raise RuntimeError(f"wet {i}: geen sections gevonden")

    monkeypatch.setattr(module, "haal_op", geen)
    assert bijwerken._aanvullen_bron(stelsel)[1](id_) is None

    def stuk(i, titel=None):
        raise RuntimeError("iets anders")

    monkeypatch.setattr(module, "haal_op", stuk)
    with pytest.raises(RuntimeError, match="iets anders"):
        bijwerken._aanvullen_bron(stelsel)[1](id_)


def test_haal_geeft_titel_uit_de_lijst(monkeypatch):
    monkeypatch.setitem(pr.TITELS, "S-1904-0037", "Sale of Goods Act")
    gezien = []
    monkeypatch.setattr(legbs, "haal_op", lambda i, titel=None: gezien.append((i, titel)) or Geparseerd(wet_id=i, titel=titel or "", versie="v", bron_url="u", artikelen=[]))
    bijwerken._aanvullen_bron("BS")[1]("S-1904-0037")
    assert gezien == [("S-1904-0037", "Sale of Goods Act")]


def test_haal_op_gebruikt_de_pdf_uit_de_lijst(monkeypatch):
    """Met een bekende pdf geen tweede verzoek naar de lijst."""
    monkeypatch.setitem(pr.PDF, "1970-0032", "https://rmiparliament.org/x.pdf")
    verzoeken = []

    class Antwoord:
        content = b"pdf"

        def raise_for_status(self):
            pass

    class Client:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def get(self, url, **kw):
            verzoeken.append(url)
            return Antwoord()

    monkeypatch.setattr(rmiparliament, "client", lambda **kw: Client())
    monkeypatch.setattr(rmiparliament, "parse", lambda data, wet_id, url, titel: (wet_id, url, titel))
    assert rmiparliament.haal_op("1970-0032", "T") == ("1970-0032", "https://rmiparliament.org/x.pdf", "T")
    assert verzoeken == ["https://rmiparliament.org/x.pdf"]

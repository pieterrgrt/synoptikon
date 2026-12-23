"""BWB: de tekst van een artikel is volledig en staat in de volgorde van de bron."""
import xml.etree.ElementTree as ET

from synoptikon.importers import bwb


def _tekst(binnen: str) -> str:
    return bwb._artikel_tekst(ET.fromstring(f"<artikel><kop><label>Artikel</label><nr>50h</nr></kop>{binnen}</artikel>"))


def test_lijst_binnen_een_lijst():
    assert _tekst("""<al>Met dien verstande dat:</al><lijst><li><li.nr>a.</li.nr><al>bij bijstand:</al>
        <lijst><li><li.nr>1°.</li.nr><al>informatie; en</al></li><li><li.nr>2°.</li.nr><al>bedenktijd;</al></li></lijst></li>
        <li><li.nr>b.</li.nr><al>bij uitwisseling.</al></li></lijst>""") == (
        "Met dien verstande dat:\n\na. bij bijstand:\n1°. informatie; en\n2°. bedenktijd;\nb. bij uitwisseling.")


def test_slot_van_de_zin_staat_na_de_lijst():
    assert _tekst("""<lid><lidnr>1</lidnr><al>De rechter kan</al><al>op verzoek:</al><lijst><li><li.nr>a.</li.nr><al>bevelen;</al></li>
        </lijst><al>indien dat nodig is.</al></lid><lid><lidnr>2</lidnr><al>Tweede lid.</al></lid><al>Slotalinea.</al>""") == (
        "1. De rechter kan op verzoek:\na. bevelen;\nindien dat nodig is.\n\n2. Tweede lid.\n\nSlotalinea.")


def test_tabel_tussenkop_en_plaatje():
    assert _tekst("""<tussenkop>Tarieven</tussenkop><al>Het tarief is:</al><table><title>Tabel 1</title><tgroup><tbody>
        <row><entry><al>Groep</al></entry><entry><al>Bedrag</al></entry></row>
        <row><entry><al>I</al></entry><entry><al>€ 10</al><al>per jaar</al></entry></row></tbody></tgroup></table>
        <plaatje><illustratie/></plaatje>""") == (
        "Tarieven\n\nHet tarief is:\n\nTabel 1\nGroep | Bedrag\nI | € 10 per jaar")


def test_lijst_zonder_nummers_en_leeg_lid():
    assert _tekst("<al>Zoals:</al><lijst><li><al>boeken</al></li><li><al>kranten</al></li></lijst>") == "Zoals:\n\nboeken\nkranten"
    assert _tekst("") == ""

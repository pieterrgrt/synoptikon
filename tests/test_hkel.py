"""HK: de geldende Ordinances uit de inhoudsopgave van de e-Legislation-zips."""
import io
import zipfile

from synoptikon.importers import hkel


def _zip(leden: dict[str, bytes]) -> zipfile.ZipFile:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for naam, data in leden.items():
            z.writestr(naam, data)
    buf.seek(0)
    return zipfile.ZipFile(buf)


def test_geldende_ordinances_uit_inhoudsopgave():
    z = _zip({
        "cap_26_en_c\\cap_26_20240101000000_en_c.xml": b"<docStatus>In effect</docStatus>",
        "cap_143_en_c\\cap_143_20000101000000_en_c.xml": b"<docStatus>Repealed</docStatus>",
        "cap_26A_en_c\\cap_26A_20240101000000_en_c.xml": b"<docStatus>In effect</docStatus>",
    })
    assert hkel.geldende_ordinances({"leg_cap_1_cap_300": z}) == {"cap26"}


def test_groot_bestand_is_een_echte_wettekst():
    z = _zip({
        "cap_622_en_c/cap_622_20240101000000_en_c.xml": b"x" * 4000,
    })
    assert hkel.geldende_ordinances({"leg_cap_601_cap_end": z}) == {"cap622"}


def test_jongste_bestand_in_map():
    z = _zip({
        "cap_26_en_c/cap_26_20200101000000_en_c.xml": b"<docStatus>Repealed</docStatus>",
        "cap_26_en_c/cap_26_20240101000000_en_c.xml": b"<docStatus>In effect</docStatus>",
    })
    assert hkel.geldende_ordinances({"leg_cap_1_cap_300": z}) == {"cap26"}


def test_niet_overgenomen_ordinances_zijn_geen_geldend_recht():
    """#417: docStatus "Not adopted as the Laws of the HKSAR" (ook bij chapters van 10–16 kB) valt weg."""
    z = _zip({
        "cap_26_en_c/cap_26_20240101000000_en_c.xml": b"<docStatus>In effect</docStatus>",
        "cap_77_en_c/cap_77_19970701000000_en_c.xml": b"<meta><docStatus>Not adopted as the Laws of the HKSAR</docStatus></meta>",
        "cap_367_en_c/cap_367_19970701000000_en_c.xml":
            b"<meta><docStatus>Not adopted as the Laws of the HKSAR</docStatus></meta>" + b" " * 16000,
    })
    assert hkel.geldende_ordinances({"leg_cap_1_cap_300": z}) == {"cap26"}

"""LI: Lilex (gesetze.li), parser, netwerkroute, register, bron en citaties."""
from pathlib import Path

FIX = Path(__file__).parent / "fixtures"


def test_lilex_verfassung_artikelen_koppen_en_rotzooi():
    from synoptikon.importers import lilex

    g = lilex.parse((FIX / "li_verfassung.html").read_bytes(), "1921.015", versie="2026-01-01")
    assert g.titel == "Verfassung des Fürstentums Liechtenstein vom 5. Oktober 1921"
    assert g.versie == "2026-01-01"
    assert g.ruw_extensie == "html" and g.stijl == "Art"
    assert g.bron_url == "https://www.gesetze.li/konso/1921.015"
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3"]  # § 99 na tits valt weg
    a1, a2, a3 = g.artikelen
    assert a1.pad == "I. Hauptstück · Das Fürstentum"
    assert a1.tekst.startswith("1) Das Fürstentum Liechtenstein")
    assert "\n\n2) Vaduz ist der Hauptort und der Sitz des Landtages und der Regierung." in a1.tekst
    assert "2003 Nr. 186" not in a1.tekst and "1" not in a1.opschrift if a1.opschrift else True
    assert "abgeändert" not in a1.tekst  # voetnoot weg
    assert a2.pad == "I. Hauptstück · Das Fürstentum"
    assert a3.pad == "I. Hauptstück · Das Fürstentum › 1. Abschnitt · Allgemeines"
    assert "Nicht Teil der Verfassung" not in " ".join(a.tekst for a in g.artikelen)


def test_lilex_abgb_paragraaf_en_roepwoord():
    from synoptikon.importers import lilex

    g = lilex.parse((FIX / "li_abgb.html").read_bytes(), "1003.001", versie="2026-01-01")
    assert g.titel == "Allgemeines bürgerliches Gesetzbuch vom 1. Juni 1811"
    per = {a.nummer: a for a in g.artikelen}
    assert set(per) == {"1", "3"}
    assert per["1"].pad == "Einleitung · Von den bürgerlichen Gesetzen überhaupt"
    assert per["1"].opschrift is None
    assert per["3"].opschrift == "Anfang der Wirksamkeit der Gesetze"
    assert per["3"].tekst.startswith("Die Wirksamkeit eines Gesetzes")


def test_lilex_haal_op_leest_versie_en_tekst(monkeypatch):
    from synoptikon.importers import lilex

    gezien = []

    def haal(url):
        gezien.append(url)
        if url == "https://www.gesetze.li/konso/1921.015":
            return (
                b'<html><h2 class="law-title grau">Verfassung des F&uuml;rstentums Liechtenstein</h2>'
                b'<select><option selected="selected" value="45">01.01.2026</option></select>'
                b'<iframe src="/konso/html/1921015000?version=45&amp;search_text="></iframe></html>'
            )
        if url.startswith("https://www.gesetze.li/konso/html/1921015000?version=45"):
            return (FIX / "li_verfassung.html").read_bytes()
        raise AssertionError(url)

    monkeypatch.setattr(lilex, "_haal", haal)
    g = lilex.haal_op("1921.015")
    assert g.versie == "2026-01-01"
    assert g.titel == "Verfassung des Fürstentums Liechtenstein"  # de h2 wint als de registertitel niet is meegegeven
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3"]
    assert gezien == [
        "https://www.gesetze.li/konso/1921.015",
        "https://www.gesetze.li/konso/html/1921015000?version=45&search_text=",
    ]


def test_register_li_veertien_wetten():
    from synoptikon.importers import register

    li = [w for w in register.WETTEN if w.stelsel == "LI"]
    assert len(li) == 14
    assert all(w.importer == "lilex" for w in li)
    assert next(w for w in li if w.wet is None).titel == "Allgemeines bürgerliches Gesetzbuch (ABGB)"
    assert {w.wet for w in li} >= {"LV", "PGR", "ZPO", "IPRG", "KKG", "PHG"}


def test_liechtensteinse_citaties_en_bron():
    from synoptikon.importers import bronnen_wereld
    from synoptikon.services import gegevensbronnen
    from synoptikon.services.artikelen import lees

    assert lees("LI", "§ 1 ABGB").nummer == "1" and lees("LI", "§ 1 ABGB").wet is None
    r = lees("LI", "Art. 1 PGR")
    assert (r.nummer, r.wet) == ("1", "PGR")
    b = gegevensbronnen.van("https://www.gesetze.li/konso/1921.015")
    assert b is not None and b.stelsel == "LI" and b.hergebruik == "onbekend"
    assert gegevensbronnen.mag_importeren("https://www.gesetze.li/konso/1921.015")
    s = bronnen_wereld.per_code()["LI"]
    assert bronnen_wereld.status(s) == "importer" and "gesetze.li" in s.bron

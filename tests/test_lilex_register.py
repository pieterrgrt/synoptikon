"""LI: lijst van geldende wetten uit de Gebietssystematik van Lilex, zonder netwerk."""
from synoptikon.importers import lilex_register
from synoptikon.services import dekking

ZIJBALK = '<a href="/konso/gebietssystematik?lrstart=0.9">Wirtschaft</a><a href="?lrstart=21">2</a><a href="?lrstart=10">1</a><a href="?lrstart=0.91">x</a>'


def _pagina(*rijen):
    tabel = "".join(f'<tr><td>{lr}</td><td><a href="/konso/{lgbl}">{titel}</a></td></tr>' for lr, lgbl, titel in rijen)
    return f'{ZIJBALK}<table class="list hover gebietssystematik"><tbody>{tabel}</tbody></table>'


def test_wet_id_zet_de_tien_cijfers_om_naar_de_lgbl_sleutel():
    assert lilex_register.wet_id("1003001000") == "1003.001"
    assert lilex_register.wet_id("1912009001") == "1912.009.001"
    assert lilex_register.wet_id("1921015000") == "1921.015"


def test_groepen_slaat_de_staatsverdragen_over():
    assert lilex_register.groepen(ZIJBALK) == ["10", "21"]


def test_lees_groep_laat_staatsverdragen_weg():
    rijen = lilex_register.lees_groep(_pagina(("210.0", "1003001000", "Allgemeines bürgerliches Gesetzbuch vom 1. Juni 1811"),
                                              ("0.101", "1982060001", "Konvention zum Schutze der Menschenrechte")))
    assert rijen == {"1003.001": "Allgemeines bürgerliches Gesetzbuch vom 1. Juni 1811"}


def test_is_wet_herkent_verordeningen_en_besluiten():
    for titel in ("Verordnung vom 1. Mai 2020 über X", "Fürstliche Verordnung vom 18. Februar 1812", "Kundmachung vom 3. März 2001",
                  "Finanzbeschluss vom 1. Januar 2020", "Hofdekret vom 30. Januar 1819", "Geschäftsordnung für den Landtag",
                  "Regierungs- und Verwaltungsorganisationsverordnung (RVOV) vom 17. Dezember 2024",
                  "Cyber-Sicherheitsverordnung (CSV) vom 14. Januar 2025", "Regierungsbeschluss vom 30. September 1954"):
        assert not lilex_register.is_wet(titel), titel
    for titel in ("Gesetz vom 1. Januar 2000 über X", "Verfassung des Fürstentums Liechtenstein vom 5. Oktober 1921",
                  "Allgemeines bürgerliches Gesetzbuch vom 1. Juni 1811", "Personen- und Gesellschaftsrecht (PGR) vom 20. Januar 1926",
                  "Strafprozessordnung (StPO) vom 18. Oktober 1988", "Sachenrecht (SR) vom 31. Dezember 1922"):
        assert lilex_register.is_wet(titel), titel


def test_geldende_wetten_loopt_alle_groepen_af():
    leeg = _pagina()
    paginas = {
        **{d: leeg for d in "123456789"},
        "10": _pagina(("101", "1921015000", "Verfassung des Fürstentums Liechtenstein vom 5. Oktober 1921")),
        "21": _pagina(("210.0", "1003001000", "Allgemeines bürgerliches Gesetzbuch vom 1. Juni 1811"),
                      ("210.001", "1003002000", "Fürstliche Verordnung vom 18. Februar 1812 betreffend X")),
    }
    gezien = []

    def haal(groep):
        gezien.append(groep)
        return paginas[groep]

    assert lilex_register.geldende_wetten(haal) == {"1921.015", "1003.001"}
    assert gezien == list("123456789") + ["10", "21"]


def test_li_heeft_register_en_wordt_aangevuld(monkeypatch):
    from synoptikon.importers import bijwerken

    assert "LI" in dekking.REGISTERS and "LI" in bijwerken.AANVULLEN_STELSELS
    monkeypatch.setattr(lilex_register, "geldende_wetten", lambda: {"1003.001", "1923.004"})
    m = dekking.REGISTERS["LI"](None)
    assert m.methode == "register" and m.officieel == {"1003.001", "1923.004"}
    lijst, haal = bijwerken._aanvullen_bron("LI")
    assert lijst() == ["1003.001", "1923.004"] and haal.__module__.endswith("lilex")

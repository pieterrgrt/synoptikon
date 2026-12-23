"""Kaarten uit notities: bestanden kiezen, voorstellen via (nep-)Claude, beoordelen, en pas daarna naar Wunderkammer."""
import json
from types import SimpleNamespace as NS

import pytest
from sqlalchemy import func, select

from synoptikon import db as database
from synoptikon.config import settings
from synoptikon.importers import ruimte
from synoptikon.models import Kaart, Leerlijst, NotitieBestand, Profiel
from synoptikon.services import claude, notities
from tests.test_leren import _wettekst

TOKEN = "n" * 32
LANG = "Inhalt der Vorlesung. " * 20

VOORSTEL = {"kaarten": [
    {"soort": "artikel", "verwijzing": "§ 929 BGB", "vraag": "", "antwoord": "wordt genegeerd", "zaak": "", "vindplaats": "", "feiten": ""},
    {"soort": "vrij", "verwijzing": "", "vraag": "Was ist das Abstraktionsprinzip?", "antwoord": "Trennung von Verpflichtung und Verfügung.",
     "zaak": "", "vindplaats": "", "feiten": ""},
    {"soort": "vrij", "verwijzing": "", "vraag": "Was ist das Trennungsprinzip?", "antwoord": "Zwei Rechtsgeschäfte.",
     "zaak": "", "vindplaats": "", "feiten": ""},
    {"soort": "arrest", "verwijzing": "", "vraag": "", "antwoord": "Sitzverlegung ist geschützt.", "zaak": "EuGH, Kornhaas",
     "vindplaats": "ECLI:EU:C:2015:806", "feiten": "Insolvenz einer Ltd."},
    {"soort": "kern", "verwijzing": "§ 2 FantasieG", "vraag": "Was regelt das Fantasiegesetz?", "antwoord": "Durch Eintragung.",
     "zaak": "", "vindplaats": "", "feiten": ""},
    {"soort": "kern", "verwijzing": "Paragraf ohne Nummer", "vraag": "Übereignung beweglicher Sachen?", "antwoord": "Einigung und Übergabe.",
     "zaak": "", "vindplaats": "", "feiten": ""},
]}


class Stroom:
    def __init__(self, bericht):
        self.bericht = bericht

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get_final_message(self):
        return self.bericht


class NepClient:
    """Geeft meteen het eindantwoord (zonder toolronde) en onthoudt de verzoeken."""

    def __init__(self, eind):
        self.eind, self.verzoeken = eind, []
        self.beta = NS(messages=NS(stream=self._stream))

    def _stream(self, **params):
        self.verzoeken.append(params)
        return Stroom(NS(content=[NS(type="text", text=json.dumps(self.eind))], stop_reason="end_turn",
                         usage=NS(input_tokens=1000, output_tokens=200, cache_creation_input_tokens=0, cache_read_input_tokens=0,
                                  server_tool_use=None)))


@pytest.fixture
def map_(tmp_path, monkeypatch):
    (tmp_path / "Zivilrecht 1A" / "1 Einführung").mkdir(parents=True)
    (tmp_path / "Zivilrecht 1A" / "1 Einführung" / "Vorlesung.md").write_text(LANG, encoding="utf-8")
    (tmp_path / "Zivilrecht 1A" / "Naamloos.md").write_text("", encoding="utf-8")
    (tmp_path / "Metaphysik").mkdir()
    (tmp_path / "Metaphysik" / "Kant.md").write_text(LANG, encoding="utf-8")
    (tmp_path / "Metaphysik" / "Eigen vak.md").write_text("---\nvak: Philosophie\n---\n" + LANG, encoding="utf-8")
    (tmp_path / "Zivilrecht 1A" / "Privé.md").write_text("---\nsynoptikon: nee\n---\n" + LANG, encoding="utf-8")
    monkeypatch.setattr(settings, "notities_dir", tmp_path)
    monkeypatch.setattr(settings, "notities_vakken", "Zivilrecht 1A = ZR Ia; Kapitalmarktrecht=W")
    return tmp_path


@pytest.fixture
def nep(monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "sk-test")
    client = NepClient(VOORSTEL)
    monkeypatch.setattr(claude, "client_factory", lambda key: client)
    return client


def test_vakken_en_bestanden(map_):
    assert notities.vakken() == {"Zivilrecht 1A": "ZR Ia", "Kapitalmarktrecht": "W"}
    gekozen = {b.pad: b.vak for b in notities.bestanden()}
    # leeg, zonder vak en met 'synoptikon: nee' vallen weg; frontmatter `vak:` gaat voor de map
    assert gekozen == {"Zivilrecht 1A/1 Einführung/Vorlesung.md": "ZR Ia", "Metaphysik/Eigen vak.md": "Philosophie"}


def test_voorstellen_beoordelen_en_wunderkammer(map_, nep, client, monkeypatch):
    _wettekst()
    client.post("/profiel/wunderkammer", data={"aan": "1"})
    monkeypatch.setattr(settings, "wk_token", TOKEN)
    with database.session() as s:
        u = notities.verwerk(s, profiel_id=1)
    assert (u.notities, u.fouten) == (2, 0)
    assert len(nep.verzoeken) == 2
    with database.session() as s:
        lijst = s.query(Leerlijst).filter_by(profiel_id=1, naam="Notities · ZR Ia").one()
        lid, kaarten = lijst.id, list(lijst.kaarten)
        assert lijst.vak == "ZR Ia" and lijst.naar_wk
        # twee vrije kaarten in één lijst (dat ging vroeger mis), de onbekende norm wordt een vrije kaart
        # een onbekende wet (§ 2 FantasieG) wordt geen § 2 BGB, maar ook een vrije kaart
        assert sorted(k.soort for k in kaarten) == ["arrest", "artikel", "vrij", "vrij", "vrij", "vrij"]
        assert all(k.status == "voorstel" and not k.actief and k.herkomst.endswith("Vorlesung.md") for k in kaarten)
        art = next(k for k in kaarten if k.soort == "artikel")
        assert (art.stelsel_code, art.nummer, art.antwoord) == ("DE", "929", None)
        over = {art.id, next(k.id for k in kaarten if k.soort == "arrest")}
    hdr = {"Authorization": f"Bearer {TOKEN}"}
    assert not [k for k in client.get("/api/wk/kaarten", headers=hdr).json()["kaarten"] if k["lijst"] == lid]

    html = client.get(f"/leren/{lid}").text
    assert 'id="voorstellen"' in html and "Was ist das Abstraktionsprinzip?" in html
    assert "voorstellen uit je notities" in client.get("/leren").text
    r = client.post(f"/leren/{lid}/voorstellen", data={"kaart": [str(i) for i in over]}, follow_redirects=False)
    assert r.status_code == 303 and "overgenomen=2&afgewezen=4" in r.headers["location"]
    naar_wk = [k for k in client.get("/api/wk/kaarten", headers=hdr).json()["kaarten"] if k["lijst"] == lid]
    assert sorted(k["soort"] for k in naar_wk) == ["arrest", "artikel"]
    assert all(k["herkomst"] == "Zivilrecht 1A/1 Einführung/Vorlesung.md" for k in naar_wk)  # Wunderkammer: de collegeweek

    # Ongewijzigd: geen nieuwe aanroep. Gewijzigd: wel, met wat er al is (ook afgewezen) in de opdracht.
    with database.session() as s:
        assert notities.verwerk(s, profiel_id=1).ongewijzigd == 2
    assert len(nep.verzoeken) == 2
    (map_ / "Zivilrecht 1A" / "1 Einführung" / "Vorlesung.md").write_text(LANG + "\nNeu: § 930 BGB.", encoding="utf-8")
    with database.session() as s:
        u = notities.verwerk(s, profiel_id=1)
    assert u.notities == 1 and u.voorstellen == 0  # alles bestond al
    opdracht = nep.verzoeken[-1]["messages"][0]["content"]
    assert "(afgewezen)" in opdracht and "§ 929 BGB" in opdracht and "Neu: § 930 BGB." in opdracht


def test_fout_wordt_later_opnieuw_geprobeerd(map_, nep, monkeypatch):
    monkeypatch.setattr(settings, "notities_vakken", "Kapitalmarktrecht=W")
    (map_ / "Kapitalmarktrecht").mkdir()
    (map_ / "Kapitalmarktrecht" / "Sitzung.md").write_text(LANG, encoding="utf-8")

    echt = notities.verwerk_notitie

    def eerst_kapot(*a, **k):
        if not eerst_kapot.gedaan:
            eerst_kapot.gedaan = True
            raise claude.ClaudeFout("Claude weigerde deze opdracht.")
        return echt(*a, **k)

    eerst_kapot.gedaan = False
    monkeypatch.setattr(notities, "verwerk_notitie", eerst_kapot)
    with database.session() as s:
        assert notities.verwerk(s, profiel_id=1).fouten == 1
    with database.session() as s:
        assert s.query(NotitieBestand).filter_by(pad="Kapitalmarktrecht/Sitzung.md").one().fout
        u = notities.verwerk(s, profiel_id=1)
    assert u.notities == 1 and u.fouten == 0
    with database.session() as s:
        assert s.query(NotitieBestand).filter_by(pad="Kapitalmarktrecht/Sitzung.md").one().fout is None


def test_stopt_bij_vol_geheugen(map_, nep, monkeypatch):
    (map_ / "Metaphysik" / "Zweite.md").write_text("---\nvak: Philosophie\n---\n" + LANG, encoding="utf-8")
    aanroepen = []

    def vol():
        aanroepen.append(1)
        return None if len(aanroepen) == 1 else "geheugen 900 van 1000 MB in gebruik (container)"

    monkeypatch.setattr(ruimte, "geheugen_te_vol", vol)
    with database.session() as s:
        p = Profiel(gebruikersnaam="notities-geheugen", naam="Geheugen")
        s.add(p)
        s.flush()
        u = notities.verwerk(s, profiel_id=p.id)
    assert (u.notities, u.over, u.fouten) == (1, 2, 0)
    assert u.gestopt == "geheugen 900 van 1000 MB in gebruik (container)"
    assert len(nep.verzoeken) == 1


def test_droog_meet_geheugen_niet(map_, nep, monkeypatch):
    def fout(*a, **k):
        raise AssertionError("geheugen_te_vol hoort niet aan te roepen bij droog")

    monkeypatch.setattr(ruimte, "geheugen_te_vol", fout)
    with database.session() as s:
        u = notities.verwerk(s, profiel_id=43, droog=True)
    assert (u.notities, u.gestopt) == (2, None)


def test_droog_en_maximum(map_, nep):
    with database.session() as s:
        u = notities.verwerk(s, profiel_id=2, maximum=1, droog=True)
    assert (u.notities, u.over, len(nep.verzoeken)) == (1, 1, 0)
    with database.session() as s:
        assert s.query(Kaart).join(Leerlijst).filter(Leerlijst.profiel_id == 2).count() == 0


def test_voorstellen_per_notitie_en_per_kaart(map_, nep, client):
    _wettekst()
    with database.session() as s:
        notities.verwerk(s, profiel_id=1)
        # Alleen voorstellen uit notities (met herkomst); andere tests laten ook losse voorstellen achter.
        lijst = next(l for l in s.query(Leerlijst).filter_by(profiel_id=1)
                     if any(k.status == "voorstel" and k.herkomst for k in l.kaarten))
        ids = [k.id for k in lijst.kaarten if k.status == "voorstel" and k.herkomst]
        lid = lijst.id
    html = client.get(f"/leren/voorstellen?lijst={lid}").text
    assert "voorstellen.js" in html and f'data-kaart="{ids[0]}"' in html
    assert "/leren/voorstellen" in client.get("/leren").text
    r = client.post(f"/leren/kaart/{ids[0]}/beoordeel", data={"besluit": "over"}, headers={"X-Requested-With": "fetch"})
    assert r.json() == {"ok": True, "status": "over"}
    client.post(f"/leren/kaart/{ids[0]}/beoordeel", data={"besluit": "terug"}, headers={"X-Requested-With": "fetch"})
    r = client.post("/leren/voorstellen", data={"kaart": [str(i) for i in ids], "besluit": "af", "terug": f"/leren/voorstellen?lijst={lid}"},
                    follow_redirects=False)
    assert r.status_code == 303 and f"afgewezen={len(ids)}" in r.headers["location"]
    with database.session() as s:
        assert all(s.get(Kaart, i).status == "afgewezen" for i in ids)


def test_herindelen_na_ander_vak(map_, nep, monkeypatch):
    """Kapitalmarktrecht en Kartellrecht stonden samen onder W; nu elk een eigen vak (02-11-2026). De voorstellen verhuizen
    mee, de notitie hoeft niet opnieuw naar Claude als alleen `vak:` veranderde."""
    monkeypatch.setattr(settings, "notities_vakken", "Kapitalmarktrecht=W")
    (map_ / "Kapitalmarktrecht").mkdir()
    (map_ / "Kapitalmarktrecht" / "Sitzung.md").write_text(LANG, encoding="utf-8")
    (map_ / "Kartellrecht").mkdir()
    (map_ / "Kartellrecht" / "1.pdf.md").write_text("---\nvak: W\nbron: Kartellrecht/1.pdf\n---\n" + LANG, encoding="utf-8")
    with database.session() as s:
        notities.verwerk(s, profiel_id=2)
        assert s.scalar(select(func.count()).select_from(Kaart).join(Leerlijst).where(Leerlijst.naam == "Notities · W", Leerlijst.profiel_id == 2)) > 0
        # de nep-Claude geeft voor de tweede notitie dezelfde kaarten (die bestaan al): geef er één de Kartellrecht-herkomst
        s.scalars(select(Kaart).join(Leerlijst).where(Leerlijst.naam == "Notities · W", Leerlijst.profiel_id == 2)).first().herkomst = "Kartellrecht/1.pdf.md"
        s.commit()
    vragen = len(nep.verzoeken)

    monkeypatch.setattr(settings, "notities_vakken", "Kapitalmarktrecht=KapMR")
    (map_ / "Kartellrecht" / "1.pdf.md").write_text("---\nvak: KartR\nbron: Kartellrecht/1.pdf\n---\n" + LANG, encoding="utf-8")
    with database.session() as s:
        u = notities.verwerk(s, profiel_id=2)
        lijsten = {l.naam: {k.herkomst for k in l.kaarten} for l in s.scalars(select(Leerlijst).where(Leerlijst.profiel_id == 2))}
        vakken_ = {n.pad: n.vak for n in s.scalars(select(NotitieBestand).where(NotitieBestand.profiel_id == 2))}
    assert u.notities == 0 and len(nep.verzoeken) == vragen  # geen nieuwe Claude-ronde
    assert "Notities · W" not in lijsten
    assert lijsten["Notities · KapMR"] == {"Kapitalmarktrecht/Sitzung.md"} and lijsten["Notities · KartR"] == {"Kartellrecht/1.pdf.md"}
    assert vakken_["Kapitalmarktrecht/Sitzung.md"] == "KapMR" and vakken_["Kartellrecht/1.pdf.md"] == "KartR"


def test_hernoemde_map_is_geen_nieuwe_notitie(map_, nep):
    """'1. Sitzung' → '1 Finanzmärkte': zelfde bestand, andere map. Geen nieuwe Claude-ronde, herkomst gaat mee."""
    oud = map_ / "Zivilrecht 1A" / "1 Einführung"
    with database.session() as s:
        notities.verwerk(s, profiel_id=3)
    vragen = len(nep.verzoeken)
    oud.rename(map_ / "Zivilrecht 1A" / "1 Einführung und Grundlagen")
    with database.session() as s:
        u = notities.verwerk(s, profiel_id=3)
        herkomst = set(s.scalars(select(Kaart.herkomst).join(Leerlijst).where(Leerlijst.profiel_id == 3)))
        paden = set(s.scalars(select(NotitieBestand.pad).where(NotitieBestand.profiel_id == 3)))
    assert u.notities == 0 and len(nep.verzoeken) == vragen
    assert "Zivilrecht 1A/1 Einführung und Grundlagen/Vorlesung.md" in herkomst & paden
    assert not any(p.startswith("Zivilrecht 1A/1 Einführung/") for p in herkomst | paden)


def test_notities_aanleveren(map_, nep, client, monkeypatch, tmp_path):
    """Zonder vault: een notitie uploaden op /leren/notities, Claude stelt kaarten voor in 'Notities · <vak>'."""
    monkeypatch.setattr(settings, "data_dir", tmp_path / "data")
    _wettekst()
    assert 'href="/leren/notities"' in client.get("/leren").text
    r = client.post("/leren/notities", data={"vak": "Seminar Haftung"}, follow_redirects=False, files=[
        ("bestand", ("../../Sitzung 1.md", ("---\ntitel: x\n---\n" + LANG).encode(), "text/markdown")),
        ("bestand", ("kort.txt", b"te kort", "text/plain")),
        ("bestand", ("slides.pdf", b"%PDF-1.4", "application/pdf")),
    ])
    assert r.status_code == 303 and r.headers["location"].count("fout=") == 2
    assert (tmp_path / "data" / "notities_upload" / "1" / "Sitzung 1.md").is_file(), "geen pad buiten de map"
    with database.session() as s:
        n = s.scalar(select(NotitieBestand).where(NotitieBestand.profiel_id == 1, NotitieBestand.pad == "upload/Sitzung 1.md"))
        assert n.vak == "Seminar Haftung" and n.hash and n.voorstellen > 0 and not n.fout, "de achtergrondtaak liep"
        lijst = s.scalar(select(Leerlijst).where(Leerlijst.profiel_id == 1, Leerlijst.naam == notities.LIJST_PREFIX + "Seminar Haftung"))
        assert {k.status for k in lijst.kaarten} == {"voorstel"} and {k.herkomst for k in lijst.kaarten} == {"upload/Sitzung 1.md"}
    html = client.get(r.headers["location"]).text
    assert "Sitzung 1" in html and "kort.txt: te kort" in html and "slides.pdf: alleen Markdown" in html
    with database.session() as s:  # de vault-ronde laat aangeleverde notities met rust
        notities.herindeel(s, 1)
        assert s.scalar(select(func.count()).select_from(Kaart).where(Kaart.herkomst == "upload/Sitzung 1.md")) == len(lijst.kaarten)


def test_tekst_plakken(map_, nep, client, monkeypatch, tmp_path):
    """Een geplakte tekst: titel uit de eerste regel, daarna meteen naar de voorstellen uit die tekst (wunderkammer#43)."""
    monkeypatch.setattr(settings, "data_dir", tmp_path / "data")
    _wettekst()
    r = client.post("/leren/notities", data={"vak": "Plakvak", "tekst": "## Folie 3: Haftung\n\n" + LANG}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/leren/voorstellen?notitie=upload%2FFolie%203_%20Haftung.md"
    html = client.get(r.headers["location"]).text
    assert "Folie 3_ Haftung" in html and 'class="voorstel"' in html and "data-wachten" not in html
    with database.session() as s:
        kaarten = s.scalars(select(Kaart.herkomst).join(Leerlijst).where(Leerlijst.profiel_id == 1, Leerlijst.naam == notities.LIJST_PREFIX + "Plakvak")).all()
        assert set(kaarten) == {"upload/Folie 3_ Haftung.md"} and html.count('class="voorstel"') == len(kaarten), "alleen deze notitie"
        n = notities.stand(s, 1, "upload/Folie 3_ Haftung.md")
        n.hash = ""
    assert "data-wachten" in client.get(r.headers["location"]).text  # Claude leest nog
    with database.session() as s:
        n = notities.stand(s, 1, "upload/Folie 3_ Haftung.md")
        n.hash, n.fout = "x", "stuk"
    assert "Deze tekst lezen is mislukt" in client.get(r.headers["location"]).text
    assert client.get("/leren/voorstellen?notitie=upload/bestaat-niet.md").status_code == 404
    # te kort: terug naar het formulier met de reden; leeg: geen notitie
    r = client.post("/leren/notities", data={"vak": "Plakvak", "tekst": "te kort", "titel": "Mijn/titel"}, follow_redirects=False)
    assert r.headers["location"].startswith("/leren/notities?fout=Mijn-titel")
    assert client.post("/leren/notities", data={"vak": "Plakvak", "tekst": "  "}).status_code == 400


def test_blijft_wachten_tussen_de_rondes(map_, nep, client, monkeypatch, tmp_path):
    """Elke ronde met Claude commit al: tot de laatste ronde zegt de pagina dat Claude nog leest."""
    monkeypatch.setattr(settings, "data_dir", tmp_path / "data")
    _wettekst()
    pad, gezien, echt = "upload/§ 823 BGB.md", [], claude.loop

    def loop(db, *a, **k):
        db.commit()  # zoals _noteer na de eerste ronde
        gezien.append(client.get("/leren/voorstellen", params={"notitie": pad}).text)
        return echt(db, *a, **k)
    monkeypatch.setattr(claude, "loop", loop)
    client.post("/leren/notities", data={"vak": "Wachtvak", "tekst": LANG, "titel": "§ 823 BGB"}, follow_redirects=False)
    assert len(gezien) == 1 and "data-wachten" in gezien[0]
    na = client.get("/leren/voorstellen", params={"notitie": pad}).text
    assert "data-wachten" not in na and 'class="voorstel"' in na and "§ 823 BGB" in na


def test_titel_van():
    assert notities.titel_van(" Eigen  titel ", "x") == "Eigen titel"
    assert notities.titel_van("", "\n---\n# **Kop**\ntekst") == "Kop"
    assert notities.titel_van("", "***") == ""


def test_aanleveren_zonder_claude(client, monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    assert "Claude staat uit" in client.get("/leren/notities").text
    r = client.post("/leren/notities", data={"vak": "X"}, files=[("bestand", ("a.md", LANG.encode(), "text/markdown"))])
    assert r.status_code == 503

"""De doorsnede op de hoofdpagina: het Nederlandse wetboek naast een ander, als opengesneden gebouw. Een boek is een
verdieping, een titel een kamer zo breed als het aantal artikelen, en een lijn loopt van de kamer met de regel naar het
antwoord. Alle wetboeken geven antwoord op dezelfde vraag: wanneer wordt de vinder van een zaak eigenaar?

De verdiepingen en kamers komen uit `WettekstArtikel.pad`. De naam en het onderwerp (de kleur) van een verdieping en de
indeling van de zin staan hier. De zin wordt letterlijk vergeleken met de opgeslagen wettekst: is de wet gewijzigd of
niet ingelezen, dan valt dat wetboek weg in plaats van verouderde tekst te tonen."""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import Wettekst, WettekstArtikel
from . import correspondentie as corr
from .artikelen import Ref, citeer

VAST = "NL"  # staat altijd links


@dataclass(frozen=True)
class Wetboek:
    naam: str
    taal: str
    nummer: str
    detail: str | None
    plek: str                                  # waar het artikel staat, zoals men het in die taal zegt
    lagen: tuple[tuple[str, str, str], ...]    # (begin van het pad, naam op de verdieping, onderwerp)
    zin: tuple[tuple[str, str], ...]           # (rol, tekst); de rollen krijgen hun bijschrift in _doorsnede.html


# Onderwerpen: algemeen, personen, rechtspersonen, erfrecht, zakelijk, verbintenissen, overig.
WETBOEKEN: dict[str, Wetboek] = {
    "NL": Wetboek("BW", "nl", "5:6", "lid 1", "Boek 5, titel 2", (
        ("Boek 1 ", "1 Personen, familie", "personen"), ("Boek 2 ", "2 Rechtspersonen", "rechtspersonen"),
        ("Boek 3 ", "3 Vermogensrecht", "algemeen"), ("Boek 4 ", "4 Erfrecht", "erfrecht"),
        ("Boek 5 ", "5 Zakelijke rechten", "zakelijk"), ("Boek 6 ", "6 Verbintenissen", "verbintenissen"),
        ("Boek 7 ", "7 Overeenkomsten", "verbintenissen"), ("Boek 7a ", "7A Overeenkomsten", "verbintenissen"),
        ("Boek 8 ", "8 Vervoer", "overig"), ("Boek 10 ", "10 Internationaal", "overig")), (
        ("wie", "De vinder die aan de hem in artikel 5 lid 1 gestelde eisen heeft voldaan,"),
        ("gevolg", "verkrijgt de eigendom van de zaak"),
        ("termijn", "één jaar"),
        ("vanaf", "na de in artikel 5 lid 1 onder a bedoelde aangifte of mededeling,"),
        ("mits", "mits de zaak zich op dat tijdstip nog bevindt in de macht van de vinder of van de gemeente."))),
    "DE": Wetboek("BGB", "de", "973", "Abs. 1", "Buch 3, Abschnitt 3", (
        ("Buch 1 ", "1 Allgemeiner Teil", "algemeen"), ("Buch 2 ", "2 Schuldverhältnisse", "verbintenissen"),
        ("Buch 3 ", "3 Sachenrecht", "zakelijk"), ("Buch 4 ", "4 Familienrecht", "personen"),
        ("Buch 5 ", "5 Erbrecht", "erfrecht")), (
        ("", "Mit dem Ablauf von"),
        ("termijn", "sechs Monaten"),
        ("vanaf", "nach der Anzeige des Fundes bei der zuständigen Behörde"),
        ("wie", "erwirbt der Finder"),
        ("gevolg", "das Eigentum an der Sache,"),
        ("tenzij", "es sei denn, dass vorher ein Empfangsberechtigter dem Finder bekannt geworden ist oder sein Recht "
                   "bei der zuständigen Behörde angemeldet hat."))),
    "FR": Wetboek("Code civil", "fr", "2276", None, "Livre III, titre XXI", (
        ("Titre préliminaire", "Titre préliminaire", "algemeen"), ("Livre Ier ", "I Personnes", "personen"),
        ("Livre II ", "II Biens", "zakelijk"), ("Livre III ", "III Acquisition", "zakelijk"),
        ("Livre IV ", "IV Sûretés", "zakelijk"), ("Livre V ", "V Mayotte", "overig")), (
        ("verliezer", "Néanmoins, celui qui a perdu ou auquel il a été volé une chose"),
        ("gevolg", "peut la revendiquer pendant"),
        ("termijn", "trois ans"),
        ("vanaf", "à compter du jour de la perte ou du vol,"),
        ("tegen", "contre celui dans les mains duquel il la trouve"))),
    "CH": Wetboek("ZGB", "de", "722", "Abs. 1", "Vierter Teil, 1. Abteilung", (
        ("Einleitung", "Einleitung", "algemeen"), ("Erster Teil ", "1 Personenrecht", "personen"),
        ("Zweiter Teil ", "2 Familienrecht", "personen"), ("Dritter Teil ", "3 Erbrecht", "erfrecht"),
        ("Vierter Teil ", "4 Sachenrecht", "zakelijk")), (
        ("wie", "Wer seinen Pflichten als Finder nachkommt,"),
        ("", "erwirbt, wenn während"),
        ("termijn", "fünf Jahren"),
        ("vanaf", "von der Bekanntmachung oder Anzeige an"),
        ("mits", "der Eigentümer nicht festgestellt werden kann,"),
        ("gevolg", "die Sache zu Eigentum."))),
    "ES": Wetboek("Código Civil", "es", "615", None, "Libro III, título I", (
        ("TÍTULO PRELIMINAR", "Título preliminar", "algemeen"), ("LIBRO PRIMERO ", "I Personas", "personen"),
        ("LIBRO SEGUNDO ", "II Bienes", "zakelijk"), ("LIBRO TERCERO ", "III Adquisición", "zakelijk"),
        ("LIBRO CUARTO ", "IV Obligaciones", "verbintenissen")), (
        ("", "Pasados"),
        ("termijn", "dos años,"),
        ("vanaf", "a contar desde el día de la segunda publicación,"),
        ("mits", "sin haberse presentado el dueño,"),
        ("gevolg", "se adjudicará la cosa encontrada o su valor"),
        ("wie", "al que la hubiese hallado."))),
}


@dataclass
class Verdieping:
    naam: str
    onderwerp: str
    kamers: list[int] = field(default_factory=list)  # artikelen per titel
    doel: int = -1                                   # de kamer met de regel

    @property
    def links(self) -> float:
        """Waar de kamer met de regel begint, in procenten van de verdieping."""
        return round(100 * sum(self.kamers[:self.doel]) / sum(self.kamers), 1)


@dataclass
class Huis:
    code: str
    wetboek: Wetboek
    verdiepingen: list[Verdieping]
    citaat: str
    url: str

    @property
    def onder(self) -> int:
        """Verdiepingen onder die met de regel: zo ver moet de lijn omlaag."""
        return len(self.verdiepingen) - 1 - next(i for i, v in enumerate(self.verdiepingen) if v.doel >= 0)

    @property
    def antwoord(self) -> str:
        return next(t for rol, t in self.wetboek.zin if rol == "termijn").rstrip(",")


def _plat(tekst: str) -> str:
    return re.sub(r"\s+", " ", tekst)


def _wetteksten(db: Session, code: str, w: Wettekst) -> list[int]:
    """De wetteksten die samen het wetboek vormen: één, of van elk boek van het BW de laatst opgehaalde."""
    if code != "NL":
        return [w.id]
    per_boek: dict[str, int] = {}
    for wid, wet_id in db.execute(select(Wettekst.id, Wettekst.wet_id).where(
            Wettekst.stelsel_code == "NL", Wettekst.titel.like("Burgerlijk Wetboek Boek %"))
            .order_by(Wettekst.opgehaald, Wettekst.id)):
        per_boek[wet_id] = wid
    return list(per_boek.values())


def _huis(db: Session, code: str, wb: Wetboek) -> Huis | None:
    ref = Ref(code, wb.nummer, None)
    wa = corr.wettekst_artikel(db, ref)
    if wa is None or " ".join(t for _rol, t in wb.zin) not in _plat(wa.tekst):
        return None
    kamers: dict[str, dict[str, int]] = {begin: {} for begin, _naam, _soort in wb.lagen}
    doel: tuple[str, str] | None = None
    # Langste begin eerst: "Boek 1 " is geen begin van "Boek 10 ", maar zo blijft het kloppen bij nieuwe wetboeken.
    beginnen = sorted(kamers, key=len, reverse=True)
    for aid, pad in db.execute(select(WettekstArtikel.id, WettekstArtikel.pad).where(
            WettekstArtikel.wettekst_id.in_(_wetteksten(db, code, wa.wettekst))).order_by(WettekstArtikel.volgorde)):
        delen = (pad or "").split(" › ")
        begin = next((b for b in beginnen if delen[0].startswith(b)), None)
        if begin is None:
            continue
        titel = delen[1] if len(delen) > 1 else ""
        kamers[begin][titel] = kamers[begin].get(titel, 0) + 1
        if aid == wa.id:
            doel = (begin, titel)
    if doel is None or not all(kamers.values()):
        return None
    lagen = [Verdieping(naam, soort, list(kamers[begin].values()),
                        list(kamers[begin]).index(doel[1]) if begin == doel[0] else -1)
             for begin, naam, soort in wb.lagen]
    return Huis(code, wb, lagen, citeer(code, wb.nummer, detail=wb.detail), ref.url or "")


_cache: dict = {}


def huizen(db: Session) -> list[Huis]:
    """Het vaste wetboek eerst, dan de andere. Leeg als er niets te vergelijken is. Blijft staan tot er een wettekst
    bijkomt of tien minuten voorbij zijn, net als `bibliotheek.overzicht`."""
    sleutel = (db.scalar(select(func.max(Wettekst.id))), db.scalar(select(func.max(WettekstArtikel.id))))
    if _cache.get("sleutel") == sleutel and time.monotonic() - _cache["tijd"] < 600:
        return _cache["waarde"]
    uit = [h for code, wb in WETBOEKEN.items() if (h := _huis(db, code, wb)) is not None]
    if len(uit) < 2 or uit[0].code != VAST:
        uit = []
    _cache.update(sleutel=sleutel, tijd=time.monotonic(), waarde=uit)
    return uit

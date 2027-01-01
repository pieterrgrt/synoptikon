"""Een hele wet zelf toevoegen (#516): plakken of een bestand, vooraf een voorbeeld, daarna een gewone `Wettekst`.

Voor stelsels die een selectie blijven, omdat automatisch inlezen niet tot een volledig register leidt. Alleen de
beheerder. De wet krijgt `eigen=True` (de nachtronde raakt haar niet aan en telt haar niet mee in de dekking tegenover
de bron) en is standaard niet vrij: zonder `vrij` ziet alleen de beheerder haar (verborgen.py)."""
from __future__ import annotations

import io
import re
import uuid
from dataclasses import dataclass, field
from datetime import date
from html.parser import HTMLParser

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Wettekst, WettekstArtikel
from ..importers import Artikel, Geparseerd
from ..importers import store

MAX_BYTES = 5 * 1024 * 1024
MAX_TEKENS = 3_000_000
TYPEN = {"txt": "tekst", "html": "webpagina", "htm": "webpagina", "pdf": "pdf met tekstlaag"}

# "Artikel 3:84", "Art. 12a", "Article 5", "Artículo 7", "§ 929", "Section 4", "Art 1.1" aan het begin van een regel.
_KOP = re.compile(r"^\s*(?:(?:art(?:ikel|icle|\.|ículo|icolo|igo)?|§+|section|sec\.|paragraph)\s*)\.?\s*"
                  r"(?P<nr>\d+(?:[.:\-]\d+)*[a-z]{0,3}(?:\s+(?:bis|ter|quater|quinquies))?)\b\.?\s*(?P<rest>.*)$", re.I)
_SCHEIDING = re.compile(r"^\s*(?:hoofdstuk|titel|afdeling|boek|chapter|title|part|kapitel|abschnitt|buch|livre|titre|chapitre|capítulo|libro)\b.*$", re.I)


class Fout(ValueError):
    """Een invoer die niet bruikbaar is; de tekst mag aan de beheerder getoond worden."""


@dataclass
class Voorbeeld:
    artikelen: list[Artikel] = field(default_factory=list)
    dubbel: list[str] = field(default_factory=list)   # nummers die meer dan eens voorkomen
    gaten: list[str] = field(default_factory=list)    # ontbrekende nummers tussen twee opeenvolgende gehele nummers
    voor_de_eerste: int = 0                           # tekens vóór het eerste artikel (aanhef), niet opgeslagen


class _Tekst(HTMLParser):
    _BLOK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "table"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.delen: list[str] = []
        self._weg = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head", "noscript"):
            self._weg += 1
        elif tag in self._BLOK:
            self.delen.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head", "noscript"):
            self._weg = max(0, self._weg - 1)
        elif tag in self._BLOK:
            self.delen.append("\n")

    def handle_data(self, data):
        if not self._weg:
            self.delen.append(data)


def _schoon(tekst: str) -> str:
    tekst = tekst.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    tekst = re.sub(r"[ \t\u00a0]+", " ", tekst)
    return re.sub(r"\n{3,}", "\n\n", tekst).strip()


def tekst_uit_bestand(naam: str, inhoud: bytes) -> str:
    """De tekst uit een geüpload bestand (txt, html of pdf met tekstlaag); `Fout` bij een ander type, een te groot
    bestand of een pdf zonder tekst (geen OCR)."""
    if len(inhoud) > MAX_BYTES:
        raise Fout("Het bestand is te groot.")
    ext = naam.rsplit(".", 1)[-1].lower() if "." in naam else ""
    if ext not in TYPEN:
        raise Fout("Alleen txt, html of pdf met tekstlaag.")
    if ext == "pdf":
        if not inhoud.startswith(b"%PDF-"):
            raise Fout("Dit is geen pdf.")
        from pypdf import PdfReader

        try:
            lezer = PdfReader(io.BytesIO(inhoud))
            if lezer.is_encrypted:
                raise Fout("De pdf is beveiligd.")
            paginas = [(p.extract_text() or "") for p in lezer.pages]
        except Fout:
            raise
        except Exception as e:
            raise Fout("De pdf is niet te lezen.") from e
        tekst = "\n\n".join(paginas)
        if len(tekst.strip()) < 50:
            raise Fout("De pdf heeft geen tekstlaag (een scan); OCR doen we niet.")
        return _schoon(tekst)
    if b"\x00" in inhoud[:4096]:
        raise Fout("Dit lijkt geen tekstbestand.")
    try:
        tekst = inhoud.decode("utf-8")
    except UnicodeDecodeError:
        tekst = inhoud.decode("latin-1")
    if ext != "txt":
        p = _Tekst()
        p.feed(tekst)
        tekst = "".join(p.delen)
    return _schoon(tekst)


def _sleutel(nr: str) -> tuple[int, str] | None:
    m = re.fullmatch(r"(\d+)([a-z]{0,3})", nr.lower())
    return (int(m.group(1)), m.group(2)) if m else None


def lees(tekst: str) -> Voorbeeld:
    """Knipt een wet in artikelen op kopregels als "Artikel 3:84" of "§ 929". Wat vóór het eerste artikel staat
    (aanhef) en hoofdstukkoppen tellen niet als artikel; een kop als "Hoofdstuk 2" wordt het `pad` van wat erna komt."""
    tekst = _schoon(tekst)
    if len(tekst) > MAX_TEKENS:
        raise Fout("De tekst is te lang.")
    uit = Voorbeeld()
    huidig: dict | None = None
    pad = ""
    stukken: list[dict] = []
    for regel in tekst.split("\n"):
        if _SCHEIDING.match(regel) and not _KOP.match(regel):
            pad = regel.strip()[:200]
            continue
        m = _KOP.match(regel)
        if m:
            huidig = {"nr": re.sub(r"\s+", " ", m["nr"]).strip(), "opschrift": m["rest"].strip()[:300] or None, "regels": [], "pad": pad or None}
            stukken.append(huidig)
        elif huidig is not None:
            huidig["regels"].append(regel)
        else:
            uit.voor_de_eerste += len(regel)
    gezien: set[str] = set()
    for st in stukken:
        nr = st["nr"]
        if nr in gezien:
            if nr not in uit.dubbel:
                uit.dubbel.append(nr)
            continue  # de eerste blijft; dubbele nummers staan niet dubbel opgeslagen
        gezien.add(nr)
        uit.artikelen.append(Artikel(nummer=nr[:40], tekst=_schoon("\n".join(st["regels"])), opschrift=st["opschrift"], pad=st["pad"]))
    # Een gat: tussen twee opeenvolgende gehele nummers (zonder letter of punt) ontbreken er. Hooguit tien melden.
    hele = [int(a.nummer) for a in uit.artikelen if a.nummer.isdigit()]
    for een, twee in zip(hele, hele[1:]):
        if twee > een + 1 and len(uit.gaten) < 10:
            uit.gaten.append(f"{een + 1}" if twee == een + 2 else f"{een + 1}–{twee - 1}")
    return uit


def maak(db: Session, stelsel: str, titel: str, taal: str, bron_url: str, versie: str, voorwaarden: str, artikelen: list[Artikel],
         afkorting: str = "") -> Wettekst:
    """Bewaart de wet als zelf toegevoegd en niet vrij."""
    if not artikelen:
        raise Fout("Er zijn geen artikelen gevonden.")
    stand = versie.strip() or date.today().isoformat()
    g = Geparseerd(wet_id=f"eigen-{uuid.uuid4().hex[:12]}", titel=titel.strip()[:300], versie=stand[:40], bron_url=bron_url.strip()[:500] or None,
                         artikelen=artikelen, voorbehoud=voorwaarden.strip()[:2000] or None)
    w = store.sla_op(db, stelsel, g, wet=afkorting.strip()[:60] or None, taal=taal.strip()[:5] or None, kern=False)
    w.eigen, w.vrij = True, False
    db.commit()
    _verouderd()
    return w


def vervang(db: Session, w: Wettekst, artikelen: list[Artikel]) -> None:
    """Corrigeren: de artikelen vervangen door een nieuwe lezing van de tekst."""
    if not artikelen:
        raise Fout("Er zijn geen artikelen gevonden.")
    g = Geparseerd(wet_id=w.wet_id, titel=w.titel, versie=w.versie, bron_url=w.bron_url, artikelen=artikelen, voorbehoud=w.voorbehoud)
    store.werk_bij(db, w, g)
    db.commit()
    _verouderd()


def _verouderd() -> None:
    """De tellingen en overzichten die sinds de laatste verversing zijn bewaard, opnieuw laten rekenen."""
    from . import bibliotheek, doorsnede, tellingen
    tellingen._cache.clear()
    bibliotheek._cache.clear()
    doorsnede._cache.clear()


def als_tekst(w: Wettekst) -> str:
    """De bewaarde artikelen terug als één tekst, om te corrigeren."""
    delen = []
    for a in w.artikelen:
        kop = f"Artikel {a.nummer}" + (f" {a.opschrift}" if a.opschrift else "")
        delen.append(f"{kop}\n{a.tekst}")
    return "\n\n".join(delen)


def van_stelsel(db: Session, stelsel: str) -> list[Wettekst]:
    return list(db.scalars(select(Wettekst).where(Wettekst.stelsel_code == stelsel, Wettekst.eigen.is_(True)).order_by(Wettekst.titel)))


def aantallen(db: Session) -> dict[str, int]:
    """Aantal zelf toegevoegde wetten per stelsel, voor de dekking (apart van wat uit de bron komt)."""
    from sqlalchemy import func

    return dict(db.execute(select(Wettekst.stelsel_code, func.count()).where(Wettekst.eigen.is_(True)).group_by(Wettekst.stelsel_code)).all())


# Meldingen die de beheerder te zien krijgt; i18n_teksten vertaalt ze.
MELDINGEN = ('Geef de wet een titel.', 'Alleen txt, html of pdf met tekstlaag.', 'De pdf heeft geen tekstlaag (een scan); OCR doen we niet.', 'De pdf is beveiligd.', 'De pdf is niet te lezen.', 'De tekst is te lang.', 'Dit is geen pdf.', 'Dit lijkt geen tekstbestand.', 'Er zijn geen artikelen gevonden.', 'Het bestand is te groot.')

"""Gelijkenissen: meten hoe goed Synoptikon zelf tegenhangers van een artikel vindt.

Een proef, geen onderdeel van de app: alleen `synoptikon gelijkenis-meten` gebruikt deze module. De
correspondentietabel is de toets. Per thema is het eerste artikel van het bronstelsel de vraag en zijn alle artikelen
van het doelstelsel goede antwoorden; de rang van een toetspaar is die van het best geplaatste goede antwoord.

- Corpus: de hoofdcodificatie per stelsel, per wet alleen de laatst opgehaalde versie, zonder vervallen artikelen.
  De database gaat alleen-lezen open.
- Zoekers (`ZOEKERS`): `letterreeksen` (tf-idf op vier tekens, alleen numpy) en `bge-m3` (een lokaal model). Beide
  vragen de extra `gelijkenis`; deze module zelf laadt zonder, en numpy of het model komt pas als een zoeker rekent.
- Een vector is een reeks bytes die alleen van de tekst afhangt, zodat `Opslag` hem per tekst kan bewaren. Wat van het
  hele corpus afhangt (de idf) rekent de zoeker bij het zoeken uit.
- `beoordeel` legt de beste kandidaten aan Claude voor, via de Batch API en alleen als het binnen het plafond past.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import random
import re
import statistics
import time
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session

from ..models import Correspondentie, LlmGebruik, Wettekst, WettekstArtikel
from . import claude
from .artikelen import Ref, ref_bevat

STELSELS = ("NL", "DE", "FR")
TOPPEN = (1, 10, 30, 50)
KANDIDATEN = 30  # zoveel gaan er per vraag naar Claude
MAX_KEUZES = 5  # zoveel mag Claude er noemen


class GelijkenisFout(RuntimeError):
    pass


# --- corpus en toetsparen -------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Artikel:
    stelsel: str
    nummer: str
    opschrift: str | None
    tekst: str

    @property
    def invoer(self) -> str:
        """Wat een zoeker leest: opschrift (als de wet dat heeft) en tekst."""
        return f"{self.opschrift}\n{self.tekst}" if self.opschrift else self.tekst

    @property
    def citeer(self) -> str:
        return Ref(self.stelsel, self.nummer).citeer


@contextmanager
def alleen_lezen(pad: Path) -> Iterator[Session]:
    """Een sessie die niets kan schrijven; maakt of migreert de database ook niet."""
    if not pad.is_file():
        raise GelijkenisFout(f"Geen database gevonden: {pad}")
    motor = create_engine(f"sqlite:///file:{quote(str(pad))}?mode=ro&uri=true")

    @event.listens_for(motor, "connect")
    def _pragma(verbinding, _record):
        verbinding.execute("PRAGMA query_only=ON")

    try:
        with Session(motor) as s:
            yield s
    finally:
        motor.dispose()


# "Vervallen", "(weggefallen)", "[weggefallen]", "Gereserveerd.", "-"
_LEEG = re.compile(r"[\s\[(]*(?:vervallen|gereserveerd|weggefallen|aufgehoben|abrogé)?[\s\]).\-–]*", re.I)


def corpus(db: Session, stelsel: str) -> list[Artikel]:
    """De artikelen van de hoofdcodificatie, van elke wet alleen de laatst opgehaalde versie."""
    laatste: dict[str, int] = {}
    for wid, wet_id in db.execute(select(Wettekst.id, Wettekst.wet_id)
                                  .where(Wettekst.stelsel_code == stelsel, Wettekst.wet.is_(None), Wettekst.kern.is_(True))
                                  .order_by(Wettekst.opgehaald.desc(), Wettekst.id.desc())):
        laatste.setdefault(wet_id, wid)
    uit: dict[str, Artikel] = {}
    for wid in laatste.values():  # nieuwste eerst: bij een dubbel nummer wint die, net als in `wettekst_artikel`
        for nummer, opschrift, tekst in db.execute(select(WettekstArtikel.nummer, WettekstArtikel.opschrift, WettekstArtikel.tekst)
                                                   .where(WettekstArtikel.wettekst_id == wid).order_by(WettekstArtikel.volgorde, WettekstArtikel.id)):
            if not _LEEG.fullmatch(tekst or ""):
                uit.setdefault(nummer, Artikel(stelsel, nummer, opschrift, tekst))
    return list(uit.values())


@dataclass(frozen=True)
class Toetspaar:
    thema: str
    van: str
    naar: str
    bronnen: tuple[str, ...]  # alle nummers van het bronstelsel; het eerste is de vraag
    doelen: frozenset[str]

    @property
    def bron(self) -> str:
        return self.bronnen[0]


def nummers(c: Correspondentie, stelsel: str, artikelen: Iterable[Artikel]) -> list[str]:
    """De artikelen van een thema in de hoofdcodificatie van dit stelsel, met bereiken uitgeschreven. Leden met een
    eigen wet of zonder nummer tellen niet mee, en een nummer dat niet in het corpus staat (vervallen) evenmin."""
    uit: dict[str, None] = {}
    for lid in c.voor(stelsel):
        if lid.wet or not lid.nummer:
            continue
        if lid.tot:
            uit.update((a.nummer, None) for a in artikelen if ref_bevat(lid.ref, stelsel, a.nummer))
        elif any(a.nummer == lid.nummer for a in artikelen):
            uit[lid.nummer] = None
    return list(uit)


def toetsparen(themas: Iterable[Correspondentie], corpora: dict[str, list[Artikel]], van: str, naar: str) -> tuple[list[Toetspaar], list[str]]:
    """→ (toetsparen, titels van thema's die voor dit talenpaar geen paar opleveren)."""
    paren, zonder = [], []
    for c in themas:
        bronnen, doelen = nummers(c, van, corpora[van]), nummers(c, naar, corpora[naar])
        if bronnen and doelen:
            paren.append(Toetspaar(c.titel, van, naar, tuple(bronnen), frozenset(doelen)))
        else:
            zonder.append(c.titel)
    return paren, zonder


def is_insteldeel(titel: str) -> bool:
    """Een derde van de thema's is om op in te stellen, de rest om over te rapporteren. De verdeling hangt alleen van de
    titel af, dus een thema verhuist niet als er andere bijkomen."""
    return int(hashlib.sha256(titel.encode()).hexdigest(), 16) % 3 == 0


def lees_themas(bestand: Path, bekend: Iterable[str]) -> set[str]:
    """De thematitels uit een bestand, één per regel. Een onbekende titel is een fout: anders mist hij stil in de score."""
    try:
        regels = {r.strip() for r in bestand.read_text(encoding="utf-8-sig").splitlines()} - {""}
    except (OSError, UnicodeDecodeError) as e:
        raise GelijkenisFout(f"Kan {bestand} niet lezen: {e}") from e
    if onbekend := sorted(regels - set(bekend)):
        raise GelijkenisFout(f"Onbekende thema's in {bestand}: {'; '.join(onbekend)}")
    if not regels:
        raise GelijkenisFout(f"Geen thema's in {bestand}")
    return regels


# --- zoekers --------------------------------------------------------------------------------------------------------


def _numpy():
    try:
        import numpy
    except ImportError as e:
        raise GelijkenisFout("Deze zoeker vraagt numpy: pip install -e '.[gelijkenis]'") from e
    return numpy


class Zoeker:
    """Wat een zoeker moet kunnen. `map_naam` verandert mee met alles wat de vectoren verandert."""

    naam = ""
    map_naam = ""
    per_keer = 512  # zoveel teksten rekenen, dan bewaren

    def vectoren(self, teksten: list[str]) -> list[bytes]:
        """Per tekst een vector die alleen van die tekst afhangt."""
        raise NotImplementedError

    def scores(self, vragen: list[bytes], documenten: list[bytes]) -> Iterable[Sequence[float]]:
        """Per vraag de score van elk document; hoger is beter."""
        raise NotImplementedError


class Letterreeksen(Zoeker):
    """tf-idf op reeksen van vier tekens (kleine letters, zonder accenten, leestekens als spatie)."""

    naam = "letterreeksen"
    map_naam = "letterreeksen-4"

    @staticmethod
    def _normaal(tekst: str) -> str:
        plat = "".join(c for c in unicodedata.normalize("NFKD", tekst.lower()) if not unicodedata.combining(c))
        return f" {' '.join(re.findall(r'[^\W_]+', plat))} "

    def vectoren(self, teksten: list[str]) -> list[bytes]:
        np = _numpy()
        uit = []
        for tekst in teksten:
            punten = np.frombuffer(self._normaal(tekst).encode("utf-32-le"), dtype="<u4").astype("<u8") & 0xFFFF
            # Vier tekens van 16 bits in één getal, dus zonder botsingen.
            reeksen = sum((punten[i:len(punten) - 3 + i] << np.uint64(16 * i) for i in range(1, 4)), punten[:max(0, len(punten) - 3)])
            codes, aantal = np.unique(reeksen, return_counts=True)
            uit.append(np.stack([codes, aantal.astype("<u8")]).astype("<u8").tobytes())
        return uit

    def scores(self, vragen: list[bytes], documenten: list[bytes]) -> Iterable[Sequence[float]]:
        np = _numpy()

        def lees(b: bytes):
            codes, aantal = np.frombuffer(b, dtype="<u8").reshape(2, -1)
            return codes, 1 + np.log(aantal.astype(float))

        n = len(documenten)
        gelezen = [lees(d) for d in documenten]
        woorden, plek = np.unique(np.concatenate([c for c, _ in gelezen]), return_inverse=True)
        doc = np.repeat(np.arange(n), [len(c) for c, _ in gelezen])
        idf = np.log((1 + n) / (1 + np.bincount(plek, minlength=len(woorden)))) + 1
        gewicht = np.concatenate([w for _, w in gelezen]) * idf[plek]
        lengte = np.sqrt(np.bincount(doc, weights=gewicht**2, minlength=n))
        gewicht /= lengte[doc]
        for v in vragen:
            codes, w = lees(v)
            _, i_vraag, i_woord = np.intersect1d(codes, woorden, assume_unique=True, return_indices=True)
            vraag = np.zeros(len(woorden))
            vraag[i_woord] = w[i_vraag] * idf[i_woord]
            # De lengte van de vraag is voor elk document gelijk en verandert de volgorde dus niet.
            yield np.bincount(doc, weights=gewicht * vraag[plek], minlength=n).tolist()


class BgeM3(Zoeker):
    """BAAI/bge-m3 op deze machine: hooguit 512 tokens per artikel, twee threads. Het model wordt pas geladen als er een
    tekst is waarvan de vector nog niet bewaard is."""

    naam = "bge-m3"
    map_naam = "bge-m3-512"
    per_keer = 32

    def __init__(self) -> None:
        self._model = None

    def _laad(self):
        if self._model is None:
            try:
                import torch
                from sentence_transformers import SentenceTransformer
            except ImportError as e:
                raise GelijkenisFout("bge-m3 vraagt de modelpakketten: pip install -e '.[gelijkenis]'") from e
            torch.set_num_threads(2)
            self._model = SentenceTransformer("BAAI/bge-m3", device="cpu")
            self._model.max_seq_length = 512
        return self._model

    def vectoren(self, teksten: list[str]) -> list[bytes]:
        np = _numpy()
        v = self._laad().encode(teksten, batch_size=8, normalize_embeddings=True, show_progress_bar=False)
        return [rij.tobytes() for rij in np.asarray(v, dtype="<f4")]

    def scores(self, vragen: list[bytes], documenten: list[bytes]) -> Iterable[Sequence[float]]:
        np = _numpy()
        d = np.frombuffer(b"".join(documenten), dtype="<f4").reshape(len(documenten), -1)
        for v in vragen:
            yield (d @ np.frombuffer(v, dtype="<f4")).tolist()


ZOEKERS: dict[str, Callable[[], Zoeker]] = {"letterreeksen": Letterreeksen, "bge-m3": BgeM3}


class Opslag:
    """Vectoren per tekst: in het geheugen, en als bestand als er een map is. De naam van het bestand is de hash van de
    tekst, dus alleen nieuwe en gewijzigde artikelen worden berekend, ook na een onderbroken ronde."""

    def __init__(self, zoeker: Zoeker, map_: Path | None = None) -> None:
        self.zoeker = zoeker
        self.map = map_ / zoeker.map_naam if map_ else None
        self._geheugen: dict[str, bytes] = {}
        self.berekend = self.gelezen = 0
        self.seconden = 0.0

    def _pad(self, h: str) -> Path:
        return self.map / h[:2] / h

    def haal(self, teksten: list[str], voortgang: Callable[[str], None] | None = None) -> list[bytes]:
        begin = time.perf_counter()
        hashes = [hashlib.sha256(t.encode()).hexdigest() for t in teksten]
        nieuw: dict[str, str] = {}
        for h, t in zip(hashes, teksten):
            if h in self._geheugen or h in nieuw:
                continue
            if self.map and self._pad(h).is_file():
                self._geheugen[h] = self._pad(h).read_bytes()
                self.gelezen += 1
            else:
                nieuw[h] = t
        rij = list(nieuw.items())
        for i in range(0, len(rij), self.zoeker.per_keer):
            deel = rij[i:i + self.zoeker.per_keer]
            for (h, _t), v in zip(deel, self.zoeker.vectoren([t for _h, t in deel]), strict=True):
                self._geheugen[h] = v
                self.berekend += 1
                if self.map:
                    _schrijf(self._pad(h), v)
            if voortgang:
                voortgang(f"{min(i + len(deel), len(rij))} van {len(rij)} vectoren")
        self.seconden += time.perf_counter() - begin
        return [self._geheugen[h] for h in hashes]


def _schrijf(pad: Path, inhoud: bytes) -> None:
    """In één keer op zijn plek, zodat een onderbreking geen half bestand achterlaat."""
    pad.parent.mkdir(parents=True, exist_ok=True)
    tijdelijk = pad.with_name(f"{pad.name}.{os.getpid()}.tmp")
    tijdelijk.write_bytes(inhoud)
    tijdelijk.replace(pad)


# --- meten ----------------------------------------------------------------------------------------------------------


@dataclass
class Uitslag:
    """Eén toetspaar met de volgorde die de zoeker eraan gaf."""

    paar: Toetspaar
    bron: Artikel
    top: list[Artikel]  # de beste max(TOPPEN), beste eerst
    rang: int  # van het best geplaatste goede antwoord, vanaf 1


@dataclass
class Meting:
    van: str
    naar: str
    uitslagen: list[Uitslag]
    zonder: list[str]
    seconden: float  # zoeken, zonder het berekenen van de vectoren


def meet(opslag: Opslag, corpora: dict[str, list[Artikel]], themas: Iterable[Correspondentie], van: str, naar: str,
         voortgang: Callable[[str], None] | None = None) -> Meting:
    paren, zonder = toetsparen(themas, corpora, van, naar)
    if not paren:
        return Meting(van, naar, [], zonder, 0.0)
    doel = corpora[naar]
    bron = {a.nummer: a for a in corpora[van]}
    documenten = opslag.haal([a.invoer for a in doel], voortgang)
    vragen = opslag.haal([bron[p.bron].invoer for p in paren], voortgang)
    begin = time.perf_counter()
    uitslagen = []
    for p, rij in zip(paren, opslag.zoeker.scores(vragen, documenten), strict=True):
        orde = sorted(range(len(doel)), key=lambda i: -rij[i])  # stabiel: bij gelijke score de volgorde van de wet
        rang = next(r for r, i in enumerate(orde, 1) if doel[i].nummer in p.doelen)
        uitslagen.append(Uitslag(p, bron[p.bron], [doel[i] for i in orde[:max(TOPPEN)]], rang))
    return Meting(van, naar, uitslagen, zonder, time.perf_counter() - begin)


@dataclass(frozen=True)
class Score:
    aantal: int
    top: dict[int, float]  # deel van de paren met een goed antwoord bij de eerste k
    mediaan: float | None


def score(uitslagen: Sequence[Uitslag]) -> Score:
    rangen = [u.rang for u in uitslagen]
    n = len(rangen)
    return Score(n, {k: sum(r <= k for r in rangen) / n if n else 0.0 for k in TOPPEN}, statistics.median(rangen) if n else None)


def rapport(meting: Meting, themas: set[str] | None = None) -> str:
    """Per talenpaar één tabel: het rapportdeel, het insteldeel en (met `themas`) die thema's binnen het rapportdeel,
    net als bij Claude, zodat de cijfers naast elkaar kunnen."""
    rijen = [("rapporteren", [u for u in meting.uitslagen if not is_insteldeel(u.paar.thema)]),
             ("instellen", [u for u in meting.uitslagen if is_insteldeel(u.paar.thema)])]
    if themas is not None:
        rijen.append(("eigen thema's", [u for u in rijen[0][1] if u.paar.thema in themas]))
    regels = [f"{meting.van} → {meting.naar}",
              f"  {'deel':<14}{'paren':>6}" + "".join(f"{f'top {k}':>8}" for k in TOPPEN) + f"{'mediaan':>9}"]
    for naam, us in rijen:
        s = score(us)
        cijfers = "".join(f"{f'{s.top[k]:.0%}':>8}" for k in TOPPEN) + f"{s.mediaan:>9g}" if s.aantal else f"{'–':>8}" * len(TOPPEN) + f"{'–':>9}"
        regels.append(f"  {naam:<14}{s.aantal:>6}{cijfers}")
    regels.append(f"  zoeken: {meting.seconden:.1f} s; {len(meting.zonder)} thema's zonder paar")
    if themas is not None:
        if ingesteld := sum(u.paar.thema in themas and is_insteldeel(u.paar.thema) for u in meting.uitslagen):
            regels.append(f"  eigen thema's: {ingesteld} paren horen bij het insteldeel en tellen niet mee")
        if zonder := sorted(themas & set(meting.zonder)):
            regels.append(f"  eigen thema's zonder paar: {'; '.join(zonder)}")
    return "\n".join(regels)


# --- beoordelen door Claude -----------------------------------------------------------------------------------------

SOORTEN = ("zelfde regel", "zelfde functie", "gedeeltelijk")
STERKTES = ("sterk", "zwak")
BATCHKORTING = 0.5  # de Batch API rekent de helft
MAX_TOKENS = 6000  # antwoord en nadenken samen; begrenst ook de kosten
TEKENS_PER_TOKEN = 2  # voorzichtig: wetstekst zit eerder rond de drie, dus de schatting valt te hoog uit
MAX_TEKST = 4000  # tekens per artikel in de opdracht
MIN_CITAAT = 12  # korter zegt niets: "de koper" staat overal
WACHT = 60  # seconden tussen twee keer kijken

wacht = time.sleep

SYSTEEM = """Je zoekt tegenhangers in een ander rechtsstelsel. Je krijgt één wetsartikel (de bron) en een lijst kandidaten uit de hoofdcodificatie van een ander stelsel, gevonden door een zoekmachine die alleen op de tekst let.

Noem de kandidaten die dezelfde rechtsvraag regelen als de bron, de beste eerst en hooguit vijf. Dezelfde woorden maken een artikel nog geen tegenhanger, en een ander leerstuk met dezelfde functie kan dat wel zijn. Vaak staat er geen tegenhanger bij: geef dan een lege lijst. Dat is een volwaardig antwoord.

Per kandidaat:
- nummer: precies zoals in de lijst.
- soort: "zelfde regel" (zelfde rechtsgevolg onder vergelijkbare voorwaarden), "zelfde functie" (lost hetzelfde probleem anders op) of "gedeeltelijk" (dekt maar een deel van de bron, of omgekeerd).
- sterkte: "sterk" als een jurist deze twee naast elkaar zou zetten, anders "zwak".
- reden: in één of twee zinnen waarom dit een tegenhanger is.
- verschil: het belangrijkste verschil, in één zin.
- citaat_bron en citaat_doel: uit elke tekst een letterlijk citaat dat de overeenkomst draagt, in de oorspronkelijke taal, zonder weglatingen of eigen toevoegingen.

Schrijf reden en verschil in het Nederlands. Ga alleen af op de teksten die je krijgt."""

_TEKST = {"type": "string"}
_KANDIDAAT = {"nummer": _TEKST, "soort": {"type": "string", "enum": list(SOORTEN)}, "sterkte": {"type": "string", "enum": list(STERKTES)},
              "reden": _TEKST, "verschil": _TEKST, "citaat_bron": _TEKST, "citaat_doel": _TEKST}
SCHEMA = {
    "type": "object",
    "properties": {"kandidaten": {"type": "array", "items": {
        "type": "object", "properties": _KANDIDAAT, "required": list(_KANDIDAAT), "additionalProperties": False}}},
    "required": ["kandidaten"],
    "additionalProperties": False,
}


@dataclass
class Oordeel:
    """Wat Claude van één toetspaar vond, na controle."""

    uitslag: Uitslag
    keuzes: list[dict] = field(default_factory=list)  # goedgekeurd, beste eerst; leeg = geen kandidaat
    geweigerd: list[str] = field(default_factory=list)  # waarom een kandidaat afviel
    fout: str | None = None  # geen bruikbaar antwoord


def _artikeltekst(a: Artikel) -> str:
    tekst = a.tekst if len(a.tekst) <= MAX_TEKST else a.tekst[:MAX_TEKST] + " [rest van het artikel weggelaten]"
    kop = f' opschrift="{a.opschrift}"' if a.opschrift else ""
    return f'<artikel nummer="{a.nummer}"{kop}>\n{tekst}\n</artikel>'


def opdracht(u: Uitslag, model: str) -> dict:
    kandidaten = "\n".join(_artikeltekst(a) for a in u.top[:KANDIDATEN])
    inhoud = f"<bron stelsel=\"{u.paar.van}\">\n{_artikeltekst(u.bron)}\n</bron>\n\n<kandidaten stelsel=\"{u.paar.naar}\">\n{kandidaten}\n</kandidaten>"
    return {"model": model, "max_tokens": MAX_TOKENS, "system": SYSTEEM, "messages": [{"role": "user", "content": inhoud}],
            "output_config": {"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}}}


def schat(model: str, opdrachten: Sequence[dict]) -> float:
    """Bovengrens in $: ruim gerekende invoer, en voor elke opdracht het langste antwoord dat mag."""
    schema = len(json.dumps(SCHEMA))
    t_in = sum(math.ceil((len(o["system"]) + len(o["messages"][0]["content"]) + schema) / TEKENS_PER_TOKEN) for o in opdrachten)
    return claude.kosten(model, t_in, len(opdrachten) * MAX_TOKENS) * BATCHKORTING


def _plat(s: str) -> str:
    return " ".join(s.split())


def controleer(u: Uitslag, antwoord: object) -> Oordeel:
    """Weigert wat niet klopt: een artikel buiten de lijst, een dubbel, een zesde, en elk citaat dat niet letterlijk in de
    wettekst staat (alleen witruimte mag verschillen)."""
    rij = antwoord.get("kandidaten") if isinstance(antwoord, dict) else None
    if not isinstance(rij, list):
        return Oordeel(u, fout="antwoord volgt het schema niet")
    uit = Oordeel(u)
    lijst = {a.nummer: a for a in u.top[:KANDIDATEN]}
    for k in rij:
        if not (isinstance(k, dict) and all(isinstance(k.get(v), str) for v in _KANDIDAAT) and k["soort"] in SOORTEN and k["sterkte"] in STERKTES):
            uit.geweigerd.append("kandidaat volgt het schema niet")
            continue
        nummer = k["nummer"]
        citaten = (("bron", k["citaat_bron"], u.bron), ("doel", k["citaat_doel"], lijst.get(nummer)))
        if nummer not in lijst:
            uit.geweigerd.append(f"{nummer}: stond niet in de lijst")
        elif any(nummer == g["nummer"] for g in uit.keuzes):
            uit.geweigerd.append(f"{nummer}: dubbel")
        elif len(uit.keuzes) == MAX_KEUZES:
            uit.geweigerd.append(f"{nummer}: meer dan {MAX_KEUZES} kandidaten")
        elif fout := next((naam for naam, c, a in citaten if len(_plat(c)) < MIN_CITAAT or _plat(c) not in _plat(a.tekst)), None):
            uit.geweigerd.append(f"{nummer}: citaat uit {fout} staat niet letterlijk in de wettekst")
        else:
            uit.keuzes.append({v: k[v] for v in _KANDIDAAT})
    return uit


def _lees_antwoord(u: Uitslag, r: dict | None) -> Oordeel:
    if r is None:
        return Oordeel(u, fout="nog geen antwoord")
    if r["stop"] != "end_turn":
        return Oordeel(u, fout=f"antwoord afgebroken ({r['stop']})")
    try:
        return controleer(u, json.loads(r["tekst"]))
    except json.JSONDecodeError:
        return Oordeel(u, fout="geen geldige JSON")


STAND = "beoordeling.json"


def _sleutel(o: dict) -> str:
    return hashlib.sha256(json.dumps(o, sort_keys=True).encode()).hexdigest()


def beoordeel(db: Session, uitslagen: Sequence[Uitslag], model: str, max_usd: float, map_: Path,
              meld: Callable[[str], None] = lambda _t: None) -> tuple[list[Oordeel], float]:
    """Legt de top 30 van elke uitslag aan Claude voor. → (oordelen, kosten in $ van alle batches in `map_`).

    `STAND` in `map_` houdt de batches bij en de antwoorden per opdracht (op hash). Een ronde haalt óf een lopende batch
    op, óf verstuurt de opdrachten zonder antwoord; nooit allebei. Bij het versturen wordt de schatting geboekt (`db` is
    alleen daarvoor), bij het ophalen komt daar het werkelijke bedrag voor in de plaats."""
    if not uitslagen:
        raise GelijkenisFout("Er is niets te beoordelen.")
    import anthropic

    opdrachten = {_sleutel(o): o for o in (opdracht(u, model) for u in uitslagen)}
    pad = map_ / STAND
    stand = json.loads(pad.read_text(encoding="utf-8")) if pad.is_file() else {"batches": [], "antwoorden": {}}
    batches, antwoorden = stand["batches"], stand["antwoorden"]

    def bewaar() -> None:
        _schrijf(pad, json.dumps(stand, ensure_ascii=False, indent=1).encode())

    def trek_in() -> None:
        """De laatste batch is er nooit gekomen: weg ermee, en met het bedrag dat ervoor geboekt was."""
        if rij := db.get(LlmGebruik, batches.pop()["boeking"]):
            db.delete(rij)
            db.commit()
        bewaar()

    def client():
        if not claude.beschikbaar():
            raise claude.ClaudeFout("Claude staat uit: er is geen SYNOPTIKON_ANTHROPIC_API_KEY ingesteld.")
        return claude.client_factory(claude.settings.anthropic_api_key)

    if batches and batches[-1]["id"] == "geen":
        trek_in()
    if batches and batches[-1]["id"] is None:
        b = batches[-1]
        raise claude.ClaudeFout(
            f"Op {b['gestart']} is het versturen van {len(b['vragen'])} opdrachten onderbroken; onbekend is of die batch bestaat. "
            f"Kijk in de Claude Console onder Batches of er toen een is gemaakt. Zo ja, zet zijn id bij de laatste batch in {pad} "
            f"(\"id\": \"msgbatch_…\"); zo nee, zet daar \"id\": \"geen\". Geef daarna dezelfde opdracht nog eens.")

    try:
        if batches and batches[-1]["usd"] is None:
            meld(f"Batch {batches[-1]['id']} van een eerdere ronde wordt eerst opgehaald; er gaat nu niets nieuws naar Claude.")
            api = client()
        elif open_ := [k for k in opdrachten if k not in antwoorden]:
            geschat, besteed = schat(model, [opdrachten[k] for k in open_]), sum(b["usd"] for b in batches)
            meld(f"{len(open_)} opdrachten voor {model}: hooguit ${geschat:.2f}" + (f", na ${besteed:.2f} in eerdere batches" if batches else ""))
            if not besteed + geschat <= max_usd:  # zo valt ook NaN af
                raise claude.ClaudeFout(f"Geschatte kosten ${besteed + geschat:.2f} liggen boven het plafond van ${max_usd:.2f}; er is niets verstuurd.")
            claude.controleer_budget(db, None)
            if geschat > (over := claude.budget_over(db)):
                raise claude.ClaudeFout(f"Geschatte kosten ${geschat:.2f} passen niet in wat er van het maandbudget over is (${over:.2f}).")
            api = client()
            boeking = LlmGebruik(doel="gelijkenis", model=model, usd=geschat)
            db.add(boeking)
            db.commit()
            batches.append({"id": None, "gestart": datetime.now(timezone.utc).isoformat(timespec="seconds"), "model": model,
                            "vragen": open_, "geschat": geschat, "boeking": boeking.id, "usd": None})
            bewaar()  # vóór het versturen: een onderbreking hierna valt de volgende keer op
            try:
                # Geen nieuwe poging door de SDK: na een time-out kan de batch er al zijn.
                batch = api.with_options(max_retries=0).messages.batches.create(
                    requests=[{"custom_id": f"v{i}", "params": opdrachten[k]} for i, k in enumerate(open_)])
            except anthropic.APIStatusError as e:
                if e.status_code < 500 and e.status_code != 408:  # geweigerd, dus zeker geen batch
                    trek_in()
                raise
            batches[-1]["id"] = batch.id
            bewaar()
        if batches and batches[-1]["usd"] is None:
            _haal_op(db, api, batches[-1], antwoorden, meld)
            bewaar()
    except anthropic.APIError as e:
        raise claude.ClaudeFout(f"De Batch API gaf een fout: {e}") from e
    if rest := sum(k not in antwoorden for k in opdrachten):
        meld(f"{rest} van {len(opdrachten)} opdrachten hebben nog geen antwoord. Geef dezelfde opdracht nog eens om alleen die te versturen; "
             "de kosten tot nu toe tellen mee voor --max-usd.")
    return [_lees_antwoord(u, antwoorden.get(_sleutel(opdracht(u, model)))) for u in uitslagen], sum(b["usd"] for b in batches)


def _haal_op(db: Session, api, batch: dict, antwoorden: dict, meld: Callable[[str], None]) -> None:
    """Wacht op de batch, bewaart de geslaagde antwoorden en zet het werkelijke bedrag op de plaats van de schatting."""
    while api.messages.batches.retrieve(batch["id"]).processing_status != "ended":
        meld(f"Batch {batch['id']} loopt nog")
        wacht(WACHT)
    mislukt: Counter[str] = Counter()
    t_in = t_uit = 0
    for r in api.messages.batches.results(batch["id"]):
        if r.result.type != "succeeded":  # errored, expired, canceled: niet berekend en niet bewaard
            mislukt[r.result.type] += 1
            continue
        m = r.result.message
        t_in += m.usage.input_tokens or 0
        t_uit += m.usage.output_tokens or 0
        antwoorden[batch["vragen"][int(r.custom_id[1:])]] = {"stop": m.stop_reason, "tekst": "".join(b.text for b in m.content if b.type == "text")}
    if mislukt:
        meld(f"{mislukt.total()} van {len(batch['vragen'])} opdrachten mislukt: " + ", ".join(f"{n} {soort}" for soort, n in mislukt.items()))
    # De rij bijwerken in plaats van een nieuwe boeken: ook wie dit na een onderbreking overdoet, boekt niet dubbel.
    rij = db.get(LlmGebruik, batch["boeking"])
    if rij is None:
        rij = LlmGebruik(doel="gelijkenis", model=batch["model"])
        db.add(rij)
    rij.tokens_in, rij.tokens_uit = t_in, t_uit
    rij.usd = batch["usd"] = claude.kosten(batch["model"], t_in, t_uit) * BATCHKORTING
    db.commit()


def rapport_oordelen(van: str, naar: str, oordelen: Sequence[Oordeel], naam: str = "rapporteren") -> str:
    """Hoe vaak Claude een goed antwoord aanwees, naast hoe vaak dat kon (een goed antwoord in de top 30)."""
    goed = [o for o in oordelen if o.fout is None]

    def raak(sterk: bool) -> int:
        return sum(any(k["nummer"] in o.uitslag.paar.doelen and (k["sterkte"] == "sterk" or not sterk) for k in o.keuzes) for o in goed)

    return "\n".join([
        f"{van} → {naar}, beoordeeld ({naam})",
        f"  {len(goed)} van {len(oordelen)} paren met een bruikbaar antwoord; bij {sum(not o.keuzes and not o.geweigerd for o in goed)} geen kandidaat",
        f"  goed antwoord aangewezen: {raak(False)} (sterk: {raak(True)}); mogelijk was {sum(o.uitslag.rang <= KANDIDATEN for o in goed)}",
        f"  {sum(len(o.keuzes) for o in goed)} kandidaten overgenomen, {sum(len(o.geweigerd) for o in goed)} geweigerd",
    ])


def schrijf_oordelen(pad: Path, oordelen: Sequence[Oordeel]) -> None:
    rij = [{"thema": o.uitslag.paar.thema, "van": o.uitslag.bron.citeer, "naar": o.uitslag.paar.naar, "rang_zoeker": o.uitslag.rang,
            "goed": sorted(o.uitslag.paar.doelen), "kandidaten": o.keuzes, "geweigerd": o.geweigerd, "fout": o.fout} for o in oordelen]
    _schrijf(pad, json.dumps(rij, ensure_ascii=False, indent=1).encode())


# --- blinde toets ---------------------------------------------------------------------------------------------------

BLIND, BLIND_ANTWOORDEN = "blind.csv", "blind-antwoorden.csv"


def controleer_blind_pad(map_: Path) -> None:
    """Een ingevulde toets mag niet verdwijnen onder een nieuwe."""
    for naam in (BLIND, BLIND_ANTWOORDEN):
        if (map_ / naam).exists():
            raise GelijkenisFout(f"{map_ / naam} bestaat al; kies een andere map of haal het bestand weg.")


def schrijf_blind(map_: Path, aantal: int, uitslagen: Sequence[Uitslag], tabel: Iterable[Toetspaar],
                  corpora: dict[str, list[Artikel]], oordelen: Sequence[Oordeel] | None = None, zaad: int = 299) -> None:
    """Een toets om zelf te maken: `aantal` paren, waarvan een vijfde bewust fout, en het antwoordblad apart.

    De voorstellen zijn de keuzes van Claude, of zonder beoordeling de eerste treffers van de zoeker. Een bewust fout
    paar is een willekeurig artikel buiten de top van de zoeker en buiten de correspondentietabel. `tabel`: de toetsparen
    van alle thema's, ook die van het insteldeel."""
    controleer_blind_pad(map_)
    goed: dict[tuple[str, str, str], set[str]] = {}
    for p in tabel:
        for nummer in p.bronnen:
            goed.setdefault((p.van, p.naar, nummer), set()).update(p.doelen)

    def in_tabel(b: Artikel, a: Artikel) -> bool:
        return a.nummer in goed.get((b.stelsel, a.stelsel, b.nummer), ())

    toeval = random.Random(zaad)
    fout_aantal = round(aantal / 5)
    if oordelen is None:
        per_vraag = [(u, u.top[:MAX_KEUZES]) for u in uitslagen]
    else:
        per_vraag = [(o.uitslag, [a for k in o.keuzes for a in o.uitslag.top if a.nummer == k["nummer"]]) for o in oordelen]
    toeval.shuffle(per_vraag)
    # Eerst van elke vraag het beste voorstel, dan het tweede, enzovoort: zo komen er zo veel mogelijk vragen in.
    voorstellen = [(u, ks[i]) for i in range(MAX_KEUZES) for u, ks in per_vraag if i < len(ks)]
    gekozen = list(dict.fromkeys((u.bron, a) for u, a in voorstellen))[:aantal - fout_aantal]
    if len(gekozen) < aantal - fout_aantal:
        raise GelijkenisFout(f"Te weinig voorstellen voor een toets van {aantal}: {len(gekozen)} in plaats van {aantal - fout_aantal}.")

    gebruikt = {b for b, _a in gekozen}
    vragen = sorted((u for u, _ks in per_vraag), key=lambda u: u.bron in gebruikt)  # liefst een vraag die er nog niet in zit
    fout: dict[tuple[Artikel, Artikel], None] = {}
    for u in vragen * fout_aantal:
        if len(fout) == fout_aantal:
            break
        if rest := [a for a in corpora[u.paar.naar] if a not in u.top and not in_tabel(u.bron, a) and (u.bron, a) not in fout]:
            fout[(u.bron, toeval.choice(rest))] = None
    if len(fout) < fout_aantal:
        raise GelijkenisFout("Het corpus is te klein om bewust foute paren te kiezen.")
    rijen = [(b, a, "voorstel") for b, a in gekozen] + [(b, a, "bewust fout") for b, a in fout]
    toeval.shuffle(rijen)

    map_.mkdir(parents=True, exist_ok=True)
    # utf-8-sig: zo leest ook Excel de accenten goed
    with (map_ / BLIND).open("x", encoding="utf-8-sig", newline="") as f, (map_ / BLIND_ANTWOORDEN).open("x", encoding="utf-8-sig", newline="") as g:
        toets, blad = csv.writer(f), csv.writer(g)
        toets.writerow(["nr", "artikel", "tekst", "tegenhanger", "tekst tegenhanger", "oordeel", "opmerking"])
        blad.writerow(["nr", "artikel", "tegenhanger", "soort", "in correspondentietabel"])
        for nr, (b, a, soort) in enumerate(rijen, 1):
            toets.writerow([nr, b.citeer, b.invoer, a.citeer, a.invoer, "", ""])
            blad.writerow([nr, b.citeer, a.citeer, soort, "ja" if in_tabel(b, a) else "nee"])


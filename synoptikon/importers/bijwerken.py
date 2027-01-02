"""`synoptikon bijwerken`: alle wetteksten actueel houden, beleefd en in kleine porties.

Loopt de bronnen af en vergelijkt per wet de bron met wat er in de database staat:

* `register`: elke regel van `register.WETTEN` (ook die uit `register_<regio>.py`), via `register.haal_op`; FR-regels
  gaan mee met `fr`. Een nieuwe stand wordt een nieuwe versie (de oude blijft), en waar het register dat aangeeft
  wordt de systematiek aangevuld.
* `de`: alle wetten van gesetze-im-internet.de buiten het register. Met conditional GET: een ongewijzigde wet kost één
  304 en geen download.
* `nl`: alle geldende wetten, rijkswetten en AMvB's uit het BWB (SRU-lijst met de datum van de geldende toestand); een
  wet wordt alleen opgehaald als die datum verschilt van de opgeslagen versie.
* `nl-verdragen`: de geldende verdragen uit de BWBV-reeks, met elke taalversie als eigen Wettekst onder stelsel NL,
  op dezelfde dag als de NL-wetten (`--deel`).
* `partijen`: partijen en voorbehouden bij de BWBV- en HCCH-verdragen die in de database staan, op dezelfde dag als
  `nl-verdragen` (`--deel`).
* `mtdsg`: de VN-verdragen neergelegd bij de Secretaris-Generaal (stelsel UN, `mtdsg.importeer`), één dag in de `--deel`-cyclus
  (sleutel `UN:mtdsg`), vóór `aanvullen`. Bestaande verdragen worden bijgewerkt op titel en versie; geen hele lijst per nacht.
* `pl`: alle geldende ustawy uit de ELI-API van de Sejm (PL). Eerst de metadata: alleen een nieuwe tekst jednolity
  wordt als pdf gedownload. Lege of te grote pdf's komen in `ZonderTekst` en worden niet elke week opnieuw geprobeerd.
  De kernwetten staan in het register.
* `fr`: eerst de dagelijkse aanvullingen van de LEGI-dump (`legi_dump`), dan de register-codes en, als de dump met
  `--alle` is opgehaald, alle andere codes.
* `eu-catalogus`: de catalogus uit Cellar (`eu.werk_catalogus_bij`), één keer per week (deel 1),
  of meteen als de opgeslagen catalogus van vóór `cellar.DATUMS_SINDS` is.
* `eu`: nieuwe handelingen en nieuwe consolidaties; ongewijzigde handelingen kosten geen verzoek.
* `find-case-law`: uitspraken van Find Case Law (VK) zodra het register de vergunning voor computationele analyse als
  `open` heeft (`mag_importeren`); zolang de bron op `vergunning` staat, wordt hij stil overgeslagen en doet hij geen
  enkel verzoek.
* `aanvullen`: als laatste, met de tijd die over is: wetten die het officiële register als geldend geeft en die nog
  ontbreken (de stelsels in `AANVULLEN_STELSELS`, wat het verst achterloopt eerst), één voor één en per wet opgeslagen, tot 15 minuten vóór `--max-minuten`.
  Elk stelsel krijgt beurten van `AANVULLEN_BEURT_MIN` minuten, zodat één groot stelsel de andere niet nachtenlang tegenhoudt.
  CZ, EE en LU halen ook opgeslagen wetten opnieuw op zodra er een andere versie geldt (#303, #468).
  Een wet die drie nachten mislukt komt met de reden in `ZonderTekst` (#275).

Opgeslagen wordt alleen wat echt veranderd is: niet de versie alleen, maar de hash over de artikelen
(`store.inhoud_hash`). Gelijke hash = alleen `gecontroleerd` bijwerken. De bulk (alle wetten van een bron) wordt in
place bijgewerkt (`store.werk_bij`), artikel voor artikel.

`--deel 3/7` neemt een vast zevende van elke bron: de verdeling volgt uit een hash van de sleutel, dus elke wet komt
één keer per week aan de beurt, altijd op dezelfde dag. De ronde stopt netjes bij `--max-minuten`, bij te weinig
schijfruimte of geheugen (`ruimte.py`); wat niet aan de beurt kwam, komt de volgende week. Een wet die nog helemaal niet
in de database staat (`Taak.ontbreekt`), is elke nacht aan de beurt: anders blijft een deel dat één keer mislukte een week
lang (of langer) een gat in de dekking. Per bron (en stelsel) komt één regel in de tabel `bijwerking`, met de duur.

Met `apart` (zo draait `synoptikon bijwerken` als er meer dan één bron is) loopt elke bron in een eigen subproces met
een eigen geheugengrens (`SYNOPTIKON_GEHEUGEN_PER_BRON_MB`, standaard 1536). Een bron die volloopt of afbreekt kost
dan alleen zichzelf; de ronde gaat verder met de volgende bron (#70, na de ronde van 09-12-2026).

Plafond: staat er meer dan `SYNOPTIKON_PLAFOND_GB` (standaard 40) in de datamap, dan worden er geen nieuwe wetten uit
volledige registers meer opgehaald (kern en bestaande wetten wel); daarvoor is eerst een besluit nodig (S-004).
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import multiprocessing
import os
import resource
import sys
import time
from collections import deque
from collections.abc import Callable, Iterable, Iterator
from contextlib import nullcontext
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

import httpx
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, sessionmaker

from ..config import settings
from ..models import Bijwerking, Dekking, Uitspraak, Wettekst, ZonderTekst, now
from . import BronVol, Geparseerd, ImportOvergeslagen, http, register, ruimte, store
from .ruimte import Stop

Melder = Callable[[str], None]
BRONNEN = ("register", "fr", "de", "nl", "nl-verdragen", "partijen", "pl", "eu-catalogus", "eu", "find-case-law", "insc", "zacc", "nzsc", "mtdsg", "aanvullen")
AANVULLEN_STELSELS = ("CL", "AT", "DK", "CH", "NO", "HK", "QC", "ES", "CA", "TR", "SE", "JP", "AU", "CZ",
                      "ES-CT", "ES-AR", "ES-NC", "ES-PV", "ES-GA", "ES-IB", "IT", "BR", "EN", "SC", "GB-NIR", "EE", "FI", "LU", "LT", "ID", "IE", "MT", "MN", "LI", "GE",
                      "AU-QLD", "AU-TAS", "AU-WA", "AU-NT", "AU-SA", "US-TX", "US-MN", "US-WA", "US-SC", "US-PA", "US-SD", "RS", "US-CT", "US-DE", "US-IA", "US-ND", "US-WV", "BS", "TO", "MH", "MX", "QA", "FJ")  # wat aangevuld wordt; de volgorde bepaalt `_aanvul_volgorde`
# CL staat vooraan: daar zijn hoogstens 500 verzoeken per dag, dus het kost per nacht weinig tijd maar wel meerdere nachten (#372).
# RO staat er niet in (#468): legislatie.just.ro behoudt zich in robots.txt rechten voor (use=reference), weigerde op
# 21 en 23-12-2026 onze verzoeken, en de open webservice geeft alleen de oorspronkelijke tekst, niet de geldende.
# ID (#469): van 166 bewaarde pdf's gaven er 138 bruikbare tekst (83 %, grens 80 %, #278; 26-12-2026, geen aselecte steekproef).
# De rest komt met de reden in `ZonderTekst`; er is geen OCR.
AANVULLEN_POGINGEN = 3  # nachten dat een wet mag mislukken voor ze in ZonderTekst komt
AANVULLEN_BEURT_MIN = 20  # zo lang achter elkaar aan één stelsel, dan het volgende; wie niet klaar is, komt weer achteraan
AANVULLEN_MARGE_MIN = 15  # aanvullen stopt zoveel minuten vóór het einde van de ronde
ES_VERVERSEN_DAGEN = 7  # zo vaak worden aangevulde Spaanse wetten opnieuw gelezen; zie `_es_verouderd`
AANVULLEN_VERVERSEN_DAGEN = 30  # in zoveel nachten komt elke aangevulde wet weer langs; zie `_oudste_eerst`
AANVULLEN_NETFOUTEN = 5  # zoveel netwerkfouten op rij: de bron ligt eruit, door naar het volgende stelsel


@dataclass
class Taak:
    sleutel: str  # voor de verdeling over de week, bijv. "DE:bgb"
    stelsel: str
    wet_id: str
    # (g, taal) als de taal pas bij het ophalen blijkt; een lijst als één ophaalactie meerdere versies tegelijk geeft (verdragen)
    ophalen: Callable[[], Geparseerd | tuple[Geparseerd, str] | list[tuple[Geparseerd, str]] | None]
    wet: Callable[[Geparseerd, Wettekst | None], str | None] = lambda g, b: None
    kern: bool = False
    historie: bool = False  # nieuwe stand = nieuwe rij (register) in plaats van in place (bulk)
    taal: str | None = None
    conditioneel: bool = False  # conditional GET als de wet er al is
    actueel: bool = False  # de lijst van de bron zegt al dat de opgeslagen versie de geldende is: niets ophalen
    ontbreekt: bool = False  # nog niet in de database: aan de beurt in elk deel, niet alleen op de eigen dag
    systematiek: bool = False
    titel_alleen: bool = False  # de bron geeft soms alleen een titel: dat vastleggen (ZonderTekst) in plaats van blijven missen


@dataclass
class Telling:
    bron: str
    stelsel: str | None
    gecontroleerd: int = 0
    gewijzigd: int = 0
    nieuw: int = 0
    fouten: int = 0
    meldingen: list[str] = field(default_factory=list)

    def tekst(self) -> str:
        return f"{self.gecontroleerd} gecontroleerd, {self.gewijzigd} gewijzigd, {self.nieuw} nieuw, {self.fouten} fouten"


def _kort(e: BaseException) -> str:
    """Eerste regel van de fout (SQLAlchemy plakt de hele SQL erachter)."""
    return f"{type(e).__name__}: {str(e).splitlines()[0] if str(e) else ''}"[:240]


def deel_van(sleutel: str, n: int) -> int:
    """1…n, deterministisch (sha1, niet Pythons hash(), die per proces verschilt)."""
    return int(hashlib.sha1(sleutel.encode()).hexdigest()[:8], 16) % n + 1


def lees_deel(tekst: str | None) -> tuple[int, int] | None:
    if not tekst:
        return None
    k, _, n = tekst.partition("/")
    k, n = int(k), int(n or 7)
    if not 1 <= k <= n:
        raise ValueError(f"--deel {tekst}: verwacht k/n met 1 ≤ k ≤ n")
    return k, n


class Ronde:
    def __init__(self, fabriek: sessionmaker[Session], *, bronnen: list[str] | None = None, stelsels: list[str] | None = None,
                 deel: tuple[int, int] | None = None, droog: bool = False, max_minuten: float | None = None,
                 limiet: int | None = None, melder: Melder = print, apart: bool = False) -> None:
        self.fabriek = fabriek
        self.bronnen = [b for b in BRONNEN if not bronnen or b in bronnen]
        self.stelsels = {s.upper() for s in stelsels} if stelsels else None
        self.deel = deel
        self.droog = droog
        self.einde = time.monotonic() + max_minuten * 60 if max_minuten else None
        # `register` is de eerste bron; nieuwe wetten daaruit krijgen hooguit de helft van de tijd, anders komen de andere bronnen
        # na een grote uitbreiding nachtenlang niet aan de beurt. Wat blijft liggen, gaat de volgende nacht weer voorop.
        self.nieuw_tot = time.monotonic() + max_minuten * 30 if max_minuten and len(self.bronnen) > 1 else None
        self.limiet = limiet
        self.meld = melder
        self.tellingen: list[Telling] = []
        self.gestopt: str | None = None
        self.apart = apart
        self.boven_plafond = False
        self.rest: dict[str, int] = {}  # aanvullen: nog te gaan per stelsel

    # --- verdeling en bewaking ------------------------------------------------------------

    def wil(self, stelsel: str) -> bool:
        return self.stelsels is None or stelsel.upper() in self.stelsels

    def aan_de_beurt(self, sleutel: str) -> bool:
        return self.deel is None or deel_van(sleutel, self.deel[1]) == self.deel[0]

    def bewaak(self) -> None:
        if self.einde and time.monotonic() > self.einde:
            raise Stop("tijd op (--max-minuten)")
        ruimte.controleer()

    # --- één wet --------------------------------------------------------------------------

    def _bestaand(self, s: Session, stelsel: str, wet_id: str) -> Wettekst | None:
        return s.scalars(select(Wettekst).where(Wettekst.stelsel_code == stelsel, Wettekst.wet_id == wet_id)
                         .order_by(Wettekst.opgehaald.desc(), Wettekst.id.desc())).first()

    def verwerk(self, taak: Taak, t: Telling) -> str:
        """'nieuw' · 'gewijzigd' · 'ongewijzigd' · 'leeg' (bron gaf niets) · 'droog'."""
        with self.fabriek() as s:
            bestaand = self._bestaand(s, taak.stelsel, taak.wet_id)
            if self.droog:
                return "droog"
            cond = http.conditioneel() if taak.conditioneel and bestaand is not None else nullcontext()
            try:
                with cond as c:
                    uit = taak.ophalen()
            except http.Ongewijzigd:
                bestaand.gecontroleerd = now()
                s.commit()
                return "ongewijzigd"
            if isinstance(uit, list):
                return self._verwerk_meerdere(s, taak, uit)
            g, taal = uit if isinstance(uit, tuple) else (uit, taak.taal)
            if g is None or not g.artikelen:
                if g is not None and taak.titel_alleen and bestaand is None:
                    s.merge(ZonderTekst(stelsel_code=taak.stelsel, wet_id=taak.wet_id, titel=g.titel[:300], gezien=now()))
                    s.commit()
                return "leeg"
            if taak.titel_alleen and (leeg := s.get(ZonderTekst, (taak.stelsel, taak.wet_id))):
                s.delete(leeg)  # de bron heeft de tekst alsnog
            if g.wet_id != taak.wet_id:  # de importer bepaalt het id (bijv. normalisatie van een URN)
                bestaand = self._bestaand(s, taak.stelsel, g.wet_id)
            uitkomst, w = vergelijk(s, taak.stelsel, g, taak.wet(g, bestaand), bestaand, kern=taak.kern, historie=taak.historie, taal=taal)
            # CZ komt alleen bij een nieuwe versie of een oud adres terug; ook dan herbouwen (bereiken in čl.)
            if taak.systematiek and (uitkomst != "ongewijzigd" or taak.stelsel == "CZ") and w is not None:
                from ..services.systematiek import bouw_uit_wettekst
                bouw_uit_wettekst(s, w)
            s.commit()
            if c is not None:
                http.bevestig(c)
            if uitkomst != "ongewijzigd":
                self.meld(f"  {taak.stelsel} {taak.wet_id}: {uitkomst} ({g.versie}, {len(g.artikelen)} artikelen)")
            return uitkomst

    def _verwerk_meerdere(self, s: Session, taak: Taak, versies: list[tuple[Geparseerd, str]]) -> str:
        """Meerdere taalversies uit één ophaalactie (verdragen): elk opslaan met eigen wet_id en taal."""
        uitkomsten = []
        for g, taal in versies:
            if not g.artikelen:
                continue
            bestaand = self._bestaand(s, taak.stelsel, g.wet_id)
            uitkomst, _w = vergelijk(s, taak.stelsel, g, taak.wet(g, bestaand), bestaand, kern=taak.kern,
                                     historie=taak.historie, taal=taal)
            uitkomsten.append(uitkomst)
            if uitkomst != "ongewijzigd":
                self.meld(f"  {taak.stelsel} {g.wet_id}: {uitkomst} ({g.versie}, {len(g.artikelen)} artikelen)")
        if not uitkomsten:
            return "leeg"
        if taak.titel_alleen and (leeg := s.get(ZonderTekst, (taak.stelsel, taak.wet_id))):
            s.delete(leeg)  # de bron heeft de tekst alsnog
        s.commit()
        return "nieuw" if "nieuw" in uitkomsten else "gewijzigd" if "gewijzigd" in uitkomsten else "ongewijzigd"

    def _markeer_actueel(self, stelsel: str, wet_ids: list[str]) -> None:
        if self.droog or not wet_ids:
            return
        with self.fabriek() as s:
            if stelsel == "NL":  # de taalversies van een verdrag (BWBV….en) zijn mee gecontroleerd
                gevraagd = set(wet_ids)
                wet_ids = wet_ids + [w for w in s.scalars(select(Wettekst.wet_id).where(
                    Wettekst.stelsel_code == "NL", Wettekst.wet_id.like("BWBV%.%"))) if w.split(".")[0] in gevraagd]
            for i in range(0, len(wet_ids), 500):
                s.execute(update(Wettekst).where(Wettekst.stelsel_code == stelsel, Wettekst.wet_id.in_(wet_ids[i:i + 500]))
                          .values(gecontroleerd=now()))
            s.commit()

    # --- een bron -------------------------------------------------------------------------

    def _bron(self, naam: str, taken: Iterator[Taak]) -> None:
        tellingen: dict[str | None, Telling] = {}
        begin = time.time()
        actueel: dict[str, list[str]] = {}
        n = 0
        gestopt = None

        def telling(stelsel: str | None) -> Telling:
            if stelsel not in tellingen:
                tellingen[stelsel] = Telling(naam, stelsel)
            return tellingen[stelsel]

        try:
            for taak in taken:
                if not self.wil(taak.stelsel) or not (taak.ontbreekt or self.aan_de_beurt(taak.sleutel)):
                    continue
                t = telling(taak.stelsel)
                if taak.actueel:
                    t.gecontroleerd += 1
                    actueel.setdefault(taak.stelsel, []).append(taak.wet_id)
                    continue
                if taak.ontbreekt and not taak.kern and self.boven_plafond:
                    t.meldingen.append(f"plafond: {taak.wet_id} niet opgehaald")
                    continue
                if taak.ontbreekt and naam == "register" and self.nieuw_tot and time.monotonic() > self.nieuw_tot:
                    t.meldingen.append(f"volgende nacht: {taak.wet_id}")
                    continue
                if self.limiet and n >= self.limiet:
                    break
                self.bewaak()
                n += 1
                try:
                    uitkomst = self.verwerk(taak, t)
                except (Stop, KeyboardInterrupt):
                    raise
                except (ImportOvergeslagen, BronVol) as e:  # een volle daglimiet is geen fout
                    t.meldingen.append(f"overgeslagen: {e}"[:300])
                    continue
                except Exception as e:  # netwerk, parser: melden en door
                    t.fouten += 1
                    t.meldingen.append(f"{taak.wet_id}: {_kort(e)}"[:300])
                    self.meld(f"  FOUT {taak.stelsel} {taak.wet_id}: {_kort(e)}"[:300])
                    continue
                t.gecontroleerd += 1
                if uitkomst == "nieuw":
                    t.nieuw += 1
                elif uitkomst == "gewijzigd":
                    t.gewijzigd += 1
                if n % 50 == 0:
                    http.bewaar()
                    self.meld(f"{naam}: {n} opgehaald · {sum(x.gecontroleerd for x in tellingen.values())} gecontroleerd · {time.time() - begin:.0f}s")
        except Stop as e:
            gestopt = str(e)
        except Exception as e:  # de lijst van de bron zelf is niet op te halen
            telling(None).fouten += 1
            telling(None).meldingen.append(f"{_kort(e)}"[:300])
            self.meld(f"FOUT {naam}: {_kort(e)}"[:300])
        finally:
            http.bewaar()
            for stelsel, ids in actueel.items():
                self._markeer_actueel(stelsel, ids)
        duur = time.time() - begin
        if gestopt:
            telling(next(iter(tellingen), None)).meldingen.insert(0, f"gestopt: {gestopt}")
        for t in tellingen.values():
            if naam == "aanvullen" and t.stelsel in self.rest:
                t.meldingen.append(f"nog te gaan: {self.rest[t.stelsel]}")
            self.tellingen.append(t)
            self.meld(f"{naam} {t.stelsel or ''}: {t.tekst()}" + (f" · {t.meldingen[0]}" if t.meldingen else ""))
            if not self.droog:
                with self.fabriek() as s:
                    s.add(Bijwerking(bron=naam, stelsel=t.stelsel, gecontroleerd=t.gecontroleerd, gewijzigd=t.gewijzigd, nieuw=t.nieuw,
                                     fouten=t.fouten, duur=round(duur, 1), melding="\n".join(t.meldingen[:8]) or None))
                    s.commit()
        if gestopt:
            raise Stop(gestopt)

    def draai(self) -> list[Telling]:
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        with open(settings.data_dir / ".bijwerken.lock", "w") as slot:
            try:
                fcntl.flock(slot, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                self.gestopt = "er loopt al een bijwerkronde"
                self.meld(self.gestopt)
                return []
            try:
                ruimte.controleer()
                gb = ruimte.data_gb()
                self.boven_plafond = gb > settings.plafond_gb
                if self.boven_plafond:
                    self.meld(f"plafond: {gb:.1f} GB in de datamap, boven {settings.plafond_gb:g} GB; geen nieuwe wetten uit volledige registers")
                for naam in self.bronnen:
                    self.meld(f"— {naam}" + (f" (deel {self.deel[0]}/{self.deel[1]})" if self.deel else ""))
                    if self.apart:
                        self.bewaak()  # tijd en schijf; het geheugen van de vorige bron is met haar proces vrijgegeven
                        self._bron_apart(naam)
                    else:
                        self._bron(naam, BRON_TAKEN[naam](self))
            except Stop as e:
                self.gestopt = str(e)
                self.meld(f"gestopt: {e}")
        return self.tellingen


    def _bron_apart(self, naam: str) -> None:
        """Eén bron in een eigen proces (fork) met een eigen geheugengrens. Wat het kind telt, komt via een pipe terug;
        stopt het kind zonder antwoord (geheugen, crash), dan komt dat als fout van deze bron in `bijwerking`."""
        ctx = multiprocessing.get_context("fork")
        lezer, schrijver = ctx.Pipe(duplex=False)
        begin = time.time()
        p = ctx.Process(target=self._kind, args=(naam, schrijver), name=f"bijwerken-{naam}")
        p.start()
        schrijver.close()
        uit = None
        try:
            uit = lezer.recv()
        except EOFError:
            pass
        p.join()
        if uit is None:  # geen antwoord: hard gestopt (OOM-killer, crash)
            reden = f"proces gestopt zonder uitkomst (exitcode {p.exitcode}), waarschijnlijk geheugen"
            self.meld(f"FOUT {naam}: {reden}")
            self.tellingen.append(Telling(naam, None, fouten=1, meldingen=[reden]))
            if not self.droog:
                with self.fabriek() as s:
                    s.add(Bijwerking(bron=naam, fouten=1, duur=round(time.time() - begin, 1), melding=reden))
                    s.commit()
            return
        tellingen, gestopt = uit
        self.tellingen.extend(tellingen)
        if gestopt and "geheugen" not in gestopt:
            raise Stop(gestopt)  # tijd of schijf: dat geldt ook voor de volgende bronnen

    def _kind(self, naam: str, schrijver) -> None:
        """In het subproces: geheugengrens zetten, eigen databaseverbindingen, de bron draaien, tellingen terugsturen."""
        try:
            grens = settings.geheugen_per_bron_mb * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_DATA, (grens, grens))
            if (bind := self.fabriek.kw.get("bind")) is not None:
                bind.dispose(close=False)  # de verbindingen van de ouder niet delen
            self.tellingen = []
            gestopt = None
            try:
                self._bron(naam, BRON_TAKEN[naam](self))  # een MemoryError telt daar als fout van één wet
            except Stop as e:
                gestopt = str(e)
            except Exception as e:  # buiten _bron (bijv. bij het maken van de taken): als fout van deze bron melden
                self.meld(f"FOUT {naam}: {_kort(e)}")
                self.tellingen.append(Telling(naam, None, fouten=1, meldingen=[_kort(e)]))
                if not self.droog:
                    with self.fabriek() as s:
                        s.add(Bijwerking(bron=naam, fouten=1, melding=_kort(e)))
                        s.commit()
            schrijver.send((self.tellingen, gestopt))
        finally:
            sys.stdout.flush()
            os._exit(0)  # geen atexit-handlers of pytest-afsluiting van de ouder in het kind


def vergelijk(s: Session, stelsel: str, g: Geparseerd, wet: str | None, bestaand: Wettekst | None, *, kern: bool, historie: bool,
              taal: str | None = None) -> tuple[str, Wettekst | None]:
    """Slaat `g` alleen op als de artikelen echt verschillen van de laatst opgeslagen stand."""
    if bestaand is None:
        return "nieuw", store.sla_op(s, stelsel, g, wet, taal=taal, kern=kern, vervang=not historie)
    if bestaand.hash is None:  # rij van vóór de hash: eenmalig uit de database berekenen
        bestaand.hash, bestaand.aantal, bestaand.grootte = store.db_hash(s, bestaand.id)
    if store.inhoud_hash(g.artikelen) == bestaand.hash:
        bestaand.gecontroleerd = now()
        if g.voorbehoud:  # noemt tot wanneer de tekst is bijgewerkt, ook als de tekst zelf niet veranderde
            bestaand.voorbehoud, bestaand.versie = g.voorbehoud, g.versie
        if stelsel in AANVULLEN_STELSELS:  # andere versiedatum, zelfde tekst: vastleggen, anders morgen weer opgehaald
            bestaand.versie, bestaand.bron_url = g.versie, g.bron_url
        return "ongewijzigd", bestaand
    if historie and g.versie != bestaand.versie:
        return "gewijzigd", store.sla_op(s, stelsel, g, wet, taal=taal, kern=kern)
    return "gewijzigd", store.werk_bij(s, bestaand, g, wet)


# --- de bronnen ---------------------------------------------------------------------------

def _aanwezig(r: Ronde, stelsel: str | None = None) -> set[tuple[str, str]]:
    """(stelsel, wet_id) van wat er al staat, om ontbrekende wetten elke nacht aan de beurt te laten komen."""
    q = select(Wettekst.stelsel_code, Wettekst.wet_id)
    with r.fabriek() as s:
        return set(s.execute(q.where(Wettekst.stelsel_code == stelsel) if stelsel else q).all())


def _laatste_versies(r: Ronde, stelsel: str) -> dict[str, str]:
    """De versie van de nieuwste opgeslagen wettekst per wet, zoals `_bestaand` die ook kiest."""
    with r.fabriek() as s:
        rijen = s.execute(select(Wettekst.wet_id, Wettekst.versie).where(Wettekst.stelsel_code == stelsel)
                          .order_by(Wettekst.opgehaald.desc(), Wettekst.id.desc())).all()
    uit: dict[str, str] = {}
    for wet_id, versie in rijen:
        uit.setdefault(wet_id, versie)
    return uit


def _cz_opgeslagen(r: Ronde) -> dict[str, tuple[str, str | None]]:
    """wet_id → (versie, adres) van de nieuwste opgeslagen CZ-wettekst, zoals `_bestaand` die kiest."""
    with r.fabriek() as s:
        rijen = s.execute(select(Wettekst.wet_id, Wettekst.versie, Wettekst.bron_url).where(Wettekst.stelsel_code == "CZ")
                          .order_by(Wettekst.opgehaald.desc(), Wettekst.id.desc())).all()
    uit: dict[str, tuple[str, str | None]] = {}
    for wet_id, versie, url in rijen:
        uit.setdefault(wet_id, (versie, url))
    return uit


def _cz_verouderd(r: Ronde, ids: Iterable[str]) -> set[str]:
    """Van de opgeslagen CZ-wetten in `ids` die waarvan inmiddels een andere versie geldt."""
    from . import esbirka

    opgeslagen, index = _cz_opgeslagen(r), esbirka.versies()
    return {i for i in ids if i in opgeslagen and (datum := esbirka.kies_datum(index.get(i, []), ingegaan=True))
            and not esbirka.is_actueel(i, datum, *opgeslagen[i])}


def _no_verouderd(r: Ronde, ids: Iterable[str]) -> set[str]:
    """Van de opgeslagen Noorse wetten in `ids` die met een oudere lezer zijn gelezen of waarvan de dataset een andere
    versie geeft. Kost geen verzoeken: de dataset met alle wetten is één download."""
    from . import lovdata

    ids = set(ids)
    with r.fabriek() as s:
        rijen = s.execute(select(Wettekst.wet_id, Wettekst.versie, func.coalesce(Wettekst.gecontroleerd, Wettekst.opgehaald))
                          .where(Wettekst.stelsel_code == "NO").order_by(Wettekst.opgehaald, Wettekst.id)).all()
    nieuwste = {wet_id: (versie, gezien) for wet_id, versie, gezien in rijen if wet_id in ids}
    versies = lovdata.versies(nieuwste)
    return {i for i, (versie, gezien) in nieuwste.items()
            if (versie != versies.get(i) or gezien is None or gezien < lovdata.LEZER_SINDS)}


def _it_verouderd(r: Ronde, ids: Iterable[str]) -> set[str]:
    """Italiaanse wetten die door een oudere lezer zijn opgeslagen (`normattiva.LEZER_SINDS`), aangevuld met wat `_oudste_eerst`
    aanwijst. Wat eerder gelezen is gaat vooraan in de ronde; zodra de wet opnieuw gelezen is, is `gecontroleerd` nieuw."""
    from . import normattiva

    ids = set(ids)
    with r.fabriek() as s:
        rijen = s.execute(select(Wettekst.wet_id, func.max(func.coalesce(Wettekst.gecontroleerd, Wettekst.opgehaald)))
                          .where(Wettekst.stelsel_code == "IT").group_by(Wettekst.wet_id)).all()
    return {i for i, gezien in rijen if i in ids and (gezien is None or gezien < normattiva.LEZER_SINDS)} | set(_oudste_eerst(r, "IT", ids))


def _anders_dan_de_lijst(r: Ronde, stelsel: str, ids: Iterable[str]) -> set[str]:
    """Van de opgeslagen wetten in `ids` die waarvan het register een andere stand noemt dan de opgeslagen: bij EE een
    ander aktnummer (in `bron_url`), bij LU een andere datum (`versie`). Kost geen verzoeken: het staat al in de lijst."""
    if stelsel == "EE":
        from . import riigiteataja, riigiteataja_register

        verwacht = {i: riigiteataja.WEB.format(id=akt) for i, akt in riigiteataja_register.stand().items()}
    else:
        from . import legilux_register

        verwacht = {i: stand.datum for i, stand in legilux_register.stand().items()}
    ids = set(ids)
    with r.fabriek() as s:
        rijen = s.execute(select(Wettekst.wet_id, Wettekst.versie, Wettekst.bron_url).where(Wettekst.stelsel_code == stelsel)
                          .order_by(Wettekst.opgehaald, Wettekst.id)).all()
    nieuwste = {wet_id: (versie, url) for wet_id, versie, url in rijen if wet_id in ids}
    return {i for i, stand in nieuwste.items() if i in verwacht and verwacht[i] not in stand}


def _oudste_eerst(r: Ronde, stelsel: str, ids: Iterable[str]) -> list[str]:
    """Van de opgeslagen wetten in `ids` een dertigste deel, wat het langst niet nagekeken is voorop. Zo komt een wijziging
    in de bron binnen een maand binnen, zonder dat een nacht volloopt; wat deze week al nagekeken of geprobeerd is, blijft
    liggen. Een wet die niet te verversen is, houdt zo haar oude tekst en geen plek bezet."""
    pogingen = _lees_pogingen()
    ids, grens = set(ids), (now() - timedelta(days=7)).replace(tzinfo=None)
    with r.fabriek() as s:
        rijen = s.execute(select(Wettekst.wet_id, func.max(func.coalesce(Wettekst.gecontroleerd, Wettekst.opgehaald)))
                          .where(Wettekst.stelsel_code == stelsel).group_by(Wettekst.wet_id)).all()
    oud = sorted((max(gezien.date().isoformat(), pogingen.get(f"{stelsel}:{i}", {}).get("net", "")), i) for i, gezien in rijen if i in ids)
    return [i for dag, i in oud[:-(-len(oud) // AANVULLEN_VERVERSEN_DAGEN)] if dag < grens.date().isoformat()]


def _mx_verouderd(r: Ronde, ids: Iterable[str]) -> set[str]:
    """Mexicaanse wetten waarvan de lijst een nieuwere hervorming noemt dan de opgeslagen versie, aangevuld met `_oudste_eerst`."""
    from . import ordenjuridico_register

    ids = set(ids)
    with r.fabriek() as s:
        versies = dict(s.execute(select(Wettekst.wet_id, Wettekst.versie).where(Wettekst.stelsel_code == "MX")
                                 .order_by(Wettekst.opgehaald, Wettekst.id)).all())
    return ordenjuridico_register.hervormd({i: v for i, v in versies.items() if i in ids}) | set(_oudste_eerst(r, "MX", ids))


def _fj_verouderd(r: Ronde, ids: Iterable[str]) -> set[str]:
    """Acts van Fiji waarvan de lijst een andere `LastUpdated` noemt dan de opgeslagen versie, aangevuld met `_oudste_eerst`.
    Een Act kost één verzoek per sectie: wat niet gewijzigd is, gaat niet opnieuw langs de bron."""
    from . import legfiji_register

    ids = set(ids)
    with r.fabriek() as s:
        versies = dict(s.execute(select(Wettekst.wet_id, Wettekst.versie).where(Wettekst.stelsel_code == "FJ")
                                 .order_by(Wettekst.opgehaald, Wettekst.id)).all())
    return legfiji_register.gewijzigd({i: v for i, v in versies.items() if i in ids}) | set(_oudste_eerst(r, "FJ", ids))


def _es_verouderd(r: Ronde, stelsel: str, ids: Iterable[str]) -> set[str]:
    """Van de opgeslagen Spaanse wetten in `ids` die een week niet nagekeken zijn, of waarvan de opgeslagen versie nog
    niet geldt. Het BOE zet versies klaar die pas later ingaan; alleen opnieuw lezen brengt ze op de dag zelf in beeld."""
    ids, vandaag, grens = set(ids), _vandaag(), (now() - timedelta(days=ES_VERVERSEN_DAGEN)).replace(tzinfo=None)
    nieuwste: dict[str, tuple[str, datetime | None]] = {}
    with r.fabriek() as s:
        for wet_id, versie, gezien in s.execute(select(Wettekst.wet_id, Wettekst.versie, func.coalesce(Wettekst.gecontroleerd, Wettekst.opgehaald))
                                                .where(Wettekst.stelsel_code == stelsel).order_by(Wettekst.opgehaald, Wettekst.id)):
            nieuwste[wet_id] = (versie, gezien)
    return {i for i, (versie, gezien) in nieuwste.items() if i in ids and (versie > vandaag or gezien is None or gezien < grens)}


def _register_us_taak(w: register.Wet, al: set[tuple[str, str]], pagina: str, opgeslagen: str | None) -> Taak:
    """Een US-taak tegen een al opgehaalde downloadpagina; geen zip als de release niet nieuwer is."""
    from . import uscode

    pad = uscode._releasepad(pagina, uscode._titelnummer(w.id))
    taak = _register_taak(w, al)
    taak.actueel = opgeslagen is not None and not uscode.release_nieuwer(pad, opgeslagen)
    taak.ophalen = lambda w=w, pad=pad: uscode.haal_op(w.id, titel=w.titel, releasepad=pad)
    return taak


def _register(r: Ronde) -> Iterator[Taak]:
    al = _aanwezig(r)
    us_pagina: str | None = None
    us_versies: dict[str, str] = {}
    cz_actueel: set[str] = set()
    if r.wil("CZ") and not r.droog and (opgeslagen := _cz_opgeslagen(r)):
        from . import esbirka

        cz = [w.id for w in register.WETTEN if w.stelsel == "CZ" and w.id in opgeslagen]
        try:
            cz_actueel = set(cz) - _cz_verouderd(r, cz)
        except Exception as e:  # zonder versielijst gewoon ophalen; de andere stelsels gaan door
            r.meld(f"register CZ: versielijst niet op te halen: {_kort(e)}")
    for w in register.WETTEN:
        if w.importer == "legi":
            continue  # met de LEGI-dump, bij fr
        if w.importer == "uscode" and r.wil("US") and not r.droog:
            if us_pagina is None:
                from . import uscode

                with http.client(timeout=60.0) as c:
                    resp = c.get(uscode.PAGINA)
                    resp.raise_for_status()
                    us_pagina = resp.text
                us_versies = _laatste_versies(r, "US")
            yield _register_us_taak(w, al, us_pagina, us_versies.get(w.id))
        else:
            taak = _register_taak(w, al)
            taak.actueel = w.stelsel == "CZ" and w.id in cz_actueel
            yield taak


def _register_taak(w: register.Wet, al: set[tuple[str, str]] | None = None) -> Taak:
    legi = str(settings.legi_dir) if w.importer == "legi" else None
    wid = _wet_id(w)
    ophalen = (lambda: _ee_kern_ophalen(w)) if w.importer == "riigiteataja" else (lambda: register.haal_op(w, legi))
    return Taak(sleutel=f"{w.stelsel}:{w.id}", stelsel=w.stelsel, wet_id=wid, ophalen=ophalen,
                wet=lambda g, b: w.wet, kern=True, historie=True, systematiek=w.systematiek, taal=w.taal,
                ontbreekt=al is not None and (w.stelsel, wid) not in al)


def _ee_kern_ophalen(w: register.Wet):
    """Een Estse kernwet onder haar vaste sleutel (`w.id`), maar met het aktnummer van de geldende consolidatie uit
    `riigiteataja_register.stand()`; zonder die lijst (of zonder de wet erin) geldt het aktnummer uit het register (#479)."""
    from . import riigiteataja, riigiteataja_register

    try:
        akt = riigiteataja_register.stand().get(w.id)
    except Exception:  # lijst niet op te halen: de oude tekst is beter dan geen
        akt = None
    return riigiteataja.haal_op(w.id, titel=w.titel, akt=akt)


def _wet_id(w: register.Wet) -> str:
    """Het wet_id zoals de importer het opslaat: gii verkleint, fedlex zet er 'eli/' voor, riksdagen maakt van
    '1915:218' het dok_id 'sfs-1915-218'; de rest neemt het id over. Klopt dit niet, dan vindt `_bestaand` de wet niet
    en slaat elke ronde een nieuwe versie op (zo gebeurde het tot 11-12-2026 bij CH en SE)."""
    if w.importer == "gii":
        return w.id.lower()
    if w.importer == "fedlex":
        return "eli/" + w.id.strip("/").removeprefix("eli/")
    if w.importer == "riksdagen" and ":" in w.id:
        jaar, nr = w.id.split(":", 1)
        return f"sfs-{jaar}-{nr}"
    return w.id


def _de(r: Ronde) -> Iterator[Taak]:
    from . import gii

    register_ids = {w.id.lower() for w in register.WETTEN if w.stelsel == "DE"}
    if not r.wil("DE"):
        return
    with r.fabriek() as s:
        al = dict(s.execute(select(Wettekst.wet_id, func.max(Wettekst.gecontroleerd)).where(Wettekst.stelsel_code == "DE")
                            .group_by(Wettekst.wet_id)).all())
        zonder_tekst = set(s.scalars(select(ZonderTekst.wet_id).where(ZonderTekst.stelsel_code == "DE")))
    c = http.client(timeout=120.0)
    try:
        for _, kurz in gii.toc(c):
            if kurz.lower() in register_ids:
                continue
            url = gii.URL.format(kurz=kurz)

            def ophalen(kurz=kurz, url=url):
                resp = c.get(url)
                if resp.status_code == 404:
                    return None
                resp.raise_for_status()
                return gii.parse_zip(resp.content, kurz.lower(), url)

            yield Taak(sleutel=f"DE:{kurz.lower()}", stelsel="DE", wet_id=kurz.lower(), ophalen=ophalen,
                       conditioneel=(al.get(kurz.lower()) or datetime.min) >= gii.PARSER_SINDS,
                       ontbreekt=kurz.lower() not in al and kurz.lower() not in zonder_tekst, titel_alleen=True,
                       wet=lambda g, b, kurz=kurz: (g.afkorting or kurz.upper())[:60])
    finally:
        c.close()


def _nl_versies(s: Session) -> dict[str, str | None]:
    """De opgeslagen versie per NL-wet of -verdrag; None als die nog met een oudere lezer is ingelezen.

    De versiedatum van de bron verandert niet als onze lezer verbetert, dus zonder dit bleef de oude tekst staan. Elke wet
    wordt zo één keer opnieuw opgehaald, op haar gewone dag (`--deel`)."""
    from . import bwb

    rijen = s.execute(select(Wettekst.wet_id, Wettekst.versie, Wettekst.gecontroleerd).where(Wettekst.stelsel_code == "NL"))
    return {w: versie if gezien and gezien >= bwb.LEZER_SINDS else None for w, versie, gezien in rijen}


def _nl(r: Ronde) -> Iterator[Taak]:
    from . import bwb

    if not r.wil("NL"):
        return
    register_ids = {w.id for w in register.WETTEN if w.stelsel == "NL"}
    with r.fabriek() as s:
        al = _nl_versies(s)
    c = http.client(timeout=120.0)
    try:
        for regeling in bwb.geldende(c):
            if regeling.id in register_ids:
                continue

            def wet(g, b, regeling=regeling):
                if b is not None and b.wet:
                    return b.wet
                return (bwb.afkorting(regeling.id, c) or g.titel)[:60]

            yield Taak(sleutel=f"NL:{regeling.id}", stelsel="NL", wet_id=regeling.id, wet=wet,
                       ophalen=lambda regeling=regeling: bwb.haal_toestand(regeling.url, regeling.id, c),
                       actueel=al.get(regeling.id) == regeling.versie, ontbreekt=regeling.id not in al)
    finally:
        c.close()


def _nl_verdragen(r: Ronde) -> Iterator[Taak]:
    from . import bwb

    if not r.wil("NL"):
        return
    with r.fabriek() as s:
        # Een verdrag zonder Nederlandse versie staat er alleen als BWBV….en of .fr: tellen op het id vóór de punt, en
        # verouderd zodra één taalversie met een oudere lezer is ingelezen.
        al: dict[str, str | None] = {}
        for wet_id, versie in _nl_versies(s).items():
            basis = wet_id.split(".")[0]
            vorige = al.get(basis, versie)
            al[basis] = None if versie is None or vorige is None else max(vorige, versie)
        leeg = dict(s.execute(select(ZonderTekst.wet_id, ZonderTekst.gezien).where(ZonderTekst.stelsel_code == "NL")).all())
    c = http.client(timeout=120.0)
    try:
        for regeling in bwb.geldende(c, soorten=("verdrag",)):
            # Zonder tekst in het XML: pas weer ophalen bij een nieuwere toestand of een betere lezer.
            if (gezien := leeg.get(regeling.id)) and gezien >= bwb.LEZER_SINDS and regeling.versie <= gezien.date().isoformat():
                continue
            def ophalen(regeling=regeling):
                resp = c.get(regeling.url)
                resp.raise_for_status()
                versies = []
                gelezen = bwb.parse_verdrag(resp.content, regeling.id, regeling.url)
                for taal, _soort, g in gelezen:
                    if not g.artikelen:
                        continue
                    g.wet_id = regeling.id if taal == "nl" else f"{regeling.id}.{taal}"
                    versies.append((g, taal))
                if versies or not gelezen:
                    return versies or None
                zonder = gelezen[0][2]
                zonder.titel = f"{zonder.titel[:260]} (geen tekst in het BWB-XML)"
                return zonder, "nl"

            # Zelfde sleutel als de NL-wetten, zodat een verdrag op dezelfde dag aan de beurt is in --deel.
            yield Taak(sleutel=f"NL:{regeling.id}", stelsel="NL", wet_id=regeling.id, ophalen=ophalen, kern=False,
                       actueel=al.get(regeling.id) == regeling.versie, ontbreekt=regeling.id not in al, titel_alleen=True)
    finally:
        c.close()


def _partijen(r: Ronde) -> Iterator[Taak]:
    """Partijen en voorbehouden bij de BWBV- en HCCH-verdragen (tabel `Partij`): geen wettekst, dus hier rechtstreeks.
    Een verdrag is op dezelfde dag aan de beurt als bij nl-verdragen (`--deel`). De verdragen van de Raad van Europa
    (RVE) gaan met hun BWBV-verdrag mee: dezelfde pagina van de Verdragenbank."""
    from . import bwbv, hcch

    for stelsel, module in (("NL", bwbv), ("HCCH", hcch)):
        if not r.wil(stelsel):
            continue
        vraag = select(Wettekst.wet_id).where(Wettekst.stelsel_code == stelsel)
        if stelsel == "NL":
            vraag = vraag.where(Wettekst.wet_id.like("BWBV%"))
        with r.fabriek() as s:
            ids = {w.split(".", 1)[0] if stelsel == "NL" else w for w in s.scalars(vraag)}
        ids = sorted(w for w in ids if r.aan_de_beurt(f"{stelsel}:{w}"))[: r.limiet]
        if not ids:
            continue
        t = Telling("partijen", stelsel)
        begin = time.time()
        gestopt = None
        if r.droog:
            t.gecontroleerd = len(ids)
        else:
            try:
                with r.fabriek() as s:
                    u = module.importeer_partijen(s, wet_ids=set(ids), bewaak=r.bewaak, melding=t.meldingen.append)
                t.gecontroleerd, t.nieuw, t.gewijzigd, t.fouten = u.bekeken, u.nieuw, u.bijgewerkt + u.verwijderd, u.fouten
                t.meldingen.insert(0, f"{u.nieuw} partijen nieuw, {u.bijgewerkt} bijgewerkt, {u.verwijderd} verwijderd")
            except Stop as e:  # wat al is opgeslagen blijft; de stop wel vastleggen en doorgeven
                gestopt = e
                t.meldingen.insert(0, f"gestopt: {e}")
            except Exception as e:  # noqa: BLE001 — de ene bron mag de andere niet tegenhouden
                t.fouten += 1
                t.meldingen.insert(0, _kort(e))
            with r.fabriek() as s:
                s.add(Bijwerking(bron=t.bron, stelsel=stelsel, gecontroleerd=t.gecontroleerd, gewijzigd=t.gewijzigd,
                                 nieuw=t.nieuw, fouten=t.fouten, duur=round(time.time() - begin, 1),
                                 melding="\n".join(t.meldingen[:8]) or None))
                s.commit()
        r.tellingen.append(t)
        r.meld(f"partijen {stelsel}: {t.tekst()}" + (f" · {t.meldingen[0]}" if t.meldingen else ""))
        if gestopt:
            raise gestopt
    return iter(())


def _mtdsg(r: Ronde) -> Iterator[Taak]:
    """VN-verdragen (MTDSG, stelsel UN): geen wettekst per taak maar de hele bron in één keer, dus rechtstreeks (net als
    `_partijen`). De bron is op één dag van de `--deel`-cyclus aan de beurt; `limiet` begrenst het aantal verdragen."""
    from . import mtdsg

    if not r.wil("UN") or not r.aan_de_beurt("UN:mtdsg"):
        return iter(())
    t = Telling("mtdsg", "UN")
    begin = time.time()
    gestopt = None
    if not r.droog:
        try:
            r.bewaak()
            with r.fabriek() as s:
                u = mtdsg.importeer(s, limiet=r.limiet, melding=t.meldingen.append)
            t.gecontroleerd, t.nieuw, t.gewijzigd, t.fouten = u.bekeken, u.nieuw, u.bijgewerkt, u.fouten
            t.meldingen.insert(0, f"{u.nieuw} verdragen nieuw, {u.bijgewerkt} bijgewerkt, {u.partijen} partijen")
        except Stop as e:  # tijd op: vastleggen en doorgeven
            gestopt = e
            t.meldingen.insert(0, f"gestopt: {e}")
        except Exception as e:  # noqa: BLE001 — de ene bron mag de andere niet tegenhouden
            t.fouten += 1
            t.meldingen.insert(0, _kort(e))
        with r.fabriek() as s:
            s.add(Bijwerking(bron=t.bron, stelsel="UN", gecontroleerd=t.gecontroleerd, gewijzigd=t.gewijzigd,
                             nieuw=t.nieuw, fouten=t.fouten, duur=round(time.time() - begin, 1),
                             melding="\n".join(t.meldingen[:8]) or None))
            s.commit()
    r.tellingen.append(t)
    r.meld(f"mtdsg UN: {t.tekst()}" + (f" · {t.meldingen[0]}" if t.meldingen else ""))
    if gestopt:
        raise gestopt
    return iter(())


def _pl(r: Ronde) -> Iterator[Taak]:
    """PL: alle geldende ustawy; alleen een nieuwe tekst jednolity kost een pdf-download."""
    from . import sejm, sejm_register

    if not r.wil("PL"):
        return
    kern_ids = {w.id for w in register.WETTEN if w.stelsel == "PL"}
    with r.fabriek() as s:
        al = _laatste_versies(r, "PL")
        zonder_tekst = set(s.scalars(select(ZonderTekst.wet_id).where(ZonderTekst.stelsel_code == "PL")))
    for u in sejm_register.geldende():
        if u.id in kern_ids or u.id in zonder_tekst:
            # De kernwetten lopen via het register; wat in ZonderTekst staat (te grote of lege pdf) niet elke week opnieuw.
            continue

        def ophalen(u=u):
            try:
                return sejm.haal_op(u.id, titel=u.titel, bestaande_versie=al.get(u.id))
            except sejm.PdfTeGroot as e:
                r.meld(f"PL {u.id}: overgeslagen: {e}"[:300])
                return Geparseerd(wet_id=u.id, titel=u.titel, versie="", bron_url=None)

        yield Taak(sleutel=f"PL:{u.id}", stelsel="PL", wet_id=u.id, ophalen=ophalen, titel_alleen=True,
                   ontbreekt=u.id not in al)


def _fr(r: Ronde) -> Iterator[Taak]:
    from . import legi, legi_dump

    if not r.wil("FR"):
        return
    basis = settings.legi_dir
    if not r.droog:
        try:
            r.meld(legi_dump.werk_bij(basis, melder=r.meld))
        except ImportOvergeslagen as e:  # nog geen dump: geen fout, FR blijft zoals het is
            r.meld(f"fr: {e}")
            return
    al = _aanwezig(r, "FR")
    for w in register.WETTEN:
        if w.importer == "legi":
            yield _register_taak(w, al)
    if not legi_dump.alle(basis):
        return
    register_ids = {w.id for w in register.WETTEN if w.stelsel == "FR"}
    for code, titel in legi.codes(basis):
        if code in register_ids:
            continue
        yield Taak(sleutel=f"FR:{code}", stelsel="FR", wet_id=code, ophalen=lambda code=code, titel=titel: legi.parse_map(basis, code, titel=titel),
                   wet=lambda g, b, titel=titel: legi.afkorting(titel)[:60], ontbreekt=("FR", code) not in al)


def _eu_catalogus(r: Ronde) -> Iterator[Taak]:
    """Eén taak; de catalogus is geen wettekst, dus hier rechtstreeks en alleen op deel 1 (of als hij te oud is)."""
    if not r.wil("EU") or (r.deel and r.deel[0] != 1 and not _catalogus_verouderd(r)):
        return iter(())
    t = Telling("eu-catalogus", "EU")
    if r.droog:
        t.gecontroleerd = 1
    else:
        from ..services import eu
        begin = time.time()
        r.bewaak()
        try:
            with r.fabriek() as s:
                uit = eu.werk_catalogus_bij(s, nims=True)
                s.commit()
            t.gecontroleerd, t.nieuw = uit["handelingen"], uit["nieuw"]
            t.meldingen.append(f"{uit['vervallen']} vervallen, {uit['rubrieken']} rubrieken, {uit['nims']} uitvoeringsmaatregelen")
        except Stop:
            raise
        except Exception as e:
            t.fouten = 1
            t.meldingen.append(f"{_kort(e)}"[:300])
        with r.fabriek() as s:
            s.add(Bijwerking(bron="eu-catalogus", stelsel="EU", gecontroleerd=t.gecontroleerd, nieuw=t.nieuw, fouten=t.fouten,
                             duur=round(time.time() - begin, 1), melding="\n".join(t.meldingen) or None))
            s.commit()
    r.tellingen.append(t)
    r.meld(f"eu-catalogus: {t.tekst()}" + (f" · {t.meldingen[0]}" if t.meldingen else ""))
    return iter(())


def _find_case_law(r: Ronde) -> Iterator[Taak]:
    """Uitspraken van Find Case Law: geen Wettekst. Zonder vergunning stil overslaan, zonder verzoek."""
    from ..services import gegevensbronnen
    from . import find_case_law

    if not gegevensbronnen.mag_importeren(find_case_law.FEED):
        return iter(())
    t = Telling("find-case-law", "EN")
    if r.droog:
        t.gecontroleerd = 1
    else:
        begin = time.time()
        with r.fabriek() as s:
            for hof in find_case_law.NACHT_HOVEN:
                r.bewaak()
                try:
                    res = find_case_law.importeer(s, hof=hof, limiet=r.limiet, melding=r.meld)
                    s.commit()
                    t.gecontroleerd += res.bekeken
                    t.nieuw += res.nieuw
                    t.fouten += res.fouten
                    if res.overgeslagen:
                        t.meldingen.append(f"{hof}: {res.overgeslagen} al aanwezig")
                except Stop:
                    raise
                except Exception as e:
                    s.rollback()
                    t.fouten += 1
                    t.meldingen.append(f"{hof}: {_kort(e)}"[:300])
        with r.fabriek() as s:
            s.add(Bijwerking(bron="find-case-law", stelsel="EN", gecontroleerd=t.gecontroleerd, nieuw=t.nieuw,
                             fouten=t.fouten, duur=round(time.time() - begin, 1),
                             melding="\n".join(t.meldingen) or None))
            s.commit()
    r.tellingen.append(t)
    r.meld(f"find-case-law: {t.tekst()}" + (f" · {t.meldingen[0]}" if t.meldingen else ""))
    return iter(())


# Nieuwe uitspraken per nacht. India: 43.610 in ongeveer 44 weken: elk ouder jaar heeft een vaste
# weekdag, en die zijn niet even vol. Elke uitspraak kost een paar seconden.
HOOGSTE_PER_NACHT = {"insc": 200, "zacc": 40, "nzsc": 40}


def _hoogste(r: Ronde, naam: str, stelsel: str, importeer: Callable[..., object], **extra) -> Iterator[Taak]:
    """Uitspraken van één hoogste rechter (uitspraak_opslag.py): geen Wettekst, dus geen taken voor de ronde."""
    if not r.wil(stelsel):
        return iter(())
    t = Telling(naam, stelsel)
    begin = time.time()
    gestopt: Stop | None = None
    if not r.droog:
        r.bewaak()
        with r.fabriek() as s:
            def melding(regel: str) -> None:
                r.meld(regel)
                if "bekeken," not in regel:
                    t.meldingen.append(regel.strip()[:300])

            voor = _hoeveel(s, stelsel)
            try:
                res = importeer(s, melding=melding, max_nieuw=min(HOOGSTE_PER_NACHT[naam], r.limiet or HOOGSTE_PER_NACHT[naam]),
                                bewaak=r.bewaak, **extra)
                t.gecontroleerd, t.nieuw, t.fouten = res.bekeken, res.nieuw, res.fouten
            except Stop as e:
                s.rollback()
                gestopt = e
                t.nieuw = t.gecontroleerd = _hoeveel(s, stelsel) - voor
                t.meldingen.insert(0, f"gestopt: {e}")
            except Exception as e:  # de lijst van de bron zelf is niet op te halen
                s.rollback()
                t.nieuw = t.gecontroleerd = _hoeveel(s, stelsel) - voor
                t.fouten += 1
                t.meldingen.insert(0, _kort(e))
            s.add(Bijwerking(bron=naam, stelsel=stelsel, gecontroleerd=t.gecontroleerd, nieuw=t.nieuw, fouten=t.fouten,
                             duur=round(time.time() - begin, 1), melding="\n".join(t.meldingen[:8]) or None))
            s.commit()
    r.tellingen.append(t)
    r.meld(f"{naam}: {t.tekst()}" + (f" · {t.meldingen[0]}" if t.meldingen else ""))
    if gestopt:
        raise gestopt
    return iter(())


def _hoeveel(s: Session, stelsel: str) -> int:
    return s.scalar(select(func.count()).select_from(Uitspraak).where(Uitspraak.stelsel_code == stelsel))


def _insc(r: Ronde) -> Iterator[Taak]:
    """India: elke nacht het lopende en het vorige jaar, een ouder jaar één keer per week (elk jaar is een eigen lijst).
    Boven het plafond geen oudere jaren."""
    from . import insc

    nieuwste, ouder = insc.jaren()[:2], insc.jaren()[2:]
    if r.boven_plafond:
        ouder = []
    return _hoogste(r, "insc", "IN", insc.importeer, welke=nieuwste + [j for j in ouder if r.aan_de_beurt(f"IN:{j}")])


def _zacc(r: Ronde) -> Iterator[Taak]:
    from . import zacc

    return _hoogste(r, "zacc", "ZA", zacc.importeer)


def _nzsc(r: Ronde) -> Iterator[Taak]:
    """Elke nacht: de lijst van het hof gaat maar 90 dagen terug."""
    from . import nzsc

    return _hoogste(r, "nzsc", "NZ", nzsc.importeer)


def _catalogus_verouderd(r: Ronde) -> bool:
    """Is de catalogus voor het laatst opgehaald met query's die foute datums gaven? Dan niet wachten op deel 1."""
    from ..models import EuHandeling
    from . import cellar

    with r.fabriek() as s:
        laatst = s.scalar(select(func.max(EuHandeling.bijgewerkt)))
    return laatst is not None and laatst < cellar.DATUMS_SINDS


def _eu(r: Ronde) -> Iterator[Taak]:
    from ..models import EuHandeling, EuTitel
    from ..services import eunamen
    from . import bulk, cellar, eurlex

    if not r.wil("EU"):
        return
    with r.fabriek() as s:
        handelingen = list(s.execute(select(EuHandeling.celex, EuHandeling.soort, EuHandeling.nummer, EuHandeling.datum, EuHandeling.titel)))
        titels = dict(s.execute(select(EuTitel.celex, EuTitel.titel).where(EuTitel.taal == "de")).all())
        al = {(w, t): v for w, t, v in s.execute(select(Wettekst.wet_id, Wettekst.taal, Wettekst.versie).where(Wettekst.stelsel_code == "EU"))}
        zonder_tekst = set(s.scalars(select(ZonderTekst.wet_id).where(ZonderTekst.stelsel_code == "EU")))
    dit_jaar = now().year
    eunamen.laad([(h.celex, h.soort, h.nummer) for h in handelingen])
    c = cellar.verbinding()
    try:
        cons = bulk.consolidaties(c)
        for celex, wet in eunamen.VERDRAGEN.items():
            for taal in eunamen.TALEN:
                wid = celex if taal == "de" else f"{celex}.{taal}"
                if (wid, taal) in al:
                    continue  # de verdragen veranderen niet

                def verdrag(celex=celex, wet=wet, taal=taal, wid=wid):
                    uit = bulk._download_met_terugval(celex, f"{celex}/TXT", taal, c, eunamen.VERDRAG_DATUM)
                    if uit is None:
                        return None
                    g, t = uit
                    g.titel, g.wet_id = eunamen.titel(wet, t) or g.titel, wid
                    return g, t

                yield Taak(sleutel=f"EU:{wid}", stelsel="EU", wet_id=wid, ophalen=verdrag, wet=lambda g, b, wet=wet: wet, kern=True, taal=taal)
        kern_namen = set(eunamen.BIJNAAM.values()) | set(bulk.register_eu_namen())
        for h in sorted(handelingen):
            tekst = cons.get(h.celex, h.celex)
            opgeslagen = al.get((h.celex, "de")) or al.get((h.celex, "en")) or al.get((h.celex, "fr"))
            actueel = opgeslagen is not None and (str(opgeslagen).startswith(eurlex.versie_van(tekst)) or not tekst.startswith("0"))
            wet = eunamen.sleutel(h.celex, h.soort, h.nummer)

            # Nieuwe handelingen niet een week laten wachten op hun eigen dag. Oudere die ontbreken wel: dat zijn vooral
            # documenten die te groot zijn, en die hoeven niet elke nacht opnieuw.
            recent = int(h.celex[1:5]) >= dit_jaar - 1

            def handeling(h=h, tekst=tekst, recent=recent):
                uit = bulk._download_met_terugval(h.celex, tekst, "de", c, h.datum.isoformat() if h.datum else None)
                titel = titels.get(h.celex) or h.titel
                if uit is not None:
                    uit[0].titel = titel or uit[0].titel
                elif not recent:  # bij een nieuwe handeling kan de tekst nog komen; bij een oude is er alleen een scan
                    return Geparseerd(wet_id=h.celex, titel=titel or h.celex, versie="", bron_url=None), None
                return uit

            yield Taak(sleutel=f"EU:{h.celex}", stelsel="EU", wet_id=h.celex, ophalen=handeling, wet=lambda g, b, wet=wet: wet,
                       kern=wet in kern_namen, taal="de", actueel=actueel, titel_alleen=True,
                       ontbreekt=opgeslagen is None and recent and h.celex not in zonder_tekst)
    finally:
        c.close()


# --- aanvullen: ontbrekende wetten uit het register (#275) ----------------------------------

def _vandaag() -> str:
    return now().date().isoformat()


def _aanvullen_bestand():
    return settings.data_dir / "aanvullen.json"


def _lees_pogingen() -> dict[str, dict]:
    try:
        return json.loads(_aanvullen_bestand().read_text())
    except (OSError, ValueError):
        return {}


def _bewaar_pogingen(d: dict[str, dict]) -> None:
    pad = _aanvullen_bestand()
    tmp = pad.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1))
    tmp.replace(pad)


def _aanvullen_bron(stelsel: str) -> tuple[Callable[[], Iterable[str]], Callable[[str], Geparseerd | None]]:
    """(lijst van id's die het register als geldend geeft, ophalen van één id) voor een stelsel."""
    if stelsel == "AT":
        from . import ris, ris_register

        return (lambda: sorted(ris_register.geldende_gesetze()),
                lambda nr: (g if (g := ris.haal_op(nr)).artikelen else None))
    if stelsel == "DK":
        from . import retsinformation, retsinformation_register

        return lambda: sorted(retsinformation_register.geldende_love()), retsinformation.haal_op
    if stelsel == "CH":
        from . import fedlex

        return (lambda: sorted(fedlex.geldende_bundesgesetze()),
                lambda eli: (g if (g := fedlex.haal_op(eli)).artikelen else None))
    if stelsel == "NO":
        from . import lovdata

        return lambda: sorted(lovdata.geldende_ids()), lovdata.haal_op
    if stelsel == "HK":
        from . import hkel

        return lambda: sorted(hkel.geldende_ordinances()), hkel.haal_op
    if stelsel == "QC":
        from . import quebec, quebec_register

        return lambda: sorted(quebec_register.geldende_wetten()), quebec.haal_op
    if stelsel == "ES":
        from . import boe, boe_register

        return lambda: sorted(boe_register.geldende_wetten()), boe.haal_op
    if stelsel.startswith("ES-"):
        from . import boe, boe_register

        return lambda: sorted(boe_register.geldende_regionale_wetten(stelsel)), boe.haal_op
    if stelsel == "CA":
        from . import justicelaws, justicelaws_register

        return lambda: sorted(justicelaws_register.geldende_acts()), justicelaws.haal_op
    if stelsel == "TR":
        from . import mevzuat, mevzuat_register

        return lambda: sorted(mevzuat_register.geldende_wetten()), mevzuat.haal_op
    if stelsel == "SE":  # het register telt alleen lagar, balkar en grundlagar, geen förordningar
        from . import riksdagen

        return lambda: sorted(riksdagen.geldende_wetten()), riksdagen.haal_op
    if stelsel == "JP":
        from . import egov

        return lambda: sorted(egov.geldende_wetten()), egov.haal_op
    if stelsel == "AU":
        from . import legau, legau_register

        return lambda: sorted(legau_register.geldende_acts()), legau.haal_op
    if stelsel == "CZ":
        from . import esbirka, esbirka_register

        titels: dict[str, str] = {}

        def geldend() -> list[str]:
            index, vandaag = esbirka.versies(), date.today()
            for wet_id, (titel, sinds) in esbirka_register.geldende_wetten().items():
                # zonder bruikbare versie (nog niet in werking) niet in de lijst: morgen opnieuw, geen mislukte poging
                if esbirka.kies_datum(index.get(wet_id, []), vandaag, sinds is not None and sinds <= vandaag):
                    titels[wet_id] = titel
            return sorted(titels)

        return geldend, lambda i: esbirka.haal_op(i, titels.get(i), ingegaan=True)
    if stelsel == "IT":
        from . import normattiva, normattiva_register

        # de nieuwste eerst: anders beginnen 6.700 wetten met decreten uit 1948
        return (lambda: sorted(normattiva_register.afgebakend().binnen, key=lambda u: u.rsplit(":", 1)[-1], reverse=True),
                normattiva.haal_op)
    if stelsel == "BR":
        from . import normasleg, normasleg_register

        return lambda: sorted(normasleg_register.afgebakend().binnen), normasleg.haal_op
    if stelsel == "CL":
        from . import leychile, leychile_register

        # zonder de API geeft de oude dienst voor de meeste wetten 401; dan niets proberen
        return lambda: sorted(leychile_register.afgebakend().binnen) if leychile._sleutel() else [], leychile.haal_op
    if stelsel == "EN":
        from . import legislation_uk, legislation_uk_register

        return lambda: sorted(legislation_uk_register.afgebakend().binnen), legislation_uk.haal_op
    if stelsel == "ID":
        from . import jdih_id, setneg_register

        rijen: dict[str, dict] = {}

        def geldende_uu() -> list[str]:
            rijen.update(setneg_register.geldende_rijen())
            return list(rijen)

        return geldende_uu, lambda i: jdih_id.haal_rij(rijen[i], i)
    if stelsel == "EE":
        from . import riigiteataja, riigiteataja_register

        akten: dict[str, str] = {}  # wet_id → aktnummer van de geldende tekst

        def lijst_ee() -> list[str]:
            akten.update(riigiteataja_register.stand())
            return sorted(akten)

        return lijst_ee, lambda i: riigiteataja.haal_op(i, akt=akten.get(i))
    if stelsel == "FI":
        from . import finlex, finlex_register

        return lambda: sorted(finlex_register.geldende_wetten(), reverse=True), finlex.haal_op
    if stelsel == "LI":
        from . import lilex, lilex_register

        return lambda: sorted(lilex_register.geldende_wetten()), lilex.haal_op
    if stelsel == "GE":
        from . import matsne, matsne_register

        return lambda: sorted(matsne_register.geldende_wetten(), key=int), matsne.haal_op
    if stelsel == "LU":
        from . import legilux, legilux_register

        return lambda: sorted(legilux_register.stand()), lambda i: legilux.haal_stand(i, legilux_register.stand()[i])
    if stelsel == "LT":
        from . import lt, lt_register

        return (lambda: sorted(lt_register.geldende_wetten()),
                lambda i: (g if (g := lt.haal_op(i)).artikelen else None))
    if stelsel in ("SC", "GB-NIR"):
        from . import legislation_uk, legislation_uk_register

        return lambda: legislation_uk_register.aan_te_vullen(stelsel), legislation_uk.haal_op
    if stelsel == "IE":
        from . import irish_statute, irish_statute_register

        return irish_statute_register.aan_te_vullen, irish_statute.haal_op
    if stelsel in ("AU-QLD", "AU-TAS", "AU-WA", "AU-NT", "AU-SA"):
        from . import au_staten_register, legislation_qld, legnt, legsa, legtas, legwa

        return (lambda: au_staten_register.aan_te_vullen(stelsel),
                {"AU-QLD": legislation_qld, "AU-TAS": legtas, "AU-WA": legwa, "AU-NT": legnt, "AU-SA": legsa}[stelsel].haal_op)
    if stelsel == "US-TX":
        from . import texas_register, us_staten

        def haal_tx(i: str) -> Geparseerd | None:
            try:
                return us_staten.haal_op(i, texas_register.TITELS.get(i))
            except RuntimeError as e:
                if "geen sections gevonden" in str(e):  # een opgeheven hoofdstuk: in de bron geen tekst
                    return None
                raise

        return texas_register.aan_te_vullen, haal_tx
    if stelsel == "US-WA":
        from . import us_staten, washington_register

        def haal_wa(i: str) -> Geparseerd | None:
            try:
                return us_staten.haal_op(i, washington_register.TITELS.get(i))
            except RuntimeError as e:
                if "staat niet in de map" in str(e) or "geen sections gevonden" in str(e):  # een opgeheven hoofdstuk
                    return None
                raise

        return washington_register.aan_te_vullen, haal_wa
    if stelsel == "US-PA":
        from . import palegis, pennsylvania_register

        def haal_pa(i: str) -> Geparseerd | None:
            try:
                return palegis.haal_op(i, pennsylvania_register.TITELS.get(i))
            except RuntimeError as e:
                if "geen sections gevonden" in str(e):  # een title die alleen in naam bestaat
                    return None
                raise

        return pennsylvania_register.aan_te_vullen, haal_pa
    if stelsel == "US-SC":
        from . import south_carolina_register, us_staten

        def haal_sc(i: str) -> Geparseerd | None:
            try:
                return us_staten.haal_op(i, south_carolina_register.TITELS.get(i))
            except RuntimeError as e:
                if "geen sections gevonden" in str(e):  # een opgeheven of leeg hoofdstuk
                    return None
                raise

        return south_carolina_register.aan_te_vullen, haal_sc
    if stelsel in ("BS", "TO", "MH"):
        from . import legbs, pacleg, pacleg_register, rmiparliament

        importer = {"BS": legbs, "TO": pacleg, "MH": rmiparliament}[stelsel]

        def haal_pacleg(i: str) -> Geparseerd | None:
            try:
                return importer.haal_op(i, pacleg_register.TITELS.get(i))
            except RuntimeError as e:
                # een scan zonder tekstlaag of een pdf zonder de opbouw die de lezer verwacht: in de bron geen bruikbare tekst
                if any(s in str(e) for s in ("geen sections gevonden", "geen inhoudsopgave gevonden", "begin van de wettekst niet gevonden")):
                    return None
                raise

        return (lambda: pacleg_register.aan_te_vullen(stelsel)), haal_pacleg
    if stelsel == "QA":
        from . import al_meezan, almeezan_register as qa

        return qa.aan_te_vullen, lambda i: al_meezan.haal_op(i, qa.TITELS.get(i))
    if stelsel == "FJ":
        from . import legfiji, legfiji_register as fj

        return fj.aan_te_vullen, lambda i: legfiji.haal_op(i, None, fj.BIJGEWERKT.get(i) or None)
    if stelsel == "MX":
        from . import ordenjuridico, ordenjuridico_register as mx

        def haal_mx(i: str) -> Geparseerd | None:
            try:
                return ordenjuridico.haal_op(i, mx.TITELS.get(i), mx.HERVORMING.get(i))
            except RuntimeError as e:
                if "geen artikelen gevonden" in str(e):  # een wet zonder bruikbare tekst (scan, alleen een verwijzing)
                    return None
                raise

        return mx.aan_te_vullen, haal_mx
    if stelsel == "US-CT":
        from . import connecticut_register, us_staten

        def haal_ct(i: str) -> Geparseerd | None:
            try:
                return us_staten.haal_op(i, connecticut_register.TITELS.get(i))
            except RuntimeError as e:
                if "geen sections gevonden" in str(e):  # een opgeheven of leeg hoofdstuk
                    return None
                raise

        return connecticut_register.aan_te_vullen, haal_ct
    if stelsel == "US-IA":
        from . import iowa_register, us_staten

        def haal_ia(i: str) -> Geparseerd | None:
            try:
                return us_staten.haal_op(i, iowa_register.TITELS.get(i))
            except RuntimeError as e:
                if "geen sections gevonden" in str(e):  # een opgeheven of leeg hoofdstuk
                    return None
                raise

        return iowa_register.aan_te_vullen, haal_ia
    if stelsel == "US-ND":
        from . import northdakota_register, us_staten

        def haal_nd(i: str) -> Geparseerd | None:
            try:
                return us_staten.haal_op(i, northdakota_register.TITELS.get(i))
            except RuntimeError as e:
                if "geen sections gevonden" in str(e):  # een opgeheven of leeg hoofdstuk
                    return None
                raise

        return northdakota_register.aan_te_vullen, haal_nd
    if stelsel == "US-WV":
        from . import us_staten, westvirginia_register

        def haal_wv(i: str) -> Geparseerd | None:
            try:
                return us_staten.haal_op(i, westvirginia_register.TITELS.get(i))
            except RuntimeError as e:
                if "geen sections gevonden" in str(e):  # een opgeheven of leeg article
                    return None
                raise

        return westvirginia_register.aan_te_vullen, haal_wv
    if stelsel == "US-SD":
        from . import southdakota_register, us_staten

        def haal_sd(i: str) -> Geparseerd | None:
            try:
                return us_staten.haal_op(i, southdakota_register.TITELS.get(i))
            except RuntimeError as e:
                if "geen sections gevonden" in str(e):  # een opgeheven hoofdstuk
                    return None
                raise

        return southdakota_register.aan_te_vullen, haal_sd
    if stelsel == "US-DE":
        from . import delaware_register, delcode

        def haal_de(i: str) -> Geparseerd | None:
            try:
                g = delcode.haal_op(i, delaware_register.TITELS.get(i))
            except RuntimeError as e:
                if "geen sections gevonden" in str(e):  # een leeg of opgeheven hoofdstuk
                    return None
                raise
            return g if g.artikelen else None

        return delaware_register.aan_te_vullen, haal_de
    if stelsel == "US-MN":
        from . import minnesota_register, us_staten

        def haal_mn(i: str) -> Geparseerd | None:
            try:
                return us_staten.haal_op(i, minnesota_register.TITELS.get(i))
            except RuntimeError as e:
                if "geen sections gevonden" in str(e):  # een opgeheven hoofdstuk
                    return None
                raise

        return minnesota_register.aan_te_vullen, haal_mn
    if stelsel == "RS":
        from . import pisrs_register, pisrs_rs

        return lambda: sorted(pisrs_register.geldende_wetten()), pisrs_rs.haal_op
    if stelsel == "MT":
        from . import legislation_mt

        return lambda: sorted(legislation_mt.geldende_wetten(), key=lambda i: int(i[4:]) if i[4:].isdigit() else 0, reverse=True), legislation_mt.haal_geldend
    if stelsel == "MN":
        from . import legalinfo_mn, legalinfo_register

        titels: dict[str, str] = {}  # wet_id → titel uit de lijst

        def lijst_mn() -> list[str]:
            titels.update(legalinfo_register.geldende_wetten())
            return sorted(titels, key=int, reverse=True)

        return lijst_mn, lambda i: (g if (g := legalinfo_mn.haal_op(i, titels.get(i))).artikelen else None)
    raise ValueError(stelsel)


def _aanvul_volgorde(r: Ronde) -> list[str]:
    """Wat het verst achterloopt eerst, volgens de laatste dekkingsmeting. Met een vaste volgorde kwamen de stelsels achteraan
    (IT, BR, EN) nooit aan de beurt. CL blijft voorop: hooguit 500 verzoeken per dag, dus kort."""
    with r.fabriek() as s:
        deel = {d.stelsel_code: d.aanwezig / d.totaal for d in s.scalars(select(Dekking).where(Dekking.totaal > 0))}
    return sorted(AANVULLEN_STELSELS, key=lambda c: (c != "CL", deel.get(c, 1.0)))


def _aanvullen(r: Ronde) -> Iterator[Taak]:
    """De stelsels om beurten (volgorde `_aanvul_volgorde`), elk hooguit `AANVULLEN_BEURT_MIN` minuten achter elkaar. Zonder
    beurten hield Italië (ruim 6.000 wetten, zo'n 14 uur) Tsjechië en de Spaanse regio's nachtenlang tegen (#467)."""
    stop = r.einde - AANVULLEN_MARGE_MIN * 60 if r.einde else None
    if r.boven_plafond:
        r.meld("aanvullen: plafond bereikt, geen nieuwe wetten")
        return
    rij = deque(_aanvullen_stelsels(r, [stelsel], stop) for stelsel in _aanvul_volgorde(r))
    while rij and (stop is None or time.monotonic() <= stop):
        taken, begin = rij.popleft(), time.monotonic()
        for taak in taken:
            yield taak
            if rij and time.monotonic() - begin > AANVULLEN_BEURT_MIN * 60:
                rij.append(taken)
                break


def _aanvullen_stelsels(r: Ronde, stelsels: Iterable[str], stop: float | None) -> Iterator[Taak]:
    """Per stelsel de wetten die het register geldend noemt en die nog niet in de
    database staan, op volgorde van id, en daarna een deel van wat er al staat om het te verversen (`_oudste_eerst`).
    Wat in het register staat (kernwetten) loopt via `register`; wat in `ZonderTekst` staat niet meer. Een mislukte wet telt hooguit één poging per nacht; de derde keer wordt ze
    `ZonderTekst` met de reden. Stopt `AANVULLEN_MARGE_MIN` minuten vóór het einde van de ronde.

    Een netwerkfout zegt niets over de wet en telt niet. De wet komt de volgende nacht wel achteraan, zodat een paar
    trage wetten vooraan het stelsel niet elke nacht op dezelfde plek stoppen (#331). Loopt ze dan weer vast terwijl
    de bron in diezelfde ronde andere wetten gaf, dan ligt het aan de wet en telt de poging wel."""
    for stelsel in stelsels:
        if not r.wil(stelsel):
            continue
        lijst, haal = _aanvullen_bron(stelsel)
        # ook `_wet_id`: het register heeft `cc/24/…` (CH) en `1915:218` (SE), de opgeslagen wet_id is anders
        kern = {i for w in register.WETTEN if w.stelsel == stelsel for i in (w.id, _wet_id(w))}
        if stelsel == "AU" and not r.droog:
            _au_doc_vrijgeven(r)
        with r.fabriek() as s:
            al = set(s.scalars(select(Wettekst.wet_id).where(Wettekst.stelsel_code == stelsel)))
            zonder = set(s.scalars(select(ZonderTekst.wet_id).where(ZonderTekst.stelsel_code == stelsel)))
        try:
            geldend = list(lijst())
            verouderd = (_cz_verouderd(r, set(geldend) - kern) if stelsel == "CZ"
                         else _no_verouderd(r, set(geldend) - kern) if stelsel == "NO"
                         else _es_verouderd(r, stelsel, set(geldend) - kern) if stelsel.split("-")[0] == "ES"
                         else _it_verouderd(r, set(geldend) - kern) if stelsel == "IT"
                         else _anders_dan_de_lijst(r, stelsel, set(geldend) - kern) if stelsel in ("EE", "LU")
                         else _mx_verouderd(r, set(geldend) - kern) if stelsel == "MX"
                         else _fj_verouderd(r, set(geldend) - kern) if stelsel == "FJ"
                         else set(_oudste_eerst(r, stelsel, set(geldend) - kern)))
        except Exception as e:  # het register van dit stelsel is nu niet op te halen: de andere stelsels gaan door
            r.meld(f"aanvullen {stelsel}: lijst niet op te halen: {_kort(e)}")
            if not r.droog:
                with r.fabriek() as s:
                    s.add(Bijwerking(bron="aanvullen", stelsel=stelsel, fouten=1, melding=f"lijst niet op te halen: {_kort(e)}"))
                    s.commit()
            continue
        pogingen = _lees_pogingen()
        vastgelopen = {i: net for i in geldend if (net := pogingen.get(f"{stelsel}:{i}", {}).get("net"))}
        # Eerst wat ontbreekt en nog niet vastliep, in de volgorde van het register; dan wat het langst geleden geprobeerd
        # is; als laatste wat er al staat en ververst wordt.
        ids = sorted((i for i in geldend if (i not in al or i in verouderd) and i not in zonder and i not in kern), key=lambda i: (i in verouderd, vastgelopen.get(i, "")))
        r.rest[stelsel] = len(ids)
        r.meld(f"aanvullen {stelsel}: {len(ids)} te gaan ({len(al)} aanwezig, {len(zonder)} zonder tekst)")

        netfouten = gelukt = 0
        vol: str | None = None

        def ophalen(i: str, stelsel=stelsel, haal=haal, vastgelopen=vastgelopen, verouderd=verouderd) -> Geparseerd | None:
            nonlocal netfouten, gelukt, vol
            try:
                g = haal(i)
                if g is None or not g.artikelen:
                    raise ImportOvergeslagen("de bron geeft geen tekst")
            except BronVol as e:  # geen poging en geen plek achteraan: deze wet is niet eens gevraagd
                vol = _kort(e)
                raise
            except httpx.TransportError as e:
                netfouten += 1
                _aanvullen_vastgelopen(r, stelsel, i, _vandaag())
                if i not in verouderd and gelukt and vastgelopen.get(i, _vandaag()) < _vandaag():  # op een eerdere dag ook al
                    _aanvullen_mislukt(r, stelsel, i, _kort(e), _vandaag())
                raise
            except Exception as e:
                netfouten = 0
                if i not in verouderd:
                    _aanvullen_mislukt(r, stelsel, i, _kort(e), _vandaag())
                else:  # een wet die er al staat houdt haar oude tekst en wordt niet `ZonderTekst`
                    _aanvullen_vastgelopen(r, stelsel, i, _vandaag())
                raise
            netfouten = 0
            gelukt += 1
            r.rest[stelsel] -= 1
            return g

        for i in ids:
            if vol:
                r.meld(f"aanvullen {stelsel}: {vol} (nog {r.rest[stelsel]} te gaan)")
                break
            if netfouten >= AANVULLEN_NETFOUTEN:
                r.meld(f"aanvullen {stelsel}: {netfouten} netwerkfouten op rij, morgen verder")
                break
            if stop is not None and time.monotonic() > stop:
                r.meld(f"aanvullen: tijd (nog {r.rest[stelsel]} te gaan voor {stelsel}); morgen verder")
                return
            yield Taak(sleutel=f"{stelsel}:{i}", stelsel=stelsel, wet_id=i, ontbreekt=True,
                       ophalen=lambda i=i, o=ophalen: o(i))


# Reden van een AU-Act die ZonderTekst werd omdat de API een binair Word-bestand (.doc) gaf (#416).
_AU_DOC_REDEN = ("BadZipFile", "word/document.xml")


def _au_doc_vrijgeven(r: Ronde) -> None:
    """AU-Acts die ZonderTekst werden door een .doc (`BadZipFile` of `KeyError: word/document.xml`) krijgen een nieuwe
    kans: `legau.haal_op` leest die nu via epub."""
    with r.fabriek() as s:
        rijen = s.scalars(select(ZonderTekst).where(ZonderTekst.stelsel_code == "AU", ZonderTekst.titel.like("overgeslagen na %")))
        vrij = [x for x in rijen if any(k in (x.titel or "") for k in _AU_DOC_REDEN)]
        for x in vrij:
            s.delete(x)
        if vrij:
            s.commit()
            r.meld(f"aanvullen AU: {len(vrij)} Acts vrijgegeven die ZonderTekst waren door een .doc-bestand")


def _aanvullen_vastgelopen(r: Ronde, stelsel: str, wet_id: str, vandaag: str) -> None:
    """Onthouden dat de bron voor deze wet geen antwoord gaf; geen poging, alleen een plek achteraan."""
    if r.droog:
        return
    d = _lees_pogingen()
    d[f"{stelsel}:{wet_id}"] = {**d.get(f"{stelsel}:{wet_id}", {"n": 0, "datum": ""}), "net": vandaag}
    _bewaar_pogingen(d)


def _aanvullen_mislukt(r: Ronde, stelsel: str, wet_id: str, reden: str, vandaag: str) -> None:
    """Eén poging per nacht tellen; bij `AANVULLEN_POGINGEN` mislukte nachten de wet als zonder tekst vastleggen."""
    if r.droog:
        return
    d = _lees_pogingen()
    rij = d.get(f"{stelsel}:{wet_id}", {"n": 0, "datum": ""})
    if rij["datum"] != vandaag:
        rij = {**rij, "n": rij["n"] + 1, "datum": vandaag}
    if rij["n"] >= AANVULLEN_POGINGEN:
        with r.fabriek() as s:
            s.merge(ZonderTekst(stelsel_code=stelsel, wet_id=wet_id, titel=f"overgeslagen na {rij['n']} nachten: {reden}"[:300],
                                gezien=now()))
            s.commit()
        d.pop(f"{stelsel}:{wet_id}", None)
        r.rest[stelsel] = max(0, r.rest.get(stelsel, 0) - 1)
    else:
        d[f"{stelsel}:{wet_id}"] = rij
    _bewaar_pogingen(d)


BRON_TAKEN: dict[str, Callable[[Ronde], Iterator[Taak]]] = {
    "register": _register, "fr": _fr, "de": _de, "nl": _nl, "nl-verdragen": _nl_verdragen, "partijen": _partijen,
    "mtdsg": _mtdsg,
    "pl": _pl,
    "eu-catalogus": _eu_catalogus, "eu": _eu, "find-case-law": _find_case_law,
    "insc": _insc, "zacc": _zacc, "nzsc": _nzsc, "aanvullen": _aanvullen,
}

"""Alle wetten van een bron in één keer: gesetze-im-internet.de (DE), het RIS (AT) en de geldende EU-handelingen (Cellar).

Downloaden en parsen gebeurt in een paar threads tegelijk, wegschrijven in één thread (SQLite). Een tweede run slaat
over wat er al is: DE op `wet_id`, EU op `wet_id` plus versie (een nieuwe consolidatie wordt wel opgehaald). Met
`opnieuw` wordt alles opnieuw opgehaald. Een fout bij één wet stopt de rest niet.

DE: elke wet en verordening uit `gii-toc.xml`, behalve die uit het register (BGB, HGB, …: die heeft `import-alles`
al, met systematiek). Citeerafkorting = `amtabk` of `jurabk` (PatG, GG, SGB 5).

EU: elke geldende verordening, richtlijn en elk kaderbesluit uit de catalogus (`eu-catalogus`), in het Duits, als
geconsolideerde tekst waar die bestaat. Bestaat een handeling niet in het Duits, dan Engels of Frans. De drie
verdragen (VEU, VWEU, Handvest) in alle zes talen van de interface.

AT: alle geldende Bundesgesetze (BG) en Bundesverfassungsgesetze (BVG) uit het RIS, één pagina per wet. De OGD-API
vraagt twee seconden tussen verzoeken en geen parallelle verbindingen; daarom één thread en crawl-delay 2.

NL-verdragen: alle geldende verdragen uit het BWB (BWBV-reeks), met elke taalversie uit de toestand-XML als eigen
Wettekst onder stelsel NL.

DK: alle geldende love en lovbekendtgørelser uit de zoek-API van Retsinformation, als LexDania-XML via ELI.

PL: alle geldende ustawy uit de ELI-API van de Sejm. Metadata gaat vóór de pdf; alleen een nieuwe tekst jednolity
wordt gedownload. Lege of te grote pdf's komen in `ZonderTekst` terecht en worden niet als fout herhaald.
"""
from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import EuHandeling, EuTitel, Wettekst, ZonderTekst, now
from ..services import eunamen
from . import Geparseerd, bwb, cellar, eurlex, gii, http, register, retsinformation, retsinformation_register, sejm, sejm_register, store
from .http import client

Melder = Callable[[str], None]


def _parallel(taken: Iterable, werk: Callable, schrijf: Callable, parallel: int, melder: Melder, elke: int = 50) -> dict[str, int]:
    """`werk(taak)` in threads (downloaden + parsen), `schrijf(taak, uitkomst)` hier; uitkomst None = overgeslagen."""
    tel = dict(nieuw=0, overgeslagen=0, fout=0)
    taken = list(taken)
    begin = time.time()
    with ThreadPoolExecutor(max_workers=parallel) as pool:
        # Een begrensde wachtrij: `parallel` downloads tegelijk, en nooit meer dan een paar documenten in het geheugen.
        rij: deque = deque()
        volgende = iter(taken)

        def vul() -> None:
            while len(rij) < parallel * 2:
                t = next(volgende, _KLAAR)
                if t is _KLAAR:
                    return
                rij.append((t, pool.submit(werk, t)))

        vul()
        i = 0
        while rij:
            taak, toekomst = rij.popleft()
            vul()
            i += 1
            try:
                uit = toekomst.result()
            except Exception as e:  # netwerk, parser: melden en door
                tel["fout"] += 1
                melder(f"FOUT {taak}: {type(e).__name__}: {e}"[:300])
                uit = False
            if uit is None:
                tel["overgeslagen"] += 1
            elif uit is not False:
                schrijf(taak, uit)
                tel["nieuw"] += 1
            if i % elke == 0:
                melder(f"{i}/{len(taken)} · {tel} · {time.time() - begin:.0f}s")
    return tel


_KLAAR = object()


# --- DE -----------------------------------------------------------------------------

def duitsland(sessie: Callable[[], Session], parallel: int = 4, limiet: int | None = None, opnieuw: bool = False,
              melder: Melder = print) -> dict[str, int]:
    register_ids = {w.id.lower() for w in register.WETTEN if w.stelsel == "DE"}
    with sessie() as s:
        al = set(s.scalars(select(Wettekst.wet_id).where(Wettekst.stelsel_code == "DE")))
    taken = [kurz for _, kurz in gii.toc() if kurz.lower() not in register_ids and (opnieuw or kurz.lower() not in al)]
    taken = taken[:limiet] if limiet else taken
    melder(f"DE: {len(taken)} wetten op te halen ({len(al)} al aanwezig)")
    c = client(timeout=120.0)
    s = sessie()

    def werk(kurz: str) -> Geparseerd | None:
        r = c.get(gii.URL.format(kurz=kurz))
        if r.status_code == 404:
            return None
        r.raise_for_status()
        g = gii.parse_zip(r.content, kurz.lower(), gii.URL.format(kurz=kurz))
        return g if g.artikelen else None

    n = 0

    def schrijf(kurz: str, g: Geparseerd) -> None:
        nonlocal n
        store.sla_op(s, "DE", g, (g.afkorting or kurz.upper())[:60], kern=False, vervang=True)
        n += 1
        if n % 25 == 0:
            s.commit()
            s.expunge_all()  # expire_on_commit staat uit: zonder dit blijven alle teksten in het geheugen

    try:
        tel = _parallel(taken, werk, schrijf, parallel, melder)
        s.commit()
    finally:
        s.close()
        c.close()
    return tel


# --- AT -----------------------------------------------------------------------------

def oostenrijk(sessie: Callable[[], Session], limiet: int | None = None, opnieuw: bool = False,
               melder: Melder = print) -> dict[str, int]:
    from . import ris, ris_register

    with sessie() as s:
        al = set(s.scalars(select(Wettekst.wet_id).where(Wettekst.stelsel_code == "AT")))
    taken = [nr for nr in sorted(ris_register.geldende_gesetze()) if opnieuw or nr not in al]
    taken = taken[:limiet] if limiet else taken
    melder(f"AT: {len(taken)} wetten op te halen ({len(al)} al aanwezig)")
    s = sessie()
    n = 0

    def werk(nr: str) -> Geparseerd | None:
        g = ris.haal_op(nr)
        return g if g.artikelen else None

    kern_wetten = {w.id: w for w in register.WETTEN if w.stelsel == "AT"}

    def schrijf(nr: str, g: Geparseerd) -> None:
        nonlocal n
        kern = kern_wetten.get(nr)
        store.sla_op(s, "AT", g, wet=kern.wet if kern else None, kern=kern is not None, vervang=kern is None)
        n += 1
        if n % 25 == 0:
            s.commit()
            s.expunge_all()

    try:
        # Eén thread: de OGD-API van het RIS verbiedt parallelle verbindingen.
        tel = _parallel(taken, werk, schrijf, 1, melder)
        s.commit()
    finally:
        s.close()
    return tel


# --- NL: verdragen (BWBV) -----------------------------------------------------------

def nl_verdragen(sessie: Callable[[], Session], parallel: int = 4, limiet: int | None = None, opnieuw: bool = False,
                 melder: Melder = print) -> dict[str, int]:
    """Alle geldende verdragen uit het BWB, met elke taalversie als eigen Wettekst onder stelsel NL."""
    regelingen = bwb.geldende(soorten=("verdrag",))
    with sessie() as s:
        al = dict(s.execute(select(Wettekst.wet_id, Wettekst.versie).where(Wettekst.stelsel_code == "NL")).all())
    aanwezig = sum(1 for r in regelingen if al.get(r.id) == r.versie)
    taken = [r for r in regelingen if opnieuw or al.get(r.id) != r.versie]
    taken = taken[:limiet] if limiet else taken
    melder(f"NL verdragen: {len(taken)} verdragen op te halen ({aanwezig} al aanwezig)")
    c = client(timeout=120.0)
    s = sessie()

    def werk(reg: bwb.Regeling) -> list[tuple[str, str, Geparseerd]] | None:
        r = c.get(reg.url)
        r.raise_for_status()
        versies = [(taal, soort, g) for taal, soort, g in bwb.parse_verdrag(r.content, reg.id, reg.url) if g.artikelen]
        return versies or None

    n = 0

    def schrijf(reg: bwb.Regeling, versies: list[tuple[str, str, Geparseerd]]) -> None:
        nonlocal n
        for taal, _soort, g in versies:
            g.wet_id = reg.id if taal == "nl" else f"{reg.id}.{taal}"
            store.sla_op(s, "NL", g, wet=None, taal=taal, kern=False, vervang=True)
        n += 1
        if n % 25 == 0:
            s.commit()
            s.expunge_all()

    try:
        tel = _parallel(taken, werk, schrijf, parallel, melder)
        s.commit()
    finally:
        s.close()
        c.close()
    return tel


# --- DK: geldende love en lovbekendtgørelser (Retsinformation, ELI) -------------------

def denemarken(sessie: Callable[[], Session], parallel: int = 4, limiet: int | None = None, opnieuw: bool = False,
               melder: Melder = print) -> dict[str, int]:
    """Alle geldende love en lovbekendtgørelser ophalen (LexDania-XML via ELI)."""
    ids = sorted(retsinformation_register.geldende_love())
    kern_wetten = {w.id: w for w in register.WETTEN if w.stelsel == "DK"}
    with sessie() as s:
        al = {w for (w,) in s.execute(select(Wettekst.wet_id).where(Wettekst.stelsel_code == "DK")) if w}
    taken = [i for i in ids if opnieuw or i not in al]
    taken = taken[:limiet] if limiet is not None else taken
    melder(f"DK: {len(taken)} wetten op te halen ({len(al)} al aanwezig)")
    s = sessie()
    n = 0

    def werk(wet_id: str) -> Geparseerd:
        return retsinformation.haal_op(wet_id)

    def schrijf(wet_id: str, g: Geparseerd) -> None:
        nonlocal n
        kern = kern_wetten.get(wet_id)
        store.sla_op(s, "DK", g, wet=kern.wet if kern else None, kern=kern is not None, vervang=kern is None)
        n += 1
        if n % 25 == 0:
            s.commit()
            s.expunge_all()

    try:
        tel = _parallel(taken, werk, schrijf, parallel, melder)
        s.commit()
    finally:
        s.close()
    return tel


# --- PL: geldende ustawy (ELI) ---------------------------------------------------------

def _laatste_versies(s: Session, stelsel: str) -> dict[str, str]:
    """De versie van de laatst opgehaalde tekst per wet, zonder artikelen te laden."""
    rijen = s.execute(select(Wettekst.wet_id, Wettekst.versie).where(Wettekst.stelsel_code == stelsel)
                      .order_by(Wettekst.wet_id, Wettekst.opgehaald.desc(), Wettekst.id.desc())).all()
    uit: dict[str, str] = {}
    for wet_id, versie in rijen:
        uit.setdefault(wet_id, versie)
    return uit


def polen(sessie: Callable[[], Session], parallel: int = 1, limiet: int | None = None, opnieuw: bool = False,
          melder: Melder = print) -> dict[str, int]:
    """Alle geldende ustawy controleren; alleen nieuwe teksten jednolity als pdf ophalen."""
    if parallel != 1:
        raise ValueError("PL wordt altijd met parallel=1 opgehaald")
    regelingen = sejm_register.geldende()
    kern_wetten = {w.id: w for w in register.WETTEN if w.stelsel == "PL"}
    with sessie() as s:
        al = _laatste_versies(s, "PL")
        gemarkeerd = set(s.scalars(select(ZonderTekst.wet_id).where(ZonderTekst.stelsel_code == "PL")))
    leeg_zonder_tekst = gemarkeerd.difference(al)
    taken = [u for u in regelingen if opnieuw or u.id not in leeg_zonder_tekst]
    taken = taken[:limiet] if limiet is not None else taken
    melder(f"PL: {len(taken)} wetten controleren ({len(al)} met tekst, {len(leeg_zonder_tekst)} eerder zonder tekst)")
    s = sessie()
    n = 0
    leeg = 0

    def werk(regeling: sejm_register.Ustawa) -> Geparseerd | None:
        try:
            return sejm.haal_op(regeling.id, titel=regeling.titel,
                                bestaande_versie=None if opnieuw else al.get(regeling.id))
        except http.Ongewijzigd:
            return None
        except sejm.PdfTeGroot as e:
            melder(f"PL {regeling.id}: overgeslagen: {e}"[:300])
            # Zo blijft ook een te grote scan uit de volgende automatische ronde; --opnieuw probeert haar weer.
            return Geparseerd(wet_id=regeling.id, titel=regeling.titel, versie="", bron_url=None)

    def schrijf(regeling: sejm_register.Ustawa, g: Geparseerd) -> None:
        nonlocal n, leeg
        if not g.artikelen:
            leeg += 1
            s.merge(ZonderTekst(stelsel_code="PL", wet_id=regeling.id, titel=g.titel[:300], gezien=now()))
            melder(f"PL {regeling.id}: geen bruikbare pdf-tekst; ZonderTekst vastgelegd")
        else:
            if marker := s.get(ZonderTekst, ("PL", regeling.id)):
                s.delete(marker)
            kern = kern_wetten.get(regeling.id)
            store.sla_op(s, "PL", g, kern.wet if kern else None, kern=kern is not None, vervang=kern is None)
        n += 1
        if n % 25 == 0:
            s.commit()
            s.expunge_all()

    try:
        tel = _parallel(taken, werk, schrijf, 1, melder)
        s.commit()
    finally:
        s.close()
    tel["nieuw"] -= leeg
    tel["zonder_tekst"] = leeg
    return tel


# --- EU -----------------------------------------------------------------------------

def consolidaties(c) -> dict[str, str]:
    """CELEX van een handeling → CELEX van haar nieuwste geconsolideerde versie."""
    # Zonder ORDER BY/OFFSET: met paginering geeft de endpoint een 500 op deze groepering; het resultaat (±11.000
    # rijen) past in één antwoord.
    rijen = cellar._query(c, """SELECT ?bc (MAX(STR(?cc)) AS ?laatste) WHERE {
  ?cons cdm:act_consolidated_based_on_resource_legal ?b ; cdm:resource_legal_id_celex ?cc .
  ?b cdm:resource_legal_id_celex ?bc .
} GROUP BY ?bc""")
    return {r["bc"]: r["laatste"] for r in rijen if r.get("bc") and r.get("laatste")}


def _download_met_terugval(celex: str, tekst_celex: str, taal: str, c, datum: str | None = None) -> tuple[Geparseerd, str] | None:
    for t in (taal, "en", "fr") if taal == "de" else (taal,):
        doc = eurlex.download(tekst_celex, t, c)
        if doc is None and tekst_celex != celex:  # geconsolideerde tekst niet in deze taal: de oorspronkelijke
            doc = eurlex.download(celex, t, c)
            if doc is not None:
                tekst_celex = celex
        if doc is not None:
            versie = (eurlex.versie_van(tekst_celex) + " (konsolidiert)") if tekst_celex.startswith("0") else (datum or eurlex.versie_van(tekst_celex))
            url = eurlex.EURLEX.format(taal=t.upper(), celex=tekst_celex.split("/")[0])
            return eurlex.parse(doc, celex, url, taal=t, versie=versie), t
    return None


def europa(sessie: Callable[[], Session], parallel: int = 4, limiet: int | None = None, opnieuw: bool = False,
           alleen_verdragen: bool = False, melder: Melder = print) -> dict[str, int]:
    c = cellar.verbinding()
    with sessie() as s:
        handelingen = list(s.scalars(select(EuHandeling)))
        catalogus = [(h.celex, h.soort, h.nummer) for h in handelingen]
        datums = {h.celex: h.datum.isoformat() for h in handelingen if h.datum}
        titels = dict(s.execute(select(EuTitel.celex, EuTitel.titel).where(EuTitel.taal == "de")).all())
        nl_titels = {h.celex: h.titel for h in handelingen}
        # Alleen de kolommen: hele Wettekst-rijen laden zou alle al geïmporteerde teksten in het geheugen zetten.
        al = {(w, t): v for w, t, v in s.execute(select(Wettekst.wet_id, Wettekst.taal, Wettekst.versie)
                                                 .where(Wettekst.stelsel_code == "EU"))}
    eunamen.laad(catalogus)
    cons = {} if alleen_verdragen else consolidaties(c)
    melder(f"EU: {len(catalogus)} handelingen in de catalogus, {len(cons)} met een geconsolideerde versie")

    # (celex, tekst-celex, taal, sleutel, kern)
    taken: list[tuple[str, str, str, str, bool]] = []
    for celex, wet in eunamen.VERDRAGEN.items():
        for taal in eunamen.TALEN:
            if opnieuw or (celex if taal == "de" else f"{celex}.{taal}", taal) not in al:
                taken.append((celex, f"{celex}/TXT", taal, wet, True))
    if not alleen_verdragen:
        kern_namen = set(eunamen.BIJNAAM.values()) | set(register_eu_namen())
        for celex, soort, nummer in sorted(catalogus):
            tekst = cons.get(celex, celex)
            versie = eurlex.versie_van(tekst)
            if not opnieuw and str(al.get((celex, "de")) or "").startswith(versie) and tekst.startswith("0"):
                continue
            if not opnieuw and (celex, "de") in al and not tekst.startswith("0"):
                continue
            wet = eunamen.sleutel(celex, soort, nummer)
            taken.append((celex, tekst, "de", wet, wet in kern_namen))
    taken = taken[:limiet] if limiet else taken
    melder(f"EU: {len(taken)} teksten op te halen")
    s = sessie()
    n = 0

    def werk(taak):
        celex, tekst, taal, _, _ = taak
        return _download_met_terugval(celex, tekst, taal, c, eunamen.VERDRAG_DATUM if celex in eunamen.VERDRAGEN else datums.get(celex))

    def schrijf(taak, uitkomst) -> None:
        nonlocal n
        celex, _, gevraagd, wet, kern = taak
        g, taal = uitkomst
        if celex in eunamen.VERDRAGEN:
            g.titel = eunamen.titel(wet, taal) or g.titel
            g.wet_id = celex if gevraagd == "de" else f"{celex}.{gevraagd}"
        else:
            g.titel = titels.get(celex) or nl_titels.get(celex) or g.titel
        store.sla_op(s, "EU", g, wet, taal=taal, kern=kern, vervang=True)
        n += 1
        if n % 20 == 0:
            s.commit()
            s.expunge_all()

    try:
        tel = _parallel(taken, werk, schrijf, parallel, melder)
        s.commit()
    finally:
        s.close()
        c.close()
    return tel


def taalversies(sessie: Callable[[], Session], celexen: list[str] | None = None, talen: tuple[str, ...] | None = None,
                opnieuw: bool = False, melder: Melder = print) -> int:
    """De belangrijke EU-handelingen (`wetboek.BELANGRIJK`) ook in de andere talen dan Duits: wie "art. 82 AVG" typt,
    wil de Nederlandse tekst, en taalversies naast elkaar zijn bij uitleg van Unierecht vaak het punt.

    Elke versie krijgt het wet_id `<celex>.<taal>` en dezelfde sleutel (`wet`) als de Duitse, zoals de verdragen. Een
    taal die EUR-Lex niet heeft, wordt overgeslagen (geen terugval naar een andere taal). Geeft het aantal opgeslagen teksten."""
    from ..services.wetboek import BELANGRIJK

    talen = talen or tuple(t for t in eunamen.TALEN if t != "de")
    with sessie() as s:
        duits = {w.wet_id: (w.wet, w.versie, w.titel) for w in s.scalars(select(Wettekst).where(
            Wettekst.stelsel_code == "EU", Wettekst.taal == "de", Wettekst.wet_id.in_(celexen or BELANGRIJK["EU"])))}
        al = {w for (w,) in s.execute(select(Wettekst.wet_id).where(Wettekst.stelsel_code == "EU"))}
        datums = {h.celex: h.datum.isoformat() for h in s.scalars(select(EuHandeling).where(EuHandeling.celex.in_(list(duits)))) if h.datum}
    c = cellar.verbinding()
    cons = consolidaties(c)
    n = 0
    try:
        for celex, (wet, _versie, _titel) in sorted(duits.items()):
            if celex in eunamen.VERDRAGEN:
                continue  # die staan er al in zes talen
            for taal in talen:
                if not opnieuw and f"{celex}.{taal}" in al:
                    continue
                uit = _download_met_terugval(celex, cons.get(celex, celex), taal, c, datums.get(celex))
                if uit is None or uit[1] != taal:
                    melder(f"EU {celex} {taal}: niet bij EUR-Lex")
                    continue
                g, _t = uit
                g.wet_id = f"{celex}.{taal}"
                with sessie() as s:
                    store.sla_op(s, "EU", g, wet, taal=taal, kern=True, vervang=True)
                    s.commit()
                n += 1
                melder(f"EU {celex} {taal}: {len(g.artikelen)} artikelen")
    finally:
        c.close()
    return n


def register_eu_namen() -> list[str]:
    from ..services.artikelen import regels
    return list(regels("EU").andere)

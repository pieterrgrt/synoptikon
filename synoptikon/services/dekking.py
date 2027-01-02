"""Dekking: hoe compleet is elk stelsel? De noemer is wat het officiële register als geldend noemt, de teller wat
daarvan in Synoptikon staat. Zo betekent 'compleet' iets meetbaars.

Per stelsel één methode:

* `register` — er is een officiële lijst om tegen te meten:
  - DE: de inhoudsopgave van gesetze-im-internet.de (alle bundeswetten en -verordeningen);
  - NL: de BWB-lijst van geldende wetten, rijkswetten, AMvB's en rijks-AMvB's (`bwb.SOORTEN`);
  - CH: de geldende Bundesgesetze in de Fedlex SR, plus de Bundesverfassung;
  - PL: de geldende ustawy in de Dziennik Ustaw uit de ELI-API van de Sejm (zonder wijzigings- en ratificatiewetten);
  - RO: de geldende legi, coduri en de Constituție uit de zoekdienst van het Portal Legislativ (zonder de als ACT ABROGAT gemarkeerde);
  - EE: de geldende seadused uit de categorie `seadused` van de zoek-API van Riigi Teataja (zonder kehtetud en tulevikud);
  - LU: de geldende consolidaties uit de SPARQL-dienst van Legilux (`inForceStatus` applicable);


  - LT: de geldende Įstatymai en de Konstitucija uit de open data van data.gov.lt (zonder wijzigingswetten);
  - IE: de geldende Acts of the Oireachtas uit de Classified List of In-Force Legislation van de Law Reform Commission (36 rubrieken; de Constitution staat er niet in);
  - JE: de geldende Jersey Laws (L_) uit de zoek-API van jerseylaw.je (Current Laws; zonder Orders en Orders in Council);
  - JP: de geldende wetten (法律) en de grondwet uit de e-Gov 法令検索 (API v2);
  - AU: de geldende principal Acts van de Commonwealth in het Federal Register of Legislation;
  - AU-QLD, AU-TAS, AU-WA, AU-NT, AU-SA: de geldende Acts uit de lijst op de site van de staat (`importers/au_staten_register.py`);
  - NZ: de geldende principal public Acts uit de New Zealand Legislation API (v0);
  - CZ: de geldende zákony en de Ústava uit de open data van e-Sbírka (zonder wijzigingswetten);
  - CA: de geconsolideerde federale Acts uit `lookup/lookup.xml` van justicecanada/laws-lois-xml (zonder de Constitution Acts);
  - EU: de catalogus van geldende handelingen uit Cellar (tabel `eu_handeling`, bijgehouden door `bijwerken`);
  - US: de titels van de US Code (laatste release point van uscode.house.gov);
  - US-TX: alle hoofdstukken van de Texas Statutes uit de zips per wetboek (`importers/texas_register.py`, #519);
  - US-WA: alle hoofdstukken van de Revised Code of Washington uit de mappen van de wetgever (`importers/washington_register.py`, #520);
  - US-PA: alle titles van de Pennsylvania Consolidated Statutes, zonder de niet-gecodificeerde wetten (`importers/pennsylvania_register.py`, #537);
  - US-SC: alle hoofdstukken van de South Carolina Code of Laws uit de lijst per title (`importers/south_carolina_register.py`, #536);
  - US-DE: alle hoofdstukken van de Delaware Code uit de titlepagina's (`importers/delaware_register.py`, #553);
  - US-MN: alle hoofdstukken van de Minnesota Statutes uit de delen van de Table of Chapters (`importers/minnesota_register.py`, #521);
  - MX: alle federale wetten uit /leyes.php van Orden Jurídico Nacional (`importers/ordenjuridico_register.py`, #570);
  - US-CT: alle hoofdstukken en articles van de General Statutes of Connecticut uit de titlepagina's (`importers/connecticut_register.py`, #539);
  - US-IA: alle hoofdstukken van de Iowa Code uit de lijst per title, zonder de gereserveerde (`importers/iowa_register.py`, #563);
  - US-ND: alle hoofdstukken van de North Dakota Century Code met secties, uit de lijst van de wetgever (`importers/northdakota_register.py`, #564);
  - US-WV: alle articles van de West Virginia Code uit de sitemap van de wetgever (`importers/westvirginia_register.py`, #565);
  - US-SD: alle hoofdstukken van de South Dakota Codified Laws uit de sitemap van de wetgever (`importers/southdakota_register.py`, #538);
  - BS, TO, MH: alle geldende principal Acts uit de lijst van de site (Bahamas Laws Online, AGO Tonga, Acts of the Nitijela), zonder
    ingetrokken wetten, subordinate legislation en amending Acts (`importers/pacleg_register.py`, #569);
  - US-CA: de geldende codes in CODES_TBL.dat van de Californische PUBINFO-download;
  - FR: de codes uit de LEGI-dump, als die er is;
  - UN: de MTDSG-lijst van verdragen neergelegd bij de Secretaris-Generaal (alle 29 hoofdstukken);
  - ES: de geldende staatswetten met rang van wet (Constitución, LO, Ley, RDL, RD-ley) en de codes uit de BOE legislación consolidada;
  - IT: de geldende leggi, decreti legislativi en Codici uit de Normattiva Open Data (dati.normattiva.it), afgebakend
    op titel (`importers/afbakening.py`);
  - IT: de geldende leggi, decreti legislativi en Codici uit de Normattiva Open Data (dati.normattiva.it);
  - ES-CT, ES-AR, ES-NC, ES-PV, ES-GA, ES-IB: de geldende wetten van de deelstaat met rang van wet (Ley, Ley Foral, Decreto Legislativo, Decreto-ley) uit de BOE legislación consolidada;
  - NO: alle geldende wetten in de Lovdata-dataset "Gjeldende lover";
  - HK: de geldende principal Ordinances uit de open data van Hong Kong e-Legislation (DoJ), zonder de ingetrokken.
  - SE: de geldende lagar, balkar en grundlagar in de SFST van Riksdagens öppna data;
  - AT: de geldende Bundesgesetze (BG) en Bundesverfassungsgesetze (BVG) in het RIS (Bundesrecht konsolidiert);
  - EN: de Atom-feed van de UK Public General Acts (ukpga); de feed geeft geen extent, dus ook wetten buiten
    Engeland en Wales en ingetrokken wetten staan erin;
  - SC: de Atom-feed van de Acts of the Scottish Parliament (asp); de feed geeft geen extent, dus UK Public
    General Acts die ook voor Schotland gelden ontbreken en ingetrokken wetten staan erin;
  - GB-NIR: de Atom-feeds van de Acts of the Northern Ireland Assembly (nia) en de Northern Ireland Orders in
    Council (nisi); de feed geeft geen extent, dus UK Public General Acts voor Noord-Ierland ontbreken en
    ingetrokken wetten staan erin;
  - DK: de geldende love (LOV) en lovbekendtgørelser (LBK) uit de zoek-API van Retsinformation (zonder historische LBK's en wijzigingswetten);
  - CL: de geldende Ley, Código, Decreto con Fuerza de Ley en Decreto Ley in de zoekdienst van LeyChile (BCN), zonder de derogadas en
    met de afbakening van `importers/afbakening.py` (#372);
  - RS: de geldende Закон, Законик en Устав onder de rubriekenboom van het Pravno-informacioni sistem (reg…/api/regAreas
    en lawsAndSubareas; het ELI-pad via GetEliInfoByGuid), samen met de vijf kernwetten uit `register_rs.py` (#550);
  - BR: de geldende federale leis, leis complementares en decretos-leis uit de catalogus van Normas.leg.br (SIGEN), zonder de ingetrokken;
  - QC: de geldende wetten (status J, à jour) uit `Statutes_FR_Status.txt` in de zip van Données Québec;
  - TR: de geldende kanunlar uit de Kanunlar-tab van mevzuat.gov.tr (zonder de mülga);
  - UN: de MTDSG-lijst van verdragen neergelegd bij de Secretaris-Generaal (alle 29 hoofdstukken).
* `beste_bron` — er is geen officieel register; de noemer is de beste openbare bron, en `bron` zegt welke.
  - UN: de MTDSG-lijst van verdragen neergelegd bij de Secretaris-Generaal (alle 29 hoofdstukken).
* `beste_bron` — er is geen officieel register; de noemer is de beste openbare bron, en `bron` zegt welke:
  - ID: de geldende Undang-Undang uit de JSON-API van JDIH Setneg (de lijst begint in 1983);
  - ZA: vijf beschikbare geconsolideerde kernwetten van justice.gov.za, nadrukkelijk geen volledig wettenregister.
* `selectie` — er is (nog) geen importer die het hele register kan lezen; de noemer is dan alleen onze eigen keuze
  uit `register.WETTEN`. Dat percentage zegt niets over het stelsel zelf en wordt ook zo getoond.
* `geen_bron` — er is niets om tegen te meten (ook geen eigen selectie); de reden komt uit de inventaris
  (`importers/bronnen_wereld.py`) en er staat geen percentage, niet 0/0.

`wereld()` zet daar de hele inventaris naast, per werelddeel of per rechtsfamilie, zodat ook de stelsels zonder
meting in het overzicht staan.

`synoptikon dekking` meet en schrijft één rij per stelsel in `dekking`; de pagina /dekking toont ze.

Een volledige meting duurt ongeveer twee uur, bijna alles wachten: `http.py` houdt zich aan de Crawl-delay van de
bronnen, en alleen de feed van legislation.gov.uk (EN) is al 879 pagina's met 5 seconden ertussen, dus 73 minuten.
`meet_alles` haalt elke lijst daarom op in een eigen proces met een tijdgrens (`tijdgrens`): een bron die echt hangt,
wordt afgebroken en krijgt een `fout`, en de volgende komt gewoon aan de beurt."""
from __future__ import annotations

import fcntl
import json
import multiprocessing
import os
import signal
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import session_factory
from ..importers import http
from ..models import Dekking, DekkingRegister, EuHandeling, Stelsel, Wettekst, ZonderTekst, now

_MAX_ONTBREKEND = 200
# Metingen naast een stelsel, zonder eigen stelselrij: sleutel → stelsel waar ze bij horen.
EXTRA = {"NL-VDR": "NL"}


@dataclass
class Meting:
    methode: str
    bron: str | None
    officieel: set[str]
    reden: str | None = None


def _geen_bron(stelsel: str) -> Meting:
    """Niets om tegen te meten: wat de inventaris over het stelsel weet (gepland, of waarom er geen bron is)."""
    from ..importers import bronnen_wereld

    inv = bronnen_wereld.per_code().get(stelsel)
    reden = inv and inv.reden
    if inv and inv.status == "gepland":
        reden = f"gepland: {reden}" if reden else "gepland"
    return Meting("geen_bron", inv and inv.bron, set(), reden or "nog niet onderzocht")


def _aanwezig(db: Session, stelsel: str) -> set[str]:
    return {w for (w,) in db.execute(select(Wettekst.wet_id).where(Wettekst.stelsel_code == stelsel)) if w}


def _zonder_tekst(db: Session, stelsel: str) -> set[str]:
    """Wat in het register staat maar waarvan de bron geen tekst geeft (tabel `zonder_tekst`)."""
    return set(db.scalars(select(ZonderTekst.wet_id).where(ZonderTekst.stelsel_code == stelsel))) - _aanwezig(db, stelsel)


def _zonder_lege(db: Session, stelsel: str, bron: str, lijst: set[str]) -> Meting:
    """`lijst` zonder de wetten waarvan de aanvulronde vaststelde dat er geen tekst is of dat ze ingetrokken zijn. Een wet
    die om een andere reden mislukte (de server gaf een fout), blijft meetellen."""
    leeg = lijst & set(db.scalars(select(ZonderTekst.wet_id).where(
        ZonderTekst.stelsel_code == stelsel,
        ZonderTekst.titel.contains("de bron geeft geen tekst") | ZonderTekst.titel.contains("ingetrokken per"))))
    leeg -= _aanwezig(db, stelsel)
    return Meting("register", f"{bron} ({len(leeg)} zonder tekst of ingetrokken tellen niet mee)" if leeg else bron, lijst - leeg)


def _de(db: Session) -> Meting:
    from ..importers import gii

    lijst = {kurz.lower() for _, kurz in gii.toc()}
    # Waarvan de bron alleen de titel geeft, valt niets op te halen; hoeveel dat er zijn, staat erbij.
    leeg = lijst & _zonder_tekst(db, "DE")
    bron = "gesetze-im-internet.de: alle Gesetze und Verordnungen des Bundes"
    return Meting("register", f"{bron} ({len(leeg)} met alleen een titel tellen niet mee)" if leeg else bron, lijst - leeg)


def _nl(db: Session) -> Meting:
    from ..importers import bwb

    return Meting("register", "BWB: geldende wetten, rijkswetten, AMvB's en rijks-AMvB's",
                  {r.id for r in bwb.geldende()})


def _nl_verdragen(db: Session) -> Meting:
    from ..importers import bwb

    lijst = {r.id for r in bwb.geldende(soorten=("verdrag",))}
    # Een verdrag met alleen een andere taal dan Nederlands staat er als BWBV….en: ook dat is aanwezig.
    leeg = lijst & (_zonder_tekst(db, "NL") - {w.split(".")[0] for w in _aanwezig(db, "NL")})
    bron = "BWB: geldende verdragen (BWBV-reeks)"
    return Meting("register", f"{bron} ({len(leeg)} zonder tekst in het XML tellen niet mee)" if leeg else bron, lijst - leeg)


def _es(db: Session) -> Meting:
    from ..importers import boe_register

    return Meting("register", "BOE legislación consolidada: geldende staatswetten met rang van wet (Constitución, LO, Ley, RDL, RD-ley) en de codes",
                  boe_register.geldende_wetten())


def _es_deelstaat(stelsel: str, naam: str) -> Meting:
    from ..importers import boe_register

    return Meting("register", f"BOE legislación consolidada: geldende wetten van {naam} met rang van wet",
                  boe_register.geldende_regionale_wetten(stelsel))


def _ch(db: Session) -> Meting:
    from ..importers import fedlex

    return Meting("register", "Fedlex SR: geldende Bundesgesetze en de Bundesverfassung", fedlex.geldende_bundesgesetze())


def _pl(db: Session) -> Meting:
    from ..importers import sejm_register

    return Meting("register", "ELI-API van de Sejm: geldende ustawy in de Dziennik Ustaw (zonder wijzigings- en ratificatiewetten)",
                  sejm_register.geldende_ustawy())


def _cl(db: Session) -> Meting:
    from ..importers import afbakening, leychile_register

    sel = leychile_register.afgebakend()
    return Meting("register",
                  "LeyChile (BCN, zoekdienst): geldende Ley, Código, Decreto con Fuerza de Ley en Decreto Ley, zonder "
                  "derogadas, begrotings- en wijzigingswetten, verdragen, regelingen voor één persoon, plaats of goed, "
                  "overheidspersoneel en wetten van vóór 1925 buiten de kernonderwerpen "
                  f"({afbakening.getal(sel.aantal_buiten)} buiten de telling)",
                  sel.binnen)


def _br(db: Session) -> Meting:
    from ..importers import afbakening, normasleg_register

    sel = normasleg_register.afgebakend()
    return Meting("register",
                  "Normas.leg.br / SIGEN (Congresso Nacional): geldende federale leis, leis complementares en "
                  "decretos-leis, zonder ingetrokken wetten, krediet-, begrotings- en wijzigingswetten, regelingen voor "
                  "één persoon, plaats of project, herdenkingen, overheidspersoneel en wetten van vóór 1946 buiten de "
                  f"kernonderwerpen ({afbakening.getal(sel.aantal_buiten)} buiten de telling)",
                  sel.binnen)


def _qc(db: Session) -> Meting:
    from ..importers import quebec_register

    return Meting("register",
                  "Données Québec (ministère de la Justice): Statutes_FR_Status.txt, geldende wetten "
                  "(À jour, J), zonder abrogées en remplacées",
                  quebec_register.geldende_wetten())


def _tr(db: Session) -> Meting:
    from ..importers import mevzuat_register

    return Meting("register", "mevzuat.gov.tr: geldende kanunlar (Kanunlar-tab, zonder mülga)",
                  mevzuat_register.geldende_wetten())


def _ro(db: Session) -> Meting:
    from ..importers import legislatie_ro_register

    return Meting("register",
                  "Portal Legislativ (legislatie.just.ro): geldende legi, coduri en de Constituție, zonder de als ACT ABROGAT gemarkeerde",
                  legislatie_ro_register.geldende_legi())


def _ee(db: Session) -> Meting:
    from ..importers import riigiteataja_register

    return Meting("register",
                  "Riigi Teataja: geldende seadused (categorie seadused), zonder kehtetud en tulevikud",
                  set(riigiteataja_register.geldende_seadused()))


def _fi(db: Session) -> Meting:
    from ..importers import finlex_register

    return Meting("register", "Finlex open data: geldende wetten (laki, typeStatute act, isInForce), zonder asetukset",
                  finlex_register.geldende_wetten())


def _li(db: Session) -> Meting:
    from ..importers import lilex_register

    return Meting("register",
                  "Lilex (gesetze.li): geldende wetten uit de Gebietssystematik (Landesrecht, zonder staatsverdragen en zonder verordeningen, "
                  "kundmachungen en besluiten; afgeleid uit de titel)",
                  lilex_register.geldende_wetten())


def _ge(db: Session) -> Meting:
    from ..importers import matsne_register

    return Meting("register", "Matsne: geldende wetten (documentsoort კანონი, status მოქმედი, geconsolideerde hoofdtekst)",
                  matsne_register.geldende_wetten())


def _lu(db: Session) -> Meting:
    from ..importers import legilux_register

    return Meting("register",
                  "Legilux (SPARQL): geldende consolidaties (inForceStatus applicable)",
                  legilux_register.geldende_wetten())


def _lt(db: Session) -> Meting:
    from ..importers import lt_register

    return Meting("register",
                  "data.gov.lt (Teisės aktų registras): geldende Įstatymai en de Konstitucija, zonder wijzigingswetten",
                  lt_register.geldende_wetten())
def _ie(db: Session) -> Meting:
    from ..importers import irish_statute_register

    return Meting("register",
                  "Classified List of In-Force Legislation (Law Reform Commission): de geldende Acts of the Oireachtas uit 36 rubrieken (zonder de Constitution)",
                  irish_statute_register.geldende_acts())


def _je(db: Session) -> Meting:
    from ..importers import jersey_register

    return Meting("register",
                  "jerseylaw.je zoek-API (Current Laws): geldende Jersey Laws (L_), zonder Orders (RO_) en Orders in Council (OinC_)",
                  jersey_register.geldende_wetten())


def _eu(db: Session) -> Meting:
    lijst = {c for (c,) in db.execute(select(EuHandeling.celex))}
    leeg = _zonder_tekst(db, "EU") & lijst
    bron = "Cellar: geldende handelingen (verordeningen, richtlijnen, kaderbesluiten)"
    return Meting("register", f"{bron} ({len(leeg)} die er alleen als scan zijn, tellen niet mee)" if leeg else bron, lijst - leeg)


def _au(db: Session) -> Meting:
    from ..importers import legau_register

    return Meting("register", "Federal Register of Legislation: geldende principal Acts (Commonwealth)",
                  legau_register.geldende_acts())


_AU_STATEN = {
    "AU-QLD": "Queensland Legislation: Acts in force",
    "AU-TAS": "Tasmanian Legislation Online: Acts in force (zonder wetten die alleen andere wetten wijzigen)",
    "AU-WA": "Western Australian Legislation: Acts in force",
    "AU-NT": "Northern Territory Legislation: Acts in force",
    "AU-SA": "South Australian Legislation: Acts in force (zonder Ceased en zonder wijzigings- en intrekkingswetten)",
}


def _au_staat(db: Session, stelsel: str) -> Meting:
    from ..importers import au_staten_register

    lijst = au_staten_register.geldende_acts(stelsel)
    if stelsel == "AU-SA":  # wetten zonder geldende pdf die de nachtronde vaststelde, tellen niet mee
        return _zonder_lege(db, stelsel, _AU_STATEN[stelsel], lijst)
    return Meting("register", _AU_STATEN[stelsel], lijst)


def _nz(db: Session) -> Meting:
    from ..importers import legislation_nz_register

    return Meting("register", "New Zealand Legislation API: geldende principal public Acts (in force)",
                  legislation_nz_register.geldende_acts())


def _ca(db: Session) -> Meting:
    from ..importers import justicelaws_register

    return Meting("register", "Justice Laws (laws-lois-xml): geconsolideerde federale Acts; zonder de Constitution Acts",
                  justicelaws_register.geldende_acts())


def _id(db: Session) -> Meting:
    from ..importers import setneg_register

    return Meting("beste_bron", "JDIH Setneg: geldende Undang-Undang sinds 1983, zonder wijzigings- en begrotingswetten",
                  setneg_register.geldende_uu())


def _za(db: Session) -> Meting:
    from ..importers import register
    from ..importers.bijwerken import _wet_id

    bron = ("Justice: vijf beschikbare geconsolideerde kernwetten; geen volledig Zuid-Afrikaans wettenregister "
            "(Consumer Protection, Electronic Communications and Transactions en Children's Act ontbreken op deze bron)")
    return Meting("beste_bron", bron, {_wet_id(w) for w in register.WETTEN if w.stelsel == "ZA"})


def _mt(db: Session) -> Meting:
    from ..importers import legislation_mt

    return Meting("register", "Legislation.mt (ELI-sitemap): geconsolideerde hoofdwetten (cap) en de grondwet",
                  legislation_mt.geldende_wetten())


def _cz(db: Session) -> Meting:
    from ..importers import esbirka_register

    return Meting("register", "e-Sbírka (open data): geldende zákony en de Ústava, zonder wijzigingswetten",
                  esbirka_register.geldende_zakony())


def _fr(db: Session) -> Meting | None:
    from ..importers import legi, legi_dump

    if not legi_dump.alle(settings.legi_dir):
        return None
    return Meting("register", "Légifrance (LEGI): codes en vigueur", {code for code, _ in legi.codes(settings.legi_dir)})


def _us(db: Session) -> Meting:
    from ..importers import uscode_titels

    return Meting("register", "US Code, titels van de laatste release point (uscode.house.gov)", uscode_titels.titels())


def _us_ca(db: Session) -> Meting:
    from ..importers import california_register

    return Meting("register", "California Legislative Information (PUBINFO): geldende codes in CODES_TBL.dat",
                  california_register.geldende_codes())


def _us_tx(db: Session) -> Meting:
    from ..importers import texas_register

    return _zonder_lege(db, "US-TX", "Texas Statutes: alle hoofdstukken in de officiële downloads per wetboek (zonder de Constitution)",
                        set(texas_register.hoofdstukken()))


def _us_wa(db: Session) -> Meting:
    from ..importers import washington_register

    return _zonder_lege(db, "US-WA", "Revised Code of Washington: alle hoofdstukken in de mappen van de wetgever (lawfilesext.leg.wa.gov)",
                        set(washington_register.hoofdstukken()))


def _us_pa(db: Session) -> Meting:
    from ..importers import pennsylvania_register

    return _zonder_lege(db, "US-PA", "Pennsylvania Consolidated Statutes: alle titles (palegis.us), zonder de niet-gecodificeerde wetten",
                        set(pennsylvania_register.titles()))


def _us_sc(db: Session) -> Meting:
    from ..importers import south_carolina_register

    return _zonder_lege(db, "US-SC", "South Carolina Code of Laws: alle hoofdstukken in de titlelijsten (scstatehouse.gov)",
                        set(south_carolina_register.hoofdstukken()))


def _us_de(db: Session) -> Meting:
    from ..importers import delaware_register

    return _zonder_lege(db, "US-DE", "Delaware Code: alle hoofdstukken in de titlelijsten (delcode.delaware.gov)",
                        set(delaware_register.hoofdstukken()))


def _pacleg(db: Session, stelsel: str) -> Meting:
    from ..importers import pacleg_register, register
    from ..importers.bijwerken import _wet_id

    lijst = set(pacleg_register.lijst(stelsel)) | {_wet_id(w) for w in register.WETTEN if w.stelsel == stelsel}
    return _zonder_lege(db, stelsel, f"{pacleg_register.BRON[stelsel]}: alle geldende principal Acts in de lijst van de site", lijst)


def _mx(db: Session) -> Meting:
    from ..importers import ordenjuridico_register

    return _zonder_lege(db, "MX", "Orden Jurídico Nacional: alle federale wetten in /leyes.php (zonder de reglamentos)",
                        set(ordenjuridico_register.wetten()))


def _qa(db: Session) -> Meting:
    from ..importers import almeezan_register, register
    from ..importers.bijwerken import _wet_id

    lijst = set(almeezan_register.wetten()) | {_wet_id(w) for w in register.WETTEN if w.stelsel == "QA"}
    return _zonder_lege(db, "QA", "Al Meezan: alle wetten, wetsdecreten en de grondwet die van kracht zijn, zonder wijzigingswetten (api.moj.gov.qa)", lijst)


def _fj(db: Session) -> Meting:
    from ..importers import legfiji_register, register
    from ..importers.bijwerken import _wet_id

    lijst = set(legfiji_register.wetten()) | {_wet_id(w) for w in register.WETTEN if w.stelsel == "FJ"}
    return _zonder_lege(db, "FJ", "Laws of Fiji: alle geldende Acts in /api/get_all_acts, zonder begrotingswetten, plus de grondwet (laws.gov.fj)", lijst)


def _us_ct(db: Session) -> Meting:
    from ..importers import connecticut_register

    return _zonder_lege(db, "US-CT", "General Statutes of Connecticut: alle hoofdstukken en articles in de titlepagina's (cga.ct.gov)",
                        set(connecticut_register.hoofdstukken()))


def _us_ia(db: Session) -> Meting:
    from ..importers import iowa_register

    return _zonder_lege(db, "US-IA", "Iowa Code: alle hoofdstukken in de titlelijsten (legis.iowa.gov)",
                        set(iowa_register.hoofdstukken()))


def _us_nd(db: Session) -> Meting:
    from ..importers import northdakota_register

    return _zonder_lege(db, "US-ND", "North Dakota Century Code: alle hoofdstukken met secties in de lijst van de wetgever (ndlegis.gov)",
                        set(northdakota_register.hoofdstukken()))


def _us_wv(db: Session) -> Meting:
    from ..importers import westvirginia_register

    return _zonder_lege(db, "US-WV", "West Virginia Code: alle articles in de sitemap (code.wvlegislature.gov)",
                        set(westvirginia_register.articles()))


def _us_mn(db: Session) -> Meting:
    from ..importers import minnesota_register

    return _zonder_lege(db, "US-MN", "Minnesota Statutes: alle hoofdstukken in de Table of Chapters (revisor.mn.gov)",
                        set(minnesota_register.hoofdstukken()))


def _us_sd(db: Session) -> Meting:
    from ..importers import southdakota_register

    return _zonder_lege(db, "US-SD", "South Dakota Codified Laws: alle hoofdstukken in de sitemap van de wetgever (sdlegislature.gov)",
                        set(southdakota_register.hoofdstukken()))


def _no(db: Session) -> Meting:
    from ..importers import lovdata

    return _zonder_lege(db, "NO", "Lovdata Gjeldende lover: geldende wetten zonder wijzigingswetten (NLOD 2.0)", lovdata.geldende_ids())


def _se(db: Session) -> Meting:
    from ..importers import riksdagen

    return _zonder_lege(db, "SE", "Riksdagens öppna data (SFST): geldende lagar, balkar en grundlagar", riksdagen.geldende_wetten())


def _en(db: Session) -> Meting:
    from ..importers import afbakening, legislation_uk_register

    sel = legislation_uk_register.afgebakend()
    return Meting("beste_bron",
                  "legislation.gov.uk Atom-feed ukpga: UK Public General Acts met XML-tekst, zonder volgens de titel "
                  "ingetrokken, begrotings- en wijzigingswetten en wetten die alleen voor Schotland, Ierland of overzee "
                  f"gelden ({afbakening.getal(sel.aantal_buiten)} buiten de telling); de feed bevat geen extent, dus dit "
                  "volgt alleen uit de titel",
                  sel.binnen)


def _sc(db: Session) -> Meting:
    from ..importers import legislation_uk_register

    return Meting("beste_bron",
                  "legislation.gov.uk Atom-feed asp: Acts of the Scottish Parliament; de feed bevat geen extent, dus "
                  "UK Public General Acts die ook voor Schotland gelden ontbreken en ingetrokken wetten tellen mee",
                  legislation_uk_register.geldende_wetten("SC"))


def _gb_nir(db: Session) -> Meting:
    from ..importers import legislation_uk_register

    return Meting("beste_bron",
                  "legislation.gov.uk Atom-feeds nia en nisi: Acts of the Northern Ireland Assembly en Northern "
                  "Ireland Orders in Council; de feeds bevatten geen extent, dus UK Public General Acts voor "
                  "Noord-Ierland ontbreken en ingetrokken wetten tellen mee",
                  legislation_uk_register.geldende_wetten("GB-NIR"))


def _dk(db: Session) -> Meting:
    from ..importers import retsinformation_register

    return Meting("register",
                  "Retsinformation: geldende love (LOV) en lovbekendtgørelser (LBK), "
                  "zonder historische LBK's en wijzigingswetten",
                  retsinformation_register.geldende_love())


def _jp(db: Session) -> Meting:
    from ..importers import egov

    return _zonder_lege(db, "JP", "e-Gov 法令検索: geldende wetten (法律) en de grondwet", egov.geldende_wetten())


def _at(db: Session) -> Meting:
    from ..importers import ris_register

    return _zonder_lege(db, "AT", "RIS (Bundesrecht konsolidiert): geldende Bundesgesetze (BG) en Bundesverfassungsgesetze (BVG)",
                        ris_register.geldende_gesetze())


def _it(db: Session) -> Meting:
    from ..importers import afbakening, normattiva_register

    sel = normattiva_register.afgebakend()
    return Meting("register",
                  "Normattiva Open Data (dati.normattiva.it): geldende leggi, decreti legislativi en Codici, zonder "
                  "begrotings-, uitgave-, conversie-, wijzigings- en goedkeuringswetten, regelingen voor één plaats of "
                  "persoon, overheidspersoneel en wetten van vóór 1948 buiten de kernonderwerpen "
                  f"({afbakening.getal(sel.aantal_buiten)} buiten de telling)",
                  sel.binnen)


def _hcch(db: Session) -> Meting:
    from ..importers import hcch

    return Meting("register", "hcch.net: verdragen en protocollen (zonder de verdragen van vóór 1951)", hcch.lijst())


def _rve(db: Session) -> Meting:
    from ..importers import rve

    return Meting("beste_bron",
                  "CETS-nummers volgens Wikidata; teksten via het Basiswettenbestand, dus alleen verdragen die in de "
                  "Nederlandse Verdragenbank staan",
                  set(rve.VERDRAGEN))


def _un(db: Session) -> Meting:
    from ..importers import mtdsg

    return Meting("register", "MTDSG: verdragen neergelegd bij de Secretaris-Generaal",
                  mtdsg.hoofdstuk_nummers())


def _wto(db: Session) -> Meting:
    from ..importers import register
    from ..importers.bijwerken import _wet_id

    return Meting("register", "WTO: Marrakesh-akkoord en bijlagen (wto.org legal texts; zonder TRIPS en plurilaterale akkoorden behalve de GPA)",
                  {_wet_id(w) for w in register.WETTEN if w.stelsel == "WTO"})


def _unidroit(db: Session) -> Meting:
    from ..importers import register
    from ..importers.bijwerken import _wet_id

    return Meting("register",
                  "UNIDROIT: verdragen en protocollen met tekst op unidroit.org (zonder Agency 1983 en Washington 1973: geen HTML-tekst)",
                  {_wet_id(w) for w in register.WETTEN if w.stelsel == "UNIDROIT"})


def _uncitral(db: Session) -> Meting:
    from ..importers import register
    from ..importers.bijwerken import _wet_id

    return Meting("register",
                  "UNCITRAL: de dertien verdragen en modelwetten met Engelse pdf-tekst op uncitral.un.org "
                  "(zonder de overige UNCITRAL-teksten: geen Engelse pdf met tekstlaag of buiten deze selectie)",
                  {_wet_id(w) for w in register.WETTEN if w.stelsel == "UNCITRAL"})


def _hk(db: Session) -> Meting:
    from ..importers import hkel

    return Meting("register", "Hong Kong e-Legislation (open data): geldende Ordinances (principal chapters)",
                  hkel.geldende_ordinances())


def _rs(db: Session) -> Meting:
    from ..importers import pisrs_register, register
    from ..importers.bijwerken import _wet_id

    lijst = pisrs_register.geldende_wetten()
    # de vijf kernwetten tellen altijd mee, ook als een oude (ZOO) of vervangen (ZZP) niet in de boom staat
    kern = {_wet_id(w) for w in register.WETTEN if w.stelsel == "RS"}
    return Meting("register", "PIS (reg.pravno-informacioni-sistem.rs): geldende Закон, Законик en Устав onder de rubriekenboom",
                  lijst | kern)


REGISTERS: dict[str, Callable[[Session], Meting | None]] = {
    "DE": _de, "NL": _nl, "NL-VDR": _nl_verdragen, "ES": _es, "AU": _au, "NZ": _nz, "EU": _eu, "US": _us, "FR": _fr, "CH": _ch,
    "MT": _mt, "CZ": _cz, "NO": _no, "PL": _pl, "RO": _ro, "EE": _ee, "FI": _fi, "LI": _li, "GE": _ge, "LU": _lu, "LT": _lt, "IE": _ie, "ID": _id, "ZA": _za, "JP": _jp, "CA": _ca, "SE": _se, "IT": _it,
    "CL": _cl, "BR": _br, "QC": _qc, "TR": _tr, "US-CA": _us_ca, "US-TX": _us_tx, "US-MN": _us_mn, "US-WA": _us_wa, "US-SC": _us_sc, "US-PA": _us_pa, "US-SD": _us_sd, "US-CT": _us_ct, "US-DE": _us_de, "US-IA": _us_ia, "US-ND": _us_nd,
    **{code: (lambda db, code=code: _pacleg(db, code)) for code in ("BS", "TO", "MH")},
    "CL": _cl, "BR": _br, "QC": _qc, "TR": _tr, "US-CA": _us_ca, "US-TX": _us_tx, "US-MN": _us_mn, "US-WA": _us_wa, "US-SC": _us_sc, "US-PA": _us_pa, "US-SD": _us_sd, "US-CT": _us_ct, "US-DE": _us_de, "US-IA": _us_ia, "US-ND": _us_nd, "US-WV": _us_wv, "MX": _mx, "QA": _qa, "FJ": _fj,
    **{code: (lambda db, code=code: _pacleg(db, code)) for code in ("BS", "TO", "MH")},
    "DK": _dk, "EN": _en, "SC": _sc, "GB-NIR": _gb_nir,
    "AT": _at, "RS": _rs,
    "HCCH": _hcch, "RVE": _rve, "UN": _un, "WTO": _wto,
    "ES-CT": lambda db: _es_deelstaat("ES-CT", "Catalonië"),
    "ES-AR": lambda db: _es_deelstaat("ES-AR", "Aragón"),
    "ES-NC": lambda db: _es_deelstaat("ES-NC", "Navarra"),
    "ES-PV": lambda db: _es_deelstaat("ES-PV", "Baskenland"),
    "ES-GA": lambda db: _es_deelstaat("ES-GA", "Galicië"),
    "ES-IB": lambda db: _es_deelstaat("ES-IB", "Balearen"),
    "UNIDROIT": _unidroit, "UNCITRAL": _uncitral, "HK": _hk, "JE": _je,
    **{code: (lambda db, code=code: _au_staat(db, code)) for code in _AU_STATEN},
}


def _selectie(stelsel: str) -> Meting:
    from ..importers import register
    from ..importers.bijwerken import _wet_id

    return Meting("selectie", "eigen selectie (register.py); geen officiële lijst",
                  {_wet_id(w) for w in register.WETTEN if w.stelsel == stelsel})


def _meting(db: Session, stelsel: str) -> Meting:
    return (REGISTERS[stelsel](db) if stelsel in REGISTERS else None) or _selectie(stelsel)


class BronFout(Exception):
    """Een fout uit het proces van een bron; de tekst is al compleet (niet elke uitzondering is te picklen)."""


def _fouttekst(e: Exception) -> str:
    return (str(e) if isinstance(e, BronFout) else f"{type(e).__name__}: {e}")[:500]


# Minuten voor bronnen die door hun Crawl-delay langer bezig zijn dan `SYNOPTIKON_DEKKING_MINUTEN` toelaat.
RUIME_GRENS: dict[str, float] = {"FI": 120.0}  # Finlex geeft 10 wetten per verzoek, 1 s tussen verzoeken (#515)


def tijdgrens(stelsel: str) -> float:
    """Hoeveel seconden het ophalen van de lijst van dit stelsel mag duren."""
    return max(settings.dekking_minuten, RUIME_GRENS.get(stelsel, 0.0)) * 60


def _kind(stelsel: str, schrijver) -> None:
    """In het subproces: de lijst ophalen en (meting, fout, tijdvakken per host) terugsturen."""
    try:
        signal.signal(signal.SIGTERM, signal.SIG_DFL)  # niet de handler van de ouder (cli.cmd_dekking)
        try:
            with session_factory()() as db:
                uit = (_meting(db, stelsel), None)
        except Exception as e:
            uit = (None, _fouttekst(e))
        schrijver.send((*uit, http._volgende))
    finally:
        os._exit(0)  # geen atexit-handlers van de ouder in het kind


def _meting_apart(stelsel: str) -> Meting:
    """`_meting` in een eigen proces (fork) met een tijdgrens. Een proces is altijd te stoppen, ook als het vastzit in
    DNS, in een langzaam druppelende download of in code die zelf uitzonderingen opvangt. De ouder mag tijdens de fork
    geen databaseverbinding open hebben: SQLite verdraagt dat niet."""
    ctx = multiprocessing.get_context("fork")
    lezer, schrijver = ctx.Pipe(duplex=False)
    p = ctx.Process(target=_kind, args=(stelsel, schrijver), name=f"dekking-{stelsel}", daemon=True)
    p.start()
    schrijver.close()
    grens = tijdgrens(stelsel)
    try:
        if not lezer.poll(grens):
            raise BronFout(f"tijdgrens: na {grens / 60:g} min nog niet klaar, afgebroken")
        meting, fout, tijdvakken = lezer.recv()
    except EOFError:
        p.join()
        raise BronFout(f"proces gestopt zonder uitkomst (exitcode {p.exitcode}), waarschijnlijk geheugen") from None
    finally:
        p.kill()  # ook bij SIGTERM of Ctrl-C; doet niets als het kind al klaar is
        p.join()
        lezer.close()
    http._volgende.update(tijdvakken)  # de pauze per host loopt door naar de volgende bron (EN, SC en GB-NIR delen er een)
    if fout:
        raise BronFout(fout)
    return meting


def bijwerken_loopt() -> bool:
    """Houdt een bijwerkronde (`Ronde.draai`) haar slot vast? Alleen kijken: de meting houdt zelf geen slot, zodat een
    ronde niet twee uur op de meting hoeft te wachten."""
    try:
        with open(settings.data_dir / ".bijwerken.lock") as slot:
            fcntl.flock(slot, fcntl.LOCK_SH | fcntl.LOCK_NB)
    except FileNotFoundError:
        return False
    except BlockingIOError:
        return True
    return False


def meet(db: Session, stelsel: str, haal: Callable[[Session, str], Meting] = _meting) -> Dekking | DekkingRegister:
    """Meet één stelsel en schrijft de rij; een fout bij het ophalen van de lijst komt in `fout`, de oude cijfers blijven."""
    m, fout = None, None
    try:
        m = haal(db, stelsel)  # vóór de eerste query: tijdens de fork mag er geen verbinding open staan
    except Exception as e:  # netwerk of bron weg: niet de hele meting laten vallen
        fout = _fouttekst(e)
    if stelsel in EXTRA:
        rij = db.get(DekkingRegister, stelsel) or DekkingRegister(sleutel=stelsel, methode="selectie", totaal=0, aanwezig=0)
    else:
        rij = db.get(Dekking, stelsel) or Dekking(stelsel_code=stelsel, methode="selectie", totaal=0, aanwezig=0)
    db.add(rij)
    if m is None:
        rij.fout, rij.gemeten = fout, now()
        return rij
    if stelsel in EXTRA:
        # De extra meting hoort bij een bestaand stelsel (NL) en taalversies dragen een achtervoegsel (BWBV….en).
        al = {w.split(".")[0] for w in _aanwezig(db, EXTRA[stelsel])}
    else:
        al = _aanwezig(db, stelsel)
    # EU-teksten in andere talen dragen een achtervoegsel (32016R0679.fr); die tellen voor de handeling zelf.
    if stelsel in ("EU", "RVE"):  # RVE: cets/148.fr
        al = {w.split(".")[0] for w in al}
    if m.methode == "selectie" and not m.officieel:
        m = _geen_bron(stelsel)
    mist = sorted(m.officieel - al)
    rij.methode, rij.bron, rij.reden, rij.totaal = m.methode, m.bron, m.reden, len(m.officieel)
    rij.aanwezig = len(m.officieel & al)
    rij.ontbrekend = json.dumps(mist[:_MAX_ONTBREKEND])
    rij.gemeten, rij.fout = now(), None
    return rij


def meet_alles(db: Session, stelsels: list[str] | None = None, melder: Callable[[str], None] = print
               ) -> list[Dekking | DekkingRegister]:
    codes = stelsels or [c for (c,) in db.execute(select(Stelsel.code).where(Stelsel.actief.is_(True)).order_by(Stelsel.volgorde))]
    codes = list(codes) + [k for k, st in EXTRA.items() if stelsels is None or st in codes or k in codes]
    melder(f"dekking: start, {len(codes)} metingen")
    begin = time.monotonic()
    uit = []
    for code in codes:
        melder(f"{code}: begin (grens {tijdgrens(code) / 60:g} min)")
        start = time.monotonic()
        db.commit()
        db.get_bind().dispose()  # geen open verbinding tijdens de fork en het wachten
        try:
            rij = meet(db, code, lambda _db, st: _meting_apart(st))
        except BaseException as e:  # SIGTERM, Ctrl-C of een databasefout: zeggen waar de meting was
            melder(f"dekking: afgebroken bij {code} na {time.monotonic() - start:.0f}s ({type(e).__name__})")
            raise
        db.commit()
        melder(f"{code}: {rij.aanwezig}/{rij.totaal} ({rij.methode}) in {time.monotonic() - start:.0f}s"
               + (f" — fout: {rij.fout}" if rij.fout else ""))
        uit.append(rij)
    melder(f"dekking: klaar, {len(uit)} metingen in {(time.monotonic() - begin) / 60:.0f} min, "
           f"{sum(1 for r in uit if r.fout)} met fout")
    return uit


def overzicht(db: Session) -> list[Dekking | DekkingRegister]:
    """Alle metingen: eerst de officiële registers (laagste dekking eerst), dan de eigen selecties."""
    rijen = list(db.scalars(select(Dekking))) + list(db.scalars(select(DekkingRegister)))
    return sorted(rijen, key=lambda r: (r.methode not in GEMETEN, r.procent if r.procent is not None else 101,
                                         getattr(r, "stelsel_code", None) or r.sleutel))


GEMETEN = ("register", "beste_bron")  # methoden met een percentage dat iets over het stelsel zegt


@dataclass
class Regel:
    """Eén stelsel in het wereldoverzicht: uit de inventaris, de database of beide."""
    code: str
    naam: str
    status: str  # importer · gepland · geen_bron · onbekend (bronnen_wereld)
    soort: str = "staat"
    ouder: str | None = None
    iso: str | None = None
    familie: str | None = None
    meting: Dekking | None = None
    tekens: int = 0  # opslag: tekens wettekst in de database (Wettekst.grootte)
    reden: str | None = None
    extra: DekkingRegister | None = None  # meting naast het stelsel (NL: verdragen)
    land: str | None = None  # stand van het land met zijn deelstaten (alleen op een land; zie `standen`)
    doel: str | None = None  # welke regel in de lijst die stand draagt (het land zelf of een deelstaat)

    @property
    def stand(self) -> str:
        """Eén van STANDEN, voor balken en kaart: gemeten · alleen eigen keuze · geen bron · nog niet onderzocht."""
        m = self.meting
        if m is not None:
            if m.methode in GEMETEN:
                return "gemeten"
            return "selectie" if m.methode == "selectie" and m.totaal else "geen_bron"
        return {"importer": "selectie", "gepland": "geen_bron", "geen_bron": "geen_bron"}.get(self.status, "open")


STANDEN = ("gemeten", "selectie", "geen_bron", "open")


def standen(regels: list[Regel]) -> None:
    """Zet per land (regel zonder ouder in de lijst) de beste stand van het land en zijn deelstaten: de kaart en de
    balken tellen een deelstaat bij zijn ouder, zodat de VS niet als 'nog niet onderzocht' gelden als alleen een
    paar staten gemeten zijn."""
    ouders = {r.code: r.ouder for r in regels}
    landen = {r.code: [r] for r in regels if ouders.get(r.ouder or "", "?") == "?"}

    def wortel(code: str) -> str:
        while code not in landen:
            code = ouders[code]
        return code
    for r in regels:
        if r.code not in landen:
            landen[wortel(r.code)].append(r)
    for code, leden in landen.items():
        beste = min(leden, key=lambda r: STANDEN.index(r.stand))  # bij gelijke stand het land zelf (staat vooraan)
        land = leden[0]
        land.land, land.doel = beste.stand, beste.code


@dataclass
class Groep:
    sleutel: str
    naam: str
    regels: list[Regel] = field(default_factory=list)

    @property
    def gemeten(self) -> int:
        return sum(1 for r in self.regels if r.meting is not None and r.meting.methode != "geen_bron")

    @property
    def tellingen(self) -> dict[str, int]:
        """Landen per stand (deelstaten tellen bij hun ouder), in de volgorde van STANDEN."""
        tel = dict.fromkeys(STANDEN, 0)
        for r in self.regels:
            if r.land:
                tel[r.land] += 1
        return tel

    @property
    def landen(self) -> int:
        return sum(self.tellingen.values())


def wereld(db: Session, per: str = "werelddeel") -> list[Groep]:
    """Alle stelsels ter wereld (inventaris plus wat er in de database staat), gegroepeerd per werelddeel of familie.
    Binnen een groep: eerst wat gemeten is, dan geplande, dan zonder bron, dan nog niet onderzocht."""
    from ..i18n import _
    from ..importers import bronnen_wereld
    from ..models import RECHTSFAMILIES
    from ..seed.regios import REGIOS, regio

    metingen = {d.stelsel_code: d for d in db.scalars(select(Dekking))}
    extra = {EXTRA[d.sleutel]: d for d in db.scalars(select(DekkingRegister)) if d.sleutel in EXTRA}
    stelsels = {s.code: s for s in db.scalars(select(Stelsel))}
    tekens = dict(db.execute(select(Wettekst.stelsel_code, func.sum(Wettekst.grootte)).group_by(Wettekst.stelsel_code)).all())
    inventaris = bronnen_wereld.per_code()
    regels = []
    for code in [*inventaris, *(c for c in stelsels if c not in inventaris)]:
        inv, st = inventaris.get(code), stelsels.get(code)
        status = bronnen_wereld.status(inv) if inv else "importer"
        regels.append(Regel(code, st.naam if st else inv.naam, status,
                            soort=(st and st.soort) or (inv.soort if inv else "staat"),
                            ouder=(st and st.ouder) or (inv and inv.ouder),
                            iso=(st and st.iso) or (inv and inv.iso),
                            familie=st and st.familie, meting=metingen.get(code), tekens=tekens.get(code) or 0,
                            reden=inv and inv.reden, extra=extra.get(code)))
    standen(regels)
    if per == "familie":
        namen = {k: _(v[0]) for k, v in RECHTSFAMILIES.items()} | {"": _("Nog niet ingedeeld")}
        sleutel = lambda r: r.familie if r.familie in RECHTSFAMILIES else ""  # noqa: E731
    else:
        namen = {k: _(v) for k, v in REGIOS.items()}
        sleutel = lambda r: regio(r.code)  # noqa: E731
    groepen = {k: Groep(k, n) for k, n in namen.items()}
    for r in regels:
        groepen[sleutel(r)].regels.append(r)
    rang = {"importer": 0, "gepland": 1, "geen_bron": 2, "onbekend": 3}
    for g in groepen.values():
        g.regels.sort(key=lambda r: (r.meting is None, rang.get(r.status, 9), r.soort != "staat", r.code))
    return [g for g in groepen.values() if g.regels]

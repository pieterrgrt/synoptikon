"""Opdrachtregel: `synoptikon <opdracht>` (of `python -m synoptikon.cli`)."""
from __future__ import annotations

import argparse
import getpass
import signal
import sys
from pathlib import Path

from . import db as database
from .importers import ImportOvergeslagen


def cmd_init(_args) -> int:
    database.init_db()
    print(f"Database klaar: {database.settings.db_path}")
    return 0


def cmd_seed(args) -> int:
    from .seed import seed

    database.init_db()
    with database.session() as s:
        aantal = seed(s, overschrijf=args.overschrijf)
    print(f"Voorbeeldinhoud geladen ({aantal} vragen).")
    return 0


def cmd_hash_password(args) -> int:
    from .auth import hash_password

    ww = args.wachtwoord or getpass.getpass("Wachtwoord: ")
    if not args.wachtwoord:
        if getpass.getpass("Nogmaals: ") != ww:
            print("Wachtwoorden verschillen.", file=sys.stderr)
            return 1
    print(hash_password(ww))
    return 0


def cmd_profiel(args) -> int:
    from .auth import hash_password
    from .i18n import TALEN
    from .models import ROLLEN, Profiel

    database.init_db()
    with database.session() as s:
        if args.id is None:
            for p in s.query(Profiel).order_by(Profiel.id):
                print(f"{p.id}  {p.gebruikersnaam:<14} {p.naam:<20} {p.rol:<10} {p.taal}  {'aan' if p.actief else 'uit'}"
                      f"{'' if p.wachtwoord_hash else '  (geen eigen wachtwoord)'}")
            return 0
        p = s.get(Profiel, args.id)
        if p is None:
            print(f"Geen profiel {args.id}; zie `synoptikon profiel` voor het overzicht.", file=sys.stderr)
            return 1
        if args.gebruikersnaam:
            p.gebruikersnaam = args.gebruikersnaam.strip().lower()
        if args.naam:
            p.naam = args.naam
        if args.rol:
            if args.rol not in ROLLEN:
                print(f"Rol is een van: {', '.join(ROLLEN)}", file=sys.stderr)
                return 1
            p.rol = args.rol
        if args.taal:
            if args.taal not in TALEN:
                print(f"Taal is een van: {', '.join(TALEN)}", file=sys.stderr)
                return 1
            p.taal = args.taal
        if args.wachtwoord:
            ww = getpass.getpass("Nieuw wachtwoord: ")
            if len(ww) < 10 or getpass.getpass("Nogmaals: ") != ww:
                print("Minstens 10 tekens, twee keer hetzelfde.", file=sys.stderr)
                return 1
            p.wachtwoord_hash = hash_password(ww)
            p.sessie_versie += 1
        if args.aan:
            p.actief = True
        if args.uit:
            p.actief = False
            p.sessie_versie += 1
        print(f"Profiel {p.id}: {p.gebruikersnaam} · {p.naam} · {p.rol} · {p.taal} · {'aan' if p.actief else 'uit'}")
    return 0


def cmd_import(args) -> int:
    from .importers import boe, bwb, etaamb, eurlex, fedlex, gii, lawspot, legi, legifrance, legislation_uk, normattiva, store

    database.init_db()
    bron = args.stelsel.lower()
    try:
        if args.bestand:
            pad = Path(args.bestand)
            data = pad.read_bytes() if pad.is_file() else b""
            if bron == "nl":
                g = bwb.parse(data, args.id)
            elif bron == "de":
                g = gii.parse_zip(data, args.id) if args.bestand.endswith(".zip") else gii.parse(data, args.id)
            elif bron == "eu":
                g = eurlex.parse(data.decode("utf-8", "replace"), args.id)
            elif bron == "fr":
                g = legi.parse_map(pad, args.id)  # een map met de uitgepakte LEGI-dump
            elif bron == "it":
                g = normattiva.parse(data, args.id)
            elif bron == "es":
                g = boe.parse(data, args.id)
            elif bron == "ch":
                g = fedlex.parse(data, args.id)
            elif bron == "be":
                g = etaamb.parse(data.decode("utf-8", "replace"), args.id)
            elif bron == "gr":
                g = lawspot.parse(data.decode("utf-8", "replace"), args.id)
            elif bron == "en":
                g = legislation_uk.parse(data, args.id)
            else:
                g = _importer_voor(bron).parse(data, args.id)
        else:
            haal = {
                "nl": lambda: bwb.haal_op(args.id),
                "de": lambda: gii.haal_op(args.id),
                "eu": lambda: eurlex.haal_op(args.id, taal=(args.taal or "de").lower()),
                "fr": lambda: legifrance.haal_op(args.id, nummers=args.artikelen.split(",") if args.artikelen else None, datum=args.datum),
                "it": lambda: normattiva.haal_op(args.id),
                "es": lambda: boe.haal_op(args.id),
                "ch": lambda: fedlex.haal_op(args.id),
                "be": lambda: etaamb.haal_op(args.id),
                "en": lambda: legislation_uk.haal_op(args.id),
                "gr": lambda: lawspot.haal_op(args.id),
            }
            g = haal[bron]() if bron in haal else _importer_voor(bron).haal_op(args.id)
    except ImportOvergeslagen as e:
        print(e)
        return 0

    with database.session() as s:
        wet = args.wet
        taal = None
        if bron == "eu":  # EU: geen hoofdwet; de sleutel volgt uit de catalogus ("Verordening 2016/679")
            from .models import EuHandeling
            from .services import eunamen
            h = s.get(EuHandeling, args.id)
            wet = wet or eunamen.sleutel(args.id, h.soort if h else None, h.nummer if h else None)
            taal = (args.taal or "de").lower()
        w = store.sla_op(s, bron.upper(), g, wet, taal=taal)
        print(f"{w.stelsel_code} {w.titel} (versie {w.versie}): {len(w.artikelen)} artikelen opgeslagen.")
        if args.systematiek:
            _systematiek(s, w)
    return 0


def _importer_voor(bron: str):
    """Importer van een uitbreiding: die van de eerste registerregel van dit stelsel (importers/register_<regio>.py)."""
    from .importers import register
    from .plugins import importer
    for w in register.WETTEN:
        if w.stelsel.lower() == bron:
            return importer(w.importer)
    raise SystemExit(f"Geen importer voor stelsel {bron.upper()}")


def cmd_import_alles(args) -> int:
    """Loopt het register af (importers/register.py); een fout bij één wet stopt de rest niet."""
    from .importers import ImportOvergeslagen, register, store

    database.init_db()
    fouten = 0
    for w in register.WETTEN:
        if args.stelsel and w.stelsel.lower() not in [x.lower() for x in args.stelsel]:
            continue
        try:
            g = register.haal_op(w, args.legi)
        except ImportOvergeslagen as e:
            print(f"overgeslagen: {e}")
            continue
        except Exception as e:  # netwerk, parser: melden en door
            print(f"FOUT {w.stelsel} {w.titel}: {e}", file=sys.stderr)
            fouten += 1
            continue
        with database.session() as s:
            t = store.sla_op(s, w.stelsel, g, w.wet, taal=w.taal)
            print(f"{w.stelsel} {w.wet or '(hoofdwet)'} · {t.titel} ({t.versie}): {len(t.artikelen)} artikelen")
            if w.systematiek and args.systematiek:
                _systematiek(s, t)
    return 1 if fouten else 0


def cmd_import_bulk(args) -> int:
    """Alle wetten van gesetze-im-internet.de, of alle geldende EU-handelingen (importers/bulk.py)."""
    from .importers import bulk

    database.init_db()
    fabriek = database.session_factory()
    meld = lambda t: print(t, flush=True)  # noqa: E731
    if args.bron in ("nl", "fr"):
        from .importers import bijwerken

        # NL en FR gaan via dezelfde vergelijking als `bijwerken` (de bron geeft per wet al een versie), zonder verdeling.
        r = bijwerken.Ronde(fabriek, bronnen=[args.bron], limiet=args.limiet, melder=meld)
        r.draai()
        tel = {k: sum(getattr(t, k) for t in r.tellingen) for k in ("gecontroleerd", "gewijzigd", "nieuw", "fouten")}
    elif args.bron == "de":
        tel = bulk.duitsland(fabriek, parallel=args.parallel, limiet=args.limiet, opnieuw=args.opnieuw, melder=meld)
    elif args.bron == "at":
        tel = bulk.oostenrijk(fabriek, limiet=args.limiet, opnieuw=args.opnieuw, melder=meld)
    elif args.bron == "nlv":
        tel = bulk.nl_verdragen(fabriek, parallel=args.parallel, limiet=args.limiet, opnieuw=args.opnieuw, melder=meld)
    elif args.bron == "dk":
        tel = bulk.denemarken(fabriek, parallel=args.parallel, limiet=args.limiet, opnieuw=args.opnieuw, melder=meld)
    elif args.bron == "pl":
        tel = bulk.polen(fabriek, limiet=args.limiet, opnieuw=args.opnieuw, melder=meld)
    elif args.taalversies:
        tel = {"nieuw": bulk.taalversies(fabriek, opnieuw=args.opnieuw, melder=meld)}
    else:
        tel = bulk.europa(fabriek, parallel=args.parallel, limiet=args.limiet, opnieuw=args.opnieuw,
                          alleen_verdragen=args.verdragen, melder=meld)
    print(f"klaar: {tel}", flush=True)
    return 0


def cmd_herlees_nl(args) -> int:
    """NL-wetten opnieuw ophalen en in place bijwerken, ook als de versie niet veranderde (na een parserwijziging)."""
    from sqlalchemy import select

    from .importers import bwb
    from .importers.bijwerken import vergelijk
    from .models import Wettekst

    database.init_db()
    for wet_id in args.ids:
        g = bwb.haal_op(wet_id)
        with database.session() as s:
            bestaand = s.scalars(select(Wettekst).where(Wettekst.stelsel_code == "NL", Wettekst.wet_id == wet_id)
                                 .order_by(Wettekst.opgehaald.desc())).first()
            wet = bestaand.wet if bestaand is not None else (bwb.afkorting(wet_id) or g.titel)[:60]
            status, w = vergelijk(s, "NL", g, wet, bestaand, kern=bestaand.kern if bestaand is not None else False, historie=False)
            print(f"{wet_id} {wet} · {g.titel} ({g.versie}): {status}, {len(g.artikelen)} artikelen")
    return 0


def cmd_bijwerken(args) -> int:
    """Alle bronnen aflopen en alleen opslaan wat echt veranderd is (importers/bijwerken.py)."""
    from .importers import bijwerken

    database.init_db()
    from .config import OPZOEKING_BEWAARDAGEN
    from .services import opzoeken

    ronde = bijwerken.Ronde(database.session_factory(), bronnen=args.bron, stelsels=args.stelsel, deel=bijwerken.lees_deel(args.deel),
                            droog=args.droog, max_minuten=args.max_minuten, limiet=args.limiet, melder=lambda t: print(t, flush=True),
                            apart=not args.droog and (not args.bron or len(args.bron) > 1))
    tellingen = ronde.draai()
    tot = {k: sum(getattr(t, k) for t in tellingen) for k in ("gecontroleerd", "gewijzigd", "nieuw", "fouten")}
    verlopen = 0
    if not args.droog:
        with database.session() as s:
            verlopen = opzoeken.verlopen_wissen(s, OPZOEKING_BEWAARDAGEN)
    print(f"{'droog: ' if args.droog else ''}klaar: {tot}" + (f" · gestopt: {ronde.gestopt}" if ronde.gestopt else "")
          + f" · {verlopen} verlopen opzoekingen gewist", flush=True)
    return 1 if tot["fouten"] else 0


def cmd_legi(args) -> int:
    """LEGI-dump ophalen (eenmalig, ±1,1 GB gestreamd) en bijwerken met de dagelijkse aanvullingen."""
    from .config import settings
    from .importers import legi_dump

    doel = Path(args.map) if args.map else settings.legi_dir
    codes = set(args.codes) if args.codes else None
    try:
        print(legi_dump.haal_globaal(doel, met_alles=args.alle, codes=codes, melder=lambda t: print(t, flush=True)))
    except ImportOvergeslagen as e:
        print(e, file=sys.stderr)
        return 1
    return 0


def cmd_eu_catalogus(args) -> int:
    from .services import eu

    database.init_db()
    with database.session() as s:
        r = eu.werk_catalogus_bij(s, nims=not args.zonder_nims)
    print(f"EU-catalogus: {r['handelingen']} geldende handelingen ({r['nieuw']} nieuw, {r['vervallen']} niet meer geldend verwijderd), "
          f"{r['rubrieken']} rubrieken, {r['nims']} nationale uitvoeringsmaatregelen.")
    return 0


def cmd_vertalingen(args) -> int:
    import json

    from .services import vertalen

    database.init_db()
    with database.session() as s:
        if args.actie == "stand":
            for t, (k, n) in vertalen.stand(s).items():
                print(f"{t}: {k}/{n}")
        elif args.actie == "export":
            print(json.dumps(vertalen.ontbrekend(s, args.taal), ensure_ascii=False, indent=1))
        elif args.actie == "import":
            with open(args.bestand, encoding="utf-8") as f:
                n = vertalen.laad(s, args.taal, json.load(f), herkomst=args.herkomst, overschrijf=args.overschrijf)
            print(f"{n} vertalingen ({args.taal}) opgeslagen.")
        elif args.actie == "seed":
            print(vertalen.laad_seed(s))
    return 0


def cmd_eu_talen(args) -> int:
    from .services import eu

    database.init_db()
    with database.session() as s:
        r = eu.werk_talen_bij(s, args.taal or None)
    print("EU in andere talen: " + ", ".join(f"{k} {v}" for k, v in r.items()))
    return 0


def _systematiek(s, w) -> None:
    from .services.systematiek import bouw_uit_wettekst

    r = bouw_uit_wettekst(s, w)
    print(f"Systematiek {w.stelsel_code} uit {w.titel}: {r.nieuw} knopen toegevoegd, {r.bijgewerkt} bereiken bijgewerkt ({r.artikelen} artikelen met pad).")


def cmd_systematiek(args) -> int:
    from sqlalchemy import select

    from .models import Wettekst

    database.init_db()
    with database.session() as s:
        q = select(Wettekst).where(Wettekst.stelsel_code == args.stelsel.upper(), Wettekst.wet_id == args.id)
        if args.versie:
            q = q.where(Wettekst.versie == args.versie)
        w = s.scalars(q.order_by(Wettekst.opgehaald.desc())).first()
        if w is None:
            print(f"Geen geïmporteerde wettekst {args.stelsel.upper()} {args.id}; importeer eerst met `synoptikon import`.", file=sys.stderr)
            return 1
        _systematiek(s, w)
    return 0


def cmd_notities(args) -> int:
    from .services import notities

    database.init_db()
    if not notities.vakken():
        print("Geen SYNOPTIKON_NOTITIES_VAKKEN ingesteld; er is niets te doen.")
        return 0
    with database.session() as s:
        u = notities.verwerk(s, profiel_id=args.profiel, maximum=args.max, droog=args.droog)
    print(f"{'Te verwerken' if args.droog else 'Verwerkt'}: {u.notities} notities, {u.voorstellen} voorstellen, "
          f"{u.ongewijzigd} ongewijzigd, {u.over} voor een volgende ronde, {u.fouten} fouten")
    if u.gestopt:
        print(f"Gestopt: {u.gestopt}; de rest komt in de volgende ronde")
    return 1 if u.fouten else 0


def cmd_gelijkenis_meten(args) -> int:
    """Meet hoe goed een zoeker tegenhangers vindt, met de correspondentietabel als toets. De database blijft alleen-lezen;
    alleen --beoordeel schrijft er iets in: de kosten, in llm_gebruik."""
    from itertools import permutations

    from .services import claude, gelijkenis as g
    from .services.correspondentie import alle_correspondenties

    def meld(tekst: str) -> None:
        print(tekst, file=sys.stderr, flush=True)

    van, naar = ([c.upper()] if c else None for c in (args.van, args.naar))
    paren = [(v, n) for v, n in permutations(dict.fromkeys([*(van or []), *(naar or []), *g.STELSELS]), 2)
             if v in (van or g.STELSELS) and n in (naar or g.STELSELS)]
    fout = None
    if not paren:
        fout = "--van en --naar moeten verschillen"
    elif args.beoordeel and args.max_usd is None:
        fout = "--beoordeel vraagt ook --max-usd"
    elif (args.beoordeel or args.blind) and not args.uit:
        fout = "--beoordeel en --blind vragen ook --uit, de map voor de uitvoer"
    elif args.blind is not None and args.blind < 5:
        fout = "--blind vraagt minstens 5 paren"
    if fout:
        meld(fout)
        return 2
    try:
        if args.blind:
            g.controleer_blind_pad(args.uit)
        opslag = g.Opslag(g.ZOEKERS[args.zoeker](), args.map)
        with g.alleen_lezen(database.settings.db_path) as s:
            themas = alle_correspondenties(s)
            eigen = g.lees_themas(args.themas, [c.titel for c in themas]) if args.themas else None
            corpora = {code: g.corpus(s, code) for code in dict.fromkeys(c for p in paren for c in p)}
        if leeg := [code for code, artikelen in corpora.items() if not artikelen]:
            raise g.GelijkenisFout(f"Geen hoofdcodificatie geïmporteerd voor {', '.join(leeg)}.")
        metingen = [g.meet(opslag, corpora, themas, v, n, meld) for v, n in paren]
        print(f"Zoeker: {args.zoeker}; {len(themas)} thema's; artikelen: " + ", ".join(f"{c} {len(a)}" for c, a in corpora.items()))
        for m in metingen:
            print("\n" + g.rapport(m, eigen))
        print(f"\nVectoren: {opslag.berekend} berekend, {opslag.gelezen} uit de map, {opslag.seconden:.1f} s")

        uitslagen = [u for m in metingen for u in m.uitslagen if not g.is_insteldeel(u.paar.thema)]
        oordelen = None
        if args.beoordeel:
            with database.session() as s:
                oordelen, usd = g.beoordeel(s, uitslagen, args.beoordeel, args.max_usd, args.uit, meld)
            g.schrijf_oordelen(args.uit / "oordelen.json", oordelen)
            for v, n in paren:
                deel = [o for o in oordelen if (o.uitslag.paar.van, o.uitslag.paar.naar) == (v, n)]
                print("\n" + g.rapport_oordelen(v, n, deel))
                if eigen is not None:
                    print(g.rapport_oordelen(v, n, [o for o in deel if o.uitslag.paar.thema in eigen], "eigen thema's"))
            print(f"\nKosten in deze map: ${usd:.2f}; oordelen in {args.uit / 'oordelen.json'}")
        if args.blind:
            g.schrijf_blind(args.uit, args.blind, uitslagen, [u.paar for m in metingen for u in m.uitslagen], corpora, oordelen)
            print(f"\nBlinde toets: {args.uit / g.BLIND}; antwoordblad: {args.uit / g.BLIND_ANTWOORDEN}")
    except (g.GelijkenisFout, claude.ClaudeFout) as e:
        meld(str(e))
        return 1
    return 0


def cmd_hertaal(args) -> int:
    from .services import herkennen

    database.init_db()
    with database.session() as s:
        u = herkennen.hertaal(s, args.taal, doen=args.doen, maximum=args.max)
    print(f"{'Omgezet' if args.doen else 'Om te zetten'}: {u.omgezet} van {u.bekeken} uitspraken naar {args.taal}; "
          f"{u.overgeslagen} overgeslagen (zelf nagekeken, of geen ECLI/CELEX), {u.mislukt} niet gevonden bij de bron")
    if not args.doen and u.omgezet:
        print("Dit was een proef; voeg --doen toe om het ook op te slaan.")
    return 0


def cmd_rebuild_fts(_args) -> int:
    database.init_db()
    database.rebuild_fts()
    print("Zoekindex opnieuw opgebouwd.")
    return 0


def cmd_brontips(args) -> int:
    """Bronnen die de beheerder op /dekking aandroeg, voor wie een importer gaat bouwen."""
    from .db import init_db, session
    from .services import bronhulp

    init_db()
    with session() as s:
        for code, rij in sorted(bronhulp.tips(s).items()):
            for t in rij:
                print("\t".join([code, t.url, t.naam or "", str(t.versie or ""), (t.voorwaarden or "").replace("\n", " ")]))
    return 0


def cmd_wachtlijst(args) -> int:
    """Wachtlijst tonen, of het bericht van de opening sturen en elk adres na verzending wissen.

    Het bericht staat in een tekstbestand: de eerste regel is het onderwerp, de rest de tekst. Staat er naast
    `opening.txt` een `opening.de.txt`, dan krijgt wie zich in het Duits aanmeldde die versie. Met `opening.html` (of `opening.de.html`)
    ernaast gaat de opgemaakte versie mee. `--naar` stuurt alleen een proefbericht, zonder iets te wissen."""
    import smtplib
    from pathlib import Path

    from sqlalchemy import select

    from .db import init_db, session
    from .models import Wachtlijst
    from .services import mail

    init_db()
    with session() as s:
        rijen = s.scalars(select(Wachtlijst).order_by(Wachtlijst.aangemeld)).all()
        if not args.tekst:
            for r in rijen:
                print(f"{r.aangemeld:%Y-%m-%d}\t{r.taal}\t{r.email}")
            print(f"{len(rijen)} adres(sen)", file=sys.stderr)
            return 0
        basis = Path(args.tekst)
        if not basis.is_file():
            print(f"{basis} bestaat niet", file=sys.stderr)
            return 1

        def bericht(taal: str) -> tuple[str, str, str | None]:
            pad = basis.with_name(f"{basis.stem}.{taal}{basis.suffix}")
            pad = pad if pad.is_file() else basis
            onderwerp, _, tekst = pad.read_text(encoding="utf-8").partition("\n")
            opgemaakt = pad.with_suffix(".html")  # hoort bij dezelfde taal als de tekst
            html = opgemaakt.read_text(encoding="utf-8") if opgemaakt.is_file() else None
            return onderwerp.strip(), tekst.lstrip("\n"), html

        if args.naar:
            onderwerp, tekst, html = bericht(args.taal)
            if not mail.stuur(args.naar, onderwerp, tekst, html=html):
                print("proefbericht niet verstuurd", file=sys.stderr)
                return 1
            print(f"proefbericht naar {args.naar}; de wachtlijst is niet aangeraakt", file=sys.stderr)
            return 0
        if not args.doen:
            for r in rijen:
                print(f"{r.email}\t{bericht(r.taal)[0]}")
            print(f"proef: {len(rijen)} bericht(en); met --doen versturen en de adressen wissen", file=sys.stderr)
            return 0
        if not mail.aan():
            print("SYNOPTIKON_SMTP_HOST en SYNOPTIKON_SMTP_FROM ontbreken", file=sys.stderr)
            return 1
        verstuurd = 0
        with mail.verbinding() as smtp:
            for r in rijen:
                onderwerp, tekst, html = bericht(r.taal)
                try:
                    smtp.send_message(mail.bericht(r.email, onderwerp, tekst, html=html))
                except smtplib.SMTPException as e:  # dit adres blijft staan voor een volgende ronde
                    print(f"{r.email}: {e}", file=sys.stderr)
                    continue
                s.delete(r)
                s.commit()
                verstuurd += 1
        print(f"{verstuurd} van {len(rijen)} verstuurd en gewist", file=sys.stderr)
        return 0 if verstuurd == len(rijen) else 1


def cmd_dekking(args) -> int:
    """Meten hoe compleet elk stelsel is (services/dekking.py)."""
    from .services import dekking

    if dekking.bijwerken_loopt():
        print("dekking: overgeslagen, er loopt een bijwerkronde (.bijwerken.lock)", flush=True)
        return 0
    # In de container is dit proces PID 1, en dan negeert Linux SIGTERM zonder handler: `docker stop` en een time-out van
    # systemd stopten alleen de docker-client, terwijl de meting onzichtbaar doorliep.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    database.init_db()
    with database.session() as s:
        rijen = dekking.meet_alles(s, [c.upper() for c in args.stelsel] if args.stelsel else None)
        if not args.stelsel:  # daarna de hele wereld per werelddeel, ook wat (nog) geen bron heeft
            for g in dekking.wereld(s):
                status = {k: sum(1 for r in g.regels if r.status == k) for k in ("importer", "gepland", "geen_bron", "onbekend")}
                print(f"{g.naam}: {len(g.regels)} stelsels, {g.gemeten} gemeten · "
                      + ", ".join(f"{n} {k.replace('_', ' ')}" for k, n in status.items() if n))
    return 1 if any(r.fout for r in rijen) else 0


def cmd_bronnen(args) -> int:
    """Welke bronnen staan in de database (bron_url van de wetteksten), met hun licentie uit services/gegevensbronnen.py;
    een domein zonder regel daar is een fout (exitcode 1)."""
    from collections import Counter

    from sqlalchemy import select

    from .models import Wettekst
    from .services import gegevensbronnen as gb

    database.init_db()
    with database.session() as s:
        tel = Counter(gb.domein(u) for (u,) in s.execute(select(Wettekst.bron_url)) if u)
    zonder = 0
    for d, n in tel.most_common():
        b = gb.van(f"https://{d}")
        if b is None:
            zonder += 1
            print(f"{d:40} {n:7}  GEEN REGEL in gegevensbronnen.py")
        else:
            print(f"{d:40} {n:7}  {b.hergebruik:10} {'' if b.geverifieerd else '(niet geverifieerd) '}{b.licentie}")
    return 1 if zonder else 0


def cmd_uitspraken(args) -> int:
    """Uitspraken inlezen uit data.rechtspraak.nl, icj-cij.org, HUDOC (EHRM) of Find Case Law (VK)."""
    from datetime import date

    database.init_db()
    if getattr(args, "bron", "rechtspraak") == "find-case-law":
        from .importers import find_case_law

        with database.session() as s:
            r = find_case_law.importeer(s, hof=args.hof, sinds=date.fromisoformat(args.sinds) if args.sinds else None,
                                        limiet=args.limiet, opnieuw=args.opnieuw)
        print(f"Find Case Law {args.hof}: {r.bekeken} bekeken, {r.nieuw} nieuw, {r.overgeslagen} al aanwezig, "
              f"{r.fouten} fouten")
        return 0
    if getattr(args, "bron", "rechtspraak") == "icj":
        from .importers import icj

        with database.session() as s:
            r = icj.importeer(s, limiet=args.limiet, opnieuw=args.opnieuw)
        print(f"icj-cij.org: {r.bekeken} bekeken, {r.nieuw} nieuw, {r.overgeslagen} al aanwezig, "
              f"{r.fouten} fouten (bron meldt {r.totaal_bron})")
        return 0
    if args.bron == "courtlistener":
        from .importers import courtlistener, ruimte

        hoven = list(courtlistener.HOVEN) if "alle" in args.hoven else args.hoven
        with database.session() as s:
            try:
                r = courtlistener.importeer(s, hoven, limiet=args.limiet, opnieuw=args.opnieuw,
                                            melding=lambda t: print(t, flush=True))
            except ruimte.Stop as e:
                print(f"CourtListener: gestopt, {e}", file=sys.stderr)
                return 1
        print(f"CourtListener {r.versie} ({' '.join(hoven)}): {r.bekeken} bekeken, {r.nieuw} nieuw, {r.bijgewerkt} bijgewerkt, "
              f"{r.overgeslagen} al aanwezig, {r.zonder_tekst} zonder tekst, {r.gekoppeld} verwijzingen gekoppeld, {r.fouten} fouten")
        return 0
    if args.bron in ("insc", "zacc", "nzsc"):
        from .plugins import importer

        with database.session() as s:
            r = importer(args.bron).importeer(s, limiet=args.limiet, opnieuw=args.opnieuw)
        print(f"{args.bron}: {r.bekeken} bekeken, {r.nieuw} nieuw, {r.overgeslagen} al aanwezig, {r.fouten} fouten")
        return 0
    from .importers import rechtspraak_nl

    with database.session() as s:
        if args.bron == "hudoc":
            from .importers import hudoc

            r = hudoc.importeer(s, belang=args.belang, limiet=args.limiet, opnieuw=args.opnieuw)
            print(f"hudoc EHRM: {r.bekeken} bekeken, {r.nieuw} nieuw, {r.overgeslagen} al aanwezig, "
                  f"{r.fouten} fouten (bron meldt {r.totaal_bron})")
            return 0
        sinds = date.fromisoformat(args.sinds) if args.sinds else None
        for inst in args.instantie:
            r = rechtspraak_nl.importeer(s, inst.upper(), sinds=sinds, limiet=args.limiet, opnieuw=args.opnieuw)
            print(f"rechtspraak.nl {inst.upper()}: {r.bekeken} bekeken, {r.nieuw} nieuw, {r.overgeslagen} al aanwezig, "
                  f"{r.fouten} fouten (bron meldt {r.totaal_bron})")
    return 0


def cmd_verdragen(args) -> int:
    """VN-verdragen inlezen (importers/mtdsg.py)."""
    from .importers import mtdsg

    database.init_db()
    with database.session() as s:
        r = mtdsg.importeer(s, limiet=args.limiet, teksten=args.teksten)
        print(f"MTDSG: {r.bekeken} bekeken, {r.nieuw} nieuw, {r.bijgewerkt} bijgewerkt, "
              f"{r.partijen} partijen, {r.onbekende_staten} onbekende staten, "
              f"{r.teksten} teksten, {r.fouten} fouten")
    return 1 if r.fouten else 0


def cmd_partijen(args) -> int:
    """Partijen bij verdragen inlezen uit de statustabellen van de depositaris (importers/hcch.py, bwbv.py)."""
    from .importers import bwbv, hcch

    module, naam = (bwbv, "BWBV") if args.bron == "bwbv" else (hcch, "HCCH")
    database.init_db()
    with database.session() as s:
        r = module.importeer_partijen(s, limiet=args.limiet, melding=lambda t: print(t, flush=True))
    print(f"{naam}: {r.bekeken} verdragen bekeken, {r.nieuw} partijen nieuw, {r.bijgewerkt} bijgewerkt, "
          f"{r.verwijderd} verwijderd, {r.overgeslagen} staten overgeslagen, {r.fouten} fouten")
    return 1 if r.fouten else 0


def cmd_serve(args) -> int:
    import uvicorn

    uvicorn.run("synoptikon.main:app", host=args.host, port=args.port, reload=args.reload, workers=1)
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="synoptikon", description="Synoptikon")
    sub = p.add_subparsers(dest="opdracht", required=True)

    sub.add_parser("init", help="database aanmaken").set_defaults(fn=cmd_init)
    s = sub.add_parser("seed", help="voorbeeldinhoud laden")
    s.add_argument("--overschrijf", action="store_true", help="bestaande voorbeeldvragen vervangen")
    s.set_defaults(fn=cmd_seed)
    s = sub.add_parser("hash-password", help="scrypt-hash maken voor SYNOPTIKON_PASSWORD_HASH")
    s.add_argument("wachtwoord", nargs="?")
    s.set_defaults(fn=cmd_hash_password)
    s = sub.add_parser("dekking", help="meten hoe compleet elk stelsel is: officieel register tegenover wat er in Synoptikon staat")
    s.add_argument("--stelsel", nargs="*", help="alleen deze stelsels, bijv. --stelsel de nl")
    s.set_defaults(fn=cmd_dekking)
    s = sub.add_parser("uitspraken", help="uitspraken inlezen uit data.rechtspraak.nl (standaard de Hoge Raad), icj-cij.org, HUDOC (EHRM) of Find Case Law (VK; vergunning vereist)")
    s.add_argument("--bron", choices=["rechtspraak", "icj", "hudoc", "find-case-law", "insc", "zacc", "nzsc", "courtlistener"], default="rechtspraak",
                   help="rechtspraak (data.rechtspraak.nl, standaard), icj (Internationaal Gerechtshof), hudoc (EHRM) of find-case-law (Find Case Law, VK; vergunning voor computationele analyse vereist); insc, zacc en nzsc: de hoogste rechters van India, Zuid-Afrika en Nieuw-Zeeland; courtlistener: federale rechtspraak van de VS uit de bulkbestanden (streamt ruim 60 GB)")
    s.add_argument("--instantie", nargs="*", default=["HR"], help="HR · PHR · RVS · CRVB · CBB (rechtspraak)")
    s.add_argument("--hof", default="uksc", help="find-case-law: uksc · ukpc · ewca/civ · ewca/crim · ewhc of ewhc/<kamer> (standaard uksc)")
    s.add_argument("--hoven", nargs="+", default=["scotus"], help="courtlistener: scotus · ca1 … ca11 · cadc · cafc, of alle (standaard scotus)")
    s.add_argument("--belang", type=int, default=1, help="hudoc: importance 1–4 (1 = key cases)")
    s.add_argument("--sinds", help="alleen sinds JJJJ-MM-DD (rechtspraak: gewijzigd; find-case-law: uitspraakdatum)")
    s.add_argument("--limiet", type=int, help="hoogstens zoveel ECLI's per instantie (icj: zaken; find-case-law: uitspraken)")
    s.add_argument("--opnieuw", action="store_true", help="ook wat er al staat opnieuw ophalen")
    s.set_defaults(fn=cmd_uitspraken)
    s = sub.add_parser("verdragen", help="verdragen inlezen als Wettekst onder stelsel UN: --bron mtdsg (Multilateral Treaties Deposited with the Secretary-General)")
    s.add_argument("--bron", choices=["mtdsg"], default="mtdsg", help="mtdsg: verdragen neergelegd bij de Secretaris-Generaal")
    s.add_argument("--limiet", type=int, help="hoogstens zoveel verdragen")
    s.add_argument("--teksten", action="store_true", help="ook de authentieke Engelse pdf-tekst ophalen en in artikelen knippen")
    s.set_defaults(fn=cmd_verdragen)
    s = sub.add_parser("partijen", help="partijen bij verdragen inlezen uit de statustabel: --bron hcch of bwbv")
    s.add_argument("--bron", choices=["hcch", "bwbv"], default="hcch",
                   help="hcch: statustabellen van hcch.net; bwbv: partijentabellen van verdragenbank.overheid.nl")
    s.add_argument("--limiet", type=int, help="hoogstens zoveel verdragen")
    s.set_defaults(fn=cmd_partijen)
    s = sub.add_parser("bronnen", help="bronnen in de database met hun licentie; meldt domeinen zonder regel in gegevensbronnen.py")
    s.set_defaults(fn=cmd_bronnen)
    s = sub.add_parser("profiel", help="profielen tonen of één profiel wijzigen (naam, rol, taal, wachtwoord, aan/uit)")
    s.add_argument("id", type=int, nargs="?", help="profiel-id (1–5 de vaste plekken, daarna wie zich aanmeldde); zonder id: overzicht")
    s.add_argument("--gebruikersnaam")
    s.add_argument("--naam")
    s.add_argument("--rol", help="beheerder · redacteur · lezer")
    s.add_argument("--taal", help="nl · fr · de · it · en · es")
    s.add_argument("--wachtwoord", action="store_true", help="nieuw wachtwoord vragen")
    s.add_argument("--aan", action="store_true")
    s.add_argument("--uit", action="store_true")
    s.set_defaults(fn=cmd_profiel)
    s = sub.add_parser("import", help="wettekst importeren: nl BWBR…, de bgb, fr LEGITEXT…, it urn:nir:…, es BOE-A-…, ch cc/…, be <etaamb>, en ukpga/…, eu CELEX, id uu/…, ee <aktnummer>, lu code/…, ie <act>, sk SK/ZZ/…, hr sluzbeni/…, bg <idMat>")
    s.add_argument("stelsel", choices=["nl", "de", "fr", "it", "es", "ch", "be", "en", "eu", "gr", "id", "ee", "lu", "ie", "sk", "hr", "bg"])
    s.add_argument("id")
    s.add_argument("--wet", help="citeerafkorting als het niet de hoofdcodificatie is, bijv. OR, 'C. consom.', TRLGDCU")
    s.add_argument("--bestand", help="lokaal bestand gebruiken in plaats van downloaden (FR: map met de LEGI-dump)")
    s.add_argument("--artikelen", help="FR: kommagescheiden artikelnummers, bijv. 1196,2276")
    s.add_argument("--datum", help="FR: geldigheidsdatum JJJJ-MM-DD")
    s.add_argument("--taal", help="EU: taal van de tekst (standaard de)")
    s.add_argument("--systematiek", action="store_true", help="na het importeren de systematiekboom aanvullen uit de wettekst")
    s.set_defaults(fn=cmd_import)
    s = sub.add_parser("import-alles", help="alle wetboeken en wetten uit het register importeren")
    s.add_argument("--stelsel", nargs="*", help="alleen deze stelsels, bijv. --stelsel it es")
    s.add_argument("--legi", help="map met de uitgepakte LEGI-dump (scripts/legi_ophalen.sh), nodig voor FR")
    s.add_argument("--systematiek", action="store_true", help="systematiekboom aanvullen waar het register dat aangeeft")
    s.set_defaults(fn=cmd_import_alles)
    s = sub.add_parser("import-bulk", help="alle wetten van een bron: de (gesetze-im-internet.de), eu (geldende EU-handelingen, Duits; verdragen in zes talen), "
                       "nl (alle geldende wetten en AMvB's uit het BWB), nlv (alle geldende verdragen uit het BWB in elke taalversie), "
                       "dk (alle geldende love en lovbekendtgørelser uit Retsinformation), "
                       "pl (alle geldende ustawy uit de ELI-API van de Sejm, alleen nieuwe tekst jednolity), "
                       "fr (alle codes uit de LEGI-dump, na `synoptikon legi --alle`), "
                       "at (alle geldende Bundesgesetze en Bundesverfassungsgesetze uit het RIS)")
    s.add_argument("bron", choices=["de", "eu", "nl", "fr", "nlv", "dk", "pl", "at"])
    s.add_argument("--parallel", type=int, default=4, help="downloads tegelijk")
    s.add_argument("--limiet", type=int, help="hoogstens zoveel wetten (proef)")
    s.add_argument("--opnieuw", action="store_true", help="ook wat er al is opnieuw ophalen")
    s.add_argument("--verdragen", action="store_true", help="EU: alleen VEU, VWEU en Handvest")
    s.add_argument("--taalversies", action="store_true", help="EU: de belangrijke handelingen (AVG, Rome I …) ook in nl, fr, it, en, es")
    s.set_defaults(fn=cmd_import_bulk)
    s = sub.add_parser("bijwerken", help="alle wetteksten met de bron vergelijken en alleen wat veranderde opslaan (wekelijks, in delen)")
    s.add_argument("--bron", nargs="*", choices=["register", "fr", "de", "nl", "nl-verdragen", "partijen", "pl", "eu-catalogus", "eu", "find-case-law", "insc", "zacc", "nzsc", "mtdsg", "aanvullen"],
                   help="alleen deze bronnen")
    s.add_argument("--stelsel", nargs="*", help="alleen deze stelsels, bijv. --stelsel nl de")
    s.add_argument("--deel", help="k/n: alleen het k-de van n vaste delen van elke bron, bijv. 3/7 (elke dag een zevende)")
    s.add_argument("--droog", action="store_true", help="alleen tonen wat aan de beurt is; niets ophalen of opslaan")
    s.add_argument("--max-minuten", type=float, help="netjes stoppen na zoveel minuten")
    s.add_argument("--limiet", type=int, help="hoogstens zoveel wetten ophalen per bron (proef)")
    s.set_defaults(fn=cmd_bijwerken)
    s = sub.add_parser("herlees-nl", help="NL-wetten opnieuw ophalen en bijwerken, ook zonder nieuwe versie: herlees-nl BWBR0001827 …")
    s.add_argument("ids", nargs="+")
    s.set_defaults(fn=cmd_herlees_nl)
    s = sub.add_parser("legi", help="FR: LEGI-dump van de DILA ophalen (eenmalig ±1,1 GB gestreamd) en bijwerken")
    s.add_argument("codes", nargs="*", help="LEGITEXT-codes (standaard die uit het register)")
    s.add_argument("--map", help="doelmap (standaard SYNOPTIKON_LEGI_DIR of <datamap>/legi)")
    s.add_argument("--alle", action="store_true", help="alle geldende codes in plaats van alleen die uit het register")
    s.set_defaults(fn=cmd_legi)
    s = sub.add_parser("eu-catalogus", help="geldende verordeningen en richtlijnen, repertorium en nationale uitvoeringsmaatregelen ophalen uit Cellar")
    s.add_argument("--zonder-nims", action="store_true", help="nationale uitvoeringsmaatregelen overslaan")
    s.set_defaults(fn=cmd_eu_catalogus)
    s = sub.add_parser("vertalingen", help="vertaalgeheugen voor eigen inhoud: stand, export (ontbrekend), import, seed")
    s.add_argument("actie", choices=["stand", "export", "import", "seed"])
    s.add_argument("--taal", choices=["nl", "fr", "de", "it", "en", "es"], help="nl: vertaling van tekst die in een andere taal geschreven is")
    s.add_argument("--bestand", help="import: JSON {brontekst: vertaling}")
    s.add_argument("--herkomst", default="claude", choices=["claude", "eigen"])
    s.add_argument("--overschrijf", action="store_true", help="import: bestaande machinevertalingen vervangen (eigen vertalingen nooit)")
    s.set_defaults(fn=cmd_vertalingen)
    s = sub.add_parser("eu-talen", help="officiële titels en rubrieknamen van de EU-catalogus in fr, de, it, en en es ophalen uit Cellar")
    s.add_argument("--taal", action="append", choices=["fr", "de", "it", "en", "es"], help="alleen deze taal (herhaalbaar)")
    s.set_defaults(fn=cmd_eu_talen)
    s = sub.add_parser("systematiek", help="systematiekboom aanvullen uit een geïmporteerde wettekst: nl BWBR0005291, de bgb, fr LEGITEXT…")
    s.add_argument("stelsel", choices=["nl", "de", "fr", "it", "es", "ch", "be", "en", "eu"])
    s.add_argument("id")
    s.add_argument("--versie", help="specifieke versie (standaard de laatst opgehaalde)")
    s.set_defaults(fn=cmd_systematiek)
    s = sub.add_parser("notities", help="kaartvoorstellen uit nieuwe en gewijzigde notities (Claude), per vak in 'Notities · <vak>'")
    s.add_argument("--profiel", type=int, default=1)
    s.add_argument("--max", type=int, default=10, help="hoogstens zoveel notities per ronde (standaard 10)")
    s.add_argument("--droog", action="store_true", help="alleen tonen welke notities aan de beurt zijn")
    s.set_defaults(fn=cmd_notities)
    s = sub.add_parser("gelijkenis-meten", help="proef: hoe goed een zoeker tegenhangers vindt, getoetst aan de correspondentietabel")
    s.add_argument("--zoeker", default="letterreeksen", choices=["letterreeksen", "bge-m3"])
    s.add_argument("--van", help="bronstelsel (standaard NL, DE en FR)")
    s.add_argument("--naar", help="doelstelsel (standaard NL, DE en FR)")
    s.add_argument("--map", type=Path, help="map om vectoren in te bewaren; ongewijzigde artikelen worden dan niet opnieuw berekend")
    s.add_argument("--themas", type=Path, help="bestand met één thematitel per regel: daarnaast een eigen score voor die thema's in het rapportdeel")
    s.add_argument("--beoordeel", metavar="MODEL", help="top 30 van het rapportdeel aan Claude voorleggen (kost geld)")
    s.add_argument("--max-usd", type=float, help="plafond voor --beoordeel, samen met eerdere batches in --uit; erboven wordt niets verstuurd")
    s.add_argument("--blind", type=int, metavar="N", help="toets met N paren schrijven, waarvan een vijfde bewust fout")
    s.add_argument("--uit", type=Path, help="map voor de uitvoer van --beoordeel en --blind")
    s.set_defaults(fn=cmd_gelijkenis_meten)
    s = sub.add_parser("hertaal", help="uitspraken opnieuw bij de bron ophalen in de taal van het recht")
    s.add_argument("--taal", default="de", help="doeltaal (standaard de)")
    s.add_argument("--max", type=int, default=None, help="hoogstens zoveel omzetten")
    s.add_argument("--doen", action="store_true", help="opslaan; zonder deze vlag een proef")
    s.set_defaults(fn=cmd_hertaal)
    sub.add_parser("rebuild-fts", help="zoekindex opnieuw opbouwen").set_defaults(fn=cmd_rebuild_fts)
    s = sub.add_parser("brontips", help="bronnen die op /dekking zijn aangedragen voor stelsels zonder bron")
    s.set_defaults(fn=cmd_brontips)
    s = sub.add_parser("wachtlijst", help="wachtlijst tonen; met --tekst het bericht van de opening (proef, met --doen versturen en wissen)")
    s.add_argument("--tekst", help="bestand: eerste regel onderwerp, daarna de tekst; per taal naast elkaar als naam.de.txt")
    wijze = s.add_mutually_exclusive_group()
    wijze.add_argument("--doen", action="store_true", help="echt versturen en elk verstuurd adres wissen")
    wijze.add_argument("--naar", metavar="ADRES", help="met --tekst: alleen een proefbericht naar dit adres")
    s.add_argument("--taal", default="nl", help="taal van het proefbericht (standaard nl)")
    s.set_defaults(fn=cmd_wachtlijst)
    s = sub.add_parser("serve", help="ontwikkelserver starten")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8000)
    s.add_argument("--reload", action="store_true")
    s.set_defaults(fn=cmd_serve)

    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())

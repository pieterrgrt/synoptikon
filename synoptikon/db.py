"""Databaseverbinding, schema en full-text-index.

SQLite met FTS5, gemotiveerd in README.md. De FTS-tabellen zijn externe-
inhoudstabellen (`content=`) die via triggers synchroon blijven met de
gewone tabellen; zo kost zoeken geen extra opslag van de teksten.
"""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from . import verborgen  # noqa: F401  (het filter op elke Session)
from .config import settings
from .models import Base

_engine = None
_SessionLocal: sessionmaker[Session] | None = None


def engine():
    global _engine, _SessionLocal
    if _engine is None:
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        # timeout: een bulkimport schrijft lang door; andere schrijvers wachten dan in plaats van "database is locked"
        _engine = create_engine(f"sqlite:///{settings.db_path}", future=True, connect_args={"timeout": 60})

        @event.listens_for(_engine, "connect")
        def _pragmas(dbapi_conn, _record):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA synchronous=NORMAL")
            # Lezen via mmap (gedeelde, terug te winnen paginacache van het OS, geen eigen geheugen per verbinding)
            # en een iets grotere eigen cache: 8 MB per verbinding in plaats van 2 MB.
            cur.execute("PRAGMA mmap_size=268435456")
            cur.execute("PRAGMA cache_size=-8000")
            cur.execute("PRAGMA temp_store=MEMORY")
            cur.close()
            from .services.zoeken import wet_van

            dbapi_conn.create_function("wet_van", 1, wet_van, deterministic=True)

        _SessionLocal = sessionmaker(bind=_engine, expire_on_commit=False, future=True)
    return _engine


def session_factory() -> sessionmaker[Session]:
    engine()
    assert _SessionLocal is not None
    return _SessionLocal


@contextmanager
def session() -> Iterator[Session]:
    s = session_factory()()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


def get_session() -> Iterator[Session]:
    """FastAPI-dependency."""
    s = session_factory()()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


# De tokenizer unicode61 met remove_diacritics 2 vouwt é/è/ë samen met e en
# ü met u, zodat "delivrance" ook "délivrance" vindt en "Ubergabe" "Übergabe".
_FTS_DDL = """
CREATE VIRTUAL TABLE IF NOT EXISTS vraag_fts USING fts5(
    titel, omschrijving, rechtsgebied, tags,
    content='vraag', content_rowid='id',
    tokenize="unicode61 remove_diacritics 2"
);
CREATE TRIGGER IF NOT EXISTS vraag_ai AFTER INSERT ON vraag BEGIN
    INSERT INTO vraag_fts(rowid, titel, omschrijving, rechtsgebied, tags)
    VALUES (new.id, new.titel, new.omschrijving, new.rechtsgebied, new.tags);
END;
CREATE TRIGGER IF NOT EXISTS vraag_ad AFTER DELETE ON vraag BEGIN
    INSERT INTO vraag_fts(vraag_fts, rowid, titel, omschrijving, rechtsgebied, tags)
    VALUES ('delete', old.id, old.titel, old.omschrijving, old.rechtsgebied, old.tags);
END;
CREATE TRIGGER IF NOT EXISTS vraag_au AFTER UPDATE ON vraag BEGIN
    INSERT INTO vraag_fts(vraag_fts, rowid, titel, omschrijving, rechtsgebied, tags)
    VALUES ('delete', old.id, old.titel, old.omschrijving, old.rechtsgebied, old.tags);
    INSERT INTO vraag_fts(rowid, titel, omschrijving, rechtsgebied, tags)
    VALUES (new.id, new.titel, new.omschrijving, new.rechtsgebied, new.tags);
END;

CREATE VIRTUAL TABLE IF NOT EXISTS bron_fts USING fts5(
    citeertitel, titel, tekst, vindplaats, opmerking,
    content='bron', content_rowid='id',
    tokenize="unicode61 remove_diacritics 2"
);
CREATE TRIGGER IF NOT EXISTS bron_ai AFTER INSERT ON bron BEGIN
    INSERT INTO bron_fts(rowid, citeertitel, titel, tekst, vindplaats, opmerking)
    VALUES (new.id, new.citeertitel, new.titel, new.tekst, new.vindplaats, new.opmerking);
END;
CREATE TRIGGER IF NOT EXISTS bron_ad AFTER DELETE ON bron BEGIN
    INSERT INTO bron_fts(bron_fts, rowid, citeertitel, titel, tekst, vindplaats, opmerking)
    VALUES ('delete', old.id, old.citeertitel, old.titel, old.tekst, old.vindplaats, old.opmerking);
END;
CREATE TRIGGER IF NOT EXISTS bron_au AFTER UPDATE ON bron BEGIN
    INSERT INTO bron_fts(bron_fts, rowid, citeertitel, titel, tekst, vindplaats, opmerking)
    VALUES ('delete', old.id, old.citeertitel, old.titel, old.tekst, old.vindplaats, old.opmerking);
    INSERT INTO bron_fts(rowid, citeertitel, titel, tekst, vindplaats, opmerking)
    VALUES (new.id, new.citeertitel, new.titel, new.tekst, new.vindplaats, new.opmerking);
END;

CREATE VIRTUAL TABLE IF NOT EXISTS begrip_fts USING fts5(
    term, definitie, vindplaats,
    content='begrip', content_rowid='id',
    tokenize="unicode61 remove_diacritics 2"
);
CREATE TRIGGER IF NOT EXISTS begrip_ai AFTER INSERT ON begrip BEGIN
    INSERT INTO begrip_fts(rowid, term, definitie, vindplaats)
    VALUES (new.id, new.term, new.definitie, new.vindplaats);
END;
CREATE TRIGGER IF NOT EXISTS begrip_ad AFTER DELETE ON begrip BEGIN
    INSERT INTO begrip_fts(begrip_fts, rowid, term, definitie, vindplaats)
    VALUES ('delete', old.id, old.term, old.definitie, old.vindplaats);
END;
CREATE TRIGGER IF NOT EXISTS begrip_au AFTER UPDATE ON begrip BEGIN
    INSERT INTO begrip_fts(begrip_fts, rowid, term, definitie, vindplaats)
    VALUES ('delete', old.id, old.term, old.definitie, old.vindplaats);
    INSERT INTO begrip_fts(rowid, term, definitie, vindplaats)
    VALUES (new.id, new.term, new.definitie, new.vindplaats);
END;

CREATE VIRTUAL TABLE IF NOT EXISTS antwoord_fts USING fts5(
    kern, analyse,
    content='antwoord', content_rowid='id',
    tokenize="unicode61 remove_diacritics 2"
);
CREATE TRIGGER IF NOT EXISTS antwoord_ai AFTER INSERT ON antwoord BEGIN
    INSERT INTO antwoord_fts(rowid, kern, analyse) VALUES (new.id, new.kern, new.analyse);
END;
CREATE TRIGGER IF NOT EXISTS antwoord_ad AFTER DELETE ON antwoord BEGIN
    INSERT INTO antwoord_fts(antwoord_fts, rowid, kern, analyse) VALUES ('delete', old.id, old.kern, old.analyse);
END;
CREATE TRIGGER IF NOT EXISTS antwoord_au AFTER UPDATE ON antwoord BEGIN
    INSERT INTO antwoord_fts(antwoord_fts, rowid, kern, analyse) VALUES ('delete', old.id, old.kern, old.analyse);
    INSERT INTO antwoord_fts(rowid, kern, analyse) VALUES (new.id, new.kern, new.analyse);
END;

CREATE VIRTUAL TABLE IF NOT EXISTS wettekst_artikel_fts USING fts5(
    nummer, opschrift, tekst,
    content='wettekst_artikel', content_rowid='id',
    tokenize="unicode61 remove_diacritics 2"
);
CREATE TRIGGER IF NOT EXISTS wa_ai AFTER INSERT ON wettekst_artikel BEGIN
    INSERT INTO wettekst_artikel_fts(rowid, nummer, opschrift, tekst) VALUES (new.id, new.nummer, new.opschrift, new.tekst);
END;
CREATE TRIGGER IF NOT EXISTS wa_ad AFTER DELETE ON wettekst_artikel BEGIN
    INSERT INTO wettekst_artikel_fts(wettekst_artikel_fts, rowid, nummer, opschrift, tekst)
    VALUES ('delete', old.id, old.nummer, old.opschrift, old.tekst);
END;
CREATE TRIGGER IF NOT EXISTS wa_au AFTER UPDATE ON wettekst_artikel BEGIN
    INSERT INTO wettekst_artikel_fts(wettekst_artikel_fts, rowid, nummer, opschrift, tekst)
    VALUES ('delete', old.id, old.nummer, old.opschrift, old.tekst);
    INSERT INTO wettekst_artikel_fts(rowid, nummer, opschrift, tekst) VALUES (new.id, new.nummer, new.opschrift, new.tekst);
END;

CREATE VIRTUAL TABLE IF NOT EXISTS eu_handeling_fts USING fts5(
    celex, nummer, roepnaam, titel,
    content='eu_handeling', content_rowid='rowid',
    tokenize="unicode61 remove_diacritics 2"
);
CREATE TRIGGER IF NOT EXISTS eu_ai AFTER INSERT ON eu_handeling BEGIN
    INSERT INTO eu_handeling_fts(rowid, celex, nummer, roepnaam, titel) VALUES (new.rowid, new.celex, new.nummer, new.roepnaam, new.titel);
END;
CREATE TRIGGER IF NOT EXISTS eu_ad AFTER DELETE ON eu_handeling BEGIN
    INSERT INTO eu_handeling_fts(eu_handeling_fts, rowid, celex, nummer, roepnaam, titel)
    VALUES ('delete', old.rowid, old.celex, old.nummer, old.roepnaam, old.titel);
END;
CREATE VIRTUAL TABLE IF NOT EXISTS eu_titel_fts USING fts5(
    titel,
    content='eu_titel', content_rowid='rowid',
    tokenize="unicode61 remove_diacritics 2"
);
CREATE TRIGGER IF NOT EXISTS eut_ai AFTER INSERT ON eu_titel BEGIN
    INSERT INTO eu_titel_fts(rowid, titel) VALUES (new.rowid, new.titel);
END;
CREATE TRIGGER IF NOT EXISTS eut_ad AFTER DELETE ON eu_titel BEGIN
    INSERT INTO eu_titel_fts(eu_titel_fts, rowid, titel) VALUES ('delete', old.rowid, old.titel);
END;
CREATE TRIGGER IF NOT EXISTS eut_au AFTER UPDATE ON eu_titel BEGIN
    INSERT INTO eu_titel_fts(eu_titel_fts, rowid, titel) VALUES ('delete', old.rowid, old.titel);
    INSERT INTO eu_titel_fts(rowid, titel) VALUES (new.rowid, new.titel);
END;
CREATE TRIGGER IF NOT EXISTS eu_au AFTER UPDATE ON eu_handeling BEGIN
    INSERT INTO eu_handeling_fts(eu_handeling_fts, rowid, celex, nummer, roepnaam, titel)
    VALUES ('delete', old.rowid, old.celex, old.nummer, old.roepnaam, old.titel);
    INSERT INTO eu_handeling_fts(rowid, celex, nummer, roepnaam, titel) VALUES (new.rowid, new.celex, new.nummer, new.roepnaam, new.titel);
END;
"""


# Indexen voor de zoekpaden die op elke pagina langskomen (opzoeken, wetten per stelsel). `create_all` maakt ze
# niet aan op bestaande tabellen, daarom hier; ze zijn klein (de tabel wettekst heeft één rij per wet). ix_wettekst_zoek
# dekt het zoeken op titel en afkorting (wetboek.zoek_wetten) zonder de tabel zelf te lezen.
_INDEXEN = """
CREATE INDEX IF NOT EXISTS ix_wettekst_zoek ON wettekst (stelsel_code, wet, kern, stijl, wet_id, titel);
CREATE INDEX IF NOT EXISTS ix_wettekst_grootte ON wettekst (stelsel_code, grootte);
CREATE INDEX IF NOT EXISTS ix_bron_soort ON bron (soort, stelsel_code);
"""


# Kolommen die later zijn bijgekomen: (tabel, kolom, type). `create_all` voegt
# geen kolommen toe aan bestaande tabellen, dus dat doet `_migreer`.
_NIEUWE_KOLOMMEN = [
    ("correspondentie_artikel", "uitspraak_id", "INTEGER REFERENCES uitspraak(id) ON DELETE SET NULL"),
    ("correspondentie_artikel", "geverifieerd", "BOOLEAN NOT NULL DEFAULT 0"),
    ("stelsel", "familie", "VARCHAR(20)"),
    ("systematiek", "wet", "VARCHAR(60)"),
    ("wettekst", "wet", "VARCHAR(60)"),
    ("wettekst", "eigen", "BOOLEAN NOT NULL DEFAULT 0"),
    ("wettekst", "vrij", "BOOLEAN NOT NULL DEFAULT 1"),
    ("wettekst", "verdragnummer", "VARCHAR(16)"),
    ("wettekst", "taal", "VARCHAR(5)"),
    ("wettekst", "kern", "BOOLEAN NOT NULL DEFAULT 1"),
    ("wettekst", "stijl", "VARCHAR(8)"),
    ("wettekst", "voorbehoud", "TEXT"),
    ("kaart", "status", "VARCHAR(10)"),
    ("kaart", "herkomst", "VARCHAR(300)"),
    ("profiel", "wunderkammer", "BOOLEAN NOT NULL DEFAULT 0"),
    ("profiel", "wk_gezien", "DATETIME"),
    ("profiel", "zelf_aangemeld", "BOOLEAN NOT NULL DEFAULT 0"),
    ("profiel", "rechtstaal", "VARCHAR(5)"),
    ("leerlijst", "zichtbaar", "VARCHAR(10) NOT NULL DEFAULT 'prive'"),
    ("leerlijst", "deelcode", "VARCHAR(16)"),
    ("leerlijst", "gedeeld_op", "DATETIME"),
    ("vraag", "deelcode", "VARCHAR(24)"),
    ("vraag", "gedeeld_op", "DATETIME"),
    ("leerlijst", "overgenomen_van", "INTEGER REFERENCES leerlijst(id) ON DELETE SET NULL"),
    ("wettekst", "hash", "VARCHAR(64)"),
    ("wettekst", "gecontroleerd", "DATETIME"),
    ("wettekst", "aantal", "INTEGER"),
    ("wettekst", "grootte", "INTEGER"),
    ("profiel", "stelsels", "TEXT"),
    ("profiel", "laatste_vak", "VARCHAR(60)"),
    ("profiel", "vak_sinds", "DATETIME"),
    ("kaart", "lid", "VARCHAR(8)"),
    ("profiel", "vakken", "TEXT"),
    ("profiel", "achtergrond", "TEXT"),
    ("profiel", "inhoudstaal", "VARCHAR(5)"),
    ("profiel", "llm_grens_usd", "FLOAT"),
    ("llm_gebruik", "profiel_id", "INTEGER REFERENCES profiel(id) ON DELETE SET NULL"),
    ("onderzoek", "profiel_id", "INTEGER REFERENCES profiel(id) ON DELETE SET NULL"),
    ("stelsel", "soort", "VARCHAR(16)"),
    ("stelsel", "ouder", "VARCHAR(8)"),
    ("stelsel", "iso", "VARCHAR(8)"),
    ("dekking", "reden", "TEXT"),
    ("verwijzing", "behandeling", "VARCHAR(20)"),
    ("markering", "uitspraak_id", "INTEGER REFERENCES uitspraak(id) ON DELETE CASCADE"),
    ("markering", "wet_id", "VARCHAR(120)"),
]


def _mijn_stelsels_sql() -> str:
    """Bestaande profielen houden wat ze zagen: de stelsels die nu actief zijn. Stelsels uit de regio-uitbreidingen
    (`seed/stelsels_<regio>.py`) tellen niet mee, ook als ze al geseed zijn: die kiest ieder zelf op /profiel."""
    from .plugins import modules

    nieuw = sorted({r[0] for m in modules("synoptikon.seed", "stelsels_") for r in getattr(m, "STELSELS", [])})
    behalve = f" AND code NOT IN ({', '.join(repr(c) for c in nieuw)})" if nieuw else ""
    return ("UPDATE profiel SET stelsels = (SELECT group_concat(code, ',') FROM "
            f"(SELECT code FROM stelsel WHERE actief = 1{behalve} ORDER BY volgorde)) "
            "WHERE id = 1 OR actief = 1 OR laatst_ingelogd IS NOT NULL")


def _vakken_profiel_1_sql() -> str:
    """Tot 22-11-2026 had iedereen de vakken van profiel 1 (Pieter); die houdt alleen hij."""
    from .services.vakken import START

    return f"UPDATE profiel SET vakken = '{','.join(START)}' WHERE id = 1"


# Eenmalig na het toevoegen van een kolom (tekst, of een functie die de tekst geeft).
_NA_KOLOM = {
    ("profiel", "wunderkammer"): "UPDATE profiel SET wunderkammer = 1 WHERE id IN (SELECT profiel_id FROM leerlijst WHERE naar_wk = 1)",
    ("leerlijst", "deelcode"): "CREATE UNIQUE INDEX IF NOT EXISTS ix_leerlijst_deelcode ON leerlijst(deelcode)",
    ("vraag", "deelcode"): "CREATE UNIQUE INDEX IF NOT EXISTS ix_vraag_deelcode ON vraag(deelcode)",
    ("profiel", "stelsels"): _mijn_stelsels_sql,
    ("llm_gebruik", "profiel_id"): "CREATE INDEX IF NOT EXISTS ix_llm_gebruik_profiel_id ON llm_gebruik(profiel_id)",
    ("markering", "uitspraak_id"): "CREATE INDEX IF NOT EXISTS ix_markering_uitspraak_id ON markering(uitspraak_id)",
    ("markering", "wet_id"): "CREATE INDEX IF NOT EXISTS ix_markering_wet_id ON markering(wet_id)",
    ("profiel", "vakken"): _vakken_profiel_1_sql,
    # Wat tot 22-11-2026 vast in de prompts stond, was over profiel 1.
    ("profiel", "achtergrond"): "UPDATE profiel SET achtergrond = 'Rechtenstudent aan de Humboldt-Universität zu Berlin "
                                "(LL.M. Europäisches Recht und Rechtsvergleich) met een Nederlandse juridische achtergrond. "
                                "Bereidt zich voor op de Klausur Zivilrecht Ia (BGB Allgemeiner Teil en Allgemeines "
                                "Schuldrecht).' WHERE id = 1 AND achtergrond IS NULL",
}


def _migreer(conn) -> None:
    for tabel, kolom, soort in _NIEUWE_KOLOMMEN:
        bestaand = {r[1] for r in conn.execute(text(f"PRAGMA table_info({tabel})"))}
        if bestaand and kolom not in bestaand:
            conn.execute(text(f"ALTER TABLE {tabel} ADD COLUMN {kolom} {soort}"))
            if (tabel, kolom) in _NA_KOLOM:
                sql = _NA_KOLOM[(tabel, kolom)]
                conn.execute(text(sql() if callable(sql) else sql))


def _vindplaats_typen(conn) -> None:
    """Een bron met een vindplaats maar zonder soort krijgt het soort dat uit de vindplaats volgt (idempotent)."""
    from .services.vindplaats import soort

    for bid, vp in conn.execute(text("SELECT id, vindplaats FROM bron WHERE (vindplaats_type IS NULL OR vindplaats_type = '') "
                                     "AND vindplaats IS NOT NULL AND vindplaats != ''")).all():
        if s := soort(vp):
            conn.execute(text("UPDATE bron SET vindplaats_type = :s WHERE id = :i"), {"s": s, "i": bid})


def _stelsel_wereld(conn) -> None:
    """Vult lege wereldvelden (soort, ouder, iso) van bestaande stelsels uit de inventaris (idempotent).

    Alleen lege velden; wat al gevuld is blijft staan. Voegt geen rijen toe en raakt geen andere kolommen aan.
    """
    from .importers import bronnen_wereld

    inventaris = bronnen_wereld.per_code()
    for code, soort, ouder, iso in conn.execute(text("SELECT code, soort, ouder, iso FROM stelsel")).all():
        inv = inventaris.get(code)
        if inv is None:
            continue
        nieuw: dict[str, str] = {}
        if not soort:
            nieuw["soort"] = inv.soort
        if not ouder and inv.ouder:
            nieuw["ouder"] = inv.ouder
        if not iso and inv.iso:
            nieuw["iso"] = inv.iso
        if nieuw:
            sets = ", ".join(f"{k} = :{k}" for k in nieuw)
            conn.execute(text(f"UPDATE stelsel SET {sets} WHERE code = :code"), {**nieuw, "code": code})


def _stelselrijen() -> None:
    """Nieuwe stelsels uit de seed krijgen een rij; bestaande alleen de toelichting uit de seed."""
    from .seed import ontbrekende_stelsels

    with session() as s:
        ontbrekende_stelsels(s)


def init_db() -> None:
    """Maakt tabellen, FTS-tabellen en triggers aan, voegt nieuwe kolommen toe en zorgt voor de profielplekken (idempotent)."""
    eng = engine()
    Base.metadata.create_all(eng)
    with eng.begin() as conn:
        _migreer(conn)
        _vindplaats_typen(conn)
        for stmt in _splits_ddl(_FTS_DDL + _INDEXEN):
            conn.execute(text(stmt))
    _stelselrijen()
    with eng.begin() as conn:
        _stelsel_wereld(conn)  # na de nieuwe rijen, zodat die ook soort, ouder en iso krijgen
    _profielen()
    _voorbeeldcasussen()
    _leading_cases()
    _nagekeken()


def lege_plek(i: int):
    """Plek `i` (1–AANTAL_PROFIELEN) zoals bij de eerste start: profiel 1 is de beheerder en staat aan, de andere wachten
    op een naam en wachtwoord. Ook na het verwijderen van een profiel op zo'n plek (routes/profielen.py)."""
    from .models import Profiel

    eerste = i == 1
    return Profiel(
        id=i,
        gebruikersnaam="beheerder" if eerste else f"profiel{i}",
        naam="Beheerder" if eerste else f"Profiel {i}",
        rol="beheerder" if eerste else "lezer",
        taal=settings.ui_lang if eerste else "nl",
        actief=eerste,
        sessie_versie=nieuwe_sessie_versie(),
    )


def nieuwe_sessie_versie() -> int:
    """Willekeurig, niet 0: een cookie van een verwijderd profiel geldt dan niet voor wie daarna dezelfde id krijgt."""
    import secrets

    return 1 + secrets.randbelow(2**30)


def _profielen() -> None:
    """De vaste plekken 1–5; wie zich aanmeldt (/aanmelden) krijgt een profiel daarna."""
    from .models import AANTAL_PROFIELEN, Profiel

    with session() as s:
        for i in range(1, AANTAL_PROFIELEN + 1):
            if s.get(Profiel, i) is None:
                s.add(lege_plek(i))


def _voorbeeldcasussen() -> None:
    """De voorbeeldcasussen van de Klausurtrainer (seed/casussen.py), als ze er nog niet staan. Wat er staat blijft."""
    from .seed.casussen import laad

    with session() as s:
        laad(s)


def _leading_cases() -> None:
    """Nieuwe leading cases (EN en US) met hun plaats in de thema's en de systematiek."""
    from .services.leading_cases import bij_start

    with session() as s:
        bij_start(s)


def _nagekeken() -> None:
    """Zet het vinkje bij de leden van de correspondentietabel die zijn nagekeken (seed/nagekeken.py)."""
    from .seed import markeer_nagekeken

    with session() as s:
        markeer_nagekeken(s)


def _splits_ddl(ddl: str) -> list[str]:
    """Splitst de DDL in statements; puntkomma's binnen BEGIN…END horen bij de trigger."""
    statements, huidig, in_trigger = [], [], False
    for regel in ddl.splitlines():
        s = regel.strip()
        if not s:
            continue
        huidig.append(regel)
        if s.upper().startswith("CREATE TRIGGER"):
            in_trigger = True
        if in_trigger:
            if s.upper() == "END;":
                statements.append("\n".join(huidig).rstrip(";"))
                huidig, in_trigger = [], False
        elif s.endswith(";"):
            statements.append("\n".join(huidig).rstrip(";"))
            huidig = []
    return statements


def rebuild_fts() -> None:
    """Herindexeert alle FTS-tabellen vanuit de inhoudstabellen."""
    with engine().begin() as conn:
        for tabel in ("vraag_fts", "bron_fts", "begrip_fts", "antwoord_fts", "wettekst_artikel_fts", "eu_handeling_fts", "eu_titel_fts"):
            conn.execute(text(f"INSERT INTO {tabel}({tabel}) VALUES('rebuild')"))

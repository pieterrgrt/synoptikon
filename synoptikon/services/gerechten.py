"""Gerechten per stelsel, met hun plaats in de hiërarchie (`Gerecht.niveau`, 1 = hoogste; `boven` = wie erover
oordeelt). In common law volgt daaruit welke uitspraak bindt (stare decisis); elders welke rechter het laatste woord
heeft. `zorg(db)` zet ontbrekende gerechten erbij (idempotent) en laat bestaande staan."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Gerecht, Stelsel

# (code, stelsel, kort, naam, niveau, boven)
GERECHTEN: list[tuple[str, str, str, str, int, str | None]] = [
    ("NL-HR", "NL", "HR", "Hoge Raad der Nederlanden", 1, None),
    ("NL-PHR", "NL", "PHR", "Parket bij de Hoge Raad", 1, None),
    ("NL-RVS", "NL", "ABRvS", "Afdeling bestuursrechtspraak van de Raad van State", 1, None),
    ("NL-CRVB", "NL", "CRvB", "Centrale Raad van Beroep", 1, None),
    ("NL-CBB", "NL", "CBb", "College van Beroep voor het bedrijfsleven", 1, None),
    ("NL-HOF", "NL", "Hof", "Gerechtshof", 2, "NL-HR"),
    ("NL-RB", "NL", "Rb.", "Rechtbank", 3, "NL-HOF"),
    ("EU-HVJ", "EU", "HvJ", "Hof van Justitie van de Europese Unie", 1, None),
    ("EU-GER", "EU", "Gerecht", "Gerecht van de Europese Unie", 2, "EU-HVJ"),
    ("RVE-EHRM", "RVE", "EHRM", "Europees Hof voor de Rechten van de Mens", 1, None),
    ("DE-BVERFG", "DE", "BVerfG", "Bundesverfassungsgericht", 1, None),
    ("DE-BGH", "DE", "BGH", "Bundesgerichtshof", 1, None),
    ("DE-BAG", "DE", "BAG", "Bundesarbeitsgericht", 1, None),
    ("DE-BFH", "DE", "BFH", "Bundesfinanzhof", 1, None),
    ("DE-BVERWG", "DE", "BVerwG", "Bundesverwaltungsgericht", 1, None),
    ("DE-OLG", "DE", "OLG", "Oberlandesgericht", 2, "DE-BGH"),
    ("DE-LG", "DE", "LG", "Landgericht", 3, "DE-OLG"),
    ("FR-CC", "FR", "Cons. const.", "Conseil constitutionnel", 1, None),
    ("FR-CASS", "FR", "Cass.", "Cour de cassation", 1, None),
    ("FR-CE", "FR", "CE", "Conseil d'État", 1, None),
    ("FR-CA", "FR", "CA", "Cour d'appel", 2, "FR-CASS"),
    ("EN-UKSC", "EN", "UKSC", "Supreme Court of the United Kingdom", 1, None),
    ("EN-UKPC", "EN", "UKPC", "Judicial Committee of the Privy Council", 1, None),
    ("EN-EWCA", "EN", "EWCA", "Court of Appeal of England and Wales", 2, "EN-UKSC"),
    ("EN-EWHC", "EN", "EWHC", "High Court of England and Wales", 3, "EN-EWCA"),
    ("US-SCOTUS", "US", "U.S.", "Supreme Court of the United States", 1, None),
    ("US-CA", "US", "F.", "United States Courts of Appeals", 2, "US-SCOTUS"),
    ("US-DC", "US", "F. Supp.", "United States District Courts", 3, "US-CA"),
    ("IN-INSC", "IN", "INSC", "Supreme Court of India", 1, None),
    ("NZ-NZSC", "NZ", "NZSC", "Supreme Court of New Zealand", 1, None),
    ("ZA-ZACC", "ZA", "ZACC", "Constitutional Court of South Africa", 1, None),
    ("UN-IGH", "UN", "IGH", "Internationaal Gerechtshof", 1, None),
]


def zorg(db: Session) -> int:
    """Ontbrekende gerechten toevoegen voor stelsels die bestaan; geeft het aantal nieuwe."""
    stelsels = set(db.scalars(select(Stelsel.code)))
    bestaand = set(db.scalars(select(Gerecht.code)))
    nieuw = 0
    for code, st, kort, naam, niveau, boven in GERECHTEN:
        if code in bestaand or st not in stelsels:
            continue
        db.add(Gerecht(code=code, stelsel_code=st, kort=kort, naam=naam, niveau=niveau, boven=boven))
        bestaand.add(code)
        nieuw += 1
    if nieuw:
        db.flush()
    return nieuw


# ECLI-gerechtcode (tweede deel na het land) → Gerecht.code
_ECLI_NL = {"HR": "NL-HR", "PHR": "NL-PHR", "RVS": "NL-RVS", "CRVB": "NL-CRVB", "CBB": "NL-CBB"}


def uit_ecli(ecli: str) -> str | None:
    """ECLI:NL:HR:2026:2109 → NL-HR; ECLI:NL:GHSHE:… → NL-HOF; ECLI:NL:RBAMS:… → NL-RB; ECLI:EU:C:… → EU-HVJ;
    ECLI:CE:ECHR:… → RVE-EHRM."""
    delen = ecli.upper().split(":")
    if len(delen) < 5 or delen[0] != "ECLI":
        return None
    land, g = delen[1], delen[2]
    if land == "NL":
        if g in _ECLI_NL:
            return _ECLI_NL[g]
        if g.startswith("GH"):
            return "NL-HOF"
        if g.startswith("RB"):
            return "NL-RB"
        return None
    if land == "EU":
        return {"C": "EU-HVJ", "T": "EU-GER"}.get(g)
    if land == "CE":
        return "RVE-EHRM" if g == "ECHR" else None
    if land == "DE":
        return {"BVERFG": "DE-BVERFG", "BGH": "DE-BGH", "BAG": "DE-BAG", "BFH": "DE-BFH", "BVERWG": "DE-BVERWG"}.get(g)
    if land == "FR":
        return {"CCASS": "FR-CASS", "CE": "FR-CE", "CC": "FR-CC"}.get(g)
    return None

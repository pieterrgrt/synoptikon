"""Gerechten per stelsel, met hun plaats in de hiërarchie (`Gerecht.niveau`, 1 = hoogste; `boven` = wie erover
oordeelt). In common law volgt daaruit welke uitspraak bindt (stare decisis); elders welke rechter het laatste woord
heeft. `zorg(db)` zet ontbrekende gerechten erbij (idempotent) en laat bestaande staan."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert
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
    ("EN-UKHL", "EN", "UKHL", "House of Lords (historisch, tot 2009)", 1, None),
    ("EN-EWCA", "EN", "EWCA", "Court of Appeal of England and Wales", 2, "EN-UKSC"),
    ("EN-EWHC", "EN", "EWHC", "High Court of England and Wales", 3, "EN-EWCA"),
    ("EN-UKUT", "EN", "UKUT", "Upper Tribunal", 3, "EN-EWCA"),
    ("EN-CC", "EN", "CC", "County Court", 4, "EN-EWHC"),
    ("EN-CROWN", "EN", "Crown Ct", "Crown Court", 4, "EN-EWHC"),
    # Historische Engelse gerechten (vóór de Judicature Acts), voor de leading cases.
    ("EN-EXCHCH", "EN", "Exch Ch", "Court of Exchequer Chamber (historisch)", 2, "EN-UKHL"),
    ("EN-CHAPP", "EN", "CA in Ch", "Court of Appeal in Chancery (historisch)", 2, "EN-UKHL"),
    ("EN-EXCH", "EN", "Exch", "Court of Exchequer (historisch)", 3, "EN-EXCHCH"),
    ("EN-KBC", "EN", "KB (QB)", "Court of King's (Queen's) Bench (historisch)", 3, "EN-EXCHCH"),
    ("EN-CP", "EN", "CP", "Court of Common Pleas (historisch)", 3, "EN-EXCHCH"),
    ("EN-CH", "EN", "Ch", "Court of Chancery (historisch)", 3, "EN-CHAPP"),
    ("EN-PD", "EN", "P&D", "Court for Divorce and Matrimonial Causes; Court of Probate (historisch)", 3, "EN-UKHL"),
    ("CA-SCC", "CA", "SCC", "Supreme Court of Canada", 1, None),
    ("CA-ONCA", "CA", "ONCA", "Court of Appeal for Ontario", 2, "CA-SCC"),
    ("CA-QCCA", "CA", "QCCA", "Court of Appeal of Quebec", 2, "CA-SCC"),
    ("CA-BCCA", "CA", "BCCA", "Court of Appeal for British Columbia", 2, "CA-SCC"),
    ("CA-ABCA", "CA", "ABCA", "Court of Appeal of Alberta", 2, "CA-SCC"),
    ("CA-MBCA", "CA", "MBCA", "Court of Appeal of Manitoba", 2, "CA-SCC"),
    ("CA-SKCA", "CA", "SKCA", "Court of Appeal for Saskatchewan", 2, "CA-SCC"),
    ("CA-NSCA", "CA", "NSCA", "Nova Scotia Court of Appeal", 2, "CA-SCC"),
    ("CA-NBCA", "CA", "NBCA", "Court of Appeal of New Brunswick", 2, "CA-SCC"),
    ("CA-PECA", "CA", "PECA", "Prince Edward Island Court of Appeal", 2, "CA-SCC"),
    ("CA-NLCA", "CA", "NLCA", "Court of Appeal of Newfoundland and Labrador", 2, "CA-SCC"),
    ("CA-FCA", "CA", "FCA", "Federal Court of Appeal", 2, "CA-SCC"),
    ("CA-FC", "CA", "FC", "Federal Court", 3, "CA-FCA"),
    ("AU-HCA", "AU", "HCA", "High Court of Australia", 1, None),
    ("AU-FCAFC", "AU", "FCAFC", "Full Court of the Federal Court of Australia", 2, "AU-HCA"),
    ("AU-FCA", "AU", "FCA", "Federal Court of Australia", 3, "AU-FCAFC"),
    ("AU-NSWCA", "AU", "NSWCA", "New South Wales Court of Appeal", 2, "AU-HCA"),
    ("AU-NSWSC", "AU", "NSWSC", "Supreme Court of New South Wales", 3, "AU-NSWCA"),
    ("AU-VICCA", "AU", "VICCA", "Victorian Court of Appeal", 2, "AU-HCA"),
    ("AU-VICSC", "AU", "VICSC", "Supreme Court of Victoria", 3, "AU-VICCA"),
    ("AU-QLDCA", "AU", "QLDCA", "Queensland Court of Appeal", 2, "AU-HCA"),
    ("AU-QLDSC", "AU", "QLDSC", "Supreme Court of Queensland", 3, "AU-QLDCA"),
    ("AU-SACA", "AU", "SASCA", "Court of Appeal of South Australia", 2, "AU-HCA"),
    ("AU-SASC", "AU", "SASC", "Supreme Court of South Australia", 3, "AU-SACA"),
    ("AU-WACA", "AU", "WACA", "Court of Appeal of Western Australia", 2, "AU-HCA"),
    ("AU-WASC", "AU", "WASC", "Supreme Court of Western Australia", 3, "AU-WACA"),
    ("AU-TASCA", "AU", "TASCA", "Tasmanian Court of Appeal", 2, "AU-HCA"),
    ("AU-TASSC", "AU", "TASSC", "Supreme Court of Tasmania", 3, "AU-TASCA"),
    ("AU-NTCA", "AU", "NTCA", "Court of Appeal of the Northern Territory", 2, "AU-HCA"),
    ("AU-NTSC", "AU", "NTSC", "Supreme Court of the Northern Territory", 3, "AU-NTCA"),
    ("NZ-SC", "NZ", "NZSC", "Supreme Court of New Zealand", 1, None),
    ("NZ-CA", "NZ", "NZCA", "Court of Appeal of New Zealand", 2, "NZ-SC"),
    ("NZ-HC", "NZ", "NZHC", "High Court of New Zealand", 3, "NZ-CA"),
    ("IE-SC", "IE", "IESC", "Supreme Court of Ireland", 1, None),
    ("IE-CA", "IE", "IECA", "Court of Appeal of Ireland", 2, "IE-SC"),
    ("IE-HC", "IE", "IEHC", "High Court of Ireland", 3, "IE-CA"),
    ("HK-CFA", "HK", "HKCFA", "Court of Final Appeal of Hong Kong", 1, None),
    ("HK-CA", "HK", "HKCA", "Court of Appeal of Hong Kong", 2, "HK-CFA"),
    ("HK-CFI", "HK", "HKCFI", "Court of First Instance of the High Court of Hong Kong", 3, "HK-CA"),
    ("ZA-ZACC", "ZA", "ZACC", "Constitutional Court of South Africa", 1, None),
    ("ZA-ZASCA", "ZA", "ZASCA", "Supreme Court of Appeal of South Africa", 2, "ZA-ZACC"),
    ("ZA-HC", "ZA", "HC", "High Court of South Africa", 3, "ZA-ZASCA"),
    ("US-SCOTUS", "US", "U.S.", "Supreme Court of the United States", 1, None),
    ("US-CA", "US", "F.", "United States Courts of Appeals", 2, "US-SCOTUS"),
    ("US-CA1", "US", "1st Cir.", "United States Court of Appeals for the First Circuit", 2, "US-SCOTUS"),
    ("US-CA2", "US", "2d Cir.", "United States Court of Appeals for the Second Circuit", 2, "US-SCOTUS"),
    ("US-CA3", "US", "3d Cir.", "United States Court of Appeals for the Third Circuit", 2, "US-SCOTUS"),
    ("US-CA4", "US", "4th Cir.", "United States Court of Appeals for the Fourth Circuit", 2, "US-SCOTUS"),
    ("US-CA5", "US", "5th Cir.", "United States Court of Appeals for the Fifth Circuit", 2, "US-SCOTUS"),
    ("US-CA6", "US", "6th Cir.", "United States Court of Appeals for the Sixth Circuit", 2, "US-SCOTUS"),
    ("US-CA7", "US", "7th Cir.", "United States Court of Appeals for the Seventh Circuit", 2, "US-SCOTUS"),
    ("US-CA8", "US", "8th Cir.", "United States Court of Appeals for the Eighth Circuit", 2, "US-SCOTUS"),
    ("US-CA9", "US", "9th Cir.", "United States Court of Appeals for the Ninth Circuit", 2, "US-SCOTUS"),
    ("US-CA10", "US", "10th Cir.", "United States Court of Appeals for the Tenth Circuit", 2, "US-SCOTUS"),
    ("US-CA11", "US", "11th Cir.", "United States Court of Appeals for the Eleventh Circuit", 2, "US-SCOTUS"),
    ("US-CADC", "US", "D.C. Cir.", "United States Court of Appeals for the District of Columbia Circuit", 2, "US-SCOTUS"),
    ("US-CAFC", "US", "Fed. Cir.", "United States Court of Appeals for the Federal Circuit", 2, "US-SCOTUS"),
    ("US-DC", "US", "F. Supp.", "United States District Courts", 3, "US-CA"),
    # Staten: het privaatrecht is van hen, dus daar heeft hun hoogste rechter het laatste woord; SCOTUS alleen over federaal recht.
    ("US-ST-CA", "US", "Cal.", "Supreme Court of California", 2, "US-SCOTUS"),
    ("US-ST-MA", "US", "Mass.", "Supreme Judicial Court of Massachusetts", 2, "US-SCOTUS"),
    ("US-ST-MI", "US", "Mich.", "Supreme Court of Michigan", 2, "US-SCOTUS"),
    ("US-ST-NH", "US", "N.H.", "Supreme Court of New Hampshire", 2, "US-SCOTUS"),
    ("US-ST-NHSUP", "US", "N.H. Super. Ct.", "Superior Court of New Hampshire (historisch)", 2, "US-SCOTUS"),
    ("US-ST-NJ", "US", "N.J.", "Supreme Court of New Jersey", 2, "US-SCOTUS"),
    ("US-ST-NY", "US", "N.Y.", "New York Court of Appeals", 2, "US-SCOTUS"),
    ("US-ST-NYSUP", "US", "N.Y. Sup. Ct.", "New York Supreme Court of Judicature (historisch, tot 1847)", 2, "US-SCOTUS"),
    ("US-ST-AR", "US", "Ark.", "Supreme Court of Arkansas", 2, "US-SCOTUS"),
    ("US-ST-CT", "US", "Conn.", "Supreme Court of Connecticut", 2, "US-SCOTUS"),
    ("US-ST-ID", "US", "Idaho", "Supreme Court of Idaho", 2, "US-SCOTUS"),
    ("US-ST-MD", "US", "Md.", "Court of Appeals of Maryland (sinds 2022 Supreme Court of Maryland)", 2, "US-SCOTUS"),
    ("US-ST-MN", "US", "Minn.", "Supreme Court of Minnesota", 2, "US-SCOTUS"),
    ("US-ST-OH", "US", "Ohio St.", "Supreme Court of Ohio", 2, "US-SCOTUS"),
    ("US-ST-WA", "US", "Wash.", "Supreme Court of Washington", 2, "US-SCOTUS"),
    ("US-ST-WI", "US", "Wis.", "Supreme Court of Wisconsin", 2, "US-SCOTUS"),
    ("US-ST-VA", "US", "Va.", "Supreme Court of Virginia", 2, "US-SCOTUS"),
    ("US-ST-RI", "US", "R.I.", "Supreme Court of Rhode Island", 2, "US-SCOTUS"),
    ("IN-INSC", "IN", "INSC", "Supreme Court of India", 1, None),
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
        # Webapp en nachttaak kunnen tegelijk starten: wie tweede is, slaat de rij over.
        db.execute(insert(Gerecht).values(
            code=code, stelsel_code=st, kort=kort, naam=naam, niveau=niveau, boven=boven).on_conflict_do_nothing())
        bestaand.add(code)
        nieuw += 1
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

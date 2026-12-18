"""Register voor de verdragen van de Haagse Conferentie voor Internationaal Privaatrecht (HCCH).

Bron: hcch.net, de Engelse tekst per verdrag op `full-text/?cid=<cid>` (zie `importers/hcch.py`). De eerste zestien
zijn de kernverdragen en protocollen; daarna de overige verdragen sinds 1951 (de oude verdragen van vóór 1951
vallen buiten de dekking). De titels in het register mogen kort zijn: de importer zet de volle titel uit de kop van
de pagina. De partijen komen uit de status-tabellen (`synoptikon partijen --bron hcch`).
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    # de kernverdragen en protocollen: korte citeerafkorting "HCCH <jaar> <korte naam>"
    *[Wet("HCCH", afk, "hcch", cid, titel) for afk, cid, titel in [
        ("HCCH 1961 Form of Wills", "40", "1961 Form of Wills"),
        ("HCCH 1961 Apostille", "41", "1961 Apostille"),
        ("HCCH 1965 Service", "17", "1965 Service"),
        ("HCCH 1970 Divorce", "80", "1970 Divorce"),
        ("HCCH 1970 Evidence", "82", "1970 Evidence"),
        ("HCCH 1980 Child Abduction", "24", "1980 Child Abduction"),
        ("HCCH 1980 Access to Justice", "91", "1980 Access to Justice"),
        ("HCCH 1985 Trusts", "59", "1985 Trusts"),
        ("HCCH 1993 Adoption", "69", "1993 Adoption"),
        ("HCCH 1996 Child Protection", "70", "1996 Child Protection"),
        ("HCCH 2000 Protection of Adults", "71", "2000 Protection of Adults"),
        ("HCCH 2006 Securities", "72", "2006 Securities"),
        ("HCCH 2005 Choice of Court", "98", "2005 Choice of Court"),
        ("HCCH 2007 Child Support", "131", "2007 Child Support"),
        ("HCCH 2007 Maintenance Obligations Protocol", "133", "2007 Maintenance Obligations Protocol"),
        ("HCCH 2019 Judgments", "137", "2019 Judgments"),
    ]],
    # de overige verdragen en protocollen sinds 1951
    *[Wet("HCCH", f"HCCH cid {cid}", "hcch", cid, titel) for cid, titel in [
        ("31", "1955 Law Applicable to International Sales of Goods"),
        ("32", "1958 Transfer of Title in International Sales of Goods"),
        ("33", "1954 Civil Procedure"),
        ("34", "1958 Jurisdiction of the Selected Forum"),
        ("35", "1955 Conflict between Nationality and Domicile"),
        ("36", "1956 Legal Personality of Foreign Companies"),
        ("37", "1956 Maintenance Obligations towards Children"),
        ("38", "1958 Recognition and Enforcement in Maintenance Obligations towards Children"),
        ("39", "1961 Protection of Infants"),
        ("61", "1986 Law Applicable to Contracts for the International Sale of Goods"),
        ("62", "1989 Law Applicable to Succession to Estates of Deceased Persons"),
        ("75", "1965 Adoption"),
        ("77", "1965 Choice of Court"),
        ("78", "1971 Recognition and Enforcement of Foreign Judgments"),
        ("79", "1971 Supplementary Protocol on Foreign Judgments"),
        ("81", "1971 Law Applicable to Traffic Accidents"),
        ("83", "1973 International Administration of Estates of Deceased Persons"),
        ("84", "1973 Law Applicable to Products Liability"),
        ("85", "1973 Recognition and Enforcement of Decisions Relating to Maintenance Obligations"),
        ("86", "1973 Law Applicable to Maintenance Obligations"),
        ("87", "1978 Law Applicable to Matrimonial Property Regimes"),
        ("88", "1978 Celebration and Recognition of the Validity of Marriages"),
        ("89", "1978 Law Applicable to Agency"),
    ]],
]

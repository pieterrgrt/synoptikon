"""Amerikaanse staten met een eigen stelsel (#214): Delaware, Florida en Pennsylvania. Bronnen: zie `importers/register_us_staten.py`."""

# code, naam, taal, toelichting, actief, rechtsfamilie (zelfde vorm als seed/stelsels.py)
STELSELS = [
    ("US-DE", "Delaware", "en", "Statelijk common law; Delaware Code (Title 6 Commerce and Trade met de UCC, Title 8 Corporations): het vennootschapsrecht van de meeste Amerikaanse beursvennootschappen", True, "common_law"),
    ("US-FL", "Florida", "en", "Statelijk common law; Florida Statutes (UCC in chapters 671–680, ondernemingsrecht in chapters 605 en 607, consumentenbescherming in chapter 501)", True, "common_law"),
    ("US-PA", "Pennsylvania", "en", "Statelijk common law; Pennsylvania Consolidated Statutes (Title 13 Commercial Code met de UCC, Title 15 Corporations and Unincorporated Associations, Title 42 Judiciary and Judicial Procedure met de verjaringstermijnen)", True, "common_law"),
]

SYSTEMATIEK = {}

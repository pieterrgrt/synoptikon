"""Amerikaanse staten met een eigen stelsel (#214): Delaware, Florida, Pennsylvania, Louisiana en Californië (Louisiana
en Californië: #184), Texas, South Carolina, Indiana, Connecticut, Colorado, Minnesota, South Dakota, Vermont, Utah, North Dakota, Iowa, Wyoming, Virginia, West Virginia, Missouri, Maryland, Washington, Hawaii, Kansas, Kentucky, Montana en het District of Columbia (#280). Bronnen: zie
`importers/register_us_staten.py` en `importers/register_amerika.py`."""

# code, naam, taal, toelichting, actief, rechtsfamilie (zelfde vorm als seed/stelsels.py)
STELSELS = [
    ("US-DE", "Delaware", "en", "Statelijk common law; Delaware Code (Title 6 Commerce and Trade met de UCC, Title 8 Corporations): het vennootschapsrecht van de meeste Amerikaanse beursvennootschappen", True, "common_law"),
    ("US-FL", "Florida", "en", "Statelijk common law; Florida Statutes (UCC in chapters 671–680, ondernemingsrecht in chapters 605 en 607, consumentenbescherming in chapter 501)", True, "common_law"),
    ("US-PA", "Pennsylvania", "en", "Statelijk common law; Pennsylvania Consolidated Statutes (Title 13 Commercial Code met de UCC, Title 15 Corporations and Unincorporated Associations, Title 42 Judiciary and Judicial Procedure met de verjaringstermijnen)", True, "common_law"),
    ("US-TX", "Texas", "en", "Statelijk common law; Texas Statutes: UCC en Deceptive Trade Practices (Business & Commerce Code), vennootschappen (Business Organizations Code) en verjaring", True, "common_law"),
    ("US-SC", "South Carolina", "en", "Statelijk common law; Code of Laws: UCC (Title 36), oneerlijke handelspraktijken, limited liability companies en verjaring", True, "common_law"),
    ("US-IN", "Indiana", "en", "Statelijk common law; Indiana Code: UCC (Title 26), vennootschappen, consumentenkoop en verjaring", True, "common_law"),
    ("US-CT", "Connecticut", "en", "Statelijk common law; General Statutes met het laatste supplement: UCC (Title 42a), consumentenrecht, vennootschappen en verjaring", True, "common_law"),
    ("US-CO", "Colorado", "en", "Statelijk common law; Colorado Revised Statutes: UCC (Title 4), consumentenbescherming, limited liability companies en verjaring", True, "common_law"),
    ("US-MN", "Minnesota", "en", "Statelijk common law; Minnesota Statutes: UCC (chapter 336), consumentenrecht, vennootschappen, vormvereisten en verjaring", True, "common_law"),
    ("US-SD", "South Dakota", "en", "Statelijk common law, met een deels gecodificeerd contractenrecht; Codified Laws: contracten (Title 53), UCC (Title 57A), onrechtmatige daad, vennootschappen en verjaring", True, "common_law"),
    ("US-VT", "Vermont", "en", "Statelijk common law; Vermont Statutes: UCC (Title 9A), consumentenbescherming, limited liability companies en verjaring", True, "common_law"),
    ("US-UT", "Utah", "en", "Statelijk common law; Utah Code: UCC (Title 70A), consumentenkoop, vennootschappen en verjaring", True, "common_law"),
    ("US-ND", "North Dakota", "en", "Statelijk common law, met een deels gecodificeerd contractenrecht; Century Code: contracten (Title 9), UCC (Title 41), schadevergoeding, vennootschappen en verjaring", True, "common_law"),
    ("US-IA", "Iowa", "en", "Statelijk common law; Iowa Code: UCC (ch. 554), consumentenkrediet en misleiding, vennootschappen en verjaring", True, "common_law"),
    ("US-WY", "Wyoming", "en", "Statelijk common law; Wyoming Statutes: UCC (Title 34.1), consumentenbescherming, vennootschappen en verjaring", True, "common_law"),
    ("US-MO", "Missouri", "en", "Statelijk common law; Revised Statutes of Missouri: UCC (ch. 400), handelspraktijken, vormvereisten, vennootschappen en verjaring", True, "common_law"),
    ("US-DC", "District of Columbia", "en", "Common law van het District; D.C. Code: UCC (Title 28), vormvereisten, consumentenbescherming, vennootschappen en verjaring", True, "common_law"),
    ("US-VA", "Virginia", "en", "Statelijk common law; Code of Virginia: UCC (Titles 8.1A, 8.2 en 8.9A), vormvereisten, consumentenbescherming, vennootschappen en verjaring", True, "common_law"),
    ("US-WV", "West Virginia", "en", "Statelijk common law; West Virginia Code: UCC (chapter 46), consumentenbescherming, vennootschappen en verjaring", True, "common_law"),
    ("US-MD", "Maryland", "en", "Statelijk common law; Maryland Code: UCC (Commercial Law, titles 1, 2 en 9), consumentenbescherming, vennootschappen en verjaring", True, "common_law"),
    ("US-WA", "Washington", "en", "Statelijk common law; Revised Code of Washington: UCC (Title 62A), vormvereisten, consumentenbescherming, vennootschappen en verjaring", True, "common_law"),
    ("US-HI", "Hawaii", "en", "Statelijk common law; Hawaii Revised Statutes: UCC (chapter 490), vormvereisten, consumentenbescherming, vennootschappen en verjaring", True, "common_law"),
    ("US-KS", "Kansas", "en", "Statelijk common law; Kansas Statutes Annotated: UCC (chapter 84), vormvereisten, consumentenbescherming, vennootschappen en verjaring", True, "common_law"),
    ("US-KY", "Kentucky", "en", "Statelijk common law; Kentucky Revised Statutes: UCC (chapter 355), vormvereisten, consumentenbescherming, vennootschappen en verjaring", True, "common_law"),
    ("US-ME", "Maine", "en", "Statelijk common law; Maine Revised Statutes: UCC (Title 11), vormvereisten, oneerlijke handelspraktijken, LLC en verjaring", True, "common_law"),
    ("US-MT", "Montana", "en", "Statelijk common law, met een deels gecodificeerd contractenrecht; Montana Code Annotated: contracten (Title 28), UCC en consumentenbescherming (Title 30), vennootschappen en verjaring", True, "common_law"),
    ("US-LA", "Louisiana", "en", "Louisiana Civil Code: civil law uit de Franse en Spaanse codificaties, met common-law-invloed; gemengd stelsel binnen de Verenigde Staten", True, "gemengd"),
    ("US-CA", "Californië", "en", "California Civil Code (1872, Field Code), Commercial Code en Code of Civil Procedure uit de publieke PUBINFO-bulkdownload", True, "common_law"),
]

SOORT = {"US-LA": "deelstaat", "US-CA": "deelstaat"}

SYSTEMATIEK = {}

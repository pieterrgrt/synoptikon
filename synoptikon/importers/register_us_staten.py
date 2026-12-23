"""Register van wetten van Amerikaanse staten (#214). Bronnen en waarom:

* US-DE: Delaware Code (delcode.delaware.gov), officiële tekst van de General Assembly; geen robots.txt (21-12-2026).
  De UCC staat als Title 6, Articles 1–9 (chapters 1, 2, 2A, 3, 4, 4A, 5, 6, 7, 8, 9); hier de kern.
* US-FL: Florida Statutes (flsenate.gov/Laws), `/Laws/` toegestaan door robots.txt, Crawl-delay 10. De UCC staat als
  chapters 671–680.
* US-PA: Pennsylvania Consolidated Statutes (palegis.us), officiële tekst van de General Assembly; robots.txt staat
  /statutes/ toe (Crawl-delay 5). Per titel één HTML-bestand: Title 13 (Commercial Code, met de UCC), Title 15 (Corporations
  and Unincorporated Associations) en Title 42 (Judiciary and Judicial Procedure, met de verjaringstermijnen in ch. 55).
* US-OR, US-IL, US-OH en US-MA: geen bron (zie `importers/bronnen_wereld.py` voor de reden per staat).
* US-NY: nysenate.gov zit achter een Cloudflare-controle (403) en de open legislation API vraagt een sleutel: geen bron.
* US-WA: gepland; de open bestandsdienst achter de site staat in `importers/bronnen_wereld.py`.
* US-TX, US-SC, US-IN, US-CT, US-CO, US-MN, US-SD en US-VT (#280): één importer, `us_staten.py`; robots.txt en vorm per staat in
  `services/gegevensbronnen.py`.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    *[Wet("US-DE", afk, "delcode", i, t, systematiek=True) for afk, i, t in [
        ("DGCL", "8/1", "General Corporation Law (Title 8, Chapter 1)"),
        ("DE UCC 1", "6/1", "Uniform Commercial Code, Article 1: General Provisions"),
        ("DE UCC 2", "6/2", "Uniform Commercial Code, Article 2: Sales"),
        ("DE UCC 2A", "6/2A", "Uniform Commercial Code, Article 2A: Leases"),
        ("DE UCC 9", "6/9", "Uniform Commercial Code, Article 9: Secured Transactions"),
        ("DLLCA", "6/18", "Delaware Limited Liability Company Act (Title 6, Chapter 18)"),
        ("DRULPA", "6/17", "Delaware Revised Uniform Limited Partnership Act (Title 6, Chapter 17)"),
    ]],
    *[Wet("US-FL", afk, "flsenate", i, t, systematiek=True) for afk, i, t in [
        ("FBCA", "607", "Florida Business Corporation Act (Chapter 607)"),
        ("FRLLCA", "605", "Florida Revised Limited Liability Company Act (Chapter 605)"),
        ("FL UCC 1", "671", "Uniform Commercial Code: General Provisions (Chapter 671)"),
        ("FL UCC 2", "672", "Uniform Commercial Code: Sales (Chapter 672)"),
        ("FL UCC 9", "679", "Uniform Commercial Code: Secured Transactions (Chapter 679)"),
        ("FL Lim.", "95", "Limitations of Actions; Adverse Possession (Chapter 95)"),
        ("FL Usury", "687", "Interest and Usury; Lending Practices (Chapter 687)"),
        ("FL Neg.", "768", "Negligence (Chapter 768)"),
        ("FDUTPA", "501", "Consumer Protection (Chapter 501, incl. FDUTPA)"),
    ]],
    *[Wet("US-PA", afk, "palegis", i, t, systematiek=True) for afk, i, t in [
        ("PA UCC", "13", "Pennsylvania Consolidated Statutes, Title 13: Commercial Code (UCC)"),
        ("PA Corp.", "15", "Pennsylvania Consolidated Statutes, Title 15: Corporations and Unincorporated Associations"),
        ("PA Jud.", "42", "Pennsylvania Consolidated Statutes, Title 42: Judiciary and Judicial Procedure"),
    ]],
    *[Wet("US-TX", afk, "us_staten", i, t, systematiek=True) for afk, i, t in [
        ("TX UCC 1", "TX:BC.1", "Uniform Commercial Code: General Provisions (Bus. & Com. Code ch. 1)"),
        ("TX UCC 2", "TX:BC.2", "Uniform Commercial Code: Sales (Bus. & Com. Code ch. 2)"),
        ("TX UCC 9", "TX:BC.9", "Uniform Commercial Code: Secured Transactions (Bus. & Com. Code ch. 9)"),
        ("TX DTPA", "TX:BC.17", "Deceptive Trade Practices (Bus. & Com. Code ch. 17, incl. DTPA)"),
        ("TX Corp.", "TX:BO.21", "For-Profit Corporations (Bus. Orgs. Code ch. 21)"),
        ("TX LLC", "TX:BO.101", "Limited Liability Companies (Bus. Orgs. Code ch. 101)"),
        ("TX Lim.", "TX:CP.16", "Limitations (Civ. Prac. & Rem. Code ch. 16)"),
    ]],
    *[Wet("US-SC", afk, "us_staten", i, t, systematiek=True) for afk, i, t in [
        ("SC UCC 1", "SC:36.1", "Uniform Commercial Code: General Provisions (Title 36, Chapter 1)"),
        ("SC UCC 2", "SC:36.2", "Uniform Commercial Code: Sales (Title 36, Chapter 2)"),
        ("SC UCC 9", "SC:36.9", "Uniform Commercial Code: Secured Transactions (Title 36, Chapter 9)"),
        ("SCUTPA", "SC:39.5", "South Carolina Unfair Trade Practices Act (Title 39, Chapter 5)"),
        ("SC LLC", "SC:33.44", "Uniform Limited Liability Company Act of 1996 (Title 33, Chapter 44)"),
        ("SC Lim.", "SC:15.3", "Limitation of Civil Actions (Title 15, Chapter 3)"),
    ]],
    *[Wet("US-IN", afk, "us_staten", i, t, systematiek=True) for afk, i, t in [
        ("IN UCC", "IN:26-1", "Uniform Commercial Code (IC 26-1)"),
        ("IN Corp.", "IN:23-1", "Indiana Business Corporation Law (IC 23-1)"),
        ("IN LLC", "IN:23-18", "Indiana Business Flexibility Act: Limited Liability Companies (IC 23-18)"),
        ("IN Cons.", "IN:24-5", "Consumer Sales (IC 24-5, incl. Deceptive Consumer Sales Act)"),
        ("IN Lim.", "IN:34-11", "Limitation of Actions (IC 34-11)"),
    ]],
    *[Wet("US-CT", afk, "us_staten", i, t, systematiek=True) for afk, i, t in [
        ("CT UCC 2", "CT:art_002", "Uniform Commercial Code: Sales (Title 42a, Article 2)"),
        ("CT UCC 9", "CT:art_009", "Uniform Commercial Code: Secured Transactions (Title 42a, Article 9)"),
        ("CUTPA", "CT:chap_735a", "Connecticut Unfair Trade Practices Act (Chapter 735a)"),
        ("CT Cons.", "CT:chap_742", "Consumer Contracts (Chapter 742)"),
        ("CT CBCA", "CT:chap_601", "Connecticut Business Corporation Act (Chapter 601)"),
        ("CT LLC", "CT:chap_613a", "Connecticut Uniform Limited Liability Company Act (Chapter 613a)"),
        ("CT Lim.", "CT:chap_926", "Statute of Limitations (Chapter 926)"),
    ]],
    *[Wet("US-CO", afk, "us_staten", i, t, systematiek=True) for afk, i, t in [
        ("CO UCC 1", "CO:4-1", "Uniform Commercial Code: General Provisions (C.R.S. title 4, article 1)"),
        ("CO UCC 2", "CO:4-2", "Uniform Commercial Code: Sales (C.R.S. title 4, article 2)"),
        ("CO UCC 9", "CO:4-9", "Uniform Commercial Code: Secured Transactions (C.R.S. title 4, article 9)"),
        ("CCPA (CO)", "CO:6-1", "Colorado Consumer Protection Act (C.R.S. title 6, article 1)"),
        ("CO LLC", "CO:7-80", "Colorado Limited Liability Company Act (C.R.S. title 7, article 80)"),
        ("CO Lim.", "CO:13-80", "Limitations: Personal Actions (C.R.S. title 13, article 80)"),
    ]],
    *[Wet("US-MN", afk, "us_staten", i, t, systematiek=True) for afk, i, t in [
        ("MN UCC 1", "MN:336.1", "Uniform Commercial Code: General Provisions (Minn. Stat. ch. 336, art. 1)"),
        ("MN UCC 2", "MN:336.2", "Uniform Commercial Code: Sales (Minn. Stat. ch. 336, art. 2)"),
        ("MN UCC 9", "MN:336.9", "Uniform Commercial Code: Secured Transactions (Minn. Stat. ch. 336, art. 9)"),
        ("MN Trade", "MN:325D", "Restraint of Trade (Minn. Stat. ch. 325D, incl. Uniform Deceptive Trade Practices Act)"),
        ("MN Cons.", "MN:325F", "Consumer Protection; Products and Sales (Minn. Stat. ch. 325F, incl. Prevention of Consumer Fraud Act)"),
        ("MN Corp.", "MN:302A", "Business Corporations (Minn. Stat. ch. 302A, Minnesota Business Corporation Act)"),
        ("MN LLC", "MN:322C", "Minnesota Revised Uniform Limited Liability Company Act (Minn. Stat. ch. 322C)"),
        ("MN Frauds", "MN:513", "Agreements Relating to Property (Minn. Stat. ch. 513, incl. statute of frauds)"),
        ("MN Lim.", "MN:541", "Limitation of Time, Commencing Actions (Minn. Stat. ch. 541)"),
    ]],
    *[Wet("US-SD", afk, "us_staten", i, t, systematiek=True) for afk, i, t in [
        ("SD UCC 1", "SD:57A-1", "Uniform Commercial Code: General Provisions (SDCL ch. 57A-1)"),
        ("SD UCC 2", "SD:57A-2", "Uniform Commercial Code: Sales (SDCL ch. 57A-2)"),
        ("SD UCC 9", "SD:57A-9", "Uniform Commercial Code: Secured Transactions (SDCL ch. 57A-9)"),
        ("SD Contr. 1", "SD:53-1", "Contracts: Definitions and General Provisions (SDCL ch. 53-1)"),
        ("SD Contr. 4", "SD:53-4", "Contracts: Duress, Fraud, Undue Influence and Mistake (SDCL ch. 53-4)"),
        ("SD Contr. 8", "SD:53-8", "Oral and Written Contracts (SDCL ch. 53-8)"),
        ("SD Contr. 9", "SD:53-9", "Unlawful Contracts (SDCL ch. 53-9)"),
        ("SD Contr. 11", "SD:53-11", "Extinction and Alteration of Contracts (SDCL ch. 53-11)"),
        ("SD Torts", "SD:20-9", "Liability for Torts (SDCL ch. 20-9)"),
        ("SD DTPA", "SD:37-24", "Deceptive Trade Practices and Consumer Protection (SDCL ch. 37-24)"),
        ("SD Corp.", "SD:47-1A", "South Dakota Business Corporation Act (SDCL ch. 47-1A)"),
        ("SD LLC", "SD:47-34A", "Uniform Limited Liability Company Act (SDCL ch. 47-34A)"),
        ("SD Lim.", "SD:15-2", "Limitation of Actions Generally (SDCL ch. 15-2)"),
    ]],
    *[Wet("US-VT", afk, "us_staten", i, t, systematiek=True) for afk, i, t in [
        ("VT UCC 1", "VT:09A.001", "Uniform Commercial Code: General Provisions (9A V.S.A. art. 1)"),
        ("VT UCC 2", "VT:09A.002", "Uniform Commercial Code: Sales (9A V.S.A. art. 2)"),
        ("VT UCC 9", "VT:09A.009", "Uniform Commercial Code: Secured Transactions (9A V.S.A. art. 9)"),
        ("VT Cons.", "VT:09.063", "Consumer Protection (9 V.S.A. ch. 63)"),
        ("VT LLC", "VT:11.025", "Limited Liability Companies (11 V.S.A. ch. 25)"),
        ("VT Lim.", "VT:12.023", "Limitation of Time for Commencement of Actions (12 V.S.A. ch. 23)"),
    ]],
]

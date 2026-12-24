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
* US-TX, US-SC, US-IN, US-CT, US-CO, US-MN, US-SD, US-VT, US-UT, US-ND, US-IA, US-WY, US-MO, US-DC, US-VA en US-WV (#280): één importer, `us_staten.py`; robots.txt en vorm per staat in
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
    *[Wet("US-UT", afk, "us_staten", i, t, systematiek=True) for afk, i, t in [
        ("UT UCC 1", "UT:70A-1a", "Uniform Commercial Code: General Provisions (Utah Code ch. 70A-1a)"),
        ("UT UCC 2", "UT:70A-2", "Uniform Commercial Code: Sales (Utah Code ch. 70A-2)"),
        ("UT UCC 9", "UT:70A-9a", "Uniform Commercial Code: Secured Transactions (Utah Code ch. 70A-9a)"),
        ("UCSPA", "UT:13-11", "Utah Consumer Sales Practices Act (Utah Code ch. 13-11)"),
        ("UT Corp.", "UT:16-10a", "Utah Revised Business Corporation Act (Utah Code ch. 16-10a)"),
        ("UT Lim.", "UT:78B-2", "Statutes of Limitations (Utah Code ch. 78B-2)"),
    ]],
    *[Wet("US-ND", afk, "us_staten", i, t, systematiek=True) for afk, i, t in [
        ("ND UCC 1", "ND:41-01", "Uniform Commercial Code: General Provisions (N.D.C.C. ch. 41-01)"),
        ("ND UCC 2", "ND:41-02", "Uniform Commercial Code: Sales (N.D.C.C. ch. 41-02)"),
        ("ND UCC 9", "ND:41-09", "Uniform Commercial Code: Secured Transactions (N.D.C.C. ch. 41-09)"),
        ("ND Contr. 1", "ND:9-01", "Contracts and Obligations: General Provisions (N.D.C.C. ch. 9-01)"),
        ("ND Contr. 3", "ND:9-03", "Contracts: Consent (N.D.C.C. ch. 9-03)"),
        ("ND Contr. 6", "ND:9-06", "Formation of Contract (N.D.C.C. ch. 9-06)"),
        ("ND Contr. 8", "ND:9-08", "Unlawful and Voidable Contracts (N.D.C.C. ch. 9-08)"),
        ("ND Contr. 9", "ND:9-09", "Extinction, Rescission, Alteration, and Cancellation (N.D.C.C. ch. 9-09)"),
        ("ND Dam.", "ND:32-03", "Damages and Compensatory Relief (N.D.C.C. ch. 32-03)"),
        ("ND Cons.", "ND:51-15", "Unlawful Sales or Advertising Practices (N.D.C.C. ch. 51-15)"),
        ("ND Corp.", "ND:10-19.1", "North Dakota Business Corporation Act (N.D.C.C. ch. 10-19.1)"),
        ("ND LLC", "ND:10-32.1", "Uniform Limited Liability Company Act (N.D.C.C. ch. 10-32.1)"),
        ("ND Lim.", "ND:28-01", "Time for Commencing Actions (N.D.C.C. ch. 28-01)"),
    ]],
    *[Wet("US-IA", afk, "us_staten", i, t, systematiek=True) for afk, i, t in [
        ("IA UCC 1", "IA:554.1", "Uniform Commercial Code: General Provisions (Iowa Code ch. 554, art. 1)"),
        ("IA UCC 2", "IA:554.2", "Uniform Commercial Code: Sales (Iowa Code ch. 554, art. 2)"),
        ("IA UCC 9", "IA:554.9", "Uniform Commercial Code: Secured Transactions (Iowa Code ch. 554, art. 9)"),
        ("IA Credit", "IA:537", "Consumer Credit Code (Iowa Code ch. 537)"),
        ("IA Cons.", "IA:714H", "Private Right of Action for Consumer Frauds Act (Iowa Code ch. 714H)"),
        ("IA Corp.", "IA:490", "Iowa Business Corporation Act (Iowa Code ch. 490)"),
        ("IA LLC", "IA:489", "Uniform Limited Liability Company Act (Iowa Code ch. 489)"),
        ("IA Lim.", "IA:614", "Limitations of Actions (Iowa Code ch. 614)"),
    ]],
    *[Wet("US-WY", afk, "us_staten", i, t, systematiek=True) for afk, i, t in [
        ("WY UCC 1", "WY:34.1-1", "Uniform Commercial Code: General Provisions (Wyo. Stat. title 34.1, art. 1)"),
        ("WY UCC 2", "WY:34.1-2", "Uniform Commercial Code: Sales (Wyo. Stat. title 34.1, art. 2)"),
        ("WY UCC 9", "WY:34.1-9", "Uniform Commercial Code: Secured Transactions (Wyo. Stat. title 34.1, art. 9)"),
        ("WY Cons.", "WY:40-12", "Consumer Protection (Wyo. Stat. title 40, ch. 12)"),
        ("WY Corp.", "WY:17-16", "Wyoming Business Corporation Act (Wyo. Stat. title 17, ch. 16)"),
        ("WY LLC", "WY:17-29", "Wyoming Limited Liability Company Act (Wyo. Stat. title 17, ch. 29)"),
        ("WY Lim.", "WY:1-3", "Limitations (Wyo. Stat. title 1, ch. 3)"),
    ]],
    *[Wet("US-MO", afk, "us_staten", i, t, systematiek=True) for afk, i, t in [
        ("MO UCC 1", "MO:400.1", "Uniform Commercial Code: General Provisions (RSMo ch. 400, art. 1)"),
        ("MO UCC 2", "MO:400.2", "Uniform Commercial Code: Sales (RSMo ch. 400, art. 2)"),
        ("MO UCC 9", "MO:400.9", "Uniform Commercial Code: Secured Transactions (RSMo ch. 400, art. 9)"),
        ("MO Merch.", "MO:407", "Merchandising Practices (RSMo ch. 407)"),
        ("MO Form", "MO:432", "Contracts Required to Be in Writing (RSMo ch. 432)"),
        ("MO Corp.", "MO:351", "General and Business Corporations (RSMo ch. 351)"),
        ("MO LLC", "MO:347", "Limited Liability Companies (RSMo ch. 347)"),
        ("MO Lim.", "MO:516", "Statutes of Limitation (RSMo ch. 516)"),
    ]],
    *[Wet("US-DC", afk, "us_staten", i, t, systematiek=True) for afk, i, t in [
        ("DC UCC 1", "DC:28:1", "Uniform Commercial Code: General Provisions (D.C. Code title 28, art. 1)"),
        ("DC UCC 2", "DC:28:2", "Uniform Commercial Code: Sales (D.C. Code title 28, art. 2)"),
        ("DC UCC 9", "DC:28:9", "Uniform Commercial Code: Secured Transactions (D.C. Code title 28, art. 9)"),
        ("DC Form", "DC:28-35", "Statute of Frauds (D.C. Code title 28, ch. 35)"),
        ("DC CPPA", "DC:28-39", "Consumer Protection Procedures (D.C. Code title 28, ch. 39)"),
        ("DC Corp.", "DC:29-3", "Business Corporations (D.C. Code title 29, ch. 3)"),
        ("DC LLC", "DC:29-8", "Limited Liability Companies (D.C. Code title 29, ch. 8)"),
        ("DC Lim.", "DC:12-3", "Limitation of Actions (D.C. Code title 12, ch. 3)"),
    ]],
    *[Wet("US-VA", afk, "us_staten", i, t, systematiek=True) for afk, i, t in [
        ("VA UCC 1", "VA:8.1A", "Uniform Commercial Code: General Provisions (Va. Code tit. 8.1A)"),
        ("VA UCC 2", "VA:8.2", "Uniform Commercial Code: Sales (Va. Code tit. 8.2)"),
        ("VA UCC 9", "VA:8.9A", "Uniform Commercial Code: Secured Transactions (Va. Code tit. 8.9A)"),
        ("VA Contr.", "VA:11/1", "Contracts: General Provisions (Va. Code tit. 11, ch. 1)"),
        ("VCPA", "VA:59.1/17", "Virginia Consumer Protection Act (Va. Code tit. 59.1, ch. 17)"),
        ("VA Corp.", "VA:13.1/9", "Virginia Stock Corporation Act (Va. Code tit. 13.1, ch. 9)"),
        ("VA LLC", "VA:13.1/12", "Virginia Limited Liability Company Act (Va. Code tit. 13.1, ch. 12)"),
        ("VA Lim.", "VA:8.01/4", "Limitations of Actions (Va. Code tit. 8.01, ch. 4)"),
    ]],
    *[Wet("US-WV", afk, "us_staten", i, t, systematiek=True) for afk, i, t in [
        ("WV UCC 1", "WV:46-1", "Uniform Commercial Code: General Provisions (W. Va. Code ch. 46, art. 1)"),
        ("WV UCC 2", "WV:46-2", "Uniform Commercial Code: Sales (W. Va. Code ch. 46, art. 2)"),
        ("WV UCC 9", "WV:46-9", "Uniform Commercial Code: Secured Transactions (W. Va. Code ch. 46, art. 9)"),
        ("WVCCPA", "WV:46A-6", "Consumer Credit and Protection Act: General Consumer Protection (W. Va. Code ch. 46A, art. 6)"),
        ("WV Corp.", "WV:31D", "West Virginia Business Corporation Act (W. Va. Code ch. 31D)"),
        ("WV LLC", "WV:31B", "Uniform Limited Liability Company Act (W. Va. Code ch. 31B)"),
        ("WV Lim.", "WV:55-2", "Limitation of Actions and Suits (W. Va. Code ch. 55, art. 2)"),
    ]],
]

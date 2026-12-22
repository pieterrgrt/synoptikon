"""Register van wetten van Amerikaanse staten (#214). Bronnen en waarom:

* US-DE: Delaware Code (delcode.delaware.gov), officiële tekst van de General Assembly; geen robots.txt (21-12-2026).
  De UCC staat als Title 6, Articles 1–9 (chapters 1, 2, 2A, 3, 4, 4A, 5, 6, 7, 8, 9); hier de kern.
* US-FL: Florida Statutes (flsenate.gov/Laws), `/Laws/` toegestaan door robots.txt, Crawl-delay 10. De UCC staat als
  chapters 671–680.
* US-PA: Pennsylvania Consolidated Statutes (palegis.us), officiële tekst van de General Assembly; robots.txt staat
  /statutes/ toe (Crawl-delay 5). Per titel één HTML-bestand: Title 13 (Commercial Code, met de UCC), Title 15 (Corporations
  and Unincorporated Associations) en Title 42 (Judiciary and Judicial Procedure, met de verjaringstermijnen in ch. 55).
* US-WA, US-OR, US-IL, US-OH en US-MA: geen bron (zie `importers/bronnen_wereld.py` voor de reden per staat).
* US-NY: nysenate.gov zit achter een Cloudflare-controle (403) en de open legislation API vraagt een sleutel: geen bron.
* US-TX: statutes.capitol.texas.gov is een JavaScript-app zonder vaste tekst-URL's of API: geen bron.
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
]

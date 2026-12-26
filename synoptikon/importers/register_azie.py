"""Register voor Azië en Oceanië (regio-uitbreiding, zie `plugins.py`).

Bronnen per stelsel en waarom:

* JP: e-Gov 法令検索, API v2 (open, zonder sleutel; XML volgens het 法令標準XMLスキーマ), geconsolideerd: de geldende
  stand, versie = inwerkingtreding van de laatste wijziging. De Engelse vertalingen (Japanese Law Translation) zijn
  niet opgenomen: die site weigert geautomatiseerde verzoeken (403), en een tweede taalversie onder dezelfde
  afkorting vraagt een `taal` in het register, dat `import-alles` nu niet doorgeeft.
* TW: 全國法規資料庫 (law.moj.gov.tw), de pagina LawAll.aspx per wet (HTML; robots.txt staat alleen die toe, de
  open-databestanden onder /api/ zijn één grote zip van alle wetten), geconsolideerd, versie = 修正日期. De Engelse
  vertalingen (/ENG/) vallen onder `Disallow` en zijn niet opgenomen.
* CN: Chinese Wikisource (tweede bron), de hoofdpagina per wet met de geldende versie; de officiële databank
  flk.npc.gov.cn sluit geautomatiseerd ophalen uit. Zie `wikisource_zh`.
* HK: Hong Kong e-Legislation, de open data van het DoJ op data.gov.hk (HKLM-XML, current version, Engels; de
  Chinese tekst staat in eigen zips). Per wet alleen het ene bestand uit de grote zip, met Range-verzoeken.
  elegislation.gov.hk zelf sluit robots.txt af. Geen wetboek: de ordinances rond contract en koop, de
  Companies Ordinance, de Crimes Ordinance en de Basic Law, met het chapter als afkorting ("Cap. 26").
* NZ: New Zealand Legislation (legislation.govt.nz): de PCO-XML per wet (`legislation_nz`), geconsolideerd,
  versie = `date.as.at`. Wetten zoals de Contract and Commercial Law Act 2017 en de wetten eromheen, met
  `systematiek` aan. De dekking loopt tegen de geldende principal public Acts uit de API
  (`legislation_nz_register`); de openbare website zit achter een WAF-controle, de API vraagt een sleutel.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    # NZ: de kernwetten van het Nieuw-Zeelandse privaatrecht (legislation.govt.nz)
    Wet("NZ", "CCLA 2017", "legislation_nz", "act_public_2017_5", "Contract and Commercial Law Act 2017", systematiek=True),
    Wet("NZ", "Companies Act 1993", "legislation_nz", "act_public_1993_105", "Companies Act 1993", systematiek=True),
    Wet("NZ", "CGA 1993", "legislation_nz", "act_public_1993_91", "Consumer Guarantees Act 1993", systematiek=True),
    Wet("NZ", "FTA 1986", "legislation_nz", "act_public_1986_121", "Fair Trading Act 1986", systematiek=True),
    Wet("NZ", "PLA 2007", "legislation_nz", "act_public_2007_91", "Property Law Act 2007", systematiek=True),
    Wet("NZ", "Senior Courts Act 2016", "legislation_nz", "act_public_2016_48", "Senior Courts Act 2016", systematiek=True),
    Wet("NZ", "LA 2010", "legislation_nz", "act_public_2010_110", "Limitation Act 2010", systematiek=True),
    Wet("NZ", "Constitution Act 1986", "legislation_nz", "act_public_1986_114", "Constitution Act 1986", systematiek=True),
    Wet("NZ", "NZBORA", "legislation_nz", "act_public_1990_109", "New Zealand Bill of Rights Act 1990", systematiek=True),
    Wet("NZ", "Crimes Act 1961", "legislation_nz", "act_public_1961_43", "Crimes Act 1961", systematiek=True),
    # NZ: privaatrechtelijk internationaal recht (PIL): onrechtmatige daad, Trans-Tasman, arbitrage, admiraliteit en vonnisverkeer
    Wet("NZ", "Private International Law (Choice of Law in Tort) Act 2017", "legislation_nz", "act_public_2017_44",
        "Private International Law (Choice of Law in Tort) Act 2017", systematiek=True),
    Wet("NZ", "Trans-Tasman Proceedings Act 2010", "legislation_nz", "act_public_2010_108",
        "Trans-Tasman Proceedings Act 2010", systematiek=True),
    Wet("NZ", "Arbitration Act 1996", "legislation_nz", "act_public_1996_99", "Arbitration Act 1996", systematiek=True),
    Wet("NZ", "Admiralty Act 1973", "legislation_nz", "act_public_1973_119", "Admiralty Act 1973", systematiek=True),
    Wet("NZ", "Reciprocal Enforcement of Judgments Act 1934", "legislation_nz", "act_public_1934_11",
        "Reciprocal Enforcement of Judgments Act 1934", systematiek=True),
    # JP: het 民法 en de wetten eromheen (e-Gov)
    Wet("JP", None, "egov", "129AC0000000089", "民法"),
    *[Wet("JP", afk, "egov", i, t, systematiek=True) for afk, i, t in [
        ("憲法", "321CONSTITUTION", "日本国憲法"),
        ("商法", "132AC0000000048", "商法"),
        ("会社法", "417AC0000000086", "会社法"),
        ("消契法", "412AC0000000061", "消費者契約法"),
        ("民訴法", "408AC0000000109", "民事訴訟法"),
        ("刑法", "140AC0000000045", "刑法"),
        ("通則法", "418AC0000000078", "法の適用に関する通則法"),
    ]],
    # TW: het 民法 van de Republiek China en de wetten eromheen (law.moj.gov.tw)
    Wet("TW", None, "lawmoj", "B0000001", "民法"),
    *[Wet("TW", afk, "lawmoj", i, t, systematiek=True) for afk, i, t in [
        ("憲法", "A0000001", "中華民國憲法"),
        ("公司法", "J0080001", "公司法"),
        ("消保法", "J0170001", "消費者保護法"),
        ("民訴法", "B0010001", "民事訴訟法"),
        ("刑法", "C0000001", "中華民國刑法"),
        ("涉民法", "B0000007", "涉外民事法律適用法"),
    ]],
    # CN: het 民法典 en de wetten eromheen (Chinese Wikisource, #485); de id is de paginatitel
    Wet("CN", None, "wikisource_zh", "中华人民共和国民法典", "中华人民共和国民法典"),
    *[Wet("CN", afk, "wikisource_zh", t, t, systematiek=True) for afk, t in [
        ("宪法", "中华人民共和国宪法"),
        ("公司法", "中华人民共和国公司法"),
        ("消法", "中华人民共和国消费者权益保护法"),
        ("民诉法", "中华人民共和国民事诉讼法"),
        ("刑法", "中华人民共和国刑法"),
        ("法律适用法", "中华人民共和国涉外民事关系法律适用法"),
    ]],
    # HK: common law; de ordinances rond contract en koop en de Basic Law (DoJ open data)
    *[Wet("HK", afk, "hkel", i, t, systematiek=True) for afk, i, t in [
        ("BL", "A101", "Basic Law of the Hong Kong Special Administrative Region"),
        ("Cap. 26", "cap26", "Sale of Goods Ordinance"),
        ("Cap. 71", "cap71", "Control of Exemption Clauses Ordinance"),
        ("Cap. 284", "cap284", "Misrepresentation Ordinance"),
        ("Cap. 457", "cap457", "Supply of Services (Implied Terms) Ordinance"),
        ("Cap. 623", "cap623", "Contracts (Rights of Third Parties) Ordinance"),
        ("Cap. 347", "cap347", "Limitation Ordinance"),
        ("Cap. 622", "cap622", "Companies Ordinance"),
        ("Cap. 200", "cap200", "Crimes Ordinance"),
    ]],
]

"""Citeerregels van de Europese stelsels buiten het basisregister (regio "europa").

* **AT** (ABGB): `§ 1295 ABGB`, met letters (`§ 1216e`); andere wetten met hun gangbare afkorting
  (`§ 6 KSchG`, `§ 1 UGB`). Het B-VG telt in artikelen (`Art. 7 B-VG`).
* **DK** (geen hoofdwet): `§ 36 aftl.`, `§ 4 a kbl.`, `§ 76, stk. 1, kbl.`; letters met een spatie (`§ 9 a`).
* **FI** (geen hoofdwet): `OikTL 36 §`, `36 § OikTL`; wetten die per hoofdstuk nummeren als hoofdstuk:paragraaf
  (`RL 21:1`, `KSL 7 a:14 a`, `OK 17:1`), de schrijfwijze van de Finse praktijk. "21 luku 1 §" wordt niet herkend.
* **NO** (geen hoofdwet): `avtl. § 36`, `tvl. § 1-1` (nieuwere wetten nummeren per hoofdstuk met een streepje),
  `§ 38 a`.
* **SE** (geen hoofdwet): `36 § AvtL`, `AvtL 36 §`; de balkar en andere wetten die per hoofdstuk nummeren als
  hoofdstuk:paragraaf (`BrB 3:1`, `RB 17:3`). "3 kap. 1 § BrB" wordt niet herkend.
* **PL** (KC): `art. 415 KC`, `art. 22¹ KC` (of `22^1`), andere kodeksy met hun hoofdletterafkorting (`art. 299 KSH`,
  `art. 148 KK`); de gangbare kleine letters (`k.c.`) zijn niet opgenomen, omdat ze als eigen wet zouden tellen.
* **PT** (CC): `art. 405.º CC`, `artigo 483.º do Código Civil`; letters met een streepje (`1305-A`; "1305.º-A" verliest
  de letter). "CC" deelt PT met ES.
* **MT** (CC): `art. 1031 CC`, `article 4 CA`, `art. 66A COCP`; de Constitution heeft de afkorting `Const.`.
 * **CZ** (OZ): `§ 2910 OZ`, `§ 1 ZOK`; **HU** (Ptk.): `Ptk. 6:519`, nummer boek:paragraaf; **RO** (NCC): `art. 1350 NCC`
  ("C. civ." is al van FR).
* **EE** (geen hoofdwet; vijf wetten van het Tsiviilseadustik): `§ 36 VÕS`, `§ 1 PS`; `TsÜS`, `AÕS`, `PKS`, `PärS`, `ÄS`,
  `TKS`, `TsMS`, `REÕS` met hun afkorting.
* **LU**: `art. 1134 C. civ. lux.`, `art. L212-1 C. consom. lux.`, `art. 1 NCPC lux.`. De eigen afkortingen met `lux.` houden
  de Luxemburgse codes uit elkaar met de Franse (`C. civ.` blijft FR).
    ),
* **LT** (CK): `art. 6.263 CK`, `6.263 straipsnis`, `CK 6.263 str.`; andere wetten met hun afkorting (`CPK`, `ABĮ`,
  `VTAL`, `Konstitucija`). Nummers per boek (`1.1`, `6.1018`) of doorlopend (`1`).
* **LV** (CL): `Civillikuma 1401. pants`, `art. 2.1 CL`; andere wetten met hun afkorting (`Satversme`, `KL`, `PTAL`,
  `CPL`). Het nummer met punt is het artikel (`2.1`).
* **IE** (common law, geen codificatie): `s 15 CRA 2022`, `s 12 SGA 1893`, `Article 40 Constitution`.
* **ES-CT** (CCCat): `art. 621-1 CCCat`, met het Codi de consum (`CConsum`) en de cassatie
  (`LACC`). **ES-AR** (CDFA): `art. 3-1 CDFA`, met `Ley 16/2006` en `Ley 4/2005`. **ES-NC** (FN): `Ley 1 FN`
  (de Compilación telt in leyes, "art. 1 FN" wordt ook herkend; met `Ley Foral 34/2022`). **ES-PV** (LDCV): `art. 2 LDCV`, met `Ley 4/2023`
  en `Ley 4/2022`. **ES-GA** (LDCG): `art. 1 LDCG`, met `Ley 2/2012` en `Ley 5/2005`. **ES-IB** (CDCIB): `art. 7 bis CDCIB`,
  met `Ley 8/2022` en `Ley 7/2014`.
"""
from __future__ import annotations

import re

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "AT": Regels(
        "ABGB",
        ("UGB", "KSchG", "ZPO", "StGB", "B-VG", "IPRG", "IO", "EO", "MRG", "WEG 2002", "EheG", "GmbHG", "AktG", "PHG", "VersVG",
         "FAGG", "VGG", "ECG", "AußStrG", "JN", "UWG", "EGZPO"),
        stijl="§",
        nummer=r"\d+[a-z]{0,3}",
        namen={"ABGB": "Allgemeines bürgerliches Gesetzbuch (1811)", "UGB": "Unternehmensgesetzbuch", "KSchG": "Konsumentenschutzgesetz",
               "ZPO": "Zivilprozessordnung", "StGB": "Strafgesetzbuch", "B-VG": "Bundes-Verfassungsgesetz", "IPRG": "IPR-Gesetz",
               "IO": "Insolvenzordnung", "EO": "Exekutionsordnung", "MRG": "Mietrechtsgesetz", "WEG 2002": "Wohnungseigentumsgesetz 2002",
               "EheG": "Ehegesetz", "PHG": "Produkthaftungsgesetz", "VersVG": "Versicherungsvertragsgesetz",
               "FAGG": "Fern- und Auswärtsgeschäfte-Gesetz", "VGG": "Verbrauchergewährleistungsgesetz", "AußStrG": "Außerstreitgesetz",
               "JN": "Jurisdiktionsnorm"},
    ),
    "DK": Regels(
        None,
        ("grl.", "aftl.", "kbl.", "forbrugeraftalel.", "EAL", "forældelsesl.", "selskabsl.", "rpl.", "strfl.", "DL", "renteloven",
         "markedsføringsl.", "gældsbrevsl.", "tinglysningsl.", "lejeloven", "ægteskabsl.", "arvel."),
        stijl="§",
        nummer=r"\d+(?:\s?[a-zæøå](?![\wæøå]))?",
        namen={"grl.": "Danmarks Riges Grundlov (1953)", "aftl.": "Aftaleloven", "kbl.": "Købeloven", "forbrugeraftalel.": "Forbrugeraftaleloven",
               "EAL": "Erstatningsansvarsloven", "forældelsesl.": "Forældelsesloven", "selskabsl.": "Selskabsloven", "rpl.": "Retsplejeloven",
               "strfl.": "Straffeloven", "DL": "Danske Lov (1683)", "markedsføringsl.": "Markedsføringsloven", "gældsbrevsl.": "Gældsbrevsloven",
               "tinglysningsl.": "Tinglysningsloven", "ægteskabsl.": "Ægteskabsloven", "arvel.": "Arveloven"},
    ),
    "FI": Regels(
        None,
        ("PL", "OikTL", "KL", "KSL", "VahL", "VanhL", "OYL", "OK", "RL", "MK", "PK", "AL", "TSL", "HolhTL", "KorkoL"),
        stijl="§",
        nummer=r"\d+(?:\s?[a-zäö](?![\wäö]))?(?::\d+(?:\s?[a-zäö](?![\wäö]))?)?",
        namen={"PL": "Suomen perustuslaki (731/1999)", "OikTL": "Oikeustoimilaki", "KL": "Kauppalaki", "KSL": "Kuluttajansuojalaki",
               "VahL": "Vahingonkorvauslaki", "VanhL": "Laki velan vanhentumisesta", "OYL": "Osakeyhtiölaki", "OK": "Oikeudenkäymiskaari",
               "RL": "Rikoslaki", "MK": "Maakaari", "PK": "Perintökaari", "AL": "Avioliittolaki",
               "TSL": "Työsopimuslaki", "HolhTL": "Laki holhoustoimesta", "KorkoL": "Korkolaki"},
    ),
    "NO": Regels(
        None,
        ("Grl.", "avtl.", "kjl.", "fkjl.", "skl.", "foreldelsesl.", "asl.", "tvl.", "strl.", "husleieloven", "ekteskapsl.",
         "arvel.", "tingl.", "panteloven", "markedsføringsl.", "angrerettl.", "finansavtalel.", "asal.", "deknl.", "konkursl."),
        stijl="§",
        nummer=r"\d+(?:-\d+)?(?:\s?[a-zæøå](?![\wæøå]))?",
        namen={"Grl.": "Kongeriket Norges Grunnlov (1814)", "avtl.": "Avtaleloven", "kjl.": "Kjøpsloven", "fkjl.": "Forbrukerkjøpsloven",
               "skl.": "Skadeserstatningsloven", "foreldelsesl.": "Foreldelsesloven", "asl.": "Aksjeloven", "tvl.": "Tvisteloven",
               "strl.": "Straffeloven", "ekteskapsl.": "Ekteskapsloven", "arvel.": "Arveloven",
               "tingl.": "Tinglysingsloven", "markedsføringsl.": "Markedsføringsloven", "angrerettl.": "Angrerettloven",
               "finansavtalel.": "Finansavtaleloven", "asal.": "Allmennaksjeloven", "deknl.": "Dekningsloven", "konkursl.": "Konkursloven"},
    ),
    "SE": Regels(
        None,
        ("RF", "AvtL", "KöpL", "KKL", "SkL", "PreskL", "ABL", "RB", "BrB", "JB", "ÄB", "ÄktB", "FB", "HB", "KtjL", "KkrL", "MFL", "KonkL",
         "SamboL", "HBL", "IPRL"),
        stijl="§",
        nummer=r"\d+(?:\s?[a-zåäö](?![\wåäö]))?(?::\d+(?:\s?[a-zåäö](?![\wåäö]))?)?",
        namen={"RF": "Regeringsformen (1974:152)", "AvtL": "Avtalslagen", "KöpL": "Köplagen", "KKL": "Konsumentköplagen", "SkL": "Skadeståndslagen",
               "PreskL": "Preskriptionslagen", "ABL": "Aktiebolagslagen", "RB": "Rättegångsbalken", "BrB": "Brottsbalken", "JB": "Jordabalken",
               "ÄB": "Ärvdabalken", "ÄktB": "Äktenskapsbalken", "FB": "Föräldrabalken", "HB": "Handelsbalken (1734)", "KtjL": "Konsumenttjänstlagen",
               "KkrL": "Konsumentkreditlagen", "MFL": "Marknadsföringslagen", "KonkL": "Konkurslagen", "SamboL": "Sambolagen",
               "HBL": "Lagen om handelsbolag och enkla bolag"},
    ),
    "PL": Regels(
        "KC",
        ("KSH", "KPC", "KK", "KPK", "KRO", "KP", "KW", "Konstytucja RP", "UPK", "PPM", "UOKiK"),
        nummer=r"\d+(?:[¹²³⁴⁵⁶⁷⁸⁹⁰]+|\^\d+)?",
        namen={"KC": "Kodeks cywilny (1964)", "KSH": "Kodeks spółek handlowych", "KPC": "Kodeks postępowania cywilnego", "KK": "Kodeks karny",
               "KPK": "Kodeks postępowania karnego", "KRO": "Kodeks rodzinny i opiekuńczy", "KP": "Kodeks pracy", "KW": "Kodeks wykroczeń",
               "Konstytucja RP": "Konstytucja Rzeczypospolitej Polskiej (1997)", "UPK": "Ustawa o prawach konsumenta (2014)",
               "PPM": "Prawo prywatne międzynarodowe (2011)", "UOKiK": "Ustawa o ochronie konkurencji i konsumentów"},
    ),
    "PT": Regels(
        "CC",
        ("CRP", "CSC", "LDC", "CPC", "CP", "CCom", "RJCCG", "CT", "CIRE"),
        nummer=r"\d+(?:-[A-Z])?",
        namen={"CC": "Código Civil (1966)", "CRP": "Constituição da República Portuguesa (1976)", "CSC": "Código das Sociedades Comerciais",
               "LDC": "Lei de Defesa do Consumidor", "CPC": "Código de Processo Civil", "CP": "Código Penal",
               "RJCCG": "Regime jurídico das cláusulas contratuais gerais (DL 446/85)", "CT": "Código do Trabalho",
               "CIRE": "Código da Insolvência e da Recuperação de Empresas"},
    ),
    "MT": Regels(
        "CC",
        ("Const.", "CCom", "CA", "CAA", "COCP"),
        nummer=r"\d+[A-Z]?",
        namen={"CC": "Civil Code (Cap. 16)", "Const.": "Constitution of Malta", "CCom": "Commercial Code (Cap. 13)",
               "CA": "Companies Act (Cap. 386)", "CAA": "Consumer Affairs Act (Cap. 378)",
               "COCP": "Code of Organization and Civil Procedure (Cap. 12)"},
    ),
    "CZ": Regels(
        "OZ",
        ("ZOK", "OSŘ", "TZ", "ZMPS", "Ústava", "ZOS"),
        stijl="§",
        nummer=r"\d+[a-z]?",
        namen={"OZ": "Občanský zákoník (zákon č. 89/2012 Sb.)", "ZOK": "Zákon o obchodních korporacích (č. 90/2012 Sb.)",
               "OSŘ": "Občanský soudní řád (č. 99/1963 Sb.)", "TZ": "Trestní zákoník (č. 40/2009 Sb.)",
               "ZMPS": "Zákon o mezinárodním právu soukromém (č. 91/2012 Sb.)", "Ústava": "Ústava České republiky (1993)",
               "ZOS": "Zákon o ochraně spotřebitele (č. 634/1992 Sb.)"},
    ),
    "HU": Regels(
        "Ptk.",
        ("Pp.", "Btk.", "Alaptörvény", "Nmjtv.", "Fgytv."),
        stijl="§",
        nummer=r"\d:\d+(?:/[A-Z])?|\d+",
        namen={"Ptk.": "Polgári Törvénykönyv (2013. évi V. törvény)", "Pp.": "Polgári perrendtartás (2016. évi CXXX. törvény)",
               "Btk.": "Büntető Törvénykönyv (2012. évi C. törvény)", "Alaptörvény": "Magyarország Alaptörvénye (2011)",
               "Nmjtv.": "A nemzetközi magánjogról szóló 2017. évi XXVIII. törvény", "Fgytv.": "A fogyasztóvédelemről szóló 1997. évi CLV. törvény"},
    ),
    "LI": Regels(
        "ABGB",
        ("LV", "PGR", "SR", "EheG", "ZPO", "EO", "IPRG", "KKG", "PHG", "UWG", "URG", "MSchG", "DesG"),
        stijl="§",
        nummer=r"\d+[a-z]{0,3}",
        namen={"ABGB": "Allgemeines bürgerliches Gesetzbuch (1811)", "LV": "Verfassung des Fürstentums Liechtenstein (1921)",
               "PGR": "Personen- und Gesellschaftsrecht (PGR, 1926)", "SR": "Sachenrecht (SR, 1923)",
               "EheG": "Ehegesetz (EheG, 1974)", "ZPO": "Zivilprozessordnung (ZPO)", "EO": "Exekutionsordnung (EO)",
               "IPRG": "Gesetz über das internationale Privatrecht (IPRG, 1996)", "KKG": "Konsumkreditgesetz (KKG, 2012)",
               "PHG": "Gesetz über die Produktehaftpflicht (1993)", "UWG": "Gesetz gegen den unlauteren Wettbewerb (UWG, 1992)",
               "URG": "Urheberrechtsgesetz (URG, 1999)", "MSchG": "Markenschutzgesetz (MSchG, 1997)",
               "DesG": "Designgesetz (DesG, 2002)"},
    ),
    "RO": Regels(
        "NCC",
        ("NCPC", "NCP", "Constituția României", "Legea 31/1990"),
        nummer=r"\d+(?:\^\d+|[¹²³⁴⁵⁶⁷⁸⁹])?",
        namen={"NCC": "Noul Cod civil (Legea nr. 287/2009)", "NCPC": "Noul Cod de procedură civilă (Legea nr. 134/2010)",
               "NCP": "Noul Cod penal (Legea nr. 286/2009)", "Constituția României": "Constituția României (1991)",
               "Legea 31/1990": "Legea societăților nr. 31/1990"},
    ),
    "EE": Regels(
        None,
        ("PS", "TsÜS", "AÕS", "VÕS", "PKS", "PärS", "ÄS", "TKS", "TsMS", "REÕS"),
        stijl="§",
        nummer=r"\d+(?:\^\d+|[¹²³⁴⁵⁶⁷⁸⁹⁰]+)?",
        namen={"PS": "Eesti Vabariigi põhiseadus (1992)", "TsÜS": "Tsiviilseadustiku üldosa seadus (2002)",
               "AÕS": "Asjaõigusseadus (1993)", "VÕS": "Võlaõigusseadus (2001)", "PKS": "Perekonnaseadus (2009)",
               "PärS": "Pärimisseadus (2008)", "ÄS": "Äriseadustik (1995)", "TKS": "Tarbijakaitseseadus (2015)",
               "TsMS": "Tsiviilkohtumenetluse seadustik (2005)", "REÕS": "Rahvusvahelise eraõiguse seadus (2002)"},
    ),
    "LU": Regels(
        None,
        ("C. civ. lux.", "C. com. lux.", "C. consom. lux.", "NCPC lux.", "Const."),
        nummer=r"(?:[LRD]\.?\s?)?\d+(?:-\d+)*(?:[a-z]{1,4})?",
        namen={"C. civ. lux.": "Code civil du Luxembourg (1804)", "C. com. lux.": "Code de commerce du Luxembourg (1807)",
               "C. consom. lux.": "Code de la consommation du Luxembourg (2011)",
               "NCPC lux.": "Nouveau Code de procédure civile du Luxembourg (1998)",
               "Const.": "Constitution du Grand-Duché de Luxembourg (1868)"},
    ),
    "LT": Regels(
        "CK",
        ("Konstitucija", "CPK", "ABĮ", "VTAL"),
        nummer=r"\d+(?:\.\d+)*(?:-\d+)?",
        namen={"CK": "Lietuvos Respublikos civilinis kodeksas (2000)", "Konstitucija": "Lietuvos Respublikos Konstitucija (1992)",
               "CPK": "Lietuvos Respublikos civilinio proceso kodeksas (2002)",
               "ABĮ": "Lietuvos Respublikos akcinių bendrovių įstatymas (2000)",
               "VTAL": "Lietuvos Respublikos vartotojų teisių apsaugos įstatymas (1994)"},
    ),
    "LV": Regels(
        "CL",
        ("Satversme", "KL", "PTAL", "CPL"),
        nummer=r"\d+(?:\.\d+)?",
        namen={"CL": "Latvijas Republikas Civillikums (1937)", "Satversme": "Latvijas Republikas Satversme (1922)",
               "KL": "Komerclikums (2000)", "PTAL": "Patērētāju tiesību aizsardzības likums (1999)",
               "CPL": "Civilprocesa likums (1998)"},
    ),
    "IE": Regels(
        None,
        ("Constitution", "CRA 2022", "CPA 2007", "SGSA 1980", "CA 2014", "CLA 1961", "LA 1957", "CSPA 1961",
         "COALA 1991", "ECA 2000", "SGA 1893", "PA 1890"),
        stijl="s",
        nummer=r"\d+[A-Z]{0,3}",
        namen={"Constitution": "Constitution of Ireland (Bunreacht na hÉireann)", "CRA 2022": "Consumer Rights Act 2022",
               "CPA 2007": "Consumer Protection Act 2007", "SGSA 1980": "Sale of Goods and Supply of Services Act 1980",
               "CA 2014": "Companies Act 2014", "CLA 1961": "Civil Liability Act 1961",
               "LA 1957": "Statute of Limitations 1957", "CSPA 1961": "Courts (Supplemental Provisions) Act 1961",
               "COALA 1991": "Contractual Obligations (Applicable Law) Act 1991",
               "ECA 2000": "Electronic Commerce Act 2000", "SGA 1893": "Sale of Goods Act 1893",
               "PA 1890": "Partnership Act 1890"},
    ),
    "ES-CT": Regels(
        "CCCat",
        ("CConsum", "LACC"),
        nummer=r"\d+(?:-\d+)?(?:\s?(?:bis|ter|quater))?",
        namen={"CCCat": "Codi civil de Catalunya (2002–2017)", "CConsum": "Codi de consum de Catalunya (Llei 22/2010)",
               "LACC": "Llei 4/2012 del recurs de cassació en matèria de dret civil de Catalunya"},
    ),
    "ES-AR": Regels(
        "CDFA",
        ("Ley 16/2006", "Ley 4/2005"),
        nummer=r"\d+(?:-\d+)?(?:\s?(?:bis|ter))?",
        namen={"CDFA": "Código del Derecho Foral de Aragón (2011)",
               "Ley 16/2006": "Ley 16/2006 de Protección y Defensa de los Consumidores y Usuarios de Aragón",
               "Ley 4/2005": "Ley 4/2005 sobre la casación foral aragonesa"},
    ),
    "ES-NC": Regels(
        "FN",
        ("Ley Foral 34/2022",),
        nummer=r"\d+",
        namen={"FN": "Compilación del Derecho Civil Foral de Navarra (Fuero Nuevo, 1973)",
               "Ley Foral 34/2022": "Ley Foral 34/2022 reguladora del Estatuto de las personas consumidoras y usuarias"},
    ),
    "ES-PV": Regels(
        "LDCV",
        ("Ley 4/2023", "Ley 4/2022"),
        nummer=r"\d+(?:\s?(?:bis|ter|quater))?",
        namen={"LDCV": "Ley 5/2015 de Derecho Civil Vasco",
               "Ley 4/2023": "Ley 4/2023 del Estatuto de las personas consumidoras y usuarias",
               "Ley 4/2022": "Ley 4/2022 del Recurso de Casación Civil Vasco"},
    ),
    "ES-GA": Regels(
        "LDCG",
        ("Ley 2/2012", "Ley 5/2005"),
        nummer=r"\d+(?:\s?(?:bis|ter))?",
        namen={"LDCG": "Ley 2/2006 de derecho civil de Galicia",
               "Ley 2/2012": "Ley 2/2012 gallega de protección general de las personas consumidoras y usuarias",
               "Ley 5/2005": "Ley 5/2005 reguladora del recurso de casación en materia de derecho civil de Galicia"},
    ),
    "ES-IB": Regels(
        "CDCIB",
        ("Ley 8/2022", "Ley 7/2014"),
        nummer=r"\d+(?:\s?(?:bis|ter))?",
        namen={"CDCIB": "Compilación del Derecho Civil de las Illes Balears (1990)",
               "Ley 8/2022": "Ley 8/2022 de sucesión voluntaria paccionada o contractual de las Illes Balears",
               "Ley 7/2014": "Ley 7/2014 de protección de las personas consumidoras y usuarias de las Illes Balears"},
    ),
}

NAMEN = [
    ("Lietuvos Respublikos civilinio kodekso", "CK"), ("civilinio kodekso", "CK"),
    ("Lietuvos Respublikos Konstitucijos", "Konstitucija"), ("Konstitucijos", "Konstitucija"),
    ("Lietuvos Respublikos civilinio proceso kodekso", "CPK"), ("civilinio proceso kodekso", "CPK"),
    ("Lietuvos Respublikos akcinių bendrovių įstatymo", "ABĮ"), ("akcinių bendrovių įstatymo", "ABĮ"),
    ("Lietuvos Respublikos vartotojų teisių apsaugos įstatymo", "VTAL"), ("vartotojų teisių apsaugos įstatymo", "VTAL"),
    ("Latvijas Republikas Civillikuma", "CL"), ("Civillikuma", "CL"),
    ("Latvijas Republikas Satversmes", "Satversme"), ("Satversmes", "Satversme"),
    ("Komerclikuma", "KL"), ("Patērētāju tiesību aizsardzības likuma", "PTAL"), ("Civilprocesa likuma", "CPL"),
]


def _lt(tekst: str) -> str:
    """Litouwse citeerwijze: „6.263 straipsnis” en „CK 6.263 str.” → een gewone verwijzing."""
    tekst = re.sub(r"\bstr\.", " ", tekst, flags=re.I)
    return re.sub(r"\bstraipsn(?:is|io|yje|iai|ių|ius)?\b", " ", tekst, flags=re.I)


def _lv(tekst: str) -> str:
    """Letse citeerwijze: „1401. pants” → een gewone verwijzing."""
    return re.sub(r"\bpant(?:s|a|u|ā|i|iem|os)\b", " ", tekst, flags=re.I)


VOORBEWERKING = [_lt, _lv]

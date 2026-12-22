"""Inventaris van alle rechtsstelsels ter wereld (#62, golf 0): welke bron er per stelsel is, of welke niet.

Uitgangspunt: de 193 lidstaten van de VN, de twee waarnemers (Heilige Stoel, Palestina), Taiwan en Kosovo, plus de
deelstaten en gebieden met een eigen privaatrecht (Amerikaanse staten, Canadese provincies, Australische staten,
Schotland, Noord-Ierland, Hongkong, Macau, Catalonië, de Kanaaleilanden en Man). Duitse Länder en Zwitserse kantons
komen later (S-004).

Codes: de bestaande codes van Synoptikon blijven (EN voor Engeland en Wales, SC voor Schotland, QC voor Québec), de
rest volgt ISO 3166-1 of 3166-2 (`US-CA`, `GB-NIR`). Omdat SC Schotland is, krijgen de Seychellen de alfa-3-code SYC.

Status:

* `importer` — er is een importer (een regel in `register.WETTEN`); dat wordt afgeleid, niet hier ingevuld;
* `gepland` — bron gevonden, licentie en robots.txt nagekeken; er staat een issue voor;
* `geen_bron` — geen bruikbare bron; `reden` zegt waarom;
* `onbekend` — nog niet onderzocht (de meeste regels: het bronnenonderzoek gaat per golf).

Een regel wordt pas `gepland` als licentie en robots.txt bekeken zijn, net als in de registers.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import cache

STATUSSEN = ("importer", "gepland", "geen_bron", "onbekend")
SOORTEN = ("staat", "deelstaat", "gebied", "supranationaal", "internationaal")


@dataclass(frozen=True)
class Stelselbron:
    code: str
    naam: str
    soort: str = "staat"
    ouder: str | None = None
    iso: str | None = None  # ISO 3166, als die van de code afwijkt (EN → GB-ENG)
    status: str = "onbekend"
    bron: str | None = None
    reden: str | None = None


# VN-lidstaten (193), "code naam" per regel.
_VN = """
AF Afghanistan|AL Albanië|DZ Algerije|AD Andorra|AO Angola|AG Antigua en Barbuda|AR Argentinië|AM Armenië|AU Australië
AT Oostenrijk|AZ Azerbeidzjan|BS Bahama's|BH Bahrein|BD Bangladesh|BB Barbados|BY Belarus|BE België|BZ Belize|BJ Benin
BT Bhutan|BO Bolivia|BA Bosnië en Herzegovina|BW Botswana|BR Brazilië|BN Brunei|BG Bulgarije|BF Burkina Faso|BI Burundi
CV Kaapverdië|KH Cambodja|CM Kameroen|CA Canada|CF Centraal-Afrikaanse Republiek|TD Tsjaad|CL Chili|CN China
CO Colombia|KM Comoren|CG Congo-Brazzaville|CR Costa Rica|CI Ivoorkust|HR Kroatië|CU Cuba|CY Cyprus|CZ Tsjechië
KP Noord-Korea|CD Congo-Kinshasa|DK Denemarken|DJ Djibouti|DM Dominica|DO Dominicaanse Republiek|EC Ecuador|EG Egypte
SV El Salvador|GQ Equatoriaal-Guinea|ER Eritrea|EE Estland|SZ Eswatini|ET Ethiopië|FJ Fiji|FI Finland|FR Frankrijk
GA Gabon|GM Gambia|GE Georgië|DE Duitsland|GH Ghana|GR Griekenland|GD Grenada|GT Guatemala|GN Guinee|GW Guinee-Bissau
GY Guyana|HT Haïti|HN Honduras|HU Hongarije|IS IJsland|IN India|ID Indonesië|IR Iran|IQ Irak|IE Ierland|IL Israël
IT Italië|JM Jamaica|JP Japan|JO Jordanië|KZ Kazachstan|KE Kenia|KI Kiribati|KW Koeweit|KG Kirgizië|LA Laos|LV Letland
LB Libanon|LS Lesotho|LR Liberia|LY Libië|LI Liechtenstein|LT Litouwen|LU Luxemburg|MG Madagaskar|MW Malawi|MY Maleisië
MV Maldiven|ML Mali|MT Malta|MH Marshalleilanden|MR Mauritanië|MU Mauritius|MX Mexico|FM Micronesia|MC Monaco
MN Mongolië|ME Montenegro|MA Marokko|MZ Mozambique|MM Myanmar|NA Namibië|NR Nauru|NP Nepal|NL Nederland
NZ Nieuw-Zeeland|NI Nicaragua|NE Niger|NG Nigeria|MK Noord-Macedonië|NO Noorwegen|OM Oman|PK Pakistan|PW Palau
PA Panama|PG Papoea-Nieuw-Guinea|PY Paraguay|PE Peru|PH Filipijnen|PL Polen|PT Portugal|QA Qatar|KR Zuid-Korea
MD Moldavië|RO Roemenië|RU Rusland|RW Rwanda|KN Saint Kitts en Nevis|LC Saint Lucia|VC Saint Vincent en de Grenadines
WS Samoa|SM San Marino|ST Sao Tomé en Principe|SA Saoedi-Arabië|SN Senegal|RS Servië|SYC Seychellen|SL Sierra Leone
SG Singapore|SK Slowakije|SI Slovenië|SB Salomonseilanden|SO Somalië|ZA Zuid-Afrika|SS Zuid-Soedan|ES Spanje
LK Sri Lanka|SD Soedan|SR Suriname|SE Zweden|CH Zwitserland|SY Syrië|TJ Tadzjikistan|TH Thailand|TL Oost-Timor|TG Togo
TO Tonga|TT Trinidad en Tobago|TN Tunesië|TR Turkije|TM Turkmenistan|TV Tuvalu|UG Oeganda|UA Oekraïne
AE Verenigde Arabische Emiraten|GB Verenigd Koninkrijk|TZ Tanzania|US Verenigde Staten|UY Uruguay|UZ Oezbekistan
VU Vanuatu|VE Venezuela|VN Vietnam|YE Jemen|ZM Zambia|ZW Zimbabwe
"""

# Waarnemers bij de VN en staten buiten de VN.
_OVERIGE_STATEN = "VA Heilige Stoel (Vaticaanstad)|PS Palestina|TW Taiwan|XK Kosovo"

_US = """
AL Alabama|AK Alaska|AZ Arizona|AR Arkansas|CA Californië|CO Colorado|CT Connecticut|DE Delaware|FL Florida|GA Georgia
HI Hawaï|ID Idaho|IL Illinois|IN Indiana|IA Iowa|KS Kansas|KY Kentucky|LA Louisiana|ME Maine|MD Maryland
MA Massachusetts|MI Michigan|MN Minnesota|MS Mississippi|MO Missouri|MT Montana|NE Nebraska|NV Nevada|NH New Hampshire
NJ New Jersey|NM New Mexico|NY New York|NC North Carolina|ND North Dakota|OH Ohio|OK Oklahoma|OR Oregon|PA Pennsylvania
RI Rhode Island|SC South Carolina|SD South Dakota|TN Tennessee|TX Texas|UT Utah|VT Vermont|VA Virginia|WA Washington
WV West Virginia|WI Wisconsin|WY Wyoming|DC District of Columbia
"""
_CA = ("AB Alberta|BC British Columbia|MB Manitoba|NB New Brunswick|NL Newfoundland en Labrador|NS Nova Scotia|"
       "ON Ontario|PE Prince Edward Island|SK Saskatchewan|NT Northwest Territories|NU Nunavut|YT Yukon")
_AU = ("NSW New South Wales|VIC Victoria|QLD Queensland|SA South Australia|WA Western Australia|TAS Tasmanië|"
       "ACT Australian Capital Territory|NT Northern Territory")


def _regels(tekst: str) -> list[tuple[str, str]]:
    return [tuple(d.strip().split(" ", 1)) for d in tekst.replace("\n", "|").split("|") if d.strip()]


def _deel(ouder: str, tekst: str) -> list[Stelselbron]:
    return [Stelselbron(f"{ouder}-{c}", n, "deelstaat", ouder) for c, n in _regels(tekst)]


_GOLF_1 = "golf 1 van #62; bron nog na te kijken"

# Wat over een regel bekend is; de rest van de regel komt uit de lijsten hierboven.
_BEKEND: dict[str, dict] = {
    "SYC": {"iso": "SC"},
    "EU": {"status": "importer", "bron": "EUR-Lex en Cellar"},
    "AT": {"bron": "RIS (ris.bka.gv.at)"},
    "GB": {"reden": "privaatrecht per deelgebied: EN, SC en GB-NIR"},
    "EN": {"bron": "legislation.gov.uk (Atom-feed ukpga)"},
    "SC": {"bron": "legislation.gov.uk (Atom-feed asp)"},
    "GB-NIR": {"bron": "legislation.gov.uk (Atom-feeds nia en nisi)"},
    "US": {"status": "gepland", "bron": "US Code (uscode.house.gov)", "reden": f"{_GOLF_1} (#74)"},
    "AU": {"status": "gepland", "reden": f"{_GOLF_1} (#73)"},
    "NZ": {"status": "importer", "bron": "New Zealand Legislation (legislation.govt.nz): PCO-XML en API",
           "reden": "open XML per wet; de API voor het register vraagt een sleutel"},
    "PL": {"status": "gepland", "bron": "ISAP / ELI-API van de Sejm"},
    "BG": {"status": "importer", "bron": "Държавен вестник (dv.parliament.bg, oorspronkelijke publicaties)",
           "reden": "alleen КМЧП (DV 42/2005) als bruikbare HTML-kernwet; de overige kernwetten ontbreken, zijn scans of hebben latere wijzigingen zonder consolidatie; geen geldende-wettenlijst (21-12-2026)"},
    "HR": {"status": "importer", "bron": "Narodne novine (narodne-novine.nn.hr, ELI-HTML)",
           "reden": "oorspronkelijke publicaties en oudere pročišćeni tekstovi, niet actueel geconsolideerd; latere wijzigingen niet verwerkt en geen machineleesbare geldende-wettenlijst (21-12-2026)"},
    "SK": {"status": "importer", "bron": "Slov-Lex (static.slov-lex.sk, geconsolideerde HTML)",
           "reden": "geen compacte lijst van alleen geldende wetten; dekking daarom als eigen selectie, niet het volledige wettenregister (21-12-2026)"},
    "SI": {"status": "geen_bron", "bron": "Pravno-informacijski sistem (pisrs.si)",
           "reden": "pisrs.si gaf HTTP 407 Proxy Authentication Required op robots.txt en een gewone wettekst (21-12-2026); geen omweg om deze blokkade"},
    "LI": {"bron": "gesetze.li (Lilex, konsolidiertes Recht)"},
    "MT": {"bron": "Legislation Malta (legislation.mt, ELI-pdf en sitemap)",
           "reden": "Engelse geconsolideerde tekst; de ELI-FAQ biedt nog geen html/xml (21-12-2026)"},
    "CZ": {"bron": "e-Sbírka (opendata.eselpoint.gov.cz, versie- en fragmentdata via SPARQL)"},
    "HU": {"status": "gepland", "reden": f"{_GOLF_1} (#72)"},
    "RO": {"bron": "Portal Legislativ (legislatie.just.ro)"},
    "EE": {"bron": "Riigi Teataja (riigiteataja.ee, geconsolideerde XML)"},
    "LU": {"bron": "Legilux (legilux.public.lu, Akoma Ntoso-XML)"},
    "CL": {"bron": "LeyChile (www.bcn.cl)"},
    "BR": {"bron": "Normas.leg.br (SIGEN-catalogus)"},
    "QC": {"bron": "Données Québec (lois codifiées)"},
    "TR": {"bron": "Mevzuat Bilgi Sistemi (mevzuat.gov.tr)"},
    "IE": {"status": "importer", "bron": "electronic Irish Statute Book (irishstatutebook.ie, ELI-XML)",
           "reden": "kernwetten als oorspronkelijke tekst; de Revised Acts (LRC, geconsolideerd) zijn niet gebruikt; dekking tegen de Classified List of In-Force Legislation"},
    "DK": {"bron": "Retsinformation (retsinformation.dk, ELI)"},
    "LT": {"bron": "Teisės aktų registras via data.gov.lt (CC BY 4.0)"},
    "LV": {"bron": "likumi.lv (Latvijas Vēstnesis)"},
    "ZA": {"bron": "justice.gov.za: geconsolideerde pdf's",
           "reden": "vijf kernwetten; Consumer Protection, Electronic Communications and Transactions en Children's Act ontbreken op de Justice-index (17-12-2026)"},
    "KZ": {"status": "geen_bron", "bron": "adilet.zan.kz",
           "reden": "adilet.zan.kz laadt de wettekst via een API die robots.txt uitsluit; vanaf de server ook geen verbinding (17-12-2026)"},
    "CN": {"status": "geen_bron", "bron": "flk.npc.gov.cn (国家法律法规数据库)",
           "reden": "robots.txt van flk.npc.gov.cn verbiedt elke geautomatiseerde toegang (Disallow: /, 17-12-2026)"},
    "AE": {"status": "geen_bron", "bron": "uaelegislation.gov.ae",
           "reden": "uaelegislation.gov.ae blokkeert geautomatiseerde toegang via Cloudflare (403, 17-12-2026)"},
    "ID": {"status": "importer", "bron": "JDIH Setneg (salinan, niet geconsolideerd)",
           "reden": "UUD 1945, het oude BW en UU 37/2004 ontbreken in het register (17-12-2026); UU 40/2007 en UU 27/2022 hebben een beschadigde tekstlaag"},
    "CY": {"status": "geen_bron", "bron": "cylaw.org",
           "reden": "cylaw.org blokkeert geautomatiseerde toegang met een Cloudflare-challenge (403 op de site en terms.html, 18-12-2026); robots.txt en de voorwaarden verbieden crawlen en hergebruik zonder schriftelijke toestemming"},
    "IS": {"status": "geen_bron", "bron": "althingi.is",
           "reden": "althingi.is blokkeert geautomatiseerde toegang met een Cloudflare-challenge (403 op robots.txt en de site, 18-12-2026)"},
    "RU": {"status": "geen_bron", "bron": "pravo.gov.ru",
           "reden": "pravo.gov.ru weigert verbindingen van buiten Rusland"},
    "SA": {"status": "geen_bron", "bron": "laws.boe.gov.sa",
           "reden": "laws.boe.gov.sa geeft vanaf de server een time-out op de verbinding (21-12-2026)"},
    "JO": {"status": "geen_bron", "bron": "lob.gov.jo",
           "reden": "lob.gov.jo geeft vanaf de server een time-out op de verbinding (21-12-2026)"},
    "KW": {"status": "geen_bron", "bron": "e.gov.kw",
           "reden": "de bron e.gov.kw is niet te bereiken: de hostnaam lost niet op; een andere officiële bron is nog niet gevonden (21-12-2026)"},
    "BH": {"status": "geen_bron", "bron": "legalaffairs.gov.bh",
           "reden": "legalaffairs.gov.bh biedt een TLS-certificaat dat niet bij de hostnaam hoort; verbinden zonder controle doen we niet (21-12-2026)"},
    "MK": {"status": "geen_bron", "bron": "slvesnik.com.mk",
           "reden": "slvesnik.com.mk heeft een TLS-certificaatketen die vanaf de server niet te verifiëren is (21-12-2026)"},
    "QA": {"status": "gepland", "bron": "Al Meezan (almeezan.qa)",
           "reden": "bereikbaar, robots.txt staat alles toe en de sitemap noemt de wetten (/legislations/<soort>/<jaar>/<nummer>/general); de site is een JavaScript-app waarvan de data-API niet in de pagina of runtime-config staat; importer volgt zodra die API gevonden is (22-12-2026)"},
    "OM": {"status": "gepland", "bron": "Ministerie van Juridische Zaken (mjla.gov.om)",
           "reden": "bereikbaar; robots.txt sluit alleen /search en /statistics uit; de sitemap noemt 666 wetten (/legislation/1/show/<id>) en de inhoud is onder de Open Government Licence – Oman; de wettekst zelf staat per wet als pdf (/images/legislation/file/Book<n>.pdf), niet als HTML; importer via pdf-extractie volgt (22-12-2026)"},
    "LB": {"status": "gepland", "bron": "Legiliban (legiliban.ul.edu.lb, Libanese Universiteit)",
           "reden": "legallaw.ul.edu.lb verwijst door naar legiliban.ul.edu.lb; robots.txt 'Disallow:' (alles toegestaan) met sitemap; wetten als HTML op Law.aspx?lawId=<id>&language=ar met zoekveld per artikel; artikelstructuur en ids van de kernwetten (Code des obligations et des contrats, strafwetboek, burgerlijke rechtsvordering, handelswetboek) nog uit te werken; licentie niet gevonden (22-12-2026)"},
    "RS": {"status": "geen_bron", "bron": "Službeni glasnik (slglasnik.info)",
           "reden": "slglasnik.info noemt zichzelf een onafhankelijk informatieportaal, geen officiële uitgave van het Službeni glasnik; paragraf.rs is commercieel; een open officiële bron voor de geldende wetteksten is niet gevonden (22-12-2026)"},
    "BA": {"status": "gepland", "bron": "Službeni list BiH (sluzbenilist.ba)",
           "reden": "bereikbaar, geen robots.txt; voorwaarden en structuur (entiteiten FBiH, RS en Brčko) nog na te kijken (21-12-2026)"},
    "ME": {"status": "gepland", "bron": "Službeni list Crne Gore (sluzbenilist.me)",
           "reden": "bereikbaar, robots.txt staat alles toe (Content-Signal ai-train=no, use=reference); gebruik als referentie, niet voor training; importer nog niet gebouwd (21-12-2026)"},
    "AL": {"status": "gepland", "bron": "Fletorja Zyrtare (qbz.gov.al)",
           "reden": "bereikbaar maar een JavaScript-app zonder robots.txt; de API erachter moet nog gevonden worden (21-12-2026)"},
    "UA": {"status": "geen_bron", "bron": "zakon.rada.gov.ua en data.rada.gov.ua (open data)",
           "reden": "zakon.rada.gov.ua antwoordt aan clients zonder browser met een AWS WAF-challenge (HTTP 202, leeg, 20-12-2026); de open-datapoort data.rada.gov.ua geeft HTTP 429 en zijn robots.txt laat alleen enkele zoekmachines toe (20-12-2026)"},
    "MD": {"status": "geen_bron", "bron": "legis.md",
           "reden": "legis.md blokkeert geautomatiseerde toegang via Cloudflare (403, ook voor robots.txt; 20-12-2026)"},
    "AZ": {"status": "geen_bron", "bron": "e-qanun.az",
           "reden": "e-qanun.az is vanaf de server niet bereikbaar (geen verbinding, 20-12-2026)"},
    "AM": {"status": "geen_bron", "bron": "arlis.am",
           "reden": "arlis.am is een JavaScript-toepassing zonder robots.txt (404) en zonder gedocumenteerde open interface of licentie voor de wetteksten; zonder die voorwaarden geen bulkimport (20-12-2026)"},
    "GE": {"status": "importer", "bron": "Matsne (matsne.gov.ge, Wetgevingsblad van Georgië)",
           "reden": "bereikbaar; robots.txt: Crawl-delay 10, /ka/document/view/<id> toegestaan; geconsolideerde HTML per document: Constitutie (30346), Burgerlijk Wetboek (31702, 1604 artikelen), Strafwetboek (16426), Burgerlijk Proceswetboek (29962) en Algemeen Administratief Wetboek (16270); geen expliciete hergebruiklicentie op de site gevonden (22-12-2026)"},
    "PH": {"status": "importer", "bron": "The Lawphil Project (lawphil.net, Arellano Law Foundation)",
           "reden": "bereikbaar, geen robots.txt (404); wetten als HTML-pagina's: Grondwet 1987 (consti/cons1987.html), Civil Code (RA 386), Revised Penal Code (Act 3815) en Revised Corporation Code (RA 11232); licentie CC BY-NC 4.0 (niet-commercieel, naamsvermelding), dus alleen voor Pieters eigen niet-commerciële gebruik; een verzoek per seconde (22-12-2026)"},
    "MY": {"status": "geen_bron", "bron": "Malaysia Federal Legislation (lom.agc.gov.my)",
           "reden": "robots.txt geeft HTTP 500; de wetten staan niet als vaste HTML-URL per Act maar achter processFile.php met ondertekende tokens in de URL (pdf's), zonder gevonden licentie of gebruiksvoorwaarden voor hergebruik; geen bulkimport zonder die voorwaarden (22-12-2026)"},
    "TH": {"status": "geen_bron", "bron": "krisdika.go.th (Raad van State)",
           "reden": "krisdika.go.th biedt een zelfondertekend TLS-certificaat; verbinden zonder controle doen we niet (21-12-2026)"},
    "VN": {"status": "geen_bron", "bron": "vbpl.vn",
           "reden": "vbpl.vn blokkeert de server (HTTP 403 op robots.txt, blokkadepagina met IP-melding); geen omweg om deze blokkade (21-12-2026)"},
    "PK": {"status": "geen_bron", "bron": "pakistancode.gov.pk",
           "reden": "pakistancode.gov.pk heeft een TLS-certificaatketen die vanaf de server niet te verifiëren is (geen uitgever gevonden); verbinden zonder controle doen we niet (21-12-2026)"},
    "LK": {"status": "geen_bron", "bron": "lawnet.gov.lk",
           "reden": "het TLS-certificaat van www.lawnet.gov.lk hoort niet bij de hostnaam; verbinden zonder controle doen we niet (21-12-2026)"},
    "BD": {"status": "geen_bron", "bron": "Bangladesh Laws (bdlaws.minlaw.gov.bd)",
           "reden": "bereikbaar (HTTP 200) met pagina's per wet (act-details-<id>.html, UTF-16); robots.txt bestaat niet (404-pagina); voorwaarden: alleen 'Copyright 2019, Legislative and Parliamentary Affairs Division, Ministry of Law, Justice and Parliamentary Affairs', geen licentie voor hergebruik; zonder licentie geen bulkimport (22-12-2026)"},
    "MX": {"status": "geen_bron", "bron": "Cámara de Diputados (diputados.gob.mx)",
           "reden": "www.diputados.gob.mx geeft vanaf de server een time-out op de verbinding (21-12-2026)"},
    "AR": {"status": "geen_bron", "bron": "InfoLEG (infoleg.gob.ar)",
           "reden": "bereikbaar (robots.txt 404), maar de gebruiksvoorwaarden van InfoLEG beperken hergebruik tot eigen studie (Ley 11.723; eerdere review van #211, hier niet opnieuw geverifieerd); geen bulkimport (21-12-2026)"},
    "CO": {"status": "geen_bron", "bron": "Secretaría del Senado (secretariasenado.gov.co)",
           "reden": "www.secretariasenado.gov.co geeft vanaf de server een time-out op de verbinding (21-12-2026)"},
    "UY": {"status": "importer", "bron": "IMPO (impo.com.uy/bases)",
           "reden": "bereikbaar; robots.txt met Crawl-delay 10 laat /bases/constitucion toe; alleen de Constitución van 1967 is open HTML (332 artikelen); de Código Civil staat er niet als open tekst (verkoopfolder) en de voorwaarden zijn 'alle rechten voorbehouden' (22-12-2026)"},
    "UZ": {"status": "importer", "bron": "lex.uz (Nationale database van wetgeving)",
           "reden": "bereikbaar; robots.txt geeft een 302 naar een 404-pagina (geen beperkingen); de Konstitutsiya van 2023 (document 6445145, 155 artikelen) staat als HTML; de overige kernwetten zijn niet als aparte stap uitgewerkt (22-12-2026)"},
    "KG": {"status": "gepland", "bron": "Centrale gegevensbank van wetgeving (cbd.minjust.gov.kg)",
           "reden": "bereikbaar; robots.txt 'Disallow:' (alles toegestaan) met sitemap; de site is een JavaScript-app, de tekst moet via de API van de site; importer volgt (22-12-2026)"},
    "MN": {"status": "gepland", "bron": "Эрх зүйн мэдээллийн нэгдсэн систем (legalinfo.mn)",
           "reden": "bereikbaar; robots.txt geeft 404 (geen beperkingen); wetten staan als HTML onder /mn/law/{id}; importer volgt (22-12-2026)"},
    "TJ": {"status": "geen_bron", "bron": "Adliya (adlia.tj, mmk.tj, adilet.tj)",
           "reden": "adlia.tj geeft HTTP 404 en mmk.tj en adilet.tj geven een time-out op de verbinding; geen bruikbare tekstbron bereikbaar (22-12-2026)"},
    "NP": {"status": "geen_bron", "bron": "Nepal Law Commission (lawcommission.gov.np)",
           "reden": "lawcommission.gov.np geeft vanaf de server een time-out op de verbinding; robots.txt niet op te halen (22-12-2026)"},
    "KH": {"status": "geen_bron", "bron": "Cambodian Legal Information System (cambodiancis.com)",
           "reden": "www.cambodiancis.com geeft vanaf de server een time-out op de verbinding; geen andere officiële open bron voor de wetteksten gevonden (22-12-2026)"},
    "SN": {"status": "importer", "bron": "Primature du Sénégal (primature.sn)",
           "reden": "bereikbaar; robots.txt sluit alleen /core/, /profiles/, /admin/, /search/ e.d. uit; de Constitution (2001, met herzieningen) staat als HTML met 108 artikelen onder /publications/lois-et-reglements/; de overige kernwetten niet als bruikbare open HTML gevonden (22-12-2026)"},
    "PY": {"status": "geen_bron", "bron": "BACN (bacn.gov.py)",
           "reden": "www.bacn.gov.py geeft vanaf de server een time-out op de verbinding (robots.txt en startpagina; 22-12-2026)"},
    "BO": {"status": "geen_bron", "bron": "Gaceta Oficial de Bolivia (gacetaoficialdebolivia.gob.bo)",
           "reden": "gacetaoficialdebolivia.gob.bo en www.gacetaoficial.gob.bo zijn vanaf de server niet te herleiden (DNS-fout; 22-12-2026)"},
    "EC": {"status": "geen_bron", "bron": "Registro Oficial (registroficial.gob.ec)",
           "reden": "bereikbaar (robots.txt laat alles behalve /wp-admin toe), maar een WordPress-site met losse uitgaven van het Registro Oficial: geen geconsolideerde wetteksten of vaste tekst-URL's per wet gevonden; Lexis-bronnen zijn betaald (niet geverifieerd, 22-12-2026)"},
    "VE": {"status": "geen_bron", "bron": "Gaceta Oficial (gacetaoficial.gob.ve, tsj.gob.ve)",
           "reden": "gacetaoficial.gob.ve geeft een DNS-fout en www.tsj.gob.ve een time-out vanaf de server (22-12-2026)"},
    "CR": {"status": "importer", "bron": "SINALEVI (Procuraduría General de la República, sinalevi.go.cr)",
           "reden": "bereikbaar, robots.txt 404; de pagina haalt de tekst met een POST op /ResultadosNormativa/_CargarTextoCompleto (idFichaNorma, versie), een vaste URL per norm bestaat niet; geldende tekst als HTML in JSON: Constitución Política (norm 871, 197 artikelen) en Código Civil (norm 15437, ca. 1400 artikelen); Código de Comercio en Ley 7472 niet gevonden omdat de zoekfunctie een HTTP 500 geeft (22-12-2026)"},
    "JE": {"status": "importer", "bron": "Jersey Legal Information Board (jerseylaw.je, Current Laws)",
           "reden": "bereikbaar; robots.txt staat /laws/current/ en /_api/ toe (geen crawl-delay); de Current Laws vallen onder de Open States Assembly Licence (OSAL-J) v1; geconsolideerde HTML per Law en zoek-API voor de lijst; 15 kernwetten, waaronder States of Jersey Law 2005, Wills and Successions 1993, Companies 1991, Criminal Offences 2009 en Civil Proceedings 1956 (22-12-2026)"},
    "MO": {"status": "geen_bron", "bron": "Boletim Oficial (www.bo.dsaj.gov.mo)",
           "reden": "www.bo.dsaj.gov.mo geeft op wettekstpaden (/, /pt/lei/1999/48/, /cn/legis/… en /search) HTTP 403 'Denied by custom_acl' vanaf de server; legislacao.gov.mo en io.gov.mo lossen niet op en www.dsaj.gov.mo geeft een Aliyun WAF-challenge (22-12-2026)"},
    "GG": {"status": "geen_bron", "bron": "Guernsey Legal Resources (www.guernseylegalresources.gg)",
           "reden": "www.guernseylegalresources.gg blokkeert geautomatiseerde toegang via Cloudflare (403-challenge, ook voor robots.txt; 22-12-2026); www.gov.gg verwijst voor wetten door naar guernseylawofficers.gg zonder wetteksten (22-12-2026)"},
    "IM": {"status": "geen_bron", "bron": "Isle of Man legislation (legislation.gov.im)",
           "reden": "legislation.gov.im antwoordt met een captcha-challenge (HTTP 202, sg-captcha, ook voor robots.txt); www.legislation.gov.im geeft een connection reset en www.tynwald.org.im HTTP 403 (22-12-2026)"},
    "CI": {"status": "geen_bron", "bron": "Gouvernement ivoirien (www.gouv.ci, justice.gouv.ci)",
           "reden": "www.gouv.ci/publications/documents/Codes geeft een pagina zonder document- of pdf-links; justice.gouv.ci heeft een rubriek lois-et-ordonnances zonder bruikbare documentlinks; sgg.gouv.ci (Journal officiel) heeft een verlopen TLS-certificaat; geen bruikbare tekstbron gevonden (22-12-2026)"},
    "CM": {"status": "geen_bron", "bron": "Présidence de la République du Cameroun (prc.cm), ministère de la Justice (minjustice.cm)",
           "reden": "prc.cm geeft de grondwet alleen als preambule-HTML zonder artikelen; de wetteksten staan als scans zonder tekstlaag (bijv. 24,6 MB, 35 tekens) en minjustice.cm meldt 'PDF à venir'; geen tekstimport zonder OCR (22-12-2026)"},
    "DZ": {"status": "geen_bron", "bron": "Journal officiel (joradp.dz)",
           "reden": "www.joradp.dz resolvet, maar de TCP-verbinding blijft hangen (meer dan 40 s op poort 80 en https); robots.txt niet op te halen (404/403, 22-12-2026)"},
    "TN": {"status": "geen_bron", "bron": "Législation tunisienne (www.legislation.tn), IORT (www.iort.gov.tn)",
           "reden": "www.legislation.tn geeft HTTP 503 (tijdelijk overbelast of in onderhoud), ook op robots.txt; iort.gov.tn heeft geen DNS en www.iort.gov.tn (alleen http) stuurt door naar een WebDev 12 JavaScript-app zonder vaste tekst-URL's per wet; robots.txt 404 (22-12-2026)"},
    "OHADA": {"status": "geen_bron", "bron": "OHADA (www.ohada.org, biblio.ohada.org)",
              "reden": "ohada.com heeft robots.txt Disallow: /; www.ohada.org geeft alleen beschrijvingen met links naar biblio.ohada.org; de Actes uniformes staan daar als scans zonder tekstlaag (Crawl-delay 30); geen tekstimport zonder OCR (22-12-2026)"},
    "PE": {"status": "geen_bron", "bron": "SPIJ (spij.minjus.gob.pe) en El Peruano",
           "reden": "spij.minjus.gob.pe geeft vanaf de server een time-out; elperuano.pe sluit /NormasElperuano/ uit in robots.txt; leyes.congreso.gob.pe is een archief van historische wetten (ASP.NET-formulieren) zonder geldende, geconsolideerde teksten (22-12-2026)"},
    "GT": {"status": "geen_bron", "bron": "Congreso de la República (congreso.gob.gt)",
           "reden": "www.congreso.gob.gt antwoordt vanaf de server met 403 (Incapsula-bescherming); geen omweg (22-12-2026)"},
    "HN": {"status": "geen_bron", "bron": "Poder Judicial / La Gaceta (poderjudicial.gob.hn)",
           "reden": "www.poderjudicial.gob.hn en www.cgr.gob.hn geven vanaf de server een time-out of een Incapsula-blokkade; geen omweg (22-12-2026)"},
    "SV": {"status": "geen_bron", "bron": "Asamblea Legislativa (asamblea.gob.sv)",
           "reden": "www.asamblea.gob.sv geeft vanaf de server een time-out of een Incapsula-blokkade en www.diariooficial.gob.sv antwoordt met 403; geen omweg (22-12-2026)"},
    "NI": {"status": "geen_bron", "bron": "La Gaceta / Asamblea Nacional (asamblea.gob.ni)",
           "reden": "www.asamblea.gob.ni is bereikbaar (robots.txt 404), maar legislacion.asamblea.gob.ni geeft 404 en er is geen vaste tekst-URL per wet gevonden; niet uitputtend onderzocht (22-12-2026)"},
    "PA": {"status": "geen_bron", "bron": "Gaceta Oficial (gacetaoficial.gob.pa) en Asamblea Nacional",
           "reden": "www.gacetaoficial.gob.pa antwoordt vanaf de server met een Incapsula-uitdaging (ook op robots.txt) en www.asamblea.gob.pa geeft een time-out; geen omweg (22-12-2026)"},
    "DO": {"status": "geen_bron", "bron": "Consultoría Jurídica del Poder Ejecutivo (consultoria.gov.do)",
           "reden": "bereikbaar (robots.txt laat alles toe behalve het dashboard), maar de pagina's met constituties en wetgeving (/consultas?tab=…) zijn een JavaScript-app (Next.js) zonder gevonden vaste tekst-URL of open data; voorwaarden niet nagekeken (22-12-2026)"},
    "CU": {"status": "geen_bron", "bron": "Gaceta Oficial de la República de Cuba (gacetaoficial.gob.cu)",
           "reden": "www.gacetaoficial.gob.cu antwoordt vanaf de server met 403 (ook op robots.txt) (22-12-2026)"},
    "HT": {"status": "geen_bron", "bron": "Le Moniteur (lemoniteur.ht)",
           "reden": "www.lemoniteur.ht geeft vanaf de server een time-out of 403 (22-12-2026)"},
    "RVE": {"status": "geen_bron", "bron": "coe.int Treaty Office (CETS)",
            "reden": "coe.int en rm.coe.int weigeren geautomatiseerde verzoeken (Cloudflare, 403; 17-12-2026); verdragen voor NL via de BWBV-reeks (#78)"},
    "US-DE": {"bron": "Delaware Code (delcode.delaware.gov)",
              "reden": "robots.txt bestaat niet (404); statische HTML per hoofdstuk; kern: DGCL, UCC-artikelen 1, 2, 2A en 9, LLC- en LP-wet (21-12-2026)"},
    "US-FL": {"bron": "Florida Statutes (flsenate.gov/Laws)",
              "reden": "robots.txt staat /Laws/ toe met Crawl-delay 10 (/api/ verboden, niet gebruikt); HTML per hoofdstuk; kern: chapters 95, 501, 605, 607, 671, 672, 679, 687 en 768 (21-12-2026)"},
    "US-PA": {"bron": "Pennsylvania Consolidated Statutes (palegis.us/statutes/consolidated)",
              "reden": "robots.txt staat /statutes/ toe met Crawl-delay 5; één HTML per titel; kern: Title 13 (Commercial Code), 15 (Corporations) en 42 (Judiciary and Judicial Procedure; 22-12-2026)"},
    "US-WA": {"status": "geen_bron", "bron": "Revised Code of Washington (app.leg.wa.gov/RCW)",
              "reden": "app.leg.wa.gov/robots.txt geeft 403 (`Forbidden`) terwijl de RCW-pagina's wel laden: de crawlregels zijn dus niet te lezen en een omweg is niet toegestaan; de pagina's zijn ook per sectie, zonder bulkbestand (22-12-2026)"},
    "US-OR": {"status": "geen_bron", "bron": "Oregon Revised Statutes (oregonlegislature.gov/bills_laws/ors)",
              "reden": "www.oregonlegislature.gov geeft vanaf de server een time-out (robots.txt en ors072.html, 25 s; 22-12-2026); geen andere officiële tekstbron gevonden"},
    "US-IL": {"status": "geen_bron", "bron": "Illinois Compiled Statutes (ilga.gov/legislation/ilcs)",
              "reden": "www.ilga.gov geeft vanaf de server een time-out (robots.txt en ilcs3.asp, 25 s; 22-12-2026); geen andere officiële tekstbron gevonden"},
    "US-OH": {"status": "geen_bron", "bron": "Ohio Revised Code (codes.ohio.gov)",
              "reden": "codes.ohio.gov geeft vanaf de server een time-out (robots.txt en chapter-1301, 25 s; 22-12-2026); geen andere officiële tekstbron gevonden"},
    "US-MA": {"status": "geen_bron", "bron": "Massachusetts General Laws (malegislature.gov/Laws/GeneralLaws)",
              "reden": "malegislature.gov geeft vanaf de server een time-out (robots.txt en Chapter106, 25 s; 22-12-2026); geen andere officiële tekstbron gevonden"},
    "US-NY": {"status": "geen_bron", "bron": "nysenate.gov (open legislation)",
              "reden": "nysenate.gov geeft een Cloudflare-controle (403, ook voor robots.txt; 21-12-2026) en de open legislation API vraagt een sleutel; geen sleutels of omwegen toegestaan"},
    "US-TX": {"status": "geen_bron", "bron": "statutes.capitol.texas.gov",
              "reden": "alleen een JavaScript-app: elk pad (ook /Docs/BC/htm/BC.1.htm en /robots.txt) geeft dezelfde app-shell en er is geen vaste tekst-URL of API gevonden (21-12-2026)"},
    "CA-BC": {"status": "geen_bron", "bron": "BC Laws (bclaws.gov.bc.ca)",
              "reden": "robots.txt (21-12-2026): `User-agent: *` / `Disallow: /`, alleen Googlebot en Bingbot toegestaan; geen omweg"},
    # Caraïbisch Gemenebest, golf 6 (#230): bereikbaarheid, robots.txt en pagina-structuur nagekeken
    "BB": {"status": "geen_bron", "bron": "Barbados Parliament Statutes Online (barbadosparliament-laws.com)",
          "reden": "robots.txt van barbadosparliament-laws.com: `User-agent: *` / `Disallow: /`, alleen Claude-User en Claude-SearchBot toegestaan; een importer is geen van beide, dus geen omweg; barbadosparliament.com verwijst alleen daarheen (22-12-2026)"},
    "BZ": {"status": "geen_bron", "bron": "Laws of Belize (belizelaw.org)",
          "reden": "belizelaw.org is een geparkeerd domein (doorverwijzing naar /lander, geen wetteksten); geen andere officiële tekstbron gevonden (22-12-2026)"},
    "SR": {"status": "geen_bron", "bron": "Staatsblad van Suriname (dekretnet.sr, suriname.gov.sr)",
          "reden": "dekretnet.sr en suriname.gov.sr lossen niet op (geen verbinding vanaf de server); geen andere officiële tekstbron gevonden (22-12-2026)"},
    "LC": {"status": "geen_bron", "bron": "Government of Saint Lucia (www.laws.gov.lc)",
          "reden": "www.laws.gov.lc lost niet op en eccourts.org biedt alleen een JavaScript-pagina zonder vaste tekst-URL's per wet (22-12-2026)"},
    "VC": {"status": "geen_bron", "bron": "Saint Vincent legislation (legislation.gov.vc)",
          "reden": "legislation.gov.vc lost niet op en er is geen andere officiële tekstbron gevonden (22-12-2026)"},
    "DM": {"status": "geen_bron", "bron": "Commonwealth of Dominica (laws.gov.dm, dominica.gov.dm)",
          "reden": "laws.gov.dm lost niet op; www.dominica.gov.dm/laws geeft een lege pagina zonder wetteksten (22-12-2026)"},
    "JM": {"status": "gepland", "bron": "Jamaica Parliament (japarliament.gov.jm)",
          "reden": "laws.moj.gov.jm geeft geen verbinding; japarliament.gov.jm is bereikbaar (Joomla; robots.txt verbiedt alleen systeemmappen onder /japarlia/) maar de pdf-paden per Act zijn nog niet gevonden; importer nog niet gebouwd (22-12-2026)"},
    "BS": {"status": "gepland", "bron": "Bahamas Laws Online (laws.bahamas.gov.bs/cms)",
          "reden": "bereikbaar; robots.txt verbiedt alleen systeemmappen (/cms/administrator/, /cms/media/ e.d.), niet /cms/images/LEGISLATION/; één pdf per Act met tekstlaag (PRINCIPAL/<jaar>/<jaar>-<nr>/…pdf) via de alfabetische lijst onder /cms/legislation/acts_only/; de lijst is gepagineerd en de pdf-opmaak moet nog uitgezocht; importer nog niet gebouwd (22-12-2026)"},
    "GY": {"status": "gepland", "bron": "Parliament of Guyana (parliament.gov.gy)",
          "reden": "bereikbaar (robots.txt bestaat niet); de Grondwet staat als pdf op parliament.gov.gy; losse Acts onder www.parliament.gov.gy/documents/acts/ geven HTTP 403 vanaf de server en bevatten alleen nieuwe Acts, geen geconsolideerde teksten; importer nog niet gebouwd (22-12-2026)"},
    "AG": {"status": "gepland", "bron": "Laws of Antigua and Barbuda (laws.gov.ag)",
          "reden": "bereikbaar (WordPress; robots.txt verbiedt alleen /wp-admin/), alfabetische lijst op /laws/alphabetical/ en per cap; de bestandsstructuur per wet moet nog uitgezocht; importer nog niet gebouwd (22-12-2026)"},
    "TT": {"status": "gepland", "bron": "Digital Legislative Library (laws.gov.tt)",
          "reden": "laws.gov.tt gaf HTTP 503 (ook op robots.txt) onder /ttdll-web2/, de wortelpagina laadt wel; opnieuw proberen en robots.txt lezen vóór een importer (22-12-2026)"},
    # Zuidelijk en noordoostelijk Afrika, golf 6 (#231): bereikbaarheid, robots.txt en voorwaarden nagekeken
    "MW": {"status": "geen_bron", "bron": "MalawiLII (malawilii.org)",
          "reden": "robots.txt van malawilii.org: `Content-Signal: search=yes,ai-train=no,use=reference` met expliciet voorbehoud (EU-richtlijn 2019/790 art. 4), ClaudeBot en Claude-Web uitgesloten; wetteksten per AKN-pad geven HTTP 403 zonder browser; geen omweg (22-12-2026)"},
    "ZW": {"status": "geen_bron", "bron": "ZimLII (zimlii.org)",
          "reden": "robots.txt van zimlii.org: `Content-Signal: search=yes,ai-train=no,use=reference` met expliciet voorbehoud (EU-richtlijn 2019/790 art. 4), ClaudeBot en Claude-Web uitgesloten; wetteksten per AKN-pad geven HTTP 403 zonder browser; geen omweg (22-12-2026)"},
    "NA": {"status": "geen_bron", "bron": "NamibLII (namiblii.org)",
          "reden": "robots.txt van namiblii.org: `Content-Signal: search=yes,ai-train=no,use=reference` met expliciet voorbehoud (EU-richtlijn 2019/790 art. 4), ClaudeBot en Claude-Web uitgesloten; wetteksten per AKN-pad geven HTTP 403 zonder browser; geen omweg (22-12-2026)"},
    "LS": {"status": "geen_bron", "bron": "LesLII (lesotholii.org)",
          "reden": "robots.txt van lesotholii.org: `Content-Signal: search=yes,ai-train=no,use=reference` met expliciet voorbehoud (EU-richtlijn 2019/790 art. 4), ClaudeBot en Claude-Web uitgesloten; wetteksten per AKN-pad geven HTTP 403 zonder browser; geen omweg (22-12-2026)"},
    "SYC": {"status": "geen_bron", "bron": "SeyLII (seylii.org)",
          "reden": "robots.txt van seylii.org: `Content-Signal: search=yes,ai-train=no,use=reference` met expliciet voorbehoud (EU-richtlijn 2019/790 art. 4), ClaudeBot en Claude-Web uitgesloten; wetteksten per AKN-pad geven HTTP 403 zonder browser; geen omweg (22-12-2026)"},
    "SZ": {"status": "geen_bron", "bron": "Eswatini Laws (swazilii.org)",
          "reden": "swazilii.org geeft geen verbinding vanaf de server en verwijst naar de LesLII-sjabloon; geen andere officiële tekstbron gevonden; (22-12-2026)"},
    "BW": {"status": "geen_bron", "bron": "Laws of Botswana (laws.gov.bw)",
          "reden": "laws.gov.bw lost niet op (geen verbinding vanaf de server); geen andere officiële tekstbron gevonden; SAFLII geeft een Cloudflare-controle (HTTP 403); (22-12-2026)"},
    "MU": {"status": "geen_bron", "bron": "Mauritius laws (mauritiuslaws.govmu.org, attorneygeneral.govmu.org)",
          "reden": "mauritiuslaws.govmu.org geeft geen verbinding; attorneygeneral.govmu.org (SharePoint) stuurt door naar een startpagina zonder vaste tekst-URL's per wet en heeft geen robots.txt; supremecourt.govmu.org bevat uitspraken, geen wetteksten; (22-12-2026)"},
    "MG": {"status": "geen_bron", "bron": "Journal officiel / laws.gov.mg",
          "reden": "laws.gov.mg en jo.gov.mg lost niet op (geen verbinding vanaf de server); geen andere officiële tekstbron gevonden; (22-12-2026)"},
    "MZ": {"status": "geen_bron", "bron": "Boletim da República (imprensanacional.gov.mz)",
          "reden": "imprensanacional.gov.mz en boletimdarepublica.gov.mz lost niet op (geen verbinding vanaf de server); geen andere officiële tekstbron gevonden; (22-12-2026)"},
    "AO": {"status": "geen_bron", "bron": "Diário da República (diariodarepublica.ao)",
          "reden": "diariodarepublica.ao lost niet op (geen verbinding vanaf de server); geen andere officiële tekstbron gevonden; (22-12-2026)"},
    "ET": {"status": "geen_bron", "bron": "Fiter Negarit Gazeta (lawethiopia.com)",
          "reden": "lawethiopia.com is geen officiële bron, bevat vooral rechtspraak (cassatiebesluiten) en geen vaste tekst-URL's voor wetten; robots.txt laat `*` toe (Crawl-delay 5) maar sluit GPTBot en ChatGPT-User uit; de officiële gazette (Fiter Negarit) is niet online gevonden; (22-12-2026)"},
    "SD": {"status": "geen_bron", "bron": "Sudan Laws (moj.gov.sd/sudanlaws)",
          "reden": "moj.gov.sd/sudanlaws geeft een lege startpagina zonder lijst of vaste tekst-URL's, en moj.gov.sd heeft geen robots.txt; het eerdere sudanlaws.org lost niet op; (22-12-2026)"},
    "SS": {"status": "geen_bron", "bron": "Laws of South Sudan (Ministry of Justice)",
          "reden": "geen online wetgevingsregister van de staat gevonden; geen bereikbare officiële tekstbron; (22-12-2026)"},
    "SO": {"status": "geen_bron", "bron": "Somali laws (somalilaw.org)",
          "reden": "somalilaw.org lost niet op; geen online wetgevingsregister van de staat gevonden; (22-12-2026)"},
    # Oceanië, golf 6 (#232): bereikbaarheid, robots.txt en voorwaarden nagekeken
    "FJ": {"status": "geen_bron", "bron": "Laws of Fiji (laws.gov.fj)",
          "reden": "laws.gov.fj geeft een IIS-foutpagina (404) op robots.txt en op de wetspagina's; PacLII is de enige andere bron: robots.txt van paclii.org: `Content-Signal: search=yes,ai-train=no,use=reference` met expliciet voorbehoud (EU-richtlijn 2019/790 art. 4); de site geeft een Cloudflare-controle (HTTP 403) aan clients zonder browser; geen omweg; (22-12-2026)"},
    "PG": {"status": "gepland", "bron": "Parliament of Papua New Guinea (parliament.gov.pg/bills-legislations)",
          "reden": "bereikbaar (WordPress; robots.txt verbiedt alleen /wp-admin/); de pagina Acts and Legislation laadt, maar de bestandsstructuur per wet (pdf?) is nog niet uitgezocht; PacLII valt af (robots.txt van paclii.org: `Content-Signal: search=yes,ai-train=no,use=reference` met expliciet voorbehoud (EU-richtlijn 2019/790 art. 4)); importer nog niet gebouwd; (22-12-2026)"},
    "WS": {"status": "geen_bron", "bron": "Samoa laws (ag.gov.ws, paclii.org)",
          "reden": "ag.gov.ws (Attorney General) geeft 404 op robots.txt en toont alleen afdelingspagina's, geen lijst met wetteksten; samoalaws.ws lost niet op; PacLII valt af (robots.txt van paclii.org: `Content-Signal: search=yes,ai-train=no,use=reference` met expliciet voorbehoud (EU-richtlijn 2019/790 art. 4)); (22-12-2026)"},
    "TO": {"status": "geen_bron", "bron": "Tonga legislation (parliament.gov.to, paclii.org)",
          "reden": "parliament.gov.to heeft pagina's `acts-passed` en `legislations-bills` zonder pdf-links of vaste tekst-URL's per wet; legislation.gov.to lost niet op; PacLII valt af (robots.txt van paclii.org: `Content-Signal: search=yes,ai-train=no,use=reference` met expliciet voorbehoud (EU-richtlijn 2019/790 art. 4)); (22-12-2026)"},
    "VU": {"status": "geen_bron", "bron": "Vanuatu laws (parliament.gov.vu, paclii.org)",
          "reden": "parliament.gov.vu en gov.vu hebben geen wetgevingsregister met tekst-URL's; PacLII: robots.txt van paclii.org: `Content-Signal: search=yes,ai-train=no,use=reference` met expliciet voorbehoud (EU-richtlijn 2019/790 art. 4); de site geeft een Cloudflare-controle (HTTP 403) aan clients zonder browser; geen omweg; (22-12-2026)"},
    "SB": {"status": "geen_bron", "bron": "Solomon Islands legislation (parliament.gov.sb, paclii.org)",
          "reden": "parliament.gov.sb/business/acts laadt, maar de robots.txt verbiedt standaard alles buiten de bronbestanden van de site (alleen css/js/jpg staan expliciet open) en er is geen lijst met wetteksten; PacLII valt af (robots.txt van paclii.org: `Content-Signal: search=yes,ai-train=no,use=reference` met expliciet voorbehoud (EU-richtlijn 2019/790 art. 4)); (22-12-2026)"},
    "KI": {"status": "geen_bron", "bron": "Laws of Kiribati (paclii.org)",
          "reden": "geen officieel online wetgevingsregister gevonden op parliament.gov.ki en mfed.gov.ki; PacLII: robots.txt van paclii.org: `Content-Signal: search=yes,ai-train=no,use=reference` met expliciet voorbehoud (EU-richtlijn 2019/790 art. 4); de site geeft een Cloudflare-controle (HTTP 403) aan clients zonder browser; geen omweg; (22-12-2026)"},
    "TV": {"status": "geen_bron", "bron": "Laws of Tuvalu (tuvalu.tv, paclii.org)",
          "reden": "tuvaluparliament.org lost niet op en tuvalu.tv bevat geen wetgevingsregister; PacLII valt af (robots.txt van paclii.org: `Content-Signal: search=yes,ai-train=no,use=reference` met expliciet voorbehoud (EU-richtlijn 2019/790 art. 4)); (22-12-2026)"},
    "NR": {"status": "geen_bron", "bron": "Laws of Nauru (nauru.gov.nr, paclii.org)",
          "reden": "naurugov.nr lost niet op en nauru.gov.nr bevat geen wetgevingsregister; PacLII valt af (robots.txt van paclii.org: `Content-Signal: search=yes,ai-train=no,use=reference` met expliciet voorbehoud (EU-richtlijn 2019/790 art. 4)); (22-12-2026)"},
    "PW": {"status": "geen_bron", "bron": "Palau National Code (palaulegal.org)",
          "reden": "palaulegal.org stuurt door naar een kapotte (gekaapte) site met spam-inhoud in plaats van de Palau National Code; palaugov.pw heeft geen wetgevingsregister; geen andere officiële tekstbron gevonden; (22-12-2026)"},
    "MH": {"status": "gepland", "bron": "Acts of the Nitijela (rmiparliament.org)",
          "reden": "bereikbaar (Joomla; robots.txt verbiedt alleen /cms/administrator/ en andere systeemmappen en /cms/media/), registerpagina's op /cms/legislation/acts-of-nitijela/ (alfabetisch, per jaar, per titel); de pdf's staan waarschijnlijk onder /cms/media/ en dat verbiedt robots.txt, dus eerst uitzoeken waar de tekst staat; importer nog niet gebouwd; (22-12-2026)"},
    "FM": {"status": "geen_bron", "bron": "FSM Legal Information System (fsmlaw.org)",
          "reden": "fsmlaw.org geeft HTTP 406 (Mod Security) aan clients zonder browser-User-Agent; met een browser-User-Agent volgt de site wel, met robots.txt `Crawl-delay: 30` maar geen lijst met vaste tekst-URL's; een browser-User-Agent is een omweg en die doen we niet; (22-12-2026)"},
    # Midden-Oosten en Azië, golf 6 (#233): bereikbaarheid en robots.txt nagekeken met curl (22-12-2026)
    "IR": {"status": "gepland", "bron": "Nationaal wettenportaal (dotic.ir)",
          "reden": "bereikbaar, robots.txt `Allow: /` met sitemap (/view/sitemapindex.php); Perzische interface met wetten per categorie (/cat/N); licentie en voorwaarden nog niet gelezen en de URL-structuur van een wettekst is nog niet uitgezocht, dus nog geen importer; rc.majlis.ir lost niet op; (22-12-2026)"},
    "IQ": {"status": "geen_bron", "bron": "Iraqi Legal Database (iraqld.iq)",
          "reden": "iraqld.iq lost niet op (geen verbinding); geen andere officiële tekstbron gevonden; (22-12-2026)"},
    "SY": {"status": "onbekend", "bron": "Syrisch ministerie van Justitie (moj.gov.sy)",
          "reden": "moj.gov.sy bereikbaar, parliament.gov.sy lost niet op; nog niet nagezocht of er wetteksten met vaste URL's staan; (22-12-2026)"},
    "YE": {"status": "geen_bron", "bron": "Jemen wetgeving (mofa.gov.ye, yemen-nic.info)",
          "reden": "beide domeinen lossen niet op; geen andere officiële tekstbron gevonden; (22-12-2026)"},
    "LY": {"status": "onbekend", "bron": "Libië wetgeving (security-legislation.ly)",
          "reden": "security-legislation.ly bereikbaar; lawlibya.com lost niet op; officiële status en voorwaarden nog niet nagezocht; (22-12-2026)"},
    "AF": {"status": "onbekend", "bron": "Ministerie van Justitie (moj.gov.af)",
          "reden": "moj.gov.af bereikbaar; ministryoflaw.gov.af lost niet op; nog niet nagezocht of er wetteksten met vaste URL's staan; (22-12-2026)"},
    "KP": {"status": "geen_bron", "bron": "Noord-Korea (naenara.com.kp)",
          "reden": "naenara.com.kp is een staatsportaal zonder wetgevingsregister; kp.gov.kp lost niet op; geen bruikbare tekstbron gevonden; (22-12-2026)"},
    "MM": {"status": "onbekend", "bron": "Myanmar wetgeving (myanmar-law-library.org)",
          "reden": "myanmar-law-library.org bereikbaar maar geen officiële bron; lawsmm.com lost niet op; officiële bron nog niet gevonden; (22-12-2026)"},
    "LA": {"status": "onbekend", "bron": "Lao Official Gazette (laoofficialgazette.gov.la)",
          "reden": "bereikbaar, maar robots.txt geeft een HTML-pagina (200) in plaats van regels, dus geen duidelijke toestemming; assembly.gov.la lost niet op; nog niet nagezocht; (22-12-2026)"},
    "BN": {"status": "onbekend", "bron": "Attorney General's Chambers (agc.gov.bn)",
          "reden": "bereikbaar (WordPress), robots.txt geeft 404 (geen beperking, geen toestemming); de wetteksten en de URL-structuur zijn nog niet uitgezocht; (22-12-2026)"},
    "TL": {"status": "geen_bron", "bron": "Jornal da República (jornal.gov.tl)",
          "reden": "jornal.gov.tl en moj.gov.tl lossen niet op; geen andere officiële tekstbron gevonden; (22-12-2026)"},
    "MV": {"status": "onbekend", "bron": "Maldives Gazette en People's Majlis (gazette.gov.mv, mvlaw.gov.mv)",
          "reden": "beide bereikbaar, robots.txt van gazette.gov.mv `Disallow:` (alles toegestaan); wetteksten en URL-structuur nog niet uitgezocht; (22-12-2026)"},
    "BT": {"status": "geen_bron", "bron": "Bhutan wetgeving (nationalcouncil.bt, oag.gov.bt, bhutanlaws.gov.bt)",
          "reden": "alle drie de domeinen lossen niet op (geen verbinding); geen andere officiële tekstbron gevonden; (22-12-2026)"},
    "CA-ON": {"bron": "Ontario e-Laws (ontario.ca/laws)",
              "reden": "robots.txt (Crawl-delay 1) sluit /laws/ niet uit; de pagina's zijn een JavaScript-app, de tekst komt uit de JSON-API van de app (`/laws/api/v2/legislation/en/doc-search/statute/<code>`); kern: Business Corporations Act, Sale of Goods Act, Consumer Protection Act 2002, Limitations Act 2002, Courts of Justice Act (22-12-2026)"},
    # Australische staten en Azië (#186, #201): bereikbaarheid, robots.txt en voorwaarden nagekeken op 22-12-2026
    "AU-QLD": {"bron": "Queensland Legislation (legislation.qld.gov.au)",
               "reden": "robots.txt sluit alleen /admin/, /view/html/compare/ en /view/pdf/ uit; CC BY 4.0; HTML van de hele wet per document-id (22-12-2026)"},
    "AU-NSW": {"status": "geen_bron", "bron": "NSW Legislation (legislation.nsw.gov.au)",
               "reden": "robots.txt laat /view/ toe, maar elke wetpagina geeft een Cloudflare-controle (403 `Just a moment...`; 22-12-2026); geen omweg"},
    "AU-VIC": {"status": "geen_bron", "bron": "Victorian Legislation (legislation.vic.gov.au)",
               "reden": "de HTML-pagina van een wet bevat geen tekst; de geldende tekst staat alleen als pdf of Word onder /sites/default/files/, en robots.txt sluit precies die bestanden uit (22-12-2026)"},
    "SG": {"status": "geen_bron", "bron": "Singapore Statutes Online (sso.agc.gov.sg)",
           "reden": "CloudFront weigert elk verzoek van de server (403 `Request blocked`, ook voor robots.txt; 22-12-2026); geen omweg"},
    "KR": {"status": "geen_bron", "bron": "국가법령정보센터 (law.go.kr), open API",
           "reden": "robots.txt laat alles toe, maar de open API (DRF/lawSearch.do) weigert zonder `OC`-sleutel, die een geregistreerd account vraagt (22-12-2026); geen account aangevraagd"},
    "IN": {"status": "onbekend", "bron": "India Code (indiacode.gov.in, was indiacode.nic.in)",
           "reden": "indiacode.nic.in verwijst door naar indiacode.gov.in, een DSpace 9.1-site met open REST-API (/server/api); wetteksten als pdf-bestanden; robots.txt geeft een serverfout (500), dus toestemming nog niet vastgesteld (22-12-2026)"},
    # Australische staten en territoria (#236): bereikbaarheid en robots.txt nagekeken op 22-12-2026
    "AU-SA": {"bron": "South Australian Legislation (legislation.sa.gov.au)",
              "reden": "robots.txt: Crawl-delay 10, /search uitgesloten; geldende tekst als pdf per wet; kern: Sale of Goods Act, Limitation of Actions Act, Fair Trading Act, Civil Liability Act (22-12-2026)"},
    "AU-WA": {"bron": "Western Australian Legislation (legislation.wa.gov.au)",
              "reden": "geen robots.txt (404); geconsolideerde Word-HTML per wet via de wetpagina; kern: Sale of Goods Act, Limitation Act, Fair Trading Act, Civil Liability Act (22-12-2026)"},
    "AU-TAS": {"bron": "Tasmanian Legislation Online (legislation.tas.gov.au)",
               "reden": "robots.txt: alleen /admin/ uitgesloten; geldende tekst als HTML per wet; kern: Sale of Goods Act, Civil Liability Act (22-12-2026)"},
    "AU-ACT": {"status": "geen_bron", "bron": "ACT Legislation Register (legislation.act.gov.au)",
               "reden": "elk verzoek, ook robots.txt, geeft `999 Request Blocked by Security Policy` (webapplicatiefirewall; 22-12-2026); geen omweg"},
    "AU-NT": {"status": "onbekend", "bron": "Northern Territory Legislation (legislation.nt.gov.au)",
              "reden": "bereikbaar; robots.txt sluit alleen twee controlebots uit; wetten als pdf/Word via /api/sitecore/Act/PDF?id=<n>, de lijst van id's en de tekstlaag zijn nog niet uitgezocht (22-12-2026)"},
    # Overige Canadese provincies en territoria (#235): bereikbaarheid en robots.txt nagekeken op 22-12-2026
    "CA-NL": {"bron": "Statutes of Newfoundland and Labrador (assembly.nl.ca/legislation/sr/statutes)",
              "reden": "robots.txt: alleen /search uitgesloten; één Word-HTML-bestand per wet; kern: Limitations Act, Sale of Goods Act, Consumer Protection and Business Practices Act, Corporations Act (22-12-2026)"},
    "CA-AB": {"status": "onbekend", "bron": "King's Printer Alberta (kings-printer.alberta.ca)",
              "reden": "geeft 503 `Service unavailable` voor elk pad, ook robots.txt (22-12-2026); opnieuw proberen, geen andere officiële tekstbron gevonden"},
    "CA-MB": {"status": "onbekend", "bron": "Manitoba Laws (web2.gov.mb.ca/laws)",
              "reden": "bereikbaar; robots.txt geeft een 302 naar een 404-pagina (geen beperkingen opgegeven), maar de oude URL-structuur (/laws/statutes/ccsm/c200e.php) geeft `File not found` en de nieuwe is nog niet gevonden (22-12-2026)"},
    "CA-NB": {"status": "geen_bron", "bron": "Laws of New Brunswick (laws.gnb.ca)",
              "reden": "Cloudflare-controle (403 `Just a moment...`, ook voor robots.txt; 22-12-2026); geen omweg"},
    "CA-NS": {"status": "geen_bron", "bron": "Nova Scotia Legislature (nslegislature.ca)",
              "reden": "nslegislature.ca en www.nslegislature.ca geven geen verbinding vanaf de server (time-out; 22-12-2026); CanLII geeft 403 en is geen officiële bron"},
    "CA-PE": {"status": "geen_bron", "bron": "Prince Edward Island Legislation (princeedwardisland.ca/en/legislation)",
              "reden": "elke pagina geeft een menselijke verificatie-uitdaging; de site verbiedt uitdrukkelijk dat die geautomatiseerd wordt doorlopen (22-12-2026); geen omweg"},
    "CA-SK": {"status": "geen_bron", "bron": "Saskatchewan Publications (publications.saskatchewan.ca)",
              "reden": "publications.saskatchewan.ca geeft geen verbinding vanaf de server (time-out; 22-12-2026); www.saskatchewan.ca is bereikbaar maar bevat geen wetteksten"},
    "CA-NT": {"status": "onbekend", "bron": "Government of the Northwest Territories (gnwt.ca, justice.gov.nt.ca)",
              "reden": "bereikbaar, robots.txt sluit alleen systeemmappen uit; de lijst van wetten staat op gnwt.ca/resources/complete-list-acts, de pdf-paden per wet en de tekstlaag zijn nog niet uitgezocht (22-12-2026)"},
    "CA-NU": {"status": "geen_bron", "bron": "Nunavut Legislation (www.nunavutlegislation.ca)",
              "reden": "Cloudflare-controle (403 `Just a moment...`, ook voor robots.txt; 22-12-2026); geen omweg"},
    "CA-YT": {"status": "geen_bron", "bron": "Laws of Yukon (laws.yukon.ca)",
              "reden": "Cloudflare-controle (403 `Just a moment...`, ook voor robots.txt; 22-12-2026); geen omweg"},
}


def _alle() -> list[Stelselbron]:
    staten = [Stelselbron(c, n) for c, n in _regels(_VN) + _regels(_OVERIGE_STATEN)]
    delen = [
        *_deel("US", _US),
        Stelselbron("US-PR", "Puerto Rico", "gebied", "US", "PR"),
        *_deel("CA", _CA),
        Stelselbron("QC", "Québec", "deelstaat", "CA", "CA-QC"),
        *_deel("AU", _AU),
        Stelselbron("EN", "Engeland en Wales", "deelstaat", "GB", "GB-ENG"),
        Stelselbron("SC", "Schotland", "deelstaat", "GB", "GB-SCT"),
        Stelselbron("GB-NIR", "Noord-Ierland", "deelstaat", "GB"),
        Stelselbron("JE", "Jersey", "gebied", "GB"),
        Stelselbron("GG", "Guernsey", "gebied", "GB"),
        Stelselbron("IM", "Man", "gebied", "GB"),
        Stelselbron("HK", "Hongkong", "gebied", "CN"),
        Stelselbron("MO", "Macau", "gebied", "CN"),
        Stelselbron("ES-CT", "Catalonië", "deelstaat", "ES"),
        Stelselbron("EU", "Europese Unie", "supranationaal"),
        Stelselbron("OHADA", "OHADA (Organisation pour l'harmonisation en Afrique du droit des affaires)", "supranationaal"),
        Stelselbron("UN", "Verenigde Naties", "internationaal", status="importer", bron="treaties.un.org (MTDSG)"),
        Stelselbron("RVE", "Raad van Europa", "internationaal", status="gepland", reden="importer volgt (#78–#82)"),
        Stelselbron("HCCH", "Haagse Conferentie voor Internationaal Privaatrecht", "internationaal", status="importer", bron="hcch.net"),
        Stelselbron("UNIDROIT", "UNIDROIT", "internationaal", bron="unidroit.org instruments"),
        Stelselbron("UNCITRAL", "UNCITRAL", "internationaal", status="importer", bron="uncitral.un.org texts"),
        Stelselbron("WTO", "Wereldhandelsorganisatie", "internationaal", status="importer", bron="wto.org legal texts"),
    ]
    uit = []
    for s in staten + delen:
        extra = _BEKEND.get(s.code, {})
        uit.append(Stelselbron(**{**s.__dict__, **extra}))
    return uit


INVENTARIS: list[Stelselbron] = _alle()


@cache
def _met_importer() -> frozenset[str]:
    from .register import WETTEN

    return frozenset(w.stelsel for w in WETTEN)


def status(s: Stelselbron) -> str:
    """`importer` als er een registerregel voor het stelsel is; anders wat de inventaris zegt."""
    return "importer" if s.code in _met_importer() else s.status


def per_code() -> dict[str, Stelselbron]:
    return {s.code: s for s in INVENTARIS}

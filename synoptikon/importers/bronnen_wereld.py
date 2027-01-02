"""Inventaris van alle rechtsstelsels ter wereld (#62, golf 0): welke bron er per stelsel is, of welke niet.

Uitgangspunt: de 193 lidstaten van de VN, de twee waarnemers (Heilige Stoel, Palestina), Taiwan en Kosovo, plus de
deelstaten en gebieden met een eigen privaatrecht (Amerikaanse staten, Canadese provincies, Australische staten,
Schotland, Noord-Ierland, Hongkong, Macau, Catalonië, de Kanaaleilanden en Man). Duitse Länder en Zwitserse kantons
komen later (S-004).

Codes: de bestaande codes van Synoptikon blijven (EN voor Engeland en Wales, SC voor Schotland, QC voor Québec), de
rest volgt ISO 3166-1 of 3166-2 (`US-CA`, `GB-NIR`). Omdat SC Schotland is, krijgen de Seychellen de alfa-3-code SYC.

Status:

* `importer` — er is een importer (een regel in `register.WETTEN`); dat wordt afgeleid, niet hier ingevuld;
* `gepland` — bron gevonden die robots.txt toelaat en waar geen verbod op hergebruik gezien is; `reden` begint met
  `tekst gelezen` of `tekst nog niet gelezen` en zegt wat er voor een importer nog uit te zoeken is;
* `geen_bron` — geen bruikbare bron; `reden` zegt waarom;
* `onbekend` — nog niet onderzocht; sinds de tweede ronde van 22-12-2026 alleen nog de ouder GB.

`gepland` is geen licentie: vóór een importer worden de voorwaarden gelezen en vastgelegd in `gegevensbronnen`. Bereikbaar
betekent bereikbaar vanaf deze server; een time-out of blokkade zegt niets over de site voor anderen. Een ontbrekend
tussencertificaat is aan te vullen en daarna gewoon te controleren; een verlopen of verkeerd certificaat niet.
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
    "EU": {"status": "importer", "bron": "EUR-Lex en Cellar"},
    "AT": {"bron": "RIS (ris.bka.gv.at)"},
    "BE": {"bron": "etaamb (etaamb.openjustice.be, ontsluiting van het Belgisch Staatsblad)",
           "reden": "blijft een selectie van kernwetten: de officiële bron (Justel en de ELI-adressen op www.ejustice.just.fgov.be) staat in robots.txt onder Disallow (/eli/, /wet/, /loi/, /cgi*, /cgi_wet/) en etaamb heeft geen robots.txt (404) en geen voorwaarden voor hergebruik; geen omweg, dus geen volledig register (nagelezen 02-01-2027, #527)"},
    "PT": {"bron": "PGDL (www.pgdlisboa.pt) en Diário da República (diariodarepublica.pt)",
           "reden": "blijft een selectie van kernwetten: het Diário da República is een JavaScript-toepassing zonder robots.txt, voorwaarden of machineleesbare lijst van geldende wetten (dre.pt en data.dre.pt geven dezelfde pagina terug); www.pgdlisboa.pt heeft geen robots.txt (404) en geen lijst van alle geldende wetten, en was bij de controle niet bereikbaar; geen volledig register (nagelezen 02-01-2027, #527)"},
    "GB": {"reden": "privaatrecht per deelgebied: EN, SC en GB-NIR"},
    "EN": {"bron": "legislation.gov.uk (Atom-feed ukpga)"},
    "SC": {"bron": "legislation.gov.uk (Atom-feed asp)"},
    "GB-NIR": {"bron": "legislation.gov.uk (Atom-feeds nia en nisi)"},
    "US": {"status": "gepland", "bron": "US Code (uscode.house.gov)", "reden": f"{_GOLF_1} (#74)"},
    "US-LA": {"bron": "Louisiana Legislature (legis.la.gov)",
              "reden": "Civil Code en Code of Civil Procedure; geen volledig wettenregister voor dekkingsmeting (18-12-2026)"},
    "US-CA": {"bron": "California Legislative Information (downloads.leginfo.legislature.ca.gov, PUBINFO)",
              "reden": "Civil, Commercial en Code of Civil Procedure; dekking tegen CODES_TBL.dat met alle geldende codes (21-12-2026)"},
    "AU": {"status": "gepland", "reden": f"{_GOLF_1} (#73)"},
    "NZ": {"status": "importer", "bron": "New Zealand Legislation (legislation.govt.nz): PCO-XML en API",
           "reden": "open XML per wet, maar sinds 23-12-2026 houdt een controle op automatische verzoeken (AWS WAF) de site dicht; "
                     "de API voor het register vraagt een sleutel en verwijst naar dezelfde bestanden"},
    "PL": {"status": "gepland", "bron": "ISAP / ELI-API van de Sejm"},
    "BG": {"status": "importer", "bron": "Държавен вестник (dv.parliament.bg, oorspronkelijke publicaties)",
           "reden": "alleen КМЧП (DV 42/2005) als bruikbare HTML-kernwet; de overige kernwetten ontbreken, zijn scans of hebben latere wijzigingen zonder consolidatie; geen geldende-wettenlijst (21-12-2026); noemer: geen; dv.parliament.bg heeft geen robots.txt (404) en is het staatsblad per nummer, met wijzigingen en besluiten door elkaar en zonder geldigheid (noemer nagelezen 02-01-2027, #559)"},
    "HR": {"status": "importer", "bron": "Narodne novine (narodne-novine.nn.hr, ELI-HTML)",
           "reden": "oorspronkelijke publicaties en oudere pročišćeni tekstovi, niet actueel geconsolideerd; latere wijzigingen niet verwerkt en geen machineleesbare geldende-wettenlijst (21-12-2026); noemer: geen; robots.txt sluit alleen losse documenten uit en de sitemap van narodne-novine.nn.hr is toegestaan, maar die noemt alle documenten per nummer sinds 1990, zonder geldigheid (noemer nagelezen 02-01-2027, #559)"},
    "SK": {"status": "importer", "bron": "Slov-Lex (static.slov-lex.sk, geconsolideerde HTML)",
           "reden": "blijft een selectie van kernwetten: robots.txt staat alles toe, maar de sitemaps van static.slov-lex.sk (per jaar) sommen alle nummers van de Zbierka zákonov op (ook opgeheven wetten en wijzigingswetten) zonder geldigheid, en de statische pagina's per wet zijn een JavaScript-schil zonder status; geldigheid afleiden zou honderdduizenden verzoeken per ronde kosten, dus geen echte noemer (nagelezen 02-01-2027, #528)"},
    "LI": {"bron": "gesetze.li (Lilex, konsolidiertes Recht)",
           "reden": "alle geldende wetten: de Gebietssystematik (`/konso/gebietssystematik?lrstart=<groep>`) geeft per groep het geldende Landesrecht; staatsverdragen (LR 0.x) en op titel herkende verordeningen, kundmachungen en besluiten blijven buiten de noemer (ruim 1.200 van de 3.700 vermeldingen zijn Landesrecht); geen robots.txt (404) en een verzoek per seconde; nagelezen 02-01-2027, #529"},
    "MT": {"bron": "Legislation Malta (legislation.mt, ELI-pdf en sitemap)",
           "reden": "Engelse geconsolideerde tekst; de ELI-FAQ biedt nog geen html/xml (21-12-2026)"},
    "CZ": {"bron": "e-Sbírka (opendata.eselpoint.gov.cz, versie- en fragmentdata via SPARQL)"},
    "RO": {"bron": "Portal Legislativ (legislatie.just.ro)",
           "reden": "het portaal zit achter Cloudflare en weigert geautomatiseerde verzoeken (HTTP 403/429); robots.txt geeft use=reference als voorbehoud; de teksten worden niet ververst (23-12-2026)"},
    "EE": {"bron": "Riigi Teataja (riigiteataja.ee, geconsolideerde XML)"},
    "LU": {"bron": "Legilux (legilux.public.lu, Akoma Ntoso-XML)"},
    "CL": {"bron": "LeyChile (www.bcn.cl)"},
    "BR": {"bron": "Normas.leg.br (SIGEN-catalogus)"},
    "QC": {"bron": "Données Québec (lois codifiées)"},
    "TR": {"bron": "Mevzuat Bilgi Sistemi (mevzuat.gov.tr)"},
    "TW": {"bron": "全國法規資料庫 (law.moj.gov.tw)",
           "reden": "noemer niet robots-conform vast te stellen (02-01-2027, #524): de sitemap (toegestaan) noemt 11.823 regelingen, wetten én verordeningen, zonder onderscheid; "
                    "het open-databestand onder /api/ telt 1.351 wetten (1.029 zonder intrekking) maar valt onder `Disallow: /`, dus niet voor de dekkingsmeting"},
    "GR": {"bron": "Εθνικό Τυπογραφείο (et.gr, ΦΕΚ)",
           "reden": "robots.txt van et.gr laat alles toe; geen geconsolideerd register van geldende wetten gevonden, alleen gazette-uitgaven (niet geverifieerd); e-nomothesia.gr is een particuliere site met Crawl-delay 30 en wordt niet gebruikt (02-01-2027, #524)"},
    "IE": {"status": "importer", "bron": "electronic Irish Statute Book (irishstatutebook.ie, ELI-XML)",
           "reden": "kernwetten als oorspronkelijke tekst; de Revised Acts (LRC, geconsolideerd) zijn niet gebruikt; dekking tegen de Classified List of In-Force Legislation"},
    "DK": {"bron": "Retsinformation (retsinformation.dk, ELI)"},
    "LT": {"bron": "Teisės aktų registras via data.gov.lt (CC BY 4.0)"},
    "LV": {"bron": "likumi.lv (Latvijas Vēstnesis)",
           "reden": "blijft een selectie van kernwetten: de lijsten en de zoekpagina zijn uitgesloten in robots.txt (/search.php, /doc.php/*, /*/redakcijas-datums/) of laden met JavaScript; de sitemaps (sitemap-index.xml) bevatten alle documenten inclusief wijzigingen en vervallen teksten, zonder geldigheid, en data.gov.lv heeft geen dataset van de wetten; geen omweg, dus geen volledig register (nagelezen 02-01-2027, #528)"},
    "ZA": {"bron": "justice.gov.za: geconsolideerde pdf's",
           "reden": "vijf kernwetten; Consumer Protection, Electronic Communications and Transactions en Children's Act ontbreken op de Justice-index (17-12-2026)"},
    "ID": {"status": "importer", "bron": "JDIH Setneg (salinan, niet geconsolideerd)",
           "reden": "UUD 1945, het oude BW en UU 37/2004 ontbreken in het register (17-12-2026); UU 40/2007 en UU 27/2022 hebben een beschadigde tekstlaag"},
    "GE": {"status": "importer", "bron": "Matsne (matsne.gov.ge, Wetgevingsblad van Georgië)",
           "reden": "bereikbaar; robots.txt: Crawl-delay 10, /ka/document/view/<id> toegestaan; geconsolideerde HTML per document: Constitutie (30346), Burgerlijk Wetboek (31702, 1604 artikelen), Strafwetboek (16426), Burgerlijk Proceswetboek (29962) en Algemeen Administratief Wetboek (16270); geen expliciete hergebruiklicentie op de site gevonden (22-12-2026); alle geldende wetten (507 op 02-01-2027) via de zoekfunctie met documentsoort *კანონი*, status *მოქმედი* en alleen de geconsolideerde hoofdtekst, 100 per pagina; Crawl-delay 10, dus ophalen verspreid over nachten; lijsten als /ka/document/all zitten achter een WAF en worden niet omzeild (#529)"},
    "PH": {"status": "importer", "bron": "The Lawphil Project (lawphil.net, Arellano Law Foundation)",
           "reden": "bereikbaar, geen robots.txt (404); wetten als HTML-pagina's: Grondwet 1987 (consti/cons1987.html), Civil Code (RA 386), Revised Penal Code (Act 3815) en Revised Corporation Code (RA 11232); licentie CC BY-NC 4.0 (niet-commercieel, naamsvermelding), dus alleen voor Pieters eigen niet-commerciële gebruik; een verzoek per seconde (22-12-2026); noemer: geen; lawphil.net heeft geen robots.txt (404) en geeft de wetten per soort en nummer, ook wijzigingswetten, zonder geldigheid (noemer nagelezen 02-01-2027, #559)"},
    "MY": {"status": "geen_bron", "bron": "Malaysia Federal Legislation (lom.agc.gov.my)",
           "reden": "robots.txt geeft HTTP 500; de wetten staan niet als vaste HTML-URL per Act maar achter processFile.php met ondertekende tokens in de URL (pdf's), zonder gevonden licentie of gebruiksvoorwaarden voor hergebruik; geen bulkimport zonder die voorwaarden (22-12-2026)"},
    "UY": {"status": "importer", "bron": "IMPO (impo.com.uy/bases)",
           "reden": "bereikbaar; robots.txt met Crawl-delay 10 laat /bases/constitucion toe; alleen de Constitución van 1967 is open HTML (332 artikelen); de Código Civil staat er niet als open tekst (verkoopfolder) en de voorwaarden zijn 'alle rechten voorbehouden' (22-12-2026)"},
    "UZ": {"status": "importer", "bron": "lex.uz (Nationale database van wetgeving)",
           "reden": "bereikbaar; robots.txt geeft een 302 naar een 404-pagina (geen beperkingen); de Konstitutsiya van 2023 (document 6445145, 155 artikelen) staat als HTML; de overige kernwetten zijn niet als aparte stap uitgewerkt (22-12-2026)"},
    "SN": {"status": "importer", "bron": "Primature du Sénégal (primature.sn)",
           "reden": "bereikbaar; robots.txt sluit alleen /core/, /profiles/, /admin/, /search/ e.d. uit; de Constitution (2001, met herzieningen) staat als HTML met 108 artikelen onder /publications/lois-et-reglements/; de overige kernwetten niet als bruikbare open HTML gevonden (22-12-2026)"},
    "JE": {"status": "importer", "bron": "Jersey Legal Information Board (jerseylaw.je, Current Laws)",
           "reden": "bereikbaar; robots.txt staat /laws/current/ en /_api/ toe (geen crawl-delay); de Current Laws vallen onder de Open States Assembly Licence (OSAL-J) v1; geconsolideerde HTML per Law en zoek-API voor de lijst; 15 kernwetten, waaronder States of Jersey Law 2005, Wills and Successions 1993, Companies 1991, Criminal Offences 2009 en Civil Proceedings 1956 (22-12-2026)"},
    "US-DE": {"bron": "Delaware Code (delcode.delaware.gov)",
              "reden": "robots.txt bestaat niet (404, 02-01-2027); statische HTML per hoofdstuk; de noemer is de lijst van hoofdstukken in de titlepagina's, zonder de opgeheven hoofdstukken en oude versies (#553); kern: DGCL, UCC-artikelen 1, 2, 2A en 9, LLC- en LP-wet (21-12-2026)"},
    "US-FL": {"bron": "Florida Statutes (flsenate.gov/Laws)",
              "reden": "robots.txt staat /Laws/ toe met Crawl-delay 10 (/api/ verboden, niet gebruikt); HTML per hoofdstuk; kern: chapters 95, 501, 605, 607, 671, 672, 679, 687 en 768 (21-12-2026)"},
    "US-PA": {"bron": "Pennsylvania Consolidated Statutes (palegis.us/statutes/consolidated)",
              "reden": "robots.txt staat /statutes/ toe (nagelezen 01-01-2027); wij houden vijf seconden tussen verzoeken; één HTML per titel; de noemer is de lijst van alle titles, zonder de niet-gecodificeerde wetten van de staat (#537); kern: Title 13 (Commercial Code), 15 (Corporations) en 42 (Judiciary and Judicial Procedure; 22-12-2026)"},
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
    "CA-BC": {"status": "geen_bron", "bron": "BC Laws (bclaws.gov.bc.ca)",
              "reden": "robots.txt (21-12-2026): `User-agent: *` / `Disallow: /`, alleen Googlebot en Bingbot toegestaan; geen omweg"},
    # Caraïbisch Gemenebest, golf 6 (#230): bereikbaarheid, robots.txt en pagina-structuur nagekeken
    "BS": {"bron": "Bahamas Laws Online (laws.bahamas.gov.bs/cms)",
          "reden": "herziene wetten als pdf per wet; alleen niet-commercieel gebruik met bronvermelding; elf wetten, waaronder Sale of Goods Act, Unfair Terms in Consumer Contracts Act, Companies Act, Employment Act en Supreme Court Act; de grondwet staat niet in de lijst en de Consumer Protection Act 2023 is een scan (23-12-2026); noemer: ja, 681 wetten; laws.bahamas.gov.bs was op 02-01-2027 weer bereikbaar, robots.txt laat de lijst By Alphabetical Order toe en die telt 681 principal Acts, apart van ingetrokken en nog niet geldende wetten (noemer nagelezen 02-01-2027, #559); sinds #569 leest `pacleg_register` de hele lijst (681 principal Acts, 26 verzoeken) en vult de nachtronde aan; een pdf zonder inhoudsopgave of tekstlaag telt als zonder tekst"},
    # Zuidelijk en noordoostelijk Afrika, golf 6 (#231): bereikbaarheid, robots.txt en voorwaarden nagekeken
    "MW": {"status": "geen_bron", "bron": "MalawiLII (malawilii.org)",
          "reden": "robots.txt van malawilii.org: `Content-Signal: search=yes,ai-train=no,use=reference` met expliciet voorbehoud (EU-richtlijn 2019/790 art. 4), ClaudeBot en Claude-Web uitgesloten; wetteksten per AKN-pad geven HTTP 403 zonder browser; geen omweg (22-12-2026)"},
    # Midden-Oosten en Azië, golf 6 (#233): bereikbaarheid en robots.txt nagekeken met curl (22-12-2026)
    "KP": {"status": "geen_bron", "bron": "Noord-Korea (naenara.com.kp)",
          "reden": "naenara.com.kp is een staatsportaal zonder wetgevingsregister; kp.gov.kp lost niet op; geen bruikbare tekstbron gevonden; (22-12-2026)"},
    "CA-ON": {"bron": "Ontario e-Laws (ontario.ca/laws)",
              "reden": "robots.txt (Crawl-delay 1) sluit /laws/ niet uit; de pagina's zijn een JavaScript-app, de tekst komt uit de JSON-API van de app (`/laws/api/v2/legislation/en/doc-search/statute/<code>`); kern: Business Corporations Act, Sale of Goods Act, Consumer Protection Act 2002, Limitations Act 2002, Courts of Justice Act (22-12-2026); noemer: niet vast te stellen; robots.txt sluit /laws/ niet uit, maar een lijstpagina van alle statutes (/laws/statutes) bestaat niet (404) en de API geeft alleen per code de tekst (noemer nagelezen 02-01-2027, #547)"},
    # Australische staten en Azië (#186, #201): bereikbaarheid, robots.txt en voorwaarden nagekeken op 22-12-2026
    "AU-QLD": {"bron": "Queensland Legislation (legislation.qld.gov.au)",
               "reden": "robots.txt sluit alleen /admin/, /view/html/compare/ en /view/pdf/ uit; CC BY 4.0; HTML van de hele wet per document-id; alle geldende Acts uit de bladerlijst van de site, 572 op 01-01-2027 (01-01-2027)"},
    "AU-NSW": {"status": "geen_bron", "bron": "NSW Legislation (legislation.nsw.gov.au)",
               "reden": "robots.txt laat /view/ toe, maar elke wetpagina geeft een Cloudflare-controle (403 `Just a moment...`; 22-12-2026); geen omweg"},
    "AU-VIC": {"status": "geen_bron", "bron": "Victorian Legislation (legislation.vic.gov.au)",
               "reden": "de HTML-pagina van een wet bevat geen tekst; de geldende tekst staat alleen als pdf of Word onder /sites/default/files/, en robots.txt sluit precies die bestanden uit (22-12-2026)"},
    # Australische staten en territoria (#236): bereikbaarheid en robots.txt nagekeken op 22-12-2026
    "AU-SA": {"bron": "South Australian Legislation (legislation.sa.gov.au)",
              "reden": "robots.txt: Crawl-delay 10, /search uitgesloten; CC BY 4.0; geldende tekst als pdf per wet; kern: Sale of Goods Act, Limitation of Actions Act, Fair Trading Act, Civil Liability Act; de lijst per letter bevat ook vervallen wetten en wijzigingswetten zonder geldende pdf, die eerst uitgefilterd moeten worden (01-01-2027)"},
    "AU-WA": {"bron": "Western Australian Legislation (legislation.wa.gov.au)",
              "reden": "geen robots.txt (404); CC BY 4.0; geconsolideerde Word-HTML per wet via de wetpagina; alle geldende Acts uit de lijst per letter, 818 op 01-01-2027 (01-01-2027)"},
    "AU-TAS": {"bron": "Tasmanian Legislation Online (legislation.tas.gov.au)",
               "reden": "robots.txt: alleen /admin/ uitgesloten; CC BY 4.0; geldende tekst als HTML per wet; alle geldende Acts uit de bladerlijst van de site zonder zuivere wijzigingswetten, 607 op 01-01-2027 (01-01-2027)"},
    "AU-ACT": {"status": "geen_bron", "bron": "ACT Legislation Register (legislation.act.gov.au)",
               "reden": "elk verzoek, ook robots.txt, geeft `999 Request Blocked by Security Policy` (webapplicatiefirewall; 22-12-2026); geen omweg"},
    # Overige Canadese provincies en territoria (#235): bereikbaarheid en robots.txt nagekeken op 22-12-2026
    "CA-NL": {"bron": "Statutes of Newfoundland and Labrador (assembly.nl.ca/legislation/sr/statutes)",
              "reden": "robots.txt: alleen /search uitgesloten; één Word-HTML-bestand per wet; kern: Limitations Act, Sale of Goods Act, Consumer Protection and Business Practices Act, Corporations Act (22-12-2026); noemer: geen; de index /Legislation/sr/statutes/ is een bestandsmap met 406 htm-bestanden (ook varianten als a01-01, a01-1 en a01-001) zonder titel of geldigheid, dus geen telbaar register (noemer nagelezen 02-01-2027, #547)"},
    "CA-NB": {"status": "geen_bron", "bron": "Laws of New Brunswick (laws.gnb.ca)",
              "reden": "Cloudflare-controle (403 `Just a moment...`, ook voor robots.txt; 22-12-2026); geen omweg"},
    "CA-NS": {"status": "geen_bron", "bron": "Nova Scotia Legislature (nslegislature.ca)",
              "reden": "nslegislature.ca en www.nslegislature.ca geven geen verbinding vanaf de server (time-out; 22-12-2026); CanLII geeft 403 en is geen officiële bron"},
    "CA-PE": {"status": "geen_bron", "bron": "Prince Edward Island Legislation (princeedwardisland.ca/en/legislation)",
              "reden": "elke pagina geeft een menselijke verificatie-uitdaging; de site verbiedt uitdrukkelijk dat die geautomatiseerd wordt doorlopen (22-12-2026); geen omweg"},
    "CA-NU": {"status": "geen_bron", "bron": "Nunavut Legislation (www.nunavutlegislation.ca)",
              "reden": "Cloudflare-controle (403 `Just a moment...`, ook voor robots.txt; 22-12-2026); geen omweg"},
    "CA-YT": {"status": "geen_bron", "bron": "Laws of Yukon (laws.yukon.ca)",
              "reden": "Cloudflare-controle (403 `Just a moment...`, ook voor robots.txt; 22-12-2026); geen omweg"},
    # Europa, tweede ronde (22-12-2026)
    "AD": {"status": "geen_bron", "bron": "Portal jurídic del Principat d'Andorra (portaljuridicandorra.ad), BOPA (bopa.ad)",
        "reden": "portaljuridicandorra.ad toont wel geconsolideerde teksten per document (`/R<datum><letter>`, Crawl-delay 10, robots.txt staat alles toe), maar de adressen zijn alleen via het zoekformulier en de jaarindex (JavaScript) te vinden en een onbestaand adres geeft een lege pagina met HTTP 200; teksten dragen de aantekening 'sense caràcter oficial' (alleen BOPA is officieel) en bopa.ad werkt met functiesleutels in het API-pad, die we niet gebruiken; geen omweg (23-12-2026, #308)"},
    "AL": {"status": "importer", "bron": "Fletorja Zyrtare (qbz.gov.al)",
        "reden": "Grondwet en zes wetten, geconsolideerd, als Word of pdf uit de open API van het staatsblad; geen robots.txt, geen licentie gepubliceerd (#272, 23-12-2026); noemer: niet vast te stellen; qbz.gov.al geeft op /robots.txt de app zelf terug (HTTP 200, HTML, dus geen echte robots.txt) en het staatsblad is een lijst van gepubliceerde akten zonder geldigheid (noemer nagelezen 02-01-2027, #547)"},
    "BA": {"status": "geen_bron", "bron": "Službeni list BiH (sluzbenilist.ba)",
        "reden": "bereikbaar, maar de aktenpagina vraagt een login en geeft anders een fout (500); een open pad naar wetteksten is niet gevonden; de entiteiten publiceren apart (narodnaskupstinars.net, skupstinabd.ba, fbihvlada.gov.ba) en zijn nog niet per wet uitgezocht (22-12-2026)"},
    "BY": {"status": "importer", "bron": "Nationaal juridisch internetportaal (pravo.by)",
        "reden": "importer `pravo_by`: Burgerlijk Wetboek, Burgerlijk Proceswetboek, Consumentenwet en Grondwet als geconsolideerde HTML; robots.txt laat /document/ toe; voorwaarden van het portaal niet nagelezen (#234, 22-12-2026)"},
    "CY": {"status": "geen_bron", "bron": "cylaw.org",
        "reden": "cylaw.org blokkeert met Cloudflare (403) en zijn robots.txt en voorwaarden verbieden crawlen zonder schriftelijke toestemming; de staatsdrukkerij (mof.gov.cy/gpo) sluit alles uit in robots.txt; het Publicatiebureau van de EU noemt geen officiële geconsolideerde verzameling (22-12-2026)"},
    "HU": {"status": "geen_bron", "bron": "Nemzeti Jogszabálytár (njt.jog.gov.hu)",
        "reden": "njt.jog.gov.hu (opvolger van njt.hu) is bereikbaar, maar de gebruiksvoorwaarden verbieden downloaden en opslaan voor een databank; magyarkozlony.hu heeft alleen staatsbladnummers als pdf; net.jogtar.hu vraagt toestemming en vergoeding (22-12-2026)"},
    "IS": {"status": "geen_bron", "bron": "althingi.is",
        "reden": "althingi.is (lagasafn) blokkeert geautomatiseerde toegang met Cloudflare (403, ook op robots.txt); island.is/reglugerdir heeft alleen reglementen en government.is alleen losse Engelse vertalingen (22-12-2026)"},
    "XK": {"status": "importer", "bron": "Gazeta Zyrtare (gzk.rks-gov.net)",
        "reden": "importer `gzk_xk`: wet op de verbintenissen (ActID 2828, 1059 artikelen) en Grondwet (ActID 3702, 162 artikelen) als oorspronkelijke publicatie in HTML; robots.txt laat het toe; sinds 25-12-2026 ook vennootschappen, gegevensbescherming, zakenrecht, civiele procedure, familie, erfrecht, arbeid en strafrecht (#470); de wet op de consumentenbescherming (06/L-034) ontbreekt: haar ActID is alleen via het zoekformulier (postbacks) te vinden (23-12-2026, #308)"},
    "MD": {"status": "importer", "bron": "Curtea Constituțională (constcourt.md)",
        "reden": "Engelse vertaling van de grondwet (143 artikelen met 106-1 en 106-2, wijzigingen tot 2016; art. 82 en 83 ontbreken in de bron) als pdf; legis.md blokkeert met Cloudflare, de codes ontbreken (23-12-2026)"},
    "MC": {"status": "importer", "bron": "LégiMonaco (legimonaco.mc)",
        "reden": "grondwet, acht codes (burgerlijk, handel, IPR, procesrecht, straf, zee, milieu) en de wetten op persoonsgegevens, digitale diensten en het arbeidscontract als geconsolideerde HTML; een lijst van alle wetten is er alleen via de zoekpagina (JavaScript); geen robots.txt en geen licentie gepubliceerd (#62, 23-12-2026; #470, 25-12-2026); noemer: niet vast te stellen; legimonaco.mc heeft geen sitemap (404), de map /tnc/ geeft 403 en een lijst is er alleen via de zoekpagina (JavaScript) (noemer nagelezen 02-01-2027, #559)"},
    "ME": {"status": "geen_bron", "bron": "Službeni list Crne Gore (sluzbenilist.me)",
        "reden": "robots.txt reserveert de inhoud (Content-Signal: ai-train=no, use=reference, art. 4 richtlijn 2019/790), zoals bij de LII-sites; bovendien tonen de registerpagina's (/propisi/<id>) geen volledige tekst; zakoni.skupstina.me heeft hetzelfde voorbehoud (22-12-2026)"},
    "MK": {"status": "geen_bron", "bron": "Služben vesnik (slvesnik.com.mk)",
        "reden": "het certificaat is te controleren zodra het ontbrekende tussencertificaat is aangevuld, en robots.txt laat alles toe; maar de database met alle wetten zit achter een abonnement en op pravda.gov.mk zijn geen vrije volledige teksten van de kernwetten gevonden (22-12-2026)"},
    "RS": {"status": "importer", "bron": "Pravno-informacioni sistem (pravno-informacioni-sistem.rs)",
        "reden": "tekst gelezen op 22-12-2026; Zakon o obligacionim odnosima, grondwet, vennootschapswet, consumentenwet en wet op het burgerlijk geding als geconsolideerde HTML (#316, 23-12-2026). Volledig register sinds 02-01-2027: de rubriekenboom onder 458 (reg.pravno-informacioni-sistem.rs/api: regAreas en lawsAndSubareas) geeft 728 geldende Закон, Законик en Устав (725 met ELI-pad via GetEliInfoByGuid, 3 op guid); met de twee kernwetten die niet in de boom staan (ZOO 1978 en de oude ZZP 2021/88) telt de noemer 730. robots.txt laat alles toe, geen Crawl-delay. Geschat 200 MB ruwe HTML, ongeveer twee nachten aanvullen (#550)"},
    "RU": {"status": "importer", "bron": "kremlin.ru (Банк документов)",
        "reden": "importer voor de Grondwet en het Burgerlijk Wetboek als HTML; CC BY 4.0; tien seconden per verzoek (23-12-2026); noemer: geen; robots.txt van kremlin.ru sluit /search uit en de Банк документов is een lijst van ondertekende stukken, zonder geldigheid (noemer nagelezen 02-01-2027, #559)"},
    "SM": {"status": "geen_bron", "bron": "Consiglio Grande e Generale (consigliograndeegenerale.sm)",
        "reden": "robots.txt sluit een lijst AI-bots en AI-agenten uit, waaronder die van Anthropic; geen omweg, teksten niet gelezen (nagekeken 23-12-2026)"},
    "SI": {"status": "importer", "bron": "Pravno-informacijski sistem (pisrs.si)",
        "reden": "tekst gelezen op 22-12-2026; Obligacijski zakonik, grondwet, ZGD-1, ZVPot-1 en ZPP als JSON uit PISRS; de ZMZPP ontbreekt (#316, 23-12-2026); blijft een selectie van kernwetten: er is geen lijst van geldende wetten buiten /iskanje (uitgesloten in robots.txt) en de API geeft geen lijst zonder die zoekfunctie (nagelezen 02-01-2027, #528)"},
    "UA": {"status": "geen_bron", "bron": "zakon.rada.gov.ua en data.rada.gov.ua (open data)",
        "reden": "zakon.rada.gov.ua antwoordt met een AWS WAF-controle (HTTP 202, leeg) en data.rada.gov.ua sluit alles uit in robots.txt en verwijst door naar dezelfde controle; data.gov.ua geeft bij het zoeken een Cloudflare-blokkade (22-12-2026)"},
    "VA": {"status": "importer", "bron": "Vaticaanstad (vaticanstate.va)",
        "reden": "importer `vaticanstate`: alleen de Legge fondamentale van 31 juli 2026 (pdf, 25 artikelen); robots.txt verbiedt alleen systeemmappen; de overige wetten staan als losse pdf's per onderwerp en het burgerlijk recht is grotendeels Italiaans recht dat via de wet op de rechtsbronnen wordt overgenomen, die wet is niet gevonden (23-12-2026, #308)"},
    "GG": {"status": "geen_bron", "bron": "Guernsey Legal Resources (www.guernseylegalresources.gg)",
        "reden": "blokkeert met Cloudflare (403, ook op robots.txt); geen andere officiële tekstbron gevonden (22-12-2026)"},
    "IM": {"status": "geen_bron", "bron": "Isle of Man legislation (legislation.gov.im)",
        "reden": "wisselend: de lijst op /cms/legislation/current/by-title.html laadde één keer met honderden pdf-links en een toegestane robots.txt, maar de pdf's en daarna ook robots.txt gaven een captcha (HTTP 202); geen omweg (22-12-2026)"},
    "RVE": {"status": "importer", "bron": "Basiswettenbestand (reeks BWBV) en Verdragenbank",
        "reden": "importer `rve`: 153 van de 233 verdragen, namelijk die in de Nederlandse Verdragenbank staan, met partijen en voorbehouden; coe.int en rm.coe.int weigeren geautomatiseerde verzoeken (Cloudflare, 403) en worden niet bevraagd (#80, 23-12-2026)"},
    "ES-CT": {"status": "importer", "bron": "BOE, legislación consolidada (boe.es, open data)",
        "reden": "importer `boe`: zes boeken van het Codi civil de Catalunya, Codi de consum en cassatie; Spaanse vertaling van het BOE, handels- en procesrecht staan bij ES; dekking tegen de geldende wetten van de gemeenschap in het BOE (#184, 23-12-2026)"},
    "ES-AR": {"status": "importer", "bron": "BOE, legislación consolidada (boe.es, open data)",
        "reden": "importer `boe`: Código del Derecho Foral, consumentenrecht en cassatie; Spaanse vertaling van het BOE, handels- en procesrecht staan bij ES; dekking tegen de geldende wetten van de gemeenschap in het BOE (#184, 23-12-2026)"},
    "ES-NC": {"status": "importer", "bron": "BOE, legislación consolidada (boe.es, open data)",
        "reden": "importer `boe`: Fuero Nuevo en consumentenstatuut; Spaanse vertaling van het BOE, handels- en procesrecht staan bij ES; dekking tegen de geldende wetten van de gemeenschap in het BOE (#184, 23-12-2026)"},
    "ES-PV": {"status": "importer", "bron": "BOE, legislación consolidada (boe.es, open data)",
        "reden": "importer `boe`: Ley de Derecho Civil Vasco, consumentenstatuut en cassatie; Spaanse vertaling van het BOE, handels- en procesrecht staan bij ES; dekking tegen de geldende wetten van de gemeenschap in het BOE (#184, 23-12-2026)"},
    "ES-GA": {"status": "importer", "bron": "BOE, legislación consolidada (boe.es, open data)",
        "reden": "importer `boe`: Ley de derecho civil de Galicia, consumentenrecht en cassatie; Spaanse vertaling van het BOE, handels- en procesrecht staan bij ES; dekking tegen de geldende wetten van de gemeenschap in het BOE (#184, 23-12-2026)"},
    "ES-IB": {"status": "importer", "bron": "BOE, legislación consolidada (boe.es, open data)",
        "reden": "importer `boe`: Compilación, erfovereenkomsten en consumentenrecht; Spaanse vertaling van het BOE, handels- en procesrecht staan bij ES; dekking tegen de geldende wetten van de gemeenschap in het BOE (#184, 23-12-2026)"},
    # Afrika, tweede ronde (22-12-2026)
    "DZ": {"status": "importer", "bron": "Journal officiel (joradp.dz)",
        "reden": "grondwet (2020) uit het staatsblad; het Code civil van 1975 en de oudere wetboeken zijn scans, geconsolideerde teksten zijn er niet; geen licentie gepubliceerd (#314, 23-12-2026)"},
    "AO": {"status": "importer", "bron": "LEX.AO (lex.ao)",
        "reden": "grondwet (herziening 2021, volledig herpubliceerd) en zes wetten uit 2020–2024 als markdown; gratis openbare verzameling, geen overheidssite; Código Civil staat er niet in deze jaren (23-12-2026); noemer: geen; robots.txt laat alles toe (alleen /*.pdf$ is uitgesloten), maar llms.txt telt 4.865 diploma's uit 2020–2026 (wetten, decreten, avisos en instructies door elkaar, zonder geldigheid) en de jaren daarvoor staan niet in de index (noemer nagelezen 02-01-2027, #547)"},
    "BJ": {"status": "geen_bron", "bron": "Secrétariat général du Gouvernement (sgg.gouv.bj)",
        "reden": "de pdf's zijn scans: de nieuwste zonder tekstlaag, en de OCR van de grondwetsherziening van 2019 is te slecht om als wettekst te tonen (\"lo\" voor \"la\", cijfers als letters) (#314, 23-12-2026)"},
    "BW": {"status": "geen_bron", "bron": "Laws of Botswana (elaws.gov.bw)",
        "reden": "elaws.gov.bw biedt een certificaat dat niet bij de hostnaam hoort; laws.gov.bw bestaat niet; botswanalaws.com is een commerciële uitgave; BotswanaLII valt af (Cloudflare) (22-12-2026)"},
    "BF": {"status": "importer", "bron": "LegiBurkina (legiburkina.gov.bf)",
        "reden": "de grondwet (herzien tot 2015) via het officiële portaal; het arbeidswetboek van 2026, het milieu-, bos- en gemeentewetboek zijn scans zonder tekstlaag, van het wetboek van strafrecht biedt het portaal alleen de versie van 2004 en een burgerlijk wetboek of personen- en familiewetboek is er niet gevonden (23-12-2026); noemer: geen; robots.txt laat alles toe (lege Disallow), maar de openbare pagina's geven geen lijst van geldende wetten (/lois bestaat niet) (noemer nagelezen 02-01-2027, #547)"},
    "BI": {"status": "geen_bron", "bron": "Présidence (presidence.gov.bi)",
        "reden": "tekst nog niet gelezen: de grondwet van 2018, het mijnwetboek, het kieswetboek en de wet op de sociale bescherming zijn scans zonder tekstlaag (mediabibliotheek via de WordPress-API nagekeken, 23-12-2026)"},
    "CV": {"status": "importer", "bron": "Presidência da República (presidencia.cv)",
        "reden": "de grondwet (herziening van 2010) als pdf; in het Boletim Oficial zijn geen wetboeken met tekstlaag gevonden (23-12-2026); noemer: geen; robots.txt sluit alleen /wp-admin/ uit, maar de sitemap heeft voor de downloads 29 bestanden die geen wetten zijn, en het Boletim Oficial staat er niet als lijst (noemer nagelezen 02-01-2027, #547)"},
    "CM": {"status": "geen_bron", "bron": "Présidence de la République du Cameroun (prc.cm), ministère de la Justice (minjustice.cm)",
        "reden": "prc.cm geeft de grondwet alleen als preambule en de wetteksten als scans zonder tekstlaag; minjustice.cm meldt 'PDF à venir'; geen import zonder OCR (22-12-2026)"},
    "CF": {"status": "geen_bron", "bron": "Centraal-Afrikaanse Republiek (geen officiële site)",
        "reden": "geen officiële site met wetteksten gevonden; losse teksten staan in FAOLEX en WIPO Lex, de grondwet bij de universiteit van Perpignan; te weinig voor de kernwetten (22-12-2026)"},
    "TD": {"status": "geen_bron", "bron": "Journal officiel (journalofficiel.td)",
        "reden": "officieel sinds mei 2026, maar achter Cloudflare (403, ook op robots.txt); geen omweg (22-12-2026)"},
    "KM": {"status": "importer", "bron": "Ministère de la Justice (justice.gouv.km)",
        "reden": "Code civil (1974) en strafvordering (2014) als pdf met tekstlaag; het strafwetboek is een scan en de grondwet is niet gevonden; geen licentie gepubliceerd (#314, 23-12-2026)"},
    "CG": {"status": "importer", "bron": "Secrétariat général du Gouvernement (sgg.cg)",
        "reden": "grondwet (2015) uit het Journal officiel; de wetboeken (arbeid, strafvordering, familie) zijn scans zonder tekstlaag; geen licentie gepubliceerd (#314, 23-12-2026)"},
    "CD": {"status": "geen_bron", "bron": "Journal officiel (journalofficiel.cd)",
        "reden": "tekst nog niet gelezen: robots.txt sluit /publications, /journals en /api/ uit; presidence.cd en cour-constitutionnelle.cd hebben geen grondwet of wetten als tekst gevonden; leganet.cd heeft een zelfondertekend certificaat en droitcongolais.info is privé (23-12-2026)"},
    "CI": {"status": "geen_bron", "bron": "Assemblée nationale (assnat.ci), SGG (sgg.gouv.ci)",
        "reden": "assnat.ci heeft alleen wetsvoorstellen en het eigen reglement, sgg.gouv.ci (staatsblad) een verlopen certificaat; loidici.biz is privé en tegen kopiëren beveiligd (22-12-2026)"},
    "DJ": {"status": "importer", "bron": "Journal officiel (journalofficiel.dj)",
        "reden": "arbeid, familie en consument via de API van het staatsblad, zoals afgekondigd; van het burgerlijk wetboek van 2018 staat de bijlage er niet in (23-12-2026); noemer: geen; robots.txt laat alles toe (lege Disallow), maar sitemap.xml bestaat niet (404) en de beginpagina geeft geen lijst van geldende teksten (noemer nagelezen 02-01-2027, #547)"},
    "EG": {"status": "importer", "bron": "Manshurat Qanuniya (manshurat.org)",
        "reden": "grondwet als HTML (node 14675); de wetboeken, ook de Code civil (node 69432), zijn scans zonder tekstlaag; robots.txt laat het toe (Crawl-delay 10); privéarchief, geen officiële bron (#203, 23-12-2026)"},
    "GQ": {"status": "importer", "bron": "Boletín Oficial del Estado (boe.gob.gq)",
        "reden": "Ley Fundamental als pdf met tekstlaag; robots.txt laat het toe; geen wetboeken gevonden (23-12-2026)"},
    "ER": {"status": "geen_bron", "bron": "WIPO Lex (wipo.int/wipolex)",
        "reden": "geen officiële site van het land gevonden; het Burgerlijk Wetboek van 2015 staat in WIPO Lex, maar de gebruiksvoorwaarden (§ 2.2) verbieden geautomatiseerde bevragingen en scraping (#313, 23-12-2026)"},
    "SZ": {"status": "geen_bron", "bron": "EswatiniLII (eswatinilii.org)",
        "reden": "de LII-site reserveert de teksten (Content-Signal use=reference) en blokkeert de wetspaden; geen andere officiële tekstbron gevonden (22-12-2026)"},
    "ET": {"status": "importer", "bron": "Ministry of Justice (justice.gov.et)",
        "reden": "Commercial Code 2021 uit de Federal Negarit Gazette; het Burgerlijk Wetboek van 1960 en de grondwet zijn daar niet gevonden (#313, 23-12-2026)"},
    "GA": {"status": "importer", "bron": "Journal officiel (journal-officiel.ga)",
        "reden": "de grondwet van 2024 als HTML; de rubriek codes-en-vigueurs toont alleen omslagen zonder tekst, dus geen wetboeken; geen robots.txt (23-12-2026)"},
    "GM": {"status": "geen_bron", "bron": "Ministry of Justice (moj.gm), Law Hub Gambia (lawhubgambia.com)",
        "reden": "moj.gm toont alleen lijsten van wetten en voorstellen; Law Hub Gambia is privé en de geteste pdf is een scan zonder tekst (22-12-2026)"},
    "GH": {"status": "geen_bron", "bron": "GhaLII (ghalii.org), Parliament of Ghana (repository.parliament.gh)",
        "reden": "ghalii.org weigert (403); de bibliotheek van het parlement is bereikbaar maar er is geen verzameling geldende wetten met tekst gevonden (22-12-2026)"},
    "GN": {"status": "importer", "bron": "Journal officiel (journal-officiel.sgg.gov.gn)",
        "reden": "Code civil 2019, strafwetboek en strafvordering als pdf met tekstlaag; grondwet ontbreekt (de site toont nog het overgangshandvest); geen licentie gepubliceerd (#314, 23-12-2026)"},
    "GW": {"status": "geen_bron", "bron": "Guinee-Bissau (geen officiële site)",
        "reden": "de sites van parlement en regering lossen niet op; geen andere bron met de kernwetten gevonden, alleen losse teksten in FAOLEX (22-12-2026)"},
    "KE": {"status": "importer", "bron": "Parliament of Kenya (parliament.go.ke)",
        "reden": "de grondwet van 2010 (264 artikelen) als pdf, robots.txt sluit het pad niet uit; Kenya Law wijst geautomatiseerd ophalen af, de wetten ontbreken (23-12-2026); noemer: geen; parliament.go.ke heeft alleen een pagina met recent aangenomen wetten, ook wijzigingswetten, en Kenya Law wijst geautomatiseerd ophalen af (noemer nagelezen 02-01-2027, #559)"},
    "LS": {"status": "geen_bron", "bron": "LesLII (lesotholii.org)",
        "reden": "lesotholii.org reserveert de teksten (Content-Signal: use=reference, art. 4 richtlijn 2019/790) en geeft 403 op de wetspaden; gov.ls is bereikbaar maar heeft geen wettenverzameling (22-12-2026)"},
    "LR": {"status": "geen_bron", "bron": "Ministry of Justice (moj.gov.lr)",
        "reden": "heeft enkele wetten als pdf, maar de geteste zijn scans zonder tekstlaag; legislature.gov.lr lost niet op en LiberLII zit achter Cloudflare (22-12-2026)"},
    "LY": {"status": "geen_bron", "bron": "DCAF Security Legislation (security-legislation.ly)",
        "reden": "bereikbaar en toegestaan, maar een verzameling van een stichting over veiligheidsrecht zonder de kernwetten; lawsociety.ly sluit zijn sitemap af (403) (22-12-2026)"},
    "MG": {"status": "geen_bron", "bron": "CNLEGIS (cnlegis.gov.mg)",
        "reden": "robots.txt sluit AI-agenten uit, waaronder die van Anthropic; geen omweg (#317, 23-12-2026)"},
    "ML": {"status": "importer", "bron": "Secrétariat général du Gouvernement (sgg-mali.ml)",
        "reden": "verbintenissenrecht, familiewetboek, strafwetboek en strafvordering (2024) en burgerlijk proces als pdf met tekstlaag; grondwet ontbreekt; geen licentie gepubliceerd (#314, 23-12-2026)"},
    "MR": {"status": "geen_bron", "bron": "Secrétariat général du Gouvernement (msgg.gov.mr)",
        "reden": "robots.txt verbiedt alles (Disallow: /); geen andere officiële tekstbron gevonden (22-12-2026)"},
    "MU": {"status": "importer", "bron": "National Assembly (mauritiusassembly.govmu.org), FSC (fscmauritius.org)",
        "reden": "Companies Act, Data Protection Act en Workers' Rights Act als pdf; grondwet en Code civil niet gevonden, Insolvency Act heeft een onleesbare tekstlaag (#313, 23-12-2026); noemer: geen; de pagina Acts van de National Assembly geeft wetten zoals aangenomen, ook wijzigingswetten, zonder geldigheid (noemer nagelezen 02-01-2027, #559)"},
    "MA": {"status": "importer", "bron": "Bulletin officiel (sgg.gov.ma) en Adala (adala.justice.gov.ma)",
        "reden": "vijftien codes en wetten als geconsolideerde Franse pdf uit Adala, gevonden via de mappagina's; geen robots.txt en geen licentie gepubliceerd (#203, 23-12-2026); noemer: niet vast te stellen; adala.justice.gov.ma was op 02-01-2027 vanaf onze server niet bereikbaar (geen antwoord binnen 25 seconden, ook robots.txt niet), en sgg.gov.ma geeft op de pagina Législation ontwerpen en losse teksten zonder geldigheid; opnieuw kijken bij een volgende controle (noemer nagelezen 02-01-2027, #559)"},
    "MZ": {"status": "geen_bron", "bron": "Imprensa Nacional (inm.gov.mz)",
        "reden": "inm.gov.mz geeft een time-out; parlamento.mz is bereikbaar maar heeft alleen enkele losse stukken en ts.gov.mz stuurt naar een botcontrole (22-12-2026)"},
    "NA": {"status": "geen_bron", "bron": "Legal Assistance Centre (lac.org.na)",
        "reden": "tekst gelezen op 22-12-2026; de enige gevonden teksten, ook de grondwet, zijn geannoteerde uitgaven van een stichting (All Rights Reserved, geen hergebruikvoorwaarden); parliament.na, gov.na en lrdc.gov.na gaven een time-out; niets ingelezen (#312, 23-12-2026); indeling: kan niet (alleen geannoteerde uitgaven met All Rights Reserved; officiële sites gaven een time-out), 01-01-2027"},
    "NE": {"status": "geen_bron", "bron": "Niger (gouv.ne, justice.gouv.ne)",
        "reden": "gouv.ne is in onderhoud en justice.gouv.ne heeft een certificaat dat niet bij de hostnaam hoort; geen andere tekstbron gevonden (22-12-2026)"},
    "NG": {"status": "importer", "bron": "PLAC, Laws of the Federation (placng.org/lawsofnigeria)",
        "reden": "negen federale wetten als HTML en pdf, stand 31 december 2002; grondwet en FCCPA 2018 zijn scans, CAMA 2020 ontbreekt; geen robots.txt; van een stichting, niet officieel (#203, 23-12-2026); noemer: geen; de lijst van PLAC (geen robots.txt, 404) telt 546 titels, maar is de compilatie met de stand van 31 december 2002, zonder wat later is ingetrokken of vervangen (noemer nagelezen 02-01-2027, #559)"},
    "RW": {"status": "importer", "bron": "Amategeko (amategeko.gov.rw)",
        "reden": "negen wetten uit de drietalige Official Gazette, Engelse kolom; wijzigingswetten niet verwerkt (#317, 23-12-2026)"},
    "ST": {"status": "geen_bron", "bron": "Sao Tomé en Principe (parlamento.st)",
        "reden": "parlamento.st geeft een time-out en de andere officiële sites lossen niet op; geen andere bron met de kernwetten gevonden (22-12-2026)"},
    "SYC": {"iso": "SC", "status": "importer", "bron": "Judiciary (judiciary.sc), Official Gazette (gazette.sc)",
        "reden": "grondwet, Civil Code, Code of Civil Procedure en Data Protection Act als pdf; vennootschaps- en consumentenrecht ontbreken (#313, 23-12-2026)"},
    "SL": {"status": "importer", "bron": "Sierra Leone Web (sierra-leone.org)",
        "reden": "grondwet, consumentenwet en faillissementswet als pdf, zoals aangenomen; Companies Act 2009 en Criminal Procedure Act 1965 hebben kantlijnkoppen die de importer maar deels leest; privésite als tweede bron, parliament.gov.sl heeft een ongeldig certificaat (#313, 23-12-2026)"},
    "SO": {"status": "geen_bron", "bron": "Ministry of Justice (moj.gov.so)",
        "reden": "bereikbaar maar zonder wetteksten; de verzameling van Roma Tre bestaat uit scans (22-12-2026)"},
    "SS": {"status": "geen_bron", "bron": "Ministry of Justice (mojca.gov.ss)",
        "reden": "het certificaat van mojca.gov.ss is verlopen; bij de WTO staan enkele wetten voor de toetreding, zoals de Contract Act 2008, te weinig voor de kernwetten (22-12-2026)"},
    "SD": {"status": "geen_bron", "bron": "Sudan Laws (moj.gov.sd/sudanlaws)",
        "reden": "geeft alleen een lege hostingpagina; WIPO Lex heeft enkel losse wetten over intellectueel eigendom (22-12-2026)"},
    "TZ": {"status": "importer", "bron": "Office of the Attorney General (oagmis.oag.go.tz)",
        "reden": "acht wetten uit de herziene editie als pdf; de grondwet staat niet in de lijst (#313, 23-12-2026)"},
    "TG": {"status": "geen_bron", "bron": "Journal officiel (jo.gouv.tg)",
        "reden": "robots.txt van jo.gouv.tg verbiedt alles (Disallow: /) en legitogo.gouv.tg heeft een verlopen certificaat (22-12-2026)"},
    "TN": {"status": "geen_bron", "bron": "Législation tunisienne (legislation.tn), IORT (iort.gov.tn)",
        "reden": "beide officiële sites zijn niet bereikbaar; legislation-securite.tn (DCAF) heeft alleen veiligheidsrecht en jurisitetunisie.com is privé (22-12-2026)"},
    "UG": {"status": "geen_bron", "bron": "ULII (ulii.org), Parliament (parliament.go.ug)",
        "reden": "ulii.org reserveert de teksten (Content-Signal) en blokkeert de wetspaden; op parliament.go.ug is geen wettenlijst gevonden en ulrc.go.ug heeft een ongeldig certificaat (22-12-2026)"},
    "ZM": {"status": "importer", "bron": "National Assembly (parliament.gov.zm)",
        "reden": "vennootschapswet en arbeidswet zoals afgekondigd; de grondwet staat er alleen als wijzigingswet en invoeringswet van 2016, niet geconsolideerd (23-12-2026); niet uitbreiden: het gebruiksbeleid van de site (/node/3595) vraagt toestemming van de Clerk voor reproductie van de stukken (25-12-2026, #470)"},
    "ZW": {"status": "importer", "bron": "Veritas Zimbabwe (veritaszim.net)",
        "reden": "de grondwet (geconsolideerd 2023) en zeven wetten (vennootschappen, consument, gegevens, arbeid, huwelijk, kadaster, strafrecht) als pdf; van een stichting; Insolvency Act en Movable Property Security Interests Act zijn scans met slechte OCR en ontbreken (23-12-2026; #470, 25-12-2026)"},
    "OHADA": {"status": "geen_bron", "bron": "OHADA (www.ohada.org, biblio.ohada.org)",
        "reden": "www.ohada.org is bereikbaar, maar de pdf van de Acte uniforme over bemiddeling geeft 404 en de overige Actes uniformes staan als scans op biblio.ohada.org; ohada.com verbiedt alles in robots.txt (22-12-2026)"},
    # Amerika, tweede ronde (22-12-2026)
    "AR": {"status": "importer", "bron": "Argentina.gob.ar, Normativa (InfoLEG)",
        "reden": "importer voor het Código Civil y Comercial, de Grondwet en de consumentenwet als HTML; CC BY 4.0; Crawl-delay 10 (23-12-2026)"},
    "AG": {"status": "importer", "bron": "Political Database of the Americas (pdba.georgetown.edu), tweede bron",
        "reden": "laws.gov.ag heeft alleen scans met een OCR-laag waarin de kantlijnkopjes door de tekst lopen; grondwet van 1981 (126 artikelen, art. 72 ontbreekt in de bron) als tweede bron, publiek domein; latere wijzigingen en wetten ontbreken (23-12-2026); noemer: geen; pdba.georgetown.edu geeft een 404 voor robots.txt en heeft alleen de grondwet, en laws.gov.ag heeft alleen scans; er is geen lijst van geldende wetten (noemer nagelezen 02-01-2027, #547)"},
    "BB": {"status": "geen_bron", "bron": "Barbados Parliament Statutes Online (barbadosparliament-laws.com)",
        "reden": "robots.txt verbiedt alles behalve enkele met naam genoemde clients; barbadosparliament.com heeft alleen wetsvoorstellen en oag.gov.bb geen teksten; geen omweg (22-12-2026); PDBA heeft alleen de grondwet van 1966 met wijzigingen tot 2003, van vóór de republiek van 2021: niet ingelezen (23-12-2026)"},
    "BZ": {"status": "importer", "bron": "Political Database of the Americas (pdba.georgetown.edu), tweede bron",
        "reden": "de grondwet met wijzigingen tot 1988 uit een tweede bron; latere wijzigingen ontbreken. De wettenlijst op agm.gov.bz wordt geladen met een POST met sessie- en CSRF-token; niet nagebootst (23-12-2026)"},
    "BO": {"status": "importer", "bron": "LexiVox (lexivox.org)",
        "reden": "grondwet, Código Civil, Código de Comercio, Código Procesal Civil en Ley 453 als HTML; private tweede bron, tekst zonder latere wijzigingen; geen robots.txt; de officiële gaceta lost niet op (23-12-2026)"},
    "CO": {"status": "importer", "bron": "Political Database of the Americas (pdba.georgetown.edu), tweede bron",
        "reden": "de officiële site verbiedt reproductie; grondwet van 1991 met hervormingen tot 2009 (380 artikelen) als tweede bron, publiek domein; codes ontbreken (23-12-2026)"},
    "CR": {"status": "importer", "bron": "SINALEVI (Procuraduría General de la República, sinalevi.go.cr)",
        "reden": "bereikbaar, robots.txt 404; de pagina haalt de tekst met een POST op /ResultadosNormativa/_CargarTextoCompleto (idFichaNorma, versie), een vaste URL per norm bestaat niet; geldende tekst als HTML in JSON: Constitución Política (norm 871, 197 artikelen) en Código Civil (norm 15437, ca. 1400 artikelen); sinds 25-12-2026 ook handel, consument (Ley 7472), gegevensbescherming (Ley 8968), arbeid, burgerlijke rechtsvordering, familie en strafrecht (#470); een lijst van alle normen is er niet omdat de zoekfunctie een HTTP 500 geeft (22-12-2026)"},
    "CU": {"status": "geen_bron", "bron": "Gaceta Oficial de la República de Cuba (gacetaoficial.gob.cu)",
        "reden": "antwoordt met 403, ook op robots.txt; parlamentocubano.gob.cu en minjus.gob.cu zijn bereikbaar maar de geprobeerde wetspagina's bestaan niet (22-12-2026); PDBA heeft alleen de vervangen grondwet van 1976: niet ingelezen (23-12-2026)"},
    "DM": {"status": "importer", "bron": "Political Database of the Americas (pdba.georgetown.edu), tweede bron",
        "reden": "de grondwet met wijzigingen tot 1984 uit een tweede bron; op dominica.gov.dm sluit robots.txt de downloadmap /phocadownload/ uit (23-12-2026)"},
    "DO": {"status": "importer", "bron": "Consultoría Jurídica del Poder Ejecutivo (consultoria.gov.do)",
        "reden": "tekst gelezen op 22-12-2026; grondwet als pdf (278 artikelen); wetboeken nog niet (#316, 23-12-2026); indeling: kan nu (grondwet als pdf, 278 artikelen; robots.txt laat alles behalve /oficina-virtual/dashboard en /api/admin toe; wetten via het portaal /consultas?tab=legislacion), 01-01-2027; wetboeken niet ingelezen: het portaal laadt de lijst met een POST op /api/consultas/search achter een Cloudflare-controle (\"Just a moment…\"), de GET /api/consultas/catalog geeft zonder bekende parameters een lege lijst, en de voorwaarden (/terminos) verbieden scraping die de dienst belast; geen omweg, aantal niet te tellen (02-01-2027, #526)"},
    "EC": {"status": "importer", "bron": "Asamblea Nacional (asambleanacional.gob.ec)",
        "reden": "Constitución als pdf met tekstlaag; robots.txt laat het toe; de wetboeken alleen niet-geconsolideerd uit het Registro Oficial (23-12-2026)"},
    "SV": {"status": "importer", "bron": "Asamblea Legislativa (asamblea.gob.sv)",
        "reden": "tekst gelezen op 22-12-2026; de geconsolideerde grondwet als pdf, met het ontbrekende tussencertificaat in de repo; de wetboeken staan daar niet geconsolideerd (#316, 23-12-2026); indeling: kan met een andere bron (grondwet kan nu; voor de wetboeken een andere bron dan asamblea.gob.sv, dat op 01-01-2027 geen verbinding gaf), 01-01-2027"},
    "GD": {"status": "importer", "bron": "Political Database of the Americas (pdba.georgetown.edu), tweede bron",
        "reden": "laws.gov.gd geeft HTTP 500; grondwet van 1973 (111 artikelen) als tweede bron, publiek domein; kopjes, latere wijzigingen en wetten ontbreken (23-12-2026)"},
    "GT": {"status": "importer", "bron": "Political Database of the Americas (pdba.georgetown.edu), tweede bron",
        "reden": "de officiële sites zijn niet te gebruiken (congreso.gob.gt antwoordt met een Incapsula-blokkade); grondwet van 1985 met de hervormingen van 1993 (280 artikelen) als tweede bron, publiek domein; burgerlijk wetboek en andere codes ontbreken (23-12-2026)"},
    "GY": {"status": "importer", "bron": "Political Database of the Americas (pdba.georgetown.edu), tweede bron",
        "reden": "de grondwet-pdf van parliament.gov.gy is AES-versleuteld en de wetten zijn scans; grondwet van 1980 met de hervormingen van 1996 (231 artikelen, art. 105 ontbreekt in de bron) als tweede bron, publiek domein; latere wijzigingen en wetten ontbreken (23-12-2026)"},
    "HT": {"status": "importer", "bron": "Political Database of the Americas (pdba.georgetown.edu), tweede bron",
        "reden": "de officiële sites zijn niet te gebruiken; grondwet van 1987 (298 artikelen) als tweede bron, ZONDER de herziening van 2011; de codes ontbreken (23-12-2026)"},
    "HN": {"status": "importer", "bron": "Tribunal Superior de Cuentas, biblioteca (tsc.gob.hn)",
        "reden": "Constitución en de codes voor familie, civiel proces, arbeid en belasting als pdf met tekstlaag; robots.txt laat het toe; Código Civil en Código de Comercio daar niet gevonden (23-12-2026)"},
    "JM": {"status": "geen_bron", "bron": "Laws of Jamaica (laws.moj.gov.jm)",
        "reden": "de officiële bibliotheek is bereikbaar, maar de herziene wetten zijn scans met onbetrouwbare tekstherkenning (\"Consequrlrccs\", kantlijnnoten door de wettekst, nummers als \"25.41)\"); de Limitation of Actions Act heeft geen tekstlaag; bekeken: onder meer Companies, Consumer Protection en Interpretation Act (23-12-2026)"},
    "MX": {"status": "importer", "bron": "Orden Jurídico Nacional (ordenjuridico.gob.mx)",
        "reden": "alle 302 federale wetten als HTML: zes in het register, de rest in de nachtronde (#570; eerst zes, 23-12-2026); de tekst kan achterlopen op diputados.gob.mx, dat een time-out geeft; het recht van de deelstaten ontbreekt (#316); noemer: ja, 302 federale wetten; ordenjuridico.gob.mx heeft geen robots.txt (404) en /leyes.php geeft de hele lijst met de datum van de laatste hervorming (de 135 reglamentos staan apart) (noemer nagelezen 02-01-2027, #559)"},
    "NI": {"status": "importer", "bron": "Asamblea Nacional de Nicaragua (legislacion.asamblea.gob.ni)",
        "reden": "grondwet, burgerlijk wetboek, procescode en consumentenwet (23-12-2026); het wetboek van koophandel staat er alleen als uitgave uit 1949 met commentaar (#316)"},
    "PA": {"status": "importer", "bron": "Ministerio Público de Panamá (ministeriopublico.gob.pa)",
        "reden": "tekst gelezen op 22-12-2026; grondwet als pdf (328 artikelen); wetboeken nog niet (#316, 23-12-2026); indeling: kan nu voor de grondwet (pdf, 328 artikelen); kan met een andere bron voor de wetboeken, want de Gaceta Oficial zit achter een botblokkade (Incapsula) die we niet omzeilen, 01-01-2027"},
    "PY": {"status": "importer", "bron": "Political Database of the Americas (pdba.georgetown.edu), tweede bron",
        "reden": "bacn.gov.py geeft een fout (22 en 23-12-2026); grondwet van 1992 (291 artikelen) als tweede bron, zonder de wijziging van artikel 120 uit 2011; de codes ontbreken (23-12-2026)"},
    "PE": {"status": "importer", "bron": "MINJUS, officiële uitgaven op gob.pe",
        "reden": "grondwet (december 2025) en burgerlijk wetboek in de uitgave van augustus 2014; SPIJ geeft een time-out (23-12-2026, #316); noemer: niet vast te stellen; SPIJ (spij.minjus.gob.pe) gaf op 02-01-2027 geen antwoord, ook niet op robots.txt, en gob.pe heeft losse uitgaven en geen lijst van geldende wetten (noemer nagelezen 02-01-2027, #559)"},
    "KN": {"status": "importer", "bron": "Political Database of the Americas (pdba.georgetown.edu), tweede bron",
        "reden": "de gebruiksvoorwaarden van lawcommission.gov.kn verbieden hergebruik; grondwet van 1983 (120 artikelen) als tweede bron, publiek domein; latere wijzigingen en wetten ontbreken (23-12-2026)"},
    "LC": {"status": "importer", "bron": "Revised Laws of Saint Lucia (attorneygeneralchambers.com)",
        "reden": "Civil Code en vier wetten uit de herziene uitgave 2023, één HTML-pagina per onderdeel; de grondwet staat er niet in; robots.txt laat het toe; voorwaarden niet gevonden (23-12-2026)"},
    "VC": {"status": "geen_bron", "bron": "Saint Vincent (assembly.gov.vc, legal.gov.vc)",
        "reden": "beide zijn bereikbaar na aanvulling van het tussencertificaat, maar een lijst van wetten is niet gevonden (de geprobeerde pagina's geven 404) (22-12-2026)"},
    "SR": {"status": "importer", "bron": "Political Database of the Americas (pdba.georgetown.edu), tweede bron",
        "reden": "dna.sr verbiedt overname en publiceert scans; grondwet van 1987 met de herziening van 1992 (186 artikelen, Nederlands) als tweede bron; de wetboeken ontbreken (23-12-2026)"},
    "TT": {"status": "geen_bron", "bron": "Laws of Trinidad and Tobago (rgd.legalaffairs.gov.tt, laws.gov.tt)",
        "reden": "de wettenlijst op laws.gov.tt geeft HTTP 503 en er is geen robots.txt (404); rgd.legalaffairs.gov.tt biedt geen volledige certificaatketen; bij herstel is dit een goede bron (23-12-2026)"},
    "VE": {"status": "importer", "bron": "Political Database of the Americas (pdba.georgetown.edu), tweede bron",
        "reden": "de officiële sites geven geen verbinding; grondwet van 1999 met het amendement van 2009 (350 artikelen) als tweede bron; de codes ontbreken (23-12-2026)"},
    # Azië en Midden-Oosten, tweede ronde (22-12-2026)
    "AF": {"status": "geen_bron", "bron": "Ministry of Justice (moj.gov.af, laws.moj.gov.af)",
        "reden": "beide geven een time-out; laws.af van de universiteit van Kabul zit achter Cloudflare en law.acku.edu.af geeft 404 (22-12-2026)"},
    "AM": {"status": "importer", "bron": "ARLIS (arlis.am)",
           "reden": "Burgerlijk Wetboek (1323 artikelen) en Grondwet (220 artikelen) als HTML op /hy/acts/<id>; geen robots.txt en geen licentie, alleen een copyrightregel van het ministerie van Justitie; vennootschaps-, consumenten- en procesrecht nog niet (23-12-2026); noemer: niet vast te stellen; arlis.am geeft 404 voor robots.txt en er is geen lijst van geldende wetten gevonden, alleen de akten zelf (noemer nagelezen 02-01-2027, #547)"},
    "AZ": {"status": "geen_bron", "bron": "e-qanun.az",
        "reden": "het adres bestaat, maar de naamserver van onze server kan het niet opzoeken (openbare naamservers wel); eerst dat oplossen, dan opnieuw kijken; geen omweg gebouwd (22-12-2026)"},
    "BH": {"status": "geen_bron", "bron": "Legislation and Legal Opinion Commission (lloc.gov.bh)",
           "reden": "de tekst is als HTML leesbaar, maar de gebruiksvoorwaarden (/page/الشروط والاحكام) verklaren de inhoud auteursrechtelijk beschermd en ander gebruik een inbreuk (23-12-2026)"},
    "BD": {"status": "geen_bron", "bron": "Bangladesh Laws (bdlaws.minlaw.gov.bd)",
        "reden": "nu een time-out vanaf de server; eerder die dag wel bereikbaar met pagina's per wet, maar zonder licentie of voorwaarden voor hergebruik (22-12-2026)"},
    "BT": {"status": "importer", "bron": "Judiciary of Bhutan (judiciary.gov.bt)",
        "reden": "Contract Act, Sale of Goods Act, Evidence Act en procesrecht als pdf; grondwet en Companies Act 2016 gaven 404, de Consumer Protection Act is er alleen in Dzongkha (#312, 23-12-2026); noemer: geen; robots.txt laat alles toe, maar sitemap.xml noemt alleen de beginpagina (noemer nagelezen 02-01-2027, #547)"},
    "BN": {"status": "geen_bron", "bron": "Attorney General's Chambers (agc.gov.bn)",
        "reden": "tekst gelezen op 22-12-2026; de BRULAW-pagina's geven alleen losse besluiten; de geconsolideerde wetten en grondwet verkoopt de Law Library of zijn er op aanvraag (#315, 23-12-2026); indeling: kan met toestemming of aankoop (de Law Library verkoopt de geconsolideerde wetten op aanvraag; agc.gov.bn heeft geen robots.txt), 01-01-2027"},
    "KH": {"status": "importer", "bron": "Council for the Development of Cambodia (cdc.gov.kh)",
        "reden": "tekst gelezen op 22-12-2026; Law on Commercial Enterprises en Decree 38 (contracten) in Engelse vertaling als pdf; de grondwet staat er alleen als tekst van 1993 zonder latere herzieningen en het Burgerlijk Wetboek van 2007 is niet gevonden (#315, 23-12-2026); indeling: kan met een andere bron (twee wetten in Engelse vertaling kunnen nu; voor grondwet met herzieningen en Burgerlijk Wetboek een andere bron; cdc.gov.kh gaf op 01-01-2027 een 520), 01-01-2027"},
    "CN": {"status": "importer", "bron": "Chinese Wikisource (zh.wikisource.org)",
        "reden": "zeven kernwetten uit Wikisource (tweede bron, CC BY-SA); de officiële databank flk.npc.gov.cn verbiedt geautomatiseerd ophalen in robots.txt (#485, 26-12-2026)"},
    "IN": {"status": "importer", "bron": "Zenodo-dataset van de Central Acts (afgeleid van India Code)",
        "reden": "vijf kernwetten (Contract Act, Sale of Goods Act, Companies Act 2013, Consumer Protection Act 2019, CPC) uit de CC BY 4.0-dataset, stand 2020 (#487, 27-12-2026), en de Grondwet (stand 1 mei 2024) en de DPDP Act 2023 uit de officiële pdf's van legislative.gov.in en meity.gov.in (#504, 28-12-2026); India Code zelf gaf op 27-12-2026 een HTTP 500 op robots.txt en is niet gebruikt; noemer: geen; India Code geeft op /robots.txt nu de app zelf terug (HTTP 200, HTML) en is niet gebruikt, en de Zenodo-dataset heeft de stand van 2020 (noemer nagelezen 02-01-2027, #559)"},
    "IR": {"status": "geen_bron", "bron": "Onderzoekscentrum van het parlement (rc.majlis.ir)",
           "reden": "de verbinding wordt vanaf de server bij TLS verbroken, ook voor robots.txt; op 22-12-2026 was het Burgerlijk Wetboek er nog als HTML te lezen; geen omweg gebouwd (23-12-2026)"},
    "IQ": {"status": "geen_bron", "bron": "Iraqi Legal Database (iraqld.e-sjc-services.iq)",
        "reden": "verwijst door naar een beveiligingspagina (403); de sites van parlement en presidentschap zitten achter Cloudflare en het ministerie van Justitie geeft een time-out (22-12-2026)"},
    "IL": {"status": "importer", "bron": "Knesset (knesset.gov.il, OData) en Hebreeuwse Wikisource",
        "reden": "dertig wetten uit Wikisource (geconsolideerd, CC BY-SA, robots.txt Crawl-delay 5); de open data van de Knesset geven alleen gegevens per wet; nevo.co.il sluit uit in robots.txt (#203, 23-12-2026); noemer: ja, 1.085 wetten; knesset.gov.il heeft geen robots.txt (404) en de open data (ParliamentInfo.svc, KNS_IsraelLaw) tellen 2.025 wetten, waarvan 1.085 met LawValidityID 6079 (geldig) (noemer nagelezen 02-01-2027, #559)"},
    "JO": {"status": "geen_bron", "bron": "Legislation and Opinion Bureau (lob.gov.jo)",
        "reden": "time-out, net als het ministerie van Justitie; de site van de regering is bereikbaar maar heeft geen wettenverzameling (22-12-2026)"},
    "KZ": {"status": "geen_bron", "bron": "adilet.zan.kz",
        "reden": "bereikbaar na aanvulling van het tussencertificaat, maar de tekst komt uit een API die robots.txt uitsluit; zan.gov.kz heeft een zelfondertekend certificaat en prg.kz is commercieel (22-12-2026)"},
    "KW": {"status": "geen_bron", "bron": "Nationale Assemblée (kna.kw), ministerie van Justitie (moj.gov.kw)",
        "reden": "bereikbaar, maar de pagina met wetten van het ministerie gaf HTTP 503 en op kna.kw is geen pad per wet gevonden; e.gov.kw en law.gov.kw bestaan niet (22-12-2026)"},
    "KG": {"status": "geen_bron", "bron": "Centrale gegevensbank van wetgeving (cbd.minjust.gov.kg)",
        "reden": "op 22-12-2026 las de open API (/api/v1/GetDocument?DocumentCode=<code>) nog; op 23-12-2026 geeft de hele host (ook robots.txt en de API) HTTP 403 'Forbidden' voor curl, en over HTTP/2 een fout; geen omweg om de blokkade, geen account of sleutel (23-12-2026)"},
    "LA": {"status": "geen_bron", "bron": "Lao Official Gazette (laoofficialgazette.gov.la)",
        "reden": "de wetten staan als pdf online, maar de geteste bestanden zijn scans zonder tekstlaag; robots.txt geeft een gewone pagina in plaats van regels (22-12-2026)"},
    "LB": {"status": "importer", "bron": "Legiliban (legiliban.ul.edu.lb, tweede bron)",
        "reden": "vijf wetboeken in het Arabisch als HTML van de Libanese Universiteit; robots.txt laat alles toe, geen licentie gepubliceerd (#272, 23-12-2026)"},
    "MV": {"status": "importer", "bron": "President's Office (presidency.gov.mv)",
        "reden": "alleen de grondwet, Engelse vertaling als pdf; de wettendatabank mvlaw.gov.mv vraagt een login (23-12-2026)"},
    "MN": {"status": "importer", "bron": "Эрх зүйн мэдээллийн нэгдсэн систем (legalinfo.mn)",
        "reden": "bereikbaar; geen robots.txt (404); wetten als HTML op /mn/detail/<id>: de Grondwet van 1992 (id 367, 70 artikelen en 1 ingevoegd) en het Burgerlijk Wetboek van 2002 (id 299, 552 artikelen en 2 ingevoegde); vennootschaps- en consumentenrecht niet als aparte stap uitgewerkt (23-12-2026)"},
    "MM": {"status": "geen_bron", "bron": "Myanmar Law Library (myanmar-law-library.org)",
        "reden": "de Burma Code staat er alleen als grote scans; mlis.gov.mm (officieel) geeft een time-out (22-12-2026)"},
    "NP": {"status": "geen_bron", "bron": "Nepal Law Commission (lawcommission.gov.np)",
        "reden": "tekst gelezen op 22-12-2026; de Unicode-pdf van de grondwet geeft verminkte Devanagari (lettertekens en klinkers door elkaar) met pypdf en pdftotext; niets ingelezen (#315, 23-12-2026); indeling: kan met een andere bron (robots.txt vraagt Crawl-delay 10 en laat het toe, maar de Unicode-pdf is onleesbaar; zoek een Engelse of Nepalese HTML-versie), 01-01-2027"},
    "OM": {"status": "importer", "bron": "Qanoon.om (tweede bron)",
        "reden": "Basisstatuut en acht wetboeken als HTML; officiële teksten zijn publiek domein, robots.txt laat het toe; de pdf's van mjla.gov.om hebben geen bruikbare tekstlaag (#272, 23-12-2026)"},
    "PK": {"status": "importer", "bron": "The Pakistan Code (pakistancode.gov.pk)",
        "reden": "grondwet, Contract Act, Sale of Goods Act, Code of Civil Procedure (secties) en Companies Act als pdf per wet; robots.txt laat het toe; geen hergebruiklicentie (#312, 23-12-2026); noemer: beste bron, 1.040 titels; robots.txt van pakistancode.gov.pk sluit alleen Googlebot uit van /pdffiles/ en de alfabetische lijst (LGu0xAD) telt 1.040 wetten, ordinances en orders; de site vermeldt geen geldigheid per titel en zegt dat alles nog wordt nagekeken (noemer nagelezen 02-01-2027, #559)"},
    "PS": {"status": "importer", "bron": "Maqam (maqam.najah.edu, An-Najah-universiteit)",
        "reden": "acht wetten als HTML in het Arabisch; universiteit, geen officiële bron; de gebruiksvoorwaarden verbieden overnemen niet; geen burgerlijk wetboek gevonden; geen robots.txt (23-12-2026)"},
    "QA": {"status": "importer", "bron": "Al Meezan (almeezan.qa)",
        "reden": "Grondwet en zeven wetten in het register, de overige geldende wetten in de nachtronde (#571), in het Arabisch uit de API van het ministerie van Justitie; robots.txt laat alles toe, geen licentie gepubliceerd (#272, 23-12-2026); noemer: ja, 483 wetten; de zoek-API van het ministerie (api.moj.gov.qa, geen robots.txt) geeft per wet de status: 615 wetten, 125 wetsdecreten en de grondwet zijn van kracht, waarvan 258 met een titel die een wijziging noemt (noemer nagelezen 02-01-2027, #559)"},
    "KR": {"status": "geen_bron", "bron": "국가법령정보센터 (law.go.kr)",
        "reden": "robots.txt laat alles toe, maar de open API vraagt een sleutel met account en de gewone pagina geeft de tekst niet mee; de Engelse vertalingen van KLRI (elaw.klri.re.kr) zijn leesbaar, maar KLRI verbiedt kopiëren en verspreiden (22-12-2026)"},
    "SA": {"status": "geen_bron", "bron": "Bureau of Experts (laws.boe.gov.sa)",
        "reden": "geeft een time-out, net als het ministerie van Justitie; het staatsblad (uqn.gov.sa) is bereikbaar (Crawl-delay 25), maar een vast pad naar de kernwetten is niet gevonden (22-12-2026)"},
    "SG": {"status": "geen_bron", "bron": "Singapore Statutes Online (sso.agc.gov.sg)",
        "reden": "CloudFront weigert elk verzoek van de server (403, ook voor robots.txt); agc.gov.sg is bereikbaar maar verwijst voor alle wetteksten daarheen; geen omweg (22-12-2026)"},
    "LK": {"status": "geen_bron", "bron": "lawnet.gov.lk, parliament.lk, documents.gov.lk",
        "reden": "lawnet.gov.lk heeft een certificaat dat niet bij de hostnaam hoort; documents.gov.lk toont een lijst van nieuwe wetten waarvan de geprobeerde bestanden niet bestaan en de geteste wet op parliament.lk is een scan; srilankalaw.lk is commercieel (22-12-2026)"},
    "SY": {"status": "geen_bron", "bron": "Ministerie van Justitie (moj.gov.sy)",
        "reden": "bereikbaar maar zonder wetteksten; parliament.gov.sy lost niet op; alleen kopieën op sites van advocaten (22-12-2026)"},
    "TJ": {"status": "importer", "bron": "Nationaal centrum voor wetgeving (ncz.tj)",
        "reden": "grondwet, Burgerlijk Wetboek (2022) en zes andere wetten als HTML in het Russisch; robots.txt laat het toe (Crawl-delay 10) (23-12-2026)"},
    "TH": {"status": "geen_bron", "bron": "Raad van State (ocs.go.th/searchlaw)",
        "reden": "het wettenregister is een JavaScript-app zonder gevonden tekst-API en de server stuurt een onvolledige certificaatketen (#317, 23-12-2026)"},
    "TL": {"status": "importer", "bron": "Jornal da República (mj.gov.tl/jornal)",
        "reden": "Constituição en Código Civil als pdf met tekstlaag (procesrecht alleen tweetalig); robots.txt laat het toe (Crawl-delay 10) (23-12-2026); noemer: geen; robots.txt van mj.gov.tl laat het toe, maar het Jornal da República is per uitgave (node) en geeft geen lijst van geldende wetten (noemer nagelezen 02-01-2027, #547)"},
    "TM": {"status": "importer", "bron": "Mejlis (mejlis.gov.tm)",
        "reden": "vier wetboeken als HTML in het Russisch; robots.txt laat alles toe; van de grondwet staat er alleen de goedkeuringswet (3 artikelen), minjust.gov.tm heeft alleen een zoek-app, refworld.org weigert geautomatiseerd ophalen (403) en icnl.org heeft alleen de redactie van 2016, zonder latere wijzigingen (#432, 24-12-2026)"},
    "AE": {"status": "geen_bron", "bron": "uaelegislation.gov.ae",
        "reden": "robots.txt laat alles toe, maar de wetspagina's zitten achter Cloudflare (403); geen omweg (22-12-2026)"},
    "VN": {"status": "importer", "bron": "Công báo (congbao.chinhphu.vn)",
        "reden": "burgerlijk wetboek, grondwet, ondernemingen, arbeid, consumenten en rechtsvordering als pdf met tekstlaag; robots.txt laat alles toe; niet geconsolideerd (23-12-2026)"},
    "YE": {"status": "geen_bron", "bron": "Human Rights Library, University of Minnesota (hrlibrary.umn.edu)",
        "reden": "tekst gelezen op 22-12-2026; grondwet en wetboeken staan als pdf in dit archief (niet officieel), maar pypdf geeft het Arabisch in omgekeerde volgorde en pdftotext verliest letters; niets ingelezen (#315, 23-12-2026); indeling: kan niet (alleen niet-officiële pdf's met onleesbaar Arabisch), 01-01-2027"},
    "MO": {"status": "importer", "bron": "Boletim Oficial (bo.dsaj.gov.mo)",
        "reden": "het Código Civil als bijgehouden tekst in HTML; robots.txt van bo.dsaj.gov.mo laat alles toe; geen licentie gepubliceerd (#62, 23-12-2026)"},
    # Oceanië, tweede ronde (22-12-2026)
    "FJ": {"status": "importer", "bron": "Laws of Fiji (laws.gov.fj)",
        "reden": "geconsolideerde wetten per sectie via de open API van de site, de grondwet als pdf; zes wetten in het register, de overige 388 Acts (zonder begrotingswetten) in de nachtronde, nieuwe eerst en daarna alleen wat `LastUpdated` wijzigt of aan de beurt is (#571); geen robots.txt (23-12-2026); noemer: ja, 389 wetten; laws.gov.fj heeft geen robots.txt (404) en /api/get_all_acts geeft 389 Acts, alle met IsPrincipal 1 en Status Active (noemer nagelezen 02-01-2027, #559)"},
    "KI": {"status": "geen_bron", "bron": "Parliament of Kiribati (parliament.gov.ki)",
        "reden": "bereikbaar, maar de pagina Acts heeft geen bestanden; PacLII valt af (Content-Signal: use=reference) (22-12-2026)"},
    "MH": {"bron": "Acts of the Nitijela (rmiparliament.org)",
        "reden": "grondwet en herziene wetten als pdf per wet; robots.txt staat /cms/images/LEGISLATION/ toe; geen licentie gevonden; kern: Constitution, Business Corporations Act, Consumer Protection Act, Civil Procedure Act (23-12-2026); noemer: ja, 306 wetten; rmiparliament.org was op 02-01-2027 weer bereikbaar, robots.txt laat de lijst By Title toe en die telt 306 principal Acts, apart van ingetrokken en nog niet geldende wetten (noemer nagelezen 02-01-2027, #559); sinds #569 leest `pacleg_register` de hele lijst (één verzoek; ook ids met een letter, zoals 2025-0036A) en vult de nachtronde aan"},
    "FM": {"status": "importer", "bron": "FSM Legal Information System (fsmlaw.org)",
        "reden": "grondwet en vijf titels van de code (uitgave 2014) als HTML; robots.txt laat het toe (Crawl-delay 30); volgens de site zijn de teksten publiek domein (23-12-2026)"},
    "NR": {"status": "importer", "bron": "RonLaw (ronlaw.gov.nr)",
        "reden": "geconsolideerde Laws of Naoero via de zoek-API van de site; geen robots.txt (23-12-2026)"},
    "PW": {"status": "geen_bron", "bron": "Palau (palaugov.pw)",
        "reden": "palaugov.pw heeft alleen losse documenten; de site van het parlement (palauoek.net) en palaulegal.org zijn gekaapt en palausupremecourt.net heeft een ongeldig certificaat (22-12-2026)"},
    "PG": {"status": "geen_bron", "bron": "Parliament of Papua New Guinea (parliament.gov.pg)",
        "reden": "de pagina met wetten bestaat niet meer (404) of verbreekt de verbinding; justice.gov.pg heeft een verlopen certificaat; PacLII valt af (Content-Signal: use=reference) (22-12-2026)"},
    "WS": {"status": "geen_bron", "bron": "Legislative Assembly of Samoa (palemene.ws)",
        "reden": "heeft een lijst met honderden wetten, maar de bestanden staan op een SharePoint-omgeving zonder open tekst-URL's; die zijn niet opgehaald; PacLII valt af (Content-Signal: use=reference) (22-12-2026)"},
    "SB": {"status": "geen_bron", "bron": "National Parliament of Solomon Islands (parliament.gov.sb)",
        "reden": "de pagina Acts is door robots.txt toegestaan maar toont zonder JavaScript geen wetten; geen bestandspaden gevonden; PacLII valt af (Content-Signal: use=reference) (22-12-2026)"},
    "TO": {"bron": "Attorney General's Office, Current Revised Edition (ago.gov.to)",
        "reden": "herziene wetten als pdf per wet; robots.txt laat het toe; geen voorwaarden gevonden; kern: Constitution, Civil Law Act, Companies Act (23-12-2026); noemer: ja, 247 wetten; ago.gov.to was op 02-01-2027 weer bereikbaar, robots.txt laat de lijst By Title van de Current Revised Edition toe en die telt 247 principal Acts (noemer nagelezen 02-01-2027, #559); sinds #569 leest `pacleg_register` de hele lijst (26 verzoeken, Tongaanse bestanden vallen af) en vult de nachtronde aan"},
    "TV": {"status": "geen_bron", "bron": "Tuvalu Legislation Online (tuvalu-legislation.tv)",
        "reden": "de voorwaarden van de site verbieden verspreiden en doorgeven zonder toestemming van de regering van Tuvalu; niets ingelezen (23-12-2026)"},
    "VU": {"status": "importer", "bron": "Parliament of Vanuatu (parliament.gov.vu)",
        "reden": "de grondwet (Consolidated Edition 2020) als pdf; geconsolideerde wetboeken zijn niet gevonden, alleen recente wetten en voorstellen (23-12-2026)"},
    # Canada en Australië, tweede ronde (22-12-2026)
    "CA-AB": {"status": "geen_bron", "bron": "King's Printer Alberta (kings-printer.alberta.ca)",
        "reden": "geeft bij elke poging 503 `Service unavailable`, ook op robots.txt; open.alberta.ca zit achter Cloudflare en CanLII sluit uit in robots.txt; later opnieuw proberen (22-12-2026)"},
    "CA-MB": {"status": "geen_bron", "bron": "Manitoba Laws (web2.gov.mb.ca/laws)",
        "reden": "volledige HTML per wet, maar de copyrightpagina (manitoba.ca/legal/mb_laws.html) staat kopiëren alleen toe voor studie, onderzoek en juridisch gebruik; ander gebruik vraagt schriftelijke toestemming van de King's Printer (23-12-2026)"},
    "CA-NT": {"status": "geen_bron", "bron": "Government of the Northwest Territories (gnwt.ca, justice.gov.nt.ca)",
        "reden": "de lijst van wetten laadde eerder, maar gnwt.ca geeft nu 502 op de lijst en op de wetten zelf; geen tekst kunnen lezen; later opnieuw proberen (22-12-2026)"},
    "CA-SK": {"status": "geen_bron", "bron": "Saskatchewan Publications (publications.saskatchewan.ca)",
        "reden": "open API met alle wetten, maar de voorwaarden (publications.saskatchewan.ca, Copyright) vragen een schriftelijk verzoek aan de King's Printer om de tekst in een andere publicatie te gebruiken (23-12-2026)"},
    "AU-NT": {"bron": "Northern Territory Legislation (legislation.nt.gov.au)",
              "reden": "robots.txt sluit alleen controlebots uit; het gebied staat publiceren van wetgeving toe onder voorwaarden; geldende tekst als pdf per wet, bruikbaar bij 22 van 23 wetten in een steekproef; alle geldende Acts uit de lijst op titel, 385 op 01-01-2027 (01-01-2027)"},
    # Amerikaanse staten, tweede ronde (22-12-2026)
    "US-AL": {"status": "geen_bron", "bron": "Code of Alabama (alaleg.gov)",
        "reden": "de pagina laadt maar de tekst komt uit een GraphQL-dienst die een gewoon verzoek weigert (403); een pdf van de hele code bestaat niet meer (404) (22-12-2026)"},
    "US-AK": {"status": "geen_bron", "bron": "Alaska Statutes (akleg.gov)",
        "reden": "de site laadt, maar robots.txt reserveert de inhoud (Content-Signal: ai-train=no, use=reference, art. 4 richtlijn 2019/790), zoals bij de LII-sites; geen wettekst gelezen (22-12-2026)"},
    "US-AZ": {"status": "gepland", "bron": "Arizona Revised Statutes (azleg.gov)",
        "reden": "tekst gelezen: HTML per artikel (/ars/47/02201.htm); robots.txt laat het toe, maar met Crawl-delay 120, dus alleen een kleine keuze (22-12-2026)"},
    "US-AR": {"status": "geen_bron", "bron": "Arkansas Code (arkleg.state.ar.us)",
        "reden": "de staat verwijst voor de code naar LexisNexis; zelf publiceert hij alleen de jaarlijkse wetten (22-12-2026)"},
    "US-CA": {"status": "gepland", "bron": "California Legislative Information (downloads.leginfo.legislature.ca.gov)",
        "reden": "tekst nog niet gelezen, wel de lijst: bulkbestanden van alle wetboeken (zip per zittingsperiode), geen robots.txt; importer in #184 (22-12-2026)"},
    "US-CO": {"bron": "Colorado Revised Statutes (olls.info)",
        "reden": "robots.txt laat /crs/ toe; één HTML-bestand per titel (jaarlijks); van artikelen en leden met een oude en een nieuwe versie telt de geldende; kern: title 4 (UCC), 6 art. 1, 7 art. 80 en 13 art. 80 (23-12-2026)"},
    "US-CT": {"bron": "General Statutes of Connecticut (cga.ct.gov)",
        "reden": "robots.txt laat /current/ toe (nagelezen 02-01-2027), geen Crawl-delay; HTML per hoofdstuk, met het supplement van het laatste jaar erin verwerkt; de noemer is de lijst van hoofdstukken en articles in de titlepagina's, zonder de opgeheven (#539); kern: title 42a (UCC), chapters 601, 613a, 735a, 742 en 926 (23-12-2026)"},
    "US-GA": {"status": "geen_bron", "bron": "Official Code of Georgia (legis.ga.gov)",
        "reden": "de staat publiceert de code via LexisNexis; legis.ga.gov is een JavaScript-app met een gesloten API (401) en sos.ga.gov zit achter Cloudflare (22-12-2026)"},
    "US-HI": {"bron": "Hawaii Revised Statutes (data.capitol.hawaii.gov)",
        "reden": "robots.txt staat alles toe; HTML per artikel uit de map van de wetgever (/hrscurrent/), zonder de noten; kern: ch. 490 (UCC, art. 1, 2 en 9), 656, 480, 414, 428 en 657 (24-12-2026)"},
    "US-ID": {"status": "geen_bron", "bron": "Idaho Statutes (legislature.idaho.gov)",
        "reden": "geeft vanaf de server een time-out, ook bij herhaling; geen andere officiële tekstbron gevonden (22-12-2026)"},
    "US-IN": {"bron": "Indiana Code (iga.in.gov)",
        "reden": "één HTML-bestand per titel (jaarlijks); van artikelen met een oude en een nieuwe versie telt de geldende; kern: IC 26-1 (UCC), 23-1, 23-18, 24-5 en 34-11 (23-12-2026)"},
    "US-IA": {"bron": "Iowa Code (legis.iowa.gov)",
        "reden": "robots.txt sluit alleen /chambers/ uit; rtf per hoofdstuk (/docs/code/554.rtf); de noemer is de lijst van hoofdstukken per title (zestien pagina's), zonder de gereserveerde (#563); kern: ch. 554 (UCC), 537, 714H, 490, 489 en 614 (23-12-2026)"},
    "US-KS": {"bron": "Kansas Statutes (ksrevisor.gov)",
        "reden": "robots.txt sluit de wetten niet uit; HTML per artikel, zonder de Kansas Comments; ingetrokken artikelen uit de index; kern: ch. 84 (UCC, art. 1, 2 en 9), 33 art. 1, 50 art. 6, 17 art. 60-74 en 76, 60 art. 5 (24-12-2026)"},
    "US-KY": {"bron": "Kentucky Revised Statutes (apps.legislature.ky.gov)",
        "reden": "geen robots.txt; pdf met tekstlaag per artikel (statute.aspx?id=<n>), koppen en geldigheid uit de lijst per hoofdstuk; onderaan de site staat `All rights Reserved`, geen voorwaarden voor de wetten gevonden; kern: ch. 355 (UCC, art. 1, 2 en 9), 371, 367.110-367.300, 271B, 275 en 413 (24-12-2026)"},
    "US-LA": {"status": "gepland", "bron": "Louisiana Laws (legis.la.gov)",
        "reden": "tekst gelezen: HTML per artikel (/legis/Law.aspx?d=<n>), ook het Civil Code; geen robots.txt (404; nagelezen 02-01-2027) en op de pagina's van de Legislature geen voorwaarden gevonden; de inhoudsopgave per wetboek telt 5.890 artikelen (Civil Code 2.517, Code of Civil Procedure 1.260, Code of Criminal Procedure 795, Code of Evidence 106, Children's Code 1.212); de Revised Statutes en de Constitution laden hun lijst per title of article pas via de pagina zelf en zijn niet geteld; importer in #184 (22-12-2026)"},
    "US-ME": {"bron": "Maine Revised Statutes (legislature.maine.gov)",
        "reden": "robots.txt laat /statutes/ toe; Word-bestand per hoofdstuk; de staat claimt auteursrecht en staat hergebruik toe met een vaste vermelding, die bij elke tekst staat; kern: title 11 (UCC, art. 1-A, 2 en 9-A), 5 ch. 10, 14 ch. 205, 31 ch. 21 en 33 ch. 3; de Business Corporation Act (title 13-C) staat over negentien hoofdstukken verdeeld en is niet opgenomen (24-12-2026)"},
    "US-MD": {"bron": "Maryland Code (mgaleg.maryland.gov)",
        "reden": "geen robots.txt; pdf met tekstlaag per article (Statute_Web, editie van de komende zitting), zonder opschriften; van artikelen met meer versies telt de geldende; kern: Commercial Law titles 1, 2 en 9 (UCC) en 13, Corporations titles 1-3 en 4A, Courts title 5 (24-12-2026)"},
    "US-MI": {"status": "geen_bron", "bron": "Michigan Compiled Laws (legislature.mi.gov)",
        "reden": "geen verbinding vanaf de server, ook bij herhaling; geen andere officiële tekstbron gevonden (22-12-2026)"},
    "US-MN": {"bron": "Minnesota Statutes (revisor.mn.gov)",
        "reden": "robots.txt sluit alleen /alpha/ en /beta/ uit, geen Crawl-delay (nagelezen 01-01-2027); HTML per hoofdstuk; de noemer is de Table of Chapters met de hoofdstukken per deel (#521); kern: ch. 336 (UCC), 302A, 322C, 325D, 325F, 513 en 541 (23-12-2026)"},
    "US-MS": {"status": "geen_bron", "bron": "Mississippi Code (legislature.ms.gov)",
        "reden": "de staat verwijst voor de code naar LexisNexis; legislature.ms.gov heeft alleen voorstellen en ms.gov zit achter Cloudflare (22-12-2026)"},
    "US-MO": {"bron": "Revised Statutes of Missouri (revisor.mo.gov)",
        "reden": "robots.txt (nagelezen 02-01-2027, Crawl-delay 1) laat OneTitle, OneChapter en OneSection toe maar sluit ViewChapter.aspx uit, de enige pagina met de tekst van een heel hoofdstuk; OneChapter geeft alleen de lijst van sections, de tekst staat dan per section (OneSection), dus één verzoek per section. Volledig ophalen is daarom niet gedaan en US-MO blijft een selectie (#554); kern: ch. 400 (UCC), 407, 432, 351, 347 en 516, nu nog via ViewChapter (24-12-2026)"},
    "US-MT": {"bron": "Montana Code Annotated (mca.legmt.gov)",
        "reden": "geen robots.txt (404) en geen voorwaarden, alleen de regel dat de gedrukte uitgave voorgaat; HTML per artikel (een verzoek per artikel, dus alleen de kern); kern: title 30 (UCC en consumenten), 28-2, 28-3, 35-14, 35-8 en 27-2 (24-12-2026)"},
    "US-NE": {"status": "geen_bron", "bron": "Nebraska Revised Statutes (nebraskalegislature.gov)",
        "reden": "geeft vanaf de server een time-out, ook bij herhaling; geen andere officiële tekstbron gevonden (22-12-2026)"},
    "US-NV": {"status": "geen_bron", "bron": "Nevada Revised Statutes (leg.state.nv.us)",
        "reden": "blokkeert met Cloudflare (403); geen omweg (22-12-2026)"},
    "US-NH": {"status": "geen_bron", "bron": "New Hampshire Revised Statutes (gc.nh.gov)",
        "reden": "weigert of verbreekt de verbinding vanaf de server; geen andere officiële tekstbron gevonden (22-12-2026)"},
    "US-NJ": {"status": "geen_bron", "bron": "New Jersey Statutes (njleg.state.nj.us)",
        "reden": "geeft vanaf de server een time-out, ook bij herhaling; geen andere officiële tekstbron gevonden (22-12-2026)"},
    "US-NM": {"status": "geen_bron", "bron": "New Mexico Statutes (nmonesource.com)",
        "reden": "de officiële uitgave geeft op de wetspagina's een captcha (403), hoewel robots.txt ze toelaat; geen omweg (22-12-2026)"},
    "US-NC": {"status": "geen_bron", "bron": "North Carolina General Statutes (ncleg.gov)",
        "reden": "blokkeert met Cloudflare (403, ook op robots.txt); geen omweg (22-12-2026)"},
    "US-ND": {"bron": "North Dakota Century Code (ndlegis.gov)",
        "reden": "robots.txt laat /cencode/ en /general-information/ toe, geen Crawl-delay (nagelezen 02-01-2027); pdf met tekstlaag per hoofdstuk; de noemer is de lijst van hoofdstukken met secties op één pagina van de wetgever, zonder opgeheven of gereserveerde (#564); kern: title 41 (UCC), title 9 (contracten), 10-19.1, 10-32.1, 28-01, 32-03 en 51-15 (23-12-2026)"},
    "US-OK": {"status": "geen_bron", "bron": "Oklahoma Statutes (oklegislature.gov)",
        "reden": "robots.txt van www.oklegislature.gov verbiedt alles voor gewone clients (Disallow: /) en noemt de pdf's nog apart; geen omweg (22-12-2026)"},
    "US-RI": {"status": "geen_bron", "bron": "Rhode Island General Laws (webserver.rilegislature.gov)",
        "reden": "geeft vanaf de server een time-out, ook bij herhaling en op het oude adres; geen andere officiële tekstbron gevonden (22-12-2026)"},
    "US-SC": {"bron": "South Carolina Code of Laws (scstatehouse.gov)",
        "reden": "de site staat kopiëren van de code uitdrukkelijk toe zonder toestemming; robots.txt sluit /code/ niet uit, geen Crawl-delay (nagelezen 01-01-2027); HTML per hoofdstuk, zonder de Reporters' Comments; de noemer is de lijst van hoofdstukken per title, zonder de opgeheven hoofdstukken (#536); kern: title 36 (UCC), 39 ch. 5, 33 ch. 44 en 15 ch. 3 (23-12-2026)"},
    "US-SD": {"bron": "South Dakota Codified Laws (sdlegislature.gov)",
        "reden": "robots.txt sluit alleen /pdfviewer uit en laat /api/Statutes/ toe, geen Crawl-delay (nagelezen 01-01-2027); HTML per hoofdstuk; de noemer is de lijst van alle hoofdstukken in de sitemap van de wetgever (#538); kern: title 57A (UCC), title 53 (contracten), 15-2, 20-9, 37-24, 47-1A en 47-34A (23-12-2026)"},
    "US-TN": {"status": "geen_bron", "bron": "Tennessee Code (capitol.tn.gov)",
        "reden": "geen verbinding met capitol.tn.gov; de staat publiceert de code via LexisNexis (22-12-2026)"},
    "US-TX": {"bron": "Texas Statutes (tcss.legis.texas.gov)",
        "reden": "robots.txt bestaat niet (404; nagelezen 01-01-2027); volledige HTML per hoofdstuk op de bestandsdienst achter de site (/resources/BC/htm/BC.2.htm); de noemer is de lijst van alle hoofdstukken in de officiële zips per wetboek (/resources/Zips/BC.htm.zip, zonder de Constitution; #519); kern: Business & Commerce Code ch. 1, 2, 9 en 17, Business Organizations Code ch. 21 en 101, Civil Practice ch. 16 (23-12-2026)"},
    "US-UT": {"bron": "Utah Code (le.utah.gov)",
        "reden": "robots.txt laat /xcode/ toe (Crawl-delay 10); XML per hoofdstuk; van artikelen met een oude en een nieuwe versie telt de geldende; kern: title 70A (UCC), 13-11, 16-10a en 78B-2; het hoofdstuk over de LLC (48-3a) heeft in de bron zelf nog maar twee artikelen en doet niet mee (23-12-2026)"},
    "US-VT": {"bron": "Vermont Statutes (legislature.vermont.gov)",
        "reden": "robots.txt laat /statutes/ toe (Crawl-delay 30); HTML per hoofdstuk; van artikelen met een oude en een nieuwe versie telt de geldende; kern: title 9A (UCC), 9 ch. 63, 11 ch. 25 en 12 ch. 23; de Business Corporations Act (title 11A) staat over zeventien hoofdstukken verdeeld en is niet opgenomen (23-12-2026)"},
    "US-VA": {"status": "gepland", "bron": "Code of Virginia (law.lis.virginia.gov)",
        "reden": "tekst gelezen: importer klaar, maar wacht op het nakijken van de voorwaarden; robots.txt sluit alleen GPTBot en Pinterest uit en vraagt Crawl-delay 10 (nagelezen 02-01-2027); de lijst per title staat niet als links in de HTML, maar wel op /law-library: 69 titles van de Code met een csv per title (noemer); /developers noemt webdiensten in JSON en XML; HTML per title of hoofdstuk (/vacodefull/); de site biedt de wetgeving aan ontwikkelaars aan voor andere weergaven, onderaan staat wel `All rights reserved`; van artikelen met een oude en een nieuwe versie telt de geldende; kern: titles 8.1A, 8.2 en 8.9A (UCC), 11 ch. 1, 13.1 ch. 9 en 12, 59.1 ch. 17 en 8.01 ch. 4 (24-12-2026)"},
    "US-WA": {"bron": "Revised Code of Washington (lawfilesext.leg.wa.gov)",
        "reden": "geen robots.txt (404; nagelezen 01-01-2027); open bestandsdienst van de wetgever met HTML per artikel (/law/RCW/); de noemer is de lijst van alle hoofdstukken in de titlemappen (2.792 hoofdstukken in 101 titles, #520); app.leg.wa.gov, waar robots.txt 403 geeft, wordt niet opgehaald; kern: title 62A (UCC, ch. 1, 2 en 9A), 23B, 19.36, 19.86, 25.15 en 4.16 (24-12-2026)"},
    "US-WV": {"bron": "West Virginia Code (code.wvlegislature.gov)",
        "reden": "robots.txt van code.wvlegislature.gov sluit alleen /wp-admin/ uit; geen voorwaarden gevonden; pdf met tekstlaag per article of hoofdstuk (/pdf/46-2/); de noemer is de lijst van articles uit de sitemap (nagelezen 02-01-2027; de pdf van een heel hoofdstuk is voor de grootste hoofdstukken te zwaar) (#565); kern: ch. 46 art. 1, 2 en 9 (UCC), 46A art. 6, 31B, 31D en 55 art. 2 (24-12-2026)"},
    "US-WY": {"bron": "Wyoming Statutes (wyoleg.gov)",
        "reden": "geen robots.txt; pdf met tekstlaag per title (/statutes/compress/title34.1.pdf); kern: title 34.1 (UCC), 40-12, 17-16, 17-29 en 1-3 (23-12-2026)"},
    "US-DC": {"bron": "D.C. Code (GitHub DCCouncil/law-xml-codified)",
        "reden": "XML per artikel, door de Council zelf gepubliceerd (laatste publicatie; law-xml zelf is de code van 2016); volgens de site publiek domein; kern: title 28 (UCC, ch. 35 en 39), 29 (ch. 3 en 8) en 12 (ch. 3) (24-12-2026)"},
    "US-PR": {"status": "geen_bron", "bron": "Oficina de Servicios Legislativos (sutra.oslpr.org, oslpr.org)",
        "reden": "de aangenomen wetten staan online als pdf, maar robots.txt van sutra.oslpr.org verbiedt precies die bestandsmappen (/SutraFiles/*, /SutraFilesGen/*); op oslpr.org is geen open pad naar de wetboeken gevonden; geen omweg (22-12-2026)"},
    "US-WI": {"status": "geen_bron", "bron": "Wisconsin Statutes (docs.legis.wisconsin.gov)",
        "reden": "geeft vanaf de server een time-out, ook bij herhaling; geen andere officiële tekstbron gevonden (22-12-2026)"},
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
        Stelselbron("ES-AR", "Aragón", "deelstaat", "ES"),
        Stelselbron("ES-NC", "Navarra", "deelstaat", "ES"),
        Stelselbron("ES-PV", "Baskenland", "deelstaat", "ES"),
        Stelselbron("ES-GA", "Galicië", "deelstaat", "ES"),
        Stelselbron("ES-IB", "Balearen", "deelstaat", "ES"),
        Stelselbron("EU", "Europese Unie", "supranationaal"),
        Stelselbron("OHADA", "OHADA (Organisation pour l'harmonisation en Afrique du droit des affaires)", "supranationaal"),
        Stelselbron("UN", "Verenigde Naties", "internationaal", status="importer", bron="treaties.un.org (MTDSG)"),
        Stelselbron("RVE", "Raad van Europa", "internationaal", status="importer", bron="Basiswettenbestand (reeks BWBV)"),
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

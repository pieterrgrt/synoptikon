"""Waar de inhoud van Synoptikon vandaan komt en onder welke voorwaarden: één regel per bron (domein).

Dit register is de plek waar het hergebruikrecht staat. De pagina Bronnen en licenties (/licenties) wordt eruit
opgebouwd, `synoptikon bronnen` vergelijkt het met wat er in de database staat (bron_url van elke wettekst), en een
nieuwe importer krijgt hier eerst een regel voordat hij iets binnenhaalt.

`hergebruik`:
* `open` — hergebruik toegestaan, ook commercieel, eventueel met bronvermelding;
* `vergunning` — alleen met een (gratis) vergunning of na aanvraag;
* `nee` — geen hergebruik zonder toestemming van de uitgever: alleen voor eigen studie, niet in een betaald product;
* `onbekend` — nog niet nagegaan.

`geverifieerd` = de voorwaarden zijn in de bron zelf nagelezen; anders is het een eerste inschatting
(niet geverifieerd) die vóór verkoop nagekeken moet worden."""
from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlparse

HERGEBRUIK = ("open", "vergunning", "nee", "onbekend")


@dataclass(frozen=True)
class Gegevensbron:
    domein: str
    stelsel: str
    naam: str
    soort: str            # wetgeving · rechtspraak · catalogus · register
    licentie: str         # naam van de licentie of de wettelijke grond
    hergebruik: str       # zie HERGEBRUIK
    geverifieerd: bool = False
    licentie_url: str | None = None
    toelichting: str | None = None
    tweede: bool = False  # niet de uitgever zelf: de pagina\'s noemen dit een tweede bron (#319)


BRONNEN: list[Gegevensbron] = [
    # Europese Unie
    Gegevensbron("eur-lex.europa.eu", "EU", "EUR-Lex", "wetgeving", "Besluit 2011/833/EU (© Europese Unie)", "open", True,
                 "https://eur-lex.europa.eu/content/legal-notice/legal-notice.html", "Alleen het Publicatieblad is authentiek."),
    Gegevensbron("publications.europa.eu", "EU", "Cellar (Publicatiebureau)", "catalogus", "Besluit 2011/833/EU (© Europese Unie)", "open", True),
    # Kernstelsels
    Gegevensbron("wetten.overheid.nl", "NL", "Basiswettenbestand (wetten.overheid.nl)", "wetgeving", "art. 11 Auteurswet; open data", "open", True),
    Gegevensbron("verdragenbank.overheid.nl", "NL", "Verdragenbank (verdragsgegevens van Buitenlandse Zaken)", "catalogus",
                 "vrij van rechten (FAQ Verdragenbank); geen robots.txt (404)", "open", True,
                 toelichting="Partijentabellen per verdrag; de XML-download ligt op repository.overheid.nl, dat alles uitsluit."),
    Gegevensbron("data.rechtspraak.nl", "NL", "Open data van de Rechtspraak", "rechtspraak", "open data Rechtspraak", "open"),
    Gegevensbron("uitspraken.rechtspraak.nl", "NL", "Uitspraken (rechtspraak.nl)", "rechtspraak", "open data Rechtspraak", "open"),
    Gegevensbron("www.gesetze-im-internet.de", "DE", "Gesetze im Internet (BMJ)", "wetgeving", "§ 5 UrhG (amtliche Werke)", "open", True,
                 toelichting="Niet de amtliche Verkündung in het Bundesgesetzblatt."),
    Gegevensbron("www.legifrance.gouv.fr", "FR", "Légifrance (LEGI, DILA)", "wetgeving", "Licence Ouverte / Open Licence 2.0", "open", True,
                 "https://www.etalab.gouv.fr/licence-ouverte-open-licence/"),
    Gegevensbron("treaties.un.org", "UN", "United Nations Treaty Collection (MTDSG)", "catalogus",
                 "© Verenigde Naties; voorwaarden nog na te lezen", "onbekend",
                 toelichting="Status en partijen van verdragen bij de Secretaris-Generaal."),
    Gegevensbron("www.legislation.gov.uk", "EN", "legislation.gov.uk", "wetgeving", "Open Government Licence v3.0", "open", True,
                 "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/",
                 "Ook bron voor SC en GB-NIR; robots.txt: Crawl-delay 5 (17-12-2026)."),
    Gegevensbron("legislation.gov.au", "AU", "Federal Register of Legislation", "wetgeving", "CC BY 4.0 (© Commonwealth of Australia)", "open", True),
    Gegevensbron("www.riigiteataja.ee", "EE", "Riigi Teataja", "wetgeving",
                 "officiële wetteksten; voorwaarden nog na te lezen", "onbekend",
                 toelichting="Geconsolideerde XML per akt via public-api; robots.txt sluit rechtspraak en oude akten uit (18-12-2026)."),
    Gegevensbron("legilux.public.lu", "LU", "Legilux (Journal officiel)", "wetgeving",
                 "CC BY 4.0 (Ministère d'État – Service central de législation)", "open", True,
                 "https://creativecommons.org/licenses/by/4.0/",
                 toelichting="Akoma Ntoso-XML via /filestore; de weergave staat op /eli."),
    Gegevensbron("data.legilux.public.lu", "LU", "Legilux open data (SPARQL)", "catalogus",
                 "CC BY 4.0 (jolux-metadata)", "open", True, "https://creativecommons.org/licenses/by/4.0/",
                 toelichting="SPARQL-endpoint; robots.txt sluit /eli/* en /filestore/* uit, de bestanden komen via legilux.public.lu."),
    Gegevensbron("www.legislation.govt.nz", "NZ", "New Zealand Legislation (Parliamentary Counsel Office)", "wetgeving",
                 "geen auteursrecht op wetgeving (s 27 Copyright Act 1994)", "open", True,
                 toelichting="PCO-XML per sectie; de website zit achter een AWS WAF-controle (202), de API (api.legislation.govt.nz) vraagt een sleutel."),
    Gegevensbron("legislatie.just.ro", "RO", "Portal Legislativ (Ministerul Justiției)", "wetgeving", "voorwaarden nog na te lezen", "onbekend"),
    Gegevensbron("static.slov-lex.sk", "SK", "Slov-Lex (Ministerstvo spravodlivosti SR)", "wetgeving",
                 "§ 5 ods. 1 písm. b van wet 185/2015 Z. z. (wetteksten geen voorwerp van auteursrecht)", "open", True,
                 "https://static.slov-lex.sk/static/SK/ZZ/2015/185/20260901.html",
                 "Geconsolideerde maar informatieve HTML; de gelinkte pdf is rechtsbindend. robots.txt staat alles toe en heeft geen crawl-delay (21-12-2026)."),
    Gegevensbron("dv.parliament.bg", "BG", "Държавен вестник (dv.parliament.bg)", "wetgeving",
                 "gratis toegang; geen expliciete hergebruiklicentie gevonden", "onbekend",
                 toelichting="Geen robots.txt (404). Officiële publicaties, geen consolidatie of geldende-wettenlijst; alleen de КМЧП was als bruikbare actuele HTML-kernwet beschikbaar (21-12-2026)."),
    Gegevensbron("delcode.delaware.gov", "US-DE", "Delaware Code", "wetgeving",
                 "officiële publicatie van de Delaware General Assembly; geen expliciete hergebruiklicentie gevonden", "onbekend",
                 toelichting="Geen robots.txt (404, 21-12-2026). Statische HTML per hoofdstuk en subhoofdstuk."),
    Gegevensbron("www.palegis.us", "US-PA", "Pennsylvania Consolidated Statutes (General Assembly)", "wetgeving",
                 "officiële publicatie van de Pennsylvania General Assembly; geen expliciete hergebruiklicentie gevonden", "onbekend",
                 toelichting="robots.txt: /statutes/ toegestaan, Crawl-delay 5 (22-12-2026). Eén HTML-bestand per titel (3–7 MB)."),
    Gegevensbron("www.legislation.qld.gov.au", "AU-QLD", "Queensland Legislation (Office of the Queensland Parliamentary Counsel)",
                 "wetgeving", "CC BY 4.0 (© State of Queensland)", "open", True, "https://www.legislation.qld.gov.au/copyright",
                 "robots.txt: alleen /admin/, /view/html/compare/ en /view/pdf/ uitgesloten (22-12-2026). HTML van de hele wet."),
    Gegevensbron("www.ontario.ca", "CA-ON", "Ontario e-Laws (Ministry of the Attorney General)", "wetgeving",
                 "© King's Printer for Ontario; voorwaarden nog na te lezen", "onbekend",
                 toelichting="robots.txt: Crawl-delay 1, /laws/ niet uitgesloten (22-12-2026). JSON-API van de e-Laws-app, Word-HTML per wet."),
    Gegevensbron("www.assembly.nl.ca", "CA-NL", "Statutes of Newfoundland and Labrador (House of Assembly)", "wetgeving",
                 "officiële publicatie van de House of Assembly; geen expliciete hergebruiklicentie gevonden", "onbekend",
                 toelichting="robots.txt: alleen /search uitgesloten (22-12-2026). Word-HTML, één bestand per wet."),
    Gegevensbron("legislation.sa.gov.au", "AU-SA", "South Australian Legislation (Attorney-General's Department)", "wetgeving",
                 "officiële publicatie van de Zuid-Australische overheid; geen expliciete hergebruiklicentie gevonden", "onbekend",
                 toelichting="robots.txt: Crawl-delay 10, /search uitgesloten (22-12-2026). Geldende tekst als pdf per wet."),
    Gegevensbron("www.legislation.sa.gov.au", "AU-SA", "South Australian Legislation, documenten", "wetgeving",
                 "officiële publicatie van de Zuid-Australische overheid; geen expliciete hergebruiklicentie gevonden", "onbekend",
                 toelichting="Hostnaam van de pdf's (`/_legislation-documents/`); zelfde regels als legislation.sa.gov.au."),
    Gegevensbron("www.legislation.wa.gov.au", "AU-WA", "Western Australian Legislation (Parliamentary Counsel's Office)", "wetgeving",
                 "officiële publicatie van het Parliamentary Counsel's Office; auteursrechtvoorwaarden op de site", "onbekend",
                 licentie_url="https://www.legislation.wa.gov.au/legislation/statutes.nsf/copyright.html",
                 toelichting="Geen robots.txt (404, 22-12-2026). Word-HTML per consolidatie."),
    Gegevensbron("www.legislation.tas.gov.au", "AU-TAS", "Tasmanian Legislation Online (Office of Parliamentary Counsel)", "wetgeving",
                 "officiële publicatie van de Tasmaanse overheid; geen expliciete hergebruiklicentie gevonden", "onbekend",
                 toelichting="robots.txt: alleen /admin/ uitgesloten (22-12-2026). Geldende tekst als HTML per wet."),
    Gegevensbron("legislation.nt.gov.au", "AU-NT", "Northern Territory Legislation (Office of the Parliamentary Counsel)", "wetgeving",
                 "© Northern Territory; publiceren toegestaan mits niet als officiële versie, zonder wapen en juist weergegeven", "open",
                 licentie_url="https://legislation.nt.gov.au/en/Footer/Terms-of-Use",
                 toelichting="robots.txt: alleen controlebots van Siteimprove uitgesloten (23-12-2026). Geldende tekst als pdf per wet."),
    Gegevensbron("www.flsenate.gov", "US-FL", "Florida Statutes (Online Sunshine)", "wetgeving",
                 "officiële publicatie van de Florida Legislature; geen expliciete hergebruiklicentie gevonden", "onbekend",
                 toelichting="robots.txt: /Laws/ toegestaan, /api/ verboden, Crawl-delay 10 (21-12-2026)."),
    Gegevensbron("www.impo.com.uy", "UY", "IMPO (Normativa y Avisos Legales del Uruguay)", "wetgeving",
                 "Copyright IMPO, alle rechten voorbehouden; geen open licentie gevonden", "onbekend",
                 toelichting="robots.txt: Crawl-delay 10, /bases/constitucion niet uitgesloten (22-12-2026). Alleen de Constitución als HTML; de Código Civil staat er niet als open tekst."),
    Gegevensbron("www.tsc.gob.hn", "HN", "Tribunal Superior de Cuentas de Honduras (bibliotheek)", "wetgeving",
                 "officiële overheidswebsite; geen expliciete hergebruiklicentie gevonden", "onbekend",
                 toelichting="robots.txt: alleen /wp-admin/ uitgesloten (23-12-2026). Constitución en codes als pdf."),
    Gegevensbron("www.asambleanacional.gob.ec", "EC", "Asamblea Nacional del Ecuador", "wetgeving",
                 "officiële overheidswebsite; geen expliciete hergebruiklicentie gevonden", "onbekend",
                 toelichting="robots.txt: Crawl-delay 1, /sites/default/files/ niet uitgesloten (23-12-2026). Constitución als pdf."),
    Gegevensbron("boe.gob.gq", "GQ", "Boletín Oficial del Estado de Guinea Ecuatorial", "wetgeving",
                 "officieel publicatieblad; geen expliciete hergebruiklicentie gevonden", "onbekend",
                 toelichting="robots.txt: /files/ niet uitgesloten (23-12-2026). Ley Fundamental als pdf."),
    Gegevensbron("laws.gov.fj", "FJ", "Laws of Fiji (Office of the Attorney-General)", "wetgeving",
                 "officiële overheidsdatabank; geen expliciete hergebruiklicentie gevonden", "onbekend",
                 toelichting="Geen robots.txt (23-12-2026). Open API: inhoudsopgave per wet en HTML per sectie; de grondwet als pdf."),
    Gegevensbron("mejlis.gov.tm", "TM", "Mejlis van Turkmenistan", "wetgeving",
                 "officiële tekst van het parlement; geen hergebruiklicentie gevonden", "onbekend",
                 toelichting="robots.txt laat alles toe (23-12-2026). Per wetboek één HTML-pagina."),
    Gegevensbron("ronlaw.gov.nr", "NR", "RonLaw: Laws of Naoero (Department of Justice and Border Control)", "wetgeving",
                 "officiële overheidsdatabank; geen expliciete hergebruiklicentie gevonden", "onbekend",
                 toelichting="Geen robots.txt (23-12-2026). De zoek-API van de site zelf geeft de geconsolideerde tekst per pagina."),
    Gegevensbron("lex.ao", "AO", "LEX.AO, Legislação de Angola (Diário da República)", "wetgeving",
                 "gratis openbare verzameling van officiële publicaties; geen hergebruiklicentie gevonden", "onbekend",
                 toelichting="Geen overheidssite. robots.txt sluit alleen pdf's uit; llms.txt biedt markdown per wet aan (23-12-2026)."),
    Gegevensbron("www.journalofficiel.dj", "DJ", "Journal officiel de la République de Djibouti", "wetgeving",
                 "officieel elektronisch staatsblad; geen hergebruiklicentie gevonden", "onbekend",
                 toelichting="robots.txt sluit alleen /wp-admin/ uit (23-12-2026). Teksten zoals afgekondigd, via de WordPress-API."),
    Gegevensbron("www.veritaszim.net", "ZW", "Veritas Zimbabwe", "wetgeving",
                 "uitgave van een stichting; geen hergebruiklicentie gevonden", "onbekend",
                 toelichting="Geen overheidssite. robots.txt laat het toe (Crawl-delay 10) (23-12-2026)."),
    Gegevensbron("www.mj.gov.tl", "TL", "Jornal da República (Ministério da Justiça de Timor-Leste)", "wetgeving",
                 "officieel publicatieblad; geen expliciete hergebruiklicentie gevonden", "onbekend",
                 toelichting="robots.txt: Crawl-delay 10, /jornal/ niet uitgesloten (23-12-2026). Constituição en wetboeken als pdf."),
    Gegevensbron("www.sinalevi.go.cr", "CR", "SINALEVI (Procuraduría General de la República)", "wetgeving",
                 "officiële publicatie van de Costa Ricaanse overheid; geen expliciete hergebruiklicentie gevonden", "onbekend",
                 toelichting="robots.txt: 404, dus geen beperking (22-12-2026). Tekst per norm via een POST van de eigen pagina; Constitución Política en Código Civil."),
    Gegevensbron("lawphil.net", "PH", "The Lawphil Project (Arellano Law Foundation)", "wetgeving",
                 "CC BY-NC 4.0 (niet-commercieel, naamsvermelding)", "nee",
                 toelichting="Geen robots.txt (404); een verzoek per seconde (22-12-2026). Grondwet 1987, Civil Code, Revised Penal Code en Revised Corporation Code als HTML. Alleen voor niet-commercieel gebruik."),
    Gegevensbron("matsne.gov.ge", "GE", "Matsne (Wetgevingsblad van Georgië)", "wetgeving",
                 "officiële overheidswebsite (LEPL Legislative Herald of Georgia); geen expliciete hergebruiklicentie gevonden", "onbekend",
                 toelichting="robots.txt: Crawl-delay 10, /ka/document/view/<id> toegestaan (22-12-2026). Constitutie en vier kerncodes als geconsolideerde HTML."),
    Gegevensbron("www.argentina.gob.ar", "AR", "Argentina.gob.ar, Normativa (InfoLEG)", "wetgeving",
                 "CC BY 4.0 (gebruiksvoorwaarden van argentina.gob.ar)", "open",
                 toelichting="robots.txt: Crawl-delay 10. Código Civil y Comercial, Grondwet en consumentenwet als HTML. Bronvermelding: Argentina.gob.ar (23-12-2026)."),
    Gegevensbron("kremlin.ru", "RU", "Президент России, Банк документов (kremlin.ru)", "wetgeving",
                 "CC BY 4.0 (voettekst van de site)", "open",
                 toelichting="robots.txt sluit alleen zoeken, abonnementen en kopieerroutes uit; tien seconden per verzoek. Grondwet en Burgerlijk Wetboek als HTML. Bronvermelding: kremlin.ru (23-12-2026)."),
    Gegevensbron("www.arlis.am", "AM", "ARLIS (juridische informatiedatabank van Armenië)", "wetgeving",
                 "officiële databank; geen licentie, alleen een copyrightregel van het ministerie van Justitie", "onbekend",
                 toelichting="Geen robots.txt (404, 23-12-2026). Burgerlijk Wetboek en Grondwet als HTML; wetteksten zijn in Armenië niet auteursrechtelijk beschermd (niet geverifieerd)."),
    Gegevensbron("lex.uz", "UZ", "Nationale database van wetgeving van Oezbekistan (lex.uz)", "wetgeving",
                 "officiële overheidswebsite; geen expliciete hergebruiklicentie gevonden", "onbekend",
                 toelichting="robots.txt geeft een 302 naar een 404-pagina, dus geen opgegeven beperkingen (22-12-2026). Alleen de Konstitutsiya als HTML; de overige kernwetten zijn niet uitgewerkt."),
    Gegevensbron("gzk.rks-gov.net", "XK", "Gazeta Zyrtare e Republikës së Kosovës (gzk.rks-gov.net)", "wetgeving",
                 "officiële publicatie; geen expliciete hergebruiklicentie gevonden", "onbekend",
                 toelichting="robots.txt verbiedt alleen systeemmappen en /gzk.asmx (23-12-2026). Oorspronkelijke tekst van de akt, niet geconsolideerd; de voorwaarden van de site zijn niet nagelezen (niet geverifieerd)."),
    Gegevensbron("www.vaticanstate.va", "VA", "Governatorato dello Stato della Città del Vaticano (vaticanstate.va)", "wetgeving",
                 "officiële overheidswebsite; geen expliciete hergebruiklicentie gevonden", "onbekend",
                 toelichting="robots.txt verbiedt alleen systeemmappen (23-12-2026). Alleen de Legge fondamentale als pdf; de voorwaarden van de site zijn niet nagelezen (niet geverifieerd)."),
    Gegevensbron("pravo.by", "BY", "Nationaal juridisch internetportaal van de Republiek Wit-Rusland (pravo.by)", "wetgeving",
                 "officieel overheidsportaal; geen expliciete hergebruiklicentie gevonden", "onbekend",
                 toelichting="robots.txt laat /document/ toe en verbiedt zoekopdrachten en printweergaven (22-12-2026). Geconsolideerde tekst ('в актуальном состоянии'); de voorwaarden van het portaal zijn niet nagelezen (niet geverifieerd)."),
    Gegevensbron("legalinfo.mn", "MN", "Geïntegreerd systeem van juridische informatie van Mongolië (legalinfo.mn)", "wetgeving",
                 "officiële overheidswebsite; geen expliciete hergebruiklicentie gevonden", "onbekend",
                 toelichting="Geen robots.txt (404), dus geen opgegeven beperkingen (23-12-2026). Grondwet en Burgerlijk Wetboek als HTML; de overige kernwetten niet uitgewerkt."),
    Gegevensbron("primature.sn", "SN", "Primature du Sénégal (Gouvernement du Sénégal)", "wetgeving",
                 "© Primature; geen expliciete hergebruiklicentie gevonden", "onbekend",
                 toelichting="robots.txt: alleen /core/, /profiles/, /admin/, /search/ e.d. uitgesloten, /publications/lois-et-reglements/ toegestaan (22-12-2026). De Constitution staat als HTML; de overige kernwetten niet als bruikbare open HTML."),
    Gegevensbron("www.gouv.ci", "CI", "Gouvernement ivoirien (www.gouv.ci)", "wetgeving",
                 "officiële overheidswebsite; geen bruikbare tekst gevonden, voorwaarden niet nagekeken", "onbekend",
                 toelichting="robots.txt staat alles toe; de Codes-pagina heeft geen document- of pdf-links, justice.gouv.ci geen bruikbare documentlinks en sgg.gouv.ci heeft een verlopen TLS-certificaat (22-12-2026)."),
    Gegevensbron("prc.cm", "CM", "Présidence de la République du Cameroun (prc.cm)", "wetgeving",
                 "officiële overheidswebsite; geen expliciete hergebruiklicentie gevonden", "onbekend",
                 toelichting="robots.txt staat alles toe behalve de Joomla-beheerpaden; de grondwet is alleen preambule-HTML en de wetten zijn scans zonder tekstlaag (22-12-2026)."),
    Gegevensbron("www.joradp.dz", "DZ", "Journal officiel de la République algérienne (joradp.dz)", "wetgeving",
                 "niet te bereiken; voorwaarden niet vast te stellen", "onbekend",
                 toelichting="De host resolvet, maar de TCP-verbinding blijft hangen (meer dan 40 s op poort 80 en https); robots.txt niet op te halen (404/403, 22-12-2026)."),
    Gegevensbron("www.legislation.tn", "TN", "Législation tunisienne (legislation.tn)", "wetgeving",
                 "niet bereikbaar (HTTP 503); voorwaarden niet vast te stellen", "onbekend",
                 toelichting="Geeft HTTP 503 (tijdelijk overbelast of in onderhoud), ook op robots.txt; iort.gov.tn heeft geen DNS en www.iort.gov.tn is een WebDev 12 JavaScript-app zonder vaste tekst-URL's per wet (22-12-2026)."),
    Gegevensbron("www.ohada.org", "OHADA", "OHADA (www.ohada.org)", "catalogus",
                 "© OHADA; geen expliciete hergebruiklicentie gevonden", "onbekend",
                 toelichting="robots.txt sluit alleen /wp-admin/ uit; de pagina's over de Actes uniformes geven beschrijvingen met links naar biblio.ohada.org (22-12-2026)."),
    Gegevensbron("biblio.ohada.org", "OHADA", "Bibliothèque numérique de l'OHADA (biblio.ohada.org)", "wetgeving",
                 "© OHADA; geen expliciete hergebruiklicentie gevonden", "onbekend",
                 toelichting="robots.txt: Crawl-delay 30; de Actes uniformes staan als scans zonder tekstlaag, dus geen tekstimport zonder OCR (22-12-2026)."),
    Gegevensbron("narodne-novine.nn.hr", "HR", "Narodne novine (ELI)", "wetgeving",
                 "gratis anonieme toegang; auteursrecht voorbehouden en hergebruik niet uitdrukkelijk geregeld", "onbekend",
                 toelichting="Datatoegang vraagt maximaal drie verzoeken per seconde; de client is langzamer. ELI-metadata heeft geen in_force-status; de geregistreerde teksten zijn niet allemaal actueel geconsolideerd (21-12-2026)."),
    Gegevensbron("pisrs.si", "SI", "Pravno-informacijski sistem (PISRS)", "wetgeving",
                 "voorwaarden niet bereikbaar (HTTP 407)", "onbekend",
                 toelichting="De officiële host gaf op 21-12-2026 HTTP 407 op robots.txt en op een gewone wettekst; geen importer en geen omweg om deze blokkade."),
    Gegevensbron("likumi.lv", "LV", "Likumi.lv (Latvijas Vēstnesis)", "wetgeving", "gratis toegang; voorwaarden nagelezen, hergebruik niet uitdrukkelijk geregeld", "onbekend",
                 toelichting="Officiële uitgever; de gesystematiseerde teksten zijn informatief en de officiële publicatie prevaleert. robots.txt: Crawl-delay 1 (18-12-2026)."),
    Gegevensbron("data.gov.lt", "LT", "Lietuvos atvirų duomenų portalas (Teisės aktų registro duomenys)", "wetgeving",
                 "Creative Commons Attribution 4.0 (CC BY 4.0)", "open", True,
                 "https://creativecommons.org/licenses/by/4.0/deed.lt",
                 "Dataset 2613 van de Seimo kanceliarija; robots.txt: Crawl-delay 5 (18-12-2026). De API draait op get.data.gov.lt."),
    Gegevensbron("get.data.gov.lt", "LT", "Spinta-API van data.gov.lt (Teisės aktų registras)", "wetgeving",
                 "Creative Commons Attribution 4.0 (CC BY 4.0)", "open", True,
                 "https://creativecommons.org/licenses/by/4.0/deed.lt",
                 "API voor Dokumentas en Suvestine; Crawl-delay 5 volgens robots.txt van data.gov.lt (18-12-2026)."),
    Gegevensbron("e-tar.lt", "LT", "Teisės aktų registras (e-tar.lt)", "wetgeving", "officiële publicatie", "onbekend",
                 toelichting="Authentieke vindplaats van de Litouwse akten; e-tar.lt blokkeert geautomatiseerde toegang met een Cloudflare-challenge (403, 18-12-2026). De teksten komen via data.gov.lt."),
    Gegevensbron("www.jerseylaw.je", "JE", "Jersey Legal Information Board (Current Laws)", "wetgeving",
                 "Open States Assembly Licence (OSAL-J) v1", "open", True,
                 "https://statesassembly.je/open-licence",
                 "Officiële geconsolideerde teksten onder de Legislation (Jersey) Law 2021. robots.txt staat "
                 "/laws/current/ en /_api/ toe en sluit oude versies en rechtspraak uit (22-12-2026); de "
                 "copyrightpagina vraagt voor bulkgebruik een verzoek per e-mail, dus alleen de kernwetten en "
                 "de metadata-query."),
    Gegevensbron("www.irishstatutebook.ie", "IE", "electronic Irish Statute Book (eISB)", "wetgeving",
                 "Oireachtas (Open Data) PSI Licence (CC BY 4.0)", "open", True,
                 "https://www.irishstatutebook.ie/open-data.html",
                 "ELI-XML per Act vanaf 1922; de Constitution als HTML-pagina. Geen robots.txt (404 op 18-12-2026)."),
    Gegevensbron("revisedacts.lawreform.ie", "IE", "Revised Acts en Classified List of In-Force Legislation (Law Reform Commission)", "register",
                 "Oireachtas (Open Data) PSI Licence voor wetstekst; CC BY 4.0 voor annotaties", "open", True,
                 "https://revisedacts.lawreform.ie/open-data-licence",
                 "Gebruikt voor de dekdingslijst (36 rubrieken); de geconsolideerde wetsteksten zelf nog niet geïmporteerd."),
    Gegevensbron("www.gesetze.li", "LI", "Lilex (Rechtsdienst der Regierung, gesetze.li)", "wetgeving",
                 "© Rechtsdienst der Regierung; geen openbare licentie vermeld", "onbekend",
                 licentie_url="https://www.gesetze.li/impressum",
                 toelichting="Konsolidiertes Recht als HTML (LGBl-Fassung); geen robots.txt (404, 18-12-2026)."),
    Gegevensbron("www.cylaw.org", "CY", "CyLaw (Cyprus Bar Association)", "wetgeving",
                 "alle rechten voorbehouden; geen crawlen of kopiëren zonder schriftelijke toestemming", "nee", True,
                 "https://www.cylaw.org/terms.html",
                 "robots.txt behoudt alle rechten voor tekst en datamining (21-12-2026); de wettenpagina's en terms.html geven een Cloudflare-challenge."),
    Gegevensbron("www.althingi.is", "IS", "Alþingi (lagasafn)", "wetgeving",
                 "voorwaarden niet bereikbaar; geautomatiseerde toegang geblokkeerd", "onbekend",
                 toelichting="robots.txt en lagasafn geven een Cloudflare-challenge (403, 21-12-2026); geen omweg gezocht."),
    Gegevensbron("legislation.mt", "MT", "Legislation Malta (Office of the State Advocate)", "wetgeving",
                 "© Office of the State Advocate; geen open licentie gevonden", "onbekend",
                 licentie_url="https://legislation.mt/Home/FAQList",
                 toelichting="ELI met RDFa en geconsolideerde Engelse pdf; robots.txt sluit alleen Sogou uit (21-12-2026). "
                             "De ELI-FAQ noemt html en xml toekomstige formaten; de sitemap dient ook als register."),
    Gegevensbron("opendata.eselpoint.gov.cz", "CZ", "e-Sbírka, Ministerstvo vnitra ČR", "wetgeving", "open data (e-Sbírka)", "open",
                 toelichting="Dataset 002 voor de geldende versie, versie–fragmentstructuur en tekst via SPARQL; metadata 006 voor dekking. "
                             "Geen volledige dagdumps nodig; robots.txt: Crawl-delay 1 en download na 05:00 (21-12-2026)."),
    # Overige stelsels: eerste inschatting, nog na te lezen
    Gegevensbron("data.bka.gv.at", "AT", "RIS Open Government Data (Bundeskanzleramt)", "register",
                 "CC BY 4.0 (Namensnennung 4.0 International)", "open", True,
                 "https://www.data.gv.at/datasets/0fb9ae1a-92cb-4ab8-a589-470c16d4fe21",
                 "OGD-API Bundesrecht: hoogstens 0,5 verzoeken per seconde, geen parallelle verbindingen."),
    Gegevensbron("ris.bka.gv.at", "AT", "Rechtsinformationssystem des Bundes", "wetgeving",
                 "CC BY 4.0 (Namensnennung 4.0 International)", "open", True,
                 "https://www.data.gv.at/datasets/0fb9ae1a-92cb-4ab8-a589-470c16d4fe21"),
    Gegevensbron("etaamb.openjustice.be", "BE", "etaamb (OpenJustice, Belgisch Staatsblad)", "wetgeving", "ontsluiting van het Staatsblad", "onbekend",
                 toelichting="Geen officiële bron; vervangen door het Staatsblad of Justel."),
    Gegevensbron("normas.leg.br", "BR", "Normas.leg.br", "wetgeving", "CC BY 4.0 (Senado Federal/Câmara dos Deputados)", "open", True,
                 "https://creativecommons.org/licenses/by/4.0/",
                 toelichting="robots.txt staat alles toe; de lijst komt uit de SIGEN-catalogus die Normas.leg.br zelf gebruikt."),
    Gegevensbron("legis.senado.leg.br", "BR", "SIGEN (Senado Federal, catalogus-API)", "catalogus",
                 "CC BY 4.0 (inhoud van Normas.leg.br)", "open", True, "https://creativecommons.org/licenses/by/4.0/",
                 toelichting="Open API achter Normas.leg.br (OpenAPI /sigen/v3/api-docs, geen sleutel); robots.txt geeft een 403."),
    Gegevensbron("laws-lois.justice.gc.ca", "CA", "Justice Laws Website", "wetgeving", "Reproduction of Federal Law Order", "onbekend",
                 toelichting="De XML komt via de GitHub-spiegel justicecanada/laws-lois-xml; de site geeft sinds 17-12-2026 een beveiligingscontrole (403)."),
    Gegevensbron("www.fedlex.admin.ch", "CH", "Fedlex", "wetgeving", "Art. 5 URG; art. 49 Publikationsverordnung (SR 170.512.1)", "open", True,
                 "https://www.fedlex.admin.ch/de/broadcasters",
                 "Inhoud niet wijzigen en vermelden dat het geen officiële publicatie is; tegen betaling alleen in veredelde vorm."),
    Gegevensbron("www.bcn.cl", "CL", "LeyChile (Biblioteca del Congreso Nacional)", "wetgeving",
                 "CC BY-NC-ND 4.0 (condiciones de uso Ley Chile)", "nee", True,
                 "https://creativecommons.org/licenses/by-nc-nd/4.0/deed.es",
                 toelichting="Openbaar en gratis; geen commercieel hergebruik en geen afgeleide werken. "
                             "Geen robots.txt op leychile.cl; datos.bcn.cl: Crawl-delay 10."),
    Gegevensbron("www.retsinformation.dk", "DK", "Retsinformation", "wetgeving",
                 "gratis brugsret op Civilstyrelsens åbne data; ophavsretsloven § 9", "open", True,
                 "https://www.retsinformation.dk/api",
                 toelichting="Open data; niet zo gebruiken dat het lijkt of Civilstyrelsen het gebruik aanbeveelt, en de API niet onredelijk belasten."),
    Gegevensbron("www.boe.es", "ES", "Boletín Oficial del Estado", "wetgeving", "Ley 37/2007 (hergebruik overheidsinformatie)", "onbekend"),
    Gegevensbron("www.finlex.fi", "FI", "Finlex", "wetgeving", "nog na te gaan", "onbekend"),
    Gegevensbron("www.lawspot.gr", "GR", "Lawspot", "wetgeving", "particuliere uitgever", "nee",
                 toelichting="Geen officiële bron: vóór verkoop vervangen door het Griekse Staatsblad (et.gr) of toestemming vragen."),
    Gegevensbron("api.et.gr", "GR", "Εθνικό Τυπογραφείο (apiLAW)", "wetgeving",
                 "alleen persoonlijk, informatief en niet-commercieel gebruik (Όροι Χρήσης)", "nee", True,
                 "https://et.gr/oroi-chrisis/",
                 "Officiële ΦΕΚ als pdf/html zonder sleutel, hoogstens 100 verzoeken per minuut; geen geconsolideerde tekst. "
                             "Daarom nog geen vervanger voor de bestaande geconsolideerde lawspot-import (21-12-2026)."),
    Gegevensbron("diariodarepublica.pt", "PT", "Diário da República", "wetgeving",
                 "voorwaarden niet in de JavaScript-toepassing gevonden", "onbekend",
                 toelichting="Officiële publicatie; de site levert zonder JavaScript geen wettekst of robots.txt. "
                             "De bestaande geconsolideerde PGDL-route blijft daarom in gebruik (21-12-2026)."),
    Gegevensbron("www.hcch.net", "HCCH", "HCCH (hcch.net)", "wetgeving", "© HCCH; voorwaarden nog na te lezen", "onbekend",
                 toelichting="Engelse tekst van de verdragen; Frans en Engels zijn authentiek."),
    Gegevensbron("www.elegislation.gov.hk", "HK", "Hong Kong e-Legislation", "wetgeving", "nog na te gaan", "onbekend"),
    Gegevensbron("jdih.setneg.go.id", "ID", "JDIH Kementerian Sekretariat Negara (salinan, niet geconsolideerd)", "wetgeving",
                 "voorwaarden nog na te lezen", "onbekend"),
    Gegevensbron("www.normattiva.it", "IT", "Normattiva", "wetgeving",
                 "nota legale: reproductie met bronvermelding; open data sinds 1-1-2026 CC BY 4.0", "open", True,
                 "https://www.normattiva.it/staticPage/legal"),
    Gegevensbron("dati.normattiva.it", "IT", "Normattiva Open Data (IPZS)", "register",
                 "CC BY 4.0 (vanaf 1-1-2026)", "open", True, "https://dati.normattiva.it/informativa",
                 toelichting="Open-data-portaal; de lijst komt via api.normattiva.it (bff-opendata)."),
    Gegevensbron("laws.e-gov.go.jp", "JP", "e-Gov 法令検索", "wetgeving", "公共データ利用規約 1.0 (PDL1.0, verenigbaar met CC BY 4.0)", "open", True,
                 "https://www.e-gov.go.jp/terms",
                 "出典：e-Gov法令検索 (https://laws.e-gov.go.jp/). Door Synoptikon bewerkt: de XML is per artikel ingedeeld. "
                 "PDL1.0 staat ook commercieel gebruik toe, met bronvermelding en de melding dat er bewerkt is (23-12-2026)."),
    Gegevensbron("lovdata.no", "NO", "Lovdata", "wetgeving", "vermoedelijk NLOD 2.0 (gjeldende lover)", "onbekend"),
    Gegevensbron("isap.sejm.gov.pl", "PL", "ISAP / ELI-API van de Sejm", "wetgeving", "officiële wetgeving; voorwaarden nog na te lezen", "onbekend"),
    Gegevensbron("www.pgdlisboa.pt", "PT", "Procuradoria-Geral Distrital de Lisboa", "wetgeving", "nog na te gaan", "onbekend",
                 toelichting="Geen officiële publicatie; vervangen door het Diário da República."),
    Gegevensbron("www.donneesquebec.ca", "QC", "Données Québec (lois et règlements codifiés)", "wetgeving",
                 "CC BY-NC-ND 4.0 (ministère de la Justice du Québec)", "nee", True,
                 "https://www.donneesquebec.ca/licence/#cc-by-nc-nd",
                 toelichting="Wekelijkse zip; robots.txt: Crawl-delay 10 en /recherche/api/ uitgesloten, "
                             "dus de downloadlink komt van de datasetpagina."),
    Gegevensbron("www.legisquebec.gouv.qc.ca", "QC", "LégisQuébec", "wetgeving",
                 "CC BY-NC-ND 4.0 (via Données Québec)", "nee", False,
                 toelichting="Site weigert geautomatiseerde verzoeken (CloudFront 403); de teksten komen via Données Québec."),
    Gegevensbron("rkrattsbaser.gov.se", "SE", "Rättsdatabaser (Regeringskansliet)", "wetgeving", "nog na te gaan", "onbekend"),
    Gegevensbron("data.riksdagen.se", "SE", "Riksdagens öppna data", "wetgeving", "vrij te gebruiken en te verspreiden met bronvermelding", "open", True,
                 "https://www.riksdagen.se/sv/dokument-och-lagar/riksdagens-oppna-data/anvandarstod/anvandningsvillkor/",
                 "Källa: Sveriges riksdag. De Riksdag staat niet achter Synoptikon. De voorwaarden noemen commercieel gebruik niet "
                 "apart; logo en naam mogen niet in de dienst staan (23-12-2026)."),
    Gegevensbron("uscode.house.gov", "US", "United States Code (Office of the Law Revision Counsel)", "wetgeving", "17 U.S.C. § 105 (werk van de federale overheid)", "open", True),
    Gegevensbron("ago.gov.to", "TO", "Attorney General's Office of Tonga (Current Revised Edition)", "wetgeving",
                 "© Government of Tonga; geen licentie of voorwaarden op de site gevonden", "nee",
                 toelichting="robots.txt: alleen systeemmappen van de site uitgesloten (23-12-2026). Pdf per wet."),
    Gegevensbron("rmiparliament.org", "MH", "Acts of the Nitijela (Parliament of the Marshall Islands)", "wetgeving",
                 "© the Marshall Islands, All Rights Reserved; geen licentie of voorwaarden gevonden", "nee",
                 toelichting="robots.txt: alleen systeemmappen en zoekpagina's uitgesloten, /cms/images/LEGISLATION/ toegestaan (23-12-2026). Pdf per wet."),
    Gegevensbron("laws.bahamas.gov.bs", "BS", "Bahamas Laws Online (Office of the Attorney General)", "wetgeving",
                 "© Government of The Bahamas; alleen niet-commercieel informatief gebruik, met vermelding van bron en auteursrecht", "nee",
                 True, "https://laws.bahamas.gov.bs/cms/?view=article&id=115:copyright&catid=14:general-articles",
                 "robots.txt: alleen systeemmappen van de site uitgesloten (23-12-2026). Herziene wetten als pdf per wet."),
    Gegevensbron("www.justice.gov.za", "ZA", "Department of Justice and Constitutional Development", "wetgeving",
                 "Website Terms and Conditions: alleen niet-commerciële informatie/referentie", "nee", True,
                 "https://www.justice.gov.za/about_web/terms_conditions.htm",
                 "Geconsolideerde pdf's; commercieel hergebruik vereist vooraf schriftelijke toestemming. De pdf's vermelden ook Juta-copyright."),
    Gegevensbron("www.mevzuat.gov.tr", "TR", "Mevzuat Bilgi Sistemi", "wetgeving",
                 "© T.C. Cumhurbaşkanlığı; alle rechten voorbehouden (voettekst; voorwaarden niet apart te openen)",
                 "nee", True,
                 toelichting="robots.txt beperkt alleen Googlebot (noindex op enkele paden); de lijst komt uit "
                             "de DataTables-zoekdienst van de Kanunlar-tab."),
    Gegevensbron("law.moj.gov.tw", "TW", "Laws & Regulations Database (MOJ)", "wetgeving", "nog na te gaan", "onbekend"),
    Gegevensbron("www.wto.org", "WTO", "WTO legal texts", "wetgeving", "© WTO; voorwaarden nog na te lezen", "onbekend",
                 toelichting="Officiële Engelse tekst op de site van de WTO; de authentieke teksten staan in de UNTS."),
    # Gepland (plan verrijken, 11-12-2026); nog geen importer
    Gegevensbron("caselaw.nationalarchives.gov.uk", "EN", "Find Case Law (The National Archives)", "rechtspraak",
                 "Open Justice Licence; computationele analyse alleen met vergunning", "vergunning", True,
                 "https://caselaw.nationalarchives.gov.uk/when-you-need-permission"),
    Gegevensbron("www.courtlistener.com", "US", "CourtListener (Free Law Project)", "rechtspraak", "geen bekende auteursrechtbeperkingen", "open", True,
                 "https://courtlistener.com/help/api/bulk-data/"),
    Gegevensbron("static.case.law", "US", "Caselaw Access Project (Harvard)", "rechtspraak", "sinds 2024 zonder beperkingen", "open", True,
                 "https://lil.law.harvard.edu/blog/2024/03/26/transitions-for-the-caselaw-access-project"),
    Gegevensbron("api.piste.gouv.fr", "FR", "Judilibre (Cour de cassation)", "rechtspraak", "Licence Ouverte / Open Licence 2.0", "open", True,
                 "https://www.data.gouv.fr/fr/datasets/api-judilibre/"),
    Gegevensbron("www.austlii.edu.au", "AU", "AustLII", "rechtspraak", "geautomatiseerde toegang geblokkeerd", "nee", True,
                 "https://austlii.edu.au/copyright.html"),
    Gegevensbron("www.bailii.org", "EN", "BAILII", "rechtspraak", "bulk downloaden verboden", "nee", True,
                 "https://www.bailii.org/bailii/copyright.html"),
    Gegevensbron("hudoc.echr.coe.int", "RVE", "HUDOC (EHRM)", "rechtspraak", "© Raad van Europa/EHRM; voorwaarden nog na te lezen", "onbekend", toelichting="Officiële databank van het Hof. Alleen voor eigen studie tot de voorwaarden zijn nagelezen."),
    # Internationaal recht (zie ook seed/stelsels_internationaal.py); voorwaarden nog na te lezen
    Gegevensbron("www.icj-cij.org", "UN", "Internationaal Gerechtshof (icj-cij.org)", "rechtspraak",
                 "© ICJ; voorwaarden nog na te lezen", "onbekend",
                 toelichting="Officiële site van het Hof. Alleen voor eigen studie tot de voorwaarden zijn nagelezen."),
    Gegevensbron("www.unidroit.org", "UNIDROIT", "UNIDROIT instruments", "wetgeving", "© UNIDROIT; voorwaarden nog na te lezen",
                 "onbekend", toelichting="Engelse tekst op de site van UNIDROIT; de authentieke teksten liggen bij de depositaris."),
    Gegevensbron("uncitral.un.org", "UNCITRAL", "UNCITRAL texts", "wetgeving",
                 "VN-voorwaarden: persoonlijk, niet-commercieel gebruik; geen wederverkoop of herdistributie", "nee", True,
                 "https://www.un.org/en/about-us/terms-of-use",
                 "Engelse tekst op de UNCITRAL-site; robots.txt sluit de tekst- en pdf-paden niet uit (17-12-2026)."),
    # Oman en Qatar (#272)
    Gegevensbron("qanoon.om", "OM", "Qanoon.om, tweede bron", "wetgeving",
                 "officiële teksten zijn in Oman publiek domein", "open", True, "https://qanoon.om/aboutqanoon/",
                 "Geen officiële uitgave; robots.txt weert alleen /wp-admin/ (23-12-2026). De teksten uit mjla.gov.om zijn pdf's zonder bruikbare tekstlaag.", tweede=True),
    Gegevensbron("www.almeezan.qa", "QA", "Al Meezan (ministerie van Justitie van Qatar)", "wetgeving",
                 "officiële teksten van de staat; geen licentie gepubliceerd", "onbekend", False, "https://www.almeezan.qa/",
                 "De tekst komt uit de API achter de site (api.moj.gov.qa), zonder inloggen; almeezan.qa/robots.txt staat alles toe, api.moj.gov.qa heeft er geen (23-12-2026)."),
    # Albanië en Libanon (#272)
    Gegevensbron("qbz.gov.al", "AL", "Fletorja Zyrtare (Qendra e Botimeve Zyrtare)", "wetgeving",
                 "officiële teksten van de staat; geen licentie gepubliceerd", "onbekend", False, "https://qbz.gov.al/",
                 "De open API achter de site; geen robots.txt (het adres geeft de app zelf), 23-12-2026."),
    Gegevensbron("legiliban.ul.edu.lb", "LB", "Legiliban (Libanese Universiteit), tweede bron", "wetgeving",
                 "officiële teksten; geen licentie gepubliceerd", "onbekend", False, "https://legiliban.ul.edu.lb/",
                 "Geen officiële uitgave; robots.txt staat alles toe (23-12-2026). Alleen de Arabische tekst, één pagina per wet.", tweede=True),
    # Guinee en Mali (#314)
    Gegevensbron("journal-officiel.sgg.gov.gn", "GN", "Journal officiel (secrétariat général du gouvernement)", "wetgeving",
                 "officiële teksten van de staat; geen licentie gepubliceerd", "onbekend", False, "https://journal-officiel.sgg.gov.gn/",
                 "Geconsolideerde codes als pdf onder /codes/; robots.txt laat het toe (23-12-2026)."),
    Gegevensbron("sgg-mali.ml", "ML", "Secrétariat général du gouvernement", "wetgeving",
                 "officiële teksten van de staat; geen licentie gepubliceerd", "onbekend", False, "https://sgg-mali.ml/",
                 "Codes als pdf onder /codes/; robots.txt laat het toe (23-12-2026)."),
]

_PER_DOMEIN = {b.domein: b for b in BRONNEN}


def domein(url: str | None) -> str | None:
    return urlparse(url).hostname if url else None


def van(url: str | None) -> Gegevensbron | None:
    """De bron bij een URL (bron_url van een wettekst of uitspraak); ook met of zonder 'www.'."""
    h = domein(url)
    if not h:
        return None
    return _PER_DOMEIN.get(h) or _PER_DOMEIN.get(h.removeprefix("www.")) or _PER_DOMEIN.get("www." + h)


def is_tweede(url: str | None) -> bool:
    b = van(url)
    return b is not None and b.tweede


def mag_importeren(url: str | None, commercieel: bool = False) -> bool:
    """Mag een importer van deze bron halen? Onbekende bronnen niet; `nee` alleen voor eigen studie (commercieel=False)."""
    b = van(url)
    if b is None:
        return False
    if b.hergebruik == "open":
        return True
    if b.hergebruik in ("onbekend", "nee"):
        return not commercieel
    return False  # vergunning: pas als die er is (dan wordt het 'open' met de vergunning als licentie)

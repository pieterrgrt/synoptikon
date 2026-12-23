"""Leading cases van Engeland & Wales en de Verenigde Staten, waar thema's en leerstukken naar verwijzen.

Per zaak alleen metadata en een samenvatting in eigen woorden: geen tekst of headnote van een uitgever. Citatie, jaar en
hof en de samenvatting zijn in december 2026 nagegaan bij `bron_url`: voor de VS de uitspraak zelf in het Caselaw Access
Project (Harvard) of bij Cornell LII, voor Engeland Find Case Law (National Archives) of, waar de uitspraak daar niet
staat, het Wikipedia-artikel over de zaak of het leerstuk, of een latere uitspraak die de zaak bespreekt. Wat zo niet te controleren was, staat er niet in.

`bron_id` is de citatie waaronder de zaak bekendstaat: de neutrale citatie voor uitspraken vanaf 2001 (zo levert ook Find
Case Law ze), anders de law report. De nummers `[1932] UKHL 100` van vóór 2001 zijn later toegekend en staan bij
`parallel`. `datum` is de dag van de uitspraak, of alleen het jaar als de bron de dag niet noemt; dat jaar kan eerder zijn
dan dat van de law report. `hof` (US) staat in de citatie vóór het jaar als de naam van de reporter het hof niet verraadt: (2d Cir. 1965).
"""

WIKI = "https://en.wikipedia.org/wiki/"
FCL = "https://caselaw.nationalarchives.gov.uk/"
LII = "https://www.law.cornell.edu/supremecourt/text/"


def _cap(plek: str) -> str:
    """De pagina van een uitspraak in het Caselaw Access Project: reporter/deel/bladzijde-volgnummer."""
    return "https://static.case.law/" + "/html/".join(plek.rsplit("/", 1)) + ".html"


def _z(stelsel: str, bron_id: str, titel: str, gerecht: str, datum: str, bron_url: str, samenvatting: str,
       parallel: tuple[str, ...] = (), hof: str | None = None) -> dict:
    return dict(stelsel=stelsel, bron_id=bron_id, titel=titel, gerecht=gerecht, datum=datum, bron_url=bron_url,
                samenvatting=samenvatting, parallel=list(parallel), hof=hof)


LEADING_CASES = [
    # --- Engeland & Wales: contract --------------------------------------------------
    _z("EN", "(1854) 9 Exch 341", "Hadley v Baxendale", "EN-EXCH", "1854-02-23",
       WIKI + "Hadley_v_Baxendale",
       "Schade door wanprestatie wordt vergoed als zij naar de gewone gang van zaken uit de tekortkoming "
       "voortvloeit, of als beide partijen haar bij het sluiten van het contract als waarschijnlijk gevolg konden "
       "voorzien. Bijzondere omstandigheden tellen alleen mee als ze aan de wederpartij bekend waren; de molenaar "
       "kreeg zijn gederfde winst door een te laat bezorgde krukas daarom niet vergoed.", ("[1854] EWHC J70", "156 ER 145",)),
    _z("EN", "[1893] 1 QB 256", "Carlill v Carbolic Smoke Ball Co", "EN-EWCA", "1892-12-07",
       WIKI + "Carlill_v_Carbolic_Smoke_Ball_Co",
       "Een advertentie die een beloning belooft aan wie een voorwaarde vervult, kan een aanbod aan het publiek "
       "zijn. Wie de gevraagde handeling verricht, aanvaardt daarmee; vooraf melden hoeft niet, en de handeling zelf "
       "is de consideration. Dat de adverteerder geld had gestort, liet zien dat de belofte serieus was.", ("[1892] EWCA Civ 1",)),
    _z("EN", "[1989] QB 433", "Interfoto Picture Library Ltd v Stiletto Visual Programmes Ltd", "EN-EWCA", "1987",
       WIKI + "Interfoto_Picture_Library_Ltd_v_Stiletto_Visual_Programmes_Ltd",
       "Een ongebruikelijk bezwarend beding in standaardvoorwaarden geldt alleen als de wederpartij er duidelijk op "
       "is gewezen; de torenhoge bewaarvergoeding voor te laat teruggebrachte dia's bond daarom niet. Bingham LJ "
       "plaatst dat naast de goede trouw van andere stelsels: het Engelse recht kent geen algemeen beginsel, maar "
       "bereikt met losse regels vaak hetzelfde.", ("[1987] EWCA Civ 6",)),
    _z("EN", "[2013] EWHC 111 (QB)", "Yam Seng Pte Ltd v International Trade Corporation Ltd", "EN-EWHC", "2013-02-01",
       FCL + "ewhc/qb/2013/111",
       "Leggatt J leest in een langlopende distributieovereenkomst een verplichting tot eerlijkheid als stilzwijgend "
       "beding, als uitleg van wat partijen bedoelden. Een algemene plicht tot goede trouw die voor alle "
       "handelscontracten geldt, erkent ook deze uitspraak niet."),
    _z("EN", "[1908] 2 KB 1", "Nash v Inman", "EN-EWCA", "1908-03-05",
       WIKI + "Nash_v_Inman",
       "Een minderjarige hoeft alleen voor necessaries te betalen. De leverancier moet bewijzen dat de zaken bij "
       "zijn levensstandaard passen én dat hij er nog niet genoeg van had; de kleermaker van een student met een "
       "volle kleerkast kreeg daarom niets."),
    _z("EN", "(1871) LR 6 QB 597", "Smith v Hughes", "EN-KBC", "1871-06-06",
       WIKI + "Smith_v_Hughes",
       "Bij de totstandkoming telt hoe een redelijke wederpartij iemands woorden en gedrag mag opvatten, niet wat "
       "hij innerlijk wilde. Een verkoper hoeft een vergissing van de koper over een eigenschap van de zaak (oude of "
       "nieuwe haver) niet te corrigeren als hij die niet zelf heeft veroorzaakt."),
    _z("EN", "[1953] 1 QB 401", "Pharmaceutical Society of Great Britain v Boots Cash Chemists (Southern) Ltd", "EN-EWCA", "1953-02-05",
       WIKI + "Pharmaceutical_Society_of_GB_v_Boots_Cash_Chemists_(Southern)_Ltd",
       "Waren in het schap van een zelfbedieningswinkel zijn een uitnodiging om een aanbod te doen. De klant doet "
       "het aanbod aan de kassa en de winkel aanvaardt het daar."),
    _z("EN", "(1876) 2 Ch D 463", "Dickinson v Dodds", "EN-EWCA", "1876",
       WIKI + "Dickinson_v_Dodds",
       "Een aanbod kan tot de aanvaarding worden herroepen, ook als is toegezegd dat het tot een bepaalde dag "
       "openblijft, want voor die toezegging is geen consideration gegeven. Weet de wederpartij via een derde dat de "
       "aanbieder van gedachten is veranderd, dan kan zij niet meer aanvaarden."),
    _z("EN", "(1840) 49 ER 132", "Hyde v Wrench", "EN-CH", "1840-12-08",
       WIKI + "Hyde_v_Wrench",
       "Een tegenbod verwerpt het oorspronkelijke aanbod, dat daarmee vervalt. Wie eerst minder biedt, kan het "
       "eerste aanbod daarna niet alsnog aanvaarden.", ("[1840] EWHC Ch J90",)),
    _z("EN", "[1979] 1 WLR 401", "Butler Machine Tool Co Ltd v Ex-Cell-O Corporation (England) Ltd", "EN-EWCA", "1977",
       WIKI + "Butler_Machine_Tool_Co_Ltd_v_Ex-Cell-O_Corp_(England)_Ltd",
       "Verwijzen beide partijen naar hun eigen voorwaarden, dan volgt de meerderheid de gewone regels van aanbod en "
       "tegenbod: de laatste set die wordt aanvaard, geldt. De verkoper die het antwoordstrookje van de koper "
       "terugstuurde, aanvaardde diens voorwaarden en verloor zijn prijsherzieningsclausule.", ("[1977] EWCA Civ 9",)),
    _z("EN", "(1818) 1 B & Ald 681", "Adams v Lindsell", "EN-KBC", "1818-06-05",
       WIKI + "Adams_v_Lindsell",
       "Bij aanvaarding per post komt het contract tot stand op het moment dat de brief wordt verstuurd (postal "
       "rule), niet pas bij ontvangst. Anders zouden partijen eindeloos op elkaars bevestiging moeten wachten.", ("[1818] EWHC KB J59",)),
    _z("EN", "[1955] 2 QB 327", "Entores Ltd v Miles Far East Corporation", "EN-EWCA", "1955-05-17",
       WIKI + "Entores_Ltd_v_Miles_Far_East_Corp",
       "Bij rechtstreekse communicatie zoals telefoon en telex geldt de postal rule niet. Het contract ontstaat waar "
       "en wanneer de aanbieder de aanvaarding ontvangt.", ("[1955] EWCA Civ 3",)),
    _z("EN", "[1992] 2 AC 128", "Walford v Miles", "EN-UKHL", "1992",
       WIKI + "Good_faith_(law)",
       "Een afspraak om te goeder trouw te onderhandelen is te onbepaald om af te dwingen. Partijen mogen "
       "onderhandelingen in beginsel afbreken; een lock-outbeding zonder termijn helpt niet."),
    _z("EN", "[1919] 2 KB 571", "Balfour v Balfour", "EN-EWCA", "1919-06-25",
       WIKI + "Balfour_v_Balfour",
       "Zonder de bedoeling om juridisch gebonden te zijn is er geen contract. Bij afspraken tussen echtgenoten die "
       "samenleven wordt die bedoeling in de regel niet aangenomen (Atkin LJ), dus de toegezegde maandelijkse "
       "toelage was niet afdwingbaar."),
    _z("EN", "[1991] 1 QB 1", "Williams v Roffey Bros & Nicholls (Contractors) Ltd", "EN-EWCA", "1989-11-23",
       WIKI + "Williams_v_Roffey_Bros_%26_Nicholls_(Contractors)_Ltd",
       "Een belofte om meer te betalen voor werk dat al verschuldigd was, kan bindend zijn als de belover daar "
       "praktisch voordeel van heeft en de belofte niet door dwang of bedrog is verkregen. Dat verzacht de regel dat "
       "het nakomen van een bestaande plicht geen consideration is."),
    _z("EN", "[1915] AC 847", "Dunlop Pneumatic Tyre Co Ltd v Selfridge & Co Ltd", "EN-UKHL", "1915-04-26",
       WIKI + "Dunlop_Pneumatic_Tyre_Co_Ltd_v_Selfridge_%26_Co_Ltd",
       "Alleen een partij kan uit een contract vorderen, en alleen als zij er zelf consideration voor heeft gegeven. "
       "Dunlop kon het prijsbeding dat een tussenhandelaar met Selfridge was overeengekomen, dus niet zelf "
       "afdwingen.", ("[1915] UKHL 1",)),
    _z("EN", "(1861) 1 B & S 393", "Tweddle v Atkinson", "EN-KBC", "1861-06-07",
       WIKI + "Tweddle_v_Atkinson",
       "Een derde kan een contract dat in zijn voordeel is gesloten niet afdwingen, omdat hij er geen partij bij is "
       "en er niets voor heeft gegeven. De Contracts (Rights of Third Parties) Act 1999 maakt daar nu een ruime "
       "uitzondering op.", ("[1861] EWHC QB J57",)),
    _z("EN", "(1877) 2 CPD 416", "Parker v South Eastern Railway Co", "EN-EWCA", "1877",
       WIKI + "Parker_v_South_Eastern_Rly_Co",
       "Voorwaarden op een kaartje of ander ongetekend stuk gelden als de gebruiker redelijkerwijs heeft gedaan wat "
       "nodig is om de wederpartij erop te wijzen. Of zij de voorwaarden echt heeft gelezen, doet er dan niet toe."),
    _z("EN", "[1998] 1 WLR 896", "Investors Compensation Scheme Ltd v West Bromwich Building Society", "EN-UKHL", "1997",
       WIKI + "Investors_Compensation_Scheme_Ltd_v_West_Bromwich_Building_Society",
       "Een contract betekent wat een redelijk persoon met de achtergrondkennis van partijen eruit zou begrijpen "
       "(Lord Hoffmann). Eerdere onderhandelingen tellen daarbij niet mee, en de achtergrond kan laten zien dat "
       "partijen verkeerde woorden hebben gebruikt.", ("[1997] UKHL 28",)),
    _z("EN", "[2015] UKSC 36", "Arnold v Britton", "EN-UKSC", "2015-06-10",
       FCL + "uksc/2015/36",
       "De natuurlijke betekenis van de gekozen woorden weegt zwaar: de rechter herschrijft een duidelijk beding "
       "niet omdat het achteraf slecht uitpakt. De huurders van vakantiehuisjes bleven gebonden aan een "
       "servicebijdrage die elk jaar met een vast percentage steeg."),
    _z("EN", "[2015] UKSC 72", "Marks and Spencer plc v BNP Paribas Securities Services Trust Co (Jersey) Ltd", "EN-UKSC", "2015-12-02",
       FCL + "uksc/2015/72",
       "Een beding wordt alleen in een contract ingelezen als dat nodig is om het zakelijk werkbaar te maken, of als "
       "het zo vanzelf spreekt dat het geen vermelding behoefde. Dat het redelijk zou zijn, is niet genoeg. Een "
       "huurder die tussentijds opzegde, kreeg zijn vooruitbetaalde huur daarom niet deels terug."),
    _z("EN", "[1932] AC 161", "Bell v Lever Brothers Ltd", "EN-UKHL", "1931-12-15",
       WIKI + "Bell_v_Lever_Brothers_Ltd",
       "Wederzijdse dwaling over een eigenschap van de prestatie maakt een contract alleen nietig als de prestatie "
       "daardoor wezenlijk anders is dan partijen dachten. De afvloeiingsregeling met twee bestuurders die ook "
       "zonder vergoeding ontslagen hadden kunnen worden, bleef geldig.", ("[1931] UKHL 2",)),
    _z("EN", "[2002] EWCA Civ 1407", "Great Peace Shipping Ltd v Tsavliris Salvage (International) Ltd", "EN-EWCA", "2002",
       WIKI + "Great_Peace_Shipping_Ltd_v_Tsavliris_(International)_Ltd",
       "Gemeenschappelijke dwaling maakt een contract alleen nietig als nakoming van wat is afgesproken daardoor "
       "wezenlijk onmogelijk is. Een aparte, ruimere vernietigingsgrond in equity bestaat er niet naast.", ("[2003] QB 679",)),
    _z("EN", "(1889) 14 App Cas 337", "Derry v Peek", "EN-UKHL", "1889-07-01",
       WIKI + "Derry_v_Peek",
       "Bedrog (deceit) vereist een onjuiste mededeling die bewust, zonder erin te geloven of onverschillig voor de "
       "juistheid is gedaan. Wie eerlijk maar onzorgvuldig iets verkeerds zegt, pleegt geen bedrog; voor "
       "onzorgvuldige mededelingen kwamen later Hedley Byrne en de Misrepresentation Act 1967.", ("[1889] UKHL 1",)),
    _z("EN", "[1982] 2 All ER 67", "Universe Tankships Inc of Monrovia v International Transport Workers' Federation", "EN-UKHL", "1982",
       WIKI + "Universe_Tankships_Inc._of_Monrovia_v_International_Transport_Workers%27_Federation",
       "Ook economische druk kan een contract vernietigbaar maken, als de toestemming is verkregen met druk die het "
       "recht niet als legitiem beschouwt. Wie na het wegvallen van de druk het contract bevestigt, verliest dat "
       "recht."),
    _z("EN", "[2001] UKHL 44", "Royal Bank of Scotland plc v Etridge (No 2)", "EN-UKHL", "2001-10-11",
       WIKI + "Royal_Bank_of_Scotland_plc_v_Etridge_(No_2)",
       "Undue influence kan bewezen worden of worden vermoed uit een vertrouwensrelatie plus een transactie die om "
       "uitleg vraagt. Een bank die weet dat iemand borg staat voor de schulden van de partner, moet zorgen dat die "
       "persoon onafhankelijk juridisch advies krijgt; anders kan zij zich niet op de zekerheid beroepen.", ("[2002] 2 AC 773",)),
    _z("EN", "[1965] 1 QB 525", "Car and Universal Finance Co Ltd v Caldwell", "EN-EWCA", "1965",  # jaar van de law report; de bron noemt geen dag
       WIKI + "Car_and_Universal_Finance_Co_Ltd_v_Caldwell",
       "Wie door bedrog een contract sloot, vernietigt het in beginsel door mededeling aan de wederpartij. Is die "
       "onvindbaar, dan volstaat een ondubbelzinnige daad, zoals aangifte bij de politie; een latere koper te goeder "
       "trouw krijgt dan geen eigendom."),
    _z("EN", "[1950] 2 KB 86", "Leaf v International Galleries", "EN-EWCA", "1950",
       WIKI + "Leaf_v_International_Galleries",
       "Het recht om wegens een onjuiste mededeling te ontbinden (rescission) vervalt door tijdsverloop, ook als de "
       "koper de fout niet eerder ontdekte. Vijf jaar na de koop van een schilderij dat niet van Constable bleek te "
       "zijn, was te laat."),
    _z("EN", "[2016] UKSC 42", "Patel v Mirza", "EN-UKSC", "2016-07-20",
       FCL + "uksc/2016/42",
       "Of een ongeoorloofd doel een vordering blokkeert, hangt af van het doel van de geschonden norm, andere "
       "betrokken belangen en de evenredigheid van het afwijzen. Wie geld betaalde voor een plan met voorkennis dat "
       "niet doorging, kon het terugvorderen."),
    _z("EN", "[2019] UKSC 32", "Tillman v Egon Zehnder Ltd", "EN-UKSC", "2019-07-03",
       FCL + "uksc/2019/32",
       "Een ongeldig deel van een beding kan worden geschrapt als de rest zonder toevoeging of wijziging blijft "
       "staan (blue pencil) en het geheel van de bedingen niet wezenlijk verandert. Een te ruim concurrentiebeding "
       "bleef zo voor het overige geldig."),
    _z("EN", "[1964] 2 QB 480", "Freeman & Lockyer v Buckhurst Park Properties (Mangal) Ltd", "EN-EWCA", "1964",
       WIKI + "Freeman_v_Buckhurst_Park_Properties_(Mangal)_Ltd",
       "Diplock LJ onderscheidt werkelijke bevoegdheid (tussen principaal en agent) van schijnbevoegdheid, die "
       "berust op een voorstelling van de principaal waarop de derde vertrouwde. De vennootschap was gebonden aan "
       "een bestuurder die met haar goedvinden als managing director optrad."),
    _z("EN", "[1967] 2 AC 46", "Boardman v Phipps", "EN-UKHL", "1966-11-03",
       WIKI + "Boardman_v_Phipps",
       "Wie in een vertrouwenspositie kennis en kansen krijgt, moet de winst die hij daarmee zonder geïnformeerde "
       "toestemming maakt afdragen, ook als hij eerlijk was en de trust er beter van werd. De rechter kan wel een "
       "vergoeding voor het werk toekennen.", ("[1966] UKHL 2",)),
    _z("EN", "[1980] AC 827", "Photo Production Ltd v Securicor Transport Ltd", "EN-UKHL", "1980-02-14",
       WIKI + "Photo_Production_Ltd_v_Securicor_Transport_Ltd",
       "Of een uitsluitingsbeding een ernstige tekortkoming dekt, is een kwestie van uitleg; een aparte regel dat "
       "fundamental breach het beding wegneemt, bestaat niet. Een bewaker stookte een vuurtje waardoor de fabriek afbrandde, maar zijn "
       "werkgever was door het beding niet aansprakelijk.", ("[1980] UKHL 2",)),
    _z("EN", "(1863) 3 B & S 826", "Taylor v Caldwell", "EN-KBC", "1863-05-06",
       WIKI + "Taylor_v_Caldwell",
       "Hangt nakoming af van het voortbestaan van een bepaalde zaak en gaat die buiten schuld teniet, dan zijn "
       "beide partijen bevrijd. De verhuurder van een afgebrande concertzaal hoefde geen schadevergoeding te "
       "betalen.", ("[1863] EWHC QB J1",)),
    _z("EN", "[1903] 2 KB 740", "Krell v Henry", "EN-EWCA", "1903",
       WIKI + "Krell_v_Henry",
       "Een contract vervalt ook als nakoming nog mogelijk is maar het doel dat beide partijen als grondslag zagen, "
       "wegvalt. De huurder van een kamer met uitzicht op de kroningsoptocht hoefde niet te betalen toen de optocht "
       "werd uitgesteld."),
    _z("EN", "[1956] AC 696", "Davis Contractors Ltd v Fareham Urban District Council", "EN-UKHL", "1956-04-19",
       WIKI + "Davis_Contractors_Ltd_v_Fareham_UDC",
       "Frustration doet zich alleen voor als nakoming door gewijzigde omstandigheden iets wezenlijk anders wordt "
       "dan is afgesproken. Dat bouwen veel langer duurde en duurder werd door gebrek aan arbeiders, was niet "
       "genoeg.", ("[1956] UKHL 3",)),
    _z("EN", "[1962] 2 QB 26", "Hong Kong Fir Shipping Co Ltd v Kawasaki Kisen Kaisha Ltd", "EN-EWCA", "1961",
       WIKI + "Hong_Kong_Fir_Shipping_Co_Ltd_v_Kawasaki_Kisen_Kaisha_Ltd",
       "Niet elk beding is vooraf condition of warranty. Bij een tussensoort (innominate term) mag de wederpartij "
       "alleen beëindigen als de gevolgen van de tekortkoming haar vrijwel het hele voordeel van het contract "
       "ontnemen.", ("[1961] EWCA Civ 7",)),
    _z("EN", "[1981] 1 WLR 711", "Bunge Corporation v Tradax Export SA", "EN-UKHL", "1981-05-07",
       WIKI + "Bunge_Corp_v_Tradax_Export_SA",
       "Een termijn in een handelscontract kan een condition zijn, zodat elke overschrijding tot beëindiging bevoegd "
       "maakt, hoe klein de gevolgen ook zijn. Of een beding een condition is, hangt af van wat partijen ermee "
       "bedoelden.", ("[1981] UKHL 11",)),
    _z("EN", "[1998] AC 1", "Co-operative Insurance Society Ltd v Argyll Stores (Holdings) Ltd", "EN-UKHL", "1997",
       WIKI + "Co-op_Insurance_Society_Ltd_v_Argyll_Stores_Holdings_Ltd",
       "Nakoming in natura is een uitzondering, die de rechter niet geeft als schadevergoeding volstaat of als het "
       "bevel telkens nieuwe procedures over de uitvoering zou opleveren. Een supermarkt werd daarom niet gedwongen "
       "verliesgevend open te blijven.", ("[1997] UKHL 17",)),
    _z("EN", "[2015] UKSC 67", "Cavendish Square Holding BV v Makdessi", "EN-UKSC", "2015-11-04",
       FCL + "uksc/2015/67",
       "Een boetebeding is alleen ongeldig als het een nevenverplichting oplegt die buiten verhouding staat tot het "
       "legitieme belang van de wederpartij bij nakoming. Een getrouwe schatting van de schade hoeft het niet te "
       "zijn. De rechter matigt niet: het beding geldt of geldt niet."),
    _z("EN", "[1973] QB 233", "Jarvis v Swans Tours Ltd", "EN-EWCA", "1972",
       WIKI + "Jarvis_v_Swans_Tours_Ltd",
       "Is plezier of ontspanning juist wat het contract belooft, dan kan de teleurgestelde partij ook voor de "
       "teleurstelling zelf vergoeding krijgen. Een mislukte skivakantie leverde meer op dan het verschil in waarde.", ("[1972] EWCA Civ 8",)),
    _z("EN", "[1994] 1 AC 85", "Linden Gardens Trust Ltd v Lenesta Sludge Disposals Ltd", "EN-UKHL", "1993",
       WIKI + "Linden_Gardens_Trust_Ltd_v_Lenesta_Sludge_Disposals_Ltd",
       "Een contractueel verbod om rechten zonder toestemming over te dragen is geldig; de cessie heeft dan "
       "tegenover de schuldenaar geen effect. Een beroep op de openbare orde daartegen slaagde niet."),
    _z("EN", "[1958] 2 QB 9", "Hanak v Green", "EN-EWCA", "1958",
       FCL + "ewca/civ/2010/667",  # Geldof v Simon Carves, [22]-[24]: bespreekt Hanak v Green met deze vindplaats
       "Tegenvorderingen die nauw met de vordering samenhangen, kunnen in equity worden verrekend, ook als hun "
       "omvang nog niet vaststaat. De uitspraak ordent de verschillende soorten verrekening. De bronlink gaat naar "
       "Geldof v Simon Carves [2010] EWCA Civ 667, dat de zaak bespreekt."),
    _z("EN", "[2011] UKSC 41", "Autoclenz Ltd v Belcher", "EN-UKSC", "2011-07-27",
       FCL + "uksc/2011/41",
       "Bij arbeid telt de werkelijke afspraak, niet de tekst die de sterkere partij heeft opgesteld. Autowassers "
       "die volgens hun contract zelfstandige waren, waren in werkelijkheid werknemer."),
    _z("EN", "[2001] UKHL 8", "Bank of Credit and Commerce International SA v Ali", "EN-UKHL", "2001-03-01",
       WIKI + "Bank_of_Credit_and_Commerce_International_SA_v_Ali",
       "Een schikking met algemene kwijting wordt uitgelegd als elk ander contract. Een vordering waarvan partijen "
       "het bestaan niet konden vermoeden, valt er niet zonder duidelijke woorden onder."),
    _z("EN", "(1848) 2 HLC 28", "Foley v Hill", "EN-UKHL", "1848-08-01",
       WIKI + "Foley_v_Hill",
       "Geld op een bankrekening wordt eigendom van de bank, die een gelijk bedrag schuldig is. De bank is "
       "schuldenaar van de klant en geen trustee of bewaarder."),
    # --- Engeland & Wales: restitution -----------------------------------------------
    _z("EN", "(1760) 2 Bur 1005", "Moses v Macferlan", "EN-KBC", "1760-05-19",
       WIKI + "Moses_v_Macferlan",
       "Lord Mansfield laat geld terugvorderen dat iemand naar billijkheid niet mag houden, bijvoorbeeld na betaling "
       "bij vergissing, voor een prestatie die uitbleef of onder druk. De zaak geldt als beginpunt van het Engelse "
       "restitutierecht."),
    _z("EN", "[1991] 2 AC 548", "Lipkin Gorman v Karpnale Ltd", "EN-UKHL", "1991-06-06",
       WIKI + "Lipkin_Gorman_v_Karpnale_Ltd",
       "Het House of Lords erkent ongerechtvaardigde verrijking als grondslag van de vordering tot teruggave, met "
       "als verweer dat de ontvanger zijn positie te goeder trouw heeft gewijzigd (change of position). Een "
       "speelclub moest gestolen geld van een advocatenkantoor na aftrek van uitbetaalde winsten teruggeven."),
    _z("EN", "[1999] 2 AC 349", "Kleinwort Benson Ltd v Lincoln City Council", "EN-UKHL", "1998-10-29",
       WIKI + "Local_authorities_swaps_litigation",
       "Ook wie door een vergissing over het recht betaalde, kan het geld terugvorderen; de oude regel dat alleen "
       "een feitelijke vergissing telt, is verlaten.", ("[1998] UKHL 38",)),
    _z("EN", "[2013] UKSC 50", "Benedetti v Sawiris", "EN-UKSC", "2013-07-17",
       FCL + "uksc/2013/50",
       "De waarde van een verrijking door diensten is in beginsel de objectieve marktwaarde. Een hoger aanbod van de "
       "ontvanger verhoogt dat bedrag niet."),
    _z("EN", "(1886) 34 Ch D 234", "Falcke v Scottish Imperial Insurance Co", "EN-EWCA", "1886",
       WIKI + "Falcke_v_Scottish_Imperial_Insurance_Co",
       "Wie ongevraagd andermans belang behartigt of andermans goed in stand houdt, krijgt daarvoor in beginsel geen "
       "vergoeding of zekerheidsrecht (Bowen LJ). Voor berging op zee geldt een uitzondering."),
    _z("EN", "[1999] 1 AC 221", "Banque Financière de la Cité v Parc (Battersea) Ltd", "EN-UKHL", "1998",
       WIKI + "Banque_Financi%C3%A8re_de_la_Cit%C3%A9_v_Parc_(Battersea)_Ltd",
       "Subrogatie kan een middel zijn om ongerechtvaardigde verrijking ongedaan te maken. Wie met zijn geld een "
       "gesecureerde schuld liet aflossen, trad tegenover een andere crediteur die anders zou profiteren in de rang "
       "van de afgeloste schuldeiser.", ("[1998] UKHL 7",)),
    _z("EN", "[2007] UKHL 34", "Sempra Metals Ltd v Inland Revenue Commissioners", "EN-UKHL", "2007",
       WIKI + "Sempra_Metals_Ltd_v_IRC",
       "Bij teruggave van te vroeg betaalde belasting kan ook samengestelde rente worden toegewezen, omdat het "
       "gebruik van geld zelf een verrijking is.", ("[2008] AC 561",)),
    # --- Engeland & Wales: tort ------------------------------------------------------
    _z("EN", "[1932] AC 562", "Donoghue v Stevenson", "EN-UKHL", "1932-05-26",
       WIKI + "Donoghue_v_Stevenson",
       "Een fabrikant heeft tegenover de uiteindelijke gebruiker een zorgplicht, ook zonder contract, als zijn "
       "product die gebruiker bereikt zonder dat tussentijdse controle te verwachten is. Lord Atkin herleidde dat "
       "tot het neighbour principle: je moet redelijke zorg betrachten voor wie je handelen voorzienbaar kan raken. "
       "Formeel een Schotse zaak, maar het uitgangspunt van de Engelse tort of negligence.", ("[1932] UKHL 100",)),
    _z("EN", "[1990] 2 AC 605", "Caparo Industries plc v Dickman", "EN-UKHL", "1990-02-08",
       WIKI + "Caparo_Industries_plc_v_Dickman",
       "Voor een zorgplicht in een nieuw geval zijn voorzienbaarheid van de schade en een nauwe verhouding "
       "(proximity) nodig, en moet de plicht fair, just and reasonable zijn. De accountant die een jaarrekening "
       "controleert, staat niet in voor de verliezen van beleggers die op grond daarvan aandelen kopen.", ("[1990] UKHL 2",)),
    _z("EN", "[2018] UKSC 4", "Robinson v Chief Constable of West Yorkshire Police", "EN-UKSC", "2018-02-08",
       FCL + "uksc/2018/4",
       "Caparo is geen test die in elke zaak opnieuw moet worden doorlopen: de rechter volgt gevestigde categorieën "
       "en ontwikkelt het recht stapsgewijs naar analogie. De politie heeft de gewone zorgplicht om niet zelf letsel "
       "toe te brengen, hier aan een voorbijgangster bij een aanhouding op straat."),
    _z("EN", "[1964] AC 465", "Hedley Byrne & Co Ltd v Heller & Partners Ltd", "EN-UKHL", "1963-05-28",
       WIKI + "Hedley_Byrne_%26_Co_Ltd_v_Heller_%26_Partners_Ltd",
       "Wie in een bijzondere verhouding een mededeling doet waarop de ander redelijkerwijs vertrouwt, heeft een "
       "zorgplicht, ook als er alleen vermogensschade is en geen contract. De bank ging vrijuit omdat zij elke "
       "verantwoordelijkheid had uitgesloten.", ("[1963] UKHL 4",)),
    _z("EN", "(1853) 2 E & B 216", "Lumley v Gye", "EN-KBC", "1853",
       WIKI + "Lumley_v_Gye",
       "Wie een ander er bewust toe brengt een contract te breken, is zelf aansprakelijk tegenover de benadeelde "
       "contractspartij. De theaterdirecteur die een zangeres bij een concurrent wegkocht, kon daarvoor worden "
       "aangesproken.", ("[1853] EWHC QB J73",)),
    _z("EN", "[1895] AC 587", "Bradford Corporation v Pickles", "EN-UKHL", "1895-07-29",
       WIKI + "Bradford_Corporation_v_Pickles",
       "Een handeling die op zich geoorloofd is, wordt niet onrechtmatig door een kwade bedoeling. De grondeigenaar "
       "mocht het grondwater onder zijn land afleiden, ook al wilde hij de stad zo dwingen hem uit te kopen."),
    _z("EN", "[1997] AC 191", "South Australia Asset Management Corporation v York Montague Ltd", "EN-UKHL", "1996",
       WIKI + "South_Australia_Asset_Management_Corp_v_York_Montague_Ltd",
       "Aansprakelijkheid reikt niet verder dan de soort schade waartegen de geschonden plicht bescherming moest "
       "bieden. Een taxateur die te hoog waardeerde, betaalde daarom niet voor het verlies dat door de val van de "
       "markt ontstond.", ("[1996] UKHL 10",)),
    _z("EN", "(1868) LR 3 HL 330", "Rylands v Fletcher", "EN-UKHL", "1868-07-17",
       WIKI + "Rylands_v_Fletcher",
       "Wie op zijn land iets ongewoons verzamelt dat bij ontsnapping schade kan doen, is aansprakelijk als het "
       "ontsnapt, ook zonder onzorgvuldigheid. Het ging om water uit een reservoir dat de mijn van de buurman onder "
       "water zette.", ("[1868] UKHL 1",)),
    _z("EN", "[2002] UKHL 22", "Fairchild v Glenhaven Funeral Services Ltd", "EN-UKHL", "2002-06-20",
       WIKI + "Fairchild_v_Glenhaven_Funeral_Services_Ltd",
       "Kan een werknemer met mesothelioom niet bewijzen bij welke werkgever de fatale asbestvezels vandaan kwamen, "
       "dan is genoeg dat elke werkgever het risico wezenlijk heeft verhoogd.", ("[2003] 1 AC 32",)),
    _z("EN", "[2001] UKHL 22", "Lister v Hesley Hall Ltd", "EN-UKHL", "2001-05-03",
       WIKI + "Lister_v_Hesley_Hall_Ltd",
       "Een werkgever is risicoaansprakelijk voor een fout van een werknemer die nauw genoeg met diens werk "
       "samenhangt, ook als het om een opzettelijk misdrijf gaat. Het internaat was aansprakelijk voor misbruik door "
       "de beheerder."),
    _z("EN", "[2020] UKSC 13", "Barclays Bank plc v Various Claimants", "EN-UKSC", "2020-04-01",
       FCL + "uksc/2020/13",
       "Risicoaansprakelijkheid geldt alleen voor werknemers en verhoudingen die daarop lijken, niet voor echte "
       "zelfstandigen. De bank was niet aansprakelijk voor een arts die als zelfstandige sollicitanten keurde."),
    _z("EN", "[2013] UKSC 66", "Woodland v Essex County Council", "EN-UKSC", "2013-10-23",
       FCL + "uksc/2013/66",
       "In bepaalde gevallen kan iemand zijn zorgplicht niet door uitbesteden van zich afschuiven, bijvoorbeeld een "
       "school tegenover haar leerlingen. Zij staat dan in voor fouten van de zelfstandige die de taak uitvoert, "
       "hier zwemles onder schooltijd."),
    _z("EN", "[1992] 1 AC 310", "Alcock v Chief Constable of South Yorkshire Police", "EN-UKHL", "1991",
       WIKI + "Alcock_v_Chief_Constable_of_South_Yorkshire_Police",
       "Wie psychisch letsel oploopt door wat een ander overkomt, heeft alleen een vordering bij een nauwe band met "
       "het slachtoffer, nabijheid in tijd en plaats, en eigen waarneming. De familieleden van slachtoffers van de "
       "Hillsborough-ramp voldeden daar niet aan."),
    # --- Engeland & Wales: goederenrecht en trusts -----------------------------------
    _z("EN", "[2002] UKHL 30", "J A Pye (Oxford) Ltd v Graham", "EN-UKHL", "2002-07-04",
       WIKI + "J_A_Pye_(Oxford)_Ltd_v_Graham",
       "Bezit bestaat uit feitelijke macht en de wil om voor zichzelf te bezitten; de wil om eigenaar te worden is "
       "niet nodig. Een boer die na afloop van een graascontract twaalf jaar doorging, verkreeg het land onder het "
       "oude registerrecht."),
    _z("EN", "(1722) 1 Str 505", "Armory v Delamirie", "EN-KBC", "1722-07-31",
       WIKI + "Armory_v_Delamirie",
       "De vinder van een zaak heeft een beter recht dan iedereen behalve de rechthebbende. De schoorsteenveger kon "
       "het juweel dat hij vond, opeisen bij de goudsmid die de stenen achterhield.", ("93 ER 664",)),
    _z("EN", "[1982] QB 1004", "Parker v British Airways Board", "EN-EWCA", "1981-12-21",
       WIKI + "Parker_v_British_Airways_Board",
       "Een zaak die los in een voor publiek toegankelijke ruimte ligt, komt de vinder toe, tenzij de houder van de "
       "ruimte kenbaar maakte dat hij er toezicht op gevonden zaken hield. De passagier mocht de armband uit de "
       "lounge houden."),
    _z("EN", "[1981] Ch 25", "Borden (UK) Ltd v Scottish Timber Products Ltd", "EN-EWCA", "1979-07-10",
       WIKI + "Borden_(UK)_Ltd_v_Scottish_Timber_Products_Ltd",
       "Verliest een grondstof door verwerking haar identiteit, dan vervalt de eigendom van de leverancier, ook bij "
       "eigendomsvoorbehoud. De hars die in spaanplaat was verwerkt, bestond niet meer."),
    _z("EN", "[1976] 1 WLR 676", "Aluminium Industrie Vaassen BV v Romalpa Aluminium Ltd", "EN-EWCA", "1976",
       WIKI + "Aluminium_Industrie_Vaassen_BV_v_Romalpa_Aluminium_Ltd",
       "Een eigendomsvoorbehoud werkt ook tegen de andere schuldeisers van een insolvente koper. De Nederlandse "
       "leverancier kon zijn aluminiumfolie opeisen en, volgens dit contract, ook de opbrengst van doorverkochte "
       "folie."),
    _z("EN", "[2005] UKHL 41", "Re Spectrum Plus Ltd", "EN-UKHL", "2005",
       WIKI + "Re_Spectrum_Plus_Ltd",
       "Mag de zekerheidsgever de opbrengst van zijn vorderingen vrij gebruiken, dan is de zekerheid een floating "
       "charge, ook als de akte haar fixed noemt. Beslissend is wat hij met de opbrengst mag doen, niet de naam.", ("[2005] 2 AC 680",)),
    _z("EN", "[2007] UKHL 17", "Stack v Dowden", "EN-UKHL", "2007-04-25",
       WIKI + "Stack_v_Dowden",
       "Staat een gezinswoning op naam van beide samenwoners, dan is het uitgangspunt dat zij ook economisch gelijk "
       "gerechtigd zijn. Wie meer claimt, moet aantonen dat partijen iets anders bedoelden; dat lukte hier, omdat "
       "zij hun geldzaken gescheiden hielden.", ("[2007] 2 AC 432",)),
    _z("EN", "[1956] Ch 131", "Re Ellenborough Park", "EN-EWCA", "1955-11-15",
       WIKI + "Re_Ellenborough_Park",
       "Een erfdienstbaarheid vereist een heersend en een dienend erf, nut voor het heersende erf, verschillende "
       "eigenaren of gebruikers en een recht dat zich voor vestiging leent. Het recht om een gemeenschappelijke tuin "
       "te gebruiken voldeed daaraan.", ("[1955] EWCA Civ 4",)),
    _z("EN", "[1985] AC 809", "Street v Mountford", "EN-UKHL", "1985-05-02",
       WIKI + "Street_v_Mountford",
       "Wie een woning voor bepaalde duur met exclusief bezit tegen huur krijgt, is huurder, ook als het contract "
       "hem een licence noemt.", ("[1985] UKHL 4",)),
    _z("EN", "[1952] Ch 499", "Re Rose", "EN-EWCA", "1952",
       WIKI + "Re_Rose",
       "Een schenking is voltooid zodra de schenker alles heeft gedaan wat hij zelf moest doen om over te dragen, "
       "ook als registratie door een ander nog volgt. Tot die registratie houdt hij de aandelen voor de begiftigde.", ("[1952] EWCA Civ 4",)),
    _z("EN", "(1703) 2 Ld Raym 909", "Coggs v Bernard", "EN-KBC", "1703",
       WIKI + "Coggs_v_Bernard",
       "Holt CJ deelt bewaring van andermans zaken in soorten in, elk met een eigen maatstaf van zorg, van bewaring "
       "om niet tot bruikleen en pand. Ook wie een zaak zonder vergoeding aanneemt, is aansprakelijk als hij er "
       "onzorgvuldig mee omgaat.", ("92 ER 107",)),
    _z("EN", "[1891] AC 531", "Income Tax Special Purposes Commissioners v Pemsel", "EN-UKHL", "1891",
       WIKI + "Charitable_trusts_in_English_law",
       "Lord Macnaghten verdeelt charitable purposes in vier groepen: armoede, onderwijs, godsdienst en andere "
       "doelen ten nutte van de gemeenschap. De eerste drie staan nog voorop in de lijst van s 3 Charities Act 2011."),
    _z("EN", "[1982] 1 WLR 522", "Conservative and Unionist Central Office v Burrell", "EN-EWCA", "1981-12-10",
       WIKI + "Conservative_and_Unionist_Central_Office_v_Burrell",
       "Een unincorporated association veronderstelt leden die door een overeenkomst met onderlinge rechten en "
       "plichten aan elkaar verbonden zijn. De Conservatieve Partij als geheel voldeed daar niet aan.", ("[1981] EWCA Civ 2",)),
    # --- Engeland & Wales: familie- en erfrecht --------------------------------------
    _z("EN", "(1866) LR 1 P & D 130", "Hyde v Hyde", "EN-PD", "1866-03-20",
       WIKI + "Hyde_v_Hyde",
       "Lord Penzance omschrijft het huwelijk als de vrijwillige verbintenis voor het leven van één man en één "
       "vrouw, met uitsluiting van alle anderen. Op het punt van het geslacht is dat achterhaald: de Marriage (Same "
       "Sex Couples) Act 2013 stelde het huwelijk voor paren van gelijk geslacht open."),
    _z("EN", "[2001] 1 AC 596", "White v White", "EN-UKHL", "2000-10-26",
       WIKI + "White_v_White",
       "Bij de verdeling na scheiding telt de bijdrage van wie voor het gezin zorgt even zwaar als die van wie het "
       "geld verdient. De rechter toetst zijn uitkomst aan gelijke verdeling als maatstaf en heeft een goede reden "
       "nodig om ervan af te wijken.", ("[2000] UKHL 54",)),
    _z("EN", "[2006] UKHL 24", "Miller v Miller", "EN-UKHL", "2006-05-24",
       WIKI + "Miller_v_Miller",
       "Een eerlijke verdeling na scheiding rust op drie overwegingen: behoefte, compensatie voor nadeel door het "
       "huwelijk en gelijk delen. In de gevoegde zaak McFarlane rechtvaardigde compensatie hoge periodieke "
       "betalingen."),
    _z("EN", "[2017] UKSC 17", "Ilott v The Blue Cross", "EN-UKSC", "2017-03-15",
       FCL + "uksc/2017/17",
       "Een meerderjarig kind heeft geen recht op een erfdeel, alleen op wat redelijk is voor zijn onderhoud, naar "
       "het oordeel van de rechter. De wens van de erflater weegt daarbij mee; de onterfde dochter hield het bedrag "
       "van de eerste rechter."),
    # --- Verenigde Staten: contract --------------------------------------------------
    _z("US", "84 N.H. 114", "Hawkins v. McGee", "US-ST-NH", "1929-06-04",
       _cap("nh/84/0114-01"),
       "Een arts die een volledig herstelde hand belooft, is aan die belofte gebonden. De schade is het verschil "
       "tussen de beloofde hand en de hand na de operatie (expectation), en niet een vergoeding voor de pijn van de "
       "ingreep.", ("146 A. 641",)),
    _z("US", "196 Va. 493", "Lucy v. Zehmer", "US-ST-VA", "1954-11-22",
       _cap("va/196/0493-01"),
       "Of iemand zich wilde binden, blijkt uit wat hij naar buiten toe zegt en doet. De verkoper die zijn boerderij "
       "op de achterkant van een restaurantbon verkocht, kon niet volhouden dat het een grap was, omdat de koper dat "
       "niet wist en niet hoefde te begrijpen.", ("84 S.E.2d 516",)),
    _z("US", "124 N.Y. 538", "Hamer v. Sidway", "US-ST-NY", "1891-04-14",
       _cap("ny/124/0538-01"),
       "Afzien van iets wat men mag doen is voldoende consideration, ook als het de belover niets oplevert. De neef "
       "die tot zijn 21e niet dronk, rookte of gokte, had recht op de beloofde 5.000 dollar."),
    _z("US", "144 N.Y. 392", "Strong v. Sheffield", "US-ST-NY", "1895-01-15",
       _cap("ny/144/0392-01"),
       "Een belofte die de belover tot niets verplicht, is geen consideration. De schuldeiser die beloofde te "
       "wachten tot hij zijn geld wilde hebben, had niets toegezegd; de borgstelling van de echtgenote bond haar "
       "niet."),
    _z("US", "263 N.Y. 79", "Kirke La Shelle Co. v. Paul Armstrong Co.", "US-ST-NY", "1933-11-21",
       _cap("ny/263/0079-01"),
       "Elk contract bevat een stilzwijgende verplichting tot good faith and fair dealing: geen partij mag de ander "
       "de vruchten van het contract ontnemen."),
    _z("US", "39 Wis. 2d 20", "Kiefer v. Fred Howe Motors, Inc.", "US-ST-WI", "1968-05-07",
       _cap("wis-2d/39/0020-01"),
       "Een minderjarige kan een contract dat niet over eerste levensbehoeften gaat, vernietigen, ook als hij bijna "
       "meerderjarig, gehuwd en werkend is. De koper van een auto kreeg zijn geld terug.", ("158 N.W.2d 288",)),
    _z("US", "25 N.Y.2d 196", "Ortelere v. Teachers' Retirement Board", "US-ST-NY", "1969-07-02",
       _cap("ny-2d/25/0196-01"),
       "Een contract is vernietigbaar als iemand door een geestelijke stoornis niet redelijk kon handelen en de "
       "wederpartij dat wist of kon weten, ook als hij begreep wat hij tekende."),
    _z("US", "7 N.Y.2d 465", "McConnell v. Commonwealth Pictures Corp.", "US-ST-NY", "1960-03-31",
       _cap("ny-2d/7/0465-01"),
       "De rechter helpt niemand die een op zich geldig contract met ernstige corruptie heeft uitgevoerd. De agent "
       "die een distributierecht met omkoping binnenhaalde, kreeg zijn commissie niet."),
    _z("US", "66 Mich. 568", "Sherwood v. Walker", "US-ST-MI", "1887-07-07",
       _cap("mich/66/0568-01"),
       "Dwalen beide partijen over de aard van de zaak zelf en niet alleen over een eigenschap, dan mag de "
       "benadeelde het contract vernietigen. De als onvruchtbaar verkochte koe bleek drachtig en hoefde niet "
       "geleverd te worden."),
    _z("US", "107 R.I. 406", "Halpert v. Rosenthal", "US-ST-RI", "1970-07-20",
       _cap("ri/107/0406-01"),
       "Ook een te goeder trouw gedane onjuiste mededeling over een wezenlijk punt geeft de koper het recht het "
       "contract te vernietigen. Het verkochte huis had termieten, anders dan de verkoper had gezegd.", ("267 A.2d 730",)),
    _z("US", "29 N.Y.2d 124", "Austin Instrument, Inc. v. Loral Corp.", "US-ST-NY", "1971-07-06",
       _cap("ny-2d/29/0124-01"),
       "Wie door de dreiging dat noodzakelijke goederen niet worden geleverd geen andere keus heeft dan een hogere "
       "prijs te betalen, kan die wijziging wegens economic duress aantasten. Vereist is dat de goederen niet elders "
       "te krijgen waren en een gewone schadeclaim niet volstond."),
    _z("US", "350 F.2d 445", "Williams v. Walker-Thomas Furniture Co.", "US-CA", "1965-08-11",
       _cap("f2d/350/0445-01"),
       "De rechter hoeft een contract niet af te dwingen dat bij het sluiten unconscionable was: geen zinvolle keuze "
       "voor de ene partij en voorwaarden die onredelijk gunstig zijn voor de andere.", hof="D.C. Cir."),
    _z("US", "164 Conn. 45", "Luttinger v. Rosen", "US-ST-CT", "1972-11-01",
       _cap("conn/164/0045-01"),
       "Een opschortende voorwaarde is een gebeurtenis die moet intreden voordat nakoming verschuldigd is. Toen de "
       "kopers de afgesproken hypotheek niet konden krijgen, kregen zij hun aanbetaling terug."),
    _z("US", "51 Cal. 2d 409", "Drennan v. Star Paving Co.", "US-ST-CA", "1958-12-31",
       _cap("cal-2d/51/0409-01"),
       "Een onderaannemer kan zijn bod niet meer herroepen als de hoofdaannemer er redelijkerwijs en voorzienbaar op "
       "heeft vertrouwd bij zijn eigen inschrijving. Vertrouwen vervangt hier de consideration."),
    _z("US", "26 Wis. 2d 683", "Hoffman v. Red Owl Stores, Inc.", "US-ST-WI", "1965-03-02",
       _cap("wis-2d/26/0683-01"),
       "Toezeggingen tijdens onderhandelingen kunnen via promissory estoppel tot aansprakelijkheid leiden, ook als "
       "het aanbod nog niet volledig was. Vergoed wordt wat nodig is om onrecht te voorkomen, niet de verwachte "
       "winst."),
    _z("US", "15 U.S. (2 Wheat.) 178", "Laidlaw v. Organ", "US-SCOTUS", "1817-02-20",
       _cap("us/15/0178-01"),
       "Een koper die nieuws heeft dat de prijs opdrijft, hoeft dat niet uit zichzelf aan de verkoper te vertellen "
       "als beiden evengoed toegang tot die informatie hebben. Hij mag de verkoper alleen niet misleiden.", ("15 U.S. 178",)),
    _z("US", "56 Wash. 2d 449", "Obde v. Schlemeyer", "US-ST-WA", "1960-06-30",
       _cap("wash-2d/56/0449-01"),
       "De verkoper die een gevaarlijk en voor de koper niet zichtbaar gebrek kent, moet het melden, ook als de "
       "koper er niet naar vraagt. Over termieten zwijgen was bedrog."),
    _z("US", "86 F.3d 1447", "ProCD, Inc. v. Zeidenberg", "US-CA", "1996-06-20",
       _cap("f3d/86/1447-01"),
       "Voorwaarden die pas in de doos zitten, binden de koper als de verpakking ernaar verwijst en hij het product "
       "kan teruggeven als hij ze niet aanvaardt.", hof="7th Cir."),
    _z("US", "190 F. Supp. 116", "Frigaliment Importing Co. v. B.N.S. International Sales Corp.", "US-DC", "1960-12-27",
       _cap("f-supp/190/0116-01"),
       "Is een woord (chicken) voor meer uitleg vatbaar, dan let de rechter op de tekst, de onderhandelingen, het "
       "handelsgebruik en de uitvoering. Wie zich op de engere betekenis beroept, moet die bewijzen.", hof="S.D.N.Y."),
    _z("US", "69 Cal. 2d 33", "Pacific Gas & Electric Co. v. G. W. Thomas Drayage & Rigging Co.", "US-ST-CA", "1968-07-11",
       _cap("cal-2d/69/0033-01"),
       "Bewijs van buiten het contract is toelaatbaar als het een uitleg ondersteunt waarvoor de tekst "
       "redelijkerwijs vatbaar is, ook als de tekst op het eerste gezicht duidelijk lijkt."),
    _z("US", "222 N.Y. 88", "Wood v. Lucy, Lady Duff-Gordon", "US-ST-NY", "1917-12-04",
       _cap("ny/222/0088-01"),
       "Een verplichting kan uit het geheel van het contract blijken zonder dat zij is uitgeschreven. Wie het "
       "exclusieve recht krijgt om iemands ontwerpen te exploiteren, belooft daarmee redelijke inspanningen."),
    _z("US", "20 N.Y. 268", "Lawrence v. Fox", "US-ST-NY", "1859",
       _cap("ny/20/0268-01"),
       "Een derde voor wie een belofte is gedaan, kan haar zelf afdwingen, ook al is hij geen partij. De schuldenaar "
       "die beloofde het geleende geld aan de schuldeiser van de uitlener te betalen, kon door die schuldeiser "
       "worden aangesproken."),
    _z("US", "250 N.Y. 159", "Langel v. Betz", "US-ST-NY", "1928-12-31",
       _cap("ny/250/0159-01"),
       "Wie een contract overneemt door cessie, neemt de verplichtingen niet vanzelf over; daarvoor is een belofte "
       "nodig. De verkoper kon de cessionaris van de koper dus niet tot afname dwingen."),
    _z("US", "223 Md. 305", "K & G Construction Co. v. Harris", "US-ST-MD", "1960-10-24",
       _cap("md/223/0305-01"),
       "Hangen de prestaties van partijen onderling samen, dan mag de een zijn betaling inhouden zolang de ander "
       "wezenlijk tekortschiet. De aannemer mocht de termijn opschorten nadat de onderaannemer een muur had "
       "beschadigd; weglopen was toen op zijn beurt wanprestatie."),
    _z("US", "172 Cal. 289", "Mineral Park Land Co. v. Howard", "US-ST-CA", "1916-03-13",
       _cap("cal/172/0289-01"),
       "Nakoming geldt als onmogelijk als zij alleen tegen buitensporige kosten kan. De aannemer hoefde grind onder "
       "de waterspiegel niet te winnen, omdat dat tien tot twaalf keer de gewone prijs kostte."),
    _z("US", "230 N.Y. 239", "Jacob & Youngs, Inc. v. Kent", "US-ST-NY", "1921-01-25",
       _cap("ny/230/0239-01"),
       "Een kleine, onopzettelijke afwijking na vrijwel volledige nakoming (substantial performance) kost de "
       "aannemer zijn aanspraak op de prijs niet. De opdrachtgever krijgt het verschil in waarde, niet de kosten van "
       "vervanging als die onevenredig zijn."),
    _z("US", "210 Md. 352", "Fiege v. Boehm", "US-ST-MD", "1956-06-18",
       _cap("md/210/0352-01"),
       "Afzien van een betwiste vordering is consideration voor een schikking als de eiser er te goeder trouw en op "
       "redelijke grond in geloofde. Dat later bleek dat de man niet de vader kon zijn, maakte de afspraak niet "
       "ongeldig."),
    _z("US", "20 Mass. (3 Pick.) 207", "Mills v. Wyman", "US-ST-MA", "1825",
       _cap("mass/20/0207-01"),
       "Een morele verplichting alleen maakt een belofte niet afdwingbaar. De vader die beloofde de verzorging van "
       "zijn volwassen zoon achteraf te betalen, was niet gebonden.", ("20 Mass. 207",)),
    _z("US", "60 Cal. 2d 92", "Tunkl v. Regents of the University of California", "US-ST-CA", "1963-07-09",
       _cap("cal-2d/60/0092-01"),
       "Een beding dat aansprakelijkheid voor eigen onzorgvuldigheid uitsluit, is ongeldig als het de openbare "
       "belangen raakt, bijvoorbeeld bij een noodzakelijke dienst waarbij de klant niet kan onderhandelen. Dat gold "
       "voor de opname in een ziekenhuis."),
    _z("US", "428 F.2d 1071", "Javins v. First National Realty Corp.", "US-CA", "1970-05-07",
       _cap("f2d/428/1071-01"),
       "In een huurcontract voor een woning zit een stilzwijgende garantie dat de woning bewoonbaar is en blijft, "
       "naar de maatstaf van de bouwvoorschriften. Schendt de verhuurder die, dan vervalt de huurplicht geheel of "
       "deels.", hof="D.C. Cir."),
    # --- Verenigde Staten: vertegenwoordiging, vennootschap en arbeid ----------------
    _z("US", "57 Idaho 792", "Gorton v. Doty", "US-ST-ID", "1937-05-27",
       _cap("idaho/57/0792-01"),
       "Vertegenwoordiging (agency) ontstaat als de een ermee instemt dat de ander voor hem en onder zijn toezicht "
       "handelt, en de ander dat aanvaardt. Een contract of betaling is niet nodig: wie haar auto uitleent mits een "
       "bepaalde persoon rijdt, kan principaal zijn.", ("69 P.2d 136",)),
    _z("US", "278 F.2d 79", "Lind v. Schenley Industries, Inc.", "US-CA", "1960-04-06",
       _cap("f2d/278/0079-01"),
       "Een principaal is gebonden als hij bij de derde de indruk wekt dat zijn agent bevoegd is, ook als die dat "
       "niet was (apparent authority). Een werknemer mocht vertrouwen op een toezegging over commissie van de chef "
       "naar wie de directie hem had verwezen.", hof="3d Cir."),
    _z("US", "249 N.Y. 458", "Meinhard v. Salmon", "US-ST-NY", "1928-12-31",
       _cap("ny/249/0458-01"),
       "Deelnemers in een gezamenlijke onderneming zijn elkaar de hoogste loyaliteit verschuldigd. Wie een kans "
       "krijgt die uit de onderneming voortkomt, moet haar met de ander delen of ten minste melden (Cardozo)."),
    _z("US", "246 N.Y. 213", "Martin v. Peyton", "US-ST-NY", "1927-07-20",
       _cap("ny/246/0213-01"),
       "Of er een partnership is, hangt af van het geheel van de afspraken, niet van wat partijen het noemen. "
       "Geldschieters met winstdeling en controlerechten waren hier nog geen vennoot, al is dat een kwestie van "
       "gradatie."),
    _z("US", "503 U.S. 318", "Nationwide Mutual Insurance Co. v. Darden", "US-SCOTUS", "1992-03-24",
       _cap("us/503/0318-01"),
       "Zegt een federale wet niet wie werknemer is, dan geldt de common-law-maatstaf: het recht van de "
       "opdrachtgever om te bepalen hoe het werk wordt gedaan, met een reeks andere omstandigheden.", ("112 S. Ct. 1344",)),
    # --- Verenigde Staten: torts -----------------------------------------------------
    _z("US", "248 N.Y. 339", "Palsgraf v. Long Island Railroad Co.", "US-ST-NY", "1928-05-29",
       _cap("ny/248/0339-01"),
       "Negligence vereist dat een plicht tegenover de eiser zelf is geschonden: alleen wie binnen het voorzienbare "
       "gevarenbereik staat, kan zich op de onzorgvuldigheid beroepen (Cardozo). Volgens de dissent van Andrews "
       "geldt de plicht tegenover iedereen en begrenst pas proximate cause de aansprakelijkheid.", ("162 N.E. 99",)),
    _z("US", "217 N.Y. 382", "MacPherson v. Buick Motor Co.", "US-ST-NY", "1916-03-14",
       _cap("ny/217/0382-01"),
       "De fabrikant van een zaak die bij een gebrek gevaarlijk is, moet zorgvuldig zijn tegenover iedereen die haar "
       "naar verwachting gebruikt, ook zonder contract. Daarmee verviel in New York het vereiste van privity voor "
       "aansprakelijkheid wegens onzorgvuldig gemaakte producten.", ("111 N.E. 1050",)),
    _z("US", "107 Minn. 145", "Tuttle v. Buck", "US-ST-MN", "1909-02-19",
       _cap("minn/107/0145-01"),
       "Concurreren mag, maar wie een zaak opent met als enig doel een ander kapot te maken, handelt onrechtmatig. "
       "De bankier die een kapperszaak begon om de plaatselijke barbier weg te werken, kon aansprakelijk zijn."),
    _z("US", "13 Cal. 3d 804", "Li v. Yellow Cab Co.", "US-ST-CA", "1975-03-31",
       _cap("cal-3d/13/0804-01"),
       "Californië vervangt de regel dat eigen schuld de hele vordering wegneemt door vermindering naar "
       "evenredigheid van de schuld (pure comparative negligence)."),
    _z("US", "68 Cal. 2d 728", "Dillon v. Legg", "US-ST-CA", "1968-06-21",
       _cap("cal-2d/68/0728-01"),
       "Een moeder die ziet hoe haar kind wordt doodgereden, kan haar schokschade vergoed krijgen, ook als zij zelf "
       "niet in gevaar was. Beslissend is de voorzienbaarheid: nabijheid, eigen waarneming en een nauwe band."),
    _z("US", "69 Cal. 2d 108", "Rowland v. Christian", "US-ST-CA", "1968-08-08",
       _cap("cal-2d/69/0108-01"),
       "De bezitter van een erf moet zich redelijk gedragen tegenover wie er komt; het onderscheid tussen "
       "trespasser, licensee en invitee is niet langer beslissend."),
    _z("US", "59 Cal. 2d 57", "Greenman v. Yuba Power Products, Inc.", "US-ST-CA", "1963-01-24",
       _cap("cal-2d/59/0057-01"),
       "De fabrikant is zonder schuld aansprakelijk als een product dat hij in het verkeer brengt een gebrek heeft "
       "en daardoor letsel veroorzaakt. Het gaat om aansprakelijkheid uit tort en niet uit garantie, zodat "
       "contractuele beperkingen niet gelden."),
    _z("US", "33 Cal. 2d 80", "Summers v. Tice", "US-ST-CA", "1948-11-17",
       _cap("cal-2d/33/0080-01"),
       "Handelden twee jagers onzorgvuldig en is niet vast te stellen wiens schot raakte, dan moet elk van hen "
       "bewijzen dat hij het niet was. Lukt dat niet, dan zijn beiden voor het geheel aansprakelijk."),
    _z("US", "26 Cal. 3d 588", "Sindell v. Abbott Laboratories", "US-ST-CA", "1980-03-20",
       _cap("cal-3d/26/0588-01"),
       "Kan het slachtoffer niet aanwijzen welke fabrikant het schadelijke geneesmiddel maakte, dan is elke "
       "aangesproken fabrikant aansprakelijk naar zijn marktaandeel, mits samen een wezenlijk deel van de markt is "
       "gedagvaard."),
    _z("US", "20 Cal. 3d 578", "American Motorcycle Ass'n v. Superior Court", "US-ST-CA", "1978-02-09",
       _cap("cal-3d/20/0578-01"),
       "Ook na de invoering van comparative negligence blijft ieder van meerdere daders tegenover het slachtoffer "
       "voor het geheel aansprakelijk. Onderling verdelen zij de schade naar ieders schuld."),
    _z("US", "398 F.2d 167", "Ira S. Bushey & Sons, Inc. v. United States", "US-CA", "1968-06-19",
       _cap("f2d/398/0167-01"),
       "Een werkgever is aansprakelijk voor schade die voortkomt uit risico's die kenmerkend zijn voor zijn "
       "onderneming, ook als de werknemer niet in haar belang handelde. Een dronken matroos die aan boord "
       "terugkeerde, liet een droogdok vollopen.", hof="2d Cir."),
    _z("US", "916 F.2d 1174", "Indiana Harbor Belt Railroad Co. v. American Cyanamid Co.", "US-CA", "1990-10-18",
       _cap("f2d/916/1174-01"),
       "Risicoaansprakelijkheid voor een abnormaal gevaarlijke activiteit is alleen op haar plaats als "
       "zorgvuldigheid het gevaar niet genoeg kan wegnemen. Voor het verzenden van een giftige stof per spoor "
       "volstaat de gewone negligence (Posner).", hof="7th Cir."),
    # --- Verenigde Staten: restitution -----------------------------------------------
    _z("US", "77 N.Y.2d 362", "Banque Worms v. BankAmerica International", "US-ST-NY", "1991-02-12",
       _cap("ny-2d/77/0362-01"),
       "Wie bij vergissing betaalt, kan het geld in beginsel terugvorderen. New York maakt een uitzondering voor de "
       "schuldeiser die te goeder trouw betaling ontvangt van wat hem werkelijk verschuldigd was (discharge for "
       "value)."),
    _z("US", "26 Wash. 2d 282", "Olwell v. Nye & Nissen Co.", "US-ST-WA", "1946-10-25",
       _cap("wash-2d/26/0282-01"),
       "Wie andermans zaak bewust gebruikt, moet het voordeel afdragen, ook als de eigenaar zelf geen verlies leed. "
       "De besparing door het gebruik van een eierwasmachine kwam de eigenaar toe."),
    _z("US", "105 R.I. 61", "Bailey v. West", "US-ST-RI", "1969-01-22",
       _cap("ri/105/0061-01"),
       "Wie vrijwillig andermans zaak verzorgt terwijl hij weet dat de eigendom betwist is, heeft geen recht op "
       "vergoeding uit quasi-contract. De stalhouder van een geweigerd renpaard bleef met de kosten zitten.", ("249 A.2d 414",)),
    _z("US", "83 Ark. 601", "Cotnam v. Wisdom", "US-ST-AR", "1907-07-15",
       _cap("ark/83/0601-01"),
       "Een arts die een bewusteloze in nood behandelt, heeft recht op een redelijke vergoeding, ook als de "
       "behandeling niet slaagt. De verplichting ontstaat uit de wet (quasi-contract), niet uit een fictieve "
       "belofte."),
    _z("US", "6 N.H. 481", "Britton v. Turner", "US-ST-NHSUP", "1834",
       _cap("nh/6/0481-01"),
       "Ook wie zijn contract breekt, krijgt de waarde vergoed van wat hij al heeft gepresteerd, na aftrek van de "
       "schade van de wederpartij. De knecht die voor het einde van het jaar vertrok, kreeg zijn gewerkte maanden "
       "betaald."),
    # --- Verenigde Staten: property --------------------------------------------------
    _z("US", "3 Cai. 175", "Pierson v. Post", "US-ST-NYSUP", "1805",
       _cap("cai/3/0175-01"),
       "Een wild dier wordt pas eigendom van wie het in zijn macht heeft gebracht; achtervolgen is niet genoeg. De "
       "jager die de vos opjoeg, had geen recht tegenover degene die hem doodde en meenam."),
    _z("US", "51 Minn. 294", "Anderson v. Gouldberg", "US-ST-MN", "1892-11-17",
       _cap("minn/51/0294-01"),
       "Feitelijk bezit is genoeg om een zaak terug te vorderen van een derde die geen recht heeft, zelfs als de "
       "bezitter haar zelf onrechtmatig verkreeg. Anders zou er geen einde komen aan het wegnemen over en weer."),
    _z("US", "83 N.J. 478", "O'Keeffe v. Snyder", "US-ST-NJ", "1980-07-17",
       _cap("nj/83/0478-01"),
       "De termijn om een gestolen kunstwerk op te eisen begint pas als de eigenaar bij redelijke inspanning weet of "
       "kan weten waar het is (discovery rule). Is de termijn verstreken, dan heeft de bezitter de eigendom."),
    _z("US", "51 Cal. 3d 120", "Moore v. Regents of the University of California", "US-ST-CA", "1990-07-09",
       _cap("cal-3d/51/0120-01"),
       "Een patiënt heeft geen vordering uit conversion voor cellen die na een operatie in onderzoek zijn gebruikt, "
       "omdat hij er geen eigendom of bezit meer van had. De arts moest zijn commerciële belang wel vooraf melden."),
    _z("US", "22 Mich. 311", "Wetherbee v. Green", "US-ST-MI", "1871-04-05",
       _cap("mich/22/0311-01"),
       "Wie te goeder trouw uit andermans grondstof iets van veel grotere waarde maakt, wordt eigenaar en vergoedt "
       "de waarde van de grondstof. Hout van 25 dollar was verwerkt tot hoepels van bijna 700 dollar."),
    _z("US", "1 Ohio St. 511", "Teaff v. Hewitt", "US-ST-OH", "1853",
       _cap("ohio-st/1/0439-01"),
       "Een zaak wordt onderdeel van de grond (fixture) als zij eraan vastzit, past bij het gebruik van de grond en "
       "met de bedoeling van blijvende toevoeging is aangebracht. Machines in een wolfabriek bleven daarom roerend."),
    _z("US", "93 Mass. (11 Allen) 548", "McAvoy v. Medina", "US-ST-MA", "1866",
       _cap("mass/93/0548-01"),
       "Een zaak die de eigenaar bewust heeft neergelegd en vergeten, is niet verloren: de winkelier mag haar "
       "bewaren, niet de vinder. De portemonnee lag op een tafel in de zaak.", ("93 Mass. 548",)),
    _z("US", "209 Wis. 2d 605", "Jacque v. Steenberg Homes, Inc.", "US-ST-WI", "1997-05-16",
       _cap("wis-2d/209/0605-01"),
       "Het recht om anderen van zijn grond te weren is een kern van eigendom. Wie dat bewust schendt, kan een hoge "
       "punitive damages verschuldigd zijn, ook als er geen schade is.", ("563 N.W.2d 154",)),
    _z("US", "304 N.Y. 95", "Van Valkenburgh v. Lutz", "US-ST-NY", "1952-04-23",
       _cap("ny/304/0095-01"),
       "Verkrijging door bezit vereist dat de bezitter de grond werkelijk als eigenaar inneemt, naar de eisen van de "
       "wet: omheinen, bebouwen of bewerken. Een moestuin op een deel van het terrein en een garage die een klein "
       "stukje over de grens stond, waren niet genoeg."),
    _z("US", "181 Conn. 533", "Delfino v. Vealencis", "US-ST-CT", "1980-07-22",
       _cap("conn/181/0533-01"),
       "Verdeling van een gemeenschappelijk stuk grond gebeurt bij voorkeur in natura. Verkoop is alleen aan de orde "
       "als splitsing niet praktisch of niet billijk is en verkoop de belangen van alle deelgenoten beter dient."),
    _z("US", "104 Wis. 7", "Melms v. Pabst Brewing Co.", "US-ST-WI", "1899-09-26",
       _cap("wis/104/0007-01"),
       "Een vruchtgebruiker (life tenant) mag de zaak in beginsel niet wezenlijk veranderen, maar het is geen waste "
       "als de omgeving zo is veranderd dat het oude gebruik zinloos is. Een villa tussen fabrieken mocht daarom "
       "worden gesloopt."),
    _z("US", "7 Cal. 3d 473", "Willard v. First Church of Christ, Scientist", "US-ST-CA", "1972-07-11",
       _cap("cal-3d/7/0473-01"),
       "Een verkoper kan bij de overdracht een erfdienstbaarheid voor een derde voorbehouden; de oude regel die dat "
       "verbood, is verlaten. De bedoeling van partijen gaat voor."),
    _z("US", "126 N.H. 536", "Murphy v. Financial Development Corp.", "US-ST-NH", "1985-05-24",
       _cap("nh/126/0536-01"),
       "De hypotheekhouder die zelf executeert, moet niet alleen de wettelijke vormen volgen, maar zich ook te "
       "goeder trouw en met de nodige zorg inspannen voor een redelijke prijs."),
    _z("US", "68 N.Y.2d 48", "Gruen v. Gruen", "US-ST-NY", "1986-07-08",
       _cap("ny-2d/68/0048-01"),
       "Een schenking onder levenden vereist de wil om nu te schenken, levering en aanvaarding. De schenker kan de "
       "eigendom weggeven en het gebruik tot zijn dood houden; een brief volstond hier als levering van een "
       "schilderij."),
    _z("US", "191 Minn. 151", "Peet v. Roth Hotel Co.", "US-ST-MN", "1934-03-09",
       _cap("minn/191/0151-01"),
       "Wie een zaak in bewaring aanneemt, is aansprakelijk voor onzorgvuldigheid, ook als hij de bijzondere waarde "
       "niet kende. Het hotel was aansprakelijk voor een ring die bij de kassa was afgegeven en verdween."),
    # --- Verenigde Staten: verjaring, verrekening en procesrecht ---------------------
    _z("US", "414 U.S. 538", "American Pipe & Construction Co. v. Utah", "US-SCOTUS", "1974-01-16",
       _cap("us/414/0538-01"),
       "Een class action schorst de verjaring voor alle leden van de voorgestelde groep. Wordt de groep niet "
       "toegelaten, dan kunnen zij alsnog zelf optreden.", ("94 S. Ct. 756",)),
    _z("US", "325 U.S. 304", "Chase Securities Corp. v. Donaldson", "US-SCOTUS", "1945-05-21",
       _cap("us/325/0304-01"),
       "Verjaring neemt in de regel de mogelijkheid weg om te procederen, niet het recht zelf. De wetgever kan een "
       "verjaarde vordering daarom laten herleven zonder de grondwet te schenden.", ("65 S. Ct. 1137",)),
    _z("US", "573 U.S. 1", "CTS Corp. v. Waldburger", "US-SCOTUS", "2014-06-09",
       LII + "13-339",
       "Een statute of repose begint te lopen bij de laatste handeling van de gedaagde, ook als de schade nog niet "
       "bekend is, en sluit de vordering daarna af. Een gewone verjaringstermijn begint bij het ontstaan of "
       "ontdekken van de vordering en kan worden verlengd."),
    _z("US", "516 U.S. 16", "Citizens Bank of Maryland v. Strumpf", "US-SCOTUS", "1995-10-31",
       _cap("us/516/0016-01"),
       "Verrekening voorkomt dat A aan B betaalt terwijl B aan A schuldig is. De Bankruptcy Code schept dat recht "
       "niet, maar laat een bestaand recht in stand; een bank mag een tegoed tijdelijk blokkeren om het te "
       "beschermen.", ("116 S. Ct. 286",)),
    # --- Verenigde Staten: personen, familie en rechtspersonen -----------------------
    _z("US", "576 U.S. 644", "Obergefell v. Hodges", "US-SCOTUS", "2015-06-26",
       LII + "14-556",
       "Het recht om te trouwen is een grondrecht dat ook paren van hetzelfde geslacht toekomt. Staten moeten zulke "
       "huwelijken sluiten en die uit andere staten erkennen."),
    _z("US", "489 F.2d 1396", "Mas v. Perry", "US-CA", "1974-02-22",
       _cap("f2d/489/1396-01"),
       "Domicilie is de vaste woonplaats waarnaar iemand wil terugkeren. Het verandert pas door ergens anders te "
       "gaan wonen met de bedoeling daar te blijven; trouwen met een buitenlander verandert het niet.", hof="5th Cir."),
    _z("US", "5 Cal. 4th 84", "Johnson v. Calvert", "US-ST-CA", "1993-05-20",
       _cap("cal-4th/5/0084-01"),
       "Zijn de genetische moeder en de draagmoeder verschillende vrouwen, dan is naar Californisch recht de moeder "
       "degene die het kind wilde laten ontstaan om het zelf op te voeden."),
    _z("US", "530 U.S. 57", "Troxel v. Granville", "US-SCOTUS", "2000-06-05",
       _cap("us/530/0057-01"),
       "Ouders hebben een door de grondwet beschermd recht om over de zorg voor hun kinderen te beslissen. Een "
       "rechter mag grootouders niet zomaar een omgangsregeling geven tegen de wil van een geschikte ouder.", ("120 S. Ct. 2054",)),
    _z("US", "259 U.S. 344", "United Mine Workers of America v. Coronado Coal Co.", "US-SCOTUS", "1922-06-05",
       _cap("us/259/0344-01"),
       "Een vereniging zonder rechtspersoonlijkheid, hier een vakbond, kan onder eigen naam voor de federale rechter "
       "worden gedaagd.", ("42 S. Ct. 570",)),
    _z("US", "17 U.S. (4 Wheat.) 518", "Trustees of Dartmouth College v. Woodward", "US-SCOTUS", "1819",
       _cap("us/17/0518-01"),
       "Een instelling die met particulier geld voor een liefdadig doel is opgericht, is een private corporation. "
       "Haar oprichtingsakte is een contract dat de staat niet eenzijdig mag wijzigen.", ("17 U.S. 518",)),
]

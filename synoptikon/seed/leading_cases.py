"""Leading cases van Engeland & Wales en de Verenigde Staten, waar thema's en leerstukken naar verwijzen.

Per zaak alleen metadata en een samenvatting in eigen woorden: geen tekst of headnote van een uitgever. Citatie, jaar en
hof zijn in december 2026 nagegaan bij `bron_url`: de site van het hof waar die er is (supremecourt.uk), anders Cornell
LII, SCOCAL (Stanford), law.resource.org of het Wikipedia-artikel over de zaak. Wat daar niet te controleren was, staat
er niet in.

`bron_id` is de citatie waaronder de zaak bekendstaat: de neutrale citatie voor uitspraken vanaf 2001 (zo levert ook Find
Case Law ze), anders de law report. De nummers `[1932] UKHL 100` van vóór 2001 zijn later toegekend en staan bij
`parallel`. `datum` is de dag van de uitspraak, of alleen het jaar als de bron de dag niet noemt; dat jaar kan eerder zijn
dan dat van de law report. `hof` (US) staat in de citatie vóór het jaar als de naam van de reporter het hof niet verraadt: (2d Cir. 1947).
"""

WIKI = "https://en.wikipedia.org/wiki/"
UKSC = "https://supremecourt.uk/cases/uksc-"


def _z(stelsel: str, bron_id: str, titel: str, gerecht: str, datum: str, bron_url: str, samenvatting: str,
       parallel: tuple[str, ...] = (), hof: str | None = None) -> dict:
    return dict(stelsel=stelsel, bron_id=bron_id, titel=titel, gerecht=gerecht, datum=datum, bron_url=bron_url,
                samenvatting=samenvatting, parallel=list(parallel), hof=hof)


LEADING_CASES = [
    # --- Engeland & Wales: contract ------------------------------------------------
    _z("EN", "(1854) 9 Exch 341", "Hadley v Baxendale", "EN-EXCH", "1854-02-23", WIKI + "Hadley_v_Baxendale",
       "Schade door wanprestatie wordt vergoed als zij naar de gewone gang van zaken uit de tekortkoming voortvloeit, of als "
       "beide partijen haar bij het sluiten van het contract als waarschijnlijk gevolg konden voorzien. Bijzondere "
       "omstandigheden tellen alleen mee als ze aan de wederpartij bekend waren; de molenaar kreeg zijn gederfde winst "
       "door een te laat bezorgde krukas daarom niet vergoed.", ("[1854] EWHC J70", "156 ER 145")),
    _z("EN", "[1893] 1 QB 256", "Carlill v Carbolic Smoke Ball Co", "EN-EWCA", "1892-12-07", WIKI + "Carlill_v_Carbolic_Smoke_Ball_Co",
       "Een advertentie die een beloning belooft aan wie een voorwaarde vervult, kan een aanbod aan het publiek zijn. Wie de "
       "gevraagde handeling verricht, aanvaardt daarmee; vooraf melden hoeft niet, en de handeling zelf is de "
       "consideration. Dat de adverteerder geld had gestort, liet zien dat de belofte serieus was.", ("[1892] EWCA Civ 1",)),
    # --- Engeland & Wales: tort ----------------------------------------------------
    _z("EN", "[1932] AC 562", "Donoghue v Stevenson", "EN-UKHL", "1932-05-26", WIKI + "Donoghue_v_Stevenson",
       "Een fabrikant heeft tegenover de uiteindelijke gebruiker een zorgplicht, ook zonder contract, als zijn product die "
       "gebruiker bereikt zonder dat tussentijdse controle te verwachten is. Lord Atkin herleidde dat tot het "
       "neighbour principle: je moet redelijke zorg betrachten voor wie je handelen voorzienbaar kan raken. "
       "Formeel een Schotse zaak, maar het uitgangspunt van de Engelse tort of negligence.", ("[1932] UKHL 100",)),
    _z("EN", "[1990] 2 AC 605", "Caparo Industries plc v Dickman", "EN-UKHL", "1990-02-08", WIKI + "Caparo_Industries_plc_v_Dickman",
       "Voor een zorgplicht in een nieuw geval zijn voorzienbaarheid van de schade en een nauwe verhouding (proximity) nodig, "
       "en moet de plicht fair, just and reasonable zijn. De accountant die een jaarrekening controleert, staat niet in "
       "voor de verliezen van beleggers die op grond daarvan aandelen kopen.", ("[1990] UKHL 2",)),
    _z("EN", "[2018] UKSC 4", "Robinson v Chief Constable of West Yorkshire Police", "EN-UKSC", "2018-02-08", UKSC + "2016-0082",
       "Caparo is geen test die in elke zaak opnieuw moet worden doorlopen: de rechter volgt gevestigde categorieën en "
       "ontwikkelt het recht stapsgewijs naar analogie. De politie heeft de gewone zorgplicht om niet zelf letsel toe te "
       "brengen, hier aan een voorbijgangster bij een aanhouding op straat."),
    # --- Verenigde Staten: contract ------------------------------------------------
    _z("US", "84 N.H. 114", "Hawkins v. McGee", "US-ST-NH", "1929", WIKI + "Hawkins_v._McGee",
       "Een arts die een volledig herstelde hand belooft, is aan die belofte gebonden. De schade is het verschil tussen de "
       "beloofde hand en de hand na de operatie (expectation), en niet een vergoeding voor de pijn van de ingreep.",
       ("146 A. 641",)),
    _z("US", "196 Va. 493", "Lucy v. Zehmer", "US-ST-VA", "1954-11-22", WIKI + "Lucy_v._Zehmer",
       "Of iemand zich wilde binden, blijkt uit wat hij naar buiten toe zegt en doet. De verkoper die zijn boerderij op de "
       "achterkant van een restaurantbon verkocht, kon niet volhouden dat het een grap was, omdat de koper dat niet wist "
       "en niet hoefde te begrijpen.", ("84 S.E.2d 516",)),
    # --- Verenigde Staten: torts ---------------------------------------------------
    _z("US", "248 N.Y. 339", "Palsgraf v. Long Island Railroad Co.", "US-ST-NY", "1928-05-29", WIKI + "Palsgraf_v._Long_Island_Railroad_Co.",
       "Negligence vereist dat een plicht tegenover de eiser zelf is geschonden: alleen wie binnen het voorzienbare "
       "gevarenbereik staat, kan zich op de onzorgvuldigheid beroepen (Cardozo). Volgens de dissent van Andrews geldt "
       "de plicht tegenover iedereen en begrenst pas proximate cause de aansprakelijkheid.", ("162 N.E. 99",)),
    _z("US", "217 N.Y. 382", "MacPherson v. Buick Motor Co.", "US-ST-NY", "1916-03-14", WIKI + "MacPherson_v._Buick_Motor_Co.",
       "De fabrikant van een zaak die bij een gebrek gevaarlijk is, moet zorgvuldig zijn tegenover iedereen die haar naar "
       "verwachting gebruikt, ook zonder contract. Daarmee verviel in New York het vereiste van privity voor "
       "aansprakelijkheid wegens onzorgvuldig gemaakte producten.", ("111 N.E. 1050",)),
]

"""Welke leden van de correspondentietabel zijn nagekeken: per thema de verwijzingen waarvan is bevestigd dat ze
hetzelfde probleem regelen. De rest van de tabel is door Claude geschreven en krijgt het label "niet geverifieerd".

Per verwijzing en niet per thema, zodat een artikel dat later aan een nagekeken thema wordt toegevoegd niet meelift.
`seed.markeer_nagekeken` past de lijst toe bij elke start; een nieuwe ronde is hier regels toevoegen."""

# Ronde van 24-12-2026: 30 thema's, alleen NL, DE en FR.
NAGEKEKEN: dict[str, list[tuple[str, str]]] = {
    "Handelingsbekwaamheid": [
        ("NL", "3:32"),
        ("NL", "1:234"),
        ("DE", "§§ 104–113"),
        ("FR", "art. 1145"),
        ("FR", "art. 1146"),
        ("FR", "art. 1147–1148"),
    ],
    "Vormvrijheid en vormvoorschriften": [
        ("NL", "3:37 lid 1"),
        ("NL", "3:39"),
        ("DE", "§ 125"),
        ("DE", "§ 311b"),
        ("FR", "art. 1172"),
    ],
    "Dwaling / Irrtum / erreur": [
        ("NL", "6:228"),
        ("DE", "§ 119"),
        ("DE", "§§ 121–122"),
        ("FR", "art. 1132–1136"),
    ],
    "Selbstkontrahieren en tegenstrijdig belang": [
        ("NL", "3:68"),
        ("DE", "§ 181"),
        ("FR", "art. 1161"),
    ],
    "Lange (absolute) verjaringstermijn": [
        ("NL", "3:306"),
        ("DE", "§ 199 Abs. 2"),
        ("FR", "art. 2232"),
    ],
    "Gestolen en verloren zaken": [
        ("NL", "3:86 lid 3"),
        ("DE", "§ 935"),
        ("FR", "art. 2276 al. 2"),
        ("FR", "art. 2277"),
    ],
    "Natrekking, vermenging en zaaksvorming (roerend)": [
        ("NL", "5:14–5:16"),
        ("DE", "§§ 946–950"),
        ("FR", "art. 565–577"),
    ],
    "Gevonden zaken": [
        ("NL", "5:5–5:12"),
        ("DE", "§§ 965–984"),
        ("FR", "art. 717"),
    ],
    "Gemeenschap en mede-eigendom": [
        ("NL", "3:166–3:200"),
        ("DE", "§§ 741–758"),
        ("DE", "§§ 1008–1011"),
        ("FR", "art. 815–815-18"),
        ("FR", "art. 1873-1"),
    ],
    "Vruchtgebruik": [
        ("NL", "3:201"),
        ("DE", "§ 1030"),
        ("FR", "art. 578"),
    ],
    "Overdracht tot zekerheid en fiducie": [
        ("NL", "3:84 lid 3"),
        ("DE", "§ 930"),
        ("FR", "art. 2011"),
        ("FR", "art. 2372-1"),
    ],
    "Schuldeisersverzuim": [
        ("NL", "6:58"),
        ("DE", "§ 293"),
        ("FR", "art. 1345"),
    ],
    "Vervangende schadevergoeding": [
        ("NL", "6:87"),
        ("DE", "§ 281"),
        ("DE", "§ 283"),
        ("FR", "art. 1231-1"),
    ],
    "Boetebeding": [
        ("NL", "6:91–6:94"),
        ("DE", "§§ 339–345"),
        ("FR", "art. 1231-5"),
    ],
    "Verrekening": [
        ("NL", "6:127"),
        ("DE", "§§ 387–389"),
        ("FR", "art. 1347–1347-1"),
    ],
    "Schuldoverneming": [
        ("NL", "6:155"),
        ("DE", "§§ 414–415"),
        ("FR", "art. 1327–1328-1"),
    ],
    "Subrogatie": [
        ("NL", "6:150"),
        ("DE", "§ 268"),
        ("DE", "§ 426 Abs. 2"),
        ("DE", "§ 774"),
        ("FR", "art. 1346–1346-5"),
    ],
    "Ongerechtvaardigde verrijking": [
        ("NL", "6:212"),
        ("DE", "§ 812 Abs. 1"),
        ("DE", "§ 818"),
        ("FR", "art. 1303–1303-4"),
    ],
    "Aanbod en aanvaarding": [
        ("NL", "6:217"),
        ("DE", "§ 145"),
        ("DE", "§ 147"),
        ("FR", "art. 1113–1114"),
        ("FR", "art. 1118"),
    ],
    "Herroepelijkheid van het aanbod": [
        ("NL", "6:219"),
        ("DE", "§ 145"),
        ("FR", "art. 1115–1116"),
    ],
    "Algemene voorwaarden": [
        ("NL", "6:231–6:247"),
        ("DE", "§§ 305–310"),
        ("FR", "art. 1171"),
        ("FR", "art. 1110"),
    ],
    "Conformiteit en gebreken bij koop": [
        ("NL", "7:17"),
        ("DE", "§ 434"),
        ("DE", "§ 437"),
        ("FR", "art. 1641"),
        ("FR", "art. L217-3 C. consom."),
    ],
    "Risico-overgang bij koop": [
        ("NL", "7:10"),
        ("NL", "7:11"),
        ("DE", "§ 446"),
        ("DE", "§ 447"),
        ("FR", "art. 1196 al. 3"),
    ],
    "Arbeidsovereenkomst": [
        ("NL", "7:610"),
        ("DE", "§ 611a"),
        ("FR", "art. L1221-1 C. trav."),
    ],
    "Bruikleen": [
        ("NL", "7A:1777"),
        ("DE", "§ 598"),
        ("FR", "art. 1875"),
    ],
    "Aansprakelijkheid voor kinderen": [
        ("NL", "6:169"),
        ("DE", "§ 832"),
        ("FR", "art. 1242 al. 4"),
    ],
    "Meerderjarigheid": [
        ("NL", "1:233"),
        ("DE", "§ 2"),
        ("FR", "art. 388"),
        ("FR", "art. 414"),
    ],
    "Woonplaats": [
        ("NL", "1:10"),
        ("DE", "§ 7"),
        ("FR", "art. 102"),
    ],
    "Moederschap": [
        ("NL", "1:198"),
        ("DE", "§ 1591"),
        ("FR", "art. 311-25"),
    ],
    "Aanvaarding en verwerping": [
        ("NL", "4:190"),
        ("DE", "§§ 1942–1944"),
        ("FR", "art. 768"),
    ],
}

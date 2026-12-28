# Synoptikon

Persoonlijke webapp voor **functionele rechtsvergelijking**: een rechtsvraag (het
*tertium comparationis*) met de stelsels NL, DE, FR en EU in kolommen naast
elkaar — originele wettekst, optionele vertaling en eigen analyse, duidelijk van
elkaar onderscheiden. Daarnaast een begrippenkaart met getypeerde relaties
(equivalent / deels overlappend / faux ami / geen equivalent), een
stelselweergave die laat zien *waar* een figuur in de systematiek zit, een
correspondentietabel op artikelniveau (bij art. 3:84 BW: § 929 BGB, art. 1196
C. civ., elk met hun plaats in hun eigen wetboek), full-text zoeken in alle talen, snel invoeren op de telefoon, en export naar
Markdown, PDF en JSON.

```
docker compose up -d --build          # app op 127.0.0.1:8765
docker compose exec app synoptikon seed    # twee uitgewerkte voorbeeldvragen
```

## Inhoud

- [Snel beginnen](#snel-beginnen)
- [Keuzes en motivering](#keuzes-en-motivering)
- [Datamodel](#datamodel)
- [Weergaven](#weergaven)
- [Importers](#importers)
- [Export](#export)
- [Back-up](#back-up)
- [Nginx](#nginx)
- [Autodeploy](#autodeploy)
- [Ontwikkelen](#ontwikkelen)

## Stelsels zonder bron

`/dekking?hulp=<soort>` toont de stelsels zonder bron per soort van wat eraan te doen is; de indeling staat in
`services/bronhulp.py`. De beheerder kan daar per stelsel een webadres aandragen (tabel `bron_tip`). De server haalt
dat adres niet op. `synoptikon brontips` somt de aangedragen bronnen op voor wie een importer bouwt.

## Openbaar: demo en juridische pagina's

Zonder account bereikbaar (`main._OPEN_PADEN`, `routes/openbaar.py`):

- `/demo` logt in als het profiel `demo` (aangemaakt bij het eerste gebruik): rol lezer, Claude-grens $0, geen
  wachtwoord. De middleware laat de demo alleen lezen (`auth.DEMO_POST`: uitloggen en taal) en sluit
  `auth.DEMO_DICHT` af (gedeeld, geschiedenis, beheer, profiel), zodat bezoekers geen namen van anderen zien en
  elkaar niets kunnen nalaten. `SYNOPTIKON_DEMO=0` zet de demo uit.
- `/impressum`, `/datenschutz`, `/licenties`: teksten per taal in `templates/juridisch/<pagina>.<taal>.html`
  (de geldt; nl en en zijn vertalingen, andere talen krijgen en). Links in de voet van elke pagina.

## Snel beginnen

```bash
cp .env.example .env
openssl rand -hex 32                                  # → SYNOPTIKON_SECRET_KEY
docker compose run --rm app synoptikon hash-password  # → SYNOPTIKON_PASSWORD_HASH
# beide waarden in .env zetten, dan:
sudo chown -R 10001:10001 data      # de container draait als uid 10001
docker compose up -d --build
docker compose exec app synoptikon seed
docker compose exec app synoptikon profiel 1 --gebruikersnaam <naam> --naam <Naam>
```

Inloggen gaat met gebruikersnaam en wachtwoord. Profiel 1 (de beheerder)
logt in met `SYNOPTIKON_PASSWORD_HASH` zolang het geen eigen wachtwoord heeft.

De app luistert alleen op `127.0.0.1:8765`. Data (SQLite-database en opgeslagen
wetteksten) staat in `./data`, gemount als `/data` in de container.

Zonder Docker:

```bash
pip install -e ".[pdf,dev]"
export SYNOPTIKON_AUTH_MODE=none SYNOPTIKON_DATA_DIR=./data
synoptikon init && synoptikon seed
synoptikon serve --reload          # http://127.0.0.1:8000
```

## Keuzes en motivering

**SQLite met FTS5, geen Postgres.** Eén gebruiker, enkele duizenden rijen,
een server die al Nextcloud, Vaultwarden en meer draagt. SQLite kost geen
extra proces of geheugen, de back-up is één bestand, en FTS5 met de
`unicode61`-tokenizer (`remove_diacritics 2`) zoekt accent-ongevoelig over
Nederlands, Duits, Frans en Engels tegelijk — `delivrance` vindt *délivrance*,
`Ubergabe` vindt *Übergabe*. De FTS-tabellen zijn `content=`-tabellen met
triggers, dus de teksten staan niet dubbel opgeslagen. WAL-modus voor
gelijktijdig lezen/schrijven. Postgres zou alleen winnen bij meerdere
gebruikers of >100 MB tekst; dan is de overstap via SQLAlchemy klein.

**FastAPI + Jinja2, server-side gerenderd, vanilla JS.** Geen build-stap, geen
node_modules, geen framework-updates. De drie stukken JavaScript (thema,
kolommen slepen/verbergen, de graaf) zijn samen ~300 regels zonder
afhankelijkheden. De begrippenkaart is een eigen kleine krachtgestuurde layout
in SVG in plaats van d3 — genoeg voor tientallen tot honderden begrippen.

**Eén tabel `bron` voor wet, rechtspraak en literatuur.** De verschillen
(ECLI versus LEGIARTI versus ISBN) zitten in `vindplaats_type` + `vindplaats`.
Drie tabellen zouden elke weergave en de zoekfunctie verdrievoudigen.

**Bronnen hangen aan het Antwoord (Vraag × Stelsel), niet aan de Vraag.** Zo
vervult dezelfde bron (§ 242 BGB, art. 6:162 BW) bij elke vraag een andere
*rol* en krijgt hij een eigen annotatie per context. Dat is het functionele
uitgangspunt in het datamodel zelf.

**Authenticatie: scrypt-hash + ondertekende sessiecookie.** `hashlib.scrypt`
uit de standaardbibliotheek, `itsdangerous` voor de cookie, oplopende
wachttijd na vijf mislukte pogingen. `SYNOPTIKON_AUTH_MODE=none` schakelt het
uit als je de app achter nginx basic auth zet. Strikte CSP (`script-src
'self'`), geen inline scripts, geen externe assets.

**Lettertypen self-hosted.** Libre Caslon Condensed (koppen en wetteksten),
Source Serif 4 (dezelfde plekken in Grieks en Cyrillisch) en Source Sans 3
(interface), alle SIL OFL, als variabele WOFF2 in `synoptikon/static/fonts`.
`scripts/fetch_fonts.sh` ververst de Source-letters; Caslon staat er vast in.

**Kleur en maat.** De variabelen bovenaan `static/css/app.css`: wit, zwart en
één rood (donker: #111, wit en lichtrood). Rood is wat gekozen is of aandacht
vraagt. De onderwerpkleuren (`.ow-*`) horen bij de doorsnede op de hoofdpagina.

**Pictogram.** Twee wetboeken als stapel, met één rode laag die ze verbindt:
`static/favicon.svg`, op een raster van 16 × 16, met een donkere variant.
`favicon.ico` (16/32), `apple-touch-icon.png` (180) en de manifest-iconen
(192/512) zijn daaruit gerenderd, in de lichte variant. Pas je de SVG aan,
verhoog dan `?v=` in `templates/_iconen.html`. `/favicon.ico` en `/apple-touch-icon.png`
zijn ook zonder login bereikbaar, zodat een startpagina, dashboard of
telefoonbeginscherm het pictogram kan ophalen. `static/deelbeeld.png`
(1200 × 630) is het beeld bij een gedeelde link.

**Synopsisblad.** `/vragen/<slug>/synopsisblad` (en `.pdf`) zet hooguit drie
stelsels op één liggend A4: `?stelsels=NL,DE,FR&vertaling=nl`. Lange artikelen
worden op een zinsgrens ingekort, zichtbaar met […] (`services/synopsisblad.py`).

**PDF via WeasyPrint.** Dezelfde HTML als de printweergave; de Pango-
bibliotheken zitten in het Docker-image. Ontbreekt WeasyPrint, dan geeft de
PDF-route een 501 en blijft de rest werken (Markdown en de printweergave met
`Ctrl+P` zijn er altijd).

## Datamodel

| Tabel | Rol |
|---|---|
| `stelsel` | NL, DE, FR, EU actief; IT en EN (common law) aanwezig maar uit. Toevoegen via /stelsels. |
| `vraag` | Het tertium: titel, omschrijving (markdown), rechtsgebied, tags. |
| `antwoord` | Per Vraag × Stelsel: `kern` (één zin) en `analyse` (markdown). |
| `bron` | Wet / rechtspraak / literatuur / soft law: originele tekst, taal, vindplaats, URL, geldigheidsperiode, plaats in de systematiek, optioneel koppeling aan een geïmporteerd wetsartikel. |
| `vertaling` | Per bron per taal; herkomst `eigen` / `officieel` / `literatuur`. |
| `antwoord_bron` | Koppeling met volgorde, rol (hoofdregel, uitzondering, rechtspraak, …) en annotatie. |
| `begrip` | Per stelsel: term, taal, definitie, vindplaats. |
| `begrip_relatie` | `equivalent` · `deels` · `faux_ami` · `geen`, met toelichting. |
| `vraag_begrip` | Welke begrippen bij een vraag horen. |
| `notitie` | Losse notitie bij een vraag, al dan niet voor één stelsel (snel invoeren). |
| `systematiek` | Boom per stelsel: het volledige BW (alle boeken en niveaus, gegenereerd uit de officiële BWB-XML), BGB (Buch › Abschnitt › Titel › Untertitel) en de Code civil (Livre › Titre › Sous-titre › Chapitre › Section › Sous-section) met artikelbereiken. |
| `correspondentie`, `correspondentie_artikel` | Thema (functionele vraag) met per stelsel de artikelen die haar beantwoorden: (stelsel, wet, nummer[–tot]), rol en opmerking. Zonder nummer = geen wettelijke regeling. |
| `concordantie` | Oude → nieuwe nummering met datum en grond (art. 1382 → 1240 C. civ.; art. 2014 → 3:86 BW). |
| `wettekst`, `wettekst_artikel` | Lokale kopie van geïmporteerde wetten met versie, datum, herkomst, ruw bestand en citeerafkorting (`wet`: `OR`, `C. consom.`; leeg = hoofdcodificatie). |
| `eu_handeling`, `eu_repertorium` | Catalogus van het geldende afgeleide Unierecht (verordeningen, richtlijnen, kaderbesluiten; ook gedelegeerd en uitvoering) uit Cellar, met omzettingstermijn en rubrieken van het repertorium. |
| `eu_nim` | Nationale uitvoeringsmaatregelen zoals de lidstaten ze meldden (NL, BE, FR, IT, ES, DE en het VK vóór de Brexit). |
| `opzoeking`, `onderzoek`, `llm_gebruik` | Logboek van Opzoeken, onderzoek door Claude bij een vraag, en elke API-aanroep (voor het maandbudget). |
| `omzetting` | Eigen koppeling op artikelniveau: welk nationaal artikel (of welke wet) welk artikel van een handeling omzet, uitvoert, ernaar verwijst of haar autonoom navolgt; met vlag `geverifieerd`. |

Uitgebreider gemotiveerd in de docstring van `synoptikon/models.py`.

## Weergaven

1. **Synopse** (`/vragen/<slug>`): kolommen per stelsel. Aan/uit en slepen via
   de kolomkoppen; voorkeur per vraag in `localStorage`. Vertaling kiezen
   (`?vertaling=nl`). Per kolom: kern, bronnen (origineel · vertaling ·
   annotatie), analyse, notities. Onderaan begrippen, concordantie en notities.
2. **Begrippenkaart** (`/begrippen`, `?vraag=<slug>` filtert): graaf; faux amis
   rood en dik, "geen equivalent" gestippeld, stelsels als losse kolommen.
   Klik op een knoop voor definitie en relaties; knopen zijn versleepbaar.
3. **Stelselweergave** (`/stelsels/<code>?vraag=<slug>`): systematiekboom met
   de bronnen van een vraag gemarkeerd. Wissel tussen de tabs en je ziet
   § 812 BGB in het Schuldrecht staan waar NL alles in Boek 3 houdt.
4. **Opzoeken** (`/opzoeken?q=`, ook het veld in de kop; `/zoeken` stuurt hierheen): de
   enige zoekingang. Typ wat je hoort: een artikel (`§ 823 BGB`, `Art. 2 GG`,
   `6:162 BW`, `Art. 6 DSGVO`) geeft meteen de tekst met de plaats in de wet;
   een wet (`Grundgesetz`, `StGB`, `AVG`, `Rome I`) de wet zelf, in elk stelsel
   en onder elke naam; een uitspraak de eigen bronnen; daarna EU-handelingen,
   full-text in alle wetteksten (register eerst, te filteren per stelsel) en de
   eigen inhoud. Wat er niet precies bij zit, zoekt Claude op ("Claude laten
   opzoeken"): waar het staat, wat er staat (wettekst altijd uit de lokale
   import, rechtspraak van het web, gemarkeerd) en een korte toelichting. Wat
   je opzoekt komt in "Vandaag opgezocht" (tabel `opzoeking`), het logboek van
   een college; elk item gaat met één tik als kaart naar een leerlijst.
   Een ECLI of CELEX-nummer (ook in een geplakte EUR-Lex-link) gaat eerst naar de
   bron zelf (`services/herkennen.py`: de Cellar voor `ECLI:EU`/sector 6,
   rechtspraak.nl voor `ECLI:NL`); Claude alleen als die niets geeft. Met
   "Kloppend maken" corrigeer je een opzoeking zelf; ze telt dan als `eigen`.
   Een arrest op zijn roepnaam (Kelderluik, Haviltex, Costa/ENEL; `services/roepnamen.py`, elke ECLI nagekeken bij
   de bron) gaat net zo. Een afkorting die geen bekende wet is ("art. 3:40 Xyz"), geeft een melding en geen artikel
   uit een andere wet; een citaat met wetboek zoekt ook buiten mijn stelsels. Bij elk artikel en elke uitspraak kopieert
   "Citeer" de citatie (`services/citeren.py`); bij elke wettekst staat de peildatum ("tekst geldend sinds …").
5. **Artikelen** (`/artikelen`, `/artikelen/NL/3:84`): typ een artikelnummer
   (`3:84`, `§ 929`, `art. 1196 C. civ.`, `1112-1`) en zie de plaats in de
   systematiek, de tekst (uit een bron of een geïmporteerde wet) en per thema
   de corresponderende artikelen in de andere stelsels, elk met hun eigen pad.
   Staat een artikel in geen thema, of wil je meer, dan zoekt Claude op verzoek
   de equivalenten in de stelsels die je aanvinkt (`services/equivalenten.py`,
   tabel `equivalent`): alleen in de ingelezen wetteksten, en wat daar niet
   staat komt apart. Alleen de beheerder ziet dit; "Klopt" zet het in een thema.
   `/artikelen` is de volledige correspondentietabel per rechtsgebied;
   `/artikelen/thema/<id>` de synopse van één thema op artikelniveau. Ook
   `/zoeken?q=3:84` en de ⇄-links bij bronnen in de synopse leiden hierheen.
   In de stelselweergave toont ⇄ per knoop hoeveel thema's erin vallen;
   `/stelsels/NL/knoop/<id>` laat zien waar de tegenhangers in de andere
   wetboeken staan (BW 3.4.2 valt in DE uiteen over Sachen- én Schuldrecht).
6. **Unierecht** (`/eu`): de 17.600 geldende verordeningen en richtlijnen,
   doorzoekbaar op roepnaam (AVG, DSA), nummer (2019/771), CELEX of tekst,
   gefilterd op soort en variant en te doorbladeren via het repertorium.
   `/eu/<celex>` toont de werking in de nationale rechtsorde (art. 288–291
   VWEU met de leidende arresten: Variola, Von Colson, Marleasing, Faccini
   Dori, Francovich …), omzettingstermijn en harmonisatieniveau, en per
   stelsel de status (EN: Brexit en assimilated law; CH: autonome
   navolging), de artikelen waarin de handeling is omgezet (met hun plaats
   in de systematiek) en de gemelde maatregelen. `/eu/omzetting` is de matrix
   handeling × stelsel. Omgekeerd toont elke artikelpagina onder "Europese
   herkomst" welke richtlijn het artikel omzet.
7. **Snel invoeren** (`/invoer`): drie tabbladen (bron, notitie, begrip),
   gekoppeld aan een vraag; één scherm op de telefoon.
8. **Wetten** (`/stelsels` → een wet → `/stelsels/<code>/wet/<id>`): per stelsel de
   wetten uit het register en de belangrijkste andere (`wetboek.BELANGRIJK`: GG,
   StGB, ZPO, VwVfG … en VEU, VWEU, Handvest, AVG, Rome I …), plus alle andere
   via "Alle n wetten". Elke wet, ook het BGB en elke EU-handeling, leest zoals
   op Légifrance: inhoudsopgave uit de opschriften van de wettekst zelf (waar de
   bron die niet meegeeft, zoals de Codice civile, uit de systematiek), dan per
   afdeling de volledige tekst, met vorige/volgende afdeling. Het veld bovenaan
   neemt een artikelnummer of woorden (zoekt in deze wet). Bij elk artikel
   ☆ Bewaren.
9. **Bewaren voor Wunderkammer**: ☆ bij elk artikel (leesweergave, systematiek,
   artikelpagina, opzoeken) en elke uitspraak maakt met één tik een kaart in het
   vak waar het bij hoort (BGB § 1-240 → ZR Ia, § 854-1296 → Sachenrecht, EU → W,
   AktG/GmbHG/HGB → UG; `services/vakken.py`), anders het vak waarin je het laatst
   bewaarde (`profiel.laatste_vak`). Een vak is een leerlijst met een `vak`; het
   vak wisselen is een correctie onder de melding "bewaard" (`POST /leren/vak`).
   Een artikel van meer dan 400 tekens met leden wordt één kaart per lid
   (`Kaart.lid`); bij een arrestkaart is de rechtsregel het antwoord en staan
   feiten en kerntekst eronder. Opzoeken toont voor- en achterkant vóór het bewaren.
   **Markeren** (`services/markeringen.py`, `static/js/markeren.js`): selecteer tekst in een
   artikel of uitspraak, kies kern / voorwaarde / let op (met vak en notitie). Een markering
   bewaart de quote met omgeving, niet een index (tabel `markering`), dus ze overleeft een
   nieuwe versie van de wet. Kern en voorwaarden staan vet op de artikelkaart; de gemarkeerde
   kern van een uitspraak wordt de rechtsregel van de arrestkaart (per vak).
   ⋯ ernaast kiest kaartsoort en lijst. Lijsten met "naar Wunderkammer" komen
   via `/api/wk/kaarten` in Wunderkammer.
   **Kaarten uit notities**: `scripts/notities.sh` kopieert `~/vault/Humboldt`
   naar `data/notities` (de container kan niet bij de rclone-mount) en draait
   `synoptikon notities`. Elke nieuwe of gewijzigde notitie in een map met een
   vak (`SYNOPTIKON_NOTITIES_VAKKEN`, of `vak:` in de frontmatter;
   `synoptikon: nee` slaat een notitie over) gaat naar Claude, dat elke norm met
   `artikel_lezen` controleert en kaarten voorstelt (artikel, kern, arrest,
   vrij). Ze komen als voorstel in de lijst "Notities · <vak>"; op de
   lijstpagina neem je ze over of wijs je ze af. Alleen overgenomen kaarten gaan
   naar Wunderkammer; afgewezen kaarten worden niet opnieuw voorgesteld. Cron:
   `30 2 * * * ~/synoptikon/scripts/notities.sh >> ~/synoptikon/data/notities.log 2>&1`
   (hoogstens 10 notities per nacht; `--droog` toont wat aan de beurt is).
   Vakken, niet modules (sinds 02-11-2026): `Zivilrecht 1A=ZR Ia; Europäisches
   Gesellschaftsrecht=EuGesR; Kapitalmarktrecht=KapMR; Deutsches und
   europäisches Kartellrecht 1=KartR; Grundlagen und Grundfragen der
   Digitalisierung=Digi` (Modul W = KapMR + KartR, GÖ = EuGesR, UG = Digi).
   Krijgt een map een ander vak, dan verhuizen de bestaande voorstellen en
   kaarten bij de volgende ronde mee (`notities.herindeel`), zonder nieuwe
   Claude-ronde als alleen `vak:` veranderde.
   **Delen onder studenten** (`/gedeeld`, `services/delen.py`): per leerlijst
   kies je *alleen ik*, *iedereen met de link* of *alle studenten*. Anderen zien
   de echte kaarten (geen voorstellen), liken (♥), reageren (markdown) en nemen
   de lijst over: een eigen kopie, die via de koppeling in Wunderkammer komt.
   Medestudenten maken zelf een account met `SYNOPTIKON_AANMELDCODE` op
   `/aanmelden` (rol lezer); hun profielen komen na plek 1–5.
10. **Onderzoek door Claude** (bij een vraag, of meteen bij "Nieuwe vraag"): kies de
   stelsels; Claude leest de wetteksten via de lokale import (tools
   `artikel_lezen`, `wetteksten_doorzoeken`, `wet_zoeken`,
   `eigen_bronnen_doorzoeken`), zoekt rechtspraak op het web en levert per stelsel
   kern, analyse en bronnen, plus een functionele vergelijking. Lege kernen en
   analyses worden ingevuld en gemarkeerd ("niet geverifieerd"), wetsartikelen
   worden bronnen met de lokale tekst; wat je zelf schreef blijft staan. Draait op
   de achtergrond; de pagina toont de voortgang (tabel `onderzoek`).

11. **Klausur** (`/klausur`, `services/klausur.py`): een casus oplossen in Gutachtenstil. Sachverhalt plakken of door
   Claude laten schrijven (onderwerp, niveau: AG-Fall, Klausur 2 of 5 uur); drie voorbeeldcasussen staan er vanzelf
   (`seed/casussen.py`). Het werkblad heeft Sachverhalt, Lösungsskizze, Gutachten en Gesetz (tabs op de telefoon), bewaart
   elke twintig seconden en houdt een kopie op het apparaat; in de Klausurmodus loopt de klok en is alleen de wettekst
   erbij. Na het inleveren: zelf nakijken zonder Claude (volgorde van de Anspruchsgrundlagen, bestaan van elke genoemde
   norm, ruwe stijltelling) en de beoordeling door Claude per Prüfungspunkt volgens een JSON-schema, met elke norm als
   link naar de lokale tekst. Lösungsskizze en Musterlösung staan apart (`/klausur/<id>/muster`) en zijn niet geverifieerd
   tot je ze goedkeurt. Een gemist probleem wordt met één tik een kaartvoorstel in de leerlijst van het vak;
   `/klausur/problemen` toont wat over meerdere casussen heen misgaat. `services/citaties.py` vindt de verwijzingen in
   lopende tekst ("§§ 280 I, III, 281 BGB").

### Verborgen stelsels

`SYNOPTIKON_VERBORGEN_STELSELS` (standaard `TR,GR,MH,TO`; leeg = geen) zijn stelsels die alleen de beheerder ziet,
zolang de voorwaarden van hun bron niet zijn nagekeken. `verborgen.py` filtert elke ORM-query; SQL als tekst en
caches over profielen heen moeten er zelf op letten.

### Claude

`SYNOPTIKON_ANTHROPIC_API_KEY` aan = opzoeken en onderzoek aan
(`services/claude.py`). Model `SYNOPTIKON_CLAUDE_MODEL` (standaard
`claude-opus-5-5`), harde grens `SYNOPTIKON_LLM_BUDGET_USD` per kalendermaand
(standaard 20; elke aanroep staat in `llm_gebruik`) en `SYNOPTIKON_LLM_PROFIEL_USD`
per profiel zonder eigen grens (standaard 1; niet voor de beheerder). Opzoeken draait op effort
`low` met hoogstens 3 webzoekacties (enkele centen), onderzoek op `high` met
hoogstens 12 (meestal enkele dollars). Weigeringen gaan via server-side
`fallbacks: "default"`.

### Gelijkenissen meten

`synoptikon gelijkenis-meten` is een proef: hoe goed vindt een zoeker zelf de
tegenhangers van een artikel, met de correspondentietabel als toets? Aan de app
verandert niets en de database gaat alleen-lezen open. Nodig: `pip install -e
".[gelijkenis]"` (voor `--zoeker letterreeksen` is numpy genoeg; `bge-m3` haalt
bij het eerste gebruik zijn model op).

```
synoptikon gelijkenis-meten --zoeker letterreeksen --van NL --naar DE --map vectoren
```

Een derde van de thema's (op hash van de titel) is om op in te stellen, over de
rest wordt gerapporteerd. `--themas BESTAND` geeft daarnaast een score over
alleen die thema's in het rapportdeel. `--blind 50 --uit MAP` schrijft een toets om zelf in te
vullen, met het antwoordblad apart. `--beoordeel MODEL --max-usd X --uit MAP`
legt de top 30 van het rapportdeel aan Claude voor via de Batch API; dat kost
geld, wordt in `llm_gebruik` geboekt en gaat niet door als de schatting boven X
of boven het resterende maandbudget ligt. De stand staat in `beoordeling.json` in
MAP: een lopende batch wordt eerst opgehaald, en daarna verstuurt dezelfde
opdracht alleen wat nog geen antwoord heeft.

## Profielen en talen

**Profielen.** Plek 1–5 vult de beheerder in (`/beheer/profielen`);
wie zich met de uitnodigingscode aanmeldt, krijgt een profiel daarna, zonder
limiet. De beheerder ziet en beheert ze allemaal. Rollen: beheerder (alles), redacteur (lezen en invoeren), lezer
(alleen lezen; de server weigert elke POST behalve profiel, taal en
uitloggen). Een profiel gaat pas aan met een wachtwoord; een nieuw wachtwoord
of uitzetten hoogt de sessieversie op, waardoor dat profiel overal wordt
uitgelogd. Iedereen beheert zijn eigen naam, taal en wachtwoord op `/profiel`. Een
wachtwoord vergeten kan alleen de beheerder herstellen (nieuw wachtwoord op
`/beheer/profielen` of met `synoptikon profiel`). Verwijderen (de beheerder bij
elk profiel behalve het eigen, ieder ander op `/profiel` met zijn wachtwoord)
wist het profiel en alles wat het bijhoudt; een van plek 1–5 komt leeg terug.
Vanaf de server: `synoptikon profiel` (overzicht) en `synoptikon profiel 2
--gebruikersnaam … --rol redacteur --wachtwoord --aan`.

**Talen.** NL, FR, DE, IT, EN en ES. De taal komt uit het profiel, anders
uit een cookie, anders uit de browser (`Accept-Language`); wisselen kan
via het menu ⋯ en op de inlogpagina. Twee lagen (`synoptikon/i18n.py`):

* *Interface*: `_('…')` in templates en code, catalogi in
  `synoptikon/i18n/<taal>.json` met de Nederlandse tekst als sleutel.
  `python -m synoptikon.i18n_teksten fr` toont wat ontbreekt;
  `tests/test_i18n.py` eist dat alles vertaald is.
* *Eigen inhoud* (vragen, analyses, definities, relaties, thema's,
  opmerkingen): ingevoerd in het Nederlands, of in de `inhoudstaal` van de
  redacteur (op `/profiel`; vastgelegd in `inhoud_taal`), vertaald via
  `vt()` uit het vertaalgeheugen (tabel `inhoud_vertaling`, sleutel = hash
  van de brontekst). Een tekst wordt vertaald in elke taal behalve die
  waarin hij geschreven is, dus een Duitse tekst ook in het Nederlands.
  Verandert de bron, dan valt de weergave terug op de bron. De
  standaardvertalingen (machine, niet geverifieerd) staan in
  `synoptikon/seed/vertalingen/`; nakijken en aanvullen op `/vertalingen`,
  of `synoptikon vertalingen export --taal fr` → vertalen → `synoptikon
  vertalingen import --taal fr --bestand …` (JSON {brontekst: vertaling}).
  Een balk bovenaan meldt dat de inhoud vertaald is en schakelt naar het
  origineel.
* *Bron in de oorspronkelijke taal*: wetteksten, termen en citeertitels
  worden nooit vertaald; ze dragen een `lang`-attribuut voor
  schermlezers. EU-titels en repertoriumrubrieken komen in de officiële
  versie uit Cellar (`synoptikon eu-talen`).

Verder: `/bronnen` (lijst, detail met vertalingen), `/concordantie`,
`/wetteksten` (geïmporteerde versies), `/stelsels` (beheer).

## Importers

Alle importers slaan het ruwe bestand op onder `data/wetteksten/<stelsel>/<wet>/<versie>/`
en de artikelen in `wettekst_artikel`. Lezen gebeurt daarna uitsluitend uit
de database; de app doet nooit live-calls.

Het register (`synoptikon/importers/register.py`) bevat per stelsel de
burgerlijke wetboeken en de wetten waarin het Unierecht is omgezet; één
opdracht haalt ze allemaal:

```bash
scripts/legi_ophalen.sh data/legi            # FR: LEGI-dump van de DILA (1,1 GB gestreamd, alleen de codes uitgepakt)
synoptikon import-alles --legi data/legi --systematiek
synoptikon eu-catalogus                      # Cellar: handelingen, repertorium, nationale maatregelen (~1 min)
synoptikon seed                              # laadt o.a. de omzettingstabel
```

| Stelsel | Bron | Wetten | Geconsolideerd |
|---|---|---|---|
| NL | wetten.overheid.nl (BWB-XML) | BW Boek 1–8, 10 | ja |
| DE | gesetze-im-internet.de | BGB, EGBGB, HGB, ProdHaftG, UWG | ja |
| FR | LEGI (DILA, licence ouverte) | Code civil, Code de la consommation, Code de commerce | ja, op vandaag |
| IT | Normattiva (Akoma Ntoso) | Codice civile, Codice del consumo | ja |
| ES | BOE, API datos abiertos | Código Civil, TRLGDCU, Código de Comercio | ja |
| ES-CT | BOE, API datos abiertos | Codi civil de Catalunya (llibres 1–6), Codi de consum, recurs de cassació | ja |
| ES-AR | BOE, API datos abiertos | Código del Derecho Foral de Aragón, consum, casación foral | ja |
| ES-NC | BOE, API datos abiertos | Compilación del Derecho Civil Foral de Navarra (Fuero Nuevo), consum | ja |
| ES-PV | BOE, API datos abiertos | Ley 5/2015 de Derecho Civil Vasco, consum, casación civil vasca | ja |
| ES-GA | BOE, API datos abiertos | Ley 2/2006 de derecho civil de Galicia, consum, casación | ja |
| ES-IB | BOE, API datos abiertos | Compilación del Derecho Civil de las Illes Balears, sucesión paccionada, consum | ja |
| CH | Fedlex (Akoma Ntoso) | ZGB, OR, IPRG, PrHG | ja, laatste geldende stand |
| BE | Staatsblad via etaamb.openjustice.be | nieuw BW Boek 1, 2 (titel 3), 3, 4, 5, 8 | **nee**: tekst zoals bekendgemaakt |
| EN | legislation.gov.uk (CLML) | SGA 1979, SGSA 1982, CRA 2015, UCTA 1977, MA 1967, C(RTP)A 1999, LR(FC)A 1943, LA 1980, CPA 1987, OLA 1957, LPA 1925 | ja |
| GR | lawspot.gr | ΑΚ, Σύνταγμα, ΠΚ, ΕμπΝ, ν. 2251/1994, 2190/1920, 3190/1955, 4548/2018, 4072/2012, 3869/2010, 4624/2019 | ja |
| AT | RIS (BKA), geltende Fassung per wet | ABGB, B-VG, UGB, KSchG, ZPO, IPRG, StGB | ja |
| DK | Retsinformation, LexDania-XML via ELI | grl., aftl., kbl., forbrugeraftalel., EAL, forældelsesl., selskabsl., rpl., strfl. | ja, per lovbekendtgørelse |
| FI | Finlex open data (Akoma Ntoso) | PL, OikTL, KL, KSL, VahL, VanhL, OYL, OK, RL | ja |
| NO | Lovdata, dataset Gjeldende lover (api.lovdata.no) | Grl., avtl., kjl., fkjl., skl., foreldelsesl., asl., tvl., strl. | ja |
| SE | Riksdagens öppna data (SFS, stand SFST) | RF, AvtL, KöpL, KKL, SkL, PreskL, ABL, RB, BrB | ja |
| PL | geen: de ELI-API van de Sejm geeft de geconsolideerde tekst alleen als PDF | — (alleen stelsel, systematiek KC, citeerregels) | — |
| PT | PGDL (pgdlisboa.pt), versão actualizada | CC, CRP, CSC, LDC, CPC, CP | ja, maar geen officiële bron |
| CZ, HU, RO | nog geen importer | — (alleen stelsel, systematiek, citeerregels) | — |
| CA | Justice Laws Website (XML, Open Government Licence – Canada; Constitution Acts als HTML) | CA 1867, CA 1982, Criminal Code, Divorce Act, BIA, CBCA, Interest Act | ja |
| QC | Données Québec (XML-zip van LégisQuébec, CC BY-NC-ND 4.0) | C.c.Q., C.p.c., L.p.c., Charte québécoise | ja |
| CL | Ley Chile (BCN, XML per norm) | CC, CPR, C. de C., CPC, LPDC (Ley 19.496), CP | ja |
| BR | Normas.leg.br (API, compilação monovigente van de Câmara, CC BY 4.0) | CC, CF (zonder ADCT), CDC, CPC, LINDB, CP | ja |
| JP | e-Gov 法令検索, API v2 (XML) | 民法, 日本国憲法, 商法, 会社法, 消費者契約法, 民事訴訟法, 刑法, 法の適用に関する通則法 | ja, geldende stand |
| TW | 全國法規資料庫, law.moj.gov.tw (HTML, LawAll.aspx) | 民法, 中華民國憲法, 公司法, 消費者保護法, 民事訴訟法, 中華民國刑法, 涉外民事法律適用法 | ja, geldende stand |
| CN | zh.wikisource.org (Chinese Wikisource, tweede bron), HTML per wet; flk.npc.gov.cn verbiedt geautomatiseerd ophalen (robots.txt) | 民法典, 宪法, 公司法, 消法, 民诉法, 刑法 en 法律适用法, geldende versie | ja, geldende stand (geen officiële uitgave) |
| HK | DoJ e-Legislation, open data op data.gov.hk (HKLM-XML, één bestand uit de zip via Range) | Basic Law, Cap. 26, 71, 284, 457, 623, 347, 622, 200 | ja, current version |
| ID | geen: peraturan.go.id en JDIH geven pdf's, het KUHPerdata niet geconsolideerd | alleen systematiek en citeerwijze | — |
| NZ | legislation.govt.nz (PCO-XML; API met sleutel voor het register) | CCLA 2017, Companies Act 1993, CGA 1993, FTA 1986, PLA 2007, Senior Courts Act 2016, Limitation Act 2010, Constitution Act 1986, NZBORA, Crimes Act 1961, PIL-wetten | ja, laatste versie |
| RU | geen (pravo.gov.ru onbereikbaar van buiten Rusland; ConsultantPlus/Garant niet) | alleen systematiek ГК РФ | — |
| TR | mevzuat.gov.tr (Word-HTML) | TMK, TBK, Anayasa, TTK, TKHK, HMK, TCK, MÖHUK | ja |
| AE | geen (uaelegislation.gov.ae en elaws.moj.gov.ae niet bereikbaar: Cloudflare-blokkade, time-out) | alleen systematiek قانون المعاملات المدنية 2025 | — |
| ZA | justice.gov.za (geconsolideerde pdf's; alleen niet-commercieel hergebruik) | Constitution 1996, Companies Act 2008, POPIA, Arbitration Act 1965, Prescription Act 1969 | ja; dekking `beste_bron`, beperkt tot deze vijf kernwetten en geen volledig wettenregister |
| KZ | geen (adilet.zan.kz: tekst alleen via /api/, uitgesloten in robots.txt) | alleen systematiek ГК РК | — |

**Alle wetten van een bron** (`synoptikon/importers/bulk.py`), naast het register:

```bash
synoptikon import-bulk de          # alle ±6.100 wetten en verordeningen van gesetze-im-internet.de (±30 min)
synoptikon import-bulk eu          # alle ±17.600 geldende EU-handelingen, Duits, geconsolideerd waar mogelijk (±3 uur)
synoptikon import-bulk eu --verdragen   # alleen VEU, VWEU en Handvest, in alle zes talen
synoptikon import-bulk eu --taalversies # de belangrijke handelingen (wetboek.BELANGRIJK: AVG, Rome I …) ook in nl, fr, it, en, es
```

```bash
synoptikon import-bulk nl          # alle ±4.400 geldende wetten, rijkswetten en AMvB's uit het BWB (±2,5 uur)
synoptikon legi --alle             # FR: LEGI-dump met alle geldende codes (eenmalig ±1,1 GB gestreamd)
synoptikon import-bulk fr          # daarna alle ±75 codes uit de dump
```

PL haalt de lijst van geldende ustawy uit de ELI-API van de Sejm (zonder wijzigings- en ratificatiewetten) en per wet
alleen de metadata: een nieuwe tekst jednolity wordt als pdf gedownload, een lege of te grote pdf komt in `ZonderTekst`.
De negen kernwetten staan in het register en komen met `import-alles` mee.

NL komt uit de SRU-zoekdienst van het BWB (lijst met de datum van de geldende toestand) en de toestand-XML in de
repository van officiële overheidspublicaties; de citeerafkorting (Awb, Rv) uit de kop van het WTI-bestand. FR krijgt
de gangbare citeerwijze (C. trav., CSP) uit `legi.AFKORTINGEN`, anders de titel. Een NL-wet die opnieuw moet worden
ingelezen zonder dat haar versie veranderde (na een wijziging van de parser), gaat met `synoptikon herlees-nl BWBR…`.
Rv, Sr, Sv en WvK hebben "Boek Eerste" en nummeren door: art. 12 Rv, niet EERSTE:12.

Een tweede run haalt alleen op wat ontbreekt (EU: ook een nieuwere consolidatie). Bulkwetten staan niet in het
overzicht van Stelsels en niet in de systematiek, maar zijn te vinden via **Alle wetten doorzoeken**
(`/stelsels/DE/wetten`, `/stelsels/EU/wetten`), via de artikelzoeker ("§ 1 PatG", "Art. 6 DSGVO") en de zoekfunctie.

**EU-teksten** komen uit de Cellar van het Publicatiebureau (content negotiation op CELEX); EUR-Lex zelf weigert
geautomatiseerde toegang. Elke EU-wet heeft één interne sleutel ("VWEU", "Rome I", "Verordening 2016/679",
`services/eunamen.py`); getoond wordt de naam in de taal van de interface (AEUV, TFUE, TFEU; DSGVO, RGPD, GDPR) en
bij invoer wordt elke schrijfwijze herkend. De verdragen staan er in zes talen; de rest in het Duits.

**Bijhouden** (`synoptikon/importers/bijwerken.py`): `synoptikon bijwerken` loopt alle bronnen af (het register met
alle `register_*.py`, DE, NL, PL, FR, EU en de EU-catalogus) en slaat alleen op wat echt veranderde: niet de versie
alleen, maar een sha256 over de artikelen (`wettekst.hash`). Een registerwet met een nieuwe stand krijgt een nieuwe
versie; een bulkwet wordt in place bijgewerkt, artikel voor artikel. DE gaat met conditional GET (ETag), NL, US en EU
vergelijken eerst de versie uit de lijst van de bron, FR verwerkt eerst de dagelijkse aanvullingen van de LEGI-dump.

```bash
synoptikon bijwerken --deel 3/7              # het derde van zeven vaste delen van elke bron (zo doet de timer het)
synoptikon bijwerken --bron nl --stelsel NL --droog   # alleen tonen wat aan de beurt is
synoptikon bijwerken --max-minuten 60 --limiet 20
```

De verdeling volgt uit een hash van de wet, dus elke wet komt één keer per week aan de beurt, altijd op dezelfde dag.
De ronde stopt netjes bij `--max-minuten`, bij minder dan `SYNOPTIKON_MIN_VRIJ_GB` (4) vrij op de schijf van de
datamap, het archief of de LEGI-map, of als de container voor 85 % vol zit. Eén ronde tegelijk (slot in de datamap).
Elke bron schrijft een regel in de tabel `bijwerking`; `/wetteksten` toont de beheerder per stelsel wetten, artikelen,
tekst in MB, laatst gecontroleerd en gewijzigd, en de laatste fouten.

`SYNOPTIKON_COMMERCIEEL=1` zet bronnen uit die alleen niet-commercieel gebruik toestaan, voor importers die
`gegevensbronnen.mag_importeren` aanroepen met deze stand (nu ZA).

Alle importers gaan via `importers/http.py`: minstens `SYNOPTIKON_HTTP_TUSSENTIJD` (1 s) tussen twee verzoeken aan
dezelfde host, over alle threads heen; opnieuw bij 429/5xx met oplopende wachttijd en `Retry-After`
(`SYNOPTIKON_HTTP_POGINGEN`, 4); ETag en Last-Modified per URL in `data/http_validators.json`.

Planning: `deploy/systemd/` bevat user-units (stijl van `~/werkomgeving/systemd/`). Installeren:

```bash
cp deploy/systemd/synoptikon-*.{service,timer} ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now synoptikon-bijwerken.timer synoptikon-storagebox.timer
```

`synoptikon-bijwerken` draait elke nacht om 01:30 (Europe/Berlin) `docker exec synoptikon … bijwerken --deel
<weekdag>/7 --max-minuten 240`, met `nice` en `ionice` binnen de container. De app leest nooit uit de ruwe bestanden,
alleen uit de database.

Justel (BE) en Légifrance (FR) weigeren geautomatiseerde toegang; de
Belgische tekst komt daarom uit de spiegel van het Staatsblad, en BE Boek 6,
het WER en het oud BW ontbreken. Voor US (UCC, Restatements) en AU (ACL) is
er geen open bron zonder scraping; daar blijft het bij de systematiek. Griekenland heeft geen open officiële
geconsolideerde bron (het Staatsblad geeft alleen de oorspronkelijke ΦΕΚ als pdf); lawspot.gr houdt de teksten bij.
ΚΠολΔ en ΚΠΔ staan daar achter een login en ontbreken.

Losse wetten:

```bash
synoptikon import nl BWBR0005291                       # BW Boek 3
synoptikon import ch cc/27/317_321_377 --wet OR        # Fedlex-ELI
synoptikon import it "urn:nir:stato:decreto.legislativo:2005-09-06;206" --wet "c. cons."
synoptikon import es BOE-A-2007-20555 --wet TRLGDCU
synoptikon import en ukpga/1979/54 --wet "SGA 1979"
synoptikon import fr LEGITEXT000006069565 --wet "C. consom." --bestand data/legi
synoptikon import eu 32007R0864 --taal de              # Cellar, op CELEX
synoptikon import gr astikos-kodikas                   # lawspot.gr
```

De **omzettingstabel** (`synoptikon/seed/omzetting.py`) is eigen
aantekening en laadt met `geverifieerd=False`; de app markeert die regels.
Alle artikelen die erin staan zijn getoetst op bestaan in de geïmporteerde
officiële teksten, niet op inhoud. Wat je zelf controleert of toevoegt
(op `/eu/<celex>`), geldt als geverifieerd.

**Systematiek uit een import.** De BW-boom is volledig (gegenereerd uit de
officiële XML, versies 2024–2026); de BGB-boom gaat tot Untertitel, de Code
civil tot titre (verbintenissenrecht tot sous-section). Een import bevat per artikel het volledige pad; daarmee vul je
de boom aan tot op het laagste niveau, met exacte bereiken:

```bash
synoptikon import nl BWBR0005289 --systematiek   # BW Boek 6, meteen de boom aanvullen
synoptikon systematiek de bgb                     # achteraf, uit de laatst geïmporteerde versie
```

Bestaande knopen worden herkend aan hun eerste twee woorden ("Titel 4",
"Buch 3", "Livre III") en houden hun code, bronnen en correspondenties.

Op de bronpagina kun je de tekst van een geïmporteerd artikel in een bron
overnemen; de bron onthoudt dan uit welke versie de tekst komt. Rechtspraak en
literatuur voer je handmatig in.

## Export

- **Markdown**: `/vragen/<slug>/export.md` — kop, kern per stelsel, bronnen met
  tekst, vertaling en annotatie, analyse, begrippen, notities.
- **PDF**: `/vragen/<slug>/export.pdf` (A4, serif voor wetteksten,
  paginanummers); `/vragen/<slug>/print` is dezelfde opmaak in de browser.
- **Begrippenparen (JSON)**: `/begrippen/export.json`, formaat
  `synoptikon-begrippenparen` versie 1, gedocumenteerd in
  `synoptikon/services/export.py`. Per relatie één paar met `front`, `back`,
  `relation`, `note`, `questions` en `tags`; stabiele `id`. Bedoeld om later in
  Wunderkammer te importeren; er is geen directe koppeling.

## Back-up

```bash
scripts/backup.sh /pad/naar/sync-map     # standaard ./backups
```

Kopieert de database consistent (`sqlite3 .backup`, WAL-veilig) als
`synoptikon-<tijd>.db.gz` en de wetteksten als `wetteksten-<tijd>.tar.gz`,
en bewaart de laatste 14 (`BACKUP_KEEP`). Als cron op de host, bijv.
`17 3 * * * /home/claude/synoptikon/scripts/backup.sh /home/claude/sync/synoptikon`.
Terugzetten: `gunzip` en het bestand als `data/synoptikon.db` terugplaatsen.

**Archief.** De ruwe bestanden (`data/wetteksten/…`) mogen naar een andere schijf: `SYNOPTIKON_ARCHIEF_DIR` (in
Docker een extra volume). `SYNOPTIKON_RUW_HOUDEN=N` houdt per wet de laatste N versies lokaal en zet oudere in het
archief (of gooit ze weg als archief en datamap dezelfde zijn); standaard 0 = alles houden.

**Storage Box.** `scripts/storagebox.sh` (wekelijks via `synoptikon-storagebox.timer`) maakt een verse
database-back-up en spiegelt het archief en de back-ups met `rclone sync` naar `storagebox:synoptikon/`, met
`--bwlimit` (`STORAGEBOX_BWLIMIT`, 4M), `nice` en `ionice`; wat lokaal verdwijnt, gaat daar naar `oud/<datum>`.
Zonder remote `storagebox:` meldt het dat en doet het niets. Aanzetten:

1. In Hetzner Robot een sub-account voor de Storage Box aanmaken (eigen basismap, SSH aan; het script schrijft daarin in `synoptikon/`) en de eigen
   publieke SSH-sleutel daar toevoegen.
2. `rclone config create storagebox sftp host <uXXXXX-subN>.your-storagebox.de port 23 user <uXXXXX-subN> key_file ~/.ssh/id_ed25519`
3. `rclone mkdir storagebox:synoptikon && scripts/storagebox.sh`

Staat het archief op de host ergens anders dan `data/wetteksten`, zet dan `SYNOPTIKON_ARCHIEF_DIR` (hostpad) in de
service-unit (`Environment=`).

## Nginx

`deploy/nginx.synoptikon.conf.example` is een server-block voor
`synoptikon.regoort.me` dat naar `127.0.0.1:8765` proxyt. Het wordt niet
automatisch geïnstalleerd; neem het over in je eigen config en voeg de
hostnaam toe aan je SNI-stream-router. Wil je basic auth op nginx-niveau, zet
dan `SYNOPTIKON_AUTH_MODE=none`.

## Autodeploy

Een push naar `main` gaat vanzelf live, zodra de tests groen zijn. Op de server draait `autodeploy.timer`
(elke 5 minuten, `/usr/local/bin/autodeploy`, regel `synoptikon|…` in `/etc/autodeploy.conf`): hij haalt
`origin/main`, vraagt bij GitHub of alle checks van die commit geslaagd zijn, doet een fast-forward,
bouwt de container en wacht tot `/gezond` antwoordt. Antwoordt die binnen drie minuten niet, dan zet hij
de oude commit terug en bouwt opnieuw. Wijzigt een commit `Dockerfile` of `docker-compose.yml`, dan blijft
hij staan tot het handmatig gebeurt; dat staat in `/var/log/autodeploy.log`, net als elke ronde.

De checks zijn `.github/workflows/test.yml`: de testsuite bij elke push en pull request, zonder WeasyPrint
(de PDF-export mag daar 501 geven). Zonder geslaagde check deployt hij niet, dus een push zonder
werkende CI blijft liggen.

Migraties lopen bij het opstarten van de container en moeten achterwaarts compatibel zijn: tijdens een
deploy staat er even een oude en een nieuwe container naast dezelfde database.

Met de hand bijwerken blijft `git pull && docker compose up -d --build`.

## Ontwikkelen

```bash
pip install -e ".[pdf,dev]"
pytest                     # 216 tests: auth, synopse, opzoeken, Claude (nep-client), export, invoer, parsers, artikelen, Unierecht
synoptikon rebuild-fts     # zoekindex opnieuw opbouwen na handmatige DB-ingrepen
synoptikon seed --overschrijf   # voorbeeldvragen opnieuw laden
synoptikon seed                 # ook om een bestaande database bij te werken: vult systematiek
                                # en correspondentietabel aan, laat eigen thema's en knopen staan
```

Structuur: `synoptikon/models.py` (datamodel), `db.py` (SQLite + FTS),
`routes/` (één module per weergave), `services/` (zoeken, export, graaf),
`importers/` (BWB, GII, Légifrance, EUR-Lex), `seed/` (voorbeeldinhoud,
systematiekbomen, correspondentietabel), `services/artikelen.py` (nummers
herkennen, sorteren en in de boom plaatsen),
`templates/`, `static/` (CSS, JS, fonts).

### Voorbeeldinhoud

Twee volledig uitgewerkte vragen, elk met kern en analyse per stelsel,
wetteksten met vindplaats en link, kernoverwegingen van de arresten,
eigen vertalingen (gemarkeerd), begrippen met relaties en concordanties:

- **Eigendomsoverdracht roerende zaken** — art. 3:84, 3:86, 3:90, 3:114, 3:115
  BW; §§ 929–932, 433, 812 BGB; art. 1196, 1198, 1583, 1604, 2276 C. civ.;
  art. 345 VWEU, art. 20 Richtlijn 2011/83, DCFR VIII.–2:101, art. 4 CISG.
  Begrippen: levering / Übergabe / délivrance, titel / Kausalgeschäft / titre,
  Einigung, Abstraktionsprinzip / causaal stelsel, bezit / Besitz / possession.
- **Precontractuele aansprakelijkheid** — Baris/Riezenkamp, Plas/Valburg,
  CBB/JPO, art. 6:2 en 6:162 BW; §§ 311 II, 241 II, 280, 242 BGB,
  Linoleumrollen, BGH V ZR 332/94; art. 1112 (beide versies), 1112-1, 1104,
  1240 C. civ., Manoukian; art. 12 Rome II, Tacconi, PECL 2:301.
  Begrippen: c.i.c. in vier stelsels, redelijkheid en billijkheid / Treu und
  Glauben / bonne foi, positief vs. negatief belang, perte de chance.

Daarnaast een **correspondentietabel** van 135 thema's met ruim 500
artikelverwijzingen in NL, DE en FR (rechtshandelingen, vertegenwoordiging,
verjaring, goederen- en zekerhedenrecht, verbintenissen, overeenkomsten,
bijzondere overeenkomsten, onrechtmatige daad, personen-, familie- en
erfrecht), in `synoptikon/seed/correspondenties.py`. Waar een stelsel een
vraag niet in de wet regelt staat dat erbij, met de vindplaats in de
rechtspraak; faux amis en gedeeltelijke overlap zijn als rol gemarkeerd.

De wetteksten zijn de geldende officiële teksten; rechtspraak is beperkt tot
de kernoverweging (zo gemarkeerd in `opmerking`). Controleer citaten vóór
gebruik in een werkstuk — daarvoor staat bij elke bron de link.

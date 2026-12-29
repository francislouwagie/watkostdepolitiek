# WatKostDePolitiek.be — productiewebsite

Volledig statische site, gegenereerd uit de gestaafde datasets. Geen database,
geen formulieren die data opslaan, geen accountspecifieke instellingen: de bouw
draait overal hetzelfde en het project kan later met Vercels **Transfer Project**
worden overgezet naar een ander (betaald) Vercel-team zonder aanpassingen.

## Structuur

```
website/
  build.py            de generator (alleen Python-standaardbibliotheek)
  data/               alle cijfers en teksten, gescheiden van de presentatie
    people-*.json     320 personen, 324 mandaten, pakketten en kabinetsblokken
                      (46 regeringsleden + 274 parlementsleden; de parlementaire
                      pakketten en zetelverdelingen staan in ../files/dataset-parlementen.md)
    packages.json     de persoonlijke pakketten per regering of assemblee, met bronnen
    governments.json  de zes regeringen plus de twee assemblees (Kamer en
                      Vlaams Parlement, type "assemblee"): intro's, totalen, blokken
    pages.json        totaaloverzicht, burgerkant, gouden blokjes (4 talen)
    dienstwagen.json  dienstwagenlaag: gebruiksstatus, wagenkost, chauffeurs
                      en vlootblokken (zie sectie hieronder)
    nevenmandaten.json  nevenmandatenlaag (cumul): per regeringslid de
                      aangegeven nevenmandaten met statuslabels, plus het
                      overzichtsblok (zie sectie hieronder); wordt uit
                      ../files/dataset-cumul-mandaten.md gegenereerd door
                      parse_cumul.py, niet met de hand bijgehouden
    i18n.json         alle UI-teksten in NL/FR/DE/EN
    methodology.json  methodologie en versielogboek (4 talen)
  assets/
    cars/             modelbeelden van de vijf gedocumenteerde ministerwagens
                      (Wikimedia Commons, CC BY-SA 4.0; naar dist/ gekopieerd)
  vercel.json         output-map + beveiligingsheaders (zie beveiligingsplan)
  dist/               de gegenereerde site (dit wordt gepubliceerd)
```

- **Data strikt gescheiden van presentatie.** Elk cijfer staat één keer in
  `data/`; de generator rekent er alleen mee (totalen, omrekeningen) en typt
  niets over. De 22 beloftes en de 5 Verlinden-controverses worden door
  `build.py` rechtstreeks geparst uit de datasetbestanden in `../files/`,
  niet overgetypt.
- **Echte navigatie.** Elke politieker heeft een eigen pagina met eigen URL:
  `politici/<naam>.html` (en `fr/`, `de/`, `en/`). Kaarten op de
  regeringspagina's linken daarnaar; het klikprobleem uit de testruimte
  bestaat hier niet.
- **Publicatieregels uit de methodologie zijn in de bouw verankerd:**
  elk cijfer met bron; tegenstrijdige cijfers naast elkaar met cursieve nota
  (label "2 publicaties · cijfers niet identiek"), nooit gemiddeld of gekozen;
  "Wedde: niet publiek" waar de wedde niet publiek is; dubbele petten gemerkt
  en één keer geteld (50 mandaten, 46 personen); de gouden blokjes
  "Cijfers aangevraagd" bij Wallonië en de Franse Gemeenschap
  (openbaarheidsverzoeken verstuurd op 29 december 2026, antwoordtermijn
  30 dagen); de burgerkant met beide tellingen van de totale opbrengst.
- **Ontwerpregel parlementslaag (beslissing gebruiker, 29 december 2026):**
  parlementsleden zijn geen uitvoerende macht en krijgen **geen persoonlijke
  beloftescore**; de belofteafrekening blijft voor ministers en regeringen.
  Een parlementsprofiel (`type: parlementslid` in de data, of een mandaat met
  `camp`) toont de kost centraal, een expliciet etiket **Meerderheid** of
  **Oppositie** per mandaat, en in plaats van een persoonlijke beloftesectie
  alleen de verklarende nota (`mp_promises_note`) plus eventuele beloftes op
  partijniveau als die laag in de data bestaat (`party_promises`).
  Assemblee-overzichtspagina's (regeringsrecord met `type: assemblee`)
  krijgen automatisch de vaste nota `assembly_promises_note`.
- **Talen.** NL is de volledige referentie. FR/DE/EN hebben dezelfde
  structuur en volledig vertaalde navigatie, overzichten, totalen,
  burgerkant en methodologie. Lange gestaafde prozateksten (kabinetsblokken,
  beloftes, controverses) staan in FR/DE/EN voorlopig in het Nederlands met
  de vermelding dat de vertaling volgt — liever dat dan een onnauwkeurige
  vertaling van bewijstekst.
- **Beveiliging (uit het beveiligingsplan).** Volledig statisch; geen
  formulieren of serveropslag; de meldknop per pagina is een `mailto:` naar
  `melding@watkostdepolitiek.be` — **placeholder, definitief adres nog te
  bepalen**. `vercel.json` zet beveiligingsheaders (CSP met
  `script-src 'self'`, X-Frame-Options DENY). De site was volledig
  scriptvrij; sinds "Rapport op maat" (zie de gelijknamige sectie hieronder)
  draait op de profiel-, shop- en rapportpagina's één eigen script van de
  site zelf — een bewuste, afgebakende uitzondering, ook zo gedocumenteerd
  in de methodologie (v1.7). Wijzigingen aan cijfers lopen alleen via `data/`
  en een nieuwe bouw, zodat de Git-geschiedenis de versiehistoriek is.

## Dienstwagenlaag (`data/dienstwagen.json`)

Bron: `files/dataset-dienstwagen-chauffeur.md` (toegevoegd 29 december 2026).
Twee aparte lijnen, nooit één samengevoegd bedrag, en de wagenkost wordt
**nooit** bij het persoonlijke pakket opgeteld: de wagen is een werkingskost
van het kabinet en de chauffeur zit in de kabinetsloonkost (geen dubbele
telling, dus bewust géén chauffeursbedrag per minister).

- `records`: per mandaat, sleutel `"<slug>|<gov>"`. `status` / `car_status` /
  `driver_status` zijn `ja`, `nee` of `onbekend` (`driver_status` kan ook
  `formatie` zijn, DG). Lijn A op elk profiel: "Dienstwagen met chauffeur:
  ja / nee / onbekend", met bron en peildatum; onbekend wordt letterlijk
  getoond als "Onbekend — geen openbare bron". Wijken wagen- en
  chauffeurstatus af, dan komt er een splitslijn onder. Verder: `label`
  (stavingslabel), `detail` (NL bewijstekst), `sources`, optioneel `car`
  (lijn B: `model`, `lease_month` of `purchase`, `vat`, `text`, `variant`
  voor een tweede niet-identieke meting, `sources`, `image`) en `drivers`
  (aanvulling op de vaste chauffeurs-contextzin uit `i18n.json`, met aantal
  en bron, getoond bij het kabinetsblok).
- `fleet`: per regering het blok "Wagenpark en chauffeurs" op de
  regeringspagina (items zoals bij de kabinetten), met één speciaal item:
  `{"refusal": true}` (weigeringsnota). Het blok toont alleen de
  tekstuele vlootcontext en totalen plus die nota. De wagens zelf staan
  **alleen op de profielen**: het vroegere vergelijkende overzicht met
  wagenkaarten per minister op de federale regeringspagina was een
  dubbele weergave en is op vraag van de gebruiker verwijderd
  (29 december 2026).
- `compare`: alle gedocumenteerde ministerwagens met een maandlease,
  gerangschikt van duur naar goedkoop; `compare_purchase` staat apart
  (een aankoop past niet in de maandschaal). Deze arrays blijven als
  dataspiegel in het bestand staan, maar worden sinds 29 december 2026
  nergens meer gerenderd (zie de verwijdering hierboven).
- `scale_max_month`: de ene gedeelde schaal van alle wagenbalkjes op de
  site (nu 2599.89, de Audi Q7 van Francken = 100%). Elk balkje toont het
  maand- én jaarbedrag (jaar = maand × 12, een berekening). Komt er een
  duurder gedocumenteerde wagen, dan alleen dit getal aanpassen en herbouwen.
- `scale_min_month`: de laagste gedocumenteerde lease (nu 1424.63, de Volvo
  XC90 van Van Peteghem). Samen met `scale_max_month` bepaalt dit de
  **kleurcodering** van de balkjes (gebruikersvraag 29 december 2026): de
  balkkleur volgt de positie van de prijs binnen dit bereik, met een
  HSL-interpolatie van groen (hue 120, goedkoopste) via geel en
  oranje naar rood (hue 0, duurste) — zie `lease_color()` in `build.py`.
  Elke balk krijgt bewust één **effen** kleur, geen gradient, zodat er
  geen twijfel is over de kleur van een balk (gebruikersmelding
  29 december 2026: met de vroegere twee-stop-gradient leken alle
  balken rood). Alleen de kleur verandert; lengte en bedrag blijven de
  gedeelde schaal volgen. De duurste balk is dus die van Francken
  (rood), niet die van Vandenbroucke, zoals de gebruiker aanvankelijk
  veronderstelde. De uitlegzin bij het verloop (i18n-sleutel
  `color_scale_note`, vier talen) staat als kleine noot onder het balkje
  op elk profiel met een gedocumenteerde lease; de vroegere legenda bij
  het vlootoverzicht (`.color-legend`) is samen met dat overzicht
  verdwenen.
- **Weigeringsnota** (`pages.json` → `driver_refusal`, vier talen): "Wat
  kost een chauffeur? De regering wil het niet zeggen". De kost per
  chauffeur wordt uitdrukkelijk niet meegedeeld om privacyredenen (antwoord
  Gilkinet, 2023), terwijl de 33 privéchauffeurs wél bekend zijn. Volledige
  versie in het federale vlootblok, korte versie op elk federaal profiel,
  visueel uitgelicht als de gouden blokjes (`.refusal-block`).
- **Foto's**: alleen voor de vijf modellen die in de dataset gedocumenteerd
  zijn (Francken Audi Q7, De Wever Volvo XC90, Vandenbroucke Audi A6 Avant,
  Matz Audi Q8 e-tron, Crucke DS 7), als miniatuur van maximaal 3 cm breed
  (CSS `.car-figure img`), met als onderschrift "Modelbeeld: <model> — niet
  de eigenlijke wagen van de minister" plus fotograaf en licentie. De
  beelden staan in `assets/cars/`; fotograaf en bronpagina staan per beeld
  in het `image`-veld van de data. Nooit een foto verzinnen bij een minister
  zonder gedocumenteerd model: Beenders en Van Peteghem hebben wél een
  balkje maar geen foto, Coppieters heeft een balkje zonder model en foto.

## Nevenmandatenlaag (`data/nevenmandaten.json`)

Bron: `files/dataset-cumul-mandaten.md` (toegevoegd 29 december 2026).
`python3 parse_cumul.py` zet deel 3 (de 46 personenfiches) en deel 4
(tegenstrijdigheden en gaten) van die dataset om naar
`data/nevenmandaten.json`; de generator leest alleen de JSON. Het blok
"Nevenmandaten" staat op elk profiel direct onder het kostblok, strikt
volgens deel 5 van de dataset:

- `records`: per persoon, sleutel = slug uit de people-bestanden.
  Velden: `ref_year` (2024; 2025 voor Simonet, Laaouej en Lalieux, die al
  een Brusselse verklaring over 2025 hebben; 2019 voor Beenders),
  `header` (de verplichte kopregel met bron, referentiejaar,
  publicatiedatum en controledatum), `gap` (`"429"` als de aangiftetabel
  niet volledig kon worden opgehaald, `"geen-aangifte-2024"` voor
  Beenders), `cumuleo_url`, `intro_note` en `intro` (uitleg bij de fiche,
  o.a. historische niet-indieningen), `rows`, `notes` en `closing` (de
  slotregel met de telling per persoon).
- `rows`: één regel per mandaat — `org`, `role`, `paid`
  (`ja`/`nee`/`onbekend`/`betwist`, met `paid_raw` als oorspronkelijke
  tekst), `amount` (bedrag of vork, alleen waar gestaafd; `amount_raw`
  bewaart o.a. "niet opgehaald"), `period`, `status`, `status_text`
  (volledige oorspronkelijke statustekst, wordt mee getoond), `end`
  (einddatum voor het label, alleen als ze volledig in de bron staat),
  `verification` (`dubbel`/`een-bron`/`gemengd`), `single`
  (`aangifte` als de aangifte echt de enige bron is — alleen dan het
  grijze label "alleen aangifte"), `sources` (links uit de
  stavingskolom) en optioneel `note` (tegenstrijdigheid of spanning uit
  de stavingskolom, cursief onder de tabel getoond).
- **Statuslabels, exact drie** — `actief`, `titelvoerend` ("titelvoerend,
  niet uitgeoefend") en `beeindigd` (met datum waar de bron die geeft) —
  plus de door deel 5 zelf voorgeschreven aanduiding
  "stand [referentiejaar] — actualiteit niet bevestigd" voor mandaten
  zonder bevestigde actualiteit; die krijgen nooit het label "actief".
- **Geen optelling.** Bedragen en vorken worden nergens tot een totaal
  neveninkomsten opgeteld; dat staat ook als vaste nota in het blok.
- **Tijdskloof-waarschuwing** bovenaan elk blok (vier talen, sleutel
  `cumul_timegap` in `i18n.json`): referentiejaar 2024 ligt vóór de
  huidige regeringen en de meeste bezoldigde nevenmandaten eindigden bij
  het aantreden.
- `overview`: het overzichtsblok op de totaaloverzichtpagina — de
  tellingen uit deel 2 (30 van 46 minstens één bezoldigd nevenmandaat,
  5 vastgesteld geen, 11 niet vast te stellen met de bedragen als gat),
  de paragraaf over wat er vandaag nog doorloopt, de tien
  tegenstrijdigheden naast elkaar met nota, en de openstaande gaten.
- **Bekende gegevenskloof in de bron zelf:** deel 2 van de dataset telt
  Audrey Henry (bezoldigd) en Ans Persoons (geen) mee voor Brussel, maar
  deel 3 bevat voor hen geen fiche; omgekeerd bevat deel 3 fiches voor
  Sven Gatz en Barbara de Radiguès de Chennevière, die geen deel
  uitmaken van de Brusselse regering in de people-data. Gevolg: 44 van
  de 46 profielen tonen het blok; Henry en Persoons tonen er geen, en de
  fiches van Gatz en de Radiguès staan wel in de JSON (`matched: false`)
  maar worden nergens getoond. Dit moet in een vervolgronde in de
  dataset zelf worden rechtgezet, niet in de bouw.

## Schijfdiagrammen

De site toont schijfdiagrammen (inline SVG via `pie_chart` in `build.py`,
zonder JavaScript of externe bibliotheken) volgens één vaste regel: een
diagram verschijnt alleen als alle delen volledig gestaafd zijn én op de
pagina zelf als bedragen worden getoond, en de som van de delen moet op
het getoonde totaal uitkomen. Geen diagram dus bij maximumpakketten
(Brussel) of waar de wedde niet publiek is (Vlaanderen, Wallonië en de
Franse Gemeenschap: daar toont de tabel alleen het forfaitaire deel).
Een verhoudingsdiagram persoonlijk/kabinet verschijnt alleen waar beide
zijden volledige totalen zijn; vandaag is dat alleen de Duitstalige
Gemeenschap. Bij de andere regeringen is minstens één zijde een forfait,
een maximum of een enveloppe en zou een schijf een verhouding suggereren
die er niet is.

Waar ze verschijnen:

- Op de profielen, direct na de pakkettabel ("Opbouw van het pakket"):
  federale ministers (hoog en laag tarief), de vier DG-ministers en alle
  Kamerleden en Vlaamse parlementsleden. De delen zijn dezelfde
  jaarbedragen als de tabel (maandbedragen × 12, nulbedragen weggelaten).
- Op de regeringspagina van de Duitstalige Gemeenschap: persoonlijke
  pakketten (€ 845.282,28) tegenover kabinetten (€ 3.463.361,42).
- Op de burgerkantpagina, in de werknemerssectie: de opbouw van de
  € 41.616 per gemiddelde werknemer (personenbelasting € 15.932,
  werknemersbijdragen € 8.725, werkgeversbijdragen € 16.959; veld
  `worker_components` in `data/pages.json`).

## Ontwerp (Apple-stijl, herstyling 29 december 2026)

De site volgt een vast, Apple-geïnspireerd designsysteem dat volledig in
de `CSS`-string van `build.py` staat (geen JavaScript, geen externe
bibliotheken):

- **Vorm**: grote afgeronde hoeken overal (kaarten en secties 20px,
  knoppen en chips als pilvorm), zachte gelaagde schaduwen, royale
  witruimte, systeemsans (SF Pro/Helvetica-stapel) met strakke
  letterhiërarchie.
- **Kleur**: bijna-zwart (`#1d1d1f`) en rood (`#c8102e`, helder rood
  `#ed2939`) als basis, geel (`#fdda24`) als schaars accent; achtergrond
  lichtgrijs (`#f5f5f7`) met witte oppervlakken. Onder de kopbalk loopt
  overal een dunne Belgische driekleurenbalk (zwart-geel-rood).
- **Navigatie**: sticky bovenbalk met frosted-glass-effect, woordmerk
  links, de hoofdsecties als pillinks (Start, Regeringen, Kamer, Vlaams
  Parlement, Totaaloverzicht, Beloftes, Burgerkant, Methodologie) met de
  actieve sectie zwart gemarkeerd, en de taalkeuze (NL/FR/DE/EN) rechts
  als pillinks. Op mobiel schuift het menu horizontaal en breekt de balk
  netjes om.
- Alle bestaande elementen zijn mee herstyled en blijven functioneel:
  prijsbalkjes (pilvorm; de wagenbalkjes hebben een prijsverloop van
  groen naar rood, zie de dienstwagenlaag), schijfdiagrammen,
  wagenminiaturen (nog steeds maximaal 3 cm breed), statuschips,
  goudkleurige nota- en weigeringsblokken en de cumul-tabellen.

## Correctieronde gebruiker (29 december 2026, na pagina-per-paginacontrole)

Vier punten uit de gebruiksgemakronde van de gebruiker, structureel
opgelost in `build.py` (niet per pagina):

- **Info-"i" bij de kerncijfers**: elk kerncijfer op de startpagina
  (federale pakketten, kabinetten, totale opbrengst, gemiddelde
  werknemer) heeft een klikbare info-"i" (`info_details()` in
  `build.py`): een CSS-only `<details>`-element — de CSP laat geen
  scripts toe — dat in een overlay-paneel uitlegt wat het cijfer bevat
  en wat niet. Dezelfde iconen staan waar de cijfers terugkeren:
  kabinetten op de totaalpagina, opbrengst en werknemer op de
  burgerkant, federale pakketten op de federale regeringspagina.
  Teksten: sleutels `info_federal`, `info_cabinets`, `info_revenue`,
  `info_worker` en `info_label` in `data/i18n.json`, in vier talen.
  **Nacorrectie (zelfde ronde)**: het icoon stond links onder het
  bedrag en het gecentreerde paneel viel op mobiel links buiten het
  scherm. Nu staat de "i" absoluut in de rechterbovenhoek van de
  cijferkaart (variant `card` in `info_details()`; `.card` en
  `.gov-total` zijn daarvoor `position:relative`) en is het paneel aan
  de rechterkant verankerd (`right:0`), met breedte
  `min(320px, calc(100vw - 48px))`. Zo blijft het geopende paneel ook
  op een smalle telefoon (360-390 px) volledig binnen de kaart en het
  scherm. Op de burgerkant, waar het icoon aan de linkerkant van de
  sectie staat, klapt het paneel links verankerd naar rechts uit
  (variant `left`); in de tabelcel op de totaalpagina blijft het
  rechts verankerd (variant `right`).
  **Vervangende herstelling (zelfde dag, latere correctie van de
  gebruiker)**: de overlay-aanpak hierboven is weer verlaten. Op de
  telefoon van de gebruiker bleven meerdere absoluut gepositioneerde
  panelen tegelijk open staan en overlapten ze als zwevende vlakken
  de kaarten eronder en elkaar. Structureel hersteld in
  `info_details()` en de CSS: het `<details>`-element staat nu als
  gewoon blok in de normale stroom van zijn kaart, tabelcel of
  sectie (op de startpagina en de federale pagina als eerste element
  van de kaart, vóór het bedrag), en het paneel is `position:static`
  zonder z-index of transform: het klapt open binnen de kaart en duwt
  de inhoud eronder omlaag, zodat er nooit iets overlapt of op een
  verkeerde laag ligt. Het icoon blijft rechtsboven in de kaart
  (rechts uitgelijnd op de eigen regel van het `<details>`-blok;
  variant `left` op de burgerkant lijnt links uit). De vroegere
  `padding-right` op `.big-number` is vervallen.
- **Regeringskaarten klikbaar**: de kaarten onder "De zes regeringen"
  op de startpagina zijn nu volledig klikbaar (de hele kaart is de
  link, zoals bij de profielkaarten) en de sectietitel draagt een
  driekleuraccent (`.flag-title`).
- **Mobiele weergave**: een brede tabel (met name de
  nevenmandatentabel met zeven kolommen) maakte de hele pagina breder
  dan het scherm, waardoor profielpagina's op telefoon in een smalle
  kolom werden samengedrukt. Structurele fix: `layout()` wikkelt elke
  tabel in een eigen horizontaal schuifbare container
  (`.table-scroll`), de cumul-tabel krijgt een minimumbreedte zodat ze
  schuift in plaats van te pletten, `html,body{overflow-x:clip}` als
  vangnet, lange bron-URL's breken af (`overflow-wrap:anywhere`), en
  flexrijen (wagenblok, profielkop) breken netjes om. Bij de
  verificatie: 0 ongewrappte tabellen en 0 elementen die structureel
  breder zijn dan hun container, op alle paginatypes.
- **Beloftes aangevuld (batch 3)**: 36 van de 46 regeringsleden hadden
  geen enkele belofte — alle deelregeringen stonden leeg en federaal
  ontbraken onder meer de premier. Nieuwe dataset
  `files/dataset-beloftes-batch3-aanvulling.md` met 77 letterlijke
  citaten uit het regeerakkoord of de beleidsverklaring van elke
  regering (federaal 9, Vlaanderen 18, Wallonië 16, Brussel 16,
  FWB 10, DG 8), twee per minister, elk met document, hoofdstuk en
  pagina. Status overal "aangekondigd" met vermelding van het
  document: er is nog geen officieel statusbewijs vastgesteld, en
  zonder bewijs wordt geen status toegekend. Waar een akkoord voor
  een deelbevoegdheid niets toetsbaars bevat (bv. dierenwelzijn in de
  Brusselse verklaring), staat dat als bevinding bij de belofte, niet
  als opvulling. Stand na batch 3: **99 beloftes, alle 46
  regeringsleden hebben minstens één belofte** (50 van 50
  regeringsmandaten gedekt).
- **Tweede belofte voor de premier + statusemoji (zelfde ronde)**:
  premier De Wever kreeg een tweede, zwaardere belofte uit het
  federaal regeerakkoord (batch 3, nr. 78): de belastingdrukregel —
  "De totale begrotingsinspanning gebeurt zonder verhoging van de
  belastingdruk … Deze regel blijft gerespecteerd gedurende de hele
  legislatuur" (hoofdstuk "Een nieuw evenwicht", onderdeel
  "Budgettair kader: beperkt nieuw beleid", p. 8), status
  "aangekondigd". De begrotings- en defensiecijfers uit datzelfde
  akkoord stonden al in batch 1 bij de vakministers en zijn niet
  dubbel opgenomen. Stand: **100 beloftes**. Daarnaast staat nu bij
  elk statuslabel een eenvoudige emoji, strikt en automatisch
  afgeleid van het gestaafde label zelf (`status_emoji()` in
  `build.py`, dus nooit een redactieoordeel): 👍🏻 bij een status die
  met "uitgevoerd" begint, 👎🏻 bij "niet uitgevoerd" of "niet
  nagekomen", en ⏳ bij elke status zonder vastgestelde uitkomst
  (aangekondigd, in uitvoering, uitgesteld). De emoji staat op de
  profielkaarten en op de beloftesoverzichtspagina, in alle talen
  (de emoji is taalneutraal; de statustekst blijft zoals gestaafd).
  De betekenis staat in de legenda bovenaan de beloftespagina
  (sleutel `status_emoji_note`) en in de methodologie, sectie
  "Beloftes en statussen" (versielogboek 1.4). Telling bij invoering:
  10× 👍🏻, 3× 👎🏻, 87× ⏳.

## Mandaatregel op elk profiel (29 december 2026)

Op vraag van de gebruiker ("Telkens wat ze doen, welk mandaat ze
uitvoeren … Met i en uitleg waarvoor ze dient") toont de kop van elk
profiel per mandaat een vaste regel **"Mandaat: <functie>"**, gevolgd
door de regering of assemblee als link en het kampetiket waar dat
bestaat. De functietekst is de `role` uit de people-data, ongewijzigd
overgenomen. Naast de regel staat dezelfde CSS-only info-"i" als bij
de kerncijfers (`info_details()`, variant `right`, als eerste element
van het mandaatitem zodat het paneel in de stroom openklapt), met een
feitelijke, neutrale uitleg van wat dat mandaattype inhoudt en
waarvoor het dient — nooit een oordeel over de persoon.

Het mandaattype wordt in `build.py` afgeleid door `mandate_type()`:
uitsluitend uit de overheidslaag (Kamer → `kamerlid`, Vlaams
Parlement → `vlaams_volksvertegenwoordiger`) en de Nederlandse
role-tekst (eerste minister, vice-eersteminister, minister-president,
viceminister-president in alle schrijfwijzen, gewestelijk
staatssecretaris, minister). Een rol die in geen type past, laat de
bouw falen in plaats van een profiel zonder uitleg op te leveren.
Teksten: sleutel `mandate_label` en `mandate_info_<type>` in
`data/i18n.json`, in vier talen. Verdeling bij invoering (324
mandaten van 320 personen): 1 eerste minister, 5
vice-eersteministers, 5 minister-presidenten, 8
viceminister-presidenten, 28 ministers, 3 gewestelijke
staatssecretarissen, 150 Kamerleden en 124 Vlaamse
volksvertegenwoordigers. Geverifieerd: alle 320 profielen hebben in
NL en FR per mandaat de regel met de functietekst uit de data plus
het juiste uitlegpaneel; 1.424 pagina's, 0 gebroken interne links.

## Portretfoto's (`data/photos.json`, `assets/people/`)

Elke persoon heeft op het profiel een groot afgerond portret en op de
overzichtskaarten een kleine ronde avatar. Daarvoor geldt één harde
regel: **alleen echte foto's van de persoon zelf, nooit een gegenereerd
of verzonnen gezicht.**

- Bron is uitsluitend het Wikidata/Wikipedia-hoofdbeeld van die persoon
  (P18, of het hoofdbeeld van het Wikipedia-artikel als P18 ontbreekt),
  opgehaald met `fetch_photos.py`. Identiteit wordt geverifieerd vóór
  opname: exacte naamsovereenkomst plus politicus én een Belgische band
  op het Wikidata-item (beroep/beschrijving/nationaliteit/mandaat). Bij
  twijfel over identiteit of bruikbaarheid (bv. een groepsfoto waarop de
  persoon niet duidelijk het onderwerp is): geen foto.
- `data/photos.json` legt per foto vast: bestand, Commons-bronpagina,
  fotograaf/auteur (`credit`), licentie en Wikidata-id. Op het profiel
  staat de bronvermelding onder de foto; de bestanden staan lokaal in
  `assets/people/` en worden door `build.py` mee naar `dist/` gekopieerd.
- Waar geen bruikbare echte foto bestaat, rendert de site een monogram:
  de initialen van de persoon in geel op bijna-zwart met een rode
  onderrand (de Belgische kleuren).
- Stand 29 december 2026, na drie ophaalpassen met dezelfde strenge
  regels: **192 van de 320 personen hebben een echte foto, 128 hebben
  een monogram.** Voor de 128 bestaat er op Wikidata/Wikipedia eenvoudig
  geen hoofdbeeld van de persoon zelf; dat is een bronnengat, geen
  keuze om foto's weg te laten.

## Stemgedraglaag (`data/stemgedrag.json`)

- Gegenereerd door `parse_stemgedrag.py` (Kamer: downloadt de CRIV-bijlagen
  en parseert de namenlijsten, vereist `pdftotext`; Vlaams Parlement: de
  namenlijsten van de dossierpagina's zijn in het script overgeschreven).
  De leesbare dataset met dekking en verificatie staat in
  `../files/dataset-stemgedrag.md`.
- Alleen naamstemmingen met een door de assemblee zelf gepubliceerde
  namenlijst per lid. Elke lijst is naam per naam nageteld tegen de
  gedrukte uitslag; stemmingen bij zitten en opstaan of handopsteking
  hebben geen uitslag per lid en staan er niet in. Formulering is
  neutraal: de site toont waar iemand voor of tegen stemde en
  kwalificeert niets als "tegengehouden" of "geblokkeerd".
- Dekking bij de lancering (29 december 2026): Kamer 17 naamstemmingen
  (PLEN 030 van 6 februari 2025, PLEN 072 van 13 november 2025, PLEN 079
  van 28 november 2025) en Vlaams Parlement 3 eindstemmingen (plenaire
  vergadering van 2 december 2026, stukken 1033, 1038 en 1044). De
  volledige dekkingsverklaring met de gaten (Kamer PLEN 081, PLEN 089 en
  PLEN 151; Vlaams stuk 983) staat in de data zelf (`coverage` per
  assemblee, vier talen) en wordt op de assembleepagina's getoond.
- Kamer: 2.424 namen in de lijsten, 2.370 gematcht aan een profiel. Zeven
  personen uit de bijlagen hebben geen profiel (ze staan niet in de
  ledenlijst waarmee de site is opgebouwd): Alexander De Croo, Petra
  De Sutter, Simon Dethier, Jeroen Soete, Joris Vandenbroucke, Tinne
  Van der Straeten en Paul Van Tigchelt. Hun stemmen zitten in de
  officiële uitslagen (`result` per stemming) maar in geen profiel;
  daardoor kan de som over de profielen lager liggen dan de uitslag.
  Vlaams Parlement: alle 318 namen gematcht.
- Weergave: blok "Stemgedrag" op elk parlementsprofiel (totalen, eigen
  stem per stemming met chip voor/tegen/onthouding, uitslag en bronlink;
  leden zonder verwerkte stem krijgen de nulmeting met uitleg) en een
  overzichtsblok op beide assembleepagina's (dekkingsverklaring,
  stemmingentabel en uitgebrachte stemmen per fractie, ingedeeld volgens
  de fractie zoals die vandaag op de site staat).

## Opnieuw bouwen

```
python3 parse_cumul.py      # alleen nodig na een wijziging in de cumul-dataset
python3 parse_stemgedrag.py # alleen nodig na een wijziging in de stemgedragbronnen
python3 build.py
```

Genereert `dist/` opnieuw (1.424 HTML-pagina's: 356 per taal) en print de
tellingen ter controle: 320 personen, 324 mandaten, 100 beloftes,
5 controverses, 1.381 shopcatalogusregels.
De parlementslaag (Kamer 150 + Vlaams Parlement 124, toegevoegd op
29 december 2026) zit in `data/people-kamer.json` en
`data/people-vlaamsparlement.json`; de generator leest alle `people-*.json`
automatisch in via de bestaande glob. De twee assemblees staan als records
met `type: "assemblee"` in `governments.json` en hun pakketten in
`packages.json`; in `build.py` hebben alleen `render_package` en
`member_key_figure` een tak voor `kamer`/`vlaamsparlement` gekregen.
Totalen, percentages en burgerkant-omrekeningen in `pages.json` zijn met de
parlementslaag opnieuw berekend (persoonlijke pakketten samen € 47.716.280,10;
alles samen € 160.731.641,52; 0,062% van de OESO-opbrengst 2024).

**Partijknoppen en partijpagina's (bijsturing gebruiker, 29 december 2026).**
De assembleepagina's tonen geen lange ledenlijst meer, maar per partij één
knop/kaart met partijnaam, aantal zetels, kampetiket (meerderheid/oppositie)
en het partijtotaal. Dat totaal is de som van de persoonlijke pakketten van
alle leden van die partij in die assemblee (zetels × € 147.958,15, het
uniforme pakket per parlementslid) en staat ook bovenaan de partijpagina,
met de vermenigvuldiging erbij. De partijtotalen tellen per assemblee exact
op tot het assembleetotaal (Kamer € 22.193.722,50; Vlaams Parlement
€ 18.346.810,60). Knopvolgorde: meerderheidspartijen eerst, dan
oppositiepartijen, binnen elk blok van groot naar klein naar zetels. Elke
knop leidt naar een eigen partijpagina per assemblee
(`regeringen/<assemblee>/<partij>.html`, bv. `regeringen/kamer/cdv.html`;
een partij in beide assemblees heeft dus twee pagina's) met bovenaan
partijnaam, zetels, kamp en partijtotaal, en daaronder de bestaande
ledenkaarten van die partij, alfabetisch op familienaam. Onafhankelijke
leden staan samen op de pagina `onafhankelijk.html`. In `build.py`:
`party_groups()`, `party_total()`, `party_path()`/`party_slug()` en
`build_party_page()`; de ledenkaart zelf is ongewijzigd en gedeeld via
`member_card()`. Methodologie-versielogboek: v1.6.

**Volgorde op de assembleepagina's (gebruiker, 29 december 2026).** Op de
Kamer- en Vlaams-Parlementpagina's staan de partijblokken bovenaan de
inhoud, direct onder paginatitel, intro en statistiekregel, omdat dat is
wat bezoekers zoeken; alle verklarende tekst (scope-note over de
beloftescore, het stemgedragsoverzicht, de totalen en de inhoudsblokken)
schuift integraal onder de partijblokken. Alleen de volgorde is anders,
geen inhoud of cijfer is gewijzigd. In `build.py`: `party_cards_html()`,
door `build_government()` voor assemblees meteen na de kop aangeroepen.

**Partijkleuren en -logo's (gebruiker, 29 december 2026).** Elk partijblok
op de assembleepagina's en de kop van elke partijpagina dragen de
huiskleur van de partij als smalle strook bovenaan plus rechts het echte
partijlogo (bescheiden formaat). Kleuren en logo's staan centraal in
`data/parties.json` (sleutel = partijnaam zoals in de people-data), zodat
productie en testsite dezelfde waarden gebruiken. Logo's zijn uitsluitend
echte partijlogo's van Wikimedia Commons (publiek domein of CC0), lokaal
in `assets/parties/`, met bronpagina en licentie in `parties.json` en een
bronvermelding onder de kop van de partijpagina. Vlaams Belang (donkerder
geel `#E9B000` met zwarte omlijning van de strook) is zo visueel te
onderscheiden van N-VA (geel `#FFCD00`). Team Fouad Ahidar heeft geen vrij
logo op Commons en krijgt een lettertegel "TFA" in een neutrale kleur;
Onafhankelijk krijgt bewust geen logo of tegel, alleen de grijze strook.
Er wordt nooit een logo verzonnen of nagetekend. In `build.py`:
`party_info()`, `party_visual_html()`, `party_logo_credit_html()`.

## Rapport op maat (shop, gebruiker 29 december 2026)

Bezoekers stellen zelf een rapport samen uit de blokken van de site en
kopen zo het gemak van de bundel; alle inhoud blijft gratis op de site
staan. De functie bestond eerst als prototype in de testsite en is op vraag
van de gebruiker naar de productiesite verhuisd, als shop met winkelmandje.

- **Prijsmodel (door de gebruiker beslist).** Compact stuk € 0,25
  (dienststwagenblokken en belofteskaarten), uitgebreid stuk € 0,49 (pakket,
  kabinet, nevenmandaten, stemgedrag, controverses), minimum € 4,95 en
  maximum € 19,95 per rapport. "Volledige profiel" kost de som van de
  blokprijzen van die persoon en sluit losse blokken van dezelfde persoon
  uit (en omgekeerd). Alle prijzen staan in centen in `build.py`
  (`SHOP_PRICE_CENTS`, `SHOP_MIN_CENTS`, `SHOP_MAX_CENTS`); de
  prijsopbouw op de shoppagina en in het rapport past de minimum- en
  maximumregel toe.
- **Grens van 40 stukken per rapport (door de gebruiker beslist,
  29 december 2026, mede om copycats af te remmen).** Harde grens in
  `build.py` (`SHOP_MAX_PIECES`) en in de catalogus (`max_pieces`).
  Telregel: elk los blok telt als 1 stuk; een "volledig profiel" telt als
  het aantal blokken dat erin zit (de catalogus draagt per regel een
  `pieces`-veld; shop.js krijgt dezelfde telling per slug mee als
  `FULLPIECES`, omdat de catalogus op de profielpagina's niet laadt). De
  mandteller en de prijsopbouw op de shoppagina tonen de stand als
  "x / 40 stukken". Een vinkje dat de selectie boven de grens zou brengen,
  wordt geweigerd met een melding ("maximum bereikt, maak een tweede
  rapport"); een bestaande selectie boven de grens wordt nooit stilletjes
  gewist, maar het voorbeeldrapport wordt pas gegenereerd als de selectie
  weer binnen de grens valt. De grens en de telregel staan ook uitgelegd
  op de shoppagina en in de methodologie (sectie "Rapport op maat",
  versielogboek v1.8). Verificatie (29 december 2026): herbouw met 1.424
  pagina's en 0 gebroken interne links; de grenslogica is in Node met een
  gestubde DOM tegen de echte shop.js en catalogus getest (26 controles
  geslaagd: 39 + 1 los blok mag erbij, 39 + een volledig profiel van 5
  wordt geweigerd met melding, een volledig profiel van 3 telt als 3
  stukken aan de grens, prijsopbouw minimum/normaal/maximum ongewijzigd,
  en een bestaande selectie van 41 stukken blijft bewaard maar levert pas
  weer een rapport op binnen de grens). Er bestaat geen profiel met
  precies 4 blokken (de tellingen zijn 3, 5, 6 en 7), dus de grens is aan
  weerszijden getest met de echte profielen van 3 en 5 blokken.
- **Betalen is nog niet actief.** De betaalknop op de shoppagina is
  zichtbaar maar uitgeschakeld, met die vermelding erbij. Stripe en de
  overstap naar Vercel Pro komen in een latere ronde; selectie, mandje en
  voorbeeldrapport werken nu al volledig in een gewone browser.
- **Techniek.** `build.py` rendert de profielblokken één keer
  (`profile_sections()`) en gebruikt ze dubbel: op de profielpagina, met een
  aanvinkbalkje "In mijn rapport" erboven (`shop_pick_html()`), en in de
  shopdata. Per persoon en taal schrijft de bouw
  `dist/assets/shop/<taal>/<slug>.json` (per blok titel, formaat, prijs en
  de volledige inhoud; relatieve links zijn met `reroot_html()` herschreven
  naar de rapportpagina aan de taalwortel). Eén taal-onafhankelijke
  catalogus `dist/assets/shop/catalog.json` (1.381 regels: 1.061 blokken +
  320 volledige profielen, titels in vier talen) voedt het mandje. Blok-ID's
  zijn taal-onafhankelijk (`<slug>:<blok>`), dus een selectie in het
  Nederlands telt ook in het Frans. De shopdata weegt samen ± 14,4 MB
  (1.280 JSON-bestanden); `shop.js` zelf is 12,2 KB.
- **Selectie en privacy.** De selectie staat uitsluitend in de
  `localStorage` van de bezoeker (sleutel `wkdp-cart-v1`, een geordende
  lijst van blok-ID's), blijft dus staan tijdens het navigeren en bij een
  later bezoek, en wordt nooit naar een server gestuurd. Zonder
  localStorage (bv. strikte privacymodus) werkt de selectie alleen binnen
  de sessie niet pagina-overschrijdend. Er is geen tracking.
- **Het enige script.** `assets/shop.js` (door `build.py` gegenereerd uit
  `SHOP_JS_TEMPLATE`, met de vertalingen uit `i18n.json` erin) laadt alleen
  op de profielpagina's, `rapport.html` en `voorbeeldrapport.html`; alle
  andere pagina's blijven scriptvrij. De CSP in `vercel.json` is daarom van
  `script-src 'none'` naar `script-src 'self'` gegaan: alleen scripts van
  de eigen oorsprong mogen draaien, nog steeds geen enkel script van
  derden. Het mandicoon staat in de navigatie van elke pagina; de
  live teller erop wordt bijgewerkt op de pagina's waar het script laadt
  en blijft elders verborgen (nooit een fout aantal). Deze uitzondering
  staat ook in de methodologie op de site zelf (sectie "Rapport op maat",
  versielogboek v1.7).
- **Voorbeeldrapport.** `voorbeeldrapport.html` stelt in de browser het
  rapport samen: voorblad (titel, datum, prototypemelding), inhoudsopgave
  in de gekozen volgorde, elk blok volledig met bronnen en peildatums, en
  achteraan de prijsopbouw per stuk. "Volledige profiel" klapt daar uit tot
  alle blokken van die persoon in profielvolgorde. De pagina is printbaar
  (printknop; de print-CSS verbergt navigatie, voettekst en vinkjes).
- **Verificatie (29 december 2026).** 1.424 pagina's, 30.356 interne links
  gecontroleerd, 0 gebroken; shop.js op exact 1.288 bedoelde pagina's en op
  0 andere; mandicoon op alle pagina's; 5.524 vinkjes op 1.280
  profielpagina's, elk met het juiste formaat en de juiste prijs; alle
  1.516 relatieve links in de rapportblokken opgelost vanuit de
  rapportpagina in de vier talen. Het script is functioneel getest in Node
  met een gestubde DOM (32 controles): vinkjes en de wisselwerking met
  "volledige profiel", de mandteller, verwijderen en leegmaken, de
  prijsopbouw in drie gevallen (alleen minimum: € 0,25 → € 4,95; normaal:
  € 5,90 → € 5,90; boven maximum: € 20,09 → € 19,95) en de rapportopbouw in
  NL en FR.

## Beschermlaag tegen kopiëren (gebruiker, 29 december 2026)

Drie delen, samen methodologie **v1.9**:

1. **`robots.txt`** — `build.py` schrijft bij elke bouw een `robots.txt` in
   de wortel van `dist/` (constante `AI_CRAWLERS` en functie `robots_txt()`
   in `build.py`). De bekende AI-crawlers en AI-assistentbots (GPTBot,
   ChatGPT-User, OAI-SearchBot, ClaudeBot, Claude-User, anthropic-ai, CCBot,
   Google-Extended, PerplexityBot, Perplexity-User, Bytespider, cohere-ai,
   Meta-ExternalAgent, Meta-ExternalFetcher, Applebot-Extended, Amazonbot,
   Diffbot, YouBot, MistralAI-User, Timpibot) krijgen expliciet
   `Disallow: /` voor de hele site. Gewone zoekmachines blijven welkom via
   `User-agent: *` met `Allow: /` — bewust geen algemene blokkade, de site
   moet vindbaar blijven. Een commentaarregel in het bestand vermeldt dat de
   inhoud beschermd is en verwijst voor hergebruik naar het meldadres
   (melding@watkostdepolitiek.be). Eerlijke grens: robots.txt houdt alleen
   bots tegen die zich eraan houden.
2. **Voettekstregel op elke pagina** — i18n-sleutel `footer_rights`, in de
   `layout()`-voettekst onder `footer_note`, in vier talen: de teksten en de
   samenstelling van de gegevensverzameling zijn beschermd (auteursrecht en
   databankenrecht); overname van de verzameling als geheel of van een
   substantieel deel mag niet zonder toestemming. Er worden bewust géén
   rechten geclaimd op de kale feiten: die blijven vrij te citeren, met
   bronvermelding en een link.
3. **Sectie "Hergebruik en voorwaarden"** in `data/methodology.json` (laatste
   sectie, vóór het versielogboek), in vier talen: wat wel mag (citeren met
   bron en link, eigen gebruik), wat niet mag (de verzameling geheel of
   grotendeels overnemen, systematisch uitlezen om een concurrerend overzicht
   te bouwen, rapporten verder verspreiden) en bij twijfel contact opnemen.
   Leesbare, niet-dreigende toon.

## Na het mandaat (`data/namandaat.json`, gebruiker 29 december 2026)

Eigen sectie `na-het-mandaat.html` (in de navigatie, na "De burgerkant"),
methodologie **v2.0**. Inhoud uitsluitend uit de onderzoeksdataset
`files/dataset-na-het-mandaat.md`; er is niets bijverzonnen en de
aardlabels van de dataset staan als chip bij elk blok (i18n-sleutels
`nm_kind_*`: hard cijfer, formule, persberekening, officieel document via
de pers, zelf bekendgemaakt, partijberekening als schatting/ondergrens,
niet publiek). Tegenstrijdigheden staan naast elkaar in cursieve noten
(onder meer de uitspraak in de zaak-Bracke: REA Antwerpen, 10 oktober
2025, tegenover VRT "rechtbank van Turnhout"; en de drie maandbedragen
van De Croo's extra).

- **Uittredingsvergoeding:** de regels voor de Kamer (min. 4, max. 12
  maanden à € 11.640,56), het Vlaams Parlement (oud max. 24 maanden,
  vanaf 2027 max. 12 maanden / € 107.888) en ministers (geen eigen
  stelsel; protocol van 3 februari 2003), het Brusselse praktijkcijfer
  (€ 9.937,35/maand, parlementair antwoord 2021) en de verkiezingstotalen
  naast elkaar (De Tijd ± € 22 mln in 2019 en € 20,1 mln in 2024;
  HLN € 11,5 mln effectieve aanvragen, alleen Kamer).
- **Pensioen:** de opbouwformule (× 75% × breuk /240, /432, /540;
  maximum € 7.097,91/maand), de plafonds-Wijninckx (€ 7.813,40 in
  december 2022, € 8.291,60 in februari 2025), de afgeschafte bonus van
  20% met de vonnissen van oktober 2025 en 1 juli 2026, de
  Arizona-wijzigingen (programmawet 18 juli 2025) en de jaarrekeningen
  van de pensioenkassen (federaal € 24.120.984 uitbetaald in 2024;
  Vlaamse voorziening € 194.612.867 in 2025).
- **Wat niet publiek is:** apart blok (scope-stijl) dat uitdrukkelijk
  zegt dat individuele pensioenbedragen nergens worden gepubliceerd en
  waarom (private pensioenkassen-vzw's van de assemblees, Federale
  Pensioendienst niet bevoegd, AVG, geen publicatieplicht).
- **Uitzonderingen als dossiers:** Bracke (extra ± € 3.000/maand,
  € 126.015 totaal, vonnis oktober 2025; zijn totale pensioen onbekend),
  de vijf ex-Kamervoorzitters uit de Bureaunota via HLN (samen
  € 1.294.049), De Croo's eigen interviewuitspraken en de EU-cumul van
  Michel, Busquin en Reynders als PVDA-berekening en ondergrens
  gelabeld; voor Verhofstadt, Van Rompuy, De Gucht en Bourgeois bestaat
  geen bedrag.
- **Totalen:** het hoofdtotaal op start- en totaalpagina is niet
  gewijzigd (telt alleen huidige mandatarissen). De pensioenkastotalen
  staan alleen in deze laag; op de totaalpagina en de startpagina staat
  een apart gelabeld blok met het federale uitbetalingscijfer 2024 en
  een verwijzing naar de nieuwe pagina.
- **Bronnen:** de dataset citeert tekstueel (document, datum, kanaal);
  `nm_sources_html()` linkt alleen waar een URL in de data staat en
  verzint er geen bij.

## Koningshuis (`data/koningshuis.json`, gebruiker 29 december 2026)

Eigen sectie `koningshuis.html` plus een profielpagina per
dotatiegerechtigde (`koningshuis/filip.html`, `albert-ii.html`,
`astrid.html`, `laurent.html`), in de navigatie als knop "Koningshuis"
direct na "Vlaams Parlement", methodologie **v2.1**. Inhoud uitsluitend
uit de onderzoeksdataset `files/dataset-koningshuis.md`; er is niets
bijverzonnen en niets uit de "bewust geschrapt"-lijst van de dataset
overgenomen.

- **Verscherpte regel van de gebruiker:** "geen roddelpagina maar een
  harde factcheckerpagina". Roddelpers, societybladen, commerciële
  vermogensschattingen en partijcommunicatie zijn volledig uitgesloten
  als bron. Elk cijfer draagt de status van de dataset: **dubbel
  gecontroleerd** (groene chip, de gewone projectstandaard) of **NIET
  dubbel gecontroleerd** (opvallende amberkleurige `warn-badge` bij het
  cijfer zelf, amberkleurig kader rond het blok, plus een algemene
  waarschuwingsbalk `warn-bar` bovenaan de overzichtspagina, opnieuw
  boven de delen "Kosten" en "Bezittingen", en bovenaan elk profiel dat
  zulke cijfers bevat — alleen het profiel van prinses Astrid heeft er
  geen, omdat daar niets onder de waarschuwing valt).
- **Per lid:** basisbedrag (wetten van 27 november 2013), bedragen 2025
  en 2026 met uitsplitsing bezoldiging/werking, wettelijke basis.
  Koning Filip heeft als enige ook een NIET-bedrag (civiele lijst 2014,
  één bron). Voor Mathilde, Paola en Elisabeth staat uitdrukkelijk dat
  zij geen eigen dotatie hebben; het circulerende bedrag van ± € 920.000
  voor Elisabeth wordt als onjuist weerlegd (geen wettelijke grondslag).
- **Totalen alleen gesplitst:** dubbel gecontroleerd deel € 17.193.000
  (begroting 2025; voor 2026 € 17.621.000 als eigen optelling) apart van
  het niet-dubbel-gecontroleerde programma-30/6-totaal € 26.382.000.
  Er wordt nergens een samengesteld monarchietotaal getoond. Het
  hoofdtotaal van de site is niet gewijzigd.
- **Kosten:** VDKP-reeks 2020–2024 dubbel gecontroleerd (2024:
  € 20.925.030, werkelijke kosten); Regie-, Defensie- en andere
  departementale bedragen uit programma 30/6 telkens NIET (één bron);
  gevelrenovatie Koninklijk Paleis (± € 6 mln) dubbel; VIP-vloot alleen
  als context, nooit als koninklijke kost; historische schattingen
  (Matthijs; Senaatsvoorstel 2010) NIET en naast elkaar.
- **Bezittingen:** alleen wat de dataset als gedocumenteerd bestempelt
  (bestaan Châteauneuf-de-Grasse en ALPA-eigendom dubbel; prijzen NIET;
  Fons Pereos dubbel, bedrag niet publiek; GRECT-netwerk dubbel, de
  aandeelhoudersketen NIET met beide lezingen naast elkaar). Apart
  scope-blok: het privévermogen van elk lid is **niet publiek** — er
  bestaat voor het koningshuis geen mandaten- of vermogensaangifte
  (lacune in de wet van 2 mei 1995).
- **Belastingen:** personenbelasting op het bezoldigingsdeel van de
  dotaties sinds 2014 (dubbel); geen personenbelasting op de civiele
  lijst (dubbel); de erfbelastingvrijstelling is Nederlands recht
  (art. 40 NL-Grondwet), niet Belgisch (dubbel, als correctie).

## Lanceerlijst (door de gebruiker zelf te doen)

1. **GitHub-repository aanmaken** (bv. `watkostdepolitiek-website`) en de map
   `website/` erin zetten, inclusief `dist/` (zo is er geen bouwstap op de
   server nodig; wie liever op Vercel bouwt, zet als Build Command
   `python3 build.py`).
2. **Vercel-project aanmaken op het eigen gratis Hobby-plan**: "Add New →
   Project", de GitHub-repo importeren. Instellingen: Framework Preset =
   **Other**, Output Directory = **`dist`**, Build Command leeg laten.
   `vercel.json` in de repo regelt outputmap en headers automatisch.
   Niets in de bouw verwijst naar dit account; overzetten kan later altijd.
3. **Domein koppelen in Vercel**: Project → Settings → Domains →
   `watkostdepolitiek.be` en `www.watkostdepolitiek.be` toevoegen. Vercel
   toont dan dezelfde records als hieronder; controleer ze daar nog eens.
4. **DNS-records zetten bij Combell** (het domein is daar op 28 december 2026
   geregistreerd; DNS blijft bij Combell — alleen deze records wijzen naar
   Vercel). In het Combell-paneel → domein → DNS-beheer:
   - **A-record** voor het kale domein (host `@` of leeg): waarde
     **`76.76.21.21`** (het vaste Vercel-IP voor apex-domeinen).
   - **CNAME-record** voor host **`www`**: waarde **`cname.vercel-dns.com`**.
   - Bestaande A- of AAAA-records voor het kale domein en `www` die hiermee
     conflicteren, verwijderen (bv. een standaard Combell-parkeerrecord).
   - **Mailrecords (MX, SPF/TXT) en DNSSEC bij Combell ongemoeid laten**;
     de registrar lock en automatische verlenging ook aan laten staan.
   - Voorwaarde: de **DNS Belgium-verificatie** van het domein moet rond
     zijn, anders gaan DNS-wijzigingen niet live.
   - Daarna in Vercel controleren dat beide domeinen "Valid Configuration"
     tonen; het HTTPS-certificaat wordt automatisch uitgereikt.
5. **Hobby-plan is formeel niet-commercieel.** Zodra de betaallaag
   (verkoopbare dossiers, abonnementen) via de site verkoopt, is een
   **upgrade naar Vercel Pro** nodig.
6. **Overdrachtsroute voor later:** start op het eigen Hobby-plan. Wordt het
   betaalde team van de collega nodig, dan kan het project met Vercels
   **Transfer Project** (Project → Settings → General → Transfer) naar dat
   team worden overgezet; domein en DNS bij Combell blijven gewoon staan,
   alleen de DNS-verificatie in het nieuwe team even opnieuw bevestigen.
7. **Nog te beslissen:** het definitieve meldadres voor de foutmeldknop
   (nu placeholder `melding@watkostdepolitiek.be` in `build.py`).

Niets uit deze map is live gepubliceerd; de testruimte
(artifact `watkostdepolitiek-be`) is ongewijzigd.

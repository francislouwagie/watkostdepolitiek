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
    people-*.json     46 personen, 50 mandaten, pakketten en kabinetsblokken
    packages.json     de persoonlijke pakketten per regering, met bronnen
    governments.json  de zes regeringen: intro's, totalen, regeringsblokken
    pages.json        totaaloverzicht, burgerkant, gouden blokjes (4 talen)
    i18n.json         alle UI-teksten in NL/FR/DE/EN
    methodology.json  methodologie en versielogboek (4 talen)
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
  formulieren of dataopslag; de meldknop per pagina is een `mailto:` naar
  `melding@watkostdepolitiek.be` — **placeholder, definitief adres nog te
  bepalen**. `vercel.json` zet beveiligingsheaders (o.a. CSP zonder scripts,
  X-Frame-Options DENY). Wijzigingen aan cijfers lopen alleen via `data/`
  en een nieuwe bouw, zodat de Git-geschiedenis de versiehistoriek is.

## Opnieuw bouwen

```
python3 build.py
```

Genereert `dist/` opnieuw (228 HTML-pagina's: 57 per taal) en print de
tellingen ter controle: 46 personen, 50 mandaten, 22 beloftes, 5 controverses.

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

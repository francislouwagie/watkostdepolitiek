/* WatKostDePolitiek.be — "Rapport op maat".
   Het enige script van de site; het laadt alleen op de profielpagina's,
   de shoppagina (rapport.html) en de voorbeeldrapportpagina.
   De selectie staat uitsluitend in de browser van de bezoeker
   (localStorage, sleutel "wkdp-cart-v1") en gaat nooit naar een server.
   Betalen is nog niet actief (prototype). */
(function () {
  "use strict";
  var STR = {"nl": {"nav_shop": "Rapport op maat", "shop_empty": "Je mandje is nog leeg. Vink op een profiel een blok aan om te beginnen.", "shop_subtotal": "Subtotaal", "shop_total": "Totaal", "shop_min_note": "Minimum van € 4,95 per rapport toegepast", "shop_max_note": "Maximum van € 19,95 per rapport toegepast", "shop_remove": "Verwijder", "shop_size_compact": "Compact stuk", "shop_size_extended": "Uitgebreid stuk", "shop_full_profile": "Volledige profiel", "shop_pieces_label": "Stukken", "shop_pieces_word": "stukken", "shop_limit_note": "Het maximum van 40 stukken per rapport is bereikt. Wie meer wil, maakt een tweede rapport.", "report_toc": "Inhoud", "report_prices": "Prijsopbouw", "report_prototype": "Voorbeeldrapport — prototype, nog niet betaald", "report_empty": "Er is nog geen selectie. Ga naar een profiel en vink de blokken aan die je in je rapport wil.", "report_generated": "Samengesteld op"}, "fr": {"nav_shop": "Rapport sur mesure", "shop_empty": "Votre panier est encore vide. Cochez un bloc sur un profil pour commencer.", "shop_subtotal": "Sous-total", "shop_total": "Total", "shop_min_note": "Minimum de 4,95 € par rapport appliqué", "shop_max_note": "Maximum de 19,95 € par rapport appliqué", "shop_remove": "Retirer", "shop_size_compact": "Pièce compacte", "shop_size_extended": "Pièce détaillée", "shop_full_profile": "Profil complet", "shop_pieces_label": "Éléments", "shop_pieces_word": "éléments", "shop_limit_note": "Le maximum de 40 éléments par rapport est atteint. Si vous en voulez davantage, créez un deuxième rapport.", "report_toc": "Contenu", "report_prices": "Détail du prix", "report_prototype": "Rapport d'exemple — prototype, non payé", "report_empty": "Aucune sélection pour le moment. Allez sur un profil et cochez les blocs que vous voulez dans votre rapport.", "report_generated": "Composé le"}, "de": {"nav_shop": "Bericht nach Maß", "shop_empty": "Ihr Warenkorb ist noch leer. Haken Sie auf einem Profil einen Block an, um zu beginnen.", "shop_subtotal": "Zwischensumme", "shop_total": "Gesamt", "shop_min_note": "Minimum von 4,95 € pro Bericht angewendet", "shop_max_note": "Maximum von 19,95 € pro Bericht angewendet", "shop_remove": "Entfernen", "shop_size_compact": "Kompaktes Stück", "shop_size_extended": "Ausführliches Stück", "shop_full_profile": "Vollständiges Profil", "shop_pieces_label": "Stücke", "shop_pieces_word": "Stücke", "shop_limit_note": "Das Maximum von 40 Stücken pro Bericht ist erreicht. Wer mehr möchte, erstellt einen zweiten Bericht.", "report_toc": "Inhalt", "report_prices": "Preisaufstellung", "report_prototype": "Beispielbericht — Prototyp, nicht bezahlt", "report_empty": "Noch keine Auswahl. Gehen Sie zu einem Profil und haken Sie die Blöcke an, die Sie in Ihrem Bericht wollen.", "report_generated": "Zusammengestellt am"}, "en": {"nav_shop": "Tailored report", "shop_empty": "Your cart is still empty. Tick a block on a profile to get started.", "shop_subtotal": "Subtotal", "shop_total": "Total", "shop_min_note": "Minimum of € 4.95 per report applied", "shop_max_note": "Maximum of € 19.95 per report applied", "shop_remove": "Remove", "shop_size_compact": "Compact item", "shop_size_extended": "Detailed item", "shop_full_profile": "Full profile", "shop_pieces_label": "Items", "shop_pieces_word": "items", "shop_limit_note": "The maximum of 40 items per report has been reached. If you want more, create a second report.", "report_toc": "Contents", "report_prices": "Price breakdown", "report_prototype": "Sample report — prototype, not paid", "report_empty": "No selection yet. Go to a profile and tick the blocks you want in your report.", "report_generated": "Compiled on"}};
  var FULLPIECES = {"totaaloverzicht": 5, "bijverdiensten": 3, "burgerkant": 4, "na-het-mandaat": 4, "koningshuis": 3, "koningshuis-filip": 2, "koningshuis-albert-ii": 2, "koningshuis-astrid": 2, "koningshuis-laurent": 2, "partijfinanciering": 2, "geld": 10, "regering-federaal": 4, "regering-vlaanderen": 4, "regering-wallonie": 4, "regering-brussel": 4, "regering-fwb": 4, "regering-dg": 4, "regering-kamer": 3, "regering-vlaamsparlement": 3, "regering-senaat": 3, "regering-waalsparlement": 3, "regering-brusselsparlement": 3, "regering-fwbparlement": 3, "regering-dgparlement": 2, "regering-europarlement": 2, "boris-dillies": 7, "elke-van-den-brandt": 5, "ahmed-laaouej": 5, "dirk-de-smedt": 5, "laurent-hublet": 5, "audrey-henry": 5, "ans-persoons": 5, "karine-lalieux": 5, "leila-agic": 2, "fouad-ahidar": 2, "mustapha-akouz": 2, "najima-el-arbaoui": 2, "loubna-azghoud": 2, "latifa-ait-baala": 2, "abdourahmane-balde": 2, "clementine-barzin": 2, "bruno-bauwens": 2, "imane-belguenani": 2, "sofia-bennani": 2, "stijn-bex": 2, "mathias-vanden-borre": 2, "amin-el-boujdaini": 2, "bob-de-brabandere": 2, "geoffroy-coomans-de-brachene": 2, "jan-busselen": 2, "kristela-bytyci": 2, "martin-casier": 2, "angelina-chan": 2, "bernard-clerfayt": 2, "louis-de-clippele": 2, "marie-cruysmans": 2, "aurelie-czekalski": 2, "francis-dagrin": 2, "benjamin-dalle": 2, "octave-daube": 2, "alain-deneef": 2, "elhadj-moussa-diallo": 2, "mihaela-drozd": 2, "ibrahim-donmez": 2, "isabelle-emmery": 2, "sven-gatz": 2, "marc-jean-ghyssels": 2, "aline-godfrin": 2, "gaetan-van-goidsenhoven": 2, "celia-groothedde": 2, "hanina-el-hamamouchi": 2, "sonja-hoylaerts": 2, "jamal-ikazban": 2, "cecile-jodogne": 2, "gladys-kazadi": 2, "zakia-khattabi": 2, "hasan-koyuncu": 2, "sadik-koksal": 2, "emel-kose": 2, "fadila-laanan": 2, "mounir-laarissi": 2, "stephanie-lange": 2, "ariane-de-lobkowicz": 2, "ismail-luahabi": 2, "emile-luhahi": 2, "ludivine-de-magnanville": 2, "danae-michaux-maimone": 2, "fabian-maingain": 2, "joelle-maison": 2, "bertin-mampaka-mankamba": 2, "alain-maron": 2, "soulaimane-el-mokadem": 2, "oliver-rittweger-de-moor": 2, "ilyas-mouani": 2, "kalvin-soiresse-njall": 2, "petya-obolensky": 2, "hennan-oflu": 2, "ilyas-el-omari": 2, "mohamed-ouriaghli": 2, "amelie-pans": 2, "marisol-revelo-paredes": 2, "jonathan-de-patoul": 2, "yannick-piquet": 2, "margaux-de-re": 2, "francoise-schepmans": 2, "matteo-segers": 2, "francoise-de-smedt": 2, "pascal-smet": 2, "lotte-stoops": 2, "farida-tahar": 2, "mehdi-talbi": 2, "sevket-temiz": 2, "barbara-trachte": 2, "cecile-vainsel": 2, "patricia-parga-vega": 2, "gilles-verstraeten": 2, "rudi-vervoort": 2, "manon-vidal": 2, "olivier-willocx": 2, "yusuf-yildiz": 2, "nadia-el-yousfi": 2, "anne-charlotte-d-ursel": 2, "oliver-paasch": 5, "jerome-franssen": 5, "gregor-freches": 5, "lydia-klinkenberg": 5, "elke-comoth": 2, "freddy-cremer": 2, "kathy-elsen": 2, "ewald-gangolf": 2, "jose-grommes": 2, "patrick-laschet": 2, "karin-messerich": 2, "liesa-scholzen": 2, "patricia-creutz-vilvoye": 2, "marcel-henn": 2, "stephanie-pauels": 2, "etienne-simar": 2, "lukas-teller": 2, "michael-balter": 2, "marco-hoffmann": 2, "elena-peters": 2, "diana-stiel": 2, "lothar-faymonville": 2, "bjorn-klinkenberg": 2, "charles-servaty": 2, "evelyn-jadin": 2, "gerhard-lofgen": 2, "frederik-wertz": 2, "fabienne-colling": 2, "andreas-jerusalem": 2, "gerolf-annemans": 2, "pascal-arimont": 2, "wouter-beke": 2, "barbara-bonte": 2, "marc-botenga": 2, "saskia-bricmont": 2, "benoit-cassart": 2, "estelle-ceulemans": 2, "olivier-chastel": 2, "elio-di-rupo": 2, "assita-kanko": 2, "rudi-kennes": 2, "sara-matthieu": 2, "liesbet-sommen": 2, "bruno-tobback": 2, "kathleen-van-brempt": 2, "tom-vandendriessche": 2, "kris-van-dijck": 2, "johan-van-overtveldt": 2, "hilde-vautmans": 2, "yvan-verougstraete": 2, "sophie-wilmes": 2, "bart-de-wever": 5, "jan-jambon": 5, "david-clarinval": 5, "maxime-prevot": 5, "frank-vandenbroucke": 5, "vincent-van-peteghem": 5, "theo-francken": 5, "anneleen-van-bossuyt": 5, "bernard-quintin": 5, "eleonore-simonet": 5, "mathieu-bihet": 5, "jean-luc-crucke": 5, "vanessa-matz": 5, "rob-beenders": 5, "annelies-verlinden": 6, "elisabeth-degryse": 5, "valerie-glatigny": 5, "stephanie-cortisse": 2, "ersel-kaynak": 2, "hajib-el-hajjaji": 2, "staf-aerts": 4, "meyrem-almaci": 4, "khalil-aouasti": 4, "daniel-bacquelaine": 4, "hugues-bayet": 4, "jeroen-bergers": 4, "jan-bertels": 4, "alexia-bertrand": 4, "kemal-bilmez": 4, "christophe-bombled": 4, "georges-louis-bouchez": 4, "nabil-boukili": 4, "katleen-bury": 4, "peter-buysrogge": 4, "ridouane-chahid": 4, "steven-coenegrachts": 4, "herve-cornillie": 4, "philippe-courard": 4, "dorien-cuylaerts": 4, "greet-daems": 4, "nele-daenen": 4, "frederic-daerden": 4, "roberto-d-amico": 4, "charlotte-deborsu": 4, "jean-marie-dedecker": 4, "ludivine-dedonder": 4, "irina-de-knop": 4, "catherine-delcourt": 4, "michel-de-maegd": 4, "eva-demesmaeker": 4, "franky-demon": 4, "kathleen-depoorter": 4, "ortwin-depoortere": 4, "pierre-yves-dermagne": 4, "peter-de-roover": 4, "caroline-desir": 4, "francois-de-smet": 4, "maaike-de-vreese": 4, "sophie-de-wit": 4, "kim-de-witte": 4, "christoph-d-haese": 4, "marijke-dillen": 4, "sandro-di-nunzio": 4, "xavier-dubois": 4, "denis-ducarme": 4, "anthony-dufrane": 4, "natalie-eggermont": 4, "achraf-el-yakhloufi": 4, "nawal-farih": 4, "gilles-foret": 4, "luc-frank": 4, "michael-freilich": 4, "katja-gabriels": 4, "jean-francois-gatelier": 4, "tine-gielis": 4, "frieda-gijbels": 4, "philippe-goffin": 4, "leentje-grillaert": 4, "youssef-handichi": 4, "isabelle-hansez": 4, "raoul-hedebouw": 4, "serge-hiligsmann": 4, "claire-hugon-lecharlier": 4, "britt-huybrechts": 4, "farah-jacquet": 4, "pierre-jadoul": 4, "dieter-keuten": 4, "pierre-kompany": 4, "christophe-lacroix": 4, "fatima-lamarti": 4, "annick-lambrecht": 4, "nahima-lanjri": 4, "stephane-lasseaux": 4, "dimitri-legasse": 4, "marc-lejeune": 4, "benoit-lutgen": 4, "paul-magnette": 4, "sammy-mahdi": 4, "rajae-maouane": 4, "julien-matagne": 4, "steven-mathei": 4, "sofie-merckx": 4, "peter-mertens": 4, "koen-metsu": 4, "brent-meuleman": 4, "marie-meunier": 4, "mathieu-michel": 4, "kurt-moons": 4, "nadia-moscufo": 4, "lydia-mutyebele-ngoi": 4, "nathalie-muylle": 4, "ismael-nuino": 4, "arthur-orlians": 4, "funda-oru": 4, "barbara-pas": 4, "lotte-peeters": 4, "benoit-piedboeuf": 4, "anne-pirson": 4, "annick-ponthier": 4, "patrick-prevot": 4, "carmen-ramlot": 4, "wouter-raskin": 4, "kurt-ravyts": 4, "florence-reuter": 4, "julien-ribaudo": 4, "axel-ronse": 4, "darya-safai": 4, "jessy-salenbien": 4, "ellen-samyn": 4, "sarah-schlitz": 4, "vincent-scourneau": 4, "oskar-seuntjens": 4, "dominiek-sneppe": 4, "werner-somers": 4, "niels-tas": 4, "julie-taton": 4, "sophie-themont": 4, "eric-thiebaut": 4, "robin-tonniau": 4, "aurore-tourneur": 4, "frank-troosters": 4, "lieve-truyman": 4, "francesca-van-belleghem": 4, "dieter-vanbesien": 4, "victoria-vandeberg": 4, "matti-vandemaele": 4, "annik-van-den-bosch": 4, "koen-van-den-heuvel": 4, "steven-vandeput": 4, "wim-van-der-donckt": 4, "kjell-vander-elst": 4, "stefaan-van-hecke": 4, "alexander-van-hoecke": 4, "els-van-hoof": 4, "phaedra-van-keymolen": 4, "reccino-van-lommel": 4, "jeroen-van-lysebettens": 4, "vincent-van-quickenborne": 4, "katrijn-van-riet": 4, "anja-vanrobaeys": 4, "sam-van-rooy": 4, "kristien-van-vaerenbergh": 4, "kristien-verbelen": 4, "lode-vereeck": 4, "charlotte-verkeyn": 4, "wouter-vermeersch": 4, "axel-weydts": 4, "bert-wollants": 4, "ayse-yigit": 4, "alain-yzermans": 4, "fatima-ahallouch": 2, "an-capoen": 2, "allessia-claes": 2, "antonio-cocciolo": 2, "bianca-debaets": 2, "goedele-liekens": 2, "mauro-michielsen": 2, "marie-claire-mvumbi": 2, "viviane-teitelbaum": 2, "hans-verreyt": 2, "hannes-anaf": 4, "michiel-awouters": 4, "roosmarijn-beckers": 4, "simon-bekaert": 4, "fourat-ben-chikha": 4, "adeline-blancquaert": 4, "hans-bonte": 4, "robrecht-bothuyne": 4, "inge-brocken": 4, "filip-brusselmans": 4, "gilles-bultinck": 4, "debby-burssens": 4, "yves-buysse": 4, "kim-buyst": 4, "jurgen-callaerts": 4, "an-christiaens": 4, "bart-claes": 4, "mieke-claes": 4, "mercina-claesen": 4, "arnout-coel": 4, "gaby-colebunders": 4, "koen-daniels": 4, "johan-deckmyn": 4, "kris-declercq": 4, "gijs-degrande": 4, "eva-de-bleeker": 4, "kurt-de-loor": 4, "immanuel-de-reuse": 4, "stijn-de-roo": 4, "dries-deville": 4, "filip-dewinter": 4, "line-de-witte": 4, "jos-d-haese": 4, "guy-d-haeseleer": 4, "stephanie-d-hose": 4, "manu-diericx": 4, "koen-dillen": 4, "bart-dochy": 4, "frederic-erens": 4, "hiba-faraji": 4, "hannelore-goeman": 4, "karolien-grosemans": 4, "andries-gryffroy": 4, "marc-hendrickx": 4, "an-hermans": 4, "liesbeth-homans": 4, "aimen-horch": 4, "katrien-houtmeyers": 4, "chris-janssens": 4, "bram-jaques": 4, "sofie-joosen": 4, "m-hamed-kasmi": 4, "egbert-lachaert": 4, "jan-laeremans": 4, "tom-lamont": 4, "sander-loones": 4, "dominiek-lootens-stael": 4, "bert-maertens": 4, "nawal-maghroud": 4, "ilse-malfroot": 4, "sofie-mertens": 4, "philippe-muyters": 4, "nadia-naji": 4, "tom-ongena": 4, "katrien-partyka": 4, "lydia-peeters": 4, "freya-perdaens": 4, "andy-pieters": 4, "leo-pieters": 4, "jasper-pillen": 4, "eva-platteau": 4, "kris-poelaert": 4, "els-robeyns": 4, "tomas-roggeman": 4, "conner-rousseau": 4, "gwendolyn-rutten": 4, "eva-ryde": 4, "carmen-ryheul": 4, "mieke-schauvliege": 4, "katrien-schryvers": 4, "katia-segers": 4, "tom-seurs": 4, "stefaan-sintobin": 4, "frederik-sioen": 4, "kristof-slagmulder": 4, "klaas-slootmans": 4, "sarah-smeyers": 4, "nadia-sminate": 4, "els-sterckx": 4, "sarah-t-joens": 4, "ine-tombeur": 4, "lise-vandecasteele": 4, "bogdan-vanden-berghe": 4, "ilona-vandenberghe": 4, "stephanie-vanden-eede": 4, "amina-vandenheuvel": 4, "maurits-vande-reyde": 4, "toon-vandeurzen": 4, "onno-vandewalle": 4, "loes-vandromme": 4, "freya-van-den-bossche": 4, "freija-van-den-driessche": 4, "anke-van-dermeersch": 4, "lien-van-dooren": 4, "raf-van-gestel": 4, "tom-van-grieken": 4, "tina-van-havere": 4, "hans-vanhoof": 4, "sanne-van-looy": 4, "karl-vanlouwe": 4, "paul-van-miert": 4, "mien-van-olmen": 4, "bart-van-opstal": 4, "peter-van-rompuy": 4, "griet-vanryckegem": 4, "kelly-van-tendeloo": 4, "jeremie-vaneeckhout": 4, "kris-verduyckt": 4, "marianne-verhaert": 4, "wim-verheyden": 4, "bieke-verlinden": 4, "brecht-warnez": 4, "gianna-werbrouck": 4, "suzy-wouters": 4, "matthias-diependaele": 5, "melissa-depraetere": 5, "hilde-crevits": 5, "ben-weyts": 5, "zuhal-demir": 5, "caroline-gennez": 5, "jo-brouns": 5, "annick-de-ridder": 5, "cieltje-van-achter": 5, "rachida-ait-alouha": 2, "jamila-ammi": 2, "christophe-bastin": 2, "jean-paul-bastin": 2, "alice-bernard": 2, "vincent-blondel": 2, "valerie-bluge": 2, "willy-borsus": 2, "caroline-cassart-mailleux": 2, "gregory-chintinne": 2, "jean-jacques-cloquet": 2, "christophe-collignon": 2, "vincent-crampont": 2, "veronica-cremasco": 2, "maxime-daye": 2, "valerie-de-bue": 2, "valerie-dejardin": 2, "caroline-desalle": 2, "dorothee-de-rodder": 2, "olivier-de-wasseige": 2, "laurent-devin": 2, "arnaud-dewez": 2, "carlo-di-antonio": 2, "benoit-dispa": 2, "philippe-dodrimont": 2, "jori-dupont": 2, "veronique-durenne": 2, "yves-evrard": 2, "sophie-fafchamps": 2, "herve-fievet": 2, "eddy-fontaine": 2, "charles-gardier": 2, "anne-catherine-goffinet": 2, "isabella-greco": 2, "armelle-gysen": 2, "melissa-hanus": 2, "stephane-hazee": 2, "francois-huberty": 2, "loic-jacob": 2, "marie-jacqmin": 2, "nicolas-janssen": 2, "anne-laffut": 2, "anne-lambelin": 2, "genevieve-lazaron": 2, "bruno-lefebvre": 2, "jean-pierre-lepine": 2, "benedicte-linard": 2, "julien-liradelfo": 2, "vincent-maillen": 2, "olivier-maroy": 2, "chris-massaki-mbaki": 2, "christine-mauel": 2, "freddy-mockel": 2, "christie-morreale": 2, "germain-mugemangango": 2, "sylvie-muratore": 2, "diana-nikolic": 2, "ozlem-ozen": 2, "vincent-palermo": 2, "amandine-pavet": 2, "sophie-pecriaux": 2, "loris-resinelli": 2, "sabine-roberty": 2, "guillaume-soupart": 2, "patrick-spies": 2, "caroline-taquin": 2, "celine-tellier": 2, "stephanie-thoron": 2, "eliane-tillieux": 2, "nicolas-tzanetatos": 2, "mathilde-vandorpe": 2, "patricia-van-walle": 2, "jean-paul-wahl": 2, "valerie-warzee-caverenne": 2, "thierry-witsel": 2, "adrien-dolimont": 5, "francois-desquesnes": 5, "pierre-yves-jeholet": 5, "yves-coppieters": 7, "jacqueline-galant": 7, "valerie-lescrenier": 7, "cecile-neven": 5, "anne-catherine-dalcq": 5};
  var LANG = document.documentElement.lang || "nl";
  var S = STR[LANG] || STR.nl || {};
  var MIN = 495, MAX = 1995;
  /* Harde grens per rapport: maximaal 40 stukken (beslissing gebruiker,
     29 december 2026). Een los blok telt als 1 stuk; een volledig profiel
     telt als het aantal blokken dat erin zit (FULLPIECES, uit de bouw). */
  var MAXPIECES = 40;
  var KEY = "wkdp-cart-v1";
  var scriptEl = document.currentScript;
  var ASSETS = scriptEl ? scriptEl.src.replace(/shop\.js.*$/, "") : "assets/";
  var catalog = null;

  function esc(s) {
    return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }
  function loadCart() {
    try {
      var v = JSON.parse(localStorage.getItem(KEY) || "[]");
      if (!Array.isArray(v)) return [];
      var seen = {}, out = [];
      v.forEach(function (id) {
        if (typeof id === "string" && !seen[id]) { seen[id] = 1; out.push(id); }
      });
      return out;
    } catch (e) { return []; }
  }
  function saveCart() {
    try { localStorage.setItem(KEY, JSON.stringify(cart)); } catch (e) {}
  }
  var cart = loadCart();

  function money(cents) {
    var neg = cents < 0; cents = Math.abs(cents);
    var euros = Math.floor(cents / 100), rest = cents % 100;
    var e = String(euros).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
    return (neg ? "-" : "") + "€ " + e + "," + (rest < 10 ? "0" : "") + rest;
  }
  function totals(ids) {
    var sub = 0;
    ids.forEach(function (id) {
      var it = catalog && catalog.items[id];
      if (it) sub += it.price_cents;
    });
    var total = sub, note = "";
    if (sub > 0 && sub < MIN) { total = MIN; note = "min"; }
    if (sub > MAX) { total = MAX; note = "max"; }
    return { subtotal: sub, total: total, note: note };
  }
  function slugOf(id) { return id.split(":")[0]; }
  function piecesOf(id) {
    var it = catalog && catalog.items[id];
    if (it && typeof it.pieces === "number") return it.pieces;
    if (id.slice(-5) === ":full") return FULLPIECES[slugOf(id)] || 1;
    return 1;
  }
  function cartPieces(ids) {
    var n = 0;
    ids.forEach(function (id) { n += piecesOf(id); });
    return n;
  }
  function piecesText(n) {
    return n + " / " + MAXPIECES + " " + (S.shop_pieces_word || "");
  }
  function updateBadge() {
    document.querySelectorAll("[data-cart-count]").forEach(function (el) {
      el.textContent = piecesText(cartPieces(cart));
      el.hidden = cart.length === 0;
    });
  }
  function showLimitNote() {
    var el = document.querySelector("[data-shop-limit-note]");
    if (!el) {
      el = document.createElement("div");
      el.className = "shop-limit-banner";
      el.setAttribute("data-shop-limit-note", "");
      el.setAttribute("role", "alert");
      document.body.appendChild(el);
    }
    el.textContent = S.shop_limit_note;
    el.hidden = false;
    if (showLimitNote._t) clearTimeout(showLimitNote._t);
    showLimitNote._t = setTimeout(function () { el.hidden = true; }, 9000);
  }
  function syncChecks() {
    document.querySelectorAll(".shop-check").forEach(function (cb) {
      cb.checked = cart.indexOf(cb.getAttribute("data-shop-id")) >= 0;
    });
  }
  function setItem(id, on) {
    var slug = slugOf(id), isFull = id.slice(-5) === ":full";
    if (on) {
      var next;
      if (isFull) {
        next = cart.filter(function (x) { return slugOf(x) !== slug; });
      } else {
        next = cart.filter(function (x) { return x !== slug + ":full"; });
      }
      if (next.indexOf(id) < 0) next.push(id);
      /* Harde grens: een vinkje dat de selectie boven de 40 stukken zou
         brengen, wordt geweigerd en de bezoeker krijgt de melding te
         zien; het vinkje springt via syncChecks() terug. */
      if (cartPieces(next) > MAXPIECES) {
        showLimitNote(); syncChecks(); updateBadge();
        return;
      }
      cart = next;
    } else {
      cart = cart.filter(function (x) { return x !== id; });
    }
    saveCart(); updateBadge(); syncChecks();
  }
  function fetchJson(url) {
    return fetch(url).then(function (r) {
      if (!r.ok) throw new Error(url);
      return r.json();
    });
  }
  function hideJsNote() {
    var note = document.querySelector("[data-shop-js-note]");
    if (note) note.hidden = true;
  }

  /* Profielpagina's: de vinkjes bij de blokken. */
  if (document.querySelector(".shop-check")) {
    syncChecks();
    document.querySelectorAll(".shop-check").forEach(function (cb) {
      cb.addEventListener("change", function () {
        setItem(cb.getAttribute("data-shop-id"), cb.checked);
      });
    });
  }
  updateBadge();

  /* Shoppagina: het mandje. */
  var cartItems = document.getElementById("cart-items");
  if (cartItems) {
    hideJsNote();
    fetchJson(ASSETS + "shop/catalog.json").then(function (cat) {
      catalog = cat; MIN = cat.min_cents; MAX = cat.max_cents;
      if (typeof cat.max_pieces === "number") MAXPIECES = cat.max_pieces;
      updateBadge();
      renderCart();
    }).catch(function () {});
    var clearBtn = document.getElementById("cart-clear");
    if (clearBtn) clearBtn.addEventListener("click", function () {
      cart = []; saveCart(); updateBadge(); renderCart();
    });
    /* Boven de grens (bv. een selectie uit een eerder bezoek van vóór de
       grens bestond) mag er geen rapport gegenereerd worden: de knop
       toont dan de melding in plaats van door te linken. De selectie
       zelf wordt nooit stilletjes gewist. */
    var reportLink = document.getElementById("cart-make-report");
    if (reportLink) reportLink.addEventListener("click", function (e) {
      if (cartPieces(cart) > MAXPIECES) { e.preventDefault(); showLimitNote(); }
    });
  }
  function sizeLabel(it) {
    if (it.size === "full") return S.shop_full_profile;
    return it.size === "compact" ? S.shop_size_compact : S.shop_size_extended;
  }
  function renderCart() {
    if (!catalog || !cartItems) return;
    var totalsEl = document.getElementById("cart-totals");
    var reportLink = document.getElementById("cart-make-report");
    var pieces = cartPieces(cart);
    var overLimit = pieces > MAXPIECES;
    if (reportLink) {
      if (overLimit) reportLink.classList.add("is-disabled");
      else reportLink.classList.remove("is-disabled");
      reportLink.setAttribute("aria-disabled", overLimit ? "true" : "false");
    }
    cartItems.innerHTML = "";
    if (cart.length === 0) {
      var p = document.createElement("p");
      p.className = "note"; p.textContent = S.shop_empty;
      cartItems.appendChild(p);
      if (totalsEl) totalsEl.innerHTML = '<div class="cart-totals-box">'
        + '<p><span>' + esc(S.shop_pieces_label) + "</span><strong>"
        + piecesText(0) + "</strong></p></div>";
      return;
    }
    cart.forEach(function (id) {
      var it = catalog.items[id]; if (!it) return;
      var row = document.createElement("div"); row.className = "cart-item";
      var main = document.createElement("div"); main.className = "cart-item-main";
      var title = document.createElement("p"); title.className = "cart-item-title";
      title.textContent = it.person + " — " + (it.titles[LANG] || it.titles.nl || "");
      var sub = document.createElement("p"); sub.className = "note";
      sub.textContent = sizeLabel(it) + " · " + money(it.price_cents);
      main.appendChild(title); main.appendChild(sub);
      var btn = document.createElement("button");
      btn.type = "button"; btn.className = "btn-remove"; btn.textContent = S.shop_remove;
      btn.addEventListener("click", function () {
        cart = cart.filter(function (x) { return x !== id; });
        saveCart(); updateBadge(); renderCart();
      });
      row.appendChild(main); row.appendChild(btn);
      cartItems.appendChild(row);
    });
    var tt = totals(cart);
    var h = '<div class="cart-totals-box">'
      + '<p><span>' + esc(S.shop_pieces_label) + "</span><strong>"
      + piecesText(pieces) + "</strong></p>"
      + '<p><span>' + esc(S.shop_subtotal) + "</span><strong>" + money(tt.subtotal) + "</strong></p>";
    if (tt.note === "min") h += '<p class="note">' + esc(S.shop_min_note) + "</p>";
    if (tt.note === "max") h += '<p class="note">' + esc(S.shop_max_note) + "</p>";
    if (overLimit) h += '<p class="note cart-limit-note">' + esc(S.shop_limit_note) + "</p>";
    h += '<p class="cart-grand"><span>' + esc(S.shop_total) + "</span><strong>"
      + money(tt.total) + "</strong></p></div>";
    if (totalsEl) totalsEl.innerHTML = h;
  }

  /* Voorbeeldrapportpagina: het rapport uit de selectie samenstellen. */
  var reportRoot = document.getElementById("report-root");
  if (reportRoot) {
    hideJsNote();
    var printBtn = document.getElementById("report-print");
    if (printBtn) printBtn.addEventListener("click", function () { window.print(); });
    fetchJson(ASSETS + "shop/catalog.json").then(function (cat) {
      catalog = cat; MIN = cat.min_cents; MAX = cat.max_cents;
      if (typeof cat.max_pieces === "number") MAXPIECES = cat.max_pieces;
      updateBadge();
      if (cart.length === 0) {
        reportRoot.innerHTML = '<p class="note">' + esc(S.report_empty) + "</p>";
        return null;
      }
      /* Boven de grens van 40 stukken wordt er geen rapport samengesteld;
         de bezoeker krijgt de melding en kan in het mandje stukken
         verwijderen. De selectie zelf blijft ongemoeid bewaard. */
      if (cartPieces(cart) > MAXPIECES) {
        reportRoot.innerHTML = '<p class="note cart-limit-note">'
          + esc(S.shop_limit_note) + "</p>";
        if (printBtn) printBtn.hidden = true;
        return null;
      }
      var slugs = [];
      cart.forEach(function (id) {
        var s = slugOf(id);
        if (slugs.indexOf(s) < 0) slugs.push(s);
      });
      var files = {};
      return Promise.all(slugs.map(function (s) {
        return fetchJson(ASSETS + "shop/" + LANG + "/" + s + ".json")
          .then(function (d) { files[s] = d; });
      })).then(function () { renderReport(files); });
    }).catch(function () {
      reportRoot.innerHTML = '<p class="note">' + esc(S.report_empty) + "</p>";
    });
  }
  function renderReport(files) {
    var chosen = [];
    cart.forEach(function (id) {
      var slug = slugOf(id), data = files[slug];
      if (!data) return;
      if (id.slice(-5) === ":full") {
        Object.keys(data.blocks).forEach(function (key) {
          var b = data.blocks[key];
          chosen.push({ person: data.name, title: b.title, html: b.html });
        });
      } else {
        var b = data.blocks[id.slice(slug.length + 1)];
        if (b) chosen.push({ person: data.name, title: b.title, html: b.html });
      }
    });
    var locales = { nl: "nl-BE", fr: "fr-BE", de: "de-BE", en: "en-GB" };
    var dateStr = new Date().toLocaleDateString(locales[LANG] || "nl-BE");
    var h = '<div class="report-cover"><h1>' + esc(S.nav_shop) + "</h1>"
      + '<p class="report-proto">' + esc(S.report_prototype) + "</p>"
      + "<p>" + esc(S.report_generated) + ": " + esc(dateStr) + "</p></div>";
    h += '<section class="report-toc"><h2>' + esc(S.report_toc) + "</h2><ol>";
    chosen.forEach(function (c) {
      h += "<li>" + esc(c.person) + " — " + esc(c.title) + "</li>";
    });
    h += "</ol></section>";
    chosen.forEach(function (c) {
      h += '<section class="report-block"><h2>' + esc(c.person) + " — "
        + esc(c.title) + "</h2>" + c.html + "</section>";
    });
    var tt = totals(cart);
    h += '<section class="report-prices"><h2>' + esc(S.report_prices) + "</h2><table><tbody>";
    cart.forEach(function (id) {
      var it = catalog.items[id]; if (!it) return;
      h += "<tr><td>" + esc(it.person) + " — " + esc(it.titles[LANG] || it.titles.nl || "")
        + "</td><td class='num'>" + money(it.price_cents) + "</td></tr>";
    });
    h += "<tr><td>" + esc(S.shop_subtotal) + "</td><td class='num'>" + money(tt.subtotal) + "</td></tr>";
    if (tt.note === "min") h += '<tr><td colspan="2" class="note">' + esc(S.shop_min_note) + "</td></tr>";
    if (tt.note === "max") h += '<tr><td colspan="2" class="note">' + esc(S.shop_max_note) + "</td></tr>";
    h += '<tr class="sum"><td>' + esc(S.shop_total) + "</td><td class='num'>" + money(tt.total) + "</td></tr>";
    h += "</tbody></table></section>";
    reportRoot.innerHTML = h;
    reportRoot.querySelectorAll("table").forEach(function (tbl) {
      var wrap = document.createElement("div");
      wrap.className = "table-scroll";
      tbl.parentNode.insertBefore(wrap, tbl);
      wrap.appendChild(tbl);
    });
  }
})();

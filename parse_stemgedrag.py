#!/usr/bin/env python3
"""Genereer data/stemgedrag.json voor de laag 'Stemgedrag'.

Kamer: downloadt de bijlagen bij de integrale verslagen (CRIV) van dekamer.be
voor PLEN 030, PLEN 072 en PLEN 079, extraheert de namenlijsten per
naamstemming (vereist pdftotext op het systeem), telt elke lijst na tegen de
gedrukte uitslag en matcht de namen ('Familienaam Voornaam', soms omgekeerd)
tegen data/people-kamer.json.

Vlaams Parlement: de namenlijsten van de eindstemmingen van 2 december 2026
zijn overgeschreven van de officiële dossierpagina's (zie VP_VOTES hieronder;
geraadpleegd 29 december 2026) en worden hier nageteld tegen de uitslagen op
diezelfde pagina's en gematcht tegen data/people-vlaamsparlement.json.

Namen die niet in de ledenbestanden van de site voorkomen, worden expliciet
als 'unmatched' gerapporteerd en in de JSON bewaard; hun stemmen zitten wel
in de officiële uitslagen maar worden aan geen profiel toegewezen.
"""
import json, re, subprocess, sys, tempfile, unicodedata, urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"

# ---------------------------------------------------------------- Kamer ----
KAMER_SOURCES = [
    {"meeting": "CRIV 56 PLEN 030", "date": "2025-02-06",
     "url": "https://www.dekamer.be/doc/PCRI/pdf/56/ip030x.pdf",
     "source_label": "Bijlage bij CRIV 56 PLEN 030 (dekamer.be)",
     "votes": {
         1: {"title": "Motie van vertrouwen ingediend door de eerste minister na de verklaring van de regering",
             "kind": "Motie van vertrouwen", "doc": "CRIV 56 PLEN 030", "outcome": "aangenomen"},
     }},
    {"meeting": "CRIV 56 PLEN 072", "date": "2025-11-13",
     "url": "https://www.dekamer.be/doc/PCRI/pdf/56/ip072x.pdf",
     "source_label": "Bijlage bij CRIV 56 PLEN 072 (dekamer.be)",
     "votes": {
         1: {"title": "Eenvoudige motie tot besluit van de interpellaties van Sarah Schlitz (nr. 182) en Nadia Moscufo (nr. 185) over minister Clarinval",
             "kind": "Eenvoudige motie", "doc": "MOT 182/1", "outcome": "aangenomen"},
         2: {"title": "Amendement nr. 1 van Dieter Keuten tot invoeging van een verzoek 8(n) op het voorstel van resolutie tot ondersteuning van de kandidatuur voor de bouw van de Einsteintelescoop in de Euregio Maas-Rijn",
             "kind": "Amendement", "doc": "1131/4", "outcome": "verworpen"},
         3: {"title": "Geheel van het voorstel van resolutie tot ondersteuning van de kandidatuur voor de bouw van de Einsteintelescoop in de Euregio Maas-Rijn",
             "kind": "Voorstel van resolutie", "doc": "1131/1-4", "outcome": "aangenomen"},
         4: {"title": "Amendement nr. 3 van Sophie Thémont cs op artikel 2 van het wetsontwerp tot wijziging van artikel 10 van de wet van 26 juli 1996 tot bevordering van de werkgelegenheid en tot preventieve vrijwaring van het concurrentievermogen",
             "kind": "Amendement", "doc": "1096/5", "outcome": "verworpen"},
         5: {"title": "Geheel van het wetsontwerp tot wijziging van artikel 10 van de wet van 26 juli 1996 tot bevordering van de werkgelegenheid en tot preventieve vrijwaring van het concurrentievermogen",
             "kind": "Wetsontwerp", "doc": "1096/4", "outcome": "aangenomen"},
         6: {"title": "Wetsontwerp tot goedkeuring van de algemene rekening van het algemeen bestuur en van de algemene rekeningen van de administratieve openbare instellingen met ministerieel beheer en van de administratieve diensten met boekhoudkundige autonomie van het jaar 2024",
             "kind": "Wetsontwerp", "doc": "1038/3", "outcome": "aangenomen"},
         7: {"title": "Wetsontwerp tot wijziging van de wet van 22 mei 2003 houdende organisatie van de begroting en van de comptabiliteit van de federale Staat, met het oog op de gedeeltelijke omzetting van de Richtlijn (EU) 2024/1265",
             "kind": "Wetsontwerp", "doc": "1018/4", "outcome": "aangenomen"},
         8: {"title": "Wetsontwerp tot wijziging van de wet van 16 mei 2003 tot vaststelling van de algemene bepalingen die gelden voor de begrotingen, de controle op de subsidies en voor de boekhouding van de gemeenschappen en de gewesten, alsook voor de organisatie van de controle door het Rekenhof, met het oog op de gedeeltelijke omzetting van de Richtlijn (EU) 2024/1265",
             "kind": "Wetsontwerp", "doc": "1055/4", "outcome": "aangenomen"},
         9: {"title": "Wetsontwerp tot wijziging van de wet van 16 maart 1994 betreffende het statuut en de bezoldiging van het onderwijzend personeel van de Koninklijke Militaire School",
             "kind": "Wetsontwerp", "doc": "991/3", "outcome": "aangenomen"},
         10: {"title": "Amendement nr. 4 van Annik Van den Bosch cs op artikel 13 van het wetsontwerp tot wijziging van de wet van 15 mei 2007 tot erkenning en bescherming van het beroep van auto-expert en tot oprichting van een Instituut van de auto-experts (I)",
              "kind": "Amendement", "doc": "946/7", "outcome": "verworpen"},
         11: {"title": "Geheel van het wetsontwerp tot wijziging van de wet van 15 mei 2007 tot erkenning en bescherming van het beroep van auto-expert en tot oprichting van een Instituut van de auto-experts (I)",
              "kind": "Wetsontwerp", "doc": "946/6", "outcome": "aangenomen"},
         12: {"title": "Wetsontwerp tot wijziging van de wet van 15 mei 2007 tot erkenning en bescherming van het beroep van auto-expert en tot oprichting van een Instituut van de auto-experts voor wat betreft het beroep tegen de verkiezingsresultaten (II)",
              "kind": "Wetsontwerp", "doc": "947/3", "outcome": "aangenomen"},
         13: {"title": "Wetsontwerp houdende wijziging van de wet van 26 mei 2002 betreffende het recht op maatschappelijke integratie voor wat betreft de compensatie van OCMW's naar aanleiding van de beperking van de werkloosheidsuitkering in de tijd",
              "kind": "Wetsontwerp", "doc": "1110/5", "outcome": "aangenomen"},
     }},
    {"meeting": "CRIV 56 PLEN 079", "date": "2025-11-28",
     "url": "https://www.dekamer.be/doc/PCRI/pdf/56/ip079x.pdf",
     "source_label": "Bijlage bij CRIV 56 PLEN 079 (dekamer.be)",
     "votes": {
         1: {"title": "Motie van vertrouwen ingediend door de eerste minister na de verklaring van de regering",
             "kind": "Motie van vertrouwen", "doc": "CRIV 56 PLEN 079", "outcome": "aangenomen"},
         2: {"title": "Eenvoudige motie tot besluit van de interpellatie van Britt Huybrechts over de plannen van de voorzitter van de Europese Raad om de toetredingsregels tot de EU te herschrijven (nr. 139)",
             "kind": "Eenvoudige motie", "doc": "MOT 139/1", "outcome": "aangenomen"},
         3: {"title": "Eenvoudige motie tot besluit van de interpellatie van Britt Huybrechts over de internationale dimensie van het terreuronderzoek in Antwerpen (nr. 152)",
             "kind": "Eenvoudige motie", "doc": "MOT 152/1", "outcome": "aangenomen"},
     }},
]

# ------------------------------------------------------- Vlaams Parlement ----
# Namenlijsten overgeschreven van de officiële dossierpagina's op
# vlaamsparlement.be (geraadpleegd 29 december 2026); volgorde zoals op de
# pagina. Uitslagen: 1038 = 59/0/47, 1033 = 105/0/1, 1044 = 59/28/19.
VP_VOOR_59 = ["Hannes Anaf", "Simon Bekaert", "Hans Bonte", "Robrecht Bothuyne",
    "Inge Brocken", "Gilles Bultinck", "Jurgen Callaerts", "An Christiaens",
    "Arnout Coel", "Koen Daniëls", "Kurt De Loor", "Stijn De Roo",
    "Kris Declercq", "Gijs Degrande", "Manu Diericx", "Koen Dillen",
    "Bart Dochy", "Hiba Faraji", "Karolien Grosemans", "Marc Hendrickx",
    "An Hermans", "Katrien Houtmeyers", "Sofie Joosen", "Sander Loones",
    "Bert Maertens", "Nawal Maghroud", "Sofie Mertens", "Philippe Muyters",
    "Katrien Partyka", "Freya Perdaens", "Andy Pieters", "Kris Poelaert",
    "Els Robeyns", "Tomas Roggeman", "Conner Rousseau", "Eva Ryde",
    "Katrien Schryvers", "Tom Seurs", "Frederik Sioen", "Sarah Smeyers",
    "Nadia Sminate", "Ine Tombeur", "Freya Van den Bossche", "Lien Van Dooren",
    "Tina Van Havere", "Sanne Van Looy", "Paul Van Miert", "Mien Van Olmen",
    "Peter Van Rompuy", "Kelly Van Tendeloo", "Stephanie Vanden Eede",
    "Toon Vandeurzen", "Loes Vandromme", "Hans Vanhoof", "Griet Vanryckegem",
    "Kris Verduyckt", "Bieke Verlinden", "Brecht Warnez", "Gianna Werbrouck"]
VP_1038_ONTH = ["Roosmarijn Beckers", "Fourat Ben Chikha", "Adeline Blancquaert",
    "Filip Brusselmans", "Debby Burssens", "Yves Buysse", "Kim Buyst",
    "Bart Claes", "Mercina Claesen", "Guy D'haeseleer", "Stephanie D'Hose",
    "Eva De Bleeker", "Immanuel De Reuse", "Line De Witte", "Johan Deckmyn",
    "Dries Devillé", "Filip Dewinter", "Frédéric Erens", "Chris Janssens",
    "Egbert Lachaert", "Jan Laeremans", "Tom Lamont", "Ilse Malfroot",
    "Tom Ongena", "Leo Pieters", "Jasper Pillen", "Eva Platteau",
    "Gwendolyn Rutten", "Carmen Ryheul", "Mieke Schauvliege",
    "Stefaan Sintobin", "Kristof Slagmulder", "Klaas Slootmans", "Els Sterckx",
    "Sarah T'Joens", "Anke Van dermeersch", "Raf Van Gestel", "Tom Van Grieken",
    "Bart Van Opstal", "Maurits Vande Reyde", "Lise Vandecasteele",
    "Bogdan Vanden Berghe", "Ilona Vandenberghe", "Amina Vandenheuvel",
    "Marianne Verhaert", "Wim Verheyden", "Suzy Wouters"]
VP_1033_VOOR = ["Hannes Anaf", "Roosmarijn Beckers", "Simon Bekaert",
    "Fourat Ben Chikha", "Adeline Blancquaert", "Hans Bonte",
    "Robrecht Bothuyne", "Inge Brocken", "Filip Brusselmans", "Gilles Bultinck",
    "Debby Burssens", "Yves Buysse", "Kim Buyst", "Jurgen Callaerts",
    "An Christiaens", "Bart Claes", "Mercina Claesen", "Arnout Coel",
    "Guy D'haeseleer", "Stephanie D'Hose", "Koen Daniëls", "Eva De Bleeker",
    "Kurt De Loor", "Immanuel De Reuse", "Stijn De Roo", "Line De Witte",
    "Johan Deckmyn", "Kris Declercq", "Gijs Degrande", "Dries Devillé",
    "Filip Dewinter", "Manu Diericx", "Koen Dillen", "Bart Dochy",
    "Frédéric Erens", "Hiba Faraji", "Karolien Grosemans", "Marc Hendrickx",
    "An Hermans", "Katrien Houtmeyers", "Chris Janssens", "Sofie Joosen",
    "Egbert Lachaert", "Jan Laeremans", "Tom Lamont", "Sander Loones",
    "Bert Maertens", "Nawal Maghroud", "Ilse Malfroot", "Sofie Mertens",
    "Philippe Muyters", "Tom Ongena", "Katrien Partyka", "Freya Perdaens",
    "Andy Pieters", "Leo Pieters", "Jasper Pillen", "Eva Platteau",
    "Kris Poelaert", "Els Robeyns", "Tomas Roggeman", "Conner Rousseau",
    "Gwendolyn Rutten", "Eva Ryde", "Carmen Ryheul", "Mieke Schauvliege",
    "Katrien Schryvers", "Tom Seurs", "Stefaan Sintobin", "Frederik Sioen",
    "Kristof Slagmulder", "Klaas Slootmans", "Sarah Smeyers", "Nadia Sminate",
    "Els Sterckx", "Sarah T'Joens", "Ine Tombeur", "Freya Van den Bossche",
    "Anke Van dermeersch", "Lien Van Dooren", "Raf Van Gestel",
    "Tom Van Grieken", "Tina Van Havere", "Sanne Van Looy", "Paul Van Miert",
    "Mien Van Olmen", "Bart Van Opstal", "Peter Van Rompuy",
    "Kelly Van Tendeloo", "Lise Vandecasteele", "Bogdan Vanden Berghe",
    "Stephanie Vanden Eede", "Ilona Vandenberghe", "Amina Vandenheuvel",
    "Toon Vandeurzen", "Loes Vandromme", "Hans Vanhoof", "Griet Vanryckegem",
    "Kris Verduyckt", "Marianne Verhaert", "Wim Verheyden", "Bieke Verlinden",
    "Brecht Warnez", "Gianna Werbrouck", "Suzy Wouters"]
VP_1044_TEGEN = ["Roosmarijn Beckers", "Adeline Blancquaert",
    "Filip Brusselmans", "Yves Buysse", "Bart Claes", "Mercina Claesen",
    "Guy D'haeseleer", "Immanuel De Reuse", "Johan Deckmyn", "Dries Devillé",
    "Filip Dewinter", "Frédéric Erens", "Chris Janssens", "Jan Laeremans",
    "Tom Lamont", "Ilse Malfroot", "Leo Pieters", "Carmen Ryheul",
    "Stefaan Sintobin", "Kristof Slagmulder", "Klaas Slootmans", "Els Sterckx",
    "Sarah T'Joens", "Anke Van dermeersch", "Tom Van Grieken",
    "Bart Van Opstal", "Wim Verheyden", "Suzy Wouters"]
VP_1044_ONTH = ["Fourat Ben Chikha", "Debby Burssens", "Kim Buyst",
    "Stephanie D'Hose", "Eva De Bleeker", "Line De Witte", "Aimen Horch",
    "Egbert Lachaert", "Tom Ongena", "Jasper Pillen", "Eva Platteau",
    "Gwendolyn Rutten", "Raf Van Gestel", "Maurits Vande Reyde",
    "Lise Vandecasteele", "Bogdan Vanden Berghe", "Ilona Vandenberghe",
    "Amina Vandenheuvel", "Marianne Verhaert"]

VP_VOTES = [
    {"id": "vp-2026-12-02-1038", "date": "2026-12-02", "nr": 1,
     "title": "Ontwerp van decreet tot wijziging van de regelgeving over het gemeenschappelijk vervoer, het algemeen mobiliteitsbeleid, de weggebonden mobiliteit en het weggebonden transport, de watergebonden mobiliteit en het watergebonden transport, en het Eigen Vermogen \"Flanders Hydraulics\"",
     "kind": "Ontwerp van decreet (eindstemming)", "doc": "1038 (2026-2027) nr. 1",
     "outcome": "aangenomen",
     "source_label": "Dossierpagina stuk 1038, vlaamsparlement.be",
     "source_url": "https://www.vlaamsparlement.be/nl/parlementaire-documenten/parlementaire-initiatieven/2083483",
     "lists": {"voor": VP_VOOR_59, "tegen": [], "onthouding": VP_1038_ONTH},
     "result": {"voor": 59, "tegen": 0, "onthouding": 47}},
    {"id": "vp-2026-12-02-1033", "date": "2026-12-02", "nr": 2,
     "title": "Ontwerp van decreet tot wijziging van het Bodemdecreet van 27 oktober 2006, wat betreft de versterking van de garanties voor de uitvoering en financiering van de wettelijke saneringsplicht",
     "kind": "Ontwerp van decreet (eindstemming)", "doc": "1033 (2026-2027) nr. 1",
     "outcome": "aangenomen",
     "source_label": "Dossierpagina stuk 1033, vlaamsparlement.be",
     "source_url": "https://www.vlaamsparlement.be/nl/parlementaire-documenten/parlementaire-initiatieven/2080430",
     "lists": {"voor": VP_1033_VOOR, "tegen": [], "onthouding": ["Maurits Vande Reyde"]},
     "result": {"voor": 105, "tegen": 0, "onthouding": 1}},
    {"id": "vp-2026-12-02-1044", "date": "2026-12-02", "nr": 3,
     "title": "Ontwerp van decreet tot instemming met het samenwerkingsakkoord tot wijziging van het samenwerkingsakkoord van 4 november 2008 betreffende de preventie en het beheer van verpakkingsafval",
     "kind": "Ontwerp van decreet (eindstemming)", "doc": "1044 (2026-2027) nr. 1",
     "outcome": "aangenomen",
     "source_label": "Dossierpagina stuk 1044, vlaamsparlement.be",
     "source_url": "https://www.vlaamsparlement.be/nl/parlementaire-documenten/parlementaire-initiatieven/2084838",
     "lists": {"voor": VP_VOOR_59, "tegen": VP_1044_TEGEN, "onthouding": VP_1044_ONTH},
     "result": {"voor": 59, "tegen": 28, "onthouding": 19}},
]

COVERAGE = {
    "kamer": {
        "nl": "Verwerkt zijn 17 naamstemmingen uit drie plenaire vergaderingen: de motie van vertrouwen van 6 februari 2025 (CRIV 56 PLEN 030, 1 naamstemming), de vergadering van 13 november 2025 (PLEN 072, 13 naamstemmingen) en die van 28 november 2025 (PLEN 079, 3 naamstemmingen). Bron is telkens de namenlijst in de bijlage bij het integraal verslag op dekamer.be; elke lijst is naam per naam nageteld tegen de gedrukte uitslag. Alleen naamstemmingen staan hier: stemmingen bij zitten en opstaan of bij handopsteking hebben geen uitslag per lid. Niet verwerkt: PLEN 081 (11 december 2025, geen bijlage), PLEN 089 (8 januari 2026, bijlage zonder namenlijsten) en PLEN 151 (19 november 2026, 12 naamstemmingen waarvan de namenbijlage niet kon worden opgehaald). Zeven personen uit de bijlagen hebben geen profiel op deze site, omdat ze niet voorkomen in de ledenlijst waarmee de site is opgebouwd (peildatum 29 december 2026): Alexander De Croo, Petra De Sutter, Simon Dethier, Jeroen Soete, Joris Vandenbroucke, Tinne Van der Straeten en Paul Van Tigchelt. Hun stemmen zitten wel in de officiële uitslagen, maar zijn aan geen profiel toegewezen; de som van de stemmen op de profielen kan daardoor lager liggen dan de officiële uitslag.",
        "fr": "Sont traités 17 votes nominatifs de trois séances plénières : la motion de confiance du 6 février 2025 (CRIV 56 PLEN 030, 1 vote nominatif), la séance du 13 novembre 2025 (PLEN 072, 13 votes nominatifs) et celle du 28 novembre 2025 (PLEN 079, 3 votes nominatifs). La source est chaque fois la liste nominative figurant dans l'annexe au compte rendu intégral sur dekamer.be ; chaque liste a été recomptée nom par nom par rapport au résultat imprimé. Seuls les votes nominatifs figurent ici : les votes par assis et levé ou à main levée n'ont pas de résultat par membre. Non traités : PLEN 081 (11 décembre 2025, pas d'annexe), PLEN 089 (8 janvier 2026, annexe sans listes nominatives) et PLEN 151 (19 novembre 2026, 12 votes nominatifs dont l'annexe nominative n'a pas pu être récupérée). Sept personnes figurant dans les annexes n'ont pas de profil sur ce site, car elles ne figurent pas dans la liste des membres utilisée pour construire le site (date de référence : 29 décembre 2026) : Alexander De Croo, Petra De Sutter, Simon Dethier, Jeroen Soete, Joris Vandenbroucke, Tinne Van der Straeten et Paul Van Tigchelt. Leurs voix comptent dans les résultats officiels, mais ne sont attribuées à aucun profil ; la somme des voix sur les profils peut donc être inférieure au résultat officiel.",
        "de": "Verarbeitet sind 17 namentliche Abstimmungen aus drei Plenarsitzungen: der Vertrauensantrag vom 6. Februar 2025 (CRIV 56 PLEN 030, 1 namentliche Abstimmung), die Sitzung vom 13. November 2025 (PLEN 072, 13 namentliche Abstimmungen) und die vom 28. November 2025 (PLEN 079, 3 namentliche Abstimmungen). Quelle ist jeweils die Namensliste im Anhang zum Vollständigen Bericht auf dekamer.be; jede Liste wurde Name für Name gegen das gedruckte Ergebnis nachgezählt. Hier stehen nur namentliche Abstimmungen: Abstimmungen durch Aufstehen oder Handzeichen haben kein Ergebnis pro Mitglied. Nicht verarbeitet: PLEN 081 (11. Dezember 2025, kein Anhang), PLEN 089 (8. Januar 2026, Anhang ohne Namenslisten) und PLEN 151 (19. November 2026, 12 namentliche Abstimmungen, deren Namensanhang nicht abgerufen werden konnte). Sieben Personen aus den Anhängen haben kein Profil auf dieser Seite, weil sie nicht in der Mitgliederliste stehen, mit der die Seite aufgebaut ist (Stichtag 29. Dezember 2026): Alexander De Croo, Petra De Sutter, Simon Dethier, Jeroen Soete, Joris Vandenbroucke, Tinne Van der Straeten und Paul Van Tigchelt. Ihre Stimmen zählen in den offiziellen Ergebnissen mit, sind aber keinem Profil zugeordnet; die Summe der Stimmen auf den Profilen kann daher unter dem offiziellen Ergebnis liegen.",
        "en": "Processed are 17 recorded votes from three plenary sittings: the motion of confidence of 6 February 2025 (CRIV 56 PLEN 030, 1 recorded vote), the sitting of 13 November 2025 (PLEN 072, 13 recorded votes) and that of 28 November 2025 (PLEN 079, 3 recorded votes). The source is in each case the list of names in the annex to the full report on dekamer.be; every list was recounted name by name against the printed result. Only recorded votes appear here: votes by sitting and standing or by show of hands have no per-member result. Not processed: PLEN 081 (11 December 2025, no annex), PLEN 089 (8 January 2026, annex without name lists) and PLEN 151 (19 November 2026, 12 recorded votes whose name annex could not be retrieved). Seven people in the annexes have no profile on this site, because they do not appear in the member list used to build the site (reference date 29 December 2026): Alexander De Croo, Petra De Sutter, Simon Dethier, Jeroen Soete, Joris Vandenbroucke, Tinne Van der Straeten and Paul Van Tigchelt. Their votes do count in the official results, but are assigned to no profile; the sum of votes across profiles can therefore be lower than the official result.",
    },
    "vlaamsparlement": {
        "nl": "Verwerkt zijn de eindstemmingen over drie ontwerpen van decreet in de plenaire vergadering van woensdag 2 december 2026, zoals het Vlaams Parlement die per lid publiceert op de dossierpagina's: stuk 1038 (gemeenschappelijk vervoer en mobiliteit), stuk 1033 (Bodemdecreet) en stuk 1044 (verpakkingsafval). Elke namenlijst is nageteld tegen de uitslag op dezelfde pagina. Het Vlaams Parlement publiceert per lid alleen de eindstemming per initiatief; artikel- en amendementstemmingen verschijnen nergens per lid en staan hier dus niet. De drie ontwerpen zijn gewestdecreten: de zes leden die in Brussel zijn verkozen, stemmen niet mee over gewestaangelegenheden en komen in deze lijsten niet voor. Niet opgenomen: het ontwerp van decreet over het elektronisch bestuurlijk gegevensverkeer (stuk 983), dezelfde dag aangenomen met een dubbele telling (gemeenschap 61 voor, 8 tegen, 43 onthoudingen; gewest 59 voor, 5 tegen, 42 onthoudingen). De namenlijsten van de tegenstemmen op die dossierpagina konden niet worden opgehaald; zonder volledige lijsten zou toeschrijving per lid onbetrouwbaar zijn, dus blijft dit decreet beperkt tot de officiële totalen in deze verklaring.",
        "fr": "Sont traitées les votes finaux sur trois projets de décret lors de la séance plénière du mercredi 2 décembre 2026, tels que le Parlement flamand les publie par membre sur les pages de dossier : document 1038 (transports en commun et mobilité), document 1033 (décret sols) et document 1044 (déchets d'emballages). Chaque liste nominative a été recomptée par rapport au résultat figurant sur la même page. Le Parlement flamand ne publie par membre que le vote final par initiative ; les votes par article et sur les amendements ne sont publiés nulle part par membre et ne figurent donc pas ici. Les trois projets sont des décrets régionaux : les six membres élus à Bruxelles ne votent pas sur les matières régionales et n'apparaissent pas dans ces listes. Non repris : le projet de décret sur les échanges de données administratives électroniques (document 983), adopté le même jour avec un double décompte (communauté 61 pour, 8 contre, 43 abstentions ; région 59 pour, 5 contre, 42 abstentions). Les listes nominatives des voix contre sur cette page de dossier n'ont pas pu être récupérées ; sans listes complètes, l'attribution par membre serait peu fiable, et ce décret reste donc limité aux totaux officiels dans cette déclaration.",
        "de": "Verarbeitet sind die Schlussabstimmungen über drei Dekretentwürfe in der Plenarsitzung vom Mittwoch, 2. Dezember 2026, wie das Flämische Parlament sie pro Mitglied auf den Dossierseiten veröffentlicht: Stück 1038 (öffentlicher Verkehr und Mobilität), Stück 1033 (Bodendekret) und Stück 1044 (Verpackungsabfall). Jede Namensliste wurde gegen das Ergebnis auf derselben Seite nachgezählt. Das Flämische Parlament veröffentlicht pro Mitglied nur die Schlussabstimmung je Initiative; Artikel- und Änderungsabstimmungen erscheinen nirgends pro Mitglied und stehen daher nicht hier. Die drei Entwürfe sind Regionaldekrete: Die sechs in Brüssel gewählten Mitglieder stimmen über regionale Angelegenheiten nicht mit und kommen in diesen Listen nicht vor. Nicht aufgenommen: der Dekretentwurf über den elektronischen administrativen Datenverkehr (Stück 983), der am selben Tag mit doppelter Zählung angenommen wurde (Gemeinschaft 61 dafür, 8 dagegen, 43 Enthaltungen; Region 59 dafür, 5 dagegen, 42 Enthaltungen). Die Namenslisten der Gegenstimmen auf dieser Dossierseite konnten nicht abgerufen werden; ohne vollständige Listen wäre eine Zuordnung pro Mitglied unzuverlässig, daher bleibt dieses Dekret auf die offiziellen Gesamtzahlen in dieser Erklärung beschränkt.",
        "en": "Processed are the final votes on three draft decrees in the plenary sitting of Wednesday 2 December 2026, as published per member by the Flemish Parliament on the dossier pages: document 1038 (public transport and mobility), document 1033 (Soil Decree) and document 1044 (packaging waste). Every list of names was recounted against the result on the same page. The Flemish Parliament publishes per member only the final vote per initiative; votes per article and on amendments are published nowhere per member and therefore do not appear here. The three drafts are regional decrees: the six members elected in Brussels do not vote on regional matters and do not appear in these lists. Not included: the draft decree on electronic administrative data traffic (document 983), adopted the same day with a double count (community 61 for, 8 against, 43 abstentions; region 59 for, 5 against, 42 abstentions). The name lists of the votes against on that dossier page could not be retrieved; without complete lists, attribution per member would be unreliable, so this decree remains limited to the official totals in this statement.",
    },
}


def norm(s):
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def load_people(fname):
    people = json.loads((DATA / fname).read_text(encoding="utf-8"))
    return people, {norm(p["name"]): p for p in people}


def match_kamer(raw, by_norm):
    """Kamer-bijlagen lijsten 'Familienaam Voornaam' (stemming 13 van PLEN 072
    omgekeerd). Probeer de naam zelf en elke rotatie van de woordvolgorde."""
    p = by_norm.get(norm(raw))
    if p:
        return p
    toks = raw.split()
    for i in range(1, len(toks)):
        p = by_norm.get(norm(" ".join(toks[i:] + toks[:i])))
        if p:
            return p
    return None


def parse_annex(text):
    idx = text.find("DETAIL")
    if idx >= 0:
        text = text[idx:]
    parts = re.split(r"(?:Naamstemming\s*-\s*Vote nominatif|Vote nominatif\s*-\s*Naamstemming):\s*(\d+)", text)
    votes = []
    for i in range(1, len(parts) - 1, 2):
        block = parts[i + 1]
        sections = {}
        sec_re = re.compile(r"\n\s*(Ja|Nee|Onthoudingen|Oui|Non|Abstentions)\s+(\d+)\s+(Oui|Non|Abstentions|Ja|Nee|Onthoudingen)\b")
        ms = list(sec_re.finditer(block))
        for j, m in enumerate(ms):
            label = {"Ja": "voor", "Oui": "voor", "Nee": "tegen", "Non": "tegen",
                     "Onthoudingen": "onthouding", "Abstentions": "onthouding"}[m.group(1)]
            end = ms[j + 1].start() if j + 1 < len(ms) else len(block)
            raw = block[m.end():end].replace("\f", " ")
            raw = re.sub(r"-\s*\n\s*", "-", raw)  # afgebroken namen samenvoegen
            raw = re.sub(r"\s+", " ", raw)
            names = [n.strip() for n in raw.split(",") if n.strip()]
            sections[label] = {"declared": int(m.group(2)), "names": names}
        votes.append({"nr": int(parts[i]), "sections": sections})
    return votes


def build_kamer():
    _, by_norm = load_people("people-kamer.json")
    out, problems = [], []
    for src in KAMER_SOURCES:
        with tempfile.TemporaryDirectory() as td:
            pdf = Path(td) / "annex.pdf"
            urllib.request.urlretrieve(src["url"], pdf)
            txt = subprocess.run(["pdftotext", "-layout", str(pdf), "-"],
                                 capture_output=True, text=True, check=True).stdout
        for v in parse_annex(txt):
            meta = src["votes"].get(v["nr"])
            if meta is None:
                problems.append(f"{src['meeting']} stemming {v['nr']}: geen metadata")
                continue
            votes, unmatched, result = {}, [], {}
            for label, sec in v["sections"].items():
                result[label] = sec["declared"]
                if len(sec["names"]) != sec["declared"]:
                    problems.append(f"{src['meeting']} stemming {v['nr']} {label}: "
                                    f"{len(sec['names'])} namen vs {sec['declared']} gedrukt")
                for raw in sec["names"]:
                    p = match_kamer(raw, by_norm)
                    if p:
                        votes[p["slug"]] = label
                    else:
                        unmatched.append({"name": raw, "vote": label})
            out.append({"id": f"kamer-{src['date']}-plen{src['meeting'].split()[-1]}-{v['nr']}",
                        "date": src["date"], "meeting": src["meeting"], "nr": v["nr"],
                        "title": meta["title"], "kind": meta["kind"], "doc": meta["doc"],
                        "outcome": meta["outcome"], "result": result,
                        "source_label": src["source_label"], "source_url": src["url"],
                        "votes": votes, "unmatched": unmatched})
    return out, problems


def build_vp():
    _, by_norm = load_people("people-vlaamsparlement.json")
    out, problems = [], []
    for meta in VP_VOTES:
        votes, unmatched = {}, []
        for label, names in meta["lists"].items():
            if len(names) != meta["result"][label]:
                problems.append(f"VP {meta['doc']} {label}: {len(names)} namen vs {meta['result'][label]} op de pagina")
            for raw in names:
                p = by_norm.get(norm(raw))
                if p:
                    votes[p["slug"]] = label
                else:
                    unmatched.append({"name": raw, "vote": label})
        out.append({"id": meta["id"], "date": meta["date"], "meeting": "Plenaire vergadering 2 december 2026",
                    "nr": meta["nr"], "title": meta["title"], "kind": meta["kind"],
                    "doc": meta["doc"], "outcome": meta["outcome"], "result": meta["result"],
                    "source_label": meta["source_label"], "source_url": meta["source_url"],
                    "votes": votes, "unmatched": unmatched})
    return out, problems


def main():
    kamer, p1 = build_kamer()
    vp, p2 = build_vp()
    data = {"peildatum": "2026-12-29",
            "assemblies": {
                "kamer": {"coverage": COVERAGE["kamer"], "votes": kamer},
                "vlaamsparlement": {"coverage": COVERAGE["vlaamsparlement"], "votes": vp}}}
    (DATA / "stemgedrag.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    for a, vs in (("kamer", kamer), ("vlaamsparlement", vp)):
        tot = sum(len(v["votes"]) + len(v["unmatched"]) for v in vs)
        print(f"{a}: {len(vs)} stemmingen, {tot} stemmen in lijsten, "
              f"{sum(len(v['unmatched']) for v in vs)} niet-gematcht")
    for p in p1 + p2:
        print("PROBLEEM:", p)
    if p1 + p2:
        sys.exit(1)


if __name__ == "__main__":
    main()

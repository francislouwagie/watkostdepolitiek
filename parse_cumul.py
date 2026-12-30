#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Zet de nevenmandaten-dataset (../files/dataset-cumul-mandaten.md, deel 3 en 4)
om naar data/nevenmandaten.json — de datalaag voor de cumul-blokken op de
profielen en het overzichtsblok op de totaaloverzichtpagina.

De dataset blijft de enige bron: dit script typt niets over en rekent niets
uit; het structureert alleen. Statussen worden geclassificeerd naar de drie
labels uit deel 5 van de dataset ("actief" / "titelvoerend, niet
uitgeoefend" / "beëindigd") plus de door deel 5 zelf voorgeschreven
aanduiding "stand [referentiejaar] — actualiteit niet bevestigd" voor
mandaten zonder bevestigde actualiteit. De volledige oorspronkelijke
statustekst blijft per regel bewaard en wordt mee getoond.

Draaien:  python3 parse_cumul.py   (schrijft data/nevenmandaten.json)
"""
import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import urlparse

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
SRC = BASE.parent / "files" / "dataset-cumul-mandaten.md"

CHECKED = "29 december 2026"
HEADER_DEFAULT = ("Bron: mandatenlijst Rekenhof, referentiejaar 2024 "
                  "(gepubliceerd februari 2026), gecontroleerd op 29 december 2026. "
                  "De aangiften over 2025 verschijnen in februari 2027.")
HEADER_PARL = ("Bron: mandatenlijst Rekenhof, referentiejaar 2024 "
               "(gepubliceerd februari 2026), gecontroleerd op 30 december 2026. "
               "De aangiften over 2025 verschijnen in februari 2027.")
HEADER_BRUSSELS_2025 = ("Bronnen: verklaring van het Brussels Parlement 2026, referentiejaar 2025 "
                        "(gepubliceerd september 2026), naast de federale mandatenlijst van het "
                        "Rekenhof over 2024 (gepubliceerd februari 2026), gecontroleerd op "
                        "29 december 2026.")
HEADER_SIMONET = ("Bronnen: verklaring van het Brussels Parlement 2026, referentiejaar 2025 "
                  "(gepubliceerd september 2026), en de federale mandatenlijst van het Rekenhof, "
                  "referentiejaar 2024 (gepubliceerd februari 2026), gecontroleerd op "
                  "29 december 2026.")
HEADER_BEENDERS = ("Er bestaat voor 2024 geen aangifte van deze persoon op Cumuleo; de meest "
                   "recente verklaring is de federale verklaring 2021, referentiejaar 2019. "
                   "Gecontroleerd op 29 december 2026.")

HEADER_OVERRIDES = {
    "eleonore-simonet": HEADER_SIMONET,
    "ahmed-laaouej": HEADER_BRUSSELS_2025,
    "karine-lalieux": HEADER_BRUSSELS_2025,
    "rob-beenders": HEADER_BEENDERS,
}
REF_YEAR_OVERRIDES = {
    "eleonore-simonet": 2025,
    "ahmed-laaouej": 2025,
    "karine-lalieux": 2025,
    "rob-beenders": 2019,
}
# Classificatie-correcties na handmatige controle van alle regels
# (sleutel: slug, waarde: (zoektekst in de instelling, status)).
STATUS_OVERRIDES = {
    "gregor-freches": [("Parlament der Deutschsprachigen Gemeinschaft", "titelvoerend")],
}


def norm(s):
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return s.lower().strip()


def slugify(name):
    s = norm(name)
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s


def strip_md(s):
    s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)
    s = re.sub(r"\*([^*\n]+)\*", r"\1", s)
    return s.strip()


def classify_paid(raw):
    p = strip_md(raw).lower()
    if p.startswith("ja"):
        return "ja"
    if p.startswith("nee"):
        return "nee"
    if p.startswith("onbekend"):
        return "onbekend"
    if "betwist" in p or "tegenstrijdig" in p:
        return "betwist"
    return "onbekend"


MONTHS = (r"(?:jan(?:uari)?|feb(?:ruari)?|mrt|maart|apr(?:il)?|mei|jun(?:i)?|jul(?:i)?|"
          r"aug(?:ustus)?|sep(?:t)?(?:ember)?|okt(?:ober)?|nov(?:ember)?|dec(?:ember)?)")


def extract_end(status_raw, period_raw):
    """Einddatum voor het label 'beëindigd op …': alleen een volledige
    datum (dag maand jaar, of maand jaar) uit de statustekst, anders uit
    het einddeel van de periode. Niets raden."""
    for text in (status_raw, period_raw):
        t = strip_md(text)
        m = re.search(r"(\d{1,2}\s+" + MONTHS + r"\s+\d{4})", t, flags=re.I)
        if m:
            return m.group(1)
        m = re.search(r"((?:" + MONTHS + r")\s+\d{4})", t, flags=re.I)
        if m:
            return m.group(1)
    return None


def classify_status(status_raw, period_raw):
    s = strip_md(status_raw).lower()
    if "niet opnieuw titelvoerend" in s:
        return "beeindigd"
    if "titelvoerend" in s and any(w in s for w in ("verder", "voortgezet", "nog actief")):
        return "titelvoerend"
    if s.startswith("beëindigd") or s.startswith("beeindigd"):
        return "beeindigd"
    if "actief (titelvoerend" in s:
        return "titelvoerend"
    if "titelvoerend" in s or "verhinderd" in s:
        return "titelvoerend"
    if "tegenstrijdig" in s:
        return "stand"
    if ("stand" in s or "niet bevestigd" in s or "niet te bevestigen" in s
            or "alleen vastgesteld" in s or "alleen in de cumuleo" in s):
        return "stand"
    if any(w in s for w in ("nog actief", "actief", "voortgezet", "voortduurt", "combineert")):
        return "actief"
    if "beëindigd" in s or "beeindigd" in s or "einde" in s:
        return "beeindigd"
    return "stand"


def classify_verification(staving_raw):
    s = strip_md(staving_raw).lower()
    if "dubbel gestaafd" in s or "deels dubbel" in s:
        return "gemengd" if "deels dubbel" in s else "dubbel"
    if ("één bron" in s or "een bron" in s or "één onafhankelijke bron" in s
            or "alleen vastgesteld" in s or "registerfragment" in s):
        return "een-bron"
    if "aangifte" in s or "aangiftes" in s or "aangiften" in s:
        return "een-bron"
    return "gemengd"


def extract_sources(staving_raw):
    urls = re.findall(r"https?://[^\s)]+", staving_raw)
    out, seen = [], set()
    for u in urls:
        u = u.rstrip(".,;")
        if u in seen:
            continue
        seen.add(u)
        host = urlparse(u).netloc
        if host.startswith("www."):
            host = host[4:]
        out.append({"label": host, "url": u})
    return out


def extract_row_note(staving_raw):
    """Tegenstrijdigheden en spanningen uit de stavingskolom worden in het
    blok zelf getoond (deel 5, punt 4): haal het relevante tekstdeel op."""
    t = strip_md(staving_raw)
    low = t.lower()
    idx = -1
    for marker in ("tegenstrijdig", "spanning", "ambigu"):
        i = low.find(marker)
        if i >= 0 and (idx < 0 or i < idx):
            idx = i
    if idx < 0:
        return None
    # terug naar het begin van de zin/het segment
    start = max(t.rfind("; ", 0, idx), t.rfind(". ", 0, idx))
    start = start + 2 if start >= 0 else 0
    # een eventuele vette markering aan het begin van het segment meenemen
    seg = t[start:].strip()
    return seg[:600]


def parse_fiches(text):
    chunks = re.split(r"\n(?=#### )", text)
    fiches = []
    for chunk in chunks:
        m = re.match(r"#### (.+)", chunk)
        if not m:
            continue
        heading = m.group(1).strip()
        name = heading.split(" (")[0].strip()
        gap = None
        if "GAT (429)" in heading:
            gap = "429"
        elif "GEEN AANGIFTE 2024" in heading:
            gap = "geen-aangifte-2024"
        body = chunk[m.end():]
        lines = body.split("\n")
        cumuleo_url = None
        intro_note = None
        intro = []
        rows = []
        notes = []
        closing = None
        in_table = False
        table_done = False
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("|"):
                cells = [c.strip() for c in stripped.strip("|").split("|")]
                if cells and cells[0] == "Instelling":
                    in_table = True
                    continue
                if in_table and set("".join(cells)) <= set("-: "):
                    continue
                if in_table:
                    if len(cells) != 7:
                        print(f"WAARSCHUWING: {name}: rij met {len(cells)} cellen: {stripped[:80]}")
                        continue
                    org, role, paid_r, amount_r, period_r, status_r, staving_r = cells
                    status = classify_status(status_r, period_r)
                    rec_slug = slugify(name)
                    for needle, forced in STATUS_OVERRIDES.get(rec_slug, []):
                        if needle.lower() in org.lower():
                            status = forced
                    amount = None if amount_r in ("—", "-", "") else strip_md(amount_r)
                    row = {
                        "org": strip_md(org),
                        "role": strip_md(role),
                        "paid": classify_paid(paid_r),
                        "paid_raw": strip_md(paid_r),
                        "amount": amount,
                        "amount_raw": strip_md(amount_r),
                        "period": strip_md(period_r),
                        "status": status,
                        "status_text": strip_md(status_r),
                        "end": extract_end(status_r, period_r) if status == "beeindigd" else None,
                        "verification": classify_verification(staving_r),
                        "sources": extract_sources(staving_r),
                    }
                    if row["verification"] == "een-bron":
                        # deel 5: het grijze label "alleen aangifte" geldt alleen
                        # als de aangifte echt de enige bron is
                        row["single"] = ("aangifte" if re.search(
                            r"aangifte|cumuleo|register", staving_r.lower()) else "bron")
                    note = extract_row_note(staving_r)
                    if note:
                        row["note"] = note
                    rows.append(row)
                    table_done = True
                continue
            if in_table and stripped == "":
                in_table = False
                continue
            if not table_done:
                if not stripped:
                    continue
                if stripped.startswith("Cumuleo"):
                    um = re.search(r"(https?://[^\s)]+)", stripped)
                    if um:
                        cumuleo_url = um.group(1).rstrip(".,;")
                        rest = stripped[um.end():].strip()
                        rest = rest.lstrip("—- ").strip()
                        if rest:
                            intro_note = strip_md(rest)
                    else:
                        intro.append(strip_md(stripped))
                    continue
                intro.append(strip_md(stripped))
            else:
                if not stripped:
                    continue
                if stripped.startswith("#") or stripped.startswith("Verklaring") \
                        or stripped in ("---", "***", "___"):
                    # sectiekoppen en sectie-verklaringen horen niet bij de fiche
                    continue
                txt = stripped
                if txt.startswith("*") and txt.endswith("*") and len(txt) > 2:
                    txt = txt[1:-1].strip()
                txt = strip_md(txt)
                if txt.startswith("Slotregel:"):
                    closing = txt[len("Slotregel:"):].strip()
                else:
                    notes.append(txt)
        fiches.append({
            "name": name,
            "gap": gap,
            "cumuleo_url": cumuleo_url,
            "intro_note": intro_note,
            "intro": intro,
            "rows": rows,
            "notes": notes,
            "closing": closing,
        })
    return fiches


def parse_contradictions(text):
    m = re.search(r"\n## 4\. .*?(?=\n## 5\.)", text, flags=re.S)
    if not m:
        return [], []
    sec = m.group(0)
    contra = []
    for cm in re.finditer(r"\n(\d+)\.\s+\*\*(.+?):\*\*\s*(.+?)(?=\n\d+\.\s+\*\*|\n\n\*\*Gaten|\Z)",
                          sec, flags=re.S):
        contra.append({"title": cm.group(2).strip(),
                       "text": strip_md(" ".join(cm.group(3).split()))})
    gaps = []
    gi = sec.find("Gaten die een vervolgronde moet dichten")
    if gi >= 0:
        for line in sec[gi:].split("\n"):
            line = line.strip()
            if line.startswith("- "):
                gaps.append(strip_md(line[2:]))
    return contra, gaps


OVERVIEW = {
    "title": {
        "nl": "Nevenmandaten: wie zetelt nog elders?",
        "fr": "Mandats accessoires: qui siège encore ailleurs?",
        "de": "Nebenmandate: Wer sitzt noch anderswo?",
        "en": "Secondary mandates: who holds office elsewhere?",
    },
    "intro": {
        "nl": "Ministers en staatssecretarissen moeten al hun mandaten, ambten en beroepen aangeven bij het Rekenhof, ook onbezoldigde en private. De mandatenlijsten zijn openbaar. Hieronder staat wat die aangiften over de 46 regeringsleden laten zien. Let op de tijdskloof: het meest recente referentiejaar is 2024, van vóór de huidige regeringen; de meeste bezoldigde nevenmandaten eindigden bij het aantreden als minister. De bedragen en vorken worden bewust niet opgeteld: de meeste nevenmandaten zijn alleen als vork gepubliceerd, dus een totaal zou een schatting zijn.",
        "fr": "Les ministres et secrétaires d'État doivent déclarer l'ensemble de leurs mandats, fonctions et professions à la Cour des comptes, y compris les mandats non rémunérés et privés. Ces listes de mandats sont publiques. Voici ce que ces déclarations montrent pour les 46 membres des gouvernements. Attention au décalage temporel: l'année de référence la plus récente est 2024, antérieure aux gouvernements actuels; la plupart des mandats accessoires rémunérés ont pris fin lors de l'entrée en fonction comme ministre. Les montants et fourchettes ne sont délibérément pas additionnés: la plupart des mandats accessoires ne sont publiés que sous forme de fourchette, un total serait donc une estimation.",
        "de": "Minister und Staatssekretäre müssen alle ihre Mandate, Ämter und Berufe beim Rechnungshof angeben, auch unbesoldete und private. Diese Mandatslisten sind öffentlich. Unten steht, was diese Erklärungen über die 46 Regierungsmitglieder zeigen. Achtung, Zeitlücke: Das jüngste Referenzjahr ist 2024, vor den heutigen Regierungen; die meisten besoldeten Nebenmandate endeten beim Amtsantritt als Minister. Die Beträge und Spannen werden bewusst nicht addiert: Die meisten Nebenmandate sind nur als Spanne veröffentlicht, eine Summe wäre daher eine Schätzung.",
        "en": "Ministers and state secretaries must declare all their mandates, offices and professions to the Court of Audit, including unpaid and private ones. These mandate lists are public. Below is what those declarations show for the 46 government members. Mind the time gap: the most recent reference year is 2024, before the current governments; most paid secondary mandates ended when they took office as minister. The amounts and ranges are deliberately not added up: most secondary mandates are published only as a range, so a total would be an estimate.",
    },
    "counts": [
        {"n": 38,
         "label": {"nl": "van de 46 hebben minstens één bezoldigd nevenmandaat in hun meest recente aangifte",
                   "fr": "sur 46 ont au moins un mandat accessoire rémunéré dans leur déclaration la plus récente",
                   "de": "von 46 haben mindestens ein besoldetes Nebenmandat in ihrer jüngsten Erklärung",
                   "en": "of the 46 have at least one paid secondary mandate in their most recent declaration"},
         "names": "De Wever, Jambon, Clarinval, Prévot, Van Peteghem, Francken, Van Bossuyt, Quintin, Simonet, Bihet, Crucke, Matz, Verlinden (federaal); Diependaele, Depraetere, Weyts, Demir, Gennez, De Ridder, Van Achter (Vlaams); Dolimont, Desquesnes, Jeholet, Coppieters, Galant, Lescrenier, Neven, Dalcq, Degryse, Glatigny (Waals/Franse Gemeenschap); Dilliès, Laaouej, Van den Brandt, De Smedt, Henry, Lalieux (Brussel); Franssen, Freches (Duitstalig)"},
        {"n": 6,
         "label": {"nl": "van de 46 hebben vastgesteld geen bezoldigd nevenmandaat in het referentiejaar",
                   "fr": "sur 46 n'ont, de manière établie, aucun mandat accessoire rémunéré dans l'année de référence",
                   "de": "von 46 haben nachweislich kein besoldetes Nebenmandat im Referenzjahr",
                   "en": "of the 46 demonstrably have no paid secondary mandate in the reference year"},
         "names": "Vandenbroucke (federaal), Crevits en Brouns (Vlaams), Persoons (Brussel), Paasch en Klinkenberg (Duitstalig)"},
        {"n": 2,
         "label": {"nl": "van de 46 zijn niet vast te stellen: er bestaat voor hen geen verklaring over 2024, dus er valt niets te lezen en er is nergens iets geraden",
                   "fr": "sur 46 ne peuvent pas être établis: il n'existe pour eux aucune déclaration sur 2024, il n'y a donc rien à lire et rien n'a été deviné",
                   "de": "von 46 sind nicht feststellbar: Für sie existiert keine Erklärung über 2024, es gibt also nichts zu lesen und es wurde nirgends geraten",
                   "en": "of the 46 cannot be established: no declaration over 2024 exists for them, so there is nothing to read and nothing has been guessed anywhere"},
         "names": "Beenders (federaal), Hublet (Brussel)"},
    ],
    "still_active": {
        "nl": "Wat er vandaag nog echt doorloopt naast het ambt is klein en bevestigd met een tweede bron: uitgeoefende bezoldigde nevenmandaten bij Simonet (gemeenteraad en politieraad Sint-Lambrechts-Woluwe), Verlinden (voorzitter gemeenteraad Schoten), Demir (gemeenteraad Genk) en Van Bossuyt (gemeenteraad Gent). Daarnaast houden zes ministers een titelvoerend maar niet-uitgeoefend burgemeestersambt aan: De Wever (Antwerpen), Prévot (Namen), Francken (Lubbeek), Jambon (Brasschaat), Van Peteghem (Nazareth-De Pinte) en Clarinval (Bièvre, verhinderd burgemeester). Of een verhinderd burgemeester tijdens de verhindering iets ontvangt, is nergens dubbel gestaafd en wordt dus nergens als bedrag getoond.",
        "fr": "Ce qui se poursuit réellement aujourd'hui à côté de la fonction est limité et confirmé par une deuxième source: des mandats accessoires rémunérés exercés chez Simonet (conseil communal et conseil de police de Woluwe-Saint-Lambert), Verlinden (présidente du conseil communal de Schoten), Demir (conseil communal de Genk) et Van Bossuyt (conseil communal de Gand). Six ministres conservent en outre un mayorat titulaire mais non exercé: De Wever (Anvers), Prévot (Namur), Francken (Lubbeek), Jambon (Brasschaat), Van Peteghem (Nazareth-De Pinte) et Clarinval (Bièvre, bourgmestre empêché). Nulle part il n'est doublement étayé qu'un bourgmestre empêché perçoive quelque chose pendant l'empêchement; ce n'est donc montré comme montant nulle part.",
        "de": "Was heute neben dem Amt wirklich weiterläuft, ist klein und mit einer zweiten Quelle bestätigt: ausgeübte besoldete Nebenmandate bei Simonet (Gemeinderat und Polizeirat Sint-Lambrechts-Woluwe), Verlinden (Vorsitzende des Gemeinderats Schoten), Demir (Gemeinderat Genk) und Van Bossuyt (Gemeinderat Gent). Daneben behalten sechs Minister ein titelführendes, aber nicht ausgeübtes Bürgermeisteramt: De Wever (Antwerpen), Prévot (Namur), Francken (Lubbeek), Jambon (Brasschaat), Van Peteghem (Nazareth-De Pinte) und Clarinval (Bièvre, verhinderter Bürgermeister). Ob ein verhinderter Bürgermeister während der Verhinderung etwas erhält, ist nirgends doppelt belegt und wird daher nirgends als Betrag gezeigt.",
        "en": "What genuinely continues alongside the office today is small and confirmed by a second source: exercised paid secondary mandates for Simonet (municipal council and police council of Sint-Lambrechts-Woluwe), Verlinden (chair of the Schoten municipal council), Demir (Genk municipal council) and Van Bossuyt (Ghent municipal council). Six ministers also retain a title-holding but unexercised mayoralty: De Wever (Antwerp), Prévot (Namur), Francken (Lubbeek), Jambon (Brasschaat), Van Peteghem (Nazareth-De Pinte) and Clarinval (Bièvre, prevented mayor). Whether a prevented mayor receives anything during the prevention is nowhere doubly sourced, so it is shown as an amount nowhere.",
    },
}


def main():
    text = SRC.read_text(encoding="utf-8")
    # naam -> slug uit de bestaande people-bestanden
    people = []
    for f in sorted(DATA.glob("people-*.json")):
        people += json.loads(f.read_text(encoding="utf-8"))
    by_norm = {norm(p["name"]): p["slug"] for p in people}

    def section_segment(number):
        """Tekst van een deel (bv. '## 8.') tot het volgende deel of het
        einde van het bestand; leeg als het deel er niet is."""
        m = re.search(r"\n## " + re.escape(number) + r"\. ", text)
        if not m:
            return ""
        rest = text[m.start() + 1:]
        m2 = re.search(r"\n## \d+\. ", rest[3:])
        return rest[:m2.start() + 1] if m2 else rest

    records = {}
    # Deel 3 (ministers) staat vóór deel 4; de delen 8 en 9 (ronde 4:
    # Kamer en Vlaams Parlement) staan achteraan het bestand.
    segments = [(text.split("\n## 4. ")[0], None),
                (section_segment("8"), "kamer"),
                (section_segment("9"), "vlaamsparlement")]
    for segment, assembly in segments:
        if not segment:
            continue
        for fiche in parse_fiches(segment):
            slug = by_norm.get(norm(fiche["name"])) or slugify(fiche["name"])
            rec = {
                "name": fiche["name"],
                "matched": norm(fiche["name"]) in by_norm,
                "ref_year": REF_YEAR_OVERRIDES.get(slug, 2024),
                "header": HEADER_OVERRIDES.get(
                    slug, HEADER_PARL if assembly else HEADER_DEFAULT),
                "gap": fiche["gap"],
                "cumuleo_url": fiche["cumuleo_url"],
                "intro_note": fiche["intro_note"],
                "intro": fiche["intro"],
                "rows": fiche["rows"],
                "notes": fiche["notes"],
                "closing": fiche["closing"],
            }
            if assembly:
                rec["assembly"] = assembly
            records[slug] = rec

    contra, gaps = parse_contradictions(text)
    overview = dict(OVERVIEW)
    overview["contradictions"] = contra
    overview["gaps"] = gaps

    # Tellingen voor de parlementsleden (ronde 4), in dezelfde vorm als
    # de ministerstelling in deel 2: minstens één bezoldigd nevenmandaat
    # vastgesteld (bedrag of vork uit de aangifte gelezen), vastgesteld
    # geen, of niet vast te stellen (gat).
    def summarize(assembly):
        bez, geen, onbekend = [], [], []
        for rec in records.values():
            if rec.get("assembly") != assembly:
                continue
            if rec.get("gap"):
                onbekend.append(rec["name"])
            elif any(r["paid"] == "ja" for r in rec["rows"]):
                bez.append(rec["name"])
            elif rec["rows"] or rec.get("closing") or any(
                    "geen nevenmandaten" in s for s in rec.get("intro", [])):
                geen.append(rec["name"])
            else:
                onbekend.append(rec["name"])
        def entry(names):
            return {"n": len(names), "names": ", ".join(sorted(names))}
        return {"bezoldigd": entry(bez), "geen": entry(geen),
                "onbekend": entry(onbekend)}
    parliament = {"kamer": summarize("kamer"),
                  "vlaamsparlement": summarize("vlaamsparlement")}

    out = {
        "source": "files/dataset-cumul-mandaten.md (delen 3, 4, 8 en 9), omgezet door parse_cumul.py",
        "checked_date": CHECKED,
        "records": records,
        "overview": overview,
        "parliament": parliament,
    }
    dest = DATA / "nevenmandaten.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True),
                    encoding="utf-8")
    matched = sum(1 for r in records.values() if r["matched"])
    total_rows = sum(len(r["rows"]) for r in records.values())
    print(f"{len(records)} fiches, {matched} gematcht aan een siteprofiel, {total_rows} regels")
    for slug, r in records.items():
        if not r["matched"]:
            print(f"  NIET GEMATCHT: {slug} ({r['name']})")
    site_slugs = {p["slug"] for p in people
                  if any(m["gov"] in ("federaal", "vlaanderen", "wallonie", "brussel", "fwb", "dg")
                         for m in p["mandates"])}
    for slug in sorted(site_slugs - set(records)):
        print(f"  PROFIEL ZONDER FICHE: {slug}")
    parl_slugs = {p["slug"] for p in people
                  if any(m["gov"] in ("kamer", "vlaamsparlement") for m in p["mandates"])
                  and p.get("type") == "parlementslid"}
    for slug in sorted(parl_slugs - set(records)):
        print(f"  PARLEMENTSPROFIEL ZONDER FICHE: {slug}")
    for asm, tot in (("kamer", 150), ("vlaamsparlement", 124)):
        s = parliament[asm]
        print(f"{asm}: {s['bezoldigd']['n']} bezoldigd / {s['geen']['n']} geen / "
              f"{s['onbekend']['n']} niet vast te stellen (van {tot})")
    from collections import Counter
    print(Counter(row["status"] for r in records.values() for row in r["rows"]))
    print(Counter(row["paid"] for r in records.values() for row in r["rows"]))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WatKostDePolitiek.be — statische sitegenerator (alleen Python-standaardbibliotheek).

Structuur:
  data/*.json   alle cijfers en teksten (gescheiden van de presentatie)
  ../../files/  de gestaafde datasets; beloftes en controverses worden hieruit
                rechtstreeks geparst, niet overgetypt
  dist/         de gegenereerde, volledig statische site (deploybaar naar Vercel)

Bouw:  python3 build.py
Uitvoer: dist/ met NL als referentie en fr/, de/, en/ als taalstructuren.
"""
import html
import json
import math
import posixpath
import re
import unicodedata
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
FILES = BASE.parent / "files"
DIST = BASE / "dist"

LANGS = ["nl", "fr", "de", "en"]
LANG_PREFIX = {"nl": "", "fr": "fr/", "de": "de/", "en": "en/"}
LANG_NAME = {"nl": "NL", "fr": "FR", "de": "DE", "en": "EN"}

# Extra vaste strings die niet in i18n.json staan (bewust klein gehouden).
EXTRA = {
    "paid_by": {
        "wallonie": {"nl": "Betaald door: het Waals Gewest", "fr": "Payé par: la Région wallonne", "de": "Bezahlt von: der Wallonischen Region", "en": "Paid by: the Walloon Region"},
        "fwb": {"nl": "Betaald door: de Franse Gemeenschap", "fr": "Payé par: la Fédération Wallonie-Bruxelles", "de": "Bezahlt von: der Französischen Gemeinschaft", "en": "Paid by: the French Community"},
    },
    "package_of": {"nl": "Persoonlijk pakket", "fr": "Package personnel", "de": "Persönliches Paket", "en": "Personal package"},
    "cabinet_of": {"nl": "Kabinet", "fr": "Cabinet", "de": "Kabinett", "en": "Cabinet"},
    "calculation": {"nl": "Berekening", "fr": "Calcul", "de": "Berechnung", "en": "Calculation"},
    "exact_amount": {"nl": "Exact", "fr": "Montant exact", "de": "Exakt", "en": "Exact"},
    "gov_total_label": {"nl": "Totaal voor deze regering", "fr": "Total pour ce gouvernement", "de": "Summe für diese Regierung", "en": "Total for this government"},
}


def load_json(name):
    with open(DATA / name, encoding="utf-8") as f:
        return json.load(f)


def fmt_num(v, force_dec=None):
    """Nederlandse getalnotatie: 282682 -> '282.682'; 1041.15 -> '1.041,15'."""
    if v is None:
        return ""
    dec = force_dec
    if dec is None:
        dec = 2 if isinstance(v, float) and v != int(v) else (2 if isinstance(v, float) else 0)
    s = f"{v:,.{dec}f}"  # Engels gegroepeerd, daarna omzetten
    s = s.replace(",", " ").replace(".", ",").replace(" ", ".")
    return s


def fmt_money(v):
    return "€ " + fmt_num(v)


# Leesbare bedragen (netheidsronde 30 december 2026): bedragen vanaf
# € 1 miljoen worden overal op de site in een korte vorm getoond —
# "€ 40,2 miljard", "€ 824,2 miljoen" — omdat de kale vorm met
# puntgroepen (€ 40.200.140.000) op een telefoonscherm niet te lezen
# is. Eén decimaal; EN gebruikt een punt als decimaalteken. Het exacte
# bedrag blijft altijd zichtbaar: als kleine regel onder het kerncijfer
# of als tweede regel in de tabelcel (money_exact_html), of als kleine
# inline-vermelding in een lopende notitie (money_exact_inline).
# Daaronder blijft fmt_money (het exacte bedrag) de hoofdweergave.
SHORT_WORDS = {
    "nl": ("miljard", "miljoen"),
    "fr": ("milliards", "millions"),
    "de": ("Mrd.", "Mio."),
    "en": ("billion", "million"),
}


def fmt_money_short(v, lang):
    """Korte vorm van een bedrag: >= 1 mld '€ 40,2 miljard',
    >= 1 mln '€ 824,2 miljoen'; daaronder het exacte fmt_money."""
    if v is None:
        return ""
    a = abs(v)
    if a >= 1_000_000_000:
        x, word = v / 1e9, SHORT_WORDS[lang][0]
    elif a >= 1_000_000:
        x, word = v / 1e6, SHORT_WORDS[lang][1]
    else:
        return fmt_money(v)
    num = f"{x:,.1f}" if lang == "en" else fmt_num(x, 1)
    return f"€ {num} {word}"


def money_exact_html(v, lang):
    """Kleine blokregel met het exacte bedrag, onder een kerncijfer of
    als tweede regel in een tabelcel. Leeg onder € 1 miljoen: daar is
    de hoofdweergave zelf al het exacte bedrag."""
    if v is None or abs(v) < 1_000_000:
        return ""
    return (f'<span class="exact-amount">{esc(EXTRA["exact_amount"][lang])}: '
            f'{fmt_money(v)}</span>')


def money_exact_inline(v, lang):
    """Kleine inline-vermelding van het exacte bedrag in een lopende
    notitie of tekstregel. Leeg onder € 1 miljoen."""
    if v is None or abs(v) < 1_000_000:
        return ""
    return (f' <span class="exact-amount-inline">({esc(EXTRA["exact_amount"][lang])}: '
            f'{fmt_money(v)})</span>')


MONTHS = {
    "nl": ["januari", "februari", "maart", "april", "mei", "juni", "juli",
           "augustus", "september", "oktober", "november", "december"],
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
           "août", "septembre", "octobre", "novembre", "décembre"],
    "de": ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli",
           "August", "September", "Oktober", "November", "Dezember"],
    "en": ["January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December"],
}


def fmt_date(iso, lang):
    """'2025-02-06' -> '6 februari 2025' (per taal)."""
    y, m, d = iso.split("-")
    return f"{int(d)} {MONTHS[lang][int(m) - 1]} {y}"


def esc(s):
    return html.escape(str(s), quote=True)


def md_inline(text):
    """Minimale inline-markdown: **vet**, *cursief*, [label](url). Eerst escapen."""
    s = esc(text)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)",
               lambda m: f'<a href="{m.group(2)}">{m.group(1)}</a>', s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\w)\*([^*\n]+)\*(?!\w)", r"<em>\1</em>", s)
    return s


def md_block(md):
    """Kleine markdown-naar-HTML-converter voor de dataset-secties
    (paragrafen, citaten, lijsten, tabellen, koppen, vet/cursief/links)."""
    lines = md.split("\n")
    out, para, lst, quote, table = [], [], [], [], []

    def flush_para():
        if para:
            out.append("<p>" + md_inline(" ".join(x.strip() for x in para)) + "</p>")
            para.clear()

    def flush_list():
        if lst:
            out.append("<ul>" + "".join(f"<li>{md_inline(x)}</li>" for x in lst) + "</ul>")
            lst.clear()

    def flush_quote():
        if quote:
            out.append("<blockquote>" + "".join(f"<p>{md_inline(x)}</p>" for x in quote) + "</blockquote>")
            quote.clear()

    def flush_table():
        if table:
            rows = []
            for r in table:
                cells = [c.strip() for c in r.strip().strip("|").split("|")]
                rows.append(cells)
            if len(rows) >= 2 and set(rows[1][0]) <= set("-: "):
                head, body = rows[0], rows[2:]
            else:
                head, body = None, rows
            h = "<table>"
            if head:
                h += "<thead><tr>" + "".join(f"<th>{md_inline(c)}</th>" for c in head) + "</tr></thead>"
            h += "<tbody>"
            for r in body:
                h += "<tr>" + "".join(f"<td>{md_inline(c)}</td>" for c in r) + "</tr>"
            h += "</tbody></table>"
            out.append(h)
            table.clear()

    def flush_all():
        flush_para(); flush_list(); flush_quote(); flush_table()

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("|") and stripped.endswith("|"):
            flush_para(); flush_list(); flush_quote()
            table.append(stripped)
            continue
        flush_table()
        if stripped.startswith(">"):
            flush_para(); flush_list()
            quote.append(stripped.lstrip(">").strip())
            continue
        flush_quote()
        if stripped.startswith("### "):
            flush_para(); flush_list()
            out.append(f"<h4>{md_inline(stripped[4:])}</h4>")
        elif stripped.startswith("## "):
            flush_para(); flush_list()
            out.append(f"<h3>{md_inline(stripped[3:])}</h3>")
        elif re.match(r"^(-{3,}|\*{3,}|_{3,})$", stripped):
            flush_para(); flush_list()
        elif stripped.startswith("- "):
            flush_para()
            lst.append(stripped[2:])
        elif re.match(r"^\d+\.\s", stripped):
            flush_para()
            lst.append(re.sub(r"^\d+\.\s", "", stripped))
        elif stripped == "":
            flush_para(); flush_list()
        else:
            para.append(stripped)
    flush_all()
    return "\n".join(out)


# ---------------------------------------------------------------- data laden
I18N = load_json("i18n.json")
PACKAGES = load_json("packages.json")["packages"]
GOVS = load_json("governments.json")["governments"]
GOV_BY_ID = {g["id"]: g for g in GOVS}
PAGES = load_json("pages.json")
METHOD = load_json("methodology.json")
DIENSTWAGEN = load_json("dienstwagen.json")
CAR_RECORDS = DIENSTWAGEN["records"]
NEVENMANDATEN = load_json("nevenmandaten.json")
CUMUL_RECORDS = NEVENMANDATEN["records"]
CUMUL_OVERVIEW = NEVENMANDATEN["overview"]
# Stemgedrag: alleen naamstemmingen met een door de assemblee zelf
# gepubliceerde namenlijst (zie data/stemgedrag.json en
# files/dataset-stemgedrag.md voor de dekkingsverklaring per assemblee).
NAMANDAAT = load_json("namandaat.json")
KIES = load_json("kiessysteem.json") if (DATA / "kiessysteem.json").exists() else None
BEVOLKING = load_json("bevolkingsgroepen.json") if (DATA / "bevolkingsgroepen.json").exists() else None
KONINGSHUIS = load_json("koningshuis.json")
FUNDING = load_json("partijfinanciering.json") if (DATA / "partijfinanciering.json").exists() else None
GELD = load_json("geld.json") if (DATA / "geld.json").exists() else None
MAYORS = load_json("burgemeesters.json") if (DATA / "burgemeesters.json").exists() else None
# Postcodes per gemeente (ronde 4, punt 14): alleen voor de zoekindex van
# de burgemeesterslaag, niet als gepubliceerd cijfer. Bron: de
# postcodelijst van bpost, zoals overgenomen in de gemeentetabellen van
# aardling.com (opgehaald 30 december 2026); de sleutels zijn
# gemeentenamen, de waarden de postcodes van de gemeente (ook die van de
# deelgemeenten, want daar zoekt de bezoeker op).
POSTCODES = load_json("postcodes.json") if (DATA / "postcodes.json").exists() else {}


def _norm_name(s):
    import unicodedata as _ud
    s = _ud.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return " ".join(s.lower().replace("-", " ").replace("'", " ").split())


def _norm_pc_key(k):
    # In de postcodelijst dragen Waalse gemeenten de Nederlandse naam
    # tussen haakjes achter de Franse ("Liège (Luik)"); die toevoeging
    # valt weg voor de matching.
    return _norm_name(re.sub(r"\s*\([^)]*\)\s*$", "", k or ""))


_POSTCODES_NORM = {_norm_pc_key(k): v for k, v in POSTCODES.items()}
# Naamvarianten tussen de burgemeestersdata (officiële registers, deels
# Frans/Duits) en de postcodelijst (Nederlandse/Franse vormen).
_POSTCODE_ALIASES = {
    "sankt vith": "saint vith", "bullingen": "bullange",
    "kelmis": "la calamine", "amel": "ambleve",
    "bruxelles": "brussel", "ville de bruxelles": "brussel",
    "waimes": "weismes", "enghien": "edingen",
    "ham sur heure nalinnes": "ham sur heure",
    "comines warneton": "komen waasten", "mouscron": "moeskroen",
    "flobecq": "vloesberg",
}


def mayor_postcodes(muni):
    """Postcodes van een gemeente als komma-gescheiden string (voor de
    zoekindex); leeg als de gemeente niet in de postcodelijst staat."""
    key = _norm_name(muni["name"])
    codes = _POSTCODES_NORM.get(key)
    if codes is None and key in _POSTCODE_ALIASES:
        codes = _POSTCODES_NORM.get(_POSTCODE_ALIASES[key])
    return ",".join(codes or [])
STEMGEDRAG = load_json("stemgedrag.json") if (DATA / "stemgedrag.json").exists() else {"assemblies": {}}
VOTES_BY_ASSEMBLY = {a: v.get("votes", []) for a, v in STEMGEDRAG.get("assemblies", {}).items()}
VOTES_BY_SLUG = {}
for _asm, _votes in VOTES_BY_ASSEMBLY.items():
    for _v in _votes:
        for _slug, _own in _v["votes"].items():
            VOTES_BY_SLUG.setdefault(_slug, []).append((_asm, _v, _own))
# Portretfoto's (Wikimedia-hoofdbeelden) per slug; ontbreekt het bestand of
# de slug, dan rendert de site een monogram (zie README, "Portretfoto's").
PHOTOS = load_json("photos.json") if (DATA / "photos.json").exists() else {}
# Partijkleuren en -logo's voor de partijblokken van de assemblees en de
# partijpagina's (zie data/parties.json; logo's uitsluitend echte
# partijlogo's van Wikimedia Commons, anders een lettertegel).
PARTIES = load_json("parties.json")["parties"] if (DATA / "parties.json").exists() else {}

PEOPLE = []
for f in sorted(DATA.glob("people-*.json")):
    PEOPLE += load_json(f.name)
PEOPLE_BY_SLUG = {p["slug"]: p for p in PEOPLE}
PEOPLE_BY_NAME = {p["name"]: p for p in PEOPLE}
GOV_ORDER = ["federaal", "vlaanderen", "wallonie", "brussel", "fwb", "dg"]


def t(lang, key):
    return I18N[lang][key]


def pick(obj, lang):
    """Haal de taalversie uit een {nl,fr,de,en}-veld; val terug op nl."""
    if isinstance(obj, dict):
        return obj.get(lang) or obj.get("nl") or ""
    return obj or ""


# ------------------------------------------------------------- beloftes parsen
SKIP_SECTIONS = ("Overzicht", "Wat niet lukte", "Gevonden", "Wat niet gevonden",
                 "Telling", "Hardst aantoonbaar")


def parse_promises():
    promises = []
    jobs = [("b1", FILES / "dataset-beloftes-regeerakkoord.md"),
            ("b2", FILES / "dataset-beloftes-batch2-verstreken-deadlines.md"),
            ("b3", FILES / "dataset-beloftes-batch3-aanvulling.md")]
    for batch, path in jobs:
        text = path.read_text(encoding="utf-8")
        chunks = re.split(r"\n(?=## )", text)
        for chunk in chunks:
            m = re.match(r"## (\d+)\.\s*(.+)", chunk)
            if not m:
                continue
            title = m.group(2).strip()
            if title.startswith(SKIP_SECTIONS):
                continue
            body = chunk[m.end():].strip()
            # verwijder een eventueel volgend H1-blok (batch 1: "# Wat niet lukte")
            body = re.split(r"\n# ", body)[0].strip()
            minister = ""
            mm = re.search(r"\*\*Verantwoordelijke minister:\*\*\s*([^(.\n]+)", body)
            if mm:
                minister = mm.group(1).strip().rstrip(",")
            status = ""
            ms = re.search(r"\*\*Status:\s*(.+?)\*\*", body)
            if ms:
                status = ms.group(1).strip()
            else:
                ms2 = re.search(r"\*\*Status:\*\*\s*(.+)", body)
                if ms2:
                    status = ms2.group(1).strip()
            deadline = ""
            md_ = re.search(r"\*\*Beloofde deadline:\*\*\s*(.+)", body)
            if md_:
                deadline = md_.group(1).strip()
            # meta-regels uit de body halen (staan in de kaartkop); in batch 2
            # staat het officiële bewijs op dezelfde regel als de status, dus
            # daar alleen het vette statusdeel weghalen, niet de hele regel.
            body_clean = re.sub(r"\*\*Verantwoordelijke minister:\*\*.*\n?", "", body)
            body_clean = re.sub(r"^\*\*Status:\*\*.*\n?", "", body_clean, flags=re.M)
            body_clean = re.sub(r"\*\*Status:\s*.+?\*\*", "", body_clean)
            body_clean = re.sub(r"\*\*Beloofde deadline:\*\*.*\n?", "", body_clean)
            person = PEOPLE_BY_NAME.get(minister)
            promises.append({
                "batch": batch,
                "num": int(m.group(1)),
                "anchor": f"belofte-{batch}-{m.group(1)}",
                "title": title,
                "minister": minister,
                "slug": person["slug"] if person else None,
                "status": status,
                "deadline": deadline,
                "body_md": body_clean,
            })
    return promises


PROMISES = parse_promises()
PROMISES_BY_SLUG = {}
for pr in PROMISES:
    if pr["slug"]:
        PROMISES_BY_SLUG.setdefault(pr["slug"], []).append(pr)


def parse_controversies():
    text = (FILES / "dataset-controverses-verlinden.md").read_text(encoding="utf-8")
    text = text.split("\n## Niet opgenomen")[0]
    chunks = re.split(r"\n(?=### )", text)
    cases = []
    for chunk in chunks:
        m = re.match(r"### ((?:A|B)\d+)\.\s*(.+)", chunk)
        if not m:
            continue
        body = chunk[m.end():].strip()
        body = re.sub(r"^## Deel.*$", "", body, flags=re.M)
        cases.append({"code": m.group(1), "title": m.group(2).strip(), "body_md": body})
    return cases


CONTROVERSIES = parse_controversies()


# ------------------------------------------------------------------- helpers
def rel_href(current_full, target_full):
    start = posixpath.dirname(current_full) or "."
    return posixpath.relpath(target_full, start)


def label_chip(item, lang):
    lab = item.get("label")
    if not lab:
        return ""
    return f'<span class="chip chip-{lab}">{esc(t(lang, "label_" + lab))}</span>'


def kind_chip(item, lang):
    kind = item.get("kind")
    if not kind:
        return ""
    return f'<span class="chip chip-kind">{esc(t(lang, "kind_" + kind))}</span>'


def camp_chip(mandate, lang):
    """Meerderheid/oppositie-etiket bij een parlementair mandaat (ontwerpregel
    parlementslaag: de parlementaire rol wordt expliciet vermeld)."""
    camp = mandate.get("camp")
    if camp == "meerderheid":
        return f' <span class="chip chip-meerderheid">{esc(t(lang, "camp_majority"))}</span>'
    if camp == "oppositie":
        return f' <span class="chip chip-oppositie">{esc(t(lang, "camp_opposition"))}</span>'
    return ""


def is_mp(person):
    """Parlementslid (geen uitvoerende macht): expliciet veld in de data, of
    een mandaat met een camp-vermelding (meerderheid/oppositie)."""
    if person.get("type") == "parlementslid":
        return True
    return any(m.get("camp") for m in person.get("mandates", []))


def mandate_type(mandate):
    """Leid het mandaattype af uit de overheidslaag en de Nederlandse
    role-tekst van het mandaat. Het type bepaalt welke uitleg de info-'i'
    naast de mandaatregel op het profiel toont (sleutel
    'mandate_info_<type>' in i18n.json). De classificatie steunt alleen op
    de functietitels die al in de data staan; er wordt geen enkele
    bevoegdheid bijverzonnen. Een rol die in geen type past, laat de bouw
    bewust falen in plaats van een profiel zonder uitleg op te leveren."""
    gov = mandate["gov"]
    if gov == "kamer":
        return "kamerlid"
    if gov == "vlaamsparlement":
        return "vlaams_volksvertegenwoordiger"
    if gov == "senaat":
        return "senator"
    if gov == "waalsparlement":
        return "waals_parlementslid"
    if gov == "brusselsparlement":
        return "brussels_parlementslid"
    if gov == "fwbparlement":
        return "fwb_parlementslid"
    if gov == "dgparlement":
        return "dg_parlementslid"
    if gov == "europarlement":
        return "europarlementslid"
    low = (mandate["role"].get("nl") or "").strip().lower()
    if low.startswith("eerste minister"):
        return "eerste_minister"
    if "vice-eersteminister" in low:
        return "vice_eersteminister"
    if low.startswith("minister-president"):
        return "minister_president"
    if low.startswith(("viceminister-president", "vicepresident",
                        "vice-president", "eerste vice-president")):
        return "viceminister_president"
    if "staatssecretaris" in low:
        return "staatssecretaris"
    if low.startswith("minister"):
        return "minister"
    raise ValueError(f"Onbekend mandaattype voor rol {mandate['role']!r} ({gov})")


# ------------------------------------------------------- partijen (assemblees)
def party_slug(party):
    """URL-veilige slug voor een partijnaam ('Les Engagés' -> 'les-engages',
    'cd&v' -> 'cdv', 'DéFI' -> 'defi', 'Team Fouad Ahidar' ->
    'team-fouad-ahidar')."""
    s = unicodedata.normalize("NFKD", party or "")
    s = s.encode("ascii", "ignore").decode("ascii").lower().replace("&", "")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "onafhankelijk"


def party_path(gov_id, party):
    """Pad (zonder taalprefix) van de partijpagina van een partij in een
    assemblee: regeringen/<assemblee>/<partij>.html. Een partij die in beide
    assemblees zit, krijgt zo per assemblee een eigen pagina."""
    return f"regeringen/{gov_id}/{party_slug(party)}.html"


def surname_key(name):
    """Sorteersleutel voor de alfabetische ledenlijst op een partijpagina:
    op familienaam (laatste naamdeel), daarna op de volledige naam."""
    parts = (name or "").split()
    return ((parts[-1] if parts else "").lower(), (name or "").lower())


def party_groups(gov_id):
    """Partijgroepen van een assemblee, in de volgorde van de partijknoppen
    op de assembleepagina: eerst de meerderheidspartijen, dan de
    oppositiepartijen, binnen elk blok van groot naar klein naar zetels
    (bij een gelijk aantal op partijnaam). Per groep de partijnaam, het kamp
    (None als een partij uitzonderlijk in beide kampen zou voorkomen) en de
    leden alfabetisch op familienaam. Onafhankelijke leden vormen in de data
    de groep 'Onafhankelijk' en krijgen zo dezelfde behandeling."""
    groups = {}
    for p in PEOPLE:
        for m in p["mandates"]:
            if m["gov"] == gov_id:
                g = groups.setdefault(p["party"],
                                      {"party": p["party"], "camps": set(), "members": []})
                g["camps"].add(m.get("camp"))
                g["members"].append(p)
    out = []
    for g in groups.values():
        g["members"].sort(key=lambda p: surname_key(p["name"]))
        g["camp"] = g["camps"].pop() if len(g["camps"]) == 1 else None
        out.append(g)
    out.sort(key=lambda g: (0 if g["camp"] == "meerderheid" else 1,
                            -len(g["members"]), g["party"].lower()))
    return out


def party_total(gov_id, count):
    """Totale kost van een partij in een assemblee. Elk parlementslid van de
    assemblee heeft hetzelfde dubbel gestaafde pakket (packages.json), dus
    het partijtotaal is zetels × het pakket per jaar; de partijtotalen van
    een assemblee tellen exact op tot haar personal_total."""
    return PACKAGES[gov_id]["total_year"] * count


def party_info(party):
    """Kleur- en logogegevens van een partij uit data/parties.json.
    Onbekende partijen vallen terug op neutraal grijs zonder logo."""
    return PARTIES.get(party) or {"color": "#9AA0A6"}


def party_visual_html(party, full, cls="party-logo"):
    """Rechterkant van een partijblok of partijpaginakop: het echte
    partijlogo (Wikimedia Commons, zie data/parties.json), of een
    lettertegel in de partijkleur waar geen vrij logo bestaat. Nooit een
    verzonnen of nagemaakt beeldmerk; 'Onafhankelijk' krijgt niets."""
    info = party_info(party)
    logo = info.get("logo")
    if logo:
        src = rel_href(full, logo["file"])
        return (f'<img class="{cls}" src="{src}" alt="{esc(party)}" '
                f'loading="lazy">')
    if info.get("tile"):
        return (f'<span class="party-tile" style="background:{esc(info["color"])}" '
                f'aria-hidden="true">{esc(info["tile"])}</span>')
    return ""


def party_logo_credit_html(party):
    """Bronvermelding van het partijlogo op de partijpagina (zelfde
    conventie als bij de portretfoto's)."""
    logo = party_info(party).get("logo")
    if not logo:
        return ""
    return (f'<p class="logo-credit">Logo: <a href="{esc(logo["page"])}" '
            f'rel="noopener">{esc(logo.get("credit") or "Wikimedia Commons")}</a>'
            f' / {esc(logo.get("license", ""))}</p>')


def sources_html(sources):
    if not sources:
        return ""
    items = "".join(
        f'<li><a href="{esc(s["url"])}" rel="noopener">{esc(s["label"])}</a></li>'
        for s in sources)
    return f'<ul class="sources">{items}</ul>'


# ------------------------------------------------------------- portretfoto's
def initials(name):
    """Initialen voor het monogram: eerste letter van het eerste en het
    laatste naamdeel (bv. 'Bart De Wever' -> 'BW')."""
    parts = [w for w in re.split(r"\s+", (name or "").strip()) if w]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def portrait_html(person, lang, full, size="card"):
    """Echte portretfoto van de persoon (Wikimedia-hoofdbeeld, zie
    data/photos.json) of, waar geen bruikbare echte foto bestaat, een
    monogram met de initialen in de Belgische kleuren. Nooit een
    gegenereerd of verzonnen gezicht.
    size='profile': groot afgerond portret met bronvermelding eronder.
    size='card': kleine ronde avatar voor de overzichtskaarten."""
    ph = PHOTOS.get(person["slug"])
    if ph:
        src = rel_href(full, ph["file"])
        if size == "profile":
            credit = ""
            if ph.get("credit") or ph.get("license"):
                credit = (f'<figcaption class="photo-credit">{esc(t(lang, "photo_credit"))}: '
                          f'<a href="{esc(ph["page"])}" rel="noopener">'
                          f'{esc(ph.get("credit") or "Wikimedia Commons")}</a>'
                          f' / Wikimedia Commons / {esc(ph.get("license", ""))}</figcaption>')
            return (f'<figure class="portrait"><img src="{src}" alt="{esc(person["name"])}" '
                    f'loading="lazy">{credit}</figure>')
        return f'<img class="avatar" src="{src}" alt="" loading="lazy">'
    cls = "portrait monogram" if size == "profile" else "avatar monogram"
    return f'<span class="{cls}" aria-hidden="true">{esc(initials(person["name"]))}</span>'


def render_item(item, lang):
    """Render een kabinet-/inhoudsblok met stavingslabel, aard, tekst/tabel en bronnen."""
    parts = ['<div class="fact">']
    chips = label_chip(item, lang) + kind_chip(item, lang)
    if chips:
        parts.append(f'<div class="chips">{chips}</div>')
    # De tekst kan een platte NL-string zijn of een {nl,fr,de,en}-dict
    # (nacontrole 30 december 2026: de EP-blokken gebruikten al een dict en
    # werden als dict-repr gerenderd; pick() lost beide vormen op).
    raw_text = item.get("text")
    text = pick(raw_text, lang)
    untranslated = bool(raw_text) and not (
        isinstance(raw_text, dict) and raw_text.get(lang))
    if lang != "nl" and (untranslated or item.get("notes") or item.get("table")):
        parts.append(f'<p class="translation-note"><em>{esc(t(lang, "translation_pending"))}</em></p>')
    if text:
        parts.append(f"<p>{md_inline(text)}</p>")
    if item.get("table"):
        tbl = item["table"]
        h = '<table><thead><tr>' + "".join(f"<th>{md_inline(c)}</th>" for c in tbl["headers"]) + "</tr></thead><tbody>"
        for row in tbl["rows"]:
            h += "<tr>" + "".join(f"<td>{md_inline(c)}</td>" for c in row) + "</tr>"
        parts.append(h + "</tbody></table>")
    for note in item.get("notes", []):
        parts.append(f'<p class="note">{md_inline(note)}</p>')
    parts.append(sources_html(item.get("sources") or item.get("sources_list")))
    parts.append("</div>")
    return "\n".join(parts)


def status_emoji(status):
    """Emoji bij een beloftestatus, strikt afgeleid van het gestaafde
    statuslabel zelf (nooit een redactieoordeel): een status die begint met
    'uitgevoerd' krijgt 👍🏻, 'niet uitgevoerd' of 'niet nagekomen' krijgt
    👎🏻, en elke status zonder vastgestelde uitkomst (aangekondigd, in
    uitvoering, uitgesteld) krijgt de neutrale ⏳. De regel staat uitgelegd
    op de methodologiepagina en in de legenda op de beloftespagina."""
    s = (status or "").strip().lower()
    if s.startswith("niet uitgevoerd") or s.startswith("niet nagekomen"):
        return "👎🏻"
    if s.startswith("uitgevoerd"):
        return "👍🏻"
    return "⏳"


def info_details(key, lang, variant="card"):
    """Klikbare info-'i' bij een kerncijfer: een CSS-only <details>-element
    (de site heeft een CSP zonder scripts) dat uitlegt wat het cijfer
    precies bevat en wat niet. Teksten staan in i18n.json.
    Structurele regel (correctie gebruiker, 29 december 2026): het paneel
    is GEEN absoluut gepositioneerde overlay meer. Het <details>-element
    staat als blok in de normale stroom van zijn kaart, cel of sectie en
    het paneel klapt daarbinnen open, zodat het de inhoud eronder omlaag
    duwt en nooit iets overlapt of op een verkeerde laag zweeft (op de
    telefoon bleven meerdere overlay-panelen tegelijk open staan en
    bedekten ze elkaar en de kaarten eronder). Het icoon blijft
    rechtsboven in de kaart: variant='card' (standaard) en 'right'
    lijnen het icoon rechts uit, variant='left' links (burgerkant)."""
    cls = {"card": "info-i info-i-card",
           "right": "info-i info-i-right",
           "left": "info-i info-i-left"}.get(variant, "info-i info-i-card")
    return (f'<details class="{cls}"><summary aria-label="{esc(t(lang, "info_label"))}" '
            f'title="{esc(t(lang, "info_label"))}">i</summary>'
            f'<div class="info-panel"><p>{esc(t(lang, key))}</p></div></details>')


def gold_block_html(which, lang):
    gb = PAGES["gold_blocks"][which]
    return (f'<div class="gold-block"><h3>◆ {esc(pick(gb["title"], lang))}</h3>'
            f'<p>{esc(pick(gb["text"], lang))}</p></div>')


# ------------------------------------------------------- schijfdiagrammen
PIE_COLORS = ["#7a1f1f", "#b8860b", "#1e3a5f", "#14532d", "#3b2d6b", "#7c2d12", "#5a5a5a"]


def pie_chart(parts, lang):
    """Inline SVG-schijfdiagram (viewBox 0 0 200 200) met legende.
    parts: lijst van (label, bedrag) met bedrag > 0. De legende toont per
    deel het kleurvakje, het label, het bedrag (fmt_money) en het
    procentuele aandeel, berekend uit dezelfde getallen als de schijven.
    Alleen statische SVG: geen JavaScript, geen externe bibliotheken."""
    total = sum(amount for _, amount in parts)
    slices = []
    if len(parts) == 1:
        slices.append(f'<circle cx="100" cy="100" r="100" fill="{PIE_COLORS[0]}"/>')
    else:
        angle = -90.0
        for i, (_, amount) in enumerate(parts):
            sweep = amount / total * 360.0
            a1 = math.radians(angle)
            a2 = math.radians(angle + sweep)
            x1, y1 = 100 + 100 * math.cos(a1), 100 + 100 * math.sin(a1)
            x2, y2 = 100 + 100 * math.cos(a2), 100 + 100 * math.sin(a2)
            large = 1 if sweep > 180 else 0
            slices.append(
                f'<path d="M 100 100 L {x1:.2f} {y1:.2f} A 100 100 0 {large} 1 {x2:.2f} {y2:.2f} Z" '
                f'fill="{PIE_COLORS[i % len(PIE_COLORS)]}" stroke="#fff" stroke-width="1.5"/>')
            angle += sweep
    legend = []
    for i, (label, amount) in enumerate(parts):
        pct = fmt_num(amount / total * 100, 1)
        legend.append(f'<li><span class="pie-swatch" style="background:{PIE_COLORS[i % len(PIE_COLORS)]}"></span>'
                      f'{esc(label)} — {fmt_money_short(amount, lang)} ({pct}%)'
                      f'{money_exact_html(amount, lang)}</li>')
    return (f'<div class="pie"><svg viewBox="0 0 200 200" role="img">{"".join(slices)}</svg>'
            f'<ul class="pie-legend">{"".join(legend)}</ul></div>')


# ------------------------------------------- werkende-burgerspictogrammen
# Gebruiksgemakronde 29 december 2026 (punten 5, 4b en 6): bedragen worden
# ook uitgedrukt in "werkende burgers": het aantal gemiddelde werknemers
# wier totale jaarlijkse belastingen en bijdragen (de basis van de
# burgerkant: € 41.616 per jaar) gelijkstaat aan het bedrag. Altijd een
# berekening, altijd met het chip-label "Berekening" en de basis erbij,
# en altijd icoon én cijfer samen. Alleen inline SVG in de huisstijl,
# geen emoji als UI-icoon en geen scripts.
WORKER_BASIS = 41616

_PERSON_INNER = ('<circle cx="12" cy="7" r="3.6"/>'
                 '<path d="M4.8 20.6c.8-3.9 3.7-6 7.2-6s6.4 2.1 7.2 6z"/>')
_CLIP_N = [0]


def person_icon(frac=1.0):
    """Eén persoonsicoontje (inline SVG). frac=1: volledig ingekleurd.
    frac<1: één icoontje dat voor dat deel is ingekleurd (bij de
    dienstwagens, waar de jaarlease kleiner is dan één gemiddelde
    werknemer); nooit afronden naar een heel icoontje."""
    if frac >= 1.0:
        return (f'<svg class="person-icon" viewBox="0 0 24 24" aria-hidden="true">'
                f'<g fill="#c8102e">{_PERSON_INNER}</g></svg>')
    _CLIP_N[0] += 1
    cid = f"pf{_CLIP_N[0]}"
    return (f'<svg class="person-icon" viewBox="0 0 24 24" aria-hidden="true">'
            f'<defs><clipPath id="{cid}"><rect x="0" y="0" '
            f'width="{24 * frac:.2f}" height="24"/></clipPath></defs>'
            f'<g fill="#ddd8d0">{_PERSON_INNER}</g>'
            f'<g fill="#c8102e" clip-path="url(#{cid})">{_PERSON_INNER}</g></svg>')


def workers_block(amount_year, lang, text_key, grid=False):
    """Rij hele persoonsicoontjes voor een jaartotaal: aantal =
    totaal / € 41.616, afgerond op hele personen, met de telling in
    tekst erbij en de basis als noot. grid=True geeft het compacte
    raster van de partijpagina's (grote aantallen)."""
    n = int(math.floor(amount_year / WORKER_BASIS + 0.5))
    if n < 1:
        return ""
    label = t(lang, text_key).format(n=fmt_num(n))
    # Boven 600 personen wordt de icoontjesrij onleesbaar (en de pagina
    # enorm); dan blijft alleen de telling in tekst staan, zoals de
    # gebruiker voor grote aantallen vroeg (punt 6: cijfer erbij).
    icons_html = ""
    if n <= 600:
        icons = "".join(person_icon() for _ in range(n))
        cls = "worker-icons grid" if grid else "worker-icons"
        icons_html = (f'<div class="{cls}" role="img" '
                      f'aria-label="{esc(label)}">{icons}</div>')
    return (f'<div class="workers"><p class="workers-line">'
            f'<span class="chip chip-berekening">{esc(EXTRA["calculation"][lang])}</span> '
            f'<strong>{esc(label)}</strong></p>'
            f'{icons_html}'
            f'<p class="note">{esc(t(lang, "workers_basis"))}</p></div>')


def car_workers_html(lease_month, lang):
    """Bij een dienstwagen: de jaarlijkse leasekost als fractie van één
    gemiddelde werknemer — één gedeeltelijk ingekleurd icoontje met het
    decimale cijfer ernaast (bv. 0,75), nooit afgerond naar 1."""
    frac = lease_month * 12 / WORKER_BASIS
    label = t(lang, "workers_car").format(n=fmt_num(frac, 2))
    return (f'<div class="car-workers">{person_icon(frac)}'
            f'<p class="car-workers-text"><span class="chip chip-berekening">'
            f'{esc(EXTRA["calculation"][lang])}</span> <strong>{esc(label)}</strong><br>'
            f'<span class="note">{esc(t(lang, "workers_car_note"))}</span></p></div>')


# --------------------------------------------------------- kaartjes België
# Gebruiksgemakronde 29 december 2026 (punt 3): op elke regeringskaart
# van de startpagina een klein schematisch kaartje van België met alleen
# het eigen gebied ingekleurd. Eenvoudige gewestgrenzen (Vlaanderen,
# Wallonië, Brussel als stip, de Duitstalige Gemeenschap als strook langs
# de oostgrens), statische inline SVG, geen kaartdienst, geen scripts.
# Ronde v2.10 (30 december 2026, punten 20 en 21): de grove blobvormen
# zijn vervangen door de echte, vereenvoudigde omtrek van België
# (coördinaten afgeleid van lengte- en breedtegraden: kust in het
# noordwesten, de Maastrichtse inspringing in het oosten, de Ardennen
# in het zuiden), met de taalgrens als Vlaams-Waalse scheiding, Brussel
# als stip in Vlaanderen en de Duitstalige Gemeenschap als het gebied
# langs de Duitse grens. De drie polygonen sluiten naadloos op elkaar
# en op de landsomtrek aan.
_MAP_FL = ("M8 49 L20 45 L33 36 L50 26 L63 19 L83 30 L107 29 L122 24 "
           "L154 17 L186 14 L209 24 L231 29 L247 30 L253 53 L258 71 "
           "L259 88 L247 91 L233 91 L217 85 L198 82 L178 79 L167 81 "
           "L154 87 L137 91 L126 90 L107 91 L95 92 L75 90 L57 90 "
           "L41 75 L25 62 Z")
_MAP_WA = ("M57 90 L75 90 L95 92 L107 91 L126 90 L137 91 L154 87 "
           "L167 81 L178 79 L198 82 L217 85 L233 91 L247 91 L259 88 "
           "L263 86 L278 91 L283 105 L282 122 L286 140 L288 160 "
           "L296 166 L305 168 L305 180 L289 198 L262 202 L242 215 "
           "L237 224 L221 215 L196 204 L180 189 L171 173 L142 167 "
           "L122 161 L103 165 L83 153 L73 133 L63 111 L54 92 Z")
_MAP_DG = ("M278 91 L285 107 L294 126 L303 146 L309 161 L305 168 "
           "L296 166 L288 160 L286 140 L282 122 L283 105 Z")
_MAP_HIGHLIGHT = {
    "federaal": ("fl", "wa", "dg", "br"), "kamer": ("fl", "wa", "dg", "br"),
    "vlaanderen": ("fl",), "vlaamsparlement": ("fl",),
    "wallonie": ("wa", "dg"), "brussel": ("br",),
    "fwb": ("wa", "dg", "br"), "dg": ("dg",),
    # Uitbreiding 29 dec 2026 (ronde 3): de overige assemblees.
    "senaat": ("fl", "wa", "dg", "br"),
    "waalsparlement": ("wa", "dg"), "brusselsparlement": ("br",),
    "fwbparlement": ("wa", "dg", "br"), "dgparlement": ("dg",),
    "europarlement": ("fl", "wa", "dg", "br"),
}


def belgium_map_svg(gov_id, lang):
    """Schematisch België-kaartje: het gebied van deze regering in het
    huisrood, de rest lichtgrijs. Het Waals Gewest omvat territoriaal ook
    het Duitstalige gebied; vandaar dat 'wallonie' beide delen kleurt
    (zonder scheidingslijn ertussen). Het Europees Parlement krijgt geen
    België-kaartje maar de Europakaart hieronder (punt 21)."""
    if gov_id == "europarlement":
        return europe_map_svg(lang)
    hl = _MAP_HIGHLIGHT.get(gov_id, ())

    def fill(key):
        return "#c8102e" if key in hl else "#e4e1da"

    dg_stroke = "#fff" if fill("dg") != fill("wa") else "none"
    return (f'<svg class="be-map" viewBox="0 0 320 240" role="img" '
            f'aria-label="{esc(t(lang, "map_aria"))}">'
            f'<path d="{_MAP_FL}" fill="{fill("fl")}" stroke="#fff" stroke-width="2"/>'
            f'<path d="{_MAP_WA}" fill="{fill("wa")}" stroke="#fff" stroke-width="2"/>'
            f'<path d="{_MAP_DG}" fill="{fill("dg")}" stroke="{dg_stroke}" stroke-width="2"/>'
            f'<circle cx="150" cy="80" r="6.5" fill="{fill("br")}" '
            f'stroke="#fff" stroke-width="2"/></svg>')


# --------------------------------------------------------- kaart Europa
# Ronde v2.10 (30 december 2026, punt 21): op de kaart van het Europees
# Parlement hoort geen België-kaartje maar een kaart van Europa.
# Kleurregel van de gebruiker: de EU-lidstaten (EU-27) groen, elk ander
# afgebeeld land rood (ook het Verenigd Koninkrijk, Noorwegen,
# Zwitserland, IJsland en de niet-lidstaten op de Balkan). België is
# binnen de groene leden donkerder groen gemarkeerd. Vereenvoudigde
# landpolygonen uit lengte- en breedtegraden, statische inline SVG.
_EU_MEMBER_FILL = "#23924f"
_EU_OTHER_FILL = "#c8102e"
_EU_BELGIUM_FILL = "#14532d"
# Niet-leden die eerst worden getekend (onder de leden waar ze grenzen).
_EU_PATHS_OTHER_BACK = [
    # IJsland
    "M13 31 L37 29 L56 31 L60 39 L53 44 L35 51 L16 51 L6 41 Z",
    # Verenigd Koninkrijk (Groot-Brittannië en Noord-Ierland)
    "M103 139 L120 135 L141 131 L142 120 L133 109 L123 89 L111 83 "
    "L106 87 L103 98 L108 107 L107 117 L105 127 L107 129 Z",
    "M91 110 L104 111 L103 105 L90 105 Z",
    # Noorwegen
    "M160 87 L175 86 L190 80 L192 81 L202 58 L213 33 L229 14 L245 13 "
    "L288 8 L299 13 L296 3 L271 1 L240 9 L218 17 L205 25 L195 40 "
    "L176 51 L165 65 L160 70 Z",
    # Zwitserland
    "M165 164 L169 164 L177 156 L185 156 L189 160 L186 166 L178 169 "
    "L168 168 Z",
    # Wit-Rusland
    "M257 126 L261 113 L272 101 L283 101 L301 103 L304 125 L283 126 "
    "L269 128 L261 134 Z",
    # Oekraïne
    "M253 151 L261 154 L291 171 L287 164 L301 164 L320 163 L320 125 "
    "L304 125 L283 126 L269 128 L261 134 Z",
    # Moldavië
    "M283 151 L291 155 L291 163 L282 167 L283 160 Z",
    # Rusland (afgebeeld deel) en de enclave Kaliningrad
    "M284 77 L290 71 L296 60 L305 45 L308 25 L320 18 L320 125 "
    "L304 125 L301 103 L283 101 L283 90 Z",
    "M234 111 L245 108 L246 112 L238 114 Z",
    # Turkije (Thracië en het afgebeelde deel van Anatolië)
    "M272 195 L274 201 L280 199 L284 199 L284 207 L277 210 L273 204 Z",
    "M273 218 L277 227 L296 228 L320 224 L320 240 L282 240 L274 230 Z",
]
# De 27 lidstaten (België en Luxemburg volgen apart hieronder).
_EU_PATHS_MEMBER = [
    # Ierland
    "M78 128 L100 125 L103 111 L90 105 L79 113 L81 116 L78 126 Z",
    # Portugal
    "M86 193 L83 214 L86 227 L94 225 L96 219 L97 211 L94 200 L91 194 Z",
    # Spanje
    "M84 182 L94 182 L113 182 L124 185 L133 189 L150 191 L149 195 "
    "L134 210 L130 221 L122 229 L110 229 L104 233 L100 227 L94 225 "
    "L96 219 L97 211 L94 200 L91 194 L88 187 Z",
    # Frankrijk
    "M125 183 L122 168 L117 158 L108 151 L114 146 L123 142 L128 147 "
    "L133 144 L142 139 L146 133 L156 140 L166 143 L177 147 L174 156 "
    "L169 164 L170 167 L173 179 L173 183 L165 186 L150 185 L149 191 "
    "L140 188 L133 189 Z",
    # Nederland
    "M151 131 L154 124 L158 120 L165 117 L172 117 L171 125 L165 127 "
    "L165 133 L164 135 L157 131 Z",
    # Duitsland
    "M172 117 L180 107 L191 111 L210 113 L212 123 L213 133 L208 135 "
    "L205 144 L198 145 L207 149 L203 152 L189 157 L185 156 L177 147 "
    "L178 141 L171 144 L168 143 L167 139 L165 135 L165 127 L171 125 Z",
    # Denemarken (Jutland en Seeland; Funen als stip hieronder)
    "M177 107 L179 89 L190 89 L191 103 L184 107 Z",
    "M196 102 L200 99 L202 104 L197 105 Z",
    # Polen
    "M210 113 L234 111 L261 113 L259 123 L260 130 L261 134 L253 143 "
    "L240 143 L234 141 L224 134 L213 133 L212 123 Z",
    # Tsjechië
    "M198 145 L213 133 L224 134 L234 141 L232 147 L218 148 L207 149 Z",
    # Oostenrijk
    "M185 156 L189 161 L207 163 L213 163 L222 161 L223 154 L222 151 "
    "L218 148 L207 149 L203 152 Z",
    # Slowakije
    "M224 151 L226 143 L239 143 L253 146 L254 148 L250 151 L234 154 "
    "L229 153 L223 154 Z",
    # Hongarije
    "M222 161 L223 154 L229 153 L234 154 L250 151 L253 151 L245 158 "
    "L240 166 L229 168 L222 164 Z",
    # Slovenië
    "M206 163 L213 163 L222 161 L219 165 L213 170 L206 170 Z",
    # Kroatië
    "M206 170 L213 171 L221 180 L231 189 L237 191 L237 168 L229 168 "
    "L219 165 L213 170 Z",
    # Italië (vasteland, Sicilië en Sardinië)
    "M173 179 L181 178 L189 161 L207 163 L206 170 L212 191 L224 199 "
    "L232 206 L222 214 L217 220 L216 207 L208 199 L199 190 L189 182 Z",
    "M200 221 L214 223 L216 219 L203 223 Z",
    "M177 213 L185 199 L185 207 L178 201 Z",
    # Griekenland (vasteland en Kreta)
    "M239 204 L242 209 L247 213 L246 218 L249 227 L256 227 L259 220 "
    "L260 202 L274 201 L272 195 L256 197 L249 195 Z",
    "M252 233 L270 232 L269 235 L253 235 Z",
    # Roemenië
    "M253 151 L272 151 L283 151 L291 171 L286 177 L282 182 L267 181 "
    "L259 180 L255 178 L245 167 L250 159 Z",
    # Bulgarije
    "M255 178 L259 180 L267 181 L282 182 L283 190 L280 193 L272 195 "
    "L256 197 L255 192 L254 184 Z",
    # Estland, Letland, Litouwen
    "M253 81 L256 77 L265 76 L284 77 L283 81 L277 87 L267 87 L261 83 Z",
    "M245 89 L261 88 L267 87 L277 87 L283 90 L284 98 L272 101 "
    "L258 101 L248 101 L245 97 Z",
    "M246 101 L248 101 L272 101 L272 113 L267 114 L261 113 L259 109 "
    "L250 103 Z",
    # Finland
    "M255 74 L268 72 L281 70 L288 64 L296 55 L301 40 L301 21 L288 7 "
    "L256 8 L247 41 L248 53 L247 63 L250 71 Z",
    # Zweden
    "M197 89 L202 104 L209 104 L222 96 L233 78 L225 67 L234 54 "
    "L245 35 L255 30 L262 27 L259 14 L240 13 L229 14 L213 33 "
    "L202 58 L192 81 Z",
]
_EU_PATH_BELGIUM = ("M148 137 L151 132 L158 131 L165 132 L166 136 "
                    "L167 140 L164 144 L155 144 L149 142 Z")
_EU_PATH_LUXEMBOURG = "M163 140 L168 140 L168 145 L163 145 Z"
# Niet-leden op de Balkan: ná de leden getekend, zodat ze tegen Kroatië,
# Griekenland en Bulgarije scherp afsteken.
_EU_PATHS_OTHER_FRONT = [
    # Servië
    "M237 168 L240 166 L256 180 L255 192 L250 191 L243 192 L237 191 "
    "L234 180 L235 173 Z",
    # Bosnië en Herzegovina
    "M218 172 L237 173 L237 180 L237 189 L229 187 L221 180 L213 171 Z",
    # Montenegro
    "M231 189 L237 191 L243 192 L240 194 L237 194 L234 193 Z",
    # Albanië
    "M237 189 L240 194 L246 202 L242 209 L239 204 L236 198 L237 193 Z",
    # Noord-Macedonië
    "M243 192 L249 195 L256 197 L255 192 L250 191 Z",
]


def europe_map_svg(lang):
    """Kaart van Europa voor de kaart van het Europees Parlement:
    EU-lidstaten groen (België donkerder), alle andere afgebeelde
    landen in het huisrood."""
    def paths(ds, fill):
        return "".join(f'<path d="{d}" fill="{fill}" stroke="#fff" '
                       f'stroke-width="1"/>' for d in ds)

    return (f'<svg class="be-map eu-map" viewBox="0 0 320 240" role="img" '
            f'aria-label="{esc(t(lang, "map_europe_aria"))}">'
            + paths(_EU_PATHS_OTHER_BACK, _EU_OTHER_FILL)
            + paths(_EU_PATHS_MEMBER, _EU_MEMBER_FILL)
            + paths([_EU_PATH_BELGIUM], _EU_BELGIUM_FILL)
            + paths([_EU_PATH_LUXEMBOURG], _EU_MEMBER_FILL)
            + f'<circle cx="189" cy="103" r="2.2" fill="{_EU_MEMBER_FILL}" '
              f'stroke="#fff" stroke-width="1"/>'
            + f'<circle cx="210" cy="234" r="2" fill="{_EU_MEMBER_FILL}" '
              f'stroke="#fff" stroke-width="1"/>'
            + f'<circle cx="309" cy="237" r="2.5" fill="{_EU_MEMBER_FILL}" '
              f'stroke="#fff" stroke-width="1"/>'
            + paths(_EU_PATHS_OTHER_FRONT, _EU_OTHER_FILL)
            + '</svg>')


# ------------------------------------------------------- dienstwagenlaag
def lease_color(amount_month):
    """Kleurcodering op vraag van de gebruiker: de goedkoopste
    gedocumenteerde lease krijgt een groene balk, de duurste een rode, en
    alles daartussen schakeringen van geel via oranje naar rood. De tint
    volgt de positie van de prijs binnen het gedocumenteerde bereik
    (scale_min_month tot scale_max_month) via een HSL-interpolatie
    (hue 120 = groen naar hue 0 = rood, door geel en oranje heen).
    Bewust één effen kleur per balk, geen gradient: zo is er geen enkele
    twijfel over welke kleur een balk heeft (gebruikersmelding
    29 december 2026, alle balken leken rood). Alleen de kleur verandert;
    balklengte en bedrag blijven de gedeelde schaal volgen."""
    lo = DIENSTWAGEN["scale_min_month"]
    hi = DIENSTWAGEN["scale_max_month"]
    t = 0.0 if hi <= lo else max(0.0, min(1.0, (amount_month - lo) / (hi - lo)))
    hue = round(120 * (1 - t))
    return f"hsl({hue} 72% 42%)"


def price_bar(amount_month, lang):
    """Klein prijsbalkje op de ene gedeelde schaal van de hele site:
    100% = scale_max_month (de duurste gedocumenteerde ministerwagen).
    Het jaarbedrag is een berekening (maand × 12), geen nieuw feit.
    De balkkleur volgt het prijsverloop van lease_color()."""
    pct = amount_month / DIENSTWAGEN["scale_max_month"] * 100
    return (f'<div class="price-bar"><div class="price-track">'
            f'<div class="price-fill" style="width:{pct:.1f}%;background:{lease_color(amount_month)}"></div></div>'
            f'<p class="price-amounts">{esc(t(lang, "lease_label"))}: {fmt_money(amount_month)} '
            f'{esc(t(lang, "per_month"))} · {fmt_money(round(amount_month * 12, 2))} '
            f'{esc(t(lang, "per_year"))}</p></div>')


def car_figure(image, model, lang, current_full):
    """Miniatuur (max. 3 cm via CSS) van het gedocumenteerde model, met
    onderschrift dat het een modelbeeld is en de beeldbron uit de data."""
    src = rel_href(current_full, image["file"])
    cap = (f'{esc(t(lang, "model_image"))}: {esc(model)} — {esc(t(lang, "not_actual_car"))}.')
    credit = (f'{esc(t(lang, "photo_credit"))}: <a href="{esc(image["page"])}" rel="noopener">'
              f'{esc(image["credit"])}</a> / Wikimedia Commons / {esc(image["license"])}')
    return (f'<figure class="car-figure"><img src="{src}" alt="{esc(model)}" loading="lazy">'
            f'<figcaption>{cap}<br>{credit}</figcaption></figure>')


def status_word(rec, field, lang):
    v = rec.get(field)
    if v == "ja":
        return t(lang, "car_yes")
    if v == "nee":
        return t(lang, "car_no")
    if v == "formatie":
        return t(lang, "driver_formation")
    if v == "een-bron":
        return t(lang, "car_yes")
    return t(lang, "car_unknown")


def refusal_block_html(lang, short=False):
    """Uitgelichte nota (stijl van de gouden blokjes): de federale regering
    deelt de kost per chauffeur uitdrukkelijk niet mee (Gilkinet, 2023)."""
    rb = PAGES["driver_refusal"]
    body = pick(rb["short"] if short else rb["text"], lang)
    src = rb["source"]
    return (f'<div class="refusal-block"><h3>◆ {esc(pick(rb["title"], lang))}</h3>'
            f'<p>{esc(body)}</p>'
            f'<ul class="sources"><li><a href="{esc(src["url"])}" rel="noopener">'
            f'{esc(src["label"])}</a></li></ul></div>')


def car_emission_html(car, lang):
    """Emissienormlijn bij een gedocumenteerde wagen (gebruiksgemakronde
    29 december 2026, punt 4): de Euro-norm van het model, gestaafd met
    fabrikantgegevens of officiële voertuigdata (data/dienstwagen.json,
    veld 'emission'). Volledig elektrisch: geen norm van toepassing.
    Niet te staven (geen fabrikantbron, of het model is niet publiek):
    expliciet 'Niet gestaafd' in plaats van een geraden norm. Valt het
    model over een faceliftgrens met twee normen, dan staan beide in het
    normveld en legt de basistekst uit dat wij niet kiezen."""
    em = car.get("emission")
    if not em:
        return ""
    label = esc(t(lang, "emission_label"))
    parts = []
    if em.get("electric"):
        parts.append(f'<p class="car-emission">{label}: '
                     f'<strong>{esc(t(lang, "emission_electric"))}</strong></p>')
    elif em.get("not_sourced"):
        parts.append(f'<p class="car-emission">{label}: '
                     f'<strong>{esc(t(lang, "emission_not_sourced"))}</strong></p>')
    elif em.get("norm"):
        parts.append(f'<p class="car-emission">{label}: '
                     f'<strong>{esc(em["norm"])}</strong></p>')
    if lang != "nl" and em.get("basis"):
        parts.append(f'<p class="translation-note"><em>{esc(t(lang, "translation_pending"))}</em></p>')
    if em.get("basis"):
        parts.append(f'<p class="note">{md_inline(em["basis"])}</p>')
    if em.get("sources"):
        parts.append(sources_html(em["sources"]))
    return "\n".join(parts)


def render_car_section(person, gov_id, lang, full):
    """Lijn A (gebruiksstatus) en lijn B (gedocumenteerde wagenkost als
    balkje) voor één mandaat. Nooit samengevoegd, nooit bij het pakket
    opgeteld: de wagen is een werkingskost van het kabinet."""
    rec = CAR_RECORDS.get(f"{person['slug']}|{gov_id}")
    if not rec:
        return ""
    gov = GOV_BY_ID[gov_id]
    parts = [f'<section class="car"><h2>{esc(t(lang, "car_section"))} — {esc(pick(gov["name"], lang))}</h2>']
    chips = label_chip(rec, lang)
    word = {"ja": t(lang, "car_yes"), "nee": t(lang, "car_no")}.get(
        rec["status"], t(lang, "car_unknown"))
    parts.append(f'<p class="car-line">{esc(t(lang, "car_line"))}: <strong>{esc(word)}</strong>'
                 + (f' <span class="chips-inline">{chips}</span>' if chips else "") + "</p>")
    if rec.get("car_status") != rec.get("driver_status"):
        parts.append(f'<p class="car-split">{esc(t(lang, "car_only"))}: '
                     f'{esc(status_word(rec, "car_status", lang))} · '
                     f'{esc(t(lang, "driver_only"))}: '
                     f'{esc(status_word(rec, "driver_status", lang))}</p>')
    if lang != "nl" and rec.get("detail"):
        parts.append(f'<p class="translation-note"><em>{esc(t(lang, "translation_pending"))}</em></p>')
    if rec.get("detail"):
        parts.append(f"<p>{md_inline(rec['detail'])}</p>")
    if rec.get("peildatum"):
        parts.append(f'<p class="note">{esc(t(lang, "as_of"))}: {esc(rec["peildatum"])}</p>')
    car = rec.get("car")
    if car:
        parts.append(f'<h3>{esc(t(lang, "car_cost_heading"))}</h3>')
        visual, inner = [], []
        if car.get("image") and car.get("model"):
            visual.append(car_figure(car["image"], car["model"], lang, full))
        if car.get("model"):
            inner.append(f'<p class="car-model"><strong>{esc(car["model"])}</strong></p>')
        else:
            inner.append(f'<p class="car-model"><em>{esc(t(lang, "model_unknown"))}</em></p>')
        if car.get("lease_month"):
            inner.append(price_bar(car["lease_month"], lang))
            inner.append(f'<p class="note">{esc(t(lang, "color_scale_note"))}</p>')
            if car.get("vat"):
                inner.append(f'<p class="note">{esc(car["vat"])}</p>')
        elif car.get("purchase"):
            inner.append(f'<p class="price-amounts">{esc(t(lang, "purchase_heading"))}: '
                         f'{fmt_money(car["purchase"])} ({esc(t(lang, "purchase_once"))})</p>')
        em_html = car_emission_html(car, lang)
        if em_html:
            inner.append(em_html)
        if car.get("lease_month"):
            inner.append(car_workers_html(car["lease_month"], lang))
        if lang != "nl" and car.get("text"):
            inner.append(f'<p class="translation-note"><em>{esc(t(lang, "translation_pending"))}</em></p>')
        if car.get("text"):
            inner.append(f"<p>{md_inline(car['text'])}</p>")
        if car.get("variant"):
            inner.append(f'<p class="note">{md_inline(car["variant"])}</p>')
        inner.append(f'<p class="note">{esc(t(lang, "car_cost_note"))}</p>')
        inner.append(sources_html(car.get("sources")))
        visual.append('<div class="car-info">' + "\n".join(inner) + "</div>")
        parts.append('<div class="car-visual">' + "\n".join(visual) + "</div>")
    parts.append(sources_html(rec.get("sources")))
    if gov_id == "federaal":
        parts.append(refusal_block_html(lang, short=True))
    parts.append("</section>")
    return "\n".join(parts)


# ------------------------------------------------------- nevenmandatenlaag
def cumul_status_chip(row, rec, lang):
    """De drie statuslabels uit deel 5 van de dataset, plus de door deel 5
    zelf voorgeschreven stand-aanduiding voor niet-bevestigde mandaten."""
    st = row["status"]
    if st == "actief":
        return f'<span class="chip chip-cumul-actief">{esc(t(lang, "cumul_status_active"))}</span>'
    if st == "titelvoerend":
        return f'<span class="chip chip-cumul-titel">{esc(t(lang, "cumul_status_title"))}</span>'
    if st == "beeindigd":
        if row.get("end"):
            lbl = f'{t(lang, "cumul_status_ended_on")} {row["end"]}'
        else:
            lbl = t(lang, "cumul_status_ended")
        return f'<span class="chip chip-cumul-einde">{esc(lbl)}</span>'
    m = re.search(r"stand\s+(\d{4})", row["status_text"], flags=re.I)
    year = m.group(1) if m else str(rec["ref_year"])
    return (f'<span class="chip chip-cumul-stand">'
            f'{esc(t(lang, "cumul_status_stand").format(year=year))}</span>')


def cumul_sources_cell(row, lang):
    parts = []
    ver = row.get("verification")
    if ver == "een-bron":
        if row.get("single") == "aangifte":
            parts.append(f'<span class="chip chip-cumul-single">{esc(t(lang, "cumul_single_source"))}</span>')
        else:
            parts.append(f'<span class="chip chip-cumul-single">{esc(t(lang, "label_een-bron"))}</span>')
    elif ver == "gemengd":
        parts.append(f'<span class="chip chip-gemengd">{esc(t(lang, "label_gemengd"))}</span>')
    links = " · ".join(
        f'<a href="{esc(s["url"])}" rel="noopener">{esc(s["label"])}</a>'
        for s in row.get("sources", []))
    if links:
        parts.append(links)
    return "<br>".join(parts)


def render_cumul_section(person, lang):
    """Vast blok 'Nevenmandaten' onder het kostblok (deel 5 van de dataset):
    verplichte kopregel, tijdskloof-waarschuwing, één regel per mandaat,
    geen optelling van bedragen of vorken."""
    rec = CUMUL_RECORDS.get(person["slug"])
    if not rec or not rec.get("matched"):
        return ""
    parts = [f'<section class="cumul"><h2>{esc(t(lang, "cumul_section"))}</h2>']
    if lang != "nl":
        parts.append(f'<p class="translation-note"><em>{esc(t(lang, "translation_pending"))}</em></p>')
    parts.append(f'<p class="cumul-head">{esc(rec["header"])}</p>')
    summary = cumul_summary_html(person, lang)
    if summary:
        parts.append(summary)
    parts.append(f'<div class="cumul-warning"><p>{esc(t(lang, "cumul_timegap"))}</p></div>')
    if person.get("type") == "parlementslid" and not rec.get("intro"):
        # Parlementsleden (ronde 4): de fiches hebben geen eigen
        # inleidende alinea; de vaste uitleg dat het parlementaire mandaat
        # het hoofdambt is en hier niet meetelt, komt uit i18n.
        parts.append(f'<p>{esc(t(lang, "cumul_intro_parl"))}</p>')
    if rec.get("gap") == "429":
        parts.append(f'<p class="cumul-gap"><span class="chip chip-gat">{esc(t(lang, "label_gat"))}</span> '
                     f'{esc(t(lang, "cumul_gap_429"))}</p>')
    elif rec.get("gap") == "geen-aangifte-2024":
        parts.append(f'<p class="cumul-gap">{esc(t(lang, "cumul_gap_none"))}</p>')
    if rec.get("intro_note"):
        parts.append(f'<p class="note">{esc(rec["intro_note"])}</p>')
    for para in rec.get("intro", []):
        parts.append(f'<p class="note">{esc(para)}</p>')
    if rec.get("closing"):
        parts.append(f'<p class="cumul-closing">{esc(rec["closing"])}</p>')
    head = "".join(f"<th>{esc(t(lang, k))}</th>" for k in
                   ("cumul_col_org", "cumul_col_role", "cumul_col_paid",
                    "cumul_col_amount", "cumul_col_period", "cumul_col_status",
                    "cumul_col_sources"))
    trs = []
    side_infos = CUMUL_SIDE[person["slug"]]["infos"]
    for row, info in zip(rec["rows"], side_infos):
        paid_word = {"ja": t(lang, "cumul_paid_yes"), "nee": t(lang, "cumul_paid_no"),
                     "onbekend": t(lang, "cumul_paid_unknown"),
                     "betwist": t(lang, "cumul_paid_disputed")}[row["paid"]]
        paid_cell = f"<strong>{esc(paid_word)}</strong>"
        if row["paid_raw"].lower() not in ("ja", "nee", "onbekend", "betwist", "—", "-"):
            paid_cell += f'<br><span class="note">{esc(row["paid_raw"])}</span>'
        amount = row.get("amount") or row.get("amount_raw") or "—"
        workers = bijv_workers_html(info, lang)
        amount_cell = esc(amount) + (f"<br>{workers}" if workers else "")
        status_cell = (cumul_status_chip(row, rec, lang)
                       + f'<br><span class="note">{esc(row["status_text"])}</span>')
        trs.append("<tr>"
                   f"<td>{esc(row['org'])}</td>"
                   f"<td>{esc(row['role'])}</td>"
                   f"<td>{paid_cell}</td>"
                   f"<td>{amount_cell}</td>"
                   f"<td>{esc(row['period'])}</td>"
                   f"<td>{status_cell}</td>"
                   f"<td>{cumul_sources_cell(row, lang)}</td>"
                   "</tr>")
    if trs:
        parts.append(f"<table class='cumul-table'><thead><tr>{head}</tr></thead>"
                     f"<tbody>{''.join(trs)}</tbody></table>")
    for row in rec["rows"]:
        if row.get("note"):
            parts.append(f'<p class="note"><em>{esc(row["org"])} — {esc(row["note"])}</em></p>')
    for note in rec.get("notes", []):
        parts.append(f'<p class="note">{esc(note)}</p>')
    parts.append(f'<p class="note">{esc(t(lang, "cumul_no_total"))}</p>')
    if rec.get("cumuleo_url"):
        parts.append(f'<ul class="sources"><li><a href="{esc(rec["cumuleo_url"])}" rel="noopener">'
                     f'{esc(t(lang, "cumul_cumuleo_profile"))}</a></li></ul>')
    parts.append("</section>")
    return "\n".join(parts)


def render_cumul_overview(lang):
    """Overzichtsblok bij de regeringen (totaaloverzicht): de tellingen uit
    deel 2 van de dataset, wat er vandaag nog doorloopt, de tien
    tegenstrijdigheden naast elkaar en de openstaande gaten."""
    ov = CUMUL_OVERVIEW
    parts = [f'<section class="cumul-overview"><h2>{esc(pick(ov["title"], lang))}</h2>']
    parts.append(f'<p>{esc(pick(ov["intro"], lang))}</p>')
    parts.append('<div class="cards">')
    for c in ov["counts"]:
        parts.append(f'<article class="card highlight"><p class="big-number">{c["n"]} / 46</p>'
                     f'<p>{esc(pick(c["label"], lang))}</p>'
                     f'<p class="note">{esc(c["names"])}</p></article>')
    parts.append("</div>")
    parts.append(f'<h3>{esc(t(lang, "cumul_still_active_title"))}</h3>'
                 f'<p>{esc(pick(ov["still_active"], lang))}</p>')
    parts.append(f'<h3>{esc(t(lang, "cumul_contradictions_title"))}</h3>')
    if lang != "nl":
        parts.append(f'<p class="translation-note"><em>{esc(t(lang, "translation_pending"))}</em></p>')
    for c in ov["contradictions"]:
        parts.append(f'<p class="note"><em><strong>{esc(c["title"])}:</strong> {esc(c["text"])}</em></p>')
    parts.append(f'<h3>{esc(t(lang, "cumul_gaps_title"))}</h3><ul>')
    for g in ov["gaps"]:
        parts.append(f"<li>{esc(g)}</li>")
    parts.append("</ul>")
    parl = NEVENMANDATEN.get("parliament")
    if parl:
        # Ronde 4: dezelfde telling voor de Kamer (150) en het Vlaams
        # Parlement (124), uit dezelfde aangiften over 2024.
        parts.append(f'<h3>{esc(t(lang, "cumul_ov_parl_title"))}</h3>')
        parts.append('<div class="cards">')
        for asm, tot_n in (("kamer", 150), ("vlaamsparlement", 124)):
            s = parl[asm]
            short = "kamer" if asm == "kamer" else "vp"
            for cls, cls_key in (("bezoldigd", "bez"), ("geen", "geen"),
                                 ("onbekend", "onbekend")):
                parts.append(
                    f'<article class="card highlight"><p class="big-number">'
                    f'{s[cls]["n"]} / {tot_n}</p>'
                    f'<p>{esc(t(lang, f"cumul_ov_{short}_{cls_key}"))}</p>'
                    f'<p class="note">{esc(s[cls]["names"])}</p></article>')
        parts.append("</div>")
    parts.append("</section>")
    return "\n".join(parts)


# ------------------------------------------------- bijverdiensten (punt 18)
# Ronde 4, punt 18 (gebruiker akkoord 30 december 2026): een eigen pagina
# "Bijverdiensten" met de tellingen, de grootste exacte nevenbedragen en
# per assemblee wie wat bijverdient, plus werkende-burgerspictogrammen
# bij de publiek betaalde nevenmandaten. Definitie, overal op de site
# dezelfde: een nevenmandaat is een bezoldigde aangifteregel die NIET het
# hoofdambt is. Het hoofdambt zelf (een ministersambt in een regering, of
# de eigen parlementszetel) telt nooit mee; een mandaat in een ándere
# assemblee wel. De records bevatten de eigen parlementszetel al niet;
# wat hier nog wordt uitgesloten, zijn de vroegere ministersambten in de
# fiches van wie nu parlementslid is (dat was in 2024 hun hoofdambt).
_BIJV_FORK_RE = re.compile(r"€\s*([\d.]+)\s*[–—-]\s*([\d.]+)")
_BIJV_VAL_RE = re.compile(r"€\s*([\d.]+(?:,\d{2})?)")
_BIJV_ASSEMBLY_KW = {
    "kamer": ("kamer van volksvertegenwoordigers", "chambre des représentants"),
    "vlaamsparlement": ("vlaams parlement", "parlement flamand"),
    "waalsparlement": ("parlement de wallonie", "waals parlement", "parlement wallon"),
    "fwbparlement": ("parlement de la fédération wallonie-bruxelles",
                     "parlement van de franse gemeenschap",
                     "parlement de la communauté française"),
    "brusselsparlement": ("brussels hoofdstedelijk parlement",
                          "parlement de la région de bruxelles",
                          "parlement bruxellois", "parlement van het brussels",
                          "raad van de vlaamse gemeenschapscommissie"),
    "dgparlement": ("parlament der deutschsprachigen",
                    "parlement de la communauté germanophone"),
    "europarlement": ("parlement européen", "europees parlement",
                      "parlement europeen", "european parliament"),
}
_BIJV_GOV_KW = {
    "federaal": ("gouvernement fédéral", "federale regering", "gouvernement federal"),
    "vlaanderen": ("vlaamse regering", "gouvernement flamand"),
    "wallonie": ("gouvernement wallon", "waalse regering"),
    "brussel": ("gouvernement de la région de bruxelles",
                "brusselse hoofdstedelijke regering", "gouvernement bruxellois",
                "brusselse regering"),
    "fwb": ("gouvernement de la fédération", "regering van de franse gemeenschap",
            "gouvernement de la communauté française"),
    "dg": ("regierung der deutschsprachigen", "regering van de duitstalige"),
}
_BIJV_MINISTER_RE = re.compile(
    r"(minister|ministre|staatssecretaris|secrétaire d.état)", re.I)
_BIJV_LOCAL_RE = re.compile(
    r"(burgemeester|bourgmestre|schepen|échevin|gemeenteraad|conseil communal|"
    r"conseiller communal|provincieraad|conseil provincial|député provincial|"
    r"politieraad|conseil de police|bijzonder comité|comité spécial|bcsd|"
    r"ocmw|cpas)", re.I)
_BIJV_PROFESSION_RE = re.compile(
    r"(bediende|leerkracht|leraar|advocaat|arts|zelfstandige|attaché|ambtenaar|"
    r"medewerker|kabinetschef|chargé de cours|gastprofessor|financieel analist|"
    r"persverantwoordelijke|preventieadviseur|schooldirecteur|zaakvoerder|"
    r"huisarts|docent)", re.I)
_BIJV_MUNI_ORG_RE = re.compile(
    r"^(stad|gemeente|commune|ville|stadt|provincie|province)\b", re.I)
_BIJV_PUBLIC_ORG_KW = (
    "intercommunale", "intergemeentelijk", "intermunicipale",
    "opdrachthoudende vereniging", "dienstverlenende vereniging",
    "van publiek recht", "de droit public", "politiezone", "zone de police",
    "zone de secours", "hulpverleningszone", "fod ", "spf ", "spw ",
    "vlaamse overheid", "vlaams ministerie", "vlaamse regulator",
    "agentschap", "autonoom gemeentebedrijf", "province de", "provincie ",
    "gouverneur", "gemeenschapsonderwijs", "woonmaatschappij",
    "sociale huisvesting", "sociale woningmaatschappij", "société wallonne",
    "maatschappij voor het intercommunaal vervoer", "vereniging van ocmw",
    "welzijnsvereniging", "zorgbedrijf", "sibelga", "interfin", "sibelgas",
    "swde", "fluvius", "de lijn", "de watergroep", "de vlaamse waterweg",
    "sncb", "nmbs", "nationale loterij", "havenbedrijf", "port of antwerp",
    "haven oostende", "lrm", "bep ", "spi ", "idelux", "inasep", "idea -",
    "iile", "iok ", "ivago", "pidpa", "ecowerf", "interwaas", "haviland",
    "igean", "verko", "mirom", "spaque", "lojega", "log'iris",
    "maison virtonaise", "publigas", "publi-t", "creat", "uvc brugmann",
    "iris-faîtière", "one -", "vlm", "kansspelcommissie", "régie communale",
    "rca -", "wonen cv", "woonland", "woonboog", "woonschakel",
    "sociaal wonen", "sw+", "stadsbestuur", "regeringscommissaris",
)


def bijv_body_class(org):
    """Classificeer de instelling van een aangifteregel naar het
    assemblee- of regeringsid van de site, of None voor andere
    instellingen (gemeenten, intercommunales, bedrijven, verenigingen)."""
    o = (org or "").lower()
    if re.match(r"^(senaat|sénat)\b", o):
        return "senaat"
    for gid, kws in _BIJV_ASSEMBLY_KW.items():
        if any(kw in o for kw in kws):
            return gid
    for gid, kws in _BIJV_GOV_KW.items():
        if any(kw in o for kw in kws):
            return gid
    return None


def bijv_parse_amount(amount):
    """Lees een bedragcel uit de aangifte: ('exact', waarde, None) voor
    een bedrag (eventueel door de aangifte afgerond of in twee regels
    voor één mandaat — dan telt het grootste deelbedrag, er wordt nooit
    opgeteld), ('fork', min, max) voor een vork, (None, None, None) als
    er geen bedrag te lezen valt."""
    if not amount:
        return (None, None, None)
    f = _BIJV_FORK_RE.search(amount)
    if f:
        return ("fork", float(f.group(1).replace(".", "")),
                float(f.group(2).replace(".", "")))
    vals = [float(x.replace(".", "").replace(",", "."))
            for x in _BIJV_VAL_RE.findall(amount)]
    if vals:
        return ("exact", max(vals), None)
    return (None, None, None)


def bijv_is_main_office(row):
    """Een ministersambt in een regering is een hoofdambt, nooit een
    bijverdienste (ook niet als het in 2024 het hoofdambt was van wie nu
    parlementslid is). Kabinetsmedewerkers zijn geen ministersambt."""
    return (bool(_BIJV_MINISTER_RE.search(row["role"]))
            and "kabinet" not in row["role"].lower()
            and bijv_body_class(row["org"]) in _BIJV_GOV_KW)


def bijv_is_public(row):
    """Wordt dit nevenmandaat uit publiek geld betaald? Alleen dan komt
    er een werkende-burgersvertaling bij. De categorieën van punt 18:
    parlementaire mandaten in andere assemblees, lokale mandaten, en
    mandaten bij intercommunales en overheidsbedrijven of -instellingen.
    Beroepen (bediende, leerkracht, advocaat, kabinetsmedewerker, ...)
    zijn geen mandaten en krijgen nooit een pictogram; bij twijfel over
    een instelling geldt privaat (geen pictogram)."""
    if _BIJV_PROFESSION_RE.search(row["role"]):
        return False
    if bijv_body_class(row["org"]) in _BIJV_ASSEMBLY_KW or \
            bijv_body_class(row["org"]) == "senaat":
        return True
    if _BIJV_LOCAL_RE.search(row["role"]):
        return True
    if _BIJV_MUNI_ORG_RE.search(row["org"] or ""):
        return True
    o = (row["org"] or "").lower()
    return any(kw in o for kw in _BIJV_PUBLIC_ORG_KW)


def _bijv_row_info(row):
    kind, lo, hi = bijv_parse_amount(row.get("amount"))
    return {"row": row, "kind": kind, "lo": lo, "hi": hi,
            "main": bijv_is_main_office(row),
            "public": bijv_is_public(row),
            "side_paid": row["paid"] == "ja" and not bijv_is_main_office(row)}


# Per persoon vooraf berekend: de verrijkte aangifteregels, de bezoldigde
# nevenmandaten (hoofdambt uitgesloten) en of er een bezoldigd hoofdambt
# is weggelaten.
CUMUL_SIDE = {}
for _slug, _rec in CUMUL_RECORDS.items():
    _infos = [_bijv_row_info(r) for r in _rec["rows"]]
    CUMUL_SIDE[_slug] = {
        "infos": _infos,
        "paid": [i for i in _infos if i["side_paid"]],
        "main_paid": any(i["main"] and i["row"]["paid"] == "ja" for i in _infos),
    }
BIJV_PERSONS = [s for s, v in CUMUL_SIDE.items() if v["paid"]]
BIJV_N_EXACT = sum(1 for v in CUMUL_SIDE.values() for i in v["paid"]
                   if i["kind"] == "exact")
BIJV_N_FORK = sum(1 for v in CUMUL_SIDE.values() for i in v["paid"]
                  if i["kind"] == "fork")
_BIJV_SCALE = 200000.0  # gedeelde balkschaal: het grootste nevenbedrag


def bijv_workers_html(info, lang):
    """Werkende-burgersvertaling bij één nevenmandaat, alleen voor
    publiek betaalde mandaten: bij een exact bedrag het omgerekende
    aantal met fracties (zoals bij de dienstwagens), bij een vork het
    bereik in burgers. Basis € 41.616 per gemiddelde werknemer per jaar,
    dezelfde als overal op de site."""
    if not info["side_paid"] or not info["public"] or not info["kind"]:
        return ""
    chip = (f'<span class="chip chip-berekening">'
            f'{esc(EXTRA["calculation"][lang])}</span> ')
    if info["kind"] == "exact":
        n = info["lo"] / WORKER_BASIS
        whole = int(n)
        frac = n - whole
        if n < 1:
            icons = person_icon(n)
        else:
            icons = "".join(person_icon() for _ in range(whole))
            if frac >= 0.02:
                icons += person_icon(frac)
        label = t(lang, "workers_car").format(n=fmt_num(n, 2))
    else:
        icons = person_icon(0.0)
        label = t(lang, "bijv_workers_range").format(
            a=fmt_num(info["lo"] / WORKER_BASIS, 1),
            b=fmt_num(info["hi"] / WORKER_BASIS, 1))
    return (f'<span class="cumul-workers">{chip}'
            f'<span class="cumul-worker-icons">{icons}</span> '
            f'<span class="cumul-workers-text">{esc(label)}</span></span>')


def bijv_bar_html(info, lang):
    """Balk op de gedeelde schaal tot € 200.000: een exact bedrag als
    volle balk vanaf nul, een vork als balk van minimum tot maximum."""
    if info["kind"] == "exact":
        pct = info["lo"] / _BIJV_SCALE * 100
        return (f'<div class="bijv-bar" role="img" '
                f'aria-label="{esc(t(lang, "bijv_bar_exact_label"))}">'
                f'<div class="bijv-track"><div class="bijv-fill" '
                f'style="width:{pct:.1f}%"></div></div></div>')
    if info["kind"] == "fork":
        left = info["lo"] / _BIJV_SCALE * 100
        width = (info["hi"] - info["lo"]) / _BIJV_SCALE * 100
        return (f'<div class="bijv-bar" role="img" '
                f'aria-label="{esc(t(lang, "bijv_bar_fork_label"))}">'
                f'<div class="bijv-track"><div class="bijv-range" '
                f'style="margin-left:{left:.1f}%;width:{width:.1f}%">'
                f'</div></div></div>')
    return ""


def bijv_biggest(side):
    """Het grootste nevenmandaat van een persoon: hoogste bedrag, bij een
    vork de bovengrens. Alleen om te ordenen en te tonen; er wordt niets
    opgeteld."""
    def key(i):
        v = i["hi"] if i["kind"] == "fork" else i["lo"]
        return (v or 0, 1 if i["kind"] == "exact" else 0)
    return max(side["paid"], key=key) if side["paid"] else None


def cumul_summary_html(person, lang):
    """Samenvattende regel boven het nevenmandatenblok (punt 18a): het
    aantal bezoldigde nevenmandaten in 2024 en of de bedragen exact
    bekend zijn of alleen als vork. Bij een gat of zonder bezoldigd
    nevenmandaat de passende bestaande formulering."""
    rec = CUMUL_RECORDS.get(person["slug"])
    if not rec or not rec.get("matched"):
        return ""
    side = CUMUL_SIDE[person["slug"]]
    if rec.get("gap") == "geen-aangifte-2024":
        txt = t(lang, "bijv_summary_gap")
    elif not side["paid"]:
        txt = t(lang, "bijv_summary_none")
    else:
        n = len(side["paid"])
        head = (t(lang, "bijv_summary_one") if n == 1
                else t(lang, "bijv_summary_many").format(n=n))
        has_exact = any(i["kind"] == "exact" for i in side["paid"])
        has_other = any(i["kind"] != "exact" for i in side["paid"])
        if has_exact and has_other:
            suffix = t(lang, "bijv_summary_mixed")
        elif has_exact:
            suffix = t(lang, "bijv_summary_exact_one" if n == 1
                       else "bijv_summary_exact_many")
        else:
            suffix = t(lang, "bijv_summary_fork_one" if n == 1
                       else "bijv_summary_fork_many")
        txt = f"{head} — {suffix}."
    if side["main_paid"]:
        txt += f' {t(lang, "bijv_summary_main")}'
    return f'<p class="cumul-summary"><strong>{esc(txt)}</strong></p>'


BIJV_TITLES = {
    "tellingen": {"nl": "Tellingen en uitleg", "fr": "Comptages et explications",
                  "de": "Zählungen und Erläuterung", "en": "Counts and explanation"},
    "assemblees": {"nl": "Per assemblee", "fr": "Par assemblée",
                   "de": "Je Versammlung", "en": "Per assembly"},
}
_BIJV_GROUP_ORDER = ("federaal", "vlaanderen", "wallonie", "brussel", "fwb",
                     "dg", "kamer", "vlaamsparlement")


def build_bijverdiensten(lang):
    """De overzichtspagina Bijverdiensten (punt 18b): eerlijk telblok,
    de uitleg waarom er geen totaal staat, de grootste exacte
    nevenbedragen en per assemblee iedereen met een bezoldigd
    nevenmandaat, met balken op één gedeelde schaal en de
    werkende-burgersvertaling waar het publiek geld is."""
    full = LANG_PREFIX[lang] + "bijverdiensten.html"
    head = [f"<h1>{esc(t(lang, 'nav_bijverdiensten'))}</h1>",
            f'<p class="intro">{esc(t(lang, "bijv_intro"))}</p>']
    # --- telblok + vorkenuitleg
    seg = list(head)
    seg.append('<div class="cards">')
    for n, key in ((f"{len(BIJV_PERSONS)} / 320", "bijv_card_persons"),
                   (str(BIJV_N_EXACT), "bijv_card_exact"),
                   (str(BIJV_N_FORK), "bijv_card_fork")):
        seg.append(f'<article class="card highlight"><p class="big-number">{n}</p>'
                   f'<p>{esc(t(lang, key))}</p></article>')
    seg.append("</div>")
    seg.append(f'<h2>{esc(t(lang, "bijv_forks_title"))}</h2>')
    seg.append(f'<p>{esc(t(lang, "bijv_forks_text"))}</p>')
    seg.append(f'<p class="note">{esc(t(lang, "bijv_source_note"))}</p>')
    # --- grootste exacte nevenbedragen
    exacts = []
    for slug in BIJV_PERSONS:
        person = PEOPLE_BY_SLUG[slug]
        for i in CUMUL_SIDE[slug]["paid"]:
            if i["kind"] == "exact":
                exacts.append((i["lo"], slug, person, i))
    exacts.sort(key=lambda x: -x[0])
    # Prévot staat bovenaan (gebruikersvoorstel, goedgekeurd 30 dec
    # 2026): zijn partijvoorzitterschap is met € 200.000 afgerond het
    # grootste nevenbedrag van de hele controle; de tegenstrijdigheid
    # met de vork uit zijn verklaring over 2023 staat eronder.
    prevot = [e for e in exacts if e[1] == "maxime-prevot"
              and "Action solidaire" in e[3]["row"]["org"]]
    rest = [e for e in exacts if e not in prevot]
    top = (prevot + rest)[:12]
    seg_top = [f'<section><h2>{esc(t(lang, "bijv_top_title"))}</h2>',
               f'<p>{esc(t(lang, "bijv_top_note"))}</p>']
    trs = []
    for _v, slug, person, i in top:
        row = i["row"]
        href = rel_href(full, LANG_PREFIX[lang] + f"politici/{slug}.html")
        workers = bijv_workers_html(i, lang)
        trs.append("<tr>"
                   f'<td><a href="{href}">{esc(person["name"])}</a></td>'
                   f"<td>{esc(row['role'])}</td>"
                   f"<td>{esc(row['org'])}</td>"
                   f"<td>{esc(row['amount'])}{bijv_bar_html(i, lang)}</td>"
                   f"<td>{workers}</td>"
                   f"<td>{cumul_sources_cell(row, lang)}</td>"
                   "</tr>")
    seg_top.append("<table class='bijv-table'><thead><tr>"
                   f"<th>{esc(t(lang, 'bijv_col_name'))}</th>"
                   f"<th>{esc(t(lang, 'cumul_col_role'))}</th>"
                   f"<th>{esc(t(lang, 'cumul_col_org'))}</th>"
                   f"<th>{esc(t(lang, 'cumul_col_amount'))}</th>"
                   f"<th>{esc(t(lang, 'bijv_col_workers'))}</th>"
                   f"<th>{esc(t(lang, 'cumul_col_sources'))}</th>"
                   "</tr></thead>"
                   f"<tbody>{''.join(trs)}</tbody></table>")
    contra = [c for c in CUMUL_OVERVIEW["contradictions"]
              if c["title"].startswith("Prévot")]
    for c in contra:
        seg_top.append(f'<p class="note"><em><strong>{esc(c["title"])}:</strong> '
                       f'{esc(c["text"])}</em></p>')
    seg_top.append("</section>")
    # --- per assemblee
    seg_asm = []
    for gid in _BIJV_GROUP_ORDER:
        members = []
        for slug in BIJV_PERSONS:
            person = PEOPLE_BY_SLUG[slug]
            if person["package"]["gov"] != gid:
                continue
            big = bijv_biggest(CUMUL_SIDE[slug])
            if big is None:
                continue
            big_val = big["hi"] if big["kind"] == "fork" else big["lo"]
            members.append((big_val or 0, person, big))
        if not members:
            continue
        members.sort(key=lambda x: (-x[0], surname_key(x[1]["name"])))
        seg_asm.append(f'<section><h2>{esc(pick(GOV_BY_ID[gid]["full_name"], lang))}</h2>')
        trs = []
        for _bv, person, big in members:
            row = big["row"]
            href = rel_href(full, LANG_PREFIX[lang] + f"politici/{person['slug']}.html")
            workers = bijv_workers_html(big, lang)
            trs.append("<tr>"
                       f'<td><a href="{href}">{esc(person["name"])}</a></td>'
                       f"<td class='num'>{len(CUMUL_SIDE[person['slug']]['paid'])}</td>"
                       f"<td>{esc(row['amount'])}<br>"
                       f"<span class='note'>{esc(row['role'])} — {esc(row['org'])}</span>"
                       f"{bijv_bar_html(big, lang)}</td>"
                       f"<td>{workers}</td>"
                       "</tr>")
        seg_asm.append("<table class='bijv-table'><thead><tr>"
                       f"<th>{esc(t(lang, 'bijv_col_name'))}</th>"
                       f"<th>{esc(t(lang, 'bijv_col_count'))}</th>"
                       f"<th>{esc(t(lang, 'bijv_col_biggest'))}</th>"
                       f"<th>{esc(t(lang, 'bijv_col_workers'))}</th>"
                       "</tr></thead>"
                       f"<tbody>{''.join(trs)}</tbody></table>")
        seg_asm.append("</section>")
    seg_asm.append(f'<p class="note">{esc(t(lang, "cumul_no_total"))} '
                   f'{esc(t(lang, "bijv_source_note"))}</p>')
    secs = [("tellingen", BIJV_TITLES["tellingen"][lang], "\n".join(seg), "compact"),
            ("top", t(lang, "bijv_top_title"), "\n".join(seg_top), "extended"),
            ("assemblees", BIJV_TITLES["assemblees"][lang], "\n".join(seg_asm), "extended")]
    return shop_sections_html("bijverdiensten", t(lang, "nav_bijverdiensten"),
                              lang, full, secs, with_full=True)


def vote_word(value, lang):
    return {"voor": t(lang, "votes_for"), "tegen": t(lang, "votes_against"),
            "onthouding": t(lang, "votes_abstain")}[value]


def vote_chip(value, lang):
    cls = {"voor": "chip-voor", "tegen": "chip-tegen",
           "onthouding": "chip-onthouding"}[value]
    return f'<span class="chip {cls}">{esc(vote_word(value, lang))}</span>'


def result_text(vote, lang):
    r = vote["result"]
    outcome = t(lang, "votes_outcome_" + vote["outcome"])
    return (f'{r["voor"]} {esc(t(lang, "votes_for"))} · {r["tegen"]} {esc(t(lang, "votes_against"))} · '
            f'{r["onthouding"]} {esc(t(lang, "votes_abstain"))} — {esc(outcome)}')


def render_votes_section(person, lang, full):
    """Blok 'Stemgedrag' op elk parlementsprofiel: alleen de verwerkte
    naamstemmingen van de eigen assemblee, met de stem van dit lid, de
    officiële uitslag en de bron per stemming. Wie in geen enkele verwerkte
    lijst voorkomt, krijgt de eerlijke nulmeting met uitleg."""
    asm = next((m["gov"] for m in person["mandates"] if m["gov"] in VOTES_BY_ASSEMBLY), None)
    if not asm:
        return ""
    all_votes = sorted(VOTES_BY_ASSEMBLY[asm], key=lambda v: (v["date"], v["nr"]))
    own = {v["id"]: own for a, v, own in VOTES_BY_SLUG.get(person["slug"], []) if a == asm}
    cast = [v for v in all_votes if v["id"] in own]
    n_cast = len(cast)
    dist = {k: sum(1 for v in cast if own[v["id"]] == k) for k in ("voor", "tegen", "onthouding")}
    period = ""
    if all_votes:
        period = f'{fmt_date(all_votes[0]["date"], lang)} – {fmt_date(all_votes[-1]["date"], lang)}'
    parts = [f'<section class="votes"><h2>{esc(t(lang, "votes_section"))}</h2>']
    parts.append(f'<p class="note">{len(all_votes)} {esc(t(lang, "votes_processed"))} · {esc(period)} · '
                 f'{esc(t(lang, "votes_cast"))}: {n_cast} / {len(all_votes)} · '
                 f'{esc(t(lang, "votes_for"))}: {dist["voor"]} · {esc(t(lang, "votes_against"))}: {dist["tegen"]} · '
                 f'{esc(t(lang, "votes_abstain"))}: {dist["onthouding"]}</p>')
    if not cast:
        key = "votes_none_vp" if asm == "vlaamsparlement" else "votes_none_kamer"
        parts.append(f'<p class="note">{esc(t(lang, key))}</p>')
    else:
        head = (f"<th>{esc(t(lang, 'votes_col_proposal'))}</th><th>{esc(t(lang, 'votes_col_own'))}</th>"
                f"<th>{esc(t(lang, 'votes_col_result'))}</th><th>{esc(t(lang, 'sources'))}</th>")
        trs = []
        for v in cast:
            trs.append("<tr>"
                       f"<td><strong>{esc(v['title'])}</strong><br><span class='note'>{esc(v['kind'])} · {esc(v['doc'])} · {esc(fmt_date(v['date'], lang))}</span></td>"
                       f"<td>{vote_chip(own[v['id']], lang)}</td>"
                       f"<td>{esc(result_text(v, lang))}</td>"
                       f"<td><a href=\"{esc(v['source_url'])}\" rel=\"noopener\">{esc(v['source_label'])}</a></td>"
                       "</tr>")
        parts.append(f"<table class='votes-table'><thead><tr>{head}</tr></thead>"
                     f"<tbody>{''.join(trs)}</tbody></table>")
    href = rel_href(full, LANG_PREFIX[lang] + f"regeringen/{asm}.html")
    parts.append(f'<p class="note">{esc(t(lang, "votes_full_coverage"))}: '
                 f'<a href="{href}">{esc(pick(GOV_BY_ID[asm]["name"], lang))}</a></p>')
    parts.append("</section>")
    return "\n".join(parts)


def render_votes_overview(gov, lang):
    """Overzichtsblok 'Stemgedrag' op de assembleepagina's: de volledige
    dekkingsverklaring uit de dataset, de verwerkte stemmingen met bron en
    de uitgebrachte stemmen per fractie (alleen leden met een profiel)."""
    asm = gov["id"]
    if asm not in VOTES_BY_ASSEMBLY:
        return ""
    data = STEMGEDRAG["assemblies"][asm]
    all_votes = sorted(data["votes"], key=lambda v: (v["date"], v["nr"]))
    parts = [f'<section class="votes-overview"><h2>{esc(t(lang, "votes_coverage_title"))}</h2>']
    parts.append(f'<p>{esc(pick(data["coverage"], lang))}</p>')
    head = (f"<th>{esc(t(lang, 'votes_col_proposal'))}</th><th>{esc(t(lang, 'votes_col_result'))}</th>"
            f"<th>{esc(t(lang, 'sources'))}</th>")
    trs = []
    for v in all_votes:
        trs.append("<tr>"
                   f"<td><strong>{esc(v['title'])}</strong><br><span class='note'>{esc(v['kind'])} · {esc(v['doc'])} · {esc(fmt_date(v['date'], lang))}</span></td>"
                   f"<td>{esc(result_text(v, lang))}</td>"
                   f"<td><a href=\"{esc(v['source_url'])}\" rel=\"noopener\">{esc(v['source_label'])}</a></td>"
                   "</tr>")
    parts.append(f"<table class='votes-table'><thead><tr>{head}</tr></thead>"
                 f"<tbody>{''.join(trs)}</tbody></table>")
    # Uitgebrachte stemmen per fractie, alleen van leden met een profiel;
    # de niet-gematchte namen staan in de dekkingsverklaring hierboven.
    by_party = {}
    for v in all_votes:
        for slug, own in v["votes"].items():
            p = PEOPLE_BY_SLUG.get(slug)
            if not p:
                continue
            row = by_party.setdefault(p["party"], {"voor": 0, "tegen": 0, "onthouding": 0})
            row[own] += 1
    if by_party:
        parts.append(f'<h3>{esc(t(lang, "votes_fractie_title"))}</h3>')
        fhead = (f"<th>Fractie</th><th>{esc(t(lang, 'votes_for'))}</th>"
                 f"<th>{esc(t(lang, 'votes_against'))}</th><th>{esc(t(lang, 'votes_abstain'))}</th>")
        ftrs = []
        for party in sorted(by_party, key=lambda x: -sum(by_party[x].values())):
            r = by_party[party]
            ftrs.append(f"<tr><td>{esc(party)}</td><td>{r['voor']}</td>"
                        f"<td>{r['tegen']}</td><td>{r['onthouding']}</td></tr>")
        parts.append(f"<table class='votes-table'><thead><tr>{fhead}</tr></thead>"
                     f"<tbody>{''.join(ftrs)}</tbody></table>")
        parts.append(f'<p class="note">{esc(t(lang, "votes_fractie_note"))}</p>')
    parts.append("</section>")
    return "\n".join(parts)


def driver_context_html(person, gov_id, lang):
    """Vaste contextzin bij het kabinet: de chauffeur zit in de
    kabinetsloonkost (geen eigen kostenlijn, geen dubbele telling)."""
    rec = CAR_RECORDS.get(f"{person['slug']}|{gov_id}")
    if not rec or not rec.get("drivers"):
        return ""
    d = rec["drivers"]
    txt = f'<p class="note driver-context">{esc(t(lang, "driver_context"))}'
    if lang != "nl":
        txt += f' <em>{esc(t(lang, "translation_pending"))}</em>'
    txt += f' {md_inline(d["text"])}</p>'
    return txt + sources_html(d.get("sources"))


def render_fleet(gov_id, lang, full):
    """Blok "Wagenpark en chauffeurs" op de regeringspagina: alleen de
    tekstuele vlootcontext en totalen plus de weigeringsnota. De wagens
    zelf (foto, model, balkje per minister) staan bewust alleen op de
    profielen; het vroegere vergelijkende overzicht op deze pagina was
    een dubbele weergave en is op vraag van de gebruiker verwijderd
    (29 december 2026)."""
    items = DIENSTWAGEN["fleet"].get(gov_id)
    if not items:
        return ""
    parts = [f'<section class="fleet"><h2>{esc(t(lang, "fleet_heading"))}</h2>']
    for item in items:
        if item.get("refusal"):
            parts.append(refusal_block_html(lang))
        else:
            parts.append(render_item(item, lang))
    parts.append("</section>")
    return "\n".join(parts)


# ------------------------------------------------------------------- layout
def active_section(path_in_lang):
    """Welke hoofdsectie van de bovenbalk hoort bij deze pagina (voor de
    actieve markering in de navigatie)."""
    if path_in_lang == "index.html":
        return "home"
    if path_in_lang.startswith("regeringen/kamer"):
        return "kamer"
    if path_in_lang.startswith("regeringen/vlaamsparlement"):
        return "vlaamsparlement"
    if path_in_lang.startswith(("regeringen/", "politici/")):
        return "governments"
    if path_in_lang.startswith("totaaloverzicht"):
        return "totals"
    if path_in_lang.startswith("bijverdiensten"):
        return "bijverdiensten"
    if path_in_lang.startswith("beloftes"):
        return "promises"
    if path_in_lang.startswith("burgerkant"):
        return "citizen"
    if path_in_lang.startswith("ons-kiessysteem"):
        return "kiessysteem"
    if path_in_lang.startswith("na-het-mandaat"):
        return "aftermandate"
    if path_in_lang.startswith("koningshuis"):
        return "royal"
    if path_in_lang.startswith("partijfinanciering"):
        return "partyfunding"
    if path_in_lang.startswith("geld"):
        return "geld"
    if path_in_lang.startswith("burgemeesters"):
        return "mayors"
    if path_in_lang.startswith("methodologie"):
        return "methodology"
    if path_in_lang.startswith(("rapport", "voorbeeldrapport")):
        return "shop"
    return ""


CART_SVG = ('<svg class="cart-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
            '<circle cx="9" cy="20.4" r="1.5"/><circle cx="18.6" cy="20.4" r="1.5"/>'
            '<path d="M2.6 3.2h2.1l2.5 12.3a1.8 1.8 0 0 0 1.8 1.5h8.6a1.8 1.8 0 0 0 1.8-1.4L21.4 7H6"/></svg>')


def layout(lang, path_in_lang, title, body, description="", shop_script=False, body_class="", mayor_search=False):
    full = LANG_PREFIX[lang] + path_in_lang
    css = rel_href(full, "assets/style.css")
    active = active_section(path_in_lang)
    # Hoofdnavigatie gegroepeerd in hoofdstukken met uitklapmenu's
    # (details/summary), beslist 1 jan 2027 omdat de platte rij van 15
    # tabbladen te lang werd. Elk vroeger navigatie-item zit in precies
    # één hoofdstuk; geen enkele link is verwijderd. De panelen hangen
    # sinds 2 jan 2027 aan de navigatiebalk zelf (volle breedte, recht
    # eronder) in plaats van aan hun eigen knop, en nav.js zorgt dat er
    # maar één paneel tegelijk openstaat.
    # Structuur: (hoofdstuklabel of None voor een directe link, items),
    # met per item (href, sectiesleutel, label).
    nav_groups = [
        (None, [("index.html", "home", t(lang, "nav_home"))]),
        (t(lang, "nav_ch_governments"), [
            ("regeringen/federaal.html", "governments", t(lang, "nav_all_governments")),
            ("burgemeesters.html", "mayors", t(lang, "nav_mayors")),
            ("koningshuis.html", "royal", t(lang, "nav_royal")),
            ("na-het-mandaat.html", "aftermandate", t(lang, "nav_after_mandate")),
        ]),
        (t(lang, "nav_ch_parliaments"), [
            ("regeringen/kamer.html", "kamer", t(lang, "nav_kamer")),
            ("regeringen/vlaamsparlement.html", "vlaamsparlement", t(lang, "nav_vlaamsparlement")),
        ]),
        (t(lang, "nav_ch_money"), [
            ("geld.html", "geld", t(lang, "nav_geld")),
            ("totaaloverzicht.html", "totals", t(lang, "nav_totals")),
            ("bijverdiensten.html", "bijverdiensten", t(lang, "nav_bijverdiensten")),
            ("partijfinanciering.html", "partyfunding", t(lang, "nav_partyfunding")),
        ]),
        (t(lang, "nav_ch_system"), [
            ("ons-kiessysteem.html", "kiessysteem", t(lang, "nav_kiessysteem")),
            ("beloftes.html", "promises", t(lang, "nav_promises")),
            ("methodologie.html", "methodology", t(lang, "nav_methodology")),
        ]),
        (None, [("burgerkant.html", "citizen", t(lang, "nav_citizen"))]),
    ]

    def nav_link(href, key, label):
        return (f'<a class="nav-link{" active" if key == active else ""}" '
                f'href="{rel_href(full, LANG_PREFIX[lang] + href)}">{esc(label)}</a>')

    nav_parts = []
    for chapter, items in nav_groups:
        if chapter is None:
            nav_parts.append(nav_link(*items[0]))
            continue
        chapter_active = any(key == active for _, key, _ in items)
        links = "".join(nav_link(href, key, label) for href, key, label in items)
        nav_parts.append(
            f'<details class="nav-group">'
            f'<summary class="nav-link nav-summary{" active" if chapter_active else ""}">'
            f'{esc(chapter)}</summary>'
            f'<div class="nav-panel">{links}</div></details>')
    nav_html = "".join(nav_parts)
    switcher = "".join(
        f'<a class="lang-link{" active" if l2 == lang else ""}" '
        f'href="{rel_href(full, LANG_PREFIX[l2] + path_in_lang)}">{LANG_NAME[l2]}</a>'
        for l2 in LANGS)
    # Winkelmandje van "Rapport op maat": het icoon staat in de navigatie
    # van élke pagina en linkt naar de shoppagina; de teller erbij wordt
    # door shop.js bijgewerkt op de pagina's waar dat script laadt (de
    # profielen, de shoppagina en de rapportpagina) en blijft elders
    # verborgen, zodat hij nooit een verkeerd aantal toont.
    cart = (f'<a class="cart-link" href="{rel_href(full, LANG_PREFIX[lang] + "rapport.html")}" '
            f'aria-label="{esc(t(lang, "shop_cart_label"))}" title="{esc(t(lang, "nav_shop"))}">'
            f'{CART_SVG}<span class="cart-count" data-cart-count hidden>0</span></a>')
    # shop.js laadt alleen waar de shopfunctie het nodig heeft (zie README,
    # "Rapport op maat", en de methodologie). nav.js laadt op élke pagina:
    # het schuift de navigatiebalk bij het laden mee, zodat het actieve item
    # links in de balk staat en zichtbaar is dat er nog items achter zitten.
    script_tag = (f'<script src="{rel_href(full, "assets/shop.js")}" defer></script>'
                  if shop_script else "")
    if mayor_search:
        script_tag += (f'<script src="{rel_href(full, "assets/mayor-search.js")}"'
                       f' defer></script>')
    script_tag += f'<script src="{rel_href(full, "assets/nav.js")}" defer></script>'
    body_attr = f' class="{esc(body_class)}"' if body_class else ""
    mail = ("mailto:melding@watkostdepolitiek.be"
            "?subject=" + html.escape(f"Melding mogelijke fout — {title}", quote=True))
    # Mobiele robuustheid (structureel, voor alle pagina's): elke tabel krijgt
    # een eigen horizontaal schuifbare container, zodat een brede tabel (bv.
    # de nevenmandatentabel) nooit de hele pagina breder dan het scherm maakt.
    body = re.sub(r"<table(?=[\s>])", '<div class="table-scroll"><table', body)
    body = body.replace("</table>", "</table></div>")
    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} — WatKostDePolitiek.be</title>
<meta name="description" content="{esc(description or t(lang, 'tagline'))}">
<link rel="stylesheet" href="{css}">
</head>
<body{body_attr}>
<header class="site-header">
<div class="wrap header-in">
<a class="brand" href="{rel_href(full, LANG_PREFIX[lang] + 'index.html')}">WatKost<span class="brand-red">DePolitiek</span>.be</a>
<nav class="main-nav">{nav_html}</nav>
{cart}
<div class="lang-switch">{switcher}</div>
</div>
<div class="tricolor" aria-hidden="true"></div>
</header>
<main class="wrap">
{body}
</main>
<footer class="site-footer">
<div class="wrap">
<p>{esc(t(lang, 'footer_note'))}</p>
<p>{esc(t(lang, 'footer_rights'))}</p>
<p>{esc(t(lang, 'peildatum'))} · <a class="report" href="{mail}">{esc(t(lang, 'report_error'))}</a></p>
</div>
</footer>
{script_tag}
</body>
</html>
"""


def write_page(lang, path_in_lang, title, body, description="", shop_script=False, body_class="", mayor_search=False):
    out = DIST / LANG_PREFIX[lang] / path_in_lang
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(layout(lang, path_in_lang, title, body, description,
                          shop_script=shop_script, body_class=body_class,
                          mayor_search=mayor_search), encoding="utf-8")


# --------------------------------------------------------------- pakket render
def render_package(person, lang):
    pkg_ref = person["package"]
    gov = pkg_ref["gov"]
    tpl = PACKAGES[gov]
    parts = [f'<section class="package"><h2>{esc(t(lang, "personal_package"))} — {esc(pick(GOV_BY_ID[gov]["name"], lang))}</h2>']
    parts.append(f'<p>{esc(pick(tpl["intro"], lang))}</p>')
    if pkg_ref.get("paid_by"):
        parts.append(f'<p class="paid-by"><strong>{esc(EXTRA["paid_by"][pkg_ref["paid_by"]][lang])}</strong></p>')
    if tpl.get("salary_not_public"):
        parts.append(f'<p class="salary-not-public"><strong>{esc(t(lang, "salary_not_public"))}</strong></p>')
    rows = []
    year_parts = []
    if gov == "brussel":
        tariff = pkg_ref["tariff"]
        sal = tpl["salary_minister"] if tariff == "minister" else tpl["salary_sts"]
        rows.append((pick(tpl["salary_label"], lang), fmt_money(sal), t(lang, "per_year")))
    rows_src = tpl["rows"]
    if gov == "dgparlement" and pkg_ref.get("tariff") and tpl.get("rows_" + pkg_ref["tariff"]):
        # PDG: voorzitter en gemeenschapssenator hebben eigen forfaitaire
        # rijen in plaats van het rekenvoorbeeld voor gewone leden.
        rows_src = tpl["rows_" + pkg_ref["tariff"]]
    for row in rows_src:
        if "amount_hoog" in row:
            amount = row["amount_hoog"] if pkg_ref.get("tariff") == "hoog" else row["amount_laag"]
        else:
            amount = row["amount"]
        per = t(lang, "per_month") if row["per"] == "maand" else t(lang, "per_year")
        note = f' <span class="row-note">{esc(pick(row["note"], lang))}</span>' if row.get("note") else ""
        rows.append((esc(pick(row["label"], lang)) + note, fmt_money(amount), per))
        year_parts.append((pick(row["label"], lang), amount * 12 if row["per"] == "maand" else amount))
    if rows:
        trs = "".join(f"<tr><td>{lbl}</td><td class='num'>{amt}</td><td>{per}</td></tr>"
                      for lbl, amt, per in rows)
        parts.append(f"<table class='package-table'>{trs}</table>")
    total = None
    conv = None
    if gov == "federaal":
        total = tpl["total_hoog"] if pkg_ref.get("tariff") == "hoog" else tpl["total_laag"]
        conv = tpl["conversion_hoog"] if pkg_ref.get("tariff") == "hoog" else tpl["conversion_laag"]
    elif gov in ("vlaanderen", "wallonie", "fwb"):
        total = tpl["total_year"]
    elif gov == "brussel":
        total = tpl["total_minister"] if pkg_ref["tariff"] == "minister" else tpl["total_sts"]
        conv = tpl["conversion_minister"] if pkg_ref["tariff"] == "minister" else tpl["conversion_sts"]
    elif gov == "dg":
        total = tpl["total"]
        conv = tpl["conversion"]
    elif gov in ("kamer", "vlaamsparlement", "senaat", "waalsparlement",
                 "brusselsparlement", "fwbparlement", "europarlement"):
        # Parlementslaag: één pakket per assemblee, totaal per jaar plus
        # omrekening uit het pakket zelf (packages.json).
        total = tpl["total_year"]
        conv = tpl.get("conversion")
    elif gov == "dgparlement":
        tf = pkg_ref.get("tariff")
        total = tpl.get("total_" + tf) if tf and tpl.get("total_" + tf) else tpl["total_year"]
        conv = tpl.get("conversion")
    pie_rendered = False
    if total is not None and not tpl.get("salary_not_public") and gov != "brussel":
        # Schijfdiagram van de pakketopbouw, direct na de tabel: alleen als
        # alle delen volledig gestaafd en op de pagina getoond zijn en hun
        # som op het getoonde totaal uitkomt (zie README, "Schijfdiagrammen").
        # Brussel is een maximumpakket; bij Vlaanderen, Wallonië en de FWB is
        # de wedde niet publiek — daar dus nooit een diagram.
        pie_parts = [(lbl, amt) for lbl, amt in year_parts if amt]
        # no_pie (PDG-rekenvoorbeeld): de onderdelen zijn wel gestaafd,
        # maar het "totaal" is een voorbeeld, geen vast pakket — geen
        # diagram en geen pictogram. Met een tarief (voorzitter/senator)
        # geldt het forfaitaire totaal wel en rendert alles normaal.
        no_pie = tpl.get("no_pie") and not pkg_ref.get("tariff")
        if pie_parts and not no_pie and abs(sum(a for _, a in pie_parts) - total) < 1:
            parts.append(f'<h3>{esc(t(lang, "pie_package_title"))}</h3>')
            parts.append(pie_chart(pie_parts, lang))
            # Gebruiksgemakronde 29 dec 2026 (punt 5): direct onder het
            # diagram het aantal werkende burgers dat dit pakket betaalt,
            # als pictogramrij met de telling in tekst. Alleen hier, waar
            # het diagram bestaat (federaal, DG, Kamer, Vlaams Parlement):
            # bij een niet-publieke wedde of een maximumpakket is er geen
            # hard totaal en dus ook geen pictogram.
            parts.append(workers_block(total, lang, "workers_package"))
            pie_rendered = True
    if total is not None and not pie_rendered and tpl.get("workers_without_pie"):
        # Hard officieel totaal zonder publieke opsplitsing (Brussels
        # Parlement, kadaster): wel het pictogramblok, geen diagram.
        parts.append(workers_block(total, lang, "workers_package"))
    if total is not None:
        parts.append(
            f'<p class="package-total"><span class="chip chip-berekening">{esc(EXTRA["calculation"][lang])}</span> '
            f'{esc(pick(tpl["total_label"], lang))}: <strong>{fmt_money(total)}</strong> {esc(t(lang, "per_year"))}</p>')
        parts.append(f'<p class="note">{esc(pick(tpl["total_note"], lang))}</p>')
    if conv:
        parts.append(f'<p class="conversion">{esc(t(lang, "conversion_line").format(n=fmt_num(conv["employees"], 1)))}</p>')
    if person.get("package_note"):
        parts.append(f'<p class="note">{esc(pick(person["package_note"], lang))}</p>')
    parts.append(sources_html(tpl.get("sources")))
    parts.append("</section>")
    return "\n".join(parts)


def member_key_figure(person, gov, lang):
    """Kerncijfer op een ledenkaart van een regeringspagina."""
    pkg = person["package"]
    notpub = t(lang, "salary_not_public")
    if gov == "federaal":
        tot = PACKAGES["federaal"]["total_hoog"] if pkg["tariff"] == "hoog" else PACKAGES["federaal"]["total_laag"]
        return f"{fmt_money(tot)} {t(lang, 'per_year')}"
    if gov == "vlaanderen":
        return f"{fmt_money(13386.24)} {t(lang, 'per_year')} · {notpub}"
    if gov == "wallonie":
        return f"{fmt_money(16525.80)} {t(lang, 'per_year')} · {notpub}"
    if gov == "brussel":
        tot = PACKAGES["brussel"]["total_minister"] if pkg["tariff"] == "minister" else PACKAGES["brussel"]["total_sts"]
        return f"{fmt_money(tot)} {t(lang, 'per_year')}"
    if gov == "fwb":
        if person["slug"] == "boris-dillies":
            return t(lang, "double_hat")
        if person["slug"] == "yves-coppieters":
            return f"{fmt_money(16525.80)} {t(lang, 'per_year')} · {notpub}"
        return f"{fmt_money(16525.80)} {t(lang, 'per_year')} · {notpub}"
    if gov == "dg":
        return f"{fmt_money(211320.57)} {t(lang, 'per_year')}"
    if gov in ("kamer", "vlaamsparlement", "waalsparlement", "brusselsparlement",
               "fwbparlement", "europarlement"):
        return f"{fmt_money(PACKAGES[gov]['total_year'])} {t(lang, 'per_year')}"
    if gov == "dgparlement":
        tpl = PACKAGES["dgparlement"]
        tf = pkg.get("tariff")
        if tf and tpl.get("total_" + tf):
            return f"{fmt_money(tpl['total_' + tf])} {t(lang, 'per_year')}"
        example = {"nl": "rekenvoorbeeld", "fr": "exemple de calcul",
                   "de": "Rechenbeispiel", "en": "worked example"}[lang]
        return f"{fmt_money(tpl['total_year'])} {t(lang, 'per_year')} · {example}"
    if gov == "senaat":
        if pkg["gov"] == "senaat":
            return f"{fmt_money(PACKAGES['senaat']['total_year'])} {t(lang, 'per_year')}"
        # Deelstaatsenator: de Senaat betaalt € 0 extra; toon het pakket
        # van het eigen parlement van de senator.
        own = own_package_total(person)
        if own is not None:
            return f"{fmt_money(own)} {t(lang, 'per_year')}"
        return notpub
    return ""


def own_package_total(person):
    """Het jaartotaal van het eigen pakket van een persoon (voor kaarten
    in een andere assemblee, bv. een deelstaatsenator op de Senaatspagina).
    None waar het pakket geen hard totaal heeft (wedde niet publiek)."""
    pkg = person["package"]
    g = pkg["gov"]
    tpl = PACKAGES[g]
    if tpl.get("salary_not_public"):
        return None
    if g == "federaal":
        return tpl["total_hoog"] if pkg.get("tariff") == "hoog" else tpl["total_laag"]
    if g == "brussel":
        return tpl["total_minister"] if pkg.get("tariff") == "minister" else tpl["total_sts"]
    if g == "dg":
        return tpl["total"]
    if g == "dgparlement":
        tf = pkg.get("tariff")
        return tpl.get("total_" + tf) if tf and tpl.get("total_" + tf) else tpl["total_year"]
    return tpl.get("total_year")


# ------------------------------------------------------------------ pagina's
# ------------------------------------------------------- "Rapport op maat"
# Shopfunctie (gebruiker, 29 december 2026): bezoekers vinken blokken op de
# profielen aan en stellen zo een eigen rapport samen, met een winkelmandje
# en een shoppagina. Prijsmodel door de gebruiker beslist: compact stuk
# € 0,25, uitgebreid stuk € 0,49, minimum € 4,95 en maximum € 19,95 per
# rapport. Betalen is nog niet actief (prototype; Stripe en Vercel Pro
# komen later), maar selectie, mandje en voorbeeldrapport werken volledig.
# Alle prijzen in centen, zodat er nergens met zwevende komma wordt
# gerekend. De selectie leeft uitsluitend in de browser van de bezoeker
# (localStorage, sleutel wkdp-cart-v1); er gaat niets naar een server.
SHOP_PRICE_CENTS = {"compact": 25, "extended": 49}
SHOP_MIN_CENTS = 495
SHOP_MAX_CENTS = 1995
# Harde grens per rapport (beslissing gebruiker, 29 december 2026, mede om
# copycats af te remmen): maximaal 40 stukken. Telregel: elk los blok telt
# als 1 stuk; een "volledig profiel" telt als het aantal blokken dat erin
# zit. shop.js handhaaft de grens; SHOP_FULL_PIECES houdt per slug bij
# hoeveel blokken een volledig profiel telt (gevuld tijdens de bouw).
SHOP_MAX_PIECES = 40
SHOP_FULL_PIECES = {}

# ------------------------------------------------------------ beschermlaag
# Beschermlaag tegen kopiëren (beslissing gebruiker, 29 december 2026,
# methodologie v1.9): build.py schrijft bij elke bouw een robots.txt in de
# wortel van dist. De bekende AI-crawlers en AI-assistentbots krijgen er
# expliciet "Disallow: /" voor de hele site; gewone zoekmachines (Googlebot,
# Bingbot, ...) blijven welkom via de algemene groep met "Allow: /", want de
# site moet vindbaar blijven. robots.txt houdt alleen bots tegen die zich
# eraan houden; de juridische kant (geen rechten op de kale feiten, wel op
# de teksten en de samenstelling van de verzameling) staat in de voettekst
# van elke pagina (i18n-sleutel footer_rights) en in de methodologiesectie
# "Hergebruik en voorwaarden".
AI_CRAWLERS = [
    "GPTBot", "ChatGPT-User", "OAI-SearchBot",
    "ClaudeBot", "Claude-User", "anthropic-ai",
    "CCBot", "Google-Extended", "PerplexityBot", "Perplexity-User",
    "Bytespider", "cohere-ai", "Meta-ExternalAgent", "Meta-ExternalFetcher",
    "Applebot-Extended", "Amazonbot", "Diffbot", "YouBot",
    "MistralAI-User", "Timpibot",
]


def robots_txt():
    lines = [
        "# WatKostDePolitiek.be — robots.txt",
        "# De teksten en de samenstelling van de gegevensverzameling op deze",
        "# site zijn beschermd (auteursrecht en databankenrecht). Wie de",
        "# gegevens wil hergebruiken, neemt contact op via het meldadres van",
        "# de site: melding@watkostdepolitiek.be.",
        "# AI-crawlers en AI-assistentbots zijn op deze site niet welkom",
        "# (Disallow: / hieronder). Gewone zoekmachines blijven welkom: er",
        "# is bewust geen algemene blokkade, de site moet vindbaar blijven.",
        "",
    ]
    for bot in AI_CRAWLERS:
        lines += [f"User-agent: {bot}", "Disallow: /", ""]
    lines += ["User-agent: *", "Allow: /", ""]
    return "\n".join(lines)


def shop_block_size(block_key):
    """Formaat van een profielblok: de dienstwagenblokken en de
    belofteskaarten zijn compact (€ 0,25); pakket, kabinet, nevenmandaten,
    stemgedrag en controverses zijn uitgebreid (€ 0,49)."""
    if block_key == "promises" or block_key.startswith("car-"):
        return "compact"
    return "extended"


def shop_pick_html(page_key, block_key, lang, price_cents=None, size=None):
    """Aanvinkbalkje "In mijn rapport" boven een inhoudelijk blok (of, met
    block_key 'full', voor het volledige profiel of de volledige pagina).
    Het blok is taal-onafhankelijk geïdentificeerd als <sleutel>:<blok>,
    zodat een selectie in het Nederlands ook in het Frans, Duits of Engels
    herkend wordt; shop.js synchroniseert de toestand met het mandje.
    Sinds ronde 4 (december 2026) geldt dit voor de hele site, niet alleen
    voor de politici-profielen: page_key is dan de paginasleutel (bv.
    'geld', 'burgemeester-antwerpen' of 'regering-federaal')."""
    if size is None:
        size = shop_block_size(block_key)
    if price_cents is None:
        price_cents = SHOP_PRICE_CENTS[size]
    size_label = (t(lang, "shop_full_profile") if block_key == "full"
                  else t(lang, "shop_size_" + size))
    return (f'<div class="shop-pick"><label><input type="checkbox" class="shop-check" '
            f'data-shop-id="{esc(page_key)}:{esc(block_key)}"> '
            f'{esc(t(lang, "shop_add"))} · {esc(size_label)} · '
            f'{fmt_money(price_cents / 100)}</label></div>')


def reroot_html(block_html, full, lang):
    """Herschrijf relatieve href/src-attributen in een gerenderd blok van
    relatief aan het profiel (politici/<slug>.html, in de taalstructuur)
    naar relatief aan de voorbeeldrapportpagina (voorbeeldrapport.html aan
    de taalwortel): eerst oplossen naar de sitewortel, dan opnieuw
    relatief maken. Zo kloppen zowel de paginalinks (bv. beloftes.html)
    als de assetpaden (bv. assets/cars/...) in alle vier de talen.
    Absolute URL's, ankers en mailto's blijven onaangeroerd."""
    base = posixpath.dirname(full)
    report_dir = posixpath.dirname(LANG_PREFIX[lang] + "voorbeeldrapport.html")

    def fix(m):
        attr, url = m.group(1), m.group(2)
        if url.startswith(("http://", "https://", "#", "mailto:", "data:")):
            return m.group(0)
        path, sep, frag = url.partition("#")
        if not path:
            return m.group(0)
        absolute = posixpath.normpath(posixpath.join(base, path))
        resolved = posixpath.relpath(absolute, report_dir or ".")
        return f'{attr}="{resolved}{sep}{frag}"'
    return re.sub(r'(href|src)="([^"]*)"', fix, block_html)


def profile_sections(person, lang):
    """De inhoudelijke blokken van een profiel als (block_key, titel, html)-
    lijst, in profielvolgorde. Dezelfde blokken voeden de profielpagina én
    de shopdata (assets/shop/<taal>/<slug>.json), zodat het
    voorbeeldrapport exact toont wat er op het profiel staat, bronnen en
    peildatums incluis. block_key is taal-onafhankelijk."""
    full = LANG_PREFIX[lang] + f"politici/{person['slug']}.html"
    secs = []
    pkg_gov = person["package"]["gov"]
    secs.append(("package",
                 f'{t(lang, "personal_package")} — {pick(GOV_BY_ID[pkg_gov]["name"], lang)}',
                 render_package(person, lang)))
    cumul = render_cumul_section(person, lang)
    if cumul:
        secs.append(("cumul", t(lang, "cumul_section"), cumul))
    votes_sec = render_votes_section(person, lang, full)
    if votes_sec:
        secs.append(("votes", t(lang, "votes_section"), votes_sec))
    for m in person["mandates"]:
        sec = render_car_section(person, m["gov"], lang, full)
        if sec:
            secs.append((f"car-{m['gov']}",
                         f'{t(lang, "car_section")} — {pick(GOV_BY_ID[m["gov"]]["name"], lang)}',
                         sec))
    for m in person["mandates"]:
        items = person.get("cabinets", {}).get(m["gov"], [])
        if not items:
            continue
        parts = [f'<section class="cabinet"><h2>{esc(t(lang, "cabinet"))} — {esc(pick(GOV_BY_ID[m["gov"]]["name"], lang))}</h2>']
        parts.append(f'<p class="note">{esc(t(lang, "kind_note"))}</p>')
        dctx = driver_context_html(person, m["gov"], lang)
        if dctx:
            parts.append(dctx)
        for item in items:
            parts.append(render_item(item, lang))
        parts.append("</section>")
        secs.append((f"cabinet-{m['gov']}",
                     f'{t(lang, "cabinet")} — {pick(GOV_BY_ID[m["gov"]]["name"], lang)}',
                     "\n".join(parts)))
    parts = []
    if is_mp(person):
        # Ontwerpregel parlementslaag (gebruiker, 29 dec 2026): parlementsleden
        # zijn geen uitvoerende macht en krijgen dus GEEN persoonlijke
        # beloftescore of -afrekening; die blijft voorbehouden aan ministers en
        # regeringen. Op het profiel staat alleen de verklarende nota, plus
        # eventuele beloftes op partijniveau als die laag in de data bestaat
        # (persoon["party_promises"], met ankers op de beloftespagina).
        parts.append(f'<section class="promises"><h2>{esc(t(lang, "promises_section"))}</h2>')
        parts.append(f'<p class="note">{esc(t(lang, "mp_promises_note"))}</p>')
        for pp in person.get("party_promises", []):
            href = rel_href(full, LANG_PREFIX[lang] + "beloftes.html") + f"#{pp['anchor']}"
            parts.append(f'<div class="promise-card"><a href="{href}"><strong>{esc(pick(pp["title"], lang))}</strong></a>'
                         f'<br><span class="chip chip-status">{esc(person["party"])}</span></div>')
        parts.append("</section>")
    else:
        prs = PROMISES_BY_SLUG.get(person["slug"], [])
        parts.append(f'<section class="promises"><h2>{esc(t(lang, "promises_section"))}</h2>')
        if prs:
            for pr in prs:
                href = rel_href(full, LANG_PREFIX[lang] + "beloftes.html") + f"#{pr['anchor']}"
                dl = f' · {esc(t(lang, "promise_deadline"))}: {esc(pr["deadline"])}' if pr["deadline"] else ""
                parts.append(f'<div class="promise-card"><a href="{href}"><strong>{esc(pr["title"])}</strong></a>'
                             f'<br><span class="chip chip-status">{status_emoji(pr["status"])} {esc(t(lang, "promise_status"))}: {esc(pr["status"])}</span>{dl}</div>')
        else:
            parts.append(f'<p class="note">{esc(t(lang, "no_promises"))}</p>')
        parts.append("</section>")
    secs.append(("promises", t(lang, "promises_section"), "\n".join(parts)))
    if person.get("controversies"):
        parts = [f'<section class="controversies"><h2>{esc(t(lang, "controversies_section"))}</h2>']
        parts.append(f'<p>{esc(t(lang, "controversies_intro"))}</p>')
        if lang != "nl":
            parts.append(f'<p class="translation-note"><em>{esc(t(lang, "translation_pending"))}</em></p>')
        for case in CONTROVERSIES:
            parts.append(f'<article class="case"><h3>{esc(case["code"])}. {esc(case["title"])}</h3>')
            parts.append(md_block(case["body_md"]))
            parts.append("</article>")
        parts.append("</section>")
        secs.append(("controversies", t(lang, "controversies_section"), "\n".join(parts)))
    return secs


def build_profile(person, lang, secs=None):
    full = LANG_PREFIX[lang] + f"politici/{person['slug']}.html"
    if secs is None:
        secs = profile_sections(person, lang)
    parts = ['<div class="profile-head">']
    parts.append(f'<div class="profile-photo">{portrait_html(person, lang, full, "profile")}</div>')
    parts.append('<div class="profile-title">')
    parts.append(f"<h1>{esc(person['name'])}</h1>")
    parts.append(f'<p class="party">{esc(person["party"])}</p>')
    if person.get("double_hat"):
        parts.append(f'<p class="double-hat"><span class="chip chip-dubbelpet">{esc(t(lang, "double_hat"))}</span> {esc(t(lang, "counted_once"))}</p>')
    parts.append('<ul class="mandates">')
    for m in person["mandates"]:
        gov = GOV_BY_ID[m["gov"]]
        href = rel_href(full, LANG_PREFIX[lang] + f"regeringen/{m['gov']}.html")
        note = f'<br><span class="note">{esc(pick(m["note"], lang))}</span>' if m.get("note") else ""
        # Mandaatregel met info-'i' (gebruiker, 29 december 2026): elk
        # mandaat wordt in de profielkop expliciet benoemd als
        # "Mandaat: <functie>", met daarnaast een uitklapbare uitleg van
        # wat dat mandaattype inhoudt en waarvoor het dient. De 'i' staat
        # als eerste element in het item, zoals bij de kerncijferkaarten:
        # het icoon lijnt rechtsboven uit en het paneel klapt in de stroom
        # open, zonder iets te overlappen.
        info = info_details(f"mandate_info_{mandate_type(m)}", lang, "right")
        parts.append(f'<li>{info}<strong>{esc(t(lang, "mandate_label"))}:</strong> '
                     f'{esc(pick(m["role"], lang))} · <a href="{href}">{esc(pick(gov["name"], lang))}</a>'
                     f'{camp_chip(m, lang)}{note}</li>')
    parts.append("</ul>")
    parts.append("</div></div>")
    # "Rapport op maat": eerst het vinkje voor het volledige profiel
    # (prijs = de som van de blokprijzen van deze persoon), daarna per blok
    # een eigen vinkje. shop.js houdt de toestand bij in het mandje;
    # 'volledig profiel' en losse blokken van dezelfde persoon sluiten
    # elkaar uit.
    full_price = sum(SHOP_PRICE_CENTS[shop_block_size(k)] for k, _, _ in secs)
    parts.append(shop_pick_html(person["slug"], "full", lang, full_price))
    for key, _title, block_html in secs:
        parts.append(shop_pick_html(person["slug"], key, lang))
        parts.append(block_html)
    return "\n".join(parts)


# Catalogus van de shop, tijdens de bouw gevuld door write_shop_entry
# (één dict voor alle pagina's en talen; main() schrijft hem aan het einde
# weg als assets/shop/catalog.json).
SHOP_CATALOG = {}


def write_shop_entry(page_key, name, lang, secs, source_full, with_full=True):
    """Gegevensbestand per pagina per taal voor het voorbeeldrapport
    (assets/shop/<taal>/<sleutel>.json: per blok de titel, het formaat, de
    prijs en de volledige gerenderde inhoud, met links herschreven naar de
    taalwortel), plus de taal-onafhankelijke catalogusregels voor het
    mandje (assets/shop/catalog.json, één keer opgebouwd over alle talen).
    secs is een lijst van (block_key, titel, html, formaat). Met
    with_full=False komt er geen 'volledig'-regel (pagina's met één blok,
    waar het blok zelf al de hele pagina is)."""
    blocks = {}
    for key, title, block_html, size in secs:
        blocks[key] = {"title": title, "size": size,
                       "price_cents": SHOP_PRICE_CENTS[size],
                       "html": reroot_html(block_html, source_full, lang)}
        entry = SHOP_CATALOG.setdefault(
            f"{page_key}:{key}",
            {"slug": page_key, "person": name, "size": size,
             "price_cents": SHOP_PRICE_CENTS[size], "pieces": 1, "titles": {}})
        entry["titles"][lang] = title
    if with_full and blocks:
        full_price = sum(b["price_cents"] for b in blocks.values())
        fentry = SHOP_CATALOG.setdefault(
            f"{page_key}:full",
            {"slug": page_key, "person": name, "size": "full",
             "price_cents": full_price, "pieces": len(blocks), "titles": {}})
        fentry["titles"][lang] = t(lang, "shop_full_profile")
        # Een volledige pagina telt voor de grens van 40 stukken als het
        # aantal blokken dat erin zit; shop.js krijgt deze telling mee
        # (zie shop_js_text), omdat de catalogus niet overal laadt.
        SHOP_FULL_PIECES[page_key] = len(blocks)
    out = DIST / "assets" / "shop" / lang
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{page_key}.json").write_text(
        json.dumps({"name": name, "blocks": blocks}, ensure_ascii=False),
        encoding="utf-8")


def write_shop_person(person, lang, secs, catalog=None):
    """Persoonsvariant van write_shop_entry voor de politici-profielen;
    het formaat per blok volgt shop_block_size."""
    secs4 = [(key, title, block_html, shop_block_size(key))
             for key, title, block_html in secs]
    write_shop_entry(person["slug"], person["name"], lang, secs4,
                     LANG_PREFIX[lang] + f"politici/{person['slug']}.html")


def shop_sections_html(page_key, name, lang, source_full, secs, with_full=True):
    """De aanvinkbalkjes plus de blokken zelf voor een gewone pagina, in
    dezelfde vorm als op de profielen: eerst eventueel het vinkje voor de
    volledige pagina, daarna per blok een vinkje en het blok. Registreert
    de blokken meteen in de shopdata (write_shop_entry). secs is een lijst
    van (block_key, titel, html, formaat)."""
    parts = []
    if with_full and secs:
        full_price = sum(SHOP_PRICE_CENTS[s] for _, _, _, s in secs)
        parts.append(shop_pick_html(page_key, "full", lang, full_price))
    for key, title, block_html, size in secs:
        parts.append(shop_pick_html(page_key, key, lang, size=size))
        parts.append(block_html)
    write_shop_entry(page_key, name, lang, secs, source_full, with_full)
    return "\n".join(parts)


def build_shop_page(lang):
    """De shoppagina (rapport.html): uitleg in drie stappen, de eerlijke
    zin dat alles gratis op de site staat, en het mandje zelf, dat shop.js
    vult uit de catalogus en de selectie in localStorage. Zonder script
    toont de pagina alleen de uitleg en de melding dat het mandje
    JavaScript nodig heeft; de betaalknop is zichtbaar maar uitgeschakeld
    zolang betalen niet actief is."""
    full = LANG_PREFIX[lang] + "rapport.html"
    report_href = rel_href(full, LANG_PREFIX[lang] + "voorbeeldrapport.html")
    parts = [f"<h1>{esc(t(lang, 'shop_title'))}</h1>"]
    parts.append(f'<p class="intro">{esc(t(lang, "shop_intro"))}</p>')
    parts.append('<ol class="shop-steps">')
    for k in ("shop_step1", "shop_step2", "shop_step3"):
        parts.append(f"<li>{esc(t(lang, k))}</li>")
    parts.append("</ol>")
    parts.append(f'<p class="note" data-shop-js-note>{esc(t(lang, "shop_js_required"))}</p>')
    parts.append('<div id="cart-items"></div>')
    parts.append('<div id="cart-totals"></div>')
    parts.append(f'<p class="note">{esc(t(lang, "shop_limit_explain"))}</p>')
    parts.append('<div class="shop-actions no-print">'
                 f'<button type="button" class="btn-secondary" id="cart-clear">{esc(t(lang, "shop_clear"))}</button>'
                 f'<a class="btn-primary" id="cart-make-report" href="{report_href}">{esc(t(lang, "shop_make_report"))}</a></div>')
    parts.append(f'<div class="shop-pay"><button type="button" class="btn-pay" disabled>'
                 f'{esc(t(lang, "shop_pay"))}</button>'
                 f'<p class="note">{esc(t(lang, "shop_pay_inactive"))}</p></div>')
    return "\n".join(parts)


def build_report_page(lang):
    """De voorbeeldrapportpagina (voorbeeldrapport.html): een schil die
    shop.js in de browser samenstelt uit de selectie — voorblad,
    inhoudsopgave, de gekozen blokken volledig met bronnen en peildatums,
    en achteraan de prijsopbouw. Printbaar via de printknop."""
    full = LANG_PREFIX[lang] + "voorbeeldrapport.html"
    back_href = rel_href(full, LANG_PREFIX[lang] + "rapport.html")
    parts = [f'<p class="back-link no-print"><a href="{back_href}">← {esc(t(lang, "report_back"))}</a></p>']
    parts.append(f'<p class="note" data-shop-js-note>{esc(t(lang, "shop_js_required"))}</p>')
    parts.append('<div id="report-root"></div>')
    parts.append(f'<div class="shop-actions no-print"><button type="button" class="btn-primary" '
                 f'id="report-print">{esc(t(lang, "report_print"))}</button></div>')
    return "\n".join(parts)


def member_card(p, gov_id, lang, full):
    """De bestaande ledenkaart (foto of monogram, naam, partij, functie,
    kampchip, pakket, profielknop), gebruikt op de regeringspagina's en op
    de partijpagina's van de assemblees."""
    href = rel_href(full, LANG_PREFIX[lang] + f"politici/{p['slug']}.html")
    mandate = next(m for m in p["mandates"] if m["gov"] == gov_id)
    hat = f' <span class="chip chip-dubbelpet">{esc(t(lang, "double_hat"))}</span>' if p.get("double_hat") else ""
    return (f'<article class="card"><div class="card-head">{portrait_html(p, lang, full, "card")}'
            f'<div class="card-head-text"><h3><a href="{href}">{esc(p["name"])}</a></h3>'
            f'<p class="party">{esc(p["party"])}{hat}</p></div></div>'
            f'<p class="role">{esc(pick(mandate["role"], lang))}{camp_chip(mandate, lang)}</p>'
            f'<p class="key-figure">{esc(member_key_figure(p, gov_id, lang))}</p>'
            f'<a class="more" href="{href}">{esc(t(lang, "view_profile"))}</a></article>')


def party_cards_html(gov, lang, full):
    """De partijblokken van een assemblee: per partij één knop/kaart met
    partijnaam, zetels, kamp en het partijtotaal, als link naar de eigen
    partijpagina van die partij in deze assemblee (bijsturing gebruiker,
    29 dec 2026: geen lange ledenlijst op de assembleepagina zelf)."""
    cards = ['<div class="cards">']
    for g in party_groups(gov["id"]):
        href = rel_href(full, LANG_PREFIX[lang] + party_path(gov["id"], g["party"]))
        chip = camp_chip({"camp": g["camp"]}, lang) if g["camp"] else ""
        info = party_info(g["party"])
        outline = (f' box-shadow:inset 0 0 0 1.5px {esc(info["strip_outline"])};'
                   if info.get("strip_outline") else "")
        visual = party_visual_html(g["party"], full)
        if PACKAGES[gov["id"]].get("no_party_total"):
            # Senaat en PDG: geen partijtotaal. In de Senaat worden alleen
            # de tien gecoöpteerden door de Senaat betaald (de vijftig
            # deelstaatsenatoren tellen bij hun eigen parlement); in de PDG
            # verschilt het bedrag per lid. Een partijtotaal zou hier een
            # verzonnen of misleidend cijfer zijn.
            total_html = ""
        else:
            ptot = party_total(gov["id"], len(g["members"]))
            total_html = (f'<p class="key-figure">{fmt_money_short(ptot, lang)} {esc(t(lang, "per_year"))}</p>'
                          f'{money_exact_html(ptot, lang)}'
                          f'<p class="note">{esc(t(lang, "party_total_note"))}</p>')
        cards.append(f'<a class="card party-card" style="--party:{esc(info["color"])}" href="{href}">'
                     f'<span class="party-strip" style="background:{esc(info["color"])};{outline}"></span>'
                     f'<div class="party-card-main"><div class="party-card-text"><h3>{esc(g["party"])}</h3>'
                     f'<p class="party-meta">{len(g["members"])} {esc(t(lang, "seats"))}{chip}</p>'
                     f'{total_html}</div>{visual}</div></a>')
    cards.append("</div>")
    return "\n".join(cards)


GOV_SHOP_TITLES = {
    "totalen": {"nl": "Totalen van de regering", "fr": "Totaux du gouvernement",
                "de": "Summen der Regierung", "en": "Government totals"},
    "partijen": {"nl": "Partijen, zetels en leden", "fr": "Partis, sièges et membres",
                 "de": "Parteien, Sitze und Mitglieder", "en": "Parties, seats and members"},
    "leden": {"nl": "De leden", "fr": "Les membres", "de": "Die Mitglieder",
              "en": "The members"},
    "inhoud": {"nl": "Inhoudelijke blokken", "fr": "Blocs de contenu",
               "de": "Inhaltliche Blöcke", "en": "Content blocks"},
}


def build_government(gov, lang):
    full = LANG_PREFIX[lang] + f"regeringen/{gov['id']}.html"
    parts = [f"<h1>{esc(pick(gov['full_name'], lang))}</h1>"]
    parts.append(f'<p class="intro">{esc(pick(gov["intro"], lang))}</p>')
    parts.append(f'<p class="stats">{gov["mandates"]} {esc(t(lang, "mandates"))} · {gov["persons"]} {esc(t(lang, "persons"))}</p>')
    # Shop (ronde 4, punt 15): de pagina wordt in afgebakende segmenten
    # opgebouwd (partijen/totalen/wagenpark/leden/inhoud), elk een stuk
    # in het rapport op maat; de visuele volgorde blijft ongewijzigd.
    secs = []
    if gov.get("type") == "assemblee":
        # Volgordewijziging gebruiker (29 dec 2026): de partijblokken staan
        # bovenaan de assembleepagina, direct onder titel en intro, omdat
        # dat is wat bezoekers zoeken; alle verklarende tekst hieronder
        # (scope-note, stemgedrag, totalen en de inhoudsblokken) schuift
        # integraal onder de partijen.
        seg = [party_cards_html(gov, lang, full)]
        # Ontwerpregel parlementslaag: op de overzichtspagina van een assemblee
        # staat expliciet dat er geen persoonlijke beloftescore is, zodat
        # bezoekers niet verwachten dat een (oppositie)lid een belofte had
        # kunnen uitvoeren.
        seg.append(f'<div class="scope-note"><p>{esc(t(lang, "assembly_promises_note"))}</p></div>')
        votes_ov = render_votes_overview(gov, lang)
        if votes_ov:
            seg.append(votes_ov)
        secs.append(("partijen", GOV_SHOP_TITLES["partijen"][lang],
                     "\n".join(seg), "extended"))
    totals_seg = []
    if gov.get("personal_total"):
        fed_info = info_details("info_federal", lang) if gov["id"] == "federaal" else ""
        totals_seg.append(f'<div class="gov-total"><h2>{esc(t(lang, "gov_personal"))}</h2>'
                     f'{fed_info}<p class="big-number">{fmt_money_short(gov["personal_total"], lang)}</p>'
                     f'{money_exact_html(gov["personal_total"], lang)}'
                     f'<p class="note">{esc(pick(gov["personal_total_note"], lang))}</p></div>')
    if gov.get("forfait_total_year"):
        totals_seg.append(f'<div class="gov-total"><h2>{esc(t(lang, "gov_personal"))}</h2>'
                     f'<p class="big-number">{fmt_money_short(gov["forfait_total_year"], lang)}</p>'
                     f'{money_exact_html(gov["forfait_total_year"], lang)}'
                     f'<p class="note">{esc(pick(gov["forfait_total_note"], lang))}</p></div>')
    if gov.get("cabinet_total"):
        totals_seg.append(f'<div class="gov-total"><h2>{esc(t(lang, "gov_cabinets"))}</h2>'
                     f'<p class="big-number">{fmt_money_short(gov["cabinet_total"], lang)}</p>'
                     f'{money_exact_html(gov["cabinet_total"], lang)}'
                     f'<p class="note">{esc(pick(gov["cabinet_total_note"], lang))}</p></div>')
    if gov["id"] == "dg":
        # Verhoudingsdiagram persoonlijke pakketten / kabinetten: alleen bij
        # de DG zijn beide zijden volledige, gestaafde totalen; bij de andere
        # regeringen is minstens één zijde een forfait, maximum of enveloppe
        # en zou een schijf een verhouding suggereren die er niet is (zie
        # README, "Schijfdiagrammen"). Het DG-kabinettentotaal (€ 3.463.361,42,
        # loonkosten 2025 van alle kabinetten samen, dubbel gestaafd via het
        # antwoord op vraag nr. 125 in het Parlement van de DG, 10 maart 2026)
        # staat als getal in de datasets, niet als veld in governments.json.
        totals_seg.append(f'<h2>{esc(t(lang, "pie_gov_title"))}</h2>')
        totals_seg.append(pie_chart([(t(lang, "gov_personal"), gov["personal_total"]),
                                (t(lang, "gov_cabinets"), 3463361.42)], lang))
    if gov.get("gold_block"):
        totals_seg.append(gold_block_html(gov["gold_block"], lang))
    if totals_seg:
        secs.append(("totalen", GOV_SHOP_TITLES["totalen"][lang],
                     "\n".join(totals_seg), "compact"))
    fleet = render_fleet(gov["id"], lang, full)
    if fleet:
        secs.append(("wagenpark", t(lang, "fleet_heading"), fleet, "compact"))
    if gov.get("type") != "assemblee":
        members = [p for p in PEOPLE if any(m["gov"] == gov["id"] for m in p["mandates"])]
        # volgorde zoals in de datasets: de volgorde waarin personen zijn ingelezen
        ordered = [p for p in PEOPLE if p in members]
        cards = ['<div class="cards">']
        for p in ordered:
            cards.append(member_card(p, gov["id"], lang, full))
        cards.append("</div>")
        secs.append(("leden", GOV_SHOP_TITLES["leden"][lang],
                     "\n".join(cards), "extended"))
    blocks = [render_item(item, lang) for item in gov.get("blocks", [])]
    if blocks:
        secs.append(("inhoud", GOV_SHOP_TITLES["inhoud"][lang],
                     "\n".join(blocks), "compact"))
    if secs:
        parts.append(shop_sections_html(
            f"regering-{gov['id']}", pick(gov["full_name"], lang), lang, full,
            secs, with_full=len(secs) >= 2))
    return "\n".join(parts)


def build_party_page(gov, group, lang):
    """Eigen pagina per partij per assemblee (bijsturing gebruiker,
    29 dec 2026): bovenaan de partijnaam, het zetelaantal, het kamp en het
    partijtotaal (zetels × het pakket per lid, met de vermenigvuldiging
    erbij), daaronder alle leden van die partij in deze assemblee als de
    bestaande ledenkaarten, alfabetisch op familienaam."""
    full = LANG_PREFIX[lang] + party_path(gov["id"], group["party"])
    asm_href = rel_href(full, LANG_PREFIX[lang] + f"regeringen/{gov['id']}.html")
    chip = camp_chip({"camp": group["camp"]}, lang) if group["camp"] else ""
    per_member = PACKAGES[gov["id"]]["total_year"]
    total = party_total(gov["id"], len(group["members"]))
    parts = [f'<p class="back-link"><a href="{asm_href}">← {esc(pick(gov["full_name"], lang))}</a></p>']
    info = party_info(group["party"])
    visual = party_visual_html(group["party"], full, cls="party-logo party-logo-lg")
    parts.append(f'<div class="party-head" style="--party:{esc(info["color"])}">'
                 f'<span class="party-strip" style="background:{esc(info["color"])};'
                 f'{"box-shadow:inset 0 0 0 1.5px " + esc(info["strip_outline"]) + ";" if info.get("strip_outline") else ""}"></span>'
                 f'<div class="party-head-main"><div class="party-head-text">')
    parts.append(f"<h1>{esc(group['party'])}</h1>")
    parts.append(f'<p class="stats">{len(group["members"])} {esc(t(lang, "seats"))} · '
                 f'{esc(pick(gov["full_name"], lang))}{chip}</p>')
    if not PACKAGES[gov["id"]].get("no_party_total"):
        parts.append(f'<p class="party-total-line"><strong>{fmt_money_short(total, lang)}</strong> {esc(t(lang, "per_year"))} '
                     f'<span class="note">({esc(t(lang, "party_total_note"))}: '
                     f'{len(group["members"])} × {fmt_money(per_member)})</span>'
                     f'{money_exact_html(total, lang)}</p>')
    parts.append(f'</div>{visual}</div>')
    credit = party_logo_credit_html(group["party"])
    if credit:
        parts.append(credit)
    parts.append("</div>")
    if not PACKAGES[gov["id"]].get("no_party_total"):
        # Gebruiksgemakronde 29 dec 2026 (punt 6): apart blok onder het
        # partijtotaal met het aantal werkende burgers dat dit partijtotaal
        # betaalt, als compact pictogramraster met het getal in tekst.
        parts.append(workers_block(total, lang, "workers_party", grid=True))
    if FUNDING and group["party"] in {p["party"] for p in FUNDING["parties"]}:
        # Link naar de laag Partijfinanciering voor de partijen met een
        # federale dotatie (boekjaar 2024).
        fhref = rel_href(full, LANG_PREFIX[lang] + "partijfinanciering.html")
        link_text = {"nl": "Deze partij ontving in 2024 ook een federale partijdotatie. Zie de pagina",
                     "fr": "Ce parti a aussi reçu une dotation fédérale en 2024. Voir la page",
                     "de": "Diese Partei erhielt 2024 auch eine föderale Parteidotation. Siehe die Seite",
                     "en": "This party also received a federal party grant in 2024. See the page"}[lang]
        parts.append(f'<p class="note">{esc(link_text)} '
                     f'<a href="{fhref}">{esc(t(lang, "nav_partyfunding"))}</a>.</p>')
    parts.append('<div class="cards">')
    for p in group["members"]:
        parts.append(member_card(p, gov["id"], lang, full))
    parts.append("</div>")
    # Shop (ronde 4, punt 15): de partijpagina is één afgebakend stuk
    # (partijtotaal plus ledenkaarten); de teruglink blijft erbuiten.
    back_link, body = parts[0], "\n".join(parts[1:])
    page_key = f"partij-{gov['id']}-{party_slug(group['party'])}"
    return "\n".join([back_link, shop_sections_html(
        page_key, f"{group['party']} — {pick(gov['full_name'], lang)}", lang, full,
        [("partijpagina", f"{group['party']} — {pick(gov['full_name'], lang)}",
          body, "compact")], with_full=False)])


def build_home(lang):
    full = LANG_PREFIX[lang] + "index.html"
    parts = [f"<h1>WatKostDePolitiek.be</h1>", f'<p class="tagline">{esc(t(lang, "tagline"))}</p>',
             f'<p class="intro">{esc(t(lang, "home_intro"))}</p>']
    hl_seg = [f'<section><h2>{esc(t(lang, "home_highlights"))}</h2><div class="cards">']
    hl = [
        (fmt_money_short(4268526, lang) + money_exact_html(4268526, lang), t(lang, "hl_federal"), "info_federal"),
        (fmt_money_short(113015361.42, lang) + money_exact_html(113015361.42, lang), t(lang, "hl_cabinets"), "info_cabinets"),
        ("€ 261,1 – 276,0 " + ("miljard" if lang == "nl" else "bn"), t(lang, "hl_revenue"), "info_revenue"),
        (fmt_money(41616), t(lang, "hl_worker"), "info_worker"),
    ]
    for big, small, info_key in hl:
        hl_seg.append(f'<article class="card highlight">{info_details(info_key, lang)}<p class="big-number">{big}</p><p>{esc(small)}</p></article>')
    hl_seg.append("</div></section>")
    parts.append(shop_sections_html(
        "startpagina", "WatKostDePolitiek.be", lang, full,
        [("kerncijfers", t(lang, "home_highlights"), "\n".join(hl_seg), "compact")],
        with_full=False))
    parts.append(f'<section><h2 class="flag-title">{esc(t(lang, "home_governments"))}</h2><div class="cards">')
    for gov in GOVS:
        href = rel_href(full, LANG_PREFIX[lang] + f"regeringen/{gov['id']}.html")
        parts.append(f'<a class="card gov-card" href="{href}">'
                     f'<div class="gov-map">{belgium_map_svg(gov["id"], lang)}</div>'
                     f'<h3>{esc(pick(gov["name"], lang))}</h3>'
                     f'<p>{gov["mandates"]} {esc(t(lang, "mandates"))} · {gov["persons"]} {esc(t(lang, "persons"))}</p></a>')
    parts.append("</div></section>")
    # Apart blok, buiten de kerncijfers en de regeringstotalen: de laag
    # "Na het mandaat" (pensioenen en uittredingsvergoedingen van gewezen
    # leden) telt niet mee in de cijfers hierboven.
    nm_href = rel_href(full, LANG_PREFIX[lang] + "na-het-mandaat.html")
    nm_home_text = {"nl": "Wat ontvangen politici nadat hun mandaat eindigt? De uittredingsvergoedingen en de pensioenen van gewezen leden — de federale pensioenkas betaalde in 2024 € 24,1 miljoen aan pensioenen uit — staan als eigen laag apart van de totalen hierboven.",
                    "fr": "Que reçoivent les politiciens après la fin de leur mandat? Les indemnités de départ et les pensions des anciens membres — la caisse de pension fédérale a payé 24,1 millions € de pensions en 2024 — forment une couche distincte, séparée des totaux ci-dessus.",
                    "de": "Was erhalten Politiker, nachdem ihr Mandat endet? Die Austrittsentschädigungen und die Pensionen ehemaliger Mitglieder — die föderale Pensionskasse zahlte 2024 24,1 Mio. € an Pensionen aus — stehen als eigene Schicht getrennt von den obigen Summen.",
                    "en": "What do politicians receive after their mandate ends? The severance allowances and the pensions of former members — the federal pension fund paid out €24.1 million in pensions in 2024 — form a separate layer, apart from the totals above."}[lang]
    parts.append(f'<section><h2>{esc(t(lang, "nav_after_mandate"))}</h2><p>{esc(nm_home_text)}</p>'
                 f'<p><a href="{nm_href}">{esc(t(lang, "nav_after_mandate"))} →</a></p></section>')
    if GELD:
        geld_href = rel_href(full, LANG_PREFIX[lang] + "geld.html")
        geld_home_text = {"nl": "Waar gaat het overheids geld in grote lijnen naartoe? De begroting in mensentaal, met de verdeling per € 100, en daaronder de blokken met bronnen: subsidies, infrastructuur, adviezen, onderwijs, ICT, veiligheid, overheidsbedrijven, sociale zekerheid en pensioenen.",
                          "fr": "Où va l'argent public dans les grandes lignes? Le budget en langage clair, avec la répartition par 100 €, et en dessous les blocs sourcés: subventions, infrastructures, conseils, enseignement, TIC, sécurité, entreprises publiques, sécurité sociale et pensions.",
                          "de": "Wohin fließt das Staatsgeld in groben Zügen? Der Haushalt in einfacher Sprache, mit der Verteilung pro 100 €, und darunter die belegten Blöcke: Subventionen, Infrastruktur, Beratung, Bildung, IKT, Sicherheit, Staatsbetriebe, soziale Sicherheit und Pensionen.",
                          "en": "Where does government money go, in broad terms? The budget in plain language, with the split per €100, and below it the sourced blocks: subsidies, infrastructure, consultancy, education, ICT, security, public companies, social security and pensions."}[lang]
        parts.append(f'<section><h2>{esc(t(lang, "nav_geld"))}</h2><p>{esc(geld_home_text)}</p>'
                     f'<p><a href="{geld_href}">{esc(t(lang, "nav_geld"))} →</a></p></section>')
    if MAYORS:
        mayors_href = rel_href(full, LANG_PREFIX[lang] + "burgemeesters.html")
        mayors_home_text = {"nl": "Per gemeente: wie is er burgemeester en wat is zijn wedde, berekend uit de officiële weddeschaal van het gewest en het inwonersaantal.",
                            "fr": "Par commune: qui est le bourgmestre et quel est son traitement, calculé à partir de l'échelle officielle de la région et du nombre d'habitants.",
                            "de": "Pro Gemeinde: wer Bürgermeister ist und wie hoch sein Gehalt ist, berechnet aus der offiziellen Gehaltsskala der Region und der Einwohnerzahl.",
                            "en": "Per municipality: who the mayor is and what their salary is, calculated from the region's official salary scale and the population."}[lang]
        parts.append(f'<section><h2>{esc(t(lang, "nav_mayors"))}</h2><p>{esc(mayors_home_text)}</p>'
                     f'<p><a href="{mayors_href}">{esc(t(lang, "nav_mayors"))} →</a></p></section>')
    return "\n".join(parts)


TOT_TITLES = {
    "regeringen": {"nl": "Regeringen: persoonlijke pakketten en kabinetten",
                   "fr": "Gouvernements : paquets personnels et cabinets",
                   "de": "Regierungen: persönliche Pakete und Kabinette",
                   "en": "Governments: personal packages and cabinets"},
    "assemblees": {"nl": "Senaat en deelparlementen", "fr": "Sénat et parlements des entités fédérées",
                   "de": "Senat und Gliedstaatsparlamente", "en": "Senate and federated-entity parliaments"},
    "europees": {"nl": "Europees Parlement", "fr": "Parlement européen",
                 "de": "Europäisches Parlament", "en": "European Parliament"},
    "pensioenen": {"nl": "Pensioenen van gewezen leden", "fr": "Pensions des anciens membres",
                   "de": "Pensionen ehemaliger Mitglieder", "en": "Pensions of former members"},
}


def build_totals(lang):
    tot = PAGES["totals"]
    full = LANG_PREFIX[lang] + "totaaloverzicht.html"
    head = [f"<h1>{esc(t(lang, 'totals_title'))}</h1>", f'<p class="intro">{esc(pick(tot["intro"], lang))}</p>']
    parts = []
    rows = []
    cab_extra = {"vlaanderen": (41617000, "begroot")}
    # Uitbreidingsronde 29 dec 2026: de nieuwe assemblees (Senaat en de
    # deelparlementen) staan in een apart blok onder de hoofdtabel, met een
    # eigen subtotaal. Het hoofdtotaal (combined_personal) blijft bewust
    # ongewijzigd; of het wordt uitgebreid, beslist de gebruiker. Het
    # Europees Parlement krijgt een eigen vermelding (EU-geld) en telt
    # nergens mee in een Belgisch totaal.
    new_asm_ids = ("senaat", "waalsparlement", "brusselsparlement",
                   "fwbparlement", "dgparlement", "europarlement")
    for gov in GOVS:
        if gov["id"] in new_asm_ids:
            continue
        personal = ""
        if gov.get("personal_total"):
            personal = (fmt_money_short(gov["personal_total"], lang)
                        + money_exact_html(gov["personal_total"], lang))
        elif gov.get("forfait_total_year"):
            personal = (fmt_money_short(gov["forfait_total_year"], lang) + " *"
                        + money_exact_html(gov["forfait_total_year"], lang))
        cab = ""
        if gov.get("cabinet_total"):
            cab = (fmt_money_short(gov["cabinet_total"], lang)
                   + money_exact_html(gov["cabinet_total"], lang))
        elif gov["id"] in cab_extra:
            cab = (fmt_money_short(cab_extra[gov["id"]][0], lang)
                   + money_exact_html(cab_extra[gov["id"]][0], lang))
        else:
            cab = "—"
        rows.append(f"<tr><td>{esc(pick(gov['name'], lang))}</td><td class='num'>{personal}</td><td class='num'>{cab}</td></tr>")
    parts.append("<table class='totals-table'><thead><tr><th></th>"
                 f"<th>{esc(t(lang, 'gov_personal'))}</th><th>{esc(t(lang, 'gov_cabinets'))}</th></tr></thead>"
                 f"<tbody>{''.join(rows)}"
                 f"<tr class='sum'><td>{esc(t(lang, 'gov_total_row'))}</td>"
                 f"<td class='num'>{fmt_money_short(tot['combined_personal'], lang)}{money_exact_html(tot['combined_personal'], lang)}</td>"
                 f"<td class='num'>{fmt_money_short(tot['combined_cabinets'], lang)}{money_exact_html(tot['combined_cabinets'], lang)}{info_details('info_cabinets', lang, variant='right')}</td></tr></tbody></table>")
    parts.append(f'<p class="note">* {esc(t(lang, "salary_not_public"))} — '
                 + {"nl": "voor Vlaanderen, Wallonië en de Franse Gemeenschap telt alleen het gestaafde forfaitaire deel mee; de wedden zijn niet publiek. Brussel is een theoretisch maximum. De federale kabinetten zijn niet optelbaar en ontbreken in de kabinettenkolom.",
                    "fr": "pour la Flandre, la Wallonie et la Fédération Wallonie-Bruxelles, seule la partie forfaitaire étayée compte; les traitements ne sont pas publics. Bruxelles est un maximum théorique. Les cabinets fédéraux ne sont pas additionnables et manquent dans la colonne des cabinets.",
                    "de": "für Flandern, Wallonien und die Französische Gemeinschaft zählt nur der belegte Pauschalteil; die Gehälter sind nicht öffentlich. Brüssel ist ein theoretisches Maximum. Die föderalen Kabinette sind nicht addierbar und fehlen in der Kabinettsspalte.",
                    "en": "for Flanders, Wallonia and the French Community only the sourced flat-rate part counts; the salaries are not public. Brussels is a theoretical maximum. The federal cabinets cannot be added up and are missing from the cabinets column."}[lang] + "</p>")
    parts.append(f'<p>{esc(pick(tot["pct_note"], lang))}</p>')
    parts.append(f'<div class="scope-note"><p><em>{esc(pick(tot["scope_note"], lang))}</em></p></div>')
    seg_reg = list(parts)
    parts = []
    # Apart blok: de nieuwe assemblees met een eigen subtotaal. Het
    # subtotaal is een berekening (som van de gestaafde of berekende
    # pakketten per assemblee); het Parlement van de Duitstalige
    # Gemeenschap heeft geen totaal per lid (het bedrag verschilt per lid)
    # en telt niet mee in het subtotaal.
    asm_heading = {"nl": "Senaat en deelparlementen (apart subtotaal)",
                   "fr": "Sénat et parlements des entités fédérées (sous-total séparé)",
                   "de": "Senat und Gliedstaatsparlamente (getrennte Zwischensumme)",
                   "en": "Senate and federated-entity parliaments (separate subtotal)"}[lang]
    asm_rows = []
    asm_subtotal = 0.0
    for gid in ("senaat", "waalsparlement", "brusselsparlement", "fwbparlement", "dgparlement"):
        g = GOV_BY_ID[gid]
        if g.get("personal_total"):
            asm_subtotal += g["personal_total"]
            cell = (fmt_money_short(g["personal_total"], lang)
                    + money_exact_html(g["personal_total"], lang))
        else:
            cell = "—"
        asm_rows.append(f"<tr><td>{esc(pick(g['name'], lang))}</td><td class='num'>{cell}</td></tr>")
    asm_note = {"nl": "Subtotaal van de assemblees waarvoor een totaal per lid gestaafd of berekend is: Senaat € 770.358,20 (alleen de tien gecoöpteerde senatoren; de vijftig deelstaatsenatoren tellen bij hun eigen parlementen), Waals Parlement € 11.555.379,00 (berekend pakket), Brussels Parlement € 13.517.954,57 (officieel kadastertotaal) en Parlement van de Franse Gemeenschap € 1.494.534,20 (alleen het aanvullende forfait van 14 procent, bovenop de Waalse en Brusselse pakketten). Het Parlement van de Duitstalige Gemeenschap heeft geen vast bedrag per lid en staat daarom als streepje. Dit subtotaal staat bewust apart van het hoofdtotaal hierboven.",
                "fr": "Sous-total des assemblées pour lesquelles un total par membre est étayé ou calculé : Sénat 770.358,20 € (uniquement les dix sénateurs cooptés ; les cinquante sénateurs des entités fédérées comptent auprès de leurs propres parlements), Parlement wallon 11.555.379,00 € (paquet calculé), Parlement bruxellois 13.517.954,57 € (total officiel du cadastre) et Parlement de la Fédération Wallonie-Bruxelles 1.494.534,20 € (uniquement le forfait complémentaire de 14 %, en plus des paquets wallon et bruxellois). Le Parlement de la Communauté germanophone n'a pas de montant fixe par membre et figure donc avec un tiret. Ce sous-total est volontairement séparé du total principal ci-dessus.",
                "de": "Zwischensumme der Versammlungen, für die eine Summe pro Mitglied belegt oder berechnet ist: Senat 770.358,20 € (nur die zehn kooptierten Senatoren; die fünfzig Gliedstaatensenatoren zählen bei ihren eigenen Parlamenten), Wallonisches Parlament 11.555.379,00 € (berechnetes Paket), Brüsseler Parlament 13.517.954,57 € (offizielle Katastersumme) und Parlament der Französischen Gemeinschaft 1.494.534,20 € (nur die zusätzliche Pauschale von 14 %, zusätzlich zu den wallonischen und Brüsseler Paketen). Das Parlament der Deutschsprachigen Gemeinschaft hat keinen festen Betrag pro Mitglied und steht daher mit einem Strich. Diese Zwischensumme steht bewusst getrennt von der obigen Hauptsumme.",
                "en": "Subtotal of the assemblies for which a total per member is sourced or calculated: Senate €770,358.20 (only the ten co-opted senators; the fifty federated-entity senators are counted under their own parliaments), Parliament of Wallonia €11,555,379.00 (calculated package), Brussels Parliament €13,517,954.57 (official register total) and Parliament of the French Community €1,494,534.20 (only the additional 14% allowance, on top of the Walloon and Brussels packages). The Parliament of the German-speaking Community has no fixed amount per member and therefore shows a dash. This subtotal is deliberately separate from the main total above."}[lang]
    parts.append(f'<section><h2>{esc(asm_heading)}</h2>'
                 f"<table class='totals-table'><thead><tr><th></th>"
                 f"<th>{esc(t(lang, 'gov_personal'))}</th></tr></thead>"
                 f"<tbody>{''.join(asm_rows)}"
                 f"<tr class='sum'><td>{esc(asm_heading)}</td>"
                 f"<td class='num'>{fmt_money_short(asm_subtotal, lang)}{money_exact_html(asm_subtotal, lang)}</td></tr></tbody></table>"
                 f'<p class="note">{esc(asm_note)}</p></section>')
    seg_asm = list(parts)
    parts = []
    # Eigen vermelding: het Europees Parlement is Europees geld.
    ep_full = LANG_PREFIX[lang] + "totaaloverzicht.html"
    ep_href = rel_href(ep_full, LANG_PREFIX[lang] + "regeringen/europarlement.html")
    ep_heading = {"nl": "Europees Parlement (Europees geld, niet in de Belgische totalen)",
                  "fr": "Parlement européen (argent européen, pas dans les totaux belges)",
                  "de": "Europäisches Parlament (europäisches Geld, nicht in den belgischen Summen)",
                  "en": "European Parliament (European money, not in the Belgian totals)"}[lang]
    ep_text = {"nl": "De 22 Belgische Europarlementsleden worden betaald uit de begroting van de Europese Unie: € 194.463,12 per lid per jaar aan vaste vergoedingen (berekening uit het eenvormige MEP-statuut, zonder dagvergoedingen en reiskosten). Dat bedrag is bewust nergens bij de Belgische totalen opgeteld. Zie de pagina ",
               "fr": "Les 22 députés européens belges sont payés par le budget de l'Union européenne : 194.463,12 € par membre et par an d'indemnités fixes (calcul à partir du statut unique des députés, sans indemnités journalières ni frais de voyage). Ce montant n'est volontairement ajouté à aucun total belge. Voir la page ",
               "de": "Die 22 belgischen Europaabgeordneten werden aus dem Haushalt der Europäischen Union bezahlt: 194.463,12 € pro Mitglied und Jahr an festen Vergütungen (Berechnung aus dem einheitlichen Abgeordnetenstatut, ohne Tagegelder und Reisekosten). Dieser Betrag ist bewusst zu keiner belgischen Summe addiert. Siehe die Seite ",
               "en": "The 22 Belgian MEPs are paid from the budget of the European Union: €194,463.12 per member per year in fixed allowances (calculation from the single MEP statute, excluding daily allowances and travel costs). That amount is deliberately not added to any Belgian total. See the page "}[lang]
    parts.append(f'<section><h2>{esc(ep_heading)}</h2><p>{esc(ep_text)}'
                 f'<a href="{ep_href}">{esc(pick(GOV_BY_ID["europarlement"]["name"], lang))}</a>.</p></section>')
    seg_ep = list(parts)
    parts = []
    cumul_ov = render_cumul_overview(lang)
    if cumul_ov:
        parts.append(cumul_ov)
    seg_cumul = list(parts)
    parts = []
    # Apart gelabeld blok: de pensioenen van gewezen leden horen NIET in
    # het hoofdtotaal hierboven (dat telt alleen de huidige mandatarissen);
    # ze staan als eigen laag op de pagina "Na het mandaat".
    nm_full = LANG_PREFIX[lang] + "totaaloverzicht.html"
    nm_href = rel_href(nm_full, LANG_PREFIX[lang] + "na-het-mandaat.html")
    nm_heading = {"nl": "Pensioenen van gewezen leden (niet in het totaal hierboven)",
                  "fr": "Pensions des anciens membres (pas dans le total ci-dessus)",
                  "de": "Pensionen ehemaliger Mitglieder (nicht in der obigen Summe)",
                  "en": "Pensions of former members (not in the total above)"}[lang]
    nm_text = {"nl": "De pensioenen van gewezen leden lopen via de eigen pensioenkassen van de assemblees en staan los van het totaal hierboven: de federale pensioenkas betaalde in 2024 € 24.120.984 aan pensioenen uit (jaarrekening). De volledige laag — uittredingsvergoedingen, de pensioenformule, de plafonds en de gedocumenteerde uitzonderingen — staat op de pagina ",
               "fr": "Les pensions des anciens membres passent par les caisses de pension propres aux assemblées et sont distinctes du total ci-dessus: la caisse de pension fédérale a payé 24.120.984 € de pensions en 2024 (comptes annuels). La couche complète — indemnités de départ, formule de pension, plafonds et exceptions documentées — se trouve sur la page ",
               "de": "Die Pensionen ehemaliger Mitglieder laufen über die eigenen Pensionskassen der Versammlungen und stehen getrennt von der obigen Summe: Die föderale Pensionskasse zahlte 2024 24.120.984 € an Pensionen aus (Jahresrechnung). Die vollständige Schicht — Austrittsentschädigungen, Pensionsformel, Obergrenzen und die dokumentierten Ausnahmen — steht auf der Seite ",
               "en": "The pensions of former members run through the assemblies' own pension funds and are separate from the total above: the federal pension fund paid out €24,120,984 in pensions in 2024 (annual accounts). The full layer — severance allowances, the pension formula, the ceilings and the documented exceptions — is on the page "}[lang]
    parts.append(f'<section><h2>{esc(nm_heading)}</h2><p>{esc(nm_text)}'
                 f'<a href="{nm_href}">{esc(t(lang, "nav_after_mandate"))}</a>.</p></section>')
    secs = [("regeringen", TOT_TITLES["regeringen"][lang], "\n".join(seg_reg), "extended"),
            ("assemblees", TOT_TITLES["assemblees"][lang], "\n".join(seg_asm), "compact"),
            ("europees", TOT_TITLES["europees"][lang], "\n".join(seg_ep), "compact")]
    if seg_cumul:
        secs.append(("nevenmandaten", t(lang, "cumul_section"), "\n".join(seg_cumul), "compact"))
    secs.append(("pensioenen", TOT_TITLES["pensioenen"][lang], "\n".join(parts), "compact"))
    head.append(shop_sections_html("totaaloverzicht", t(lang, "totals_title"),
                                   lang, full, secs, with_full=True))
    return "\n".join(head)


def build_partijfinanciering(lang):
    """Pagina Partijfinanciering (uitbreidingsronde 29 dec 2026): de
    federale dotaties per partij over boekjaar 2024 uit de financiële
    verslagen van de partijen zelf (Kamer, DOC 56 0961/001-003, 3 juli
    2025), per partij met het werkende-burgersblok, en de gewestelijke
    bedragen per niveau apart — nooit ongemerkt opgeteld bij het federale
    bedrag. De Kamer publiceert zelf geen tabel per partij."""
    fd = FUNDING
    full = LANG_PREFIX[lang] + "partijfinanciering.html"
    fed_title = {"nl": "Federale dotaties per partij (boekjaar 2024)",
                 "fr": "Dotations fédérales par parti (exercice 2024)",
                 "de": "Föderale Dotationen pro Partei (Geschäftsjahr 2024)",
                 "en": "Federal grants per party (financial year 2024)"}[lang]
    lbl_kamer = {"nl": "Kamer", "fr": "Chambre", "de": "Kammer", "en": "Chamber"}[lang]
    lbl_senaat = {"nl": "Senaat", "fr": "Sénat", "de": "Senat", "en": "Senate"}[lang]
    parts = [f"<h1>{esc(t(lang, 'nav_partyfunding'))}</h1>",
             f'<p class="intro">{esc(pick(fd["intro"], lang))}</p>']
    parts.append(f'<section><h2>{esc(fed_title)}</h2><div class="cards">')
    for p in fd["parties"]:
        info = party_info(p["party"])
        outline = (f' box-shadow:inset 0 0 0 1.5px {esc(info["strip_outline"])};'
                   if info.get("strip_outline") else "")
        visual = party_visual_html(p["party"], full)
        breakdown = (f'{esc(lbl_kamer)} {fmt_money_short(p["kamer"], lang)}{money_exact_inline(p["kamer"], lang)} · '
                     f'{esc(lbl_senaat)} {fmt_money_short(p["senaat"], lang)}{money_exact_inline(p["senaat"], lang)}')
        note_html = (f'<p class="note">{esc(pick(p["note"], lang))}</p>'
                     if p.get("note") else "")
        parts.append(
            f'<article class="card party-card" style="--party:{esc(info["color"])}">'
            f'<span class="party-strip" style="background:{esc(info["color"])};{outline}"></span>'
            f'<div class="party-card-main"><div class="party-card-text"><h3>{esc(p["party"])}</h3>'
            f'<p class="key-figure">{fmt_money_short(p["total"], lang)} {esc(t(lang, "per_year"))}</p>'
            f'{money_exact_html(p["total"], lang)}'
            f'<p class="note">{breakdown}</p>{note_html}'
            f'<p class="note">{esc(p["source"])}</p></div>{visual}</div>'
            f'{workers_block(p["total"], lang, "workers_funding", grid=True)}</article>')
    parts.append("</div>")
    parts.append(f'<p class="note">{esc(pick(fd["federal_note"], lang))}</p>')
    parts.append(f'<p>{esc(pick(fd["formula"], lang))}</p></section>')
    seg_fed = list(parts[2:])
    parts = parts[:2]
    reg_title = {"nl": "Gewestelijke financiering (apart per niveau, niet optellen)",
                 "fr": "Financement régional (séparé par niveau, ne pas additionner)",
                 "de": "Regionale Finanzierung (getrennt pro Ebene, nicht addieren)",
                 "en": "Regional funding (separate per level, do not add up)"}[lang]
    parts.append(f'<section><h2>{esc(reg_title)}</h2>'
                 f'<p>{esc(pick(fd["regional_intro"], lang))}</p>')
    for key in ("vlaams", "gewesten", "fwb_fracties"):
        blk = fd["regional"][key]
        parts.append(f'<h3>{esc(pick(blk["title"], lang))}</h3>')
        trs = "".join(
            f"<tr><td>{esc(r['party'])}</td><td class='num'>{fmt_money_short(r['amount'], lang)}{money_exact_html(r['amount'], lang)}</td></tr>"
            for r in blk["rows"])
        parts.append(f"<table class='package-table'>{trs}</table>")
        parts.append(f'<p class="note">{esc(pick(blk["note"], lang))}</p>')
    parts.append("</section>")
    gaps_title = {"nl": "Wat wij nog niet weten", "fr": "Ce que nous ne savons pas encore",
                  "de": "Was wir noch nicht wissen", "en": "What we do not know yet"}[lang]
    parts.append(f'<section><h2>{esc(gaps_title)}</h2>'
                 f'<p>{esc(pick(fd["gaps"], lang))}</p></section>')
    seg_reg = list(parts[2:])
    parts = parts[:2]
    parts.append(shop_sections_html(
        "partijfinanciering", t(lang, "nav_partyfunding"), lang, full,
        [("federaal", fed_title, "\n".join(seg_fed), "extended"),
         ("gewestelijk", reg_title, "\n".join(seg_reg), "compact")],
        with_full=True))
    parts.append(sources_html(fd.get("sources")))
    return "\n".join(parts)


# ------------------------------------------- "Wat doen ze met ons geld"
# Ronde 30 december 2026 (punten 9 t/m 9e): één pagina die de grote
# uitgavenstromen van de overheid in gewone taal bij elkaar zet —
# subsidies, infrastructuur, adviezen, onderwijs, ICT, veiligheid,
# overheidsbedrijven, sociale zekerheid en de pensioenen van alle
# burgers. Alle cijfers komen uit data/geld.json, elk met bron en
# peildatum; wat niet te staven is, staat als gat in het blok zelf.
# Bovenaan staat de "begroting in mensentaal": de verdeling per € 100
# overheidsuitgaven, berekend uit de niet-overlappende gestaafde
# totalen in budget100 (de dwarsdoorsnede-blokken subsidies, adviezen
# en ICT zitten bewust niet in die verdeling, zie de basisnoot).
GELD_LABELS = {
    "decided_under": {"nl": "Beslist onder minister", "fr": "Décidé sous le ministre",
                      "de": "Beschlossen unter Minister", "en": "Decided under Minister"},
    "col_project": {"nl": "Project", "fr": "Projet", "de": "Projekt", "en": "Project"},
    "col_original": {"nl": "Oorspronkelijke raming", "fr": "Estimation initiale",
                     "de": "Ursprüngliche Schätzung", "en": "Original estimate"},
    "col_current": {"nl": "Laatste gestaafde kost", "fr": "Dernier coût établi",
                    "de": "Letzte belegte Kosten", "en": "Latest established cost"},
    "col_diff": {"nl": "Verschil", "fr": "Différence", "de": "Differenz", "en": "Difference"},
    "col_firm": {"nl": "Firma", "fr": "Entreprise", "de": "Firma", "en": "Firm"},
    "col_amount": {"nl": "Bedrag", "fr": "Montant", "de": "Betrag", "en": "Amount"},
    "col_authority": {"nl": "Gunnende overheid", "fr": "Pouvoir adjudicateur",
                      "de": "Auftraggebende Behörde", "en": "Awarding authority"},
    "col_minister": {"nl": "Minister", "fr": "Ministre", "de": "Minister", "en": "Minister"},
    "gaps_heading": {"nl": "Wat wij nog niet weten", "fr": "Ce que nous ne savons pas encore",
                     "de": "Was wir noch nicht wissen", "en": "What we do not know yet"},
    "per100_lead": {"nl": "Van elke € 100 die de overheid uitgeeft:",
                    "fr": "Sur chaque tranche de 100 € que les pouvoirs publics dépensent :",
                    "de": "Von je 100 €, die der Staat ausgibt:",
                    "en": "Of every €100 the government spends:"},
    "per100_to": {"nl": "naar", "fr": "pour", "de": "für", "en": "goes to"},
    "total_label": {"nl": "Totaal van de verdeling", "fr": "Total de la répartition",
                    "de": "Summe der Verteilung", "en": "Total of the distribution"},
}
_BUDGET100_COLORS = ["#7a1f1f", "#b8860b", "#1e3a5f", "#14532d", "#3b2d6b",
                     "#7c2d12", "#2e6f6a", "#5a5a5a", "#8a6d1f", "#444444"]


def _geld_sources(items, lang):
    """Unieke bronnen uit een lijst geld-items/rows, elk eenmaal, met
    hun peildatum erboven zoals elders op de site."""
    seen, out = [], []
    for it in items:
        for key in ("source", "source2"):
            src = it.get(key)
            if not src or src["label"] in seen:
                continue
            seen.append(src["label"])
            if it.get("as_of"):
                out.append(f'<p class="note">{esc(t(lang, "as_of"))}: {esc(it["as_of"])}</p>')
            out.append(sources_html([src]))
    return "".join(out)


def build_budget100(lang):
    """De begroting in mensentaal: verdeling per € 100, berekend uit de
    gestaafde, niet-overlappende totalen van data/geld.json (budget100).
    De berekening gebeurt hier; de basisnoot in de data zegt welk totaal
    is gebruikt en wat bewust buiten de verdeling blijft."""
    b = GELD.get("budget100")
    if not b:
        return ""
    total = b["total_amount"]
    parts = [f'<section><h2>{esc(pick(b["title"], lang))}</h2>',
             f'<p>{esc(pick(b["intro"], lang))}</p>']
    segs, lis = [], []
    for i, it in enumerate(b["items"]):
        share = it["amount"] / total * 100
        color = _BUDGET100_COLORS[i % len(_BUDGET100_COLORS)]
        label = pick(it["label"], lang)
        segs.append(f'<span style="flex:{share:.4f} 1 0;background:{color}"></span>')
        lis.append(f'<li><span class="budget100-dot" style="background:{color}"></span>'
                   f'<span><strong>{fmt_money(share)}</strong> '
                   f'{esc(GELD_LABELS["per100_to"][lang])} {esc(label)}</span></li>')
    parts.append(f'<p><strong>{esc(GELD_LABELS["per100_lead"][lang])}</strong></p>')
    parts.append(f'<div class="budget100-bar" aria-hidden="true">{"".join(segs)}</div>')
    parts.append(f'<ul class="budget100-list">{"".join(lis)}</ul>')
    parts.append(f'<p class="note"><span class="chip chip-berekening">'
                 f'{esc(EXTRA["calculation"][lang])}</span> '
                 f'{esc(GELD_LABELS["total_label"][lang])}: {fmt_money_short(total, lang)}{money_exact_inline(total, lang)} '
                 f'({esc(b["total_as_of"])}). {esc(pick(b["basis_note"], lang))}</p>')
    parts.append(_geld_sources(b["items"], lang))
    if b.get("total_source"):
        parts.append(sources_html([b["total_source"]]))
    parts.append("</section>")
    return "\n".join(parts)


def build_geld(lang):
    full = LANG_PREFIX[lang] + "geld.html"
    parts = [f"<h1>{esc(t(lang, 'nav_geld'))}</h1>",
             f'<p class="intro">{esc(pick(GELD["intro"], lang))}</p>']
    # Inhoudsopgave als pilvormige ballonnetjes (ronde 4, punt 16) in
    # plaats van losse tekstlinks.
    toc = "".join(f'<a class="toc-chip" href="#{esc(b["id"])}">{esc(pick(b["title"], lang))}</a>'
                  for b in GELD["blocks"])
    parts.append(f'<nav class="toc-chips">{toc}</nav>')
    # Shop (ronde 4, punt 15): elk blok van de geldpagina is een stuk in
    # het rapport op maat; de begroting in mensentaal is het eerste blok.
    secs = [("begroting", pick(GELD["budget100"]["title"], lang),
             build_budget100(lang), "compact")]
    for b in GELD["blocks"]:
        block_parts = []
        parts = block_parts
        parts.append(f'<section id="{esc(b["id"])}"><h2>{esc(pick(b["title"], lang))}</h2>')
        parts.append(f'<p>{esc(pick(b["intro"], lang))}</p>')
        items = b.get("items") or []
        if items:
            parts.append('<div class="cards">')
            for it in items:
                note = (f'<p class="note">{esc(pick(it["note"], lang))}</p>'
                        if it.get("note") else "")
                asof = (f'<p class="note">{esc(t(lang, "as_of"))}: {esc(it["as_of"])}</p>'
                        if it.get("as_of") else "")
                parts.append(
                    f'<article class="card"><h3>{esc(pick(it["label"], lang))}</h3>'
                    f'<p class="key-figure">{fmt_money_short(it["amount"], lang)}</p>'
                    f'{money_exact_html(it["amount"], lang)}{note}{asof}'
                    f'{sources_html([it["source"]]) if it.get("source") else ""}'
                    f'{workers_block(it["amount"], lang, "workers_royal") if it.get("workers") else ""}'
                    f'</article>')
            parts.append("</div>")
        rows = b.get("rows") or []
        if rows and b.get("kind") == "projects":
            trs = []
            for r in rows:
                diff = r["current"] - r["original"]
                sign = "+" if diff > 0 else ("−" if diff < 0 else "")
                minister = esc(r.get("minister") or "—")
                slug = r.get("minister_slug")
                if slug and slug in PEOPLE_BY_SLUG:
                    href = rel_href(full, LANG_PREFIX[lang] + f"politici/{slug}.html")
                    minister = f'<a href="{href}">{minister}</a>'
                trs.append(
                    f"<tr><td>{esc(pick(r['name'], lang))}</td>"
                    f"<td class='num'>{fmt_money_short(r['original'], lang)}{money_exact_html(r['original'], lang)}</td>"
                    f"<td class='num'>{fmt_money_short(r['current'], lang)}{money_exact_html(r['current'], lang)}</td>"
                    f"<td class='num'>{sign} {fmt_money_short(abs(diff), lang)}{money_exact_html(abs(diff), lang)}</td>"
                    f"<td>{esc(GELD_LABELS['decided_under'][lang])} {minister}</td></tr>")
            parts.append(
                f"<table><thead><tr><th>{esc(GELD_LABELS['col_project'][lang])}</th>"
                f"<th>{esc(GELD_LABELS['col_original'][lang])}</th>"
                f"<th>{esc(GELD_LABELS['col_current'][lang])}</th>"
                f"<th>{esc(GELD_LABELS['col_diff'][lang])}</th>"
                f"<th>{esc(GELD_LABELS['col_minister'][lang])}</th></tr></thead>"
                f"<tbody>{''.join(trs)}</tbody></table>")
            for r in rows:
                notes = " · ".join(esc(pick(r[k], lang)) for k in
                                    ("original_note", "current_note") if r.get(k))
                if notes:
                    parts.append(f'<p class="note"><strong>{esc(pick(r["name"], lang))}</strong>: '
                                 f'{notes}</p>')
            parts.append(_geld_sources(rows, lang))
        if rows and b.get("kind") == "contracts":
            trs = []
            for r in rows:
                trs.append(
                    f"<tr><td>{esc(r['firm'])}</td>"
                    f"<td class='num'>{fmt_money_short(r['amount'], lang)}{money_exact_html(r['amount'], lang)}"
                    f"<br><span class='note'>{esc(r.get('as_of', ''))}</span></td>"
                    f"<td>{esc(pick(r['authority'], lang))}</td>"
                    f"<td>{esc(r.get('minister') or '—')}</td></tr>")
            parts.append(
                f"<table><thead><tr><th>{esc(GELD_LABELS['col_firm'][lang])}</th>"
                f"<th>{esc(GELD_LABELS['col_amount'][lang])}</th>"
                f"<th>{esc(GELD_LABELS['col_authority'][lang])}</th>"
                f"<th>{esc(GELD_LABELS['col_minister'][lang])}</th></tr></thead>"
                f"<tbody>{''.join(trs)}</tbody></table>")
            parts.append(_geld_sources(rows, lang))
        if b.get("gaps"):
            parts.append(f'<h3>{esc(GELD_LABELS["gaps_heading"][lang])}</h3>'
                         f'<p>{esc(pick(b["gaps"], lang))}</p>')
        parts.append("</section>")
        size = "extended" if b["id"] in ("infrastructuur", "onderwijs") else "compact"
        secs.append((b["id"], pick(b["title"], lang), "\n".join(block_parts), size))
    page = [f"<h1>{esc(t(lang, 'nav_geld'))}</h1>",
            f'<p class="intro">{esc(pick(GELD["intro"], lang))}</p>',
            f'<nav class="toc-chips">{toc}</nav>']
    page.append(shop_sections_html("geld", t(lang, "nav_geld"), lang, full,
                                   secs, with_full=True))
    return "\n".join(page)


# --------------------------------------------------------- burgemeesters
# Ronde 30 december 2026 (punt 10): per gemeente de burgemeester met
# zijn wedde als berekening uit de officiële weddeschaal van het gewest
# en het inwonersaantal (Statbel). Namen en partijen komen uit de
# officiële mandatarissenregisters; de dekking per gewest staat in de
# data en wordt op de pagina's getoond. Geen beloftescore: dit is een
# kostenlaag, zoals bij de assemblees.
MAYOR_LABELS = {
    "municipality": {"nl": "Gemeente", "fr": "Commune", "de": "Gemeinde", "en": "Municipality"},
    "mayor": {"nl": "Burgemeester", "fr": "Bourgmestre", "de": "Bürgermeister", "en": "Mayor"},
    "party": {"nl": "Partij", "fr": "Parti", "de": "Partei", "en": "Party"},
    "population": {"nl": "Inwoners", "fr": "Habitants", "de": "Einwohner", "en": "Residents"},
    "wage": {"nl": "Jaarwedde", "fr": "Traitement annuel", "de": "Jahresgehalt", "en": "Annual salary"},
    "scale_title": {"nl": "De weddeschaal", "fr": "L'échelle de traitement",
                    "de": "Die Gehaltsskala", "en": "The salary scale"},
    "coverage": {"nl": "{inc} van {tot} gemeenten opgenomen",
                 "fr": "{inc} communes reprises sur {tot}",
                 "de": "{inc} von {tot} Gemeinden erfasst",
                 "en": "{inc} of {tot} municipalities included"},
    "municipalities": {"nl": "{n} gemeenten", "fr": "{n} communes",
                       "de": "{n} Gemeinden", "en": "{n} municipalities"},
}


def slugify(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def mayor_slug(muni):
    return slugify(f"{muni['mayor']}-{muni['name']}")


def mayor_monogram(name, size="card"):
    cls = "portrait monogram" if size == "profile" else "avatar monogram"
    return f'<span class="{cls}" aria-hidden="true">{esc(initials(name))}</span>'


def build_mayors_overview(lang):
    parts = [f"<h1>{esc(t(lang, 'nav_mayors'))}</h1>",
             f'<p class="intro">{esc(pick(MAYORS["intro"], lang))}</p>',
             f'<p class="note"><span class="chip chip-berekening">'
             f'{esc(EXTRA["calculation"][lang])}</span> '
             f'{esc(pick(MAYORS["method_note"], lang))}</p>']
    full = LANG_PREFIX[lang] + "burgemeesters.html"
    parts.append(mayor_search_html(lang, full))
    cards = ['<div class="cards">']
    for region in MAYORS["regions"]:
        cov = region["coverage"]
        href = rel_href(full, LANG_PREFIX[lang] + f"burgemeesters/{region['id']}.html")
        cards.append(
            f'<a class="card gov-card" href="{href}"><h3>{esc(pick(region["name"], lang))}</h3>'
            f'<p>{esc(MAYOR_LABELS["municipalities"][lang].format(n=fmt_num(cov["included"])))}'
            f' · {esc(MAYOR_LABELS["coverage"][lang].format(inc=fmt_num(cov["included"]), tot=fmt_num(cov["total"])))}</p></a>')
    cards.append("</div>")
    parts.append(shop_sections_html(
        "burgemeesters", t(lang, "nav_mayors"), lang, full,
        [("overzicht", t(lang, "nav_mayors"), "\n".join(cards), "compact")],
        with_full=False))
    return "\n".join(parts)


def build_mayors_region(region, lang):
    full = LANG_PREFIX[lang] + f"burgemeesters/{region['id']}.html"
    head = [f'<p><a href="{rel_href(full, LANG_PREFIX[lang] + "burgemeesters.html")}">'
            f'← {esc(t(lang, "nav_mayors"))}</a></p>',
            f"<h1>{esc(pick(region['name'], lang))}</h1>"]
    cov = region["coverage"]
    head.append(f'<p>{esc(MAYOR_LABELS["coverage"][lang].format(inc=fmt_num(cov["included"]), tot=fmt_num(cov["total"])))}</p>')
    head.append(mayor_search_html(lang, full))
    shop_body = []
    parts = shop_body
    scale = region["scale"]
    parts.append(f'<section><h2>{esc(MAYOR_LABELS["scale_title"][lang])}</h2>'
                 f'<p>{esc(pick(scale["formula"], lang))}</p>')
    if scale.get("brackets"):
        trs = "".join(f"<tr><td>{esc(br['label'])}</td><td>{esc(br['detail'])}</td></tr>"
                      for br in scale["brackets"])
        parts.append(f"<table><tbody>{trs}</tbody></table>")
    if scale.get("as_of"):
        parts.append(f'<p class="note">{esc(t(lang, "as_of"))}: {esc(scale["as_of"])}</p>')
    if scale.get("source"):
        parts.append(sources_html([scale["source"]]))
    parts.append("</section>")
    trs = []
    for muni in region["municipalities"]:
        href = rel_href(full, LANG_PREFIX[lang] +
                        f"burgemeesters/{region['id']}/{mayor_slug(muni)}.html")
        trs.append(
            f"<tr><td>{esc(muni['name'])}</td>"
            f"<td><a href=\"{href}\">{esc(muni['mayor'])}</a></td>"
            f"<td>{esc(muni.get('party') or '—')}</td>"
            f"<td class='num'>{fmt_num(muni['population'])}</td>"
            f"<td class='num'>{fmt_money(muni['wage_year'])}</td></tr>")
    parts.append(
        f"<table><thead><tr><th>{esc(MAYOR_LABELS['municipality'][lang])}</th>"
        f"<th>{esc(MAYOR_LABELS['mayor'][lang])}</th>"
        f"<th>{esc(MAYOR_LABELS['party'][lang])}</th>"
        f"<th>{esc(MAYOR_LABELS['population'][lang])}</th>"
        f"<th>{esc(MAYOR_LABELS['wage'][lang])}</th></tr></thead>"
        f"<tbody>{''.join(trs)}</tbody></table>")
    if region.get("register_source"):
        parts.append(sources_html([region["register_source"]]))
    head.append(shop_sections_html(
        f"burgemeesters-{region['id']}", pick(region["name"], lang), lang, full,
        [("weddes", MAYOR_LABELS["scale_title"][lang], "\n".join(shop_body),
          "compact")], with_full=False))
    return "\n".join(head)


def build_mayor_profile(region, muni, lang):
    full = LANG_PREFIX[lang] + f"burgemeesters/{region['id']}/{mayor_slug(muni)}.html"
    region_href = rel_href(full, LANG_PREFIX[lang] + f"burgemeesters/{region['id']}.html")
    parts = [f'<p><a href="{region_href}">← {esc(pick(region["name"], lang))}</a></p>',
             f'<div class="profile-head">{mayor_monogram(muni["mayor"], "profile")}'
             f'<div><h1>{esc(muni["mayor"])}</h1>'
             f'<p>{esc(MAYOR_LABELS["mayor"][lang])} · {esc(muni["name"])}'
             f' · {esc(muni.get("party") or "—")}</p></div></div>']
    body = [
        f'<section><p class="big-number">{fmt_money(muni["wage_year"])} '
        f'{esc(t(lang, "per_year"))}</p>'
        f'<p class="note"><span class="chip chip-berekening">'
        f'{esc(EXTRA["calculation"][lang])}</span> '
        f'{esc(pick(region["scale"]["formula"], lang))}</p>'
        f'<p>{esc(MAYOR_LABELS["population"][lang])}: {fmt_num(muni["population"])} '
        f'({esc(muni.get("population_as_of", ""))})</p>'
        f'{workers_block(muni["wage_year"], lang, "workers_mayor")}</section>',
        f'<p class="note">{esc(pick(MAYORS["method_note"], lang))}</p>']
    if region["scale"].get("source"):
        body.append(sources_html([region["scale"]["source"]]))
    if region.get("register_source"):
        body.append(sources_html([region["register_source"]]))
    parts.append(shop_sections_html(
        f"burgemeester-{region['id']}-{mayor_slug(muni)}",
        f"{muni['mayor']} — {muni['name']}", lang, full,
        [("profiel", f"{MAYOR_LABELS['mayor'][lang]} · {muni['name']}",
          "\n".join(body), "compact")], with_full=False))
    return "\n".join(parts)


def build_citizen_groups(lang):
    """Blok 'Wie draagt het land' op de burgerkant (gebruiksgemakronde
    29 dec 2026, punt 7): de omvang van vier bevolkingsgroepen —
    werkenden, kinderen en schoolgaanden, gepensioneerden, werklozen —
    voor België en per gewest, elk cijfer met bron en peildatum uit
    data/bevolkingsgroepen.json. Bovenaan één koppercentage per gebied:
    het aandeel werkenden in de totale bevolking, een berekening uit de
    gestaafde cijfers in dit blok. Bestaat een uitsplitsing per gewest
    voor een groep niet, dan toont de tabel een streepje en zegt de noot
    onder de tabel dat expliciet; er wordt niets geschat of verdeeld."""
    bc = PAGES["burgerkant"]["groups"]
    terrs = ("be", "vl", "wa", "br")
    parts = [f'<section><h2>{esc(pick(bc["heading"], lang))}</h2>',
             f'<p>{esc(pick(bc["intro"], lang))}</p>']
    emp = next(gr for gr in BEVOLKING["groups"] if gr["key"] == "werkenden")
    cards = []
    for terr in terrs:
        pop = BEVOLKING["population"][terr]["value"]
        pct = emp["values"][terr]["value"] / pop * 100
        # Punt 11 (ronde 30 dec 2026): bij het percentage ook de absolute
        # aantallen — "van X inwoners werken er Y" — per land en gewest.
        counts = pick(bc["pct_counts"], lang).format(
            pop=fmt_num(pop), emp=fmt_num(emp["values"][terr]["value"]))
        cards.append(f'<div class="groups-pct"><p class="big-number">{fmt_num(pct, 1)}%</p>'
                     f'<p><strong>{esc(pick(bc["territories"][terr], lang))}</strong><br>'
                     f'{esc(pick(bc["pct_sub"], lang))}</p>'
                     f'<p class="note">{esc(counts)}</p></div>')
    parts.append(f'<div class="groups-pcts">{"".join(cards)}</div>')
    parts.append(f'<p class="note"><span class="chip chip-berekening">'
                 f'{esc(EXTRA["calculation"][lang])}</span> '
                 f'{esc(pick(bc["pct_note"], lang))}</p>')
    pop0 = BEVOLKING["population"]["be"]
    parts.append(f'<p class="note">{esc(t(lang, "as_of"))}: {esc(pop0["as_of"])}</p>')
    parts.append(sources_html([pop0["source"]]))
    hdr = bc["table_headers"]
    th = "".join(f"<th>{esc(pick(hdr[k], lang))}</th>" for k in ("group",) + terrs)
    rows = []
    for gr in BEVOLKING["groups"]:
        cells = [f"<td>{esc(pick(gr['label'], lang))}</td>"]
        for terr in terrs:
            v = gr["values"].get(terr)
            if not v:
                cells.append("<td class='num'>—</td>")
            else:
                num = ("± " if v.get("approx") else "") + fmt_num(v["value"])
                # Punt 12 (ronde 30 dec 2026): bij de werklozen staat de
                # officiële ILO-werkloosheidsgraad achter het aantal.
                if v.get("rate") is not None:
                    num += f' ({fmt_num(v["rate"], 1)}%)'
                cells.append(f"<td class='num'>{num}</td>")
        rows.append("<tr>" + "".join(cells) + "</tr>")
    parts.append(f"<table><thead><tr>{th}</tr></thead><tbody>{''.join(rows)}</tbody></table>")
    if bc.get("rate_note") and any(v.get("rate") is not None
                                   for gr in BEVOLKING["groups"]
                                   for v in gr["values"].values()):
        parts.append(f'<p class="note">{esc(pick(bc["rate_note"], lang))}</p>')
    missing = [gr for gr in BEVOLKING["groups"]
               if any(t not in gr["values"] for t in terrs)]
    for gr in missing:
        parts.append(f'<p class="note">{esc(pick(gr["label"], lang))}: '
                     f'{esc(pick(bc["missing_note"], lang))}</p>')
    for gr in BEVOLKING["groups"]:
        parts.append(f'<h3>{esc(pick(gr["label"], lang))}</h3>')
        parts.append(f'<p>{esc(pick(gr["definition"], lang))}</p>')
        seen = []
        for terr in terrs:
            v = gr["values"].get(terr)
            if not v:
                continue
            key = (v["source"]["label"], v["as_of"])
            if key in seen:
                continue
            seen.append(key)
            parts.append(f'<p class="note">{esc(t(lang, "as_of"))}: {esc(v["as_of"])}</p>')
            parts.append(sources_html([v["source"]]))
        rseen = []
        for terr in terrs:
            v = gr["values"].get(terr)
            if not v or not v.get("rate_source"):
                continue
            if v["rate_source"]["label"] in rseen:
                continue
            rseen.append(v["rate_source"]["label"])
            parts.append(f'<p class="note">{esc(t(lang, "as_of"))}: {esc(v["rate_as_of"])}</p>')
            parts.append(sources_html([v["rate_source"]]))
        if gr.get("school"):
            sh = bc["school_headers"]
            sth = "".join(f"<th>{esc(pick(sh[k], lang))}</th>" for k in ("community", "pupils", "year"))
            srows = []
            for s in gr["school"]:
                num = ("± " if s.get("approx") else "") + fmt_num(s["value"])
                srows.append(f"<tr><td>{esc(pick(s['community'], lang))}</td>"
                             f"<td class='num'>{num}</td><td>{esc(s['as_of'])}</td></tr>")
            parts.append(f"<table><thead><tr>{sth}</tr></thead>"
                         f"<tbody>{''.join(srows)}</tbody></table>")
            parts.append(f'<p class="note">{esc(pick(bc["school_note"], lang))}</p>')
            for s in gr["school"]:
                parts.append(sources_html([s["source"]]))
    parts.append(f'<p class="note">{esc(pick(bc["note"], lang))}</p>')
    parts.append("</section>")
    return "\n".join(parts)


def build_citizen(lang):
    bc = PAGES["burgerkant"]
    full = LANG_PREFIX[lang] + "burgerkant.html"
    head = [f"<h1>{esc(t(lang, 'citizen_title'))}</h1>", f'<p class="intro">{esc(pick(bc["intro"], lang))}</p>']
    parts = []
    parts.append(f'<section><h2>{esc(pick(bc["total_title"], lang))}</h2><p>{esc(pick(bc["total_text"], lang))}</p>{info_details("info_revenue", lang, variant="left")}')
    rows = "".join(f"<tr><td>{esc(r['system'])}</td><td class='num'>{esc(r['total'])}</td><td>{esc(r['share'])}</td></tr>" for r in bc["total_rows"])
    parts.append(f"<table>{rows}</table>")
    parts.append(f'<p class="note">{esc(pick(bc["total_note"], lang))}</p></section>')
    parts.append(f'<section><h2>{esc(pick(bc["per_citizen_title"], lang))}</h2><p>{esc(pick(bc["per_citizen_text"], lang))}</p></section>')
    seg_opbrengst = list(parts)
    parts = []
    worker_pie = pie_chart([(pick(c["label"], lang), c["amount"]) for c in bc["worker_components"]], lang)
    parts.append(f'<section><h2>{esc(pick(bc["worker_title"], lang))}</h2><p>{esc(pick(bc["worker_text"], lang))}</p>{info_details("info_worker", lang, variant="left")}'
                 f'{worker_pie}'
                 f'<p class="note">{esc(pick(bc["worker_note"], lang))}</p></section>')
    parts.append(f'<section><h2>{esc(pick(bc["vat_title"], lang))}</h2><p>{esc(pick(bc["vat_text"], lang))}</p></section>')
    seg_werknemer = list(parts)
    parts = []
    parts.append(f'<section><h2>{esc(pick(bc["conv_title"], lang))}</h2><p>{esc(pick(bc["conv_intro"], lang))}</p>')
    hdr = bc["conv_headers"]
    rows = "".join(
        f"<tr><td>{esc(pick(r['what'], lang))}</td><td>{esc(r['employees'])}</td><td>{esc(r['citizens'])}</td></tr>"
        for r in bc["conv_rows"])
    parts.append(f"<table><thead><tr><th>{esc(pick(hdr['what'], lang))}</th><th>{esc(pick(hdr['employees'], lang))}</th>"
                 f"<th>{esc(pick(hdr['citizens'], lang))}</th></tr></thead><tbody>{rows}</tbody></table></section>")
    tot = PAGES["totals"]
    parts.append(f'<section><p>{esc(pick(tot["pct_note"], lang))}</p>'
                 f'<div class="scope-note"><p><em>{esc(pick(tot["scope_note"], lang))}</em></p></div></section>')
    seg_vergelijking = list(parts)
    parts = []
    groups_title = {"nl": "Wie draagt het land", "fr": "Qui porte le pays",
                    "de": "Wer trägt das Land", "en": "Who carries the country"}[lang]
    secs = [("opbrengst", pick(bc["total_title"], lang), "\n".join(seg_opbrengst), "extended"),
            ("werknemer", pick(bc["worker_title"], lang), "\n".join(seg_werknemer), "compact"),
            ("vergelijking", pick(bc["conv_title"], lang), "\n".join(seg_vergelijking), "compact")]
    if BEVOLKING:
        secs.append(("groepen", groups_title, build_citizen_groups(lang), "compact"))
    head.append(shop_sections_html("burgerkant", t(lang, "citizen_title"),
                                   lang, full, secs, with_full=True))
    head.append(f'<section><h2>{esc(t(lang, "sources"))}</h2>{sources_html(bc["sources"])}</section>')
    return "\n".join(head)


# ------------------------------------------------------- "Na het mandaat"
def nm_kind_chip(kind, lang):
    """Aardlabel van de laag 'Na het mandaat' (hard cijfer, formule,
    persberekening, ...), letterlijk overgenomen uit de dataset
    (files/dataset-na-het-mandaat.md) met zijn eigen i18n-sleutels."""
    if not kind:
        return ""
    return f' <span class="chip chip-kind">{esc(t(lang, "nm_kind_" + kind))}</span>'


def nm_sources_html(sources):
    """Bronnenlijst van de laag 'Na het mandaat': de dataset citeert de
    bronnen tekstueel (document, datum, kanaal); alleen waar een URL in de
    data staat, wordt er gelinkt. Er worden geen URL's bijverzonnen."""
    items = "".join(
        f'<li><a href="{esc(s["url"])}" rel="noopener">{esc(s["label"])}</a></li>'
        if s.get("url") else f"<li>{esc(s['label'])}</li>"
        for s in sources)
    return f'<ul class="sources">{items}</ul>'


def build_after_mandate(lang):
    """Eigen sectie 'Na het mandaat': uittredingsvergoedingen en pensioenen
    van gewezen mandatarissen. Alle inhoud komt uit data/namandaat.json,
    dat op zijn beurt uitsluitend de onderzoeksdataset volgt; de
    aardlabels (hard/formule/pers/zelf/partij/niet publiek) staan als chip
    bij elk blok en tegenstrijdigheden staan naast elkaar in de noten."""
    nm = NAMANDAAT
    full = LANG_PREFIX[lang] + "na-het-mandaat.html"
    parts = [f"<h1>{esc(t(lang, 'nav_after_mandate'))}</h1>",
             f'<p class="intro">{esc(pick(nm["intro"], lang))}</p>']
    # Shop (ronde 4, punt 15): de blokken worden per kop van niveau 2
    # gegroepeerd tot stukken van het rapport op maat.
    groups = []
    for b in nm["blocks"]:
        heading = esc(pick(b["heading"], lang))
        if b["level"] == 2:
            inner = [f"<h2>{heading}</h2>"]
        else:
            inner = [f"<h3>{heading}{nm_kind_chip(b.get('kind'), lang)}</h3>"]
        paras = b.get("paras") or {}
        for para in paras.get(lang) or paras.get("nl", []):
            inner.append(f"<p>{esc(para)}</p>")
        tbl = b.get("table")
        if tbl:
            heads = tbl["headers"].get(lang) or tbl["headers"]["nl"]
            rows = tbl["rows"].get(lang) or tbl["rows"]["nl"]
            th = "".join(f"<th>{esc(h)}</th>" for h in heads)
            trs = "".join("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in r) + "</tr>"
                          for r in rows)
            inner.append(f"<table><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table>")
        if b.get("note"):
            inner.append(f'<p class="note"><em>{esc(pick(b["note"], lang))}</em></p>')
        if b.get("style") == "scope":
            block_html = '<div class="scope-note">' + "\n".join(inner) + "</div>"
        else:
            block_html = "<section>" + "\n".join(inner) + "</section>"
        if b["level"] == 2 or not groups:
            groups.append({"title": pick(b["heading"], lang), "html": [],
                           "table": bool(tbl)})
        groups[-1]["html"].append(block_html)
        groups[-1]["table"] = groups[-1]["table"] or bool(tbl)
    secs = [(f"blok-{i + 1}", g["title"], "\n".join(g["html"]),
             "extended" if g["table"] else "compact")
            for i, g in enumerate(groups)]
    if secs:
        parts.append(shop_sections_html("na-het-mandaat",
                                        t(lang, "nav_after_mandate"), lang,
                                        full, secs, with_full=True))
    parts.append(f'<section><h2>{esc(t(lang, "sources"))}</h2>'
                 f'{nm_sources_html(nm["sources"])}</section>')
    return "\n".join(parts)


# ------------------------------------------------------- "Ons kiessysteem"
# Uitlegpagina in mensentaal (niveau twaalfjarige, bedoeld ook voor
# schoolprojecten): hoe het Belgische kiessysteem werkt, met de echte
# uitslag van de Kamerverkiezingen van 9 juni 2024 als balkjes. Alle
# inhoud komt uit data/kiessysteem.json; elk echt cijfer daarin is
# dubbel gestaafd (bronnenlijst onderaan de pagina). Het rekenvoorbeeld
# met de Partij Voorbeeld is uitdrukkelijk als verzonnen gelabeld; de
# rekenregels erin (helft van de lijststemmen, devolutieve verdeling in
# lijstvolgorde, verkiesbaarheidscijfer) zijn de echte regels.
def _kies_pct(v, lang, dec=2):
    """Percentage in de notatie van de taal: 16,71% (nl/fr/de) of
    16.71% (en)."""
    s = f"{v:.{dec}f}"
    if lang != "en":
        s = s.replace(".", ",")
    return s + "%"


def _kies_row(label_html, track_inner, value_html):
    return (f'<div class="kies-row"><span class="kies-name">{label_html}</span>'
            f'<div class="kies-track">{track_inner}</div>'
            f'<span class="kies-val">{value_html}</span></div>')


def kies_seats_chart(lang):
    """Balkjes met de zetels per partij in de Kamer na de verkiezingen
    van 9 juni 2024. Kleurregeling van deze pagina (beslist 1 jan 2027):
    zetels altijd rood, stemmen altijd zwart, geel als accent."""
    res = KIES["results2024"]
    labels = KIES["chart_labels"]
    max_seats = max(r["seats"] for r in res["rows"])
    out = ['<div class="kies-chart">']
    for r in res["rows"]:
        w = r["seats"] / max_seats * 100
        val = (f'{r["seats"]} {esc(labels["seats"][lang])} · '
               f'{fmt_num(r["votes"])} {esc(labels["votes"][lang])}')
        out.append(_kies_row(
            esc(r["party"]),
            f'<div class="kies-fill" style="width:{w:.1f}%;background:var(--red)"></div>',
            val))
    out.append("</div>")
    return "\n".join(out)


def kies_compare_chart(lang):
    """Per partij twee balkjes op één schaal: het aandeel in de stemmen
    (zwart) en het aandeel in de zetels (rood), voor de zes
    partijen met de meeste stemmen in 2024."""
    res = KIES["results2024"]
    labels = KIES["chart_labels"]
    by_party = {r["party"]: r for r in res["rows"]}
    sel = [by_party[p] for p in res["compare"]]
    maxv = max(r["vote_pct"] for r in sel)
    out = ['<div class="kies-chart">']
    for r in sel:
        seat_pct = r["seats"] / res["total_seats"] * 100
        out.append(f'<div class="kies-group"><p class="kies-group-name">{esc(r["party"])}</p>')
        out.append(_kies_row(
            f'<span class="kies-mini">{esc(labels["votes"][lang])}</span>',
            f'<div class="kies-fill kies-fill-votes" style="width:{r["vote_pct"] / maxv * 100:.1f}%"></div>',
            _kies_pct(r["vote_pct"], lang)))
        out.append(_kies_row(
            f'<span class="kies-mini">{esc(labels["seats"][lang])}</span>',
            f'<div class="kies-fill" style="width:{seat_pct / maxv * 100:.1f}%;background:var(--red)"></div>',
            _kies_pct(seat_pct, lang, 1)))
        out.append("</div>")
    out.append("</div>")
    return "\n".join(out)


def kies_uk_chart(lang):
    """Vergelijkingsbalk Verenigd Koninkrijk 2024: het stemmenaandeel
    van Labour (zwart) tegenover haar zetelaandeel (rood)."""
    uk = KIES["uk2024"]
    labels = KIES["chart_labels"]
    out = [f'<div class="kies-chart"><div class="kies-group">'
           f'<p class="kies-group-name">{esc(uk["party"])}</p>']
    out.append(_kies_row(
        f'<span class="kies-mini">{esc(labels["votes"][lang])}</span>',
        f'<div class="kies-fill kies-fill-votes" style="width:{uk["vote_pct"]:.1f}%"></div>',
        _kies_pct(uk["vote_pct"], lang, 1)))
    out.append(_kies_row(
        f'<span class="kies-mini">{esc(labels["seats"][lang])}</span>',
        f'<div class="kies-fill" style="width:{uk["seat_pct"]:.1f}%;background:var(--red)"></div>',
        f'{_kies_pct(uk["seat_pct"], lang, 1)} · {uk["seats"]} '
        f'{esc(labels["seats"][lang])}'))
    out.append("</div></div>")
    return "\n".join(out)


def kies_example_own_chart(lang):
    """Verzonnen voorbeeld, stap 1: de eigen voorkeurstemmen per
    kandidaat, in lijstvolgorde."""
    ex = KIES["example"]
    labels = KIES["chart_labels"]
    maxv = max(c["own"] for c in ex["candidates"])
    out = ['<div class="kies-chart">']
    for c in ex["candidates"]:
        name = (f'{esc(c["name"])} <span class="kies-sub">'
                f'{esc(labels["place"][lang].format(n=c["place"]))}</span>')
        out.append(_kies_row(
            name,
            f'<div class="kies-fill kies-fill-own" style="width:{c["own"] / maxv * 100:.1f}%"></div>',
            fmt_num(c["own"])))
    out.append("</div>")
    return "\n".join(out)


def kies_example_total_chart(lang):
    """Verzonnen voorbeeld, stap 2: de eindstand na de devolutieve
    verdeling van de helft van de lijststemmen. Gestapelde balkjes:
    eigen voorkeurstemmen (zwart) plus de aanvulling uit de
    lijststemmen (rood), gerangschikt van hoog naar laag."""
    ex = KIES["example"]
    labels = KIES["chart_labels"]
    ranked = sorted(ex["candidates"], key=lambda c: -(c["own"] + c["topup"]))
    maxv = max(c["own"] + c["topup"] for c in ranked)
    out = ['<div class="kies-chart">',
           '<p class="kies-legend">'
           f'<span><span class="kies-dot kies-fill-own"></span>{esc(labels["own"][lang])}</span>'
           f'<span><span class="kies-dot kies-fill-topup"></span>{esc(labels["topup"][lang])}</span>'
           "</p>"]
    for c in ranked:
        total = c["own"] + c["topup"]
        fills = (f'<div class="kies-fill kies-fill-own" style="width:{c["own"] / maxv * 100:.1f}%"></div>')
        if c["topup"]:
            fills += (f'<div class="kies-fill kies-fill-topup" '
                      f'style="width:{c["topup"] / maxv * 100:.1f}%"></div>')
        badge = (f' <span class="kies-elected">✓ {esc(labels["elected"][lang])}</span>'
                 if c["elected"] else
                 f' <span class="kies-sub">{esc(labels["not_elected"][lang])}</span>')
        out.append(_kies_row(esc(c["name"]), fills, fmt_num(total) + badge))
    out.append("</div>")
    return "\n".join(out)


KIES_CHARTS = {
    "seats2024": kies_seats_chart,
    "compare2024": kies_compare_chart,
    "uk2024": kies_uk_chart,
    "example_own": kies_example_own_chart,
    "example_total": kies_example_total_chart,
}


def build_kiessysteem(lang):
    """Pagina 'Ons kiessysteem': blokken uit data/kiessysteem.json
    (kop, paragrafen, optioneel een waarschuwing in een scope-note, een
    cursieve noot en balkjes tussen de paragrafen), met onderaan de
    bronnenlijst zoals op de andere inhoudspagina's."""
    kies = KIES
    parts = [f"<h1>{esc(t(lang, 'nav_kiessysteem'))}</h1>",
             f'<p class="kies-subtitle">{esc(pick(kies["subtitle"], lang))}</p>',
             f'<p class="intro">{esc(pick(kies["intro"], lang))}</p>']
    for b in kies["blocks"]:
        heading = esc(pick(b["heading"], lang))
        inner = [f"<h2>{heading}</h2>" if b["level"] == 2 else f"<h3>{heading}</h3>"]
        if b.get("warn"):
            inner.append(f'<div class="scope-note"><p>{esc(pick(b["warn"], lang))}</p></div>')
        paras = b.get("paras") or {}
        for item in paras.get(lang) or paras.get("nl", []):
            if isinstance(item, dict):
                inner.append(KIES_CHARTS[item["chart"]](lang))
            else:
                inner.append(f"<p>{esc(item)}</p>")
        if b.get("note"):
            inner.append(f'<p class="note"><em>{esc(pick(b["note"], lang))}</em></p>')
        parts.append("<section>" + "\n".join(inner) + "</section>")
    parts.append(f'<section><h2>{esc(t(lang, "sources"))}</h2>'
                 f'<p class="note">{esc(pick(kies["sources_note"], lang))}</p>'
                 f'{nm_sources_html(kies["sources"])}</section>')
    return "\n".join(parts)


# --------------------------------------------------------- "Koningshuis"
def kh_badge(status, lang):
    """Statuslabel van de laag 'Koningshuis', letterlijk uit de dataset
    (files/dataset-koningshuis.md): 'dubbel' = dubbel gecontroleerd
    (groene chip, de gewone projectstandaard); 'niet' = NIET dubbel
    gecontroleerd, met de opvallende waarschuwingsbadge die de gebruiker
    uitdrukkelijk eiste (29 december 2026: 'dit moet zeer duidelijk zijn
    dat dit niet dubbel gechecked is')."""
    if status == "dubbel":
        return f' <span class="chip chip-dubbel">{esc(t(lang, "kh_status_dubbel"))}</span>'
    if status == "niet":
        return (f' <span class="warn-badge">⚠ '
                f'{esc(t(lang, "kh_status_niet"))}</span>')
    return ""


def kh_kind_chip(kind, lang):
    """Aardlabel (wettelijk vastgelegd, hard cijfer, begrotingscijfer,
    schatting, zelf bekendgemaakt) uit de dataset, als chip."""
    if not kind:
        return ""
    return f' <span class="chip chip-kind">{esc(t(lang, "kh_kind_" + kind))}</span>'


def kh_warn_bar(lang):
    """De algemene waarschuwingsbalk van de laag 'Koningshuis': bovenaan
    de overzichtspagina, opnieuw boven de delen met niet-dubbel-
    gecontroleerde cijfers, en bovenaan elk profiel dat zulke cijfers
    bevat."""
    return (f'<div class="warn-bar" role="note">⚠ '
            f'{esc(pick(KONINGSHUIS["warn_bar"], lang))}</div>')


def kh_table_html(tbl, lang):
    heads = tbl["headers"].get(lang) or tbl["headers"]["nl"]
    rows = tbl["rows"].get(lang) or tbl["rows"]["nl"]
    th = "".join(f"<th>{esc(h)}</th>" for h in heads)
    trs = "".join("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in r) + "</tr>"
                  for r in rows)
    return (f'{kh_badge(tbl.get("status"), lang)}'
            f"<table><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table>")


def kh_render_blocks(blocks, lang):
    """Blokken van de laag 'Koningshuis' (zelfde schema als 'Na het
    mandaat', plus een status per blok of tabel en after_paras). Een blok
    met status 'niet' krijgt een amberkleurig kader én de badge in de
    kop, zodat de waarschuwing niet te missen is."""
    parts = []
    for b in blocks:
        if b.get("warn_before"):
            parts.append(kh_warn_bar(lang))
        heading = esc(pick(b["heading"], lang))
        chips = kh_badge(b.get("status"), lang) + kh_kind_chip(b.get("kind"), lang)
        if b["level"] == 2:
            inner = [f"<h2>{heading}{chips}</h2>"]
        else:
            inner = [f"<h3>{heading}{chips}</h3>"]
        paras = b.get("paras") or {}
        for para in paras.get(lang) or paras.get("nl", []):
            inner.append(f"<p>{esc(para)}</p>")
        if b.get("table"):
            inner.append(kh_table_html(b["table"], lang))
        after = b.get("after_paras") or {}
        for para in after.get(lang) or after.get("nl", []):
            inner.append(f"<p>{esc(para)}</p>")
        if b.get("note"):
            inner.append(f'<p class="note"><em>{esc(pick(b["note"], lang))}</em></p>')
        if b.get("style") == "scope":
            parts.append('<div class="scope-note">' + "\n".join(inner) + "</div>")
        elif b.get("status") == "niet":
            parts.append('<section class="kh-warn">' + "\n".join(inner) + "</section>")
        else:
            parts.append("<section>" + "\n".join(inner) + "</section>")
    return parts


def kh_amount_display(amount_str, lang):
    """De Koningshuis-bedragen staan als kant-en-klare string in de data
    ('€ 15.574.000'). Vanaf € 1 miljoen geldt dezelfde leesbare weergave
    als op de rest van de site: de korte vorm als hoofdweergave en de
    oorspronkelijke string als exacte regel eronder. Geeft
    (hoofdweergave, exacte-regel) terug; bij een string die geen zuiver
    bedrag is, blijft de string zelf de hoofdweergave."""
    m = re.fullmatch(r"€\s*([0-9][0-9.]*)(?:,([0-9]+))?", (amount_str or "").strip())
    if not m:
        return esc(amount_str), ""
    v = int(m.group(1).replace(".", ""))
    if m.group(2):
        v += int(m.group(2)) / (10 ** len(m.group(2)))
    if v < 1_000_000:
        return esc(amount_str), ""
    exact = (f'<span class="exact-amount">{esc(EXTRA["exact_amount"][lang])}: '
             f'{esc(amount_str)}</span>')
    return fmt_money_short(v, lang), exact


def kh_amount_html(a, lang):
    cls = "kh-amount niet" if a.get("status") == "niet" else "kh-amount"
    per = pick(a["per"], lang) if a.get("per") else ""
    detail = (f'<p class="dtl">{esc(pick(a["detail"], lang))}</p>'
              if a.get("detail") else "")
    main_amt, exact = kh_amount_display(a["amount"], lang)
    return (f'<div class="{cls}"><span class="lbl">{esc(pick(a["label"], lang))}</span>'
            f'{kh_badge(a.get("status"), lang)}{kh_kind_chip(a.get("kind"), lang)}'
            f'<div class="amt">{main_amt} '
            f'<span class="per">{esc(per)}</span>{exact}</div>{detail}</div>')


def kh_photo_html(m, lang, full):
    """Groot portret van het lid van het Koningshuis op zijn profiel:
    echte foto (Wikimedia-hoofdbeeld, data/koningshuis.json veld
    'photo'), met fotograaf en licentie als bijschrift, zoals
    portrait_html bij de gewone profielen. Zonder foto: leeg (de
    profielkop valt dan terug op het monogram)."""
    ph = m.get("photo")
    if not ph:
        return ""
    src = rel_href(full, ph["file"])
    credit = (f'{esc(t(lang, "photo_credit"))}: '
              f'<a href="{esc(ph["page"])}" rel="noopener">'
              f'{esc(ph.get("credit") or "Wikimedia Commons")}</a>'
              f' / Wikimedia Commons / {esc(ph.get("license", ""))}')
    return (f'<figure class="portrait"><img src="{src}" alt="{esc(m["name"])}" '
            f'loading="lazy"><figcaption class="photo-credit">{credit}</figcaption></figure>')


def kh_member_card(m, lang):
    """Kaart op de overzichtspagina: foto (gebruiksgemakronde 29 dec
    2026, punt 2), naam, rol en het dubbel gecontroleerde
    begrotingsbedrag 2026 als kerncijfer, met zijn statuslabel."""
    amt = next((a for a in m["amounts"] if "2026" in pick(a["label"], "nl")),
               m["amounts"][0])
    full = LANG_PREFIX[lang] + "koningshuis.html"
    href = rel_href(full, LANG_PREFIX[lang] + f"koningshuis/{m['slug']}.html")
    ph = m.get("photo")
    head = ""
    credit_line = ""
    if ph:
        src = rel_href(full, ph["file"])
        head = (f'<div class="card-head"><img class="avatar" src="{src}" alt="" loading="lazy">'
                f'<div class="card-head-text"><h3><a href="{href}">{esc(m["name"])}</a></h3>'
                f'<p class="role">{esc(pick(m["role"], lang))}</p></div></div>')
        credit_line = (f'<p class="photo-credit-sm">{esc(t(lang, "photo_credit"))}: '
                       f'<a href="{esc(ph["page"])}" rel="noopener">'
                       f'{esc(ph.get("credit") or "Wikimedia Commons")}</a>'
                       f' / Wikimedia Commons / {esc(ph.get("license", ""))}</p>')
    else:
        head = (f'<h3><a href="{href}">{esc(m["name"])}</a></h3>'
                f'<p class="role">{esc(pick(m["role"], lang))}</p>')
    # Gebruiksgemakronde 29 dec 2026 (punt 8): ook bij het Koningshuis het
    # aantal werkende burgers dat het begrotingsbedrag 2026 betaalt, als
    # pictogramblok (compact raster, zoals op de partijpagina's), gelabeld
    # als berekening op dezelfde basis van € 41.616.
    wb = (workers_block(m["workers_amount"], lang, "workers_royal", grid=True)
          if m.get("workers_amount") else "")
    main_amt, exact = kh_amount_display(amt["amount"], lang)
    return (f'<article class="card">{head}'
            f'<p class="key-figure">{esc(pick(amt["label"], lang))}: '
            f'{main_amt}</p>{exact}{kh_badge(amt.get("status"), lang)}'
            f'{wb}'
            f'<p><a class="more" href="{href}">{esc(t(lang, "view_profile"))}</a></p>'
            f'{credit_line}</article>')


def build_royal_overview(lang):
    """Overzichtspagina 'Koningshuis': per lid de dotatie of civiele
    lijst, wie geen dotatie heeft, de totalen (alleen gesplitst, nooit
    één schoon totaal), de kosten rond het koningshuis, de Koninklijke
    Schenking, de bezittingen en de belastingen. Alle inhoud komt uit
    data/koningshuis.json, dat op zijn beurt uitsluitend de
    onderzoeksdataset volgt, statussen inbegrepen."""
    kh = KONINGSHUIS
    full = LANG_PREFIX[lang] + "koningshuis.html"
    parts = [f"<h1>{esc(t(lang, 'nav_royal'))}</h1>",
             f'<p class="intro">{esc(pick(kh["intro"], lang))}</p>',
             kh_warn_bar(lang)]
    leden_seg = [f'<section><h2>{esc(pick(kh["members_heading"], lang))}</h2>',
                 '<div class="cards">']
    leden_seg += [kh_member_card(m, lang) for m in kh["members"]]
    leden_seg.append("</div></section>")
    inner = [f"<h2>{esc(pick(kh['no_dotation_heading'], lang))}</h2>"]
    for p in kh["no_dotation"]:
        inner.append(f"<h3>{esc(p['name'])}{kh_badge(p.get('status'), lang)}</h3>")
        paras = p["paras"]
        for para in paras.get(lang) or paras.get("nl", []):
            inner.append(f"<p>{esc(para)}</p>")
    leden_seg.append("<section>" + "\n".join(inner) + "</section>")
    # Totalen: alleen gesplitst. Het dubbel gecontroleerde deel en het
    # niet-dubbel-gecontroleerde deel staan in aparte kaders met hun
    # eigen label; er wordt nergens een samengesteld totaal getoond.
    tot = kh["totals"]
    tot_seg = [f'<section><h2>{esc(pick(tot["heading"], lang))}</h2>'
               f'<p>{esc(pick(tot["intro"], lang))}</p><div class="kh-totals">']
    for key in ("dubbel", "dubbel2026", "niet"):
        e = tot[key]
        status = "niet" if key == "niet" else "dubbel"
        main_amt, exact = kh_amount_display(e["amount"], lang)
        tot_seg.append(
            f'<div class="kh-total {status}"><strong>{esc(pick(e["label"], lang))}</strong>'
            f'{kh_badge(status, lang)}<div class="amt">{main_amt}{exact}</div>'
            f'<p class="dtl">{esc(pick(e["detail"], lang))}</p></div>')
    tot_seg.append('</div>'
                   f'<p class="note"><em>{esc(pick(tot["note"], lang))}</em></p></section>')
    secs = [("leden", pick(kh["members_heading"], lang), "\n".join(leden_seg), "compact"),
            ("totalen", pick(tot["heading"], lang), "\n".join(tot_seg), "extended"),
            ("blokken", {"nl": "Kosten en achtergrond", "fr": "Coûts et contexte",
                         "de": "Kosten und Hintergrund", "en": "Costs and background"}[lang],
             "\n".join(kh_render_blocks(kh["blocks"], lang)), "extended")]
    parts.append(shop_sections_html("koningshuis", t(lang, "nav_royal"), lang,
                                    full, secs, with_full=True))
    parts.append(f'<section><h2>{esc(t(lang, "sources"))}</h2>'
                 f'{nm_sources_html(kh["sources"])}</section>')
    return "\n".join(parts)


def build_royal_profile(member, lang):
    """Profielpagina per dotatiegerechtigde: bedragen met statuslabels,
    daarna de gedocumenteerde blokken van dat lid. Bevat het profiel
    niet-dubbel-gecontroleerde cijfers, dan staat de waarschuwingsbalk
    ook hier bovenaan."""
    kh = KONINGSHUIS
    full = LANG_PREFIX[lang] + f"koningshuis/{member['slug']}.html"
    over = LANG_PREFIX[lang] + "koningshuis.html"
    letter = member["slug"][0].upper()
    photo = kh_photo_html(member, lang, full)
    head_visual = photo if photo else (
        f'<div class="portrait monogram" aria-hidden="true">{esc(letter)}</div>')
    parts = [f'<p class="back-link"><a href="{rel_href(full, over)}">← '
             f'{esc(t(lang, "kh_back"))}</a></p>',
             f'<div class="profile-head">{head_visual}'
             f'<div class="profile-title"><h1>{esc(member["name"])}</h1>'
             f'<p class="role">{esc(pick(member["role"], lang))}</p></div></div>']
    has_niet = (any(a.get("status") == "niet" for a in member["amounts"])
                or any(b.get("status") == "niet" for b in member["blocks"]))
    if has_niet:
        parts.append(kh_warn_bar(lang))
    amt_seg = [f'<section><h2>{esc(t(lang, "kh_amounts_heading"))}</h2>']
    amt_seg += [kh_amount_html(a, lang) for a in member["amounts"]]
    # Punt 8 (zie kh_member_card): het werkende-burgersblok hoort ook op
    # het profiel, direct onder de bedragen waarop het berekend is.
    if member.get("workers_amount"):
        amt_seg.append(workers_block(member["workers_amount"], lang,
                                     "workers_royal", grid=True))
    amt_seg.append("</section>")
    secs = [("bedragen", t(lang, "kh_amounts_heading"), "\n".join(amt_seg), "compact")]
    blocks_html = kh_render_blocks(member["blocks"], lang)
    if blocks_html:
        secs.append(("blokken", {"nl": "Kosten en achtergrond", "fr": "Coûts et contexte",
                                 "de": "Kosten und Hintergrund",
                                 "en": "Costs and background"}[lang],
                     "\n".join(blocks_html), "extended"))
    parts.append(shop_sections_html(
        f"koningshuis-{member['slug']}", member["name"], lang, full, secs,
        with_full=len(secs) >= 2))
    parts.append(f'<p class="note"><a href="{rel_href(full, over)}">'
                 f'{esc(t(lang, "kh_sources_note"))}</a></p>')
    return "\n".join(parts)


def build_promises(lang):
    full = LANG_PREFIX[lang] + "beloftes.html"
    head = [f"<h1>{esc(t(lang, 'nav_promises'))}</h1>", f'<p class="intro">{esc(t(lang, "promises_intro"))}</p>',
            f'<p class="note">{esc(t(lang, "status_emoji_note"))}</p>']
    if lang != "nl":
        head.append(f'<p class="translation-note"><em>{esc(t(lang, "translation_pending"))}</em></p>')
    articles = []
    parts = articles
    for pr in PROMISES:
        parts.append(f'<article class="promise" id="{pr["anchor"]}">')
        parts.append(f"<h2>{esc(pr['title'])}</h2>")
        meta = []
        if pr["slug"]:
            full = LANG_PREFIX[lang] + "beloftes.html"
            href = rel_href(full, LANG_PREFIX[lang] + f"politici/{pr['slug']}.html")
            meta.append(f'{esc(t(lang, "promise_minister"))}: <a href="{href}">{esc(pr["minister"])}</a>')
        elif pr["minister"]:
            meta.append(f'{esc(t(lang, "promise_minister"))}: {esc(pr["minister"])}')
        meta.append(f'{esc(t(lang, "promise_status"))}: <strong>{status_emoji(pr["status"])} {esc(pr["status"])}</strong>')
        if pr["deadline"]:
            meta.append(f'{esc(t(lang, "promise_deadline"))}: {esc(pr["deadline"])}')
        parts.append(f'<p class="promise-meta">{" · ".join(meta)}</p>')
        parts.append(md_block(pr["body_md"]))
        parts.append("</article>")
    head.append(shop_sections_html(
        "beloftes", t(lang, "nav_promises"), lang, full,
        [("beloftes", t(lang, "nav_promises"), "\n".join(articles), "extended")],
        with_full=False))
    return "\n".join(head)


def build_methodology(lang):
    parts = [f"<h1>{esc(t(lang, 'methodology_title'))}</h1>"]
    for sec in METHOD["sections"]:
        parts.append(f'<section><h2>{esc(pick(sec["heading"], lang))}</h2>')
        for para in sec["body"][lang] if isinstance(sec["body"], dict) and lang in sec["body"] else sec["body"]["nl"]:
            parts.append(f"<p>{esc(para)}</p>")
        parts.append("</section>")
    vl = METHOD["version_log"]
    parts.append(f'<section><h2>{esc(pick(vl["title"], lang))}</h2><table>')
    for e in vl["entries"]:
        parts.append(f"<tr><td>{esc(e['version'])}</td><td>{esc(e['date'])}</td><td>{esc(pick(e['note'], lang))}</td></tr>")
    parts.append("</table></section>")
    return "\n".join(parts)


CSS = """
:root{--ink:#1d1d1f;--muted:#6e6e73;--line:#e4e4e7;--bg:#f5f5f7;--surface:#fff;--accent:#c8102e;--red:#c8102e;--red-bright:#ed2939;--yellow:#fdda24;--gold:#b8860b;--gold-bg:#fdf6dd;--chip:#f5f5f7;--shadow:0 4px 24px rgba(0,0,0,.07),0 1px 4px rgba(0,0,0,.05);--shadow-lg:0 12px 36px rgba(0,0,0,.12),0 2px 8px rgba(0,0,0,.06)}
*{box-sizing:border-box}
html,body{overflow-x:clip}
body{font-family:-apple-system,BlinkMacSystemFont,"SF Pro Text","Helvetica Neue",Helvetica,Arial,sans-serif;color:var(--ink);margin:0;line-height:1.55;background:var(--bg);-webkit-font-smoothing:antialiased}
img,svg{max-width:100%}
.wrap{max-width:1024px;margin:0 auto;padding:0 20px;min-width:0}
.table-scroll{overflow-x:auto;-webkit-overflow-scrolling:touch;max-width:100%;margin:12px 0}
.table-scroll table{margin:0}
.table-scroll .cumul-table{min-width:720px}
.sources,.sources a{overflow-wrap:anywhere}
td a{overflow-wrap:anywhere}
a{color:var(--red)}
.site-header{position:sticky;top:0;z-index:50;background:rgba(255,255,255,.85);backdrop-filter:saturate(160%) blur(18px);-webkit-backdrop-filter:saturate(160%) blur(18px);box-shadow:0 1px 0 rgba(0,0,0,.06)}
.header-in{display:flex;align-items:center;gap:18px;padding-top:10px;padding-bottom:10px}
.brand{font-size:1.18rem;font-weight:800;letter-spacing:-.02em;color:var(--ink);text-decoration:none;white-space:nowrap}
.brand-red{color:var(--red)}
.main-nav{display:flex;gap:2px;align-items:flex-start;flex-wrap:wrap;position:relative}
.nav-link{padding:7px 13px;border-radius:999px;color:var(--ink);text-decoration:none;font-size:.92rem;white-space:nowrap}
.nav-link:hover{background:#ececf0}
.nav-link.active{background:var(--ink);color:#fff;font-weight:600}
.nav-group{position:static}
.nav-group summary{list-style:none;cursor:pointer}
.nav-group summary::-webkit-details-marker{display:none}
.nav-summary::after{content:"▾";margin-left:5px;font-size:.72em;color:var(--muted)}
.nav-summary.active::after{color:#fff}
.nav-panel{position:absolute;top:calc(100% + 8px);left:0;right:0;background:#fff;border:1px solid var(--line);border-radius:14px;box-shadow:var(--shadow-lg);padding:6px;display:flex;flex-direction:column;gap:2px;z-index:60}
.nav-panel .nav-link{border-radius:10px}
.lang-switch{margin-left:auto;display:flex;gap:2px}
.lang-link{padding:5px 9px;border-radius:999px;color:var(--muted);text-decoration:none;font-size:.82rem;font-weight:600}
.lang-link:hover{background:#ececf0}
.lang-link.active{background:var(--ink);color:#fff}
.tricolor{height:4px;background:linear-gradient(90deg,#000 0 33.4%,var(--yellow) 33.4% 66.7%,var(--red-bright) 66.7% 100%)}
main.wrap{padding-top:26px;padding-bottom:8px}
h1{font-size:2.05rem;font-weight:800;letter-spacing:-.02em;line-height:1.15;margin:.2em 0 .3em}
h2{font-size:1.35rem;font-weight:700;letter-spacing:-.01em;margin-top:1.7em}
h3{font-size:1.08rem;font-weight:700}
.tagline{font-style:italic;color:var(--muted);font-size:1.12rem}
.intro{font-size:1.06rem}
.party{font-weight:700;color:var(--red);margin:.2em 0}
.party-meta{font-weight:600;margin:.2em 0}
.party-total-line{font-size:1.08rem}
.party-card{overflow:hidden}
.party-strip{position:absolute;top:0;left:0;right:0;height:6px}
.party-card-main{display:flex;gap:14px;align-items:flex-start;justify-content:space-between}
.party-card-text{min-width:0}
.party-logo{max-width:104px;max-height:46px;width:auto;height:auto;object-fit:contain;flex:0 0 auto;margin-top:2px}
.party-logo-lg{max-width:160px;max-height:68px}
.party-tile{display:flex;align-items:center;justify-content:center;width:52px;height:52px;border-radius:14px;color:#fff;font-weight:800;font-size:.95rem;letter-spacing:.02em;flex:0 0 auto;margin-top:2px}
.party-head{position:relative;overflow:hidden;background:var(--surface);border-radius:20px;box-shadow:var(--shadow);padding:22px 20px 16px;margin:14px 0 18px}
.party-head-main{display:flex;gap:16px;align-items:flex-start;justify-content:space-between}
.party-head-text{min-width:0}
.party-head h1{margin-top:0}
.logo-credit{font-size:.75rem;color:var(--muted);margin:.6em 0 0}
.logo-credit a{color:var(--muted)}
.back-link a{color:var(--red);text-decoration:none;font-weight:600}
.role{color:var(--muted)}
.stats{color:var(--muted)}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(258px,1fr));gap:16px;margin:18px 0}
.card{background:var(--surface);border-radius:20px;box-shadow:var(--shadow);padding:20px;transition:transform .18s ease,box-shadow .18s ease;position:relative}
.card:hover{transform:translateY(-2px);box-shadow:var(--shadow-lg)}
.card h3{margin:.1em 0 .3em;font-size:1.06rem}
.card h3 a{color:var(--ink);text-decoration:none}
.card h3 a:hover{color:var(--red)}
.card-head{display:flex;gap:13px;align-items:center;margin-bottom:8px}
.card-head-text h3{margin:0}
.card-head-text .party{margin:0}
.avatar{width:54px;height:54px;border-radius:50%;object-fit:cover;flex:0 0 auto;box-shadow:0 2px 8px rgba(0,0,0,.16)}
.key-figure{font-weight:700}
.exact-amount{display:block;font-size:.8rem;font-weight:400;color:var(--muted,#666);margin-top:2px}
td.num .exact-amount{font-size:.74rem}
.exact-amount-inline{font-size:.86em;color:var(--muted,#666);white-space:nowrap}
.more{display:inline-block;background:var(--red);color:#fff;text-decoration:none;padding:7px 16px;border-radius:999px;font-size:.88rem;font-weight:600;margin-top:6px}
.more:hover{background:#a50d26}
.big-number{font-size:1.75rem;font-weight:800;letter-spacing:-.01em;margin:.1em 0}
.card.highlight .big-number{color:var(--red)}
a.card{display:block;text-decoration:none;color:inherit}
a.card h3{color:var(--ink)}
a.card.gov-card p{color:var(--ink)}
.flag-title{position:relative;padding-bottom:12px}
.flag-title::after{content:"";position:absolute;left:0;bottom:0;width:76px;height:5px;border-radius:99px;background:linear-gradient(90deg,#000 0 33.4%,var(--yellow) 33.4% 66.7%,var(--red-bright) 66.7% 100%)}
.info-i{display:block;position:static;margin:0}
.info-i summary{list-style:none;cursor:pointer;width:21px;height:21px;border-radius:50%;background:var(--ink);color:#fff;font-family:Georgia,"Times New Roman",serif;font-style:italic;font-weight:700;font-size:.82rem;line-height:1;display:flex;align-items:center;justify-content:center;margin-right:auto}
.info-i summary::-webkit-details-marker{display:none}
.info-i summary:hover{background:var(--red)}
.info-i-card summary,.info-i-right summary{margin-left:auto;margin-right:0}
.info-panel{position:static;width:auto;max-width:100%;margin-top:10px;background:var(--chip);border:1px solid var(--line);border-radius:16px;padding:14px 17px;text-align:left}
.info-panel p{margin:0;font-size:.9rem;font-weight:400;letter-spacing:0;line-height:1.5;color:var(--ink)}
td.num .info-panel{text-align:left}
.cards>*{min-width:0}
.profile-head{display:flex;gap:24px;align-items:flex-start;flex-wrap:wrap;margin:4px 0 20px}
.profile-photo{flex:0 0 auto}
.profile-title{flex:1;min-width:260px}
.profile-title h1{margin-top:.05em}
.portrait{margin:0}
.portrait img{width:138px;height:170px;object-fit:cover;border-radius:22px;box-shadow:var(--shadow);display:block}
.photo-credit{font-size:.72rem;color:var(--muted);max-width:190px;margin-top:6px;line-height:1.4}
.photo-credit a{color:var(--muted)}
.monogram{background:#1d1d1f;color:var(--yellow);font-weight:800;letter-spacing:.02em;display:flex;align-items:center;justify-content:center;box-shadow:inset 0 -6px 0 var(--red-bright),0 2px 8px rgba(0,0,0,.16)}
.portrait.monogram{width:138px;height:170px;border-radius:22px;font-size:2.7rem}
.avatar.monogram{font-size:1.05rem;box-shadow:inset 0 -4px 0 var(--red-bright),0 2px 8px rgba(0,0,0,.16)}
section.package,section.cabinet,section.car,section.cumul,section.promises,section.controversies,section.fleet,section.cumul-overview{background:var(--surface);border-radius:20px;box-shadow:var(--shadow);padding:22px 26px;margin:22px 0}
section.package>h2,section.cabinet>h2,section.car>h2,section.cumul>h2,section.promises>h2,section.controversies>h2,section.fleet>h2,section.cumul-overview>h2{margin-top:.1em}
.gov-total{background:var(--surface);border-left:5px solid var(--red);border-radius:18px;box-shadow:var(--shadow);padding:16px 22px;margin:18px 0;position:relative}
.gov-total h2{margin-top:.2em}
.gold-block{background:var(--gold-bg);border:1.5px solid var(--gold);border-radius:18px;box-shadow:var(--shadow);padding:16px 20px;margin:22px 0}
.gold-block h3{color:var(--gold);margin-top:0}
.fact{background:var(--surface);border-radius:16px;box-shadow:var(--shadow);padding:14px 18px;margin:12px 0}
.chips{margin-bottom:6px}
.chip{display:inline-block;font-size:.72rem;font-weight:700;padding:3px 10px;border-radius:999px;background:var(--chip);margin-right:6px}
.chip-dubbel{background:#dcefe0;color:#14532d}
.chip-een-bron{background:#fdf0d5;color:#7c4a03}
.chip-niet-identiek{background:#fbe0d5;color:#7c2d12}
.chip-gat{background:#e5e5e5;color:#444}
.chip-gemengd{background:#dde7f5;color:#1e3a5f}
.chip-kind{background:#eee;color:#555}
.warn-bar{background:#b45309;color:#fff;border-radius:16px;padding:15px 20px;margin:20px 0;font-weight:600;box-shadow:var(--shadow)}
.warn-badge{display:inline-block;background:#b45309;color:#fff;font-size:.74rem;font-weight:800;padding:3px 10px;border-radius:999px;margin-right:6px;text-transform:uppercase;letter-spacing:.03em;vertical-align:middle;white-space:nowrap}
section.kh-warn{background:#fdf6ec;border:1.5px solid #b45309;border-radius:20px;box-shadow:var(--shadow);padding:6px 26px 18px;margin:22px 0}
.kh-amount{background:var(--surface);border-radius:16px;box-shadow:var(--shadow);padding:14px 18px;margin:12px 0}
.kh-amount.niet{background:#fdf6ec;border:1.5px solid #b45309}
.kh-amount .amt{font-size:1.45rem;font-weight:800;margin:.15em 0}
.kh-amount .per{font-size:.95rem;font-weight:600;color:var(--muted)}
.kh-amount .lbl{font-weight:700}
.kh-amount .dtl,.kh-total .dtl{color:var(--muted);font-size:.92rem;margin:.3em 0 0}
.kh-totals{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:16px;margin:16px 0}
.kh-total{border-radius:18px;padding:16px 20px;box-shadow:var(--shadow);background:var(--surface)}
.kh-total.dubbel{background:#eef7f0;border:1.5px solid #14532d}
.kh-total.niet{background:#fdf6ec;border:1.5px solid #b45309}
.kh-total .amt{font-size:1.6rem;font-weight:800;margin:.15em 0}
.chip-berekening{background:#e6e0f5;color:#3b2d6b}
.chip-dubbelpet{background:#c8102e;color:#fff}
.chip-voor{background:#dcefe0;color:#14532d}
.chip-tegen{background:#fbe0d5;color:#7c2d12}
.chip-onthouding{background:#e5e5e5;color:#444}
.votes-table{font-size:.88rem}
.table-scroll .votes-table{min-width:640px}
.chip-meerderheid{background:#dde7f5;color:#1e3a5f}
.chip-oppositie{background:#fbe0d5;color:#7c2d12}
.chip-status{background:#eef2ee;color:#333}
table{border-collapse:collapse;width:100%;margin:12px 0;font-size:.95rem}
th,td{border:1px solid var(--line);padding:7px 11px;text-align:left;vertical-align:top}
th{background:#f5f5f7}
td.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
tr.sum{font-weight:bold;background:#f5f5f7}
.note,.row-note{color:var(--muted);font-size:.9rem}
.translation-note{color:var(--muted)}
blockquote{border-left:3px solid var(--red);margin:12px 0;padding:6px 16px;background:#f5f5f7;border-radius:0 14px 14px 0;font-style:italic}
.sources{font-size:.85rem;color:var(--muted)}
.sources a{color:var(--muted)}
.package-total{font-size:1.1rem}
.salary-not-public{font-size:1.15rem}
.conversion{font-style:italic}
.promise{background:var(--surface);border-radius:20px;box-shadow:var(--shadow);padding:22px 26px;margin:22px 0}
.promise-meta{font-size:.9rem;color:var(--muted)}
.promise-card{background:var(--surface);border-radius:16px;box-shadow:var(--shadow);padding:12px 16px;margin:10px 0}
.case{border-top:1px solid var(--line);margin-top:20px}
.scope-note{background:#f5f5f7;padding:12px 18px;border-radius:14px}
.site-footer{border-top:1px solid var(--line);margin-top:44px;padding:18px 0 32px;color:var(--muted);font-size:.9rem}
.site-footer a{color:var(--red)}
.mandates{list-style:none;padding:0}
.mandates li{margin:6px 0}
.car-line{font-size:1.05rem}
.car-split{color:var(--muted)}
.car-visual{display:flex;gap:16px;align-items:flex-start;flex-wrap:wrap;margin:12px 0}
.car-figure{margin:0;flex:0 0 auto}
.car-figure img{width:3cm;max-width:3cm;height:auto;display:block;border-radius:12px;box-shadow:var(--shadow)}
.car-figure figcaption{font-size:.72rem;color:var(--muted);width:3cm;max-width:3cm;margin-top:4px;line-height:1.35}
.car-figure figcaption a{color:var(--muted)}
.car-info{flex:1;min-width:240px}
.car-model{margin:.1em 0 .4em}
.price-bar{margin:6px 0}
.price-track{background:#ececf0;border-radius:999px;height:20px;max-width:520px}
.price-fill{background:linear-gradient(90deg,var(--red),var(--red-bright));height:100%;border-radius:999px}
.price-amounts{font-weight:bold;margin:.3em 0}
.refusal-block{background:var(--gold-bg);border:1.5px solid var(--gold);border-radius:18px;box-shadow:var(--shadow);padding:16px 20px;margin:22px 0}
.refusal-block h3{color:var(--gold);margin-top:0}
.fleet{margin-top:28px}
.driver-context{border-left:3px solid var(--red);padding-left:10px}
.cumul-head{font-size:.95rem;border-left:3px solid var(--red);padding-left:10px}
.cumul-warning{background:var(--gold-bg);border:1px solid var(--gold);border-radius:14px;padding:8px 14px;margin:12px 0}
.cumul-warning p{margin:.2em 0}
.cumul-gap{border:1px dashed #999;border-radius:14px;padding:8px 14px;background:#f5f5f7}
.cumul-summary{font-size:1.02rem;margin:12px 0 4px}
.cumul-workers{display:inline-flex;align-items:center;gap:5px;flex-wrap:wrap;margin-top:3px}
.cumul-worker-icons{display:inline-flex;gap:1px}
.cumul-workers .person-icon{width:16px;height:16px;flex:0 0 auto}
.cumul-workers-text{font-size:.88rem}
.bijv-bar{margin:5px 0 2px;max-width:300px}
.bijv-track{background:#ececf0;border-radius:999px;height:12px;position:relative;overflow:hidden}
.bijv-fill{background:var(--red);height:100%;border-radius:999px}
.bijv-range{background:var(--gold);height:100%;border-radius:999px}
.bijv-table{width:100%}
.cumul-closing{font-weight:bold}
.cumul-table{font-size:.88rem}
.chip-cumul-actief{background:#dcefe0;color:#14532d}
.chip-cumul-titel{background:#fdf0d5;color:#7c4a03}
.chip-cumul-einde{background:#e5e5e5;color:#444}
.chip-cumul-stand{background:#fff;border:1px solid #bbb;color:#555}
.chip-cumul-single{background:#e5e5e5;color:#444}
.cumul-overview{margin-top:36px}
.chips-inline .chip{vertical-align:middle}
.double-hat{background:#fdf3f3;border:1px solid #e5c5c5;border-radius:12px;padding:8px 12px}
.pie{display:flex;gap:18px;flex-wrap:wrap;align-items:flex-start;margin:12px 0}
.pie svg{width:180px;height:180px;flex:0 0 auto}
.pie-legend{list-style:none;padding:0;margin:0}
.pie-swatch{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:8px}
.kies-subtitle{font-size:1.18rem;font-weight:600;color:var(--muted);margin:.2em 0 .8em}
.kies-chart{margin:14px 0 20px;border-bottom:3px solid var(--yellow);padding-bottom:12px}
.kies-row{display:flex;align-items:center;gap:10px;margin:5px 0}
.kies-name{flex:0 0 150px;font-weight:600;font-size:.92rem}
.kies-track{flex:1;display:flex;background:#ececf0;border-radius:999px;height:18px;overflow:hidden}
.kies-fill{display:block;height:100%}
.kies-fill-votes{background:#111}
.kies-fill-own{background:#111}
.kies-fill-topup{background:var(--red)}
.kies-val{flex:0 0 auto;font-size:.9rem;font-variant-numeric:tabular-nums;white-space:nowrap}
.kies-sub{color:var(--muted);font-weight:400;font-size:.82rem}
.kies-mini{font-size:.82rem;color:var(--muted);font-weight:400}
.kies-group{margin:12px 0}
.kies-group-name{font-weight:700;margin:0 0 2px}
.kies-legend{display:flex;gap:18px;flex-wrap:wrap;font-size:.85rem;color:var(--muted);margin:4px 0 8px}
.kies-dot{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px}
.kies-elected{color:var(--gold);font-weight:700;font-size:.85rem}
@media (max-width:760px){.kies-name{flex-basis:104px;font-size:.85rem}.kies-val{font-size:.82rem}}
@media (max-width:760px){.header-in{flex-wrap:wrap;gap:8px 14px}.main-nav{order:3;flex:1 1 100%}.lang-switch{margin-left:auto}.portrait img{width:110px;height:136px}.portrait.monogram{width:110px;height:136px;font-size:2.1rem}section.package,section.cabinet,section.car,section.cumul,section.promises,section.controversies,section.fleet,section.cumul-overview{padding:18px}h1{font-size:1.7rem}.car-info{min-width:min(240px,100%)}.profile-title{min-width:min(260px,100%)}}
@media (max-width:480px){.big-number{font-size:1.42rem}.cards{grid-template-columns:1fr}.pie svg{width:150px;height:150px}.wrap{padding:0 14px}}
.shop-pick{background:var(--surface);border:1.5px dashed #c7c7cc;border-radius:14px;padding:9px 16px;margin:16px 0 -4px;font-size:.92rem}
.shop-pick label{display:flex;gap:9px;align-items:center;cursor:pointer;font-weight:600}
.shop-pick input{width:19px;height:19px;accent-color:var(--red);flex:0 0 auto;cursor:pointer}
.cart-link{position:relative;display:inline-flex;align-items:center;gap:7px;color:var(--ink);text-decoration:none;padding:7px 9px;border-radius:999px}
.cart-link:hover{background:#ececf0}
.cart-icon{width:21px;height:21px;display:block}
.cart-count{position:static;background:var(--red);color:#fff;font-size:.68rem;font-weight:700;min-width:18px;height:18px;border-radius:999px;display:inline-flex;align-items:center;justify-content:center;padding:0 5px;white-space:nowrap}
.cart-count[hidden]{display:none}
.shop-steps{font-size:1.02rem;line-height:1.65}
.cart-item{display:flex;gap:14px;align-items:center;justify-content:space-between;background:var(--surface);border-radius:16px;box-shadow:var(--shadow);padding:13px 18px;margin:10px 0}
.cart-item-main{min-width:0}
.cart-item-title{font-weight:700;margin:.1em 0}
.cart-item-main .note{margin:.1em 0}
.btn-remove{background:#ececf0;border:0;border-radius:999px;padding:7px 14px;font-size:.85rem;font-weight:600;cursor:pointer;color:var(--ink);flex:0 0 auto}
.btn-remove:hover{background:#fbe0d5;color:#7c2d12}
.cart-totals-box{background:var(--surface);border-radius:16px;box-shadow:var(--shadow);padding:14px 18px;margin:14px 0}
.cart-totals-box p{display:flex;justify-content:space-between;gap:14px;margin:.3em 0}
.cart-totals-box .note{display:block}
.cart-grand{font-size:1.12rem;border-top:1px solid var(--line);padding-top:8px}
.cart-limit-note{background:var(--gold-bg);border:1px solid var(--gold);border-radius:10px;padding:8px 12px;font-weight:600}
.shop-limit-banner{position:fixed;left:50%;transform:translateX(-50%);bottom:18px;z-index:90;max-width:min(92vw,560px);background:var(--gold-bg);color:var(--ink);border:1px solid var(--gold);border-radius:14px;box-shadow:var(--shadow-lg);padding:12px 16px;font-size:.95rem;font-weight:600}
.shop-limit-banner[hidden]{display:none}
.btn-primary.is-disabled{opacity:.45}
.shop-actions{display:flex;gap:12px;flex-wrap:wrap;margin:16px 0}
.btn-primary{display:inline-block;background:var(--red);color:#fff;text-decoration:none;padding:9px 18px;border-radius:999px;font-size:.92rem;font-weight:600;border:0;cursor:pointer}
.btn-primary:hover{background:#a50d26}
.btn-secondary{display:inline-block;background:#ececf0;color:var(--ink);padding:9px 18px;border-radius:999px;font-size:.92rem;font-weight:600;border:0;cursor:pointer}
.shop-pay{margin:22px 0}
.btn-pay{background:var(--ink);color:#fff;padding:11px 22px;border-radius:999px;font-size:.95rem;font-weight:600;border:0;opacity:.45;cursor:not-allowed}
.report-cover{background:var(--surface);border-radius:20px;box-shadow:var(--shadow);padding:26px;margin:18px 0}
.report-cover h1{margin-top:0}
.report-proto{font-weight:700;color:var(--gold)}
.report-toc,.report-prices{background:var(--surface);border-radius:20px;box-shadow:var(--shadow);padding:18px 26px;margin:18px 0}
.report-toc h2,.report-prices h2{margin-top:.2em}
@media print{.site-header,.site-footer,.no-print,.shop-pick,.cart-link,.shop-limit-banner{display:none!important}body{background:#fff}main.wrap{padding-top:0}.report-cover,.report-toc,.report-prices,section.package,section.cabinet,section.car,section.cumul,section.promises,section.controversies{box-shadow:none;border:1px solid var(--line)}}
.gov-map{margin:0 0 10px}
.gov-map .be-map{width:118px;height:auto;display:block}
.workers{margin:14px 0;padding:14px 16px;background:var(--chip);border-radius:16px}
.workers-line{margin:.1em 0 .4em}
.worker-icons{display:flex;flex-wrap:wrap;gap:3px;margin:6px 0}
.worker-icons .person-icon{width:21px;height:21px;flex:0 0 auto}
.worker-icons.grid{gap:2px}
.worker-icons.grid .person-icon{width:14px;height:14px}
.car-workers{display:flex;gap:12px;align-items:flex-start;margin:10px 0}
.car-workers .person-icon{width:30px;height:30px;flex:0 0 auto}
.car-workers-text{margin:0}
.car-emission{font-size:1.02rem;margin:.7em 0 .2em}
.photo-credit-sm{font-size:.72rem;color:var(--muted);margin:.5em 0 0}
.photo-credit-sm a{color:var(--muted)}
.groups-pcts{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:16px;margin:16px 0}
.budget100-bar{display:flex;height:34px;border-radius:10px;overflow:hidden;margin:14px 0;background:var(--chip)}
.budget100-bar span{display:block;min-width:2px}
.budget100-list{list-style:none;padding:0;margin:10px 0}
.budget100-list li{display:flex;gap:.55em;align-items:baseline;margin:.35em 0}
.budget100-dot{width:.8em;height:.8em;border-radius:3px;flex:none;position:relative;top:.08em}
.toc-chips{display:flex;flex-wrap:wrap;gap:10px;margin:20px 0 6px}
.toc-chip{display:inline-flex;align-items:center;padding:9px 18px;border-radius:999px;background:var(--surface);color:var(--ink);font-weight:600;font-size:.95rem;text-decoration:none;border:1px solid var(--line);box-shadow:0 1px 3px rgba(0,0,0,.06);transition:box-shadow .15s ease,transform .15s ease}
.toc-chip:hover{box-shadow:var(--shadow);transform:translateY(-1px)}
.toc-chip:active{transform:translateY(0)}
.mayor-search{position:relative;margin:18px 0 6px;max-width:560px}
.mayor-search-label{display:block;font-weight:600;margin-bottom:6px}
.mayor-search input{width:100%;padding:11px 16px;font-size:1rem;font-family:inherit;color:var(--ink);background:var(--surface);border:1px solid var(--line);border-radius:999px;box-shadow:0 1px 3px rgba(0,0,0,.05);-webkit-appearance:none;appearance:none}
.mayor-search input:focus{outline:2px solid var(--red);outline-offset:1px}
.mayor-results{position:absolute;left:0;right:0;top:100%;margin-top:6px;background:var(--surface);border:1px solid var(--line);border-radius:16px;box-shadow:var(--shadow-lg);overflow:hidden;z-index:40}
.mayor-results a{display:block;padding:10px 16px;color:var(--ink);text-decoration:none}
.mayor-results a:hover,.mayor-results a:focus{background:var(--chip)}
.mayor-results .mr-name{font-weight:600}
.mayor-results .mr-sub{color:var(--muted);font-size:.88rem}
.mayor-results .mr-none{padding:10px 16px;color:var(--muted)}
.groups-pct{background:var(--surface);border-radius:20px;box-shadow:var(--shadow);padding:18px 20px}
.groups-pct .big-number{color:var(--red)}
"""


# Het enige script van de site ("Rapport op maat"). Het wordt uitsluitend
# geladen op de profielpagina's, de shoppagina en de rapportpagina; alle
# andere pagina's blijven scriptvrij. Het script is van de site zelf
# (zelfde oorsprong, geen derden, geen tracking): het houdt de selectie
# bij in de localStorage van de bezoeker, vult het winkelmandje op de
# shoppagina en stelt het voorbeeldrapport samen uit de gegenereerde
# shopdata (assets/shop/). De vertalingen komen uit i18n.json en worden
# bij de bouw in het script gezet, zodat er één bron van waarheid is.
SHOP_JS_TEMPLATE = r"""/* WatKostDePolitiek.be — "Rapport op maat".
   Het enige script van de site; het laadt alleen op de profielpagina's,
   de shoppagina (rapport.html) en de voorbeeldrapportpagina.
   De selectie staat uitsluitend in de browser van de bezoeker
   (localStorage, sleutel "wkdp-cart-v1") en gaat nooit naar een server.
   Betalen is nog niet actief (prototype). */
(function () {
  "use strict";
  var STR = /*__STRINGS__*/;
  var FULLPIECES = /*__FULLPIECES__*/;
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
"""


def shop_js_text():
    """shop.js met de vertalingen uit i18n.json erin gezet (één bron)."""
    keys = ["nav_shop", "shop_empty", "shop_subtotal", "shop_total",
            "shop_min_note", "shop_max_note", "shop_remove",
            "shop_size_compact", "shop_size_extended", "shop_full_profile",
            "shop_pieces_label", "shop_pieces_word", "shop_limit_note",
            "report_toc", "report_prices", "report_prototype",
            "report_empty", "report_generated"]
    strings = {lang: {k: I18N[lang][k] for k in keys} for lang in LANGS}
    return SHOP_JS_TEMPLATE.replace(
        "/*__STRINGS__*/", json.dumps(strings, ensure_ascii=False)).replace(
        "/*__FULLPIECES__*/", json.dumps(SHOP_FULL_PIECES, ensure_ascii=False))


# Zoekscript van de burgemeesterslaag (ronde 4, punt 14): laadt alleen op
# de burgemeesterspagina's. Eigen script, zelfde oorsprong, geen derden en
# geen tracking: het haalt één keer de lokale zoekindex op
# (assets/mayors-index.json, bij de bouw gegenereerd uit
# data/burgemeesters.json) en filtert in de browser tijdens het typen op
# burgemeestersnaam, gemeentenaam of postcode. De treffers linken naar het
# burgemeestersprofiel in de taal van de pagina.
MAYOR_SEARCH_JS_TEMPLATE = r"""/* WatKostDePolitiek.be — zoekbalk burgemeesters.
   Eigen script, alleen op de burgemeesterspagina's. De index is een
   lokaal bestand van de site zelf; er gaat niets naar een server. */
(function () {
  "use strict";
  var STR = /*__STRINGS__*/;
  var LANG = document.documentElement.lang || "nl";
  var S = STR[LANG] || STR.nl || {};
  var scriptEl = document.currentScript;
  var ASSETS = scriptEl ? scriptEl.src.replace(/mayor-search\.js.*$/, "") : "assets/";
  var box = document.querySelector("[data-mayor-search]");
  if (!box) return;
  var input = box.querySelector("[data-mayor-input]");
  var results = box.querySelector("[data-mayor-results]");
  var prefix = box.getAttribute("data-href-prefix") || "";
  if (prefix && prefix.slice(-1) !== "/") prefix += "/";
  var index = null, loading = false;

  function esc(s) {
    return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }
  function norm(s) {
    return String(s).toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
  }
  function loadIndex() {
    if (index || loading) return;
    loading = true;
    fetch(ASSETS + "mayors-index.json").then(function (r) { return r.json(); })
      .then(function (d) { index = d; loading = false; render(); })
      .catch(function () { loading = false; });
  }
  function render() {
    var q = norm(input.value.trim());
    if (!index || q.length < 2) { results.hidden = true; results.innerHTML = ""; return; }
    var hits = [];
    for (var i = 0; i < index.length && hits.length < 8; i++) {
      var e = index[i];
      var pc = String(e.p || "").split(",");
      var pcHit = pc.some(function (c) { return c.indexOf(q) === 0; });
      if (norm(e.n).indexOf(q) >= 0 || norm(e.m).indexOf(q) >= 0 || pcHit) hits.push(e);
    }
    if (!hits.length) {
      results.innerHTML = '<div class="mr-none">' + esc(S.mayor_search_none) + "</div>";
    } else {
      results.innerHTML = hits.map(function (e) {
        var sub = esc(e.m) + (e.p ? " · " + esc(String(e.p).replace(/,/g, ", ")) : "");
        return '<a href="' + esc(prefix + e.r + "/" + e.s + ".html") + '">'
          + '<span class="mr-name">' + esc(e.n) + "</span> "
          + '<span class="mr-sub">' + sub + "</span></a>";
      }).join("");
    }
    results.hidden = false;
  }
  input.addEventListener("focus", loadIndex);
  input.addEventListener("input", function () { loadIndex(); render(); });
  input.addEventListener("keydown", function (ev) {
    if (ev.key === "Escape") { results.hidden = true; }
  });
  document.addEventListener("click", function (ev) {
    if (!box.contains(ev.target)) results.hidden = true;
  });
})();
"""


def mayor_search_js_text():
    """mayor-search.js met de vertalingen uit i18n.json erin gezet."""
    keys = ["mayor_search_none"]
    strings = {lang: {k: I18N[lang][k] for k in keys} for lang in LANGS}
    return MAYOR_SEARCH_JS_TEMPLATE.replace(
        "/*__STRINGS__*/", json.dumps(strings, ensure_ascii=False))


def mayor_search_html(lang, full):
    """De zoekbalk bovenaan de burgemeesterspagina's (ronde 4, punt 14):
    een invoerveld met een uitklappende resultatenlijst eronder;
    mayor-search.js vult de lijst tijdens het typen. data-href-prefix is
    het pad van deze pagina naar de map burgemeesters/, zodat de
    trefferlinks in elke taal en vanaf elk niveau kloppen."""
    prefix = rel_href(full, LANG_PREFIX[lang] + "burgemeesters/")
    return (f'<div class="mayor-search" data-mayor-search '
            f'data-href-prefix="{esc(prefix)}">'
            f'<label class="mayor-search-label" for="mayor-q">'
            f'{esc(t(lang, "mayor_search_label"))}</label>'
            f'<input type="search" id="mayor-q" data-mayor-input autocomplete="off" '
            f'placeholder="{esc(t(lang, "mayor_search_placeholder"))}">'
            f'<div class="mayor-results" data-mayor-results hidden></div></div>')


def main():
    if DIST.exists():
        import shutil
        shutil.rmtree(DIST)
    (DIST / "assets").mkdir(parents=True)
    (DIST / "assets" / "style.css").write_text(CSS, encoding="utf-8")
    (DIST / "robots.txt").write_text(robots_txt(), encoding="utf-8")
    src_assets = BASE / "assets"
    if src_assets.exists():
        import shutil
        for f in sorted(src_assets.rglob("*")):
            if f.is_file():
                dest = DIST / "assets" / f.relative_to(src_assets)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(f, dest)
    catalog = SHOP_CATALOG
    for lang in LANGS:
        write_page(lang, "index.html", t(lang, "nav_home"), build_home(lang),
                   shop_script=True)
        write_page(lang, "totaaloverzicht.html", t(lang, "totals_title"), build_totals(lang),
                   shop_script=True)
        write_page(lang, "bijverdiensten.html", t(lang, "nav_bijverdiensten"),
                   build_bijverdiensten(lang), shop_script=True)
        write_page(lang, "burgerkant.html", t(lang, "citizen_title"), build_citizen(lang),
                   shop_script=True)
        if KIES:
            write_page(lang, "ons-kiessysteem.html", t(lang, "nav_kiessysteem"),
                       build_kiessysteem(lang),
                       description=pick(KIES["subtitle"], lang))
        write_page(lang, "na-het-mandaat.html", t(lang, "nav_after_mandate"), build_after_mandate(lang),
                   shop_script=True)
        write_page(lang, "koningshuis.html", t(lang, "nav_royal"), build_royal_overview(lang),
                   shop_script=True)
        for member in KONINGSHUIS["members"]:
            write_page(lang, f"koningshuis/{member['slug']}.html", member["name"],
                       build_royal_profile(member, lang), shop_script=True)
        write_page(lang, "beloftes.html", t(lang, "nav_promises"), build_promises(lang),
                   shop_script=True)
        if FUNDING:
            write_page(lang, "partijfinanciering.html", t(lang, "nav_partyfunding"),
                       build_partijfinanciering(lang), shop_script=True)
        if GELD:
            write_page(lang, "geld.html", t(lang, "nav_geld"), build_geld(lang),
                       shop_script=True)
        if MAYORS:
            write_page(lang, "burgemeesters.html", t(lang, "nav_mayors"),
                       build_mayors_overview(lang), shop_script=True, mayor_search=True)
            for region in MAYORS["regions"]:
                write_page(lang, f"burgemeesters/{region['id']}.html",
                           pick(region["name"], lang), build_mayors_region(region, lang),
                           shop_script=True, mayor_search=True)
                for muni in region["municipalities"]:
                    write_page(lang, f"burgemeesters/{region['id']}/{mayor_slug(muni)}.html",
                               muni["mayor"], build_mayor_profile(region, muni, lang),
                               shop_script=True)
        write_page(lang, "methodologie.html", t(lang, "methodology_title"), build_methodology(lang))
        write_page(lang, "rapport.html", t(lang, "shop_title"), build_shop_page(lang),
                   shop_script=True)
        write_page(lang, "voorbeeldrapport.html", t(lang, "shop_title"), build_report_page(lang),
                   shop_script=True, body_class="report-page")
        for gov in GOVS:
            write_page(lang, f"regeringen/{gov['id']}.html", pick(gov["full_name"], lang),
                       build_government(gov, lang), shop_script=True)
            if gov.get("type") == "assemblee":
                # Per partij een eigen partijpagina in deze assemblee,
                # bereikbaar via de partijknoppen op de assembleepagina.
                for g in party_groups(gov["id"]):
                    write_page(lang, party_path(gov["id"], g["party"]),
                               f"{g['party']} — {pick(gov['name'], lang)}",
                               build_party_page(gov, g, lang), shop_script=True)
        for person in PEOPLE:
            secs = profile_sections(person, lang)
            write_page(lang, f"politici/{person['slug']}.html", person["name"],
                       build_profile(person, lang, secs), shop_script=True)
            write_shop_person(person, lang, secs, catalog)
    # Shopdata en het shopscript wegschrijven (nav.js is een statische
    # asset en wordt hierboven al meegekopieerd uit assets/).
    (DIST / "assets" / "shop" / "catalog.json").write_text(
        json.dumps({"min_cents": SHOP_MIN_CENTS, "max_cents": SHOP_MAX_CENTS,
                    "max_pieces": SHOP_MAX_PIECES,
                    "items": catalog}, ensure_ascii=False), encoding="utf-8")
    (DIST / "assets" / "shop.js").write_text(shop_js_text(), encoding="utf-8")
    # Zoekindex en zoekscript van de burgemeesterslaag (ronde 4, punt 14):
    # één taal-onafhankelijke index (naam, gemeente, postcode, gewest,
    # profielslug); de trefferlinks bouwt mayor-search.js in de taal van
    # de pagina waarop de bezoeker zoekt.
    if MAYORS:
        index = [{"n": muni["mayor"], "m": muni["name"],
                  "p": mayor_postcodes(muni),
                  "r": region["id"], "s": mayor_slug(muni)}
                 for region in MAYORS["regions"]
                 for muni in region["municipalities"]]
        (DIST / "assets" / "mayors-index.json").write_text(
            json.dumps(index, ensure_ascii=False), encoding="utf-8")
        (DIST / "assets" / "mayor-search.js").write_text(
            mayor_search_js_text(), encoding="utf-8")
    print(f"Klaar: {len(PEOPLE)} personen, {sum(len(p['mandates']) for p in PEOPLE)} mandaten, "
          f"{len(PROMISES)} beloftes, {len(CONTROVERSIES)} controverses, talen: {', '.join(LANGS)}, "
          f"shop: {len(catalog)} catalogusregels")


if __name__ == "__main__":
    main()

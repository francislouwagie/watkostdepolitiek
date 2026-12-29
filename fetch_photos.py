#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Haal voor alle 320 personen het Wikidata/Wikipedia-hoofdbeeld (P18) op.

Regels (zie README): uitsluitend echte foto's van de persoon zelf, via het
Wikidata-item waarvan label, beroep (politicus) en/of Belgische band de
identiteit staven. Bij twijfel of geen treffer: geen foto (monogram).
Resultaat: assets/people/<slug>.<ext> + data/photos.json met bron, licentie
en fotograaf per foto. Voortgang wordt weggeschreven zodat hervatten kan.
"""
import html as htmlmod
import json
import re
import sys
import time
import unicodedata
from pathlib import Path

import requests

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
OUT = BASE / "assets" / "people"
OUT.mkdir(parents=True, exist_ok=True)
PROGRESS = Path("/tmp/photos_progress.json")

UA = {"User-Agent": "WatKostDePolitiek/1.0 (https://watkostdepolitiek.be; melding@watkostdepolitiek.be)"}
S = requests.Session()
S.headers.update(UA)

WD = "https://www.wikidata.org/w/api.php"
COMMONS = "https://commons.wikimedia.org/w/api.php"


def norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9 ]", "", s.lower()).strip()


def get(url, params, tries=3):
    for i in range(tries):
        try:
            r = S.get(url, params=params, timeout=30)
            if r.status_code == 200:
                return r
            time.sleep(1 + i)
        except requests.RequestException:
            time.sleep(1 + i)
    return None


def claim_ids(entity, prop):
    out = []
    for c in entity.get("claims", {}).get(prop, []):
        try:
            out.append(c["mainsnak"]["datavalue"]["value"]["id"])
        except (KeyError, TypeError):
            pass
    return out


def claim_file(entity):
    for c in entity.get("claims", {}).get("P18", []):
        try:
            return c["mainsnak"]["datavalue"]["value"]
        except (KeyError, TypeError):
            pass
    return None


def is_belgian_politician(entity):
    """Identiteitscontrole: beroep politicus (Q82955) en een Belgische band
    (nationaliteit Q31, of een beschrijving die België/politiek noemt)."""
    occ = claim_ids(entity, "P106")
    nat = claim_ids(entity, "P27")
    descs = " ".join((d.get("value") or "") for d in entity.get("descriptions", {}).values()).lower()
    belg = ("belg" in descs) or ("Q31" in nat)
    pol = ("Q82955" in occ) or ("politic" in descs) or ("politicus" in descs)
    return belg and pol


def fetch_entity(qid):
    r = get(WD, {"action": "wbgetentities", "ids": qid, "props": "claims|descriptions|labels",
                 "languages": "nl|en|fr|de", "format": "json"})
    if not r:
        return None
    return r.json().get("entities", {}).get(qid)


def via_wikidata(name):
    r = get(WD, {"action": "wbsearchentities", "search": name, "language": "nl",
                 "uselang": "nl", "type": "item", "limit": 8, "format": "json"})
    if not r:
        return None
    nname = norm(name)
    cands = []
    for res in r.json().get("search", []):
        if norm(res.get("label")) == nname:
            cands.append(res["id"])
    for qid in cands:
        ent = fetch_entity(qid)
        if not ent:
            continue
        fn = claim_file(ent)
        if fn and is_belgian_politician(ent):
            return fn, qid
    return None


def via_wikipedia(name):
    """Exacte titel op nl- en fr.wikipedia; identiteit via het Wikidata-item."""
    for lang in ("nl", "fr"):
        r = get(f"https://{lang}.wikipedia.org/w/api.php",
                {"action": "query", "titles": name, "prop": "pageimages|pageprops",
                 "piprop": "name", "ppprop": "wikibase_item", "format": "json"})
        if not r:
            continue
        pages = r.json().get("query", {}).get("pages", {})
        for page in pages.values():
            fn = page.get("pageimage")
            qid = page.get("pageprops", {}).get("wikibase_item")
            if not fn or not qid:
                continue
            ent = fetch_entity(qid)
            if ent and is_belgian_politician(ent):
                # neem altijd het P18-bestand van het geverifieerde item
                return claim_file(ent) or fn, qid
    return None


def strip_html(s):
    s = re.sub(r"<[^>]+>", "", s or "")
    return htmlmod.unescape(s).strip()


def image_meta(filename):
    r = get(COMMONS, {"action": "query", "titles": "File:" + filename,
                      "prop": "imageinfo", "iiprop": "extmetadata", "format": "json"})
    if not r:
        return "", ""
    pages = r.json().get("query", {}).get("pages", {})
    for page in pages.values():
        ii = (page.get("imageinfo") or [{}])[0]
        md = ii.get("extmetadata", {})
        lic = (md.get("LicenseShortName") or {}).get("value", "")
        artist = strip_html((md.get("Artist") or {}).get("value", ""))
        return lic, artist
    return "", ""


def download(filename, slug):
    ext = filename.rsplit(".", 1)[-1].lower()
    if ext not in ("jpg", "jpeg", "png", "webp"):
        ext = "jpg"
    url = "https://commons.wikimedia.org/wiki/Special:FilePath/" + requests.utils.quote(filename) + "?width=400"
    r = get(url, {})
    if not r or "image" not in r.headers.get("Content-Type", "") or len(r.content) < 3000:
        return None
    dest = OUT / f"{slug}.{ext}"
    dest.write_bytes(r.content)
    return dest.name, len(r.content)


def main():
    people = []
    for f in sorted(DATA.glob("people-*.json")):
        people += json.loads(f.read_text(encoding="utf-8"))
    done = {}
    if PROGRESS.exists():
        done = json.loads(PROGRESS.read_text(encoding="utf-8"))
    results = dict(done)
    for i, p in enumerate(people):
        slug = p["slug"]
        if slug in results:
            continue
        found = via_wikidata(p["name"]) or via_wikipedia(p["name"])
        rec = None
        if found:
            filename, qid = found
            dl = download(filename, slug)
            if dl:
                lic, artist = image_meta(filename)
                page = "https://commons.wikimedia.org/wiki/File:" + requests.utils.quote(filename.replace(" ", "_"))
                rec = {"file": f"assets/people/{dl[0]}", "page": page,
                       "credit": artist, "license": lic, "wikidata": qid}
        results[slug] = rec
        PROGRESS.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"[{i+1}/{len(people)}] {p['name']}: {'FOTO ' + rec['file'] if rec else 'geen foto'}", flush=True)
        time.sleep(0.12)
    photos = {k: v for k, v in results.items() if v}
    (DATA / "photos.json").write_text(json.dumps(photos, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    print(f"KLAAR: {len(photos)} foto's, {len(people) - len(photos)} zonder foto")


if __name__ == "__main__":
    main()

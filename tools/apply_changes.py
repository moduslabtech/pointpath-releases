"""Applies changes.json (research findings) to a catalogue dict. Shared by the Mac's build_catalog.py and the weekly
cloud research agent, so changes made by either survive the other's publish.

changes.json = {"changes": [ ... ]}, each change one of:
  {"id": "...", "date": "YYYY-MM-DD", "card": "<card id>", "set": {"fee": 10000, "access.minIncome": 150000, "notes": "..."}, "source": "<url>", "reason": "..."}
  {"id": "...", "date": "...", "add_card": {<full card object, same shape as catalogue cards>}, "source": "...", "reason": "..."}
  {"id": "...", "date": "...", "news": {"id","date","title","summary","kind","cards":[],"banks":[],"url","source"}}
  {"id": "...", "date": "...", "program": "<programme id>", "set": {"inrPerMile": 1.1}, "source": "...", "reason": "..."}
  {"id": "...", "date": "...", "currency": "<currency id>", "set": {"transfers": [...], "note": "..."}, "source": "...", "reason": "..."}
  {"id": "...", "date": "...", "site": "<booking site id>", "set": {"earn": [...], "note": "..."}, "source": "...", "reason": "..."}
  {"id": "...", "date": "...", "add_site": {<full booking site object, same shape as catalogue sites>}, "source": "...", "reason": "..."}
Booking sites (`sites`) are where a booking is paid (SmartBuy, Scapia app, iShop, airlines, OTAs) with per-kind earn rates
(`earn`: [{"cards": [...], "kinds": ["FLIGHT"|"HOTEL"|"TRAIN"|"BUS"|"HOLIDAY"], "pts", "per", "cap", "label"}]). A card's own
portal rate (e.g. Scapia's 20%) lives in the card's rules with "portal" set to the site's portal name.
Programmes (`programs`) can carry award data for the app's "Plan a free trip" tool, set with a `program` change:
  "chart": [{"from": "IN", "to": "SEA", "cabin": "ECONOMY", "miles": 0, "label": "saver, one way"}]  one way, per person, saver;
     regions IN SA ME SEA EA EU NA AU AF; a band works both ways; cabin ECONOMY | PREMIUM | BUSINESS | FIRST
  "pooling": "how family can combine points or book for each other"
  "peaks": [{"from": "MM-dd", "to": "MM-dd", "label": "..."}]  the programme's own peak dates, if it prices by them
Paths in "set" are dotted (access.minIncome, base.pts). Lists are replaced whole. Later changes win.
Usage:  python3 apply_changes.py ecosystem.json changes.json   (rewrites ecosystem.json in place)
"""
import json, sys, datetime

def _set(obj, path, value):
    keys = path.split(".")
    for k in keys[:-1]:
        obj = obj.setdefault(k, {})
    obj[keys[-1]] = value

def apply(catalog, changes):
    cards = {c["id"]: c for c in catalog["cards"]}
    progs = {p["id"]: p for p in catalog["programs"]}
    curs = {c["id"]: c for c in catalog["currencies"]}
    sites = {x["id"]: x for x in catalog.setdefault("sites", [])}
    news_ids = {n["id"] for n in catalog.get("news", [])}
    applied, skipped = 0, []
    for ch in sorted(changes.get("changes", []), key=lambda c: c.get("date", "")):
        try:
            if "add_card" in ch:
                c = ch["add_card"]
                assert c["currency"] in curs, "unknown currency " + c["currency"]
                c.setdefault("asOf", ch.get("date", "")); c.setdefault("source", ch.get("source", ""))
                if c["id"] in cards: cards[c["id"]].update(c)
                else: catalog["cards"].append(c); cards[c["id"]] = c
            elif "card" in ch:
                c = cards[ch["card"]]
                for k, v in ch["set"].items(): _set(c, k, v)
                c["asOf"] = ch.get("date", c.get("asOf", ""))
                if ch.get("source"): c["source"] = ch["source"] if "source" in ch["set"] else c.get("source", ch["source"])
            elif "add_site" in ch:
                x = ch["add_site"]; x.setdefault("asOf", ch.get("date", "")); x.setdefault("source", ch.get("source", ""))
                if x["id"] in sites: sites[x["id"]].update(x)
                else: catalog["sites"].append(x); sites[x["id"]] = x
            elif "site" in ch:
                x = sites[ch["site"]]
                for k, v in ch["set"].items(): _set(x, k, v)
                x["asOf"] = ch.get("date", x.get("asOf", ""))
                if ch.get("source"): x["source"] = ch["source"]
            elif "program" in ch:
                for k, v in ch["set"].items(): _set(progs[ch["program"]], k, v)
            elif "currency" in ch:
                for k, v in ch["set"].items(): _set(curs[ch["currency"]], k, v)
            if "news" in ch and ch["news"]["id"] not in news_ids:
                catalog.setdefault("news", []).append(ch["news"]); news_ids.add(ch["news"]["id"])
            applied += 1
        except Exception as e:
            skipped.append(f'{ch.get("id")}: {e}')
    catalog["news"] = sorted(catalog.get("news", []), key=lambda n: n.get("date", ""), reverse=True)[:200]
    return applied, skipped

def new_version():
    """Sorts after every earlier publish (the app only switches to a newer version string)."""
    return datetime.datetime.utcnow().strftime("%Y-%m-%d.t%H%M")

if __name__ == "__main__":
    eco, chg = sys.argv[1], sys.argv[2]
    cat = json.load(open(eco)); changes = json.load(open(chg))
    n, bad = apply(cat, changes)
    cat["version"] = new_version()
    json.dump(cat, open(eco, "w"), ensure_ascii=False, indent=1)
    print(f"applied {n} changes, version {cat['version']}")
    for b in bad: print("SKIPPED", b)
    sys.exit(1 if bad else 0)

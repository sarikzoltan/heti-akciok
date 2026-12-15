# -*- coding: utf-8 -*-
"""A muller_flyer.js kimenetéből (JSON: {"items": [...], "deals": [...], "pdfs": [...]})
elkészíti a site/manual/muller.json fájlt.

Használat:  python3 scripts/muller_build.py parser_kimenet.json
"""
import datetime, importlib.util, json, os, re, sys
from zoneinfo import ZoneInfo

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
spec = importlib.util.spec_from_file_location("collect", os.path.join(ROOT, "scripts", "collect.py"))
collect = importlib.util.module_from_spec(spec); spec.loader.exec_module(collect)

SEC = {"NATURSHOP": "drog", "ARC": "drog", "SZÁJ": "drog", "HIGI": "drog", "HAJ": "drog", "EGÉSZ": "drog",
       "PARFÜM": "drog", "A PARFÜM": "drog", "ÁLLAT": "egyeb", "HÁZTART": "vegy"}
# nem élelmiszer / drogéria jellegű tételek kihagyása
DROP = re.compile(r"edénykészlet|darts|rizsfőző|robotgép|kávéfőző|serpenyő|lábas|bőrönd|porszívó|hajszárító|játék|lego|plüss|"
                  r"kés(készlet)?\b|vasaló|mikrohullám|turmix|grill|lámpa|hangszóró|fülhallgató", re.I)
FIX = [(r"^(PURINA|WHISKAS|SHEBA|FELIX|MIAMOR|DREAMIES|PEDIGREE)", "egyeb"), (r"^(HIPP|BEBIVITA|LANSINOH|PAMPERS)", "drog"),
       (r"csokolád|keksz|gumicukor|rágógumi|praliné|bonbon|datolya|mackó", "edes"), (r"aperitif|likőr|bitter", "ital")]


def unit_price(u):
    if not u: return None
    m = re.search(r"([\d.]+(?:,\d+)?)(?:\s*Ft)?\s*(?:[–-]\s*[\d.,]+\s*)?Ft\s*/\s*1?\s*(g|ml|kg|l|db|m)\b", u)
    if not m: return None
    v = float(m[1].replace(".", "").replace(",", ".")); un = m[2]
    if un in ("g", "ml"): v *= 1000; un = {"g": "kg", "ml": "l"}[un]
    return f"{round(v):,}".replace(",", " ") + f" Ft/{un}"


def main(path):
    raw = json.load(open(path, encoding="utf-8"))
    today = datetime.datetime.now(ZoneInfo("Europe/Budapest")).date().isoformat()
    items, seen = [], set()
    for d in raw["items"]:
        n = re.sub(r"\s+", " ", d["n"]).strip(" ,.")
        if not n or not d.get("p") or DROP.search(n): continue
        key = (n.lower(), d.get("q"), d["p"])
        if key in seen: continue
        seen.add(key)
        sec = (d.get("sec") or "").upper()
        cat = next((v for k, v in SEC.items() if sec.startswith(k)), None) or collect.guess_cat(n)
        for rx, c in FIX:
            if re.search(rx, n, re.I): cat = c; break
        if sec.startswith("BABÁ") and cat == "alap": cat = "drog"
        x = {"n": n, "q": d.get("q") or "", "p": int(d["p"]), "c": cat, "vf": d.get("vf"), "vt": d.get("vt")}
        if d.get("o") and d["o"] > d["p"]: x["o"] = int(d["o"])
        up = unit_price(d.get("u"))
        if up: x["up"] = up
        if d.get("k"): x["k"] = d["k"]
        if d.get("src"): x["src"] = d["src"]
        items.append(x)
    deals, dseen = [], set()
    for d in raw.get("deals") or []:
        t = re.sub(r"\s+", " ", d["t"]).replace(" ,", ",").strip()
        t = re.sub(r"\s*-\s*re\b", "-re", t)
        if t.lower() in dseen: continue
        dseen.add(t.lower())
        deals.append({"t": t, "vf": d.get("vf"), "vt": d.get("vt")})
    srcs = [x.get("src") for x in items if x.get("src")]
    main_src = max(set(srcs), key=srcs.count) if srcs else None
    for x in items:
        if x.get("src") == main_src: x.pop("src", None)
    doc = {"store": "muller", "updated": today,
           "source": "Müller prospektusok (mueller.co.hu/prospektusok): " + ", ".join(raw.get("pdfs") or []),
           "note": "A mueller.co.hu robotvédelme miatt a böngészőben kiolvasva, kézzel rögzítve.",
           **({"src": main_src} if main_src else {}), "items": items, "deals": deals}
    out = os.path.join(ROOT, "site", "manual", "muller.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    from collections import Counter
    print(f"{len(items)} termék, {len(deals)} kedvezmény -> {out}")
    print(Counter(x["c"] for x in items))
    print("érvényesség:", sorted({(x["vf"], x["vt"]) for x in items}))


if __name__ == "__main__":
    main(sys.argv[1])

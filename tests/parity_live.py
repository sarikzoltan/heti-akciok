# -*- coding: utf-8 -*-
"""Valós adaton (site/data.json) összeveti a Python és az oldal (JS) találatait sok kereséssel.
Futtatás: python3 tests/parity_live.py   (node kell hozzá)"""
import json, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import watch as w
TERMS = [("kávé", {}), ("szemes kávé", {"max": 6000}), ("tej", {"excl": ["csokoládé", "kávé", "kakaó"]}), ("Lenor | Silan | Coccolino", {}),
         ('"Milka tejcsokoládé"', {}), ("csirkemell", {"stores": ["lidl", "aldi", "penny"]}), ("sör", {"minpct": 30}), ("pelenka", {}),
         ("mosókapszula | mosógél", {"max": 5000}), ("vaj", {"excl": ["vajkrém", "mogyoróvaj"]}), ("tojás", {"stores": ["metro"]}), ("cola", {}),
         ("pezsgő príma", {}), ("öblítő", {"stores": ["muller", "dm", "ross"]}), ("banán", {}), ("toalettpapír", {"minpct": 20}), ("", {})]
items = w.load_items(os.path.join(ROOT, "site", "data.json"))
py = []
for t, o in TERMS:
    r = w.make_rule(t, o.get("max"), o.get("minpct"), o.get("stores", []), o.get("excl", []))
    py.append(sorted(w.key(d) for d in items if w.match(r, d)))
html = open(os.path.join(ROOT, "site", "index.html"), encoding="utf-8").read()
core = html.split("/*WATCH-CORE*/", 1)[1].split("/*/WATCH-CORE*/", 1)[0]
js = core + r"""
const fs=require('fs');const [items,terms]=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
const key=d=>['s','n','q','p','vf'].map(x=>d[x]==null||d[x]===''?'':String(d[x])).join('|');
console.log(JSON.stringify(terms.map(([t,o])=>{const r=wMakeRule(t,o.max,o.minpct,o.stores||[],o.excl||[]);return items.filter(d=>wMatch(r,d)).map(key).sort()})));"""
with tempfile.TemporaryDirectory() as td:
    open(os.path.join(td, "a.json"), "w", encoding="utf-8").write(json.dumps([items, TERMS], ensure_ascii=False))
    open(os.path.join(td, "c.js"), "w", encoding="utf-8").write(js)
    out = subprocess.run(["node", os.path.join(td, "c.js"), os.path.join(td, "a.json")], capture_output=True, text=True, check=True).stdout
jsr = json.loads(out)
bad = 0
for (t, o), a, b in zip(TERMS, py, jsr):
    a2, b2 = sorted(a), sorted(b)
    flag = "OK " if a2 == b2 else "ELTÉR"
    if a2 != b2: bad += 1
    print(f"{flag} {t!r:32} {o}  python={len(a)} js={len(b)}")
    if a2 != b2:
        print("   csak python:", sorted(set(a) - set(b))[:5]); print("   csak js:", sorted(set(b) - set(a))[:5])
print(f"{len(items)} ajánlat, {len(TERMS)} keresés, {bad} eltérés")
sys.exit(1 if bad else 0)

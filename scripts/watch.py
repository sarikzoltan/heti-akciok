# -*- coding: utf-8 -*-
"""Figyelőlista: a "Figyelés: ..." című nyitott GitHub-issue-k alapján
megkeresi az aznapi akciók között a találatokat, és az új találatokat
hozzászólásként írja be az issue-ba. A GitHub erről e-mailt küld.

Az issue címe a keresett szó(k): "Figyelés: kávé szemes".
Az issue szövegében (nem kötelező), soronként:
  max ár: 3000
  boltok: lidl, aldi, penny
  kizár: kapszula, párna
"""
import json, os, re, sys, unicodedata
import requests

SITE = "https://sarikzoltan.github.io/heti-akciok/"
DATA = os.path.join(os.path.dirname(__file__), "..", "site", "data.json")
REPO = os.environ.get("GITHUB_REPOSITORY", "sarikzoltan/heti-akciok")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
API = "https://api.github.com/repos/" + REPO
H = {"Authorization": "Bearer " + TOKEN, "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
BOT = "github-actions[bot]"
OWNER = REPO.split("/")[0].lower()  # csak a repó tulajdonosának figyelései számítanak
MARK = re.compile(r"<!-- figyelo:(\[.*?\]) -->", re.S)
STORES = {"lidl": "Lidl", "aldi": "Aldi", "penny": "Penny", "metro": "METRO", "prima": "Príma", "spar": "Spar",
          "tesco": "Tesco", "auchan": "Auchan", "ross": "Rossmann", "dm": "dm", "muller": "Müller"}
MAX_ROWS = 25


def fold(t):
    t = unicodedata.normalize("NFD", str(t).lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def ft(n):
    return f"{int(round(n)):,}".replace(",", "\u00a0") + "\u00a0Ft"


def hu_date(iso):
    if not iso: return ""
    m = re.match(r"\d{4}-(\d\d)-(\d\d)", iso)
    return f"{int(m[1])}.{int(m[2])}." if m else iso


def store_key(word):
    w = fold(word).strip()
    for k, n in STORES.items():
        if w in (k, fold(n)) or (len(w) >= 3 and fold(n).startswith(w)):
            return k
    return None


def parse(issue):
    term = re.sub(r"^\s*figyel[eé]s\s*:\s*", "", issue["title"], flags=re.I).strip()
    rule = {"term": term, "words": fold(term).split(), "max": None, "stores": set(), "excl": []}
    for line in (issue.get("body") or "").splitlines():
        m = re.match(r"\s*([^:]+):\s*(.*)$", line)
        if not m: continue
        key, val = fold(m[1]).strip(), m[2].strip()
        if not val: continue
        if key.startswith("max"):
            d = re.sub(r"[^\d]", "", val)
            if d: rule["max"] = int(d)
        elif key.startswith("bolt"):
            rule["stores"] = {k for k in (store_key(x) for x in re.split(r"[,;]", val)) if k}
        elif key.startswith("kizar") or key.startswith("nem"):
            rule["excl"] = [fold(x).strip() for x in re.split(r"[,;]", val) if x.strip()]
    return rule


def matches(rule, items):
    out = []
    for d in items:
        hay = fold(f"{d['n']} {d.get('q') or ''} {STORES.get(d['s'], d['s'])}")
        toks = re.findall(r"\w+", hay)
        has = lambda w: any(t.startswith(w) for t in toks) if " " not in w else w in hay
        if not rule["words"] or not all(has(w) for w in rule["words"]): continue
        if any(x and has(x) for x in rule["excl"]): continue
        if rule["stores"] and d["s"] not in rule["stores"]: continue
        if rule["max"] and d["p"] and d["p"] > rule["max"]: continue
        out.append(d)
    out.sort(key=lambda d: (d.get("next", False), d.get("deal", False), d["p"] or 0))
    return out


def key(d):
    return "|".join(str(d.get(x) or "") for x in ("s", "n", "q", "p", "vf"))


def row(d):
    if d.get("deal"):
        when = f"–{hu_date(d.get('vt'))}" if d.get("vt") else ""
        m = re.match(r"(\d+)%\s*kedvezmény\s*(.*)", d["n"])
        pct, what = (f"**−{m[1]}%**", m[2]) if m else ("**akció**", d["n"])
        return f"| {STORES.get(d['s'], d['s'])} | {what.replace('|', '/')} | {pct} | {when} |  |"
    name = d["n"] + (f" ({d['q']})" if d.get("q") else "")
    old = f"~~{ft(d['o'])}~~ " if d.get("o") else ""
    pct = f" (−{round((1 - d['p'] / d['o']) * 100)}%)" if d.get("o") else ""
    when = (f"{hu_date(d.get('vf'))}–{hu_date(d.get('vt'))}" if d.get("vf") else f"–{hu_date(d.get('vt'))}") if d.get("vt") else ""
    if d.get("next"): when = "**később:** " + when
    cond = d.get("k") or ""
    cell = lambda s: str(s).replace("|", "/").replace("\n", " ")
    return f"| {STORES.get(d['s'], d['s'])} | {cell(name)} | {old}**{ft(d['p'])}**{pct} | {cell(when)} | {cell(cond)} |"


def gh(method, url, **kw):
    r = requests.request(method, url, headers=H, timeout=30, **kw)
    if r.status_code >= 300:
        print(f"GitHub {method} {url}: {r.status_code} {r.text[:300]}", file=sys.stderr)
        r.raise_for_status()
    return r


def main():
    if not TOKEN:
        sys.exit("Nincs GITHUB_TOKEN")
    with open(DATA, encoding="utf-8") as f:
        data = json.load(f)
    items = data["items"]
    # márkaszintű százalékos kedvezmények (pl. Müller): árnélküli "tételek"
    for s, st in ((data.get("meta") or {}).get("status") or {}).items():
        for x in (st or {}).get("deals") or []:
            items.append({"s": s, "n": x["t"], "q": "", "p": None, "vf": x.get("vf"), "vt": x.get("vt"), "deal": True})
    issues = [i for i in gh("GET", API + "/issues", params={"state": "open", "per_page": 100}).json()
              if "pull_request" not in i and i["user"]["login"].lower() == OWNER and re.match(r"\s*figyel[eé]s\s*:", i["title"], re.I)]
    print(f"{len(issues)} figyelés")
    for iss in issues:
        rule = parse(iss)
        if not rule["words"]: continue
        seen, had_bot = set(), False
        page = 1
        while True:
            cs = gh("GET", f"{API}/issues/{iss['number']}/comments", params={"per_page": 100, "page": page}).json()
            for c in cs:
                if c["user"]["login"] == BOT:
                    had_bot = True
                    for m in MARK.finditer(c["body"] or ""):
                        try: seen.update(json.loads(m[1]))
                        except ValueError: pass
            if len(cs) < 100: break
            page += 1
        found = matches(rule, items)
        new = [d for d in found if key(d) not in seen]
        print(f"#{iss['number']} „{rule['term']}”: {len(found)} találat, {len(new)} új")
        if not new and had_bot: continue
        url = SITE + "#q=" + requests.utils.quote(rule["term"])
        filt = []
        if rule["max"]: filt.append(f"legfeljebb {ft(rule['max'])}")
        if rule["stores"]: filt.append("boltok: " + ", ".join(STORES[s] for s in sorted(rule["stores"])))
        if rule["excl"]: filt.append("kizárva: " + ", ".join(rule["excl"]))
        filt = f" ({'; '.join(filt)})" if filt else ""
        if new:
            lines = [f"**{len(new)} új akciós találat** erre: „{rule['term']}”{filt}", "",
                     "| Bolt | Termék | Ár | Érvényes | Feltétel |", "|---|---|---|---|---|"]
            lines += [row(d) for d in new[:MAX_ROWS]]
            if len(new) > MAX_ROWS: lines.append(f"\n…és még {len(new) - MAX_ROWS} további.")
            lines.append(f"\n[Összes találat az oldalon]({url})")
        else:
            lines = [f"A figyelés be van állítva erre: „{rule['term']}”{filt}.",
                     "Most nincs akciós találat; ha lesz, itt jelzem (és a GitHub e-mailt küld róla).",
                     "", "A figyelés leállításához zárd le ezt az issue-t."]
        lines.append(f"<!-- figyelo:{json.dumps([key(d) for d in new], ensure_ascii=False)} -->")
        gh("POST", f"{API}/issues/{iss['number']}/comments", json={"body": "\n".join(lines)})


if __name__ == "__main__":
    main()

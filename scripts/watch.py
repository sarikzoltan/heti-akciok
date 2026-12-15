# -*- coding: utf-8 -*-
"""Figyelőlista (e-mailes értesítés).

Minden nyitott, a repó tulajdonosa által nyitott "Figyelés: ..." című GitHub-issue egy figyelés.
A program a napi adatok (site/data.json) között megkeresi a találatokat, és hozzászólásként
beírja őket az issue-ba; a GitHub erről e-mailt küld a tulajdonosnak.

A cím a keresett kifejezés:
  "Figyelés: szemes kávé"            -> mindkét szó (szókezdetre) szerepeljen
  "Figyelés: Lenor | Silan"          -> bármelyik változat (VAGY)
  'Figyelés: "Milka tejcsokoládé"'   -> idézőjelben: pontos kifejezés
Az issue szövegében (az űrlap mezői, vagy "kulcs: érték" sorok), mind elhagyható:
  Max ár: 3000            Min. kedvezmény: 25
  Boltok: lidl, aldi      Kizárt szavak: kapszula, "instant kávé"

Futási módok:
  - napi (ISSUE_NUMBER nélkül): minden figyelésnél csak az ÚJ találatokat írja be
    (új termék, új akciós időszak, vagy olcsóbb lett);
  - esemény (ISSUE_NUMBER=<szám>): az adott figyelésnél visszaigazolást ír
    a beállításokkal és a jelenlegi találatokkal (nyitáskor, szerkesztéskor, újranyitáskor).
Ugyanez a szabály fut az oldalon is (site/index.html, WATCH-CORE blokk); a tests/ mappa
közös esetei ellenőrzik, hogy a kettő ugyanazt találja.
"""
import json, os, re, sys, unicodedata
from urllib.parse import quote

SITE = "https://sarikzoltan.github.io/heti-akciok/"
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site", "data.json")
REPO = os.environ.get("GITHUB_REPOSITORY", "sarikzoltan/heti-akciok")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
API = "https://api.github.com/repos/" + REPO
BOT = "github-actions[bot]"
OWNER = REPO.split("/")[0].lower()  # csak a repó tulajdonosának figyelései számítanak
MARK = re.compile(r"<!-- figyelo:(\[.*?\]) -->", re.S)
TITLE = re.compile(r"^\s*figyel[eé]s\s*:\s*", re.I)
STORES = {"lidl": "Lidl", "aldi": "Aldi", "penny": "Penny", "metro": "METRO", "prima": "Príma", "spar": "Spar",
          "tesco": "Tesco", "auchan": "Auchan", "ross": "Rossmann", "dm": "dm", "muller": "Müller"}
MAX_ROWS = 25


# ---------- közös szabály (ugyanez JS-ben: site/index.html, WATCH-CORE) ----------
def fold(t):
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def tokens(hay):
    return re.findall(r"[^\W_]+", hay)


def has(hay, toks, x):
    """x: egy szó (szókezdetre illeszt) vagy szóközös kifejezés (pontos részszöveg)."""
    return x in hay if " " in x else any(t.startswith(x) for t in toks)


def parse_term(term):
    """'a b | "c d" e' -> [{'w': ['a','b'], 'ph': []}, {'w': ['e'], 'ph': ['c d']}]"""
    alts = []
    for part in str(term or "").split("|"):
        ph = []
        def grab(m):
            p = re.sub(r"\s+", " ", fold(m.group(1))).strip()
            if p: ph.append(p)
            return " "
        rest = re.sub(r'["„”“]([^"„”“]+)["„”“]', grab, part)
        w = [x for x in re.split(r"[\s,;]+", fold(rest)) if x]
        if w or ph: alts.append({"w": w, "ph": ph})
    return alts


def store_key(word):
    w = fold(word).strip()
    if not w: return None
    for k, n in STORES.items():
        if w in (k, fold(n)) or (len(w) >= 3 and fold(n).startswith(w)):
            return k
    return None


def num(v):
    d = re.sub(r"[^\d]", "", str(v or ""))
    return int(d) if d else None


def make_rule(term, max_ar=None, min_pct=None, stores=(), excl=()):
    ex = [re.sub(r"\s+", " ", fold(str(x)).strip().strip('"„”“').strip()) for x in excl]
    return {"term": str(term or "").strip(), "alts": parse_term(term), "max": max_ar or None, "minpct": min_pct or None,
            "stores": sorted({s for s in stores if s}), "excl": [x for x in ex if x]}


def pct_of(d):
    if d.get("o") and d.get("p"): return int((1 - d["p"] / d["o"]) * 100 + 0.5)  # mint a JS Math.round
    m = re.match(r"\s*(\d+)\s*%", d.get("n") or "") if d.get("deal") else None
    return int(m[1]) if m else 0


def hay_of(d):
    return fold(f"{d.get('n') or ''} {d.get('q') or ''} {STORES.get(d.get('s'), d.get('s') or '')}")


def match(rule, d):
    if not rule["alts"]: return False
    if rule["stores"] and d.get("s") not in rule["stores"]: return False
    if rule["max"] and d.get("p") and d["p"] > rule["max"]: return False
    if rule["minpct"] and pct_of(d) < rule["minpct"]: return False
    hay = hay_of(d); toks = tokens(hay)
    if not any(all(has(hay, toks, w) for w in a["w"]) and all(p in hay for p in a["ph"]) for a in rule["alts"]): return False
    if any(has(hay, toks, x) for x in rule["excl"]): return False
    return True
# ---------- /közös szabály ----------


def body_fields(body):
    """Az issue szövege -> {kulcs: érték}. Kezeli az issue-űrlapot (### Fejléc + érték)
    és a régi "kulcs: érték" sorokat is."""
    out, cur = {}, None
    for raw in (body or "").splitlines():
        line = raw.strip()
        if line.startswith("### "):
            cur = fold(line[4:]).strip(); continue
        if cur is not None:
            if not line: continue
            if line != "_No response_": out.setdefault(cur, line)
            cur = None; continue
        m = re.match(r"([^:]{2,30}):\s*(.*)$", line)
        if m and m[2].strip(): out.setdefault(fold(m[1]).strip(), m[2].strip())
    return out


def parse(issue):
    term = TITLE.sub("", issue.get("title") or "").strip()
    f = body_fields(issue.get("body"))
    get = lambda *keys: next((v for k, v in f.items() if any(k.startswith(x) for x in keys)), "")
    stores = [store_key(x) for x in re.split(r"[,;\s]+", get("bolt")) if x.strip()]
    excl = [x.strip() for x in re.findall(r'["„“][^"„”“]+["”“]|[^,;]+', get("kizar", "nem kell")) if x.strip()]
    return make_rule(term, num(get("max")), num(get("min")), stores, excl)


def matches(rule, items):
    out = [d for d in items if match(rule, d)]
    out.sort(key=lambda d: (bool(d.get("next")), bool(d.get("deal")), d.get("p") or 0))
    return out


def key(d):
    return "|".join(str(d.get(x) or "") for x in ("s", "n", "q", "p", "vf"))


def ft(n):
    return f"{int(round(n)):,}".replace(",", "\u00a0") + "\u00a0Ft"


def hu_date(iso):
    if not iso: return ""
    m = re.match(r"\d{4}-(\d\d)-(\d\d)", iso)
    return f"{int(m[1])}.{int(m[2])}." if m else iso


def cell(s):
    return str(s or "").replace("|", "/").replace("\n", " ").strip()


def row(d, before=None):
    store = STORES.get(d["s"], d["s"])
    when = (f"{hu_date(d.get('vf'))}–{hu_date(d.get('vt'))}" if d.get("vf") else f"–{hu_date(d.get('vt'))}") if d.get("vt") else ""
    if d.get("next"): when = "**később:** " + when
    if d.get("deal"):
        m = re.match(r"(\d+)%\s*kedvezmény\s*(.*)", d["n"])
        pct, what = (f"**−{m[1]}%**", m[2]) if m else ("**akció**", d["n"])
        return f"| {store} | {cell(what)} | {pct} | {cell(when)} |  |"
    name = d["n"] + (f" ({d['q']})" if d.get("q") else "")
    old = f"~~{ft(d['o'])}~~ " if d.get("o") else ""
    pct = f" (−{pct_of(d)}%)" if d.get("o") else ""
    drop = f" ↓ korábban {ft(before)}" if before else ""
    return f"| {store} | {cell(name)} | {old}**{ft(d['p'])}**{pct}{drop} | {cell(when)} | {cell(d.get('k'))} |"


def describe(rule):
    alts = [" + ".join(a["w"] + [f'"{p}"' for p in a["ph"]]) for a in rule["alts"]]
    parts = [("„" + "” vagy „".join(alts) + "”") if alts else "–"]
    if rule["max"]: parts.append(f"legfeljebb {ft(rule['max'])}")
    if rule["minpct"]: parts.append(f"legalább {rule['minpct']}% kedvezmény")
    parts.append("boltok: " + (", ".join(STORES[s] for s in rule["stores"]) if rule["stores"] else "mind"))
    if rule["excl"]: parts.append("kizárva: " + ", ".join(rule["excl"]))
    return "; ".join(parts)


def table(rows_md, total):
    lines = ["| Bolt | Termék | Ár | Érvényes | Feltétel |", "|---|---|---|---|---|"] + rows_md[:MAX_ROWS]
    if total > MAX_ROWS: lines.append(f"\n…és még {total - MAX_ROWS} további (a link alatt az összes).")
    return lines


def compose(rule, found, seen, mode):
    """mode: 'confirm' (nyitás/szerkesztés/első futás) vagy 'daily'.
    Visszaad: (hozzászólás szövege vagy None, a megjelölt kulcsok)."""
    url = SITE + "#figyeles=" + quote(rule["term"])
    seen_price = {}
    for k in seen:
        p = k.split("|")
        if len(p) >= 5 and p[3].isdigit():
            kk = "|".join(p[:3]); seen_price[kk] = min(seen_price.get(kk, 10**9), int(p[3]))
    new = []
    for d in found:
        if key(d) in seen: continue
        b = seen_price.get("|".join(str(d.get(x) or "") for x in ("s", "n", "q")))
        new.append((d, b if (b and d.get("p") and d["p"] < b) else None))
    if mode == "daily" and not new: return None, []
    if mode == "confirm":
        body = [f"✅ **A figyelés be van állítva.** Feltételek: {describe(rule)}", ""]
        if found:
            body += [f"Most **{len(found)} találat** van. Ezeket már nem küldöm el újra: minden reggel csak azt jelzem, "
                     "ami újonnan jelenik meg, új akciós időszakot kap, vagy olcsóbb lesz.", ""]
            body += table([row(d) for d in found], len(found))
        else:
            body += ["Most nincs találat. Amint valamelyik boltban akciós lesz, itt jelzem, és a GitHub e-mailt küld róla."]
        keys = [key(d) for d in found]
    else:
        cheaper = sum(1 for _, b in new if b)
        title = f"🔔 **{len(new)} új akciós találat**" + (f" (ebből {cheaper} olcsóbb lett)" if cheaper else "")
        body = [f"{title} – {describe(rule)}", ""] + table([row(d, b) for d, b in new], len(new))
        keys = [key(d) for d, _ in new]
    body += ["", f"[Összes találat az oldalon]({url}) · A feltételek az issue szerkesztésével módosíthatók; "
             "a figyelés leállításához zárd le az issue-t.",
             f"<!-- figyelo:{json.dumps(keys, ensure_ascii=False)} -->"]
    return "\n".join(body), keys


def load_items(path=DATA):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    items = list(data.get("items") or [])
    # márkaszintű százalékos kedvezmények (pl. Müller): ár nélküli "tételek"
    for s, st in ((data.get("meta") or {}).get("status") or {}).items():
        for x in (st or {}).get("deals") or []:
            items.append({"s": s, "n": x["t"], "q": "", "p": None, "vf": x.get("vf"), "vt": x.get("vt"), "deal": True})
    return items


def is_watch(i):
    return ("pull_request" not in i and (i.get("user") or {}).get("login", "").lower() == OWNER
            and bool(TITLE.match(i.get("title") or "")) and (i.get("state") or "open") == "open")


def run(items, issues, history, post, event_issue=None):
    """A lényegi logika, GitHub nélkül is tesztelhető.
    history(number) -> (korábban jelzett kulcsok halmaza, volt-e már bot-hozzászólás)
    post(number, szöveg) -> elküldi a hozzászólást. Visszaadja a kiküldött hozzászólásokat."""
    sent = []
    for iss in issues:
        if not is_watch(iss): continue
        if event_issue is not None and iss["number"] != event_issue: continue
        rule = parse(iss)
        found = matches(rule, items)
        seen, had_bot = history(iss["number"])
        mode = "confirm" if (event_issue is not None or not had_bot) else "daily"
        text, _ = compose(rule, found, seen if mode == "daily" else set(), mode)
        print(f"#{iss['number']} „{rule['term']}”: {len(found)} találat, mód: {mode}, {'hozzászólás' if text else 'nincs új'}")
        if text:
            post(iss["number"], text); sent.append((iss["number"], text))
    return sent


# ---------- GitHub ----------
def gh(method, url, **kw):
    import requests
    h = {"Authorization": "Bearer " + TOKEN, "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    for attempt in range(3):
        r = requests.request(method, url, headers=h, timeout=30, **kw)
        if r.status_code < 500: break
    if r.status_code >= 300:
        print(f"GitHub {method} {url}: {r.status_code} {r.text[:300]}", file=sys.stderr)
        r.raise_for_status()
    return r


def gh_history(number):
    seen, had_bot, page = set(), False, 1
    while True:
        cs = gh("GET", f"{API}/issues/{number}/comments", params={"per_page": 100, "page": page}).json()
        for c in cs:
            if (c.get("user") or {}).get("login") == BOT:
                had_bot = True
                for m in MARK.finditer(c.get("body") or ""):
                    try: seen.update(json.loads(m[1]))
                    except ValueError: pass
        if len(cs) < 100: return seen, had_bot
        page += 1


def main():
    if not TOKEN:
        sys.exit("Nincs GITHUB_TOKEN")
    items = load_items()
    ev = os.environ.get("ISSUE_NUMBER")
    if ev:
        issues = [gh("GET", f"{API}/issues/{ev}").json()]
    else:
        issues, page = [], 1
        while True:
            batch = gh("GET", API + "/issues", params={"state": "open", "per_page": 100, "page": page}).json()
            issues += batch
            if len(batch) < 100: break
            page += 1
    print(f"{sum(1 for i in issues if is_watch(i))} figyelés, {len(items)} ajánlat")
    post = lambda n, b: gh("POST", f"{API}/issues/{n}/comments", json={"body": b})
    run(items, issues, gh_history, post, int(ev) if ev else None)


if __name__ == "__main__":
    main()

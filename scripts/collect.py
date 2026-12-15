"""Heti akciók gyűjtése. GitHub Actions alatt fut, naponta.
Kimenet: site/data.json (ajánlatok) és site/status.json (forrásonkénti állapot).

Források:
  - Lidl:   www.lidl.hu/q/api/search (Étel & ital ajánlatok)
  - Aldi:   asl.api.aldi.hu/commerce/v3/product-search (promotionKey = dátum)
  - Penny:  www.penny.hu/api/product-discovery/categories/<heti-kategória>/products
  - GVH Árfigyelő (arfigyelo.gvh.hu/api): minden lánc akciós (DISCOUNTED) árai
  - Újság-linkek: Tesco, Spar, Auchan
"""
import datetime as dt
import json, os, re, sys, time, traceback
from zoneinfo import ZoneInfo
import requests

TZ = ZoneInfo("Europe/Budapest")
NOW = dt.datetime.now(TZ)
TODAY = NOW.date()
OUT = os.path.join(os.path.dirname(__file__), "..", "site")
DEBUG = os.environ.get("AKCIO_DEBUG") == "1"

S = requests.Session()
S.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Accept-Language": "hu-HU,hu;q=0.9",
    "Accept": "application/json, text/html;q=0.9, */*;q=0.8",
})

def get(url, **kw):
    for i in range(3):
        try:
            r = S.get(url, timeout=40, **kw)
            if r.status_code in (429, 500, 502, 503, 504) and i < 2:
                time.sleep(4 * (i + 1)); continue
            return r
        except requests.RequestException:
            if i == 2: raise
            time.sleep(3 * (i + 1))
    return r

def dbg(name, obj):
    if DEBUG:
        os.makedirs("out", exist_ok=True)
        with open(f"out/{name}.json", "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=1)

# ---------- kategóriák ----------
CATS = ["zold", "hus", "tej", "alap", "fagy", "edes", "ital", "vegy", "drog", "egyeb"]
RULES = [
    ("ital", r"fehérbor|vörösbor|rosébor|siller|\bbor\b|borok|pezsgő|prosecco|\bbrut\b|gyöngyözőbor|pálinka|whisk|vodka|\brum\b|\bgin\b|likőr|unicum|\bsör\b|sörök|cider|porto|metaxa|tokaji|aszú"),
    ("drog", r"fogkr|fogkef|sampon|tusf|tusol|dezod|szappan|arckrém|kézkrém|testkrém|bőrápol|nappali krém|éjszakai krém|szemkörny|testápol|borotv|pelenk|törlőkend|betét|tampon|zsebkend|kozmet|smink|rúzs|hajfest|parfüm|vitamin|étrend-kieg|higiénia|szépség|baba(?!piskóta)|popsi|fültisztító|vatta|szájvíz"),
    ("vegy", r"mosó|mosog|öblít|tisztít|wc|fertőtl|folt|vanish|persil|ariel|finish|somat|bref|domestos|toalettpapír|papírtörlő|kéztörlő|szalvéta|sütőpapír|alufólia|fólia|szemeteszsák|szivacs|gyertya|háztartás|zacskó|tabletta.*mosogat"),
    ("egyeb", r"kutya|macska|állateledel|whiskas|felix|pedigree|friskies|kisállat|madáreleség"),
    ("ital", r"\bsör\b|sörök|bor\b|borok|pezsgő|vodka|whisk|gin\b|rum\b|likőr|pálinka|unicum|üdítő|ásványvíz|víz\b|gyümölcslé|\blé\b|nektár|szörp|kávé|kapszula.*kávé|tea\b|teák|energiaital|ital|cola|tonic|kombucha"),
    ("edes", r"perec|pálcika|pirított magv|kesudió|földimogyoró|mogyoró|chips|ropi|tallér|nachos|popcorn"),
    ("hus", r"bacon|sonka|szalámi|kolbász|virsli|tarja|karaj|csülök|szalonna"),
    ("zold", r"zöldség|gyümölcs|alma|körte|banán|narancs|mandarin|klementin|citrom|grape|grép|kiwi|szőlő|avokádó|ananász|mangó|burgonya|krumpli|hagyma|paradicsom|paprika|uborka|répa|retek|káposzta|saláta|gomba|tök\b|cukkini|brokkoli|karfiol|spenót|datolyaszilva|pomelo|petrezselyem|zeller|cékla|fokhagyma|bogyós|áfonya(?!.*szárított)"),
    ("hus", r"hús|csirke|pulyka|sertés|marha|borjú|kacsa|liba|darált|karaj|tarja|comb|mell|szárny|oldalas|kolbász|szalámi|sonka|virsli|felvágott|szalonna|bacon|pástétom|májas|hurka|kocsonya|hal\b|halak|lazac|ponty|tonhal|hekk|garnéla|rák|csülök|füstölt|párizsi|gyöngytyúk"),
    ("tej", r"tej|sajt|joghurt|kefir|tejföl|túró|vaj\b|vajkrém|margarin|tejszín|főzőkrém|habtejszín|mascarpone|mozzarella|trappista|camembert|gouda|ementáli|puding|desszert.*tej|tojás|ivójoghurt|skyr|zabital|szójaital|növényi ital"),
    ("fagy", r"fagyasztott|mirelit|gyorsfagy|pizza|lasagne|készétel|leveles tészta|jégkrém|fagylalt|hasábburgonya|nuggets|rántott|panírozott|saláta.*majonéz|szendvicskrém"),
    ("edes", r"csoki|csokolád|bonbon|praliné|keksz|ostya|szelet|cukor(?!.*(kristály|porcukor|nádcukor))|cukorka|gumicukor|szaloncukor|nasi|chips|ropi|pattogatott|mogyoró|dió(?!.*darált)|mandula|kesudió|pisztácia|aszalt|datolya|bejgli|torta|sütemény|fánk|croissant|muffin|kakaó|nutella|mogyorókrém|müzli|zabpehely|gabonapehely|nápolyi|piskóta|marcipán|lekvár|méz\b"),
    ("alap", r"liszt|cukor|só\b|olaj|ecet|rizs|tészta|spagetti|makaróni|bab\b|lencse|konzerv|befőtt|ketchup|majonéz|mustár|szósz|fűszer|bors|paprika.*őrölt|leves|kenyér|zsemle|kifli|bagett|kalács|péksüt|pékáru|párna|pogácsa|vekni|cipó|tortilla|pirítós|élesztő|sütőpor|vanília|puding.*por|tortakrém|kenőkrém|püré|zsír"),
]
RULES = [(c, re.compile(p, re.I)) for c, p in RULES]

ARF_TOP = {"tejtermek_sajt_tojas": "tej", "hus_hal_felvagott": "hus", "zoldseg_gyumolcs": "zold", "pekaru": "alap",
           "tartos_elelmiszerek_italok": None, "specialis_etrend": None, "baba": "drog", "haztartas": "vegy",
           "szepseg_es_higienia": "drog"}

def guess_cat(name, hint=""):
    txt = f"{name} {hint}"
    for c, rx in RULES:
        if rx.search(txt):
            return c
    return "alap"

# ---------- segédek ----------
def num(x):
    try:
        return float(str(x).replace(" ", "").replace(" ", "").replace(",", "."))
    except Exception:
        return None

def ft_from_text(t):
    if not t: return None
    m = re.search(r"(\d[\d\s .]*)", str(t))
    return int(re.sub(r"\D", "", m.group(1))) if m else None

def item(store, name, qty, price, old=None, cat=None, unit="", cond="", vf=None, vt=None, src="", up=None):
    if not name or not price: return None
    price = round(price)
    old = round(old) if old and old > price * 1.005 else None
    return {"s": store, "n": re.sub(r"\s+", " ", name).strip(), "q": (qty or "").strip(), "p": price, "o": old,
            "c": cat or guess_cat(name), "u": unit, "k": cond, "vf": vf, "vt": vt, "src": src,
            **({"up": up} if up else {})}

status = {}
skipped = {}
partial = {}
aldi_cats = {}
ALDI_NONFOOD = re.compile(r"(?i)kényelem és divat|divat|textil|ruház|cipő|csizma|játék|barkács|kert|otthon|lakás|műszak|elektron|sport|autó|bútor|dekor|fürdőszoba|szabadidő|utazás|iroda|ajándék(?!.*élelm)|gyerekek részére|karácsonyi dísz")

def clean_up(t):
    if not t: return None
    t = str(t).replace("\u00a0", " ")
    m = re.match(r"\s*([\d\s]+)(?:,(\d+))?\s*Ft\s*/\s*1?\s*(\w+)", t)
    if not m: return t
    return f"{int(re.sub(r'[^0-9]', '', m.group(1)))} Ft/{m.group(3).lower()}"
def run(name, fn):
    t0 = time.time()
    try:
        res = [x for x in fn() if x]
        status[name] = {"ok": True, "count": len(res), "sec": round(time.time() - t0, 1)}
        print(f"[{name}] {len(res)} tétel", flush=True)
        return res
    except Exception as e:
        status[name] = {"ok": False, "error": f"{type(e).__name__}: {e}"[:300], "sec": round(time.time() - t0, 1)}
        print(f"[{name}] HIBA: {e}", flush=True); traceback.print_exc()
        return []

# ---------- Lidl ----------
def lidl():
    out, off, seen = [], 0, set()
    first = None
    while True:
        r = get("https://www.lidl.hu/q/api/search", params={"assortment": "HU", "locale": "hu_HU", "version": "v2.0.0",
                "category.id": "10068374", "fetchsize": 60, "offset": off})
        if r.status_code != 200 and out:
            partial["lidl"] = f"HTTP {r.status_code} a(z) {off}. tételnél"; break
        r.raise_for_status(); j = r.json()
        items = j.get("items") or []
        if first is None: first = items[:3]; dbg("lidl_sample", first)
        for it in items:
            d = ((it.get("gridbox") or {}).get("data")) or {}
            if d.get("category") and d.get("category") not in ("Food", "F+V", "Drogerie", "Drugstore", "Near Food", "Non-Food Drogerie"):
                skipped["lidl:" + str(d.get("category"))] = skipped.get("lidl:" + str(d.get("category")), 0) + 1
                continue
            pid = d.get("productId") or d.get("erpNumber") or d.get("fullTitle")
            if pid in seen: continue
            seen.add(pid)
            pr = d.get("price") or {}
            price = pr.get("price")
            old = pr.get("oldPrice") or ((pr.get("discount") or {}).get("deletedPrice"))
            cond = []
            lp = d.get("lidlPlus") or []
            if lp:
                lpp = (lp[0].get("price") or {}).get("price") if isinstance(lp[0], dict) else None
                if lpp and price and lpp < price:
                    old = old or price; price = lpp; cond.append("Lidl Plus ár")
            st = d.get("stockAvailability") or {}
            vf = vt = None
            for b in (st.get("badgeInfoV2") or []):
                if b.get("validFrom"): vf = dt.datetime.fromtimestamp(b["validFrom"], TZ).date().isoformat()
                if b.get("validUntil"): vt = dt.datetime.fromtimestamp(b["validUntil"], TZ).date().isoformat()
            qty = ((pr.get("packaging") or {}).get("text")) or ""
            for k_, attr in (("vf", "storeStartDate"), ("vt", "storeEndDate")):
                v_ = d.get(attr)
                if v_ and not locals()[k_]:
                    try:
                        val = dt.datetime.fromtimestamp(int(v_), TZ).date().isoformat() if str(v_).isdigit() else str(v_)[:10]
                        if k_ == "vf": vf = val
                        else: vt = val
                    except Exception: pass
            title = d.get("fullTitle") or d.get("title") or ""
            brand = (d.get("brand") or {}).get("name") if isinstance(d.get("brand"), dict) else ""
            name = title if not brand or brand.lower() in title.lower() else f"{brand} {title}"
            unit = ""
            if qty and re.fullmatch(r"(?i)\s*/?\s*(1\s*)?(kg|db|csomag|fürt|tálca)\s*", qty):
                unit, qty = "/" + re.sub(r"[^a-záéíóöőúüű]", "", qty.lower()), ""
            base = ((pr.get("basePrice") or {}).get("text")) or ""
            x = item("lidl", name, qty, price, old, unit=unit, cond=", ".join(cond), vf=vf, vt=vt, src="lidl.hu",
                     up=base or None)
            if x: out.append(x)
        off += len(items)
        if not items or off >= (j.get("numFound") or 0) or off > 3000: break
        time.sleep(0.4)
    return out

# ---------- Aldi ----------
def aldi():
    out, seen = [], set()
    keys = [(TODAY + dt.timedelta(days=d)) for d in range(-8, 8)]
    for k in keys:
        off = 0
        while True:
            r = get("https://asl.api.aldi.hu/commerce/v3/product-search", params={"currency": "HUF", "serviceType": "walk-in",
                    "limit": 60, "offset": off, "sort": "relevance", "servicePoint": "J065", "promotionKey": k.isoformat()})
            if r.status_code != 200: break
            j = r.json(); data = j.get("data") or []
            total = (((j.get("meta") or {}).get("pagination")) or {}).get("totalCount") or 0
            if off == 0 and data and k == keys[0]: dbg("aldi_sample", data[:2])
            for d in data:
                sku = d.get("sku")
                if sku in seen: continue
                seen.add(sku)
                p = d.get("price") or {}
                price = (p.get("amountRelevant") or p.get("amount") or 0) / 100
                old = ft_from_text(p.get("wasPriceDisplay"))
                cat = ((d.get("categories") or [{}])[0]).get("name", "")
                aldi_cats[cat] = aldi_cats.get(cat, 0) + 1
                if ALDI_NONFOOD.search(cat or "") or (not cat and ALDI_NONFOOD.search(d.get("name") or "")):
                    skipped["aldi:" + cat] = skipped.get("aldi:" + cat, 0) + 1
                    continue
                name = d.get("name") or ""
                brand = d.get("brandName") or ""
                if brand and brand.lower() not in name.lower() and len(brand) < 30: name = f"{brand.title()} {name}"
                qty = d.get("sellingSize") or ""
                name = re.sub(r",\s*" + re.escape(qty) + r"\s*$", "", name) if qty else name
                cond = []
                if p.get("bottleDeposit"): cond.append(f"+{int(p['bottleDeposit']/100)} Ft betétdíj")
                vt = (k + dt.timedelta(days=6 if k.weekday() == 3 else 5)).isoformat()
                x = item("aldi", name, qty, price, old, cat=guess_cat(name, cat), cond=", ".join(cond),
                         vf=k.isoformat(), vt=vt, src="aldi.hu", up=clean_up(p.get("comparisonDisplay")))
                if x: out.append(x)
            off += len(data)
            if not data or off >= total: break
            time.sleep(0.3)
        time.sleep(0.2)
    return out

# ---------- Penny ----------
def penny():
    html = get("https://www.penny.hu/ajanlatok").text
    slugs = sorted(set(re.findall(r"ajanlatok-\d{8}-koezoett(?=[\"\\-])", html)))
    slugs = sorted(set(s.rstrip("-") for s in slugs)) or ["oesszes-ajanlat-99000000"]
    out, seen = [], set()
    for slug in slugs:
        page = 0
        while True:
            r = get(f"https://www.penny.hu/api/product-discovery/categories/{slug}/products", params={"page": page, "pageSize": 100})
            if r.status_code != 200 and out:
                partial["penny"] = f"HTTP {r.status_code}"; break
            r.raise_for_status(); j = r.json(); res = j.get("results") or []
            if page == 0: dbg(f"penny_sample_{slug}", res[:3])
            for d in res:
                if d.get("sku") in seen: continue
                seen.add(d.get("sku"))
                if re.search(r"(?i)non-?food|textil|ruház|játék|barkács|kert", d.get("category") or ""):
                    skipped["penny:" + str(d.get("category"))] = skipped.get("penny:" + str(d.get("category")), 0) + 1
                    continue
                pr = d.get("price") or {}
                reg = (pr.get("regular") or {}).get("value")
                loy = (pr.get("loyalty") or {}).get("value")
                if not reg: continue
                price, old, cond = reg / 100, None, []
                tags = (pr.get("regular") or {}).get("tags") or []
                if isinstance(pr.get("crossed"), (int, float)) and pr["crossed"]:
                    old = pr["crossed"] / 100
                psq = (pr.get("loyalty") if loy and loy < reg else pr.get("regular") or {}) or {}
                bu = (pr.get("baseUnitShort") or "").lower().replace("lt", "l")
                up = f"{round(psq['perStandardizedQuantity']/100)} Ft/{bu}" if psq.get("perStandardizedQuantity") and bu and bu != "db" else None
                if loy and loy < reg:
                    old = old or price; price = loy / 100; cond.append("PENNY Kártyával")
                amount = d.get("amount") or ""
                qty = f"{amount} {d.get('volumeLabelShort') or ''}".strip() if amount else ""
                vf, vt = pr.get("validityStart"), pr.get("validityEnd")
                name = (d.get("name") or "").title() if (d.get("name") or "").isupper() else d.get("name")
                x = item("penny", name, qty, price, old, cat=guess_cat(name, d.get("category", "")), cond=", ".join(cond),
                         vf=vf, vt=vt, src="penny.hu", up=up)
                if x: out.append(x)
            page += 1
            if not res or page * 100 >= (j.get("total") or 0) or page > 30: break
            time.sleep(0.3)
    return out

# ---------- dm (Kiárusítás) ----------
def dm():
    out, seen = [], set()
    for page in range(0, 10):
        r = get("https://product-search.services.dmtech.com/hu/search/static",
                params={"pageSize": 60, "currentPage": page, "query": "*", "popularFacet": "Kiárusítás"})
        if r.status_code != 200:
            if out: partial["dm"] = f"HTTP {r.status_code}"; break
            r.raise_for_status()
        j = r.json(); prods = j.get("products") or []
        for x in prods:
            td = x.get("tileData") or {}
            if td.get("dan") in seen: continue
            seen.add(td.get("dan"))
            pr = ((td.get("price") or {}).get("price")) or {}
            price = ft_from_text((pr.get("current") or {}).get("value"))
            old = ft_from_text((pr.get("previous") or {}).get("value"))
            title = x.get("title") or ((td.get("title") or {}).get("tileHeadline")) or ""
            qty = ""
            m = re.search(r",\s*([\d.,]+\s*(?:g|kg|ml|l|db|darab|tekercs|lap))\s*$", title)
            if m: qty, title = m.group(1), title[:m.start()]
            brand = x.get("brandName") or ""
            name = f"{brand} {title}" if brand and brand.lower() not in title.lower() else title
            up = None
            ti = ((td.get("price") or {}).get("tileInfos") or [""])[0]
            m = re.search(r"\(([\d\s\u00a0]+)(?:,(\d+))?\s*Ft\s*/\s*1\s*(kg|l|ml|g|db)\)", ti)
            if m:
                v = int(re.sub(r"\D", "", m.group(1))) + (float("0." + m.group(2)) if m.group(2) else 0)
                u = m.group(3)
                if u == "ml": v, u = v * 1000, "l"
                if u == "g": v, u = v * 1000, "kg"
                up = f"{round(v)} Ft/{u}"
            x_ = item("dm", name, qty, price, old, cat=guess_cat(name), cond="kiárusítás, készlet erejéig", src="dm.hu", up=up)
            if x_: out.append(x_)
        if page >= (j.get("totalPages") or 1) - 1: break
        time.sleep(1.5)
    return out

# ---------- kézzel rögzített források (site/manual/*.json) ----------
# Olyan láncokhoz, amelyek oldala géppel nem érhető el (pl. a prima.hu tiltja a GitHub szervereit).
def manual():
    import glob
    out = []
    for fn in sorted(glob.glob(os.path.join(OUT, "manual", "*.json"))):
        with open(fn, encoding="utf-8") as f: doc = json.load(f)
        s = doc["store"]; live = 0
        for d in doc.get("items") or []:
            if d.get("vt") and d["vt"] < TODAY.isoformat(): continue
            x = item(s, d["n"], d.get("q", ""), d["p"], d.get("o"), cat=d.get("c") or guess_cat(d["n"]), unit=d.get("u", ""),
                     cond=d.get("k", ""), vf=d.get("vf"), vt=d.get("vt"), src=d.get("src") or doc.get("src") or "manual", up=d.get("up"))
            if x: out.append(x); live += 1
        deals = [x for x in doc.get("deals") or [] if not x.get("vt") or x["vt"] >= TODAY.isoformat()]
        status[s] = {"ok": True, "count": live, "manual": True, "updated": doc.get("updated"), "total": len(doc.get("items") or []),
                     **({"deals": deals} if deals else {})}
    return out

# ---------- METRO ----------
# Az ár a bruttó (ÁFA-s) akciós ár; mellé kiírjuk a nettót. A régi ár a nem akciós nettó polci ár ÁFÁ-val.
METRO_KEEP = re.compile(r"(?i)^élelmiszer|^ital|tisztít|higién|drog|kozmet|testápol|szépség|papír|mosó|mosogat|háztartási vegyi|vegyi|állateledel|baba")
metro_cats = {}
def metro():
    out, seen = [], set()
    base = "https://termekek.metro.hu"
    q = {"storeId": "00010", "language": "hu-HU", "country": "HU", "rows": 40, "onlySearchable": "true", "query": "*", "filter": "promotion:true"}
    page, pages = 1, 1
    while page <= pages and page <= 120:
        r = get(base + "/searchdiscover/articlesearch/search", params={**q, "page": page})
        if r.status_code != 200 and out:
            partial["metro"] = f"HTTP {r.status_code} a(z) {page}. oldalon"; page += 1; continue
        r.raise_for_status(); j = r.json()
        pages = j.get("totalPages") or 1
        ids = sorted({x[:-4] for x in (j.get("resultIds") or [])})
        for k in range(0, len(ids), 40):
            rb = get(base + "/evaluate.article.v1/betty-articles", params={"ids": ",".join(ids[k:k+40]), "country": "HU", "locale": "hu-HU", "storeIds": "00010", "details": "true"})
            if rb.status_code != 200: continue
            for aid, a in (rb.json().get("result") or {}).items():
                for vk, v in (a.get("variants") or {}).items():
                    for bk, b in (v.get("bundles") or {}).items():
                        key = f"{aid}{vk}{bk}"
                        if key in seen: continue
                        seen.add(key)
                        cpath = ((b.get("categories") or [{}])[0]).get("name", "") or ""
                        top = cpath.split(" / ")[0]
                        metro_cats[top] = metro_cats.get(top, 0) + 1
                        if not METRO_KEEP.search(cpath):
                            skipped["metro:" + top] = skipped.get("metro:" + top, 0) + 1
                            continue
                        stv = list((b.get("stores") or {}).values())
                        if not stv: continue
                        spi = stv[0].get("sellingPriceInfo") or {}
                        labels = spi.get("promotionLabels") or {}
                        if not labels: continue
                        gross, net, shelf = spi.get("grossPrice"), spi.get("netPrice"), spi.get("shelfPrice")
                        vat = spi.get("vatPercent") or 0.27
                        if not gross: continue
                        old = shelf * (1 + vat) if shelf and net and shelf > net * 1.005 else None
                        pr = next(iter(labels.values()))
                        def d_(x):
                            try: return dt.datetime.fromisoformat(x.replace("Z", "+00:00")).astimezone(TZ).date().isoformat()
                            except Exception: return None
                        vf, vt = d_(pr.get("start", "")), d_(pr.get("end", ""))
                        name = b.get("description") or ""
                        cont, cu = b.get("basePriceContent"), (b.get("basePriceContentMeasureUnit") or "").upper()
                        up = None
                        try:
                            c = float(cont)
                            if c > 0 and cu in ("KG", "L"): up = f"{round(gross / c)} Ft/{cu.lower()}"
                        except Exception: pass
                        cond = f"nettó {round(net):,} Ft".replace(",", " ") if net else ""
                        if b.get("isBuyMorePayLessArticle"): cond += ", több darabnál olcsóbb"
                        x = item("metro", name, "", gross, old, cat=guess_cat(name, cpath), cond=cond, vf=vf, vt=vt, src="metro.hu", up=up)
                        if x: out.append(x)
            time.sleep(0.3)
        page += 1
    return out

# ---------- GVH Árfigyelő ----------
CHAIN = {"aldi": "aldi", "auchan": "auchan", "lidl": "lidl", "penny": "penny", "spar": "spar", "tesco": "tesco",
         "dm": "dm", "müller": "muller", "mueller": "muller", "rossmann": "ross"}
def arfigyelo():
    cats = get("https://arfigyelo.gvh.hu/api/categories").json()["categories"]
    l2 = [(top["path"], n["id"]) for top in cats for n in top.get("categoryNodes", [])]
    out, seen = [], set()
    for top, cid in l2:
        off = 0
        while True:
            r = get(f"https://arfigyelo.gvh.hu/api/products-by-category/{cid}", params={"limit": 48, "offset": off, "order": "unitAmount_asc"})
            if r.status_code != 200: break
            j = r.json(); prods = j.get("products") or []
            for p in prods:
                for c in p.get("pricesOfChainStores") or []:
                    ch = CHAIN.get((c.get("name") or "").strip().lower())
                    if not ch: continue
                    types = {x.get("type"): x for x in c.get("prices") or []}
                    disc = types.get("DISCOUNTED") or types.get("LOYALTY") or types.get("LOYALTY_DISCOUNTED")
                    if not disc: continue
                    key = (ch, p.get("id"))
                    if key in seen: continue
                    seen.add(key)
                    norm = (types.get("NORMAL") or {}).get("amount")
                    cond = "kártyával" if "LOYALTY" in (disc.get("type") or "") else ""
                    if not disc.get("sameAmountEverywhere", True): cond = (cond + ", " if cond else "") + "boltonként eltérhet"
                    cat = ARF_TOP.get(top) or guess_cat(p.get("name", ""), p.get("categoryPath", ""))
                    unit = "/kg" if p.get("bulk") and p.get("unit") == "kg" else ""
                    up = f"{round(disc['unitAmount'])} Ft/{p.get('unit')}" if disc.get("unitAmount") and p.get("unit") and not unit else None
                    pk = p.get("packaging")
                    qty = ""
                    if pk and not p.get("bulk"):
                        v = num(pk)
                        u = p.get("unit") or ""
                        if v and u in ("kg", "l"):
                            qty = (f"{int(v*1000)} {'g' if u=='kg' else 'ml'}" if v < 1 else f"{str(v).rstrip('0').rstrip('.').replace('.',',')} {u}")
                    x = item(ch, p.get("name", ""), qty, disc.get("amount"), norm, cat=cat, unit=unit, cond=cond,
                             src="arfigyelo", up=up)
                    if x: out.append(x)
            off += len(prods)
            if not prods or off >= (j.get("count") or 0): break
            time.sleep(0.25)
        time.sleep(0.15)
    return out

# ---------- újság-linkek ----------
def flyer_links():
    links = {}
    try:
        h = get("https://www.tesco.hu/akciok/katalogusok").text
        for kind, path in re.findall(r'href="(/akciok/katalogusok/(hipermarket|szupermarket|katalogus)/[^"]+)"', h)[:0]:
            pass
        m = re.findall(r'/akciok/katalogusok/(hipermarket|szupermarket)/(tesco-ujsag-\d{4}-\d{2}-\d{2})', h)
        if m:
            latest = max(m, key=lambda x: x[1])
            links["tesco"] = f"https://www.tesco.hu/akciok/katalogusok/{latest[0]}/{latest[1]}/1"
    except Exception as e: print("tesco link", e)
    try:
        h = get("https://auchan.hu/katalogusok").text
        m = sorted(set(re.findall(r'https://reklamujsag\.auchan\.hu/online-katalogusok/\d{4}/[a-z0-9]+/[^"\'\s<>]*heti-hipermarket[^"\'\s<>]*', h)))
        if m: links["auchan"] = m[-1]
    except Exception as e: print("auchan link", e)
    try:
        r = get("https://szorolap.spar.hu/spar/")
        m = sorted(set(re.findall(r'/spar/(\d{6}-\d+-spar-szorolap[a-z\-]*)/', r.text)))
        if m: links["spar"] = f"https://szorolap.spar.hu/spar/{m[-1]}/"
    except Exception as e: print("spar link", e)
    links.setdefault("spar", "https://www.spar.hu/ajanlatok")
    links.setdefault("tesco", "https://www.tesco.hu/akciok/katalogusok")
    links.setdefault("auchan", "https://auchan.hu/katalogusok")
    links.update({"lidl": "https://www.lidl.hu/c/szorolap/s10013623", "aldi": "https://www.aldi.hu/ajanlatok",
                  "penny": "https://www.penny.hu/ajanlatok", "metro": "https://www.metro.hu/ajanlataink/katalogusok", "prima": "https://www.prima.hu/aktualis-ajanlataink/", "ross": "https://www.rossmann.hu", "dm": "https://www.dm.hu/search?query=*&popularFacet=Ki%C3%A1rus%C3%ADt%C3%A1s",
                  "muller": "https://www.mueller.co.hu/prospektusok/"})
    return links

# ---------- összefésülés ----------
def norm_name(n):
    return re.sub(r"[^a-z0-9áéíóöőúüű]", "", n.lower())

def main():
    os.makedirs(OUT, exist_ok=True)
    own = {}
    own["lidl"] = run("lidl", lidl)
    own["aldi"] = run("aldi", aldi)
    own["penny"] = run("penny", penny)
    own["metro"] = run("metro", metro)
    own["dm"] = run("dm", dm)
    man = manual()
    arf = run("arfigyelo", arfigyelo)
    # ha egy saját forrás ma kiesett, az előző napi, még érvényes ajánlatait használjuk
    prev = []
    try:
        with open(os.path.join(OUT, "data.json"), encoding="utf-8") as f: prev = json.load(f).get("items") or []
    except Exception: pass
    for s in own:
        if not own[s] and prev:
            old_items = [dict(i, k=(i.get("k") + ", " if i.get("k") else "") + "előző napi adat") for i in prev
                         if i.get("s") == s and i.get("src") != "arfigyelo" and (not i.get("vt") or i["vt"] >= TODAY.isoformat())]
            if old_items:
                own[s] = old_items
                status.setdefault(s, {})["fallback"] = len(old_items)
                print(f"[{s}] tartalék: {len(old_items)} előző napi tétel")
    for s, why in partial.items():
        status.setdefault(s, {})["partial"] = why
    items = list(man)
    for v in own.values(): items += v
    # Árfigyelő: azoknál a láncoknál, ahol a saját forrás működött, csak az ott hiányzó tételeket vesszük hozzá
    have = {s: {norm_name(i["n"])[:18] for i in own[s]} for s in own}
    for i in arf:
        if i["s"] in have and own[i["s"]] and norm_name(i["n"])[:18] in have[i["s"]]:
            continue
        items.append(i)
    # lejárt ajánlatok kiszűrése, a nem induló (következő heti) ajánlatok megjelölése
    keep = []
    for i in items:
        if i.get("vt") and i["vt"] < TODAY.isoformat(): continue
        i["next"] = bool(i.get("vf") and i["vf"] > TODAY.isoformat())
        keep.append(i)
    for n, i in enumerate(keep): i["id"] = f"d{n}"
    links = flyer_links()
    per = {}
    for i in keep: per[i["s"]] = per.get(i["s"], 0) + 1
    meta = {"generated": NOW.isoformat(timespec="minutes"), "today": TODAY.isoformat(), "count": len(keep),
            "perStore": per, "links": links, "status": status, "skipped": skipped, "aldiCats": aldi_cats, "metroCats": metro_cats}
    with open(os.path.join(OUT, "data.json"), "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "items": keep}, f, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(OUT, "status.json"), "w", encoding="utf-8") as f:
        json.dump(meta | {"items": None}, f, ensure_ascii=False, indent=1)
    print(json.dumps(meta, ensure_ascii=False, indent=1))
    if not keep:
        sys.exit("Nincs egyetlen ajánlat sem: a régi adat marad.")

if __name__ == "__main__":
    main()

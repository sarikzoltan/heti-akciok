import json, re, requests, io
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
     "Accept-Language": "hu-HU,hu;q=0.9,en;q=0.8"}
s = requests.Session(); s.headers.update(H)

def t(name, url, **kw):
    try:
        r = s.get(url, timeout=40, **kw)
        print(f"\n### {name}: {r.status_code} {r.headers.get('content-type','')} len={len(r.content)} final={r.url[:150]}")
        return r
    except Exception as e:
        print(f"\n### {name}: ERR {e!r}"); return None

# Árfigyelő
r = t("arfigyelo categories", "https://arfigyelo.gvh.hu/api/categories")
r = t("arfigyelo products", "https://arfigyelo.gvh.hu/api/products-by-category/2001?limit=48&offset=0&order=unitAmount_asc")
if r is not None and r.ok: print(json.dumps(r.json())[:400])
# Aldi
r = t("aldi search", "https://asl.api.aldi.hu/commerce/v3/product-search?currency=HUF&serviceType=walk-in&limit=60&offset=0&sort=relevance&servicePoint=J065&promotionKey=2026-12-03")
if r is not None and r.ok: j = r.json(); print(j["meta"]["pagination"]); print(json.dumps(j["data"][0])[:3000])
# Penny
r = t("penny api", "https://www.penny.hu/api/product-discovery/categories/oesszes-ajanlat-99000000/products?page=0&pageSize=3")
if r is not None and r.ok: print(json.dumps(r.json()["results"][0], ensure_ascii=False)[:2500])
r = t("penny ajanlatok html", "https://www.penny.hu/ajanlatok")
if r is not None: print(sorted(set(re.findall(r'ajanlatok-\d{8}-[a-z\-]+', r.text)))[:20])
# Lidl
r = t("lidl overview", "https://endpoints.leaflets.schwarz/v4/overview?client_locale=lidl/hu-HU")
if r is not None and r.ok:
    ov = r.json()
    fl = [f for c in ov.get("categories", []) for sc in c.get("subcategories", []) for f in sc.get("flyers", [])]
    for f in fl[:12]: print(" -", f.get("name"), f.get("title"), f.get("slug") or f.get("flyerJson"), f.get("startDate"), f.get("endDate"))
    akc = next((f for f in fl if "kcios" in (f.get("name","")+f.get("title","")+str(f.get("slug",""))).lower() or "ujsag" in str(f.get("slug",""))), fl[0] if fl else None)
    if akc:
        url = akc.get("flyerJson") or f"https://endpoints.leaflets.schwarz/v4/flyer?flyer_identifier={akc.get('slug')}&region_id=0&region_code=0"
        r2 = t("lidl flyer", url)
        if r2 is not None and r2.ok:
            fj = r2.json(); f = fj.get("flyer", fj)
            print("flyer keys:", list(f.keys()))
            prods = f.get("products") or {}
            print("products type", type(prods), len(prods))
            first = list(prods.values())[0] if isinstance(prods, dict) and prods else (prods[0] if prods else None)
            print(json.dumps(first, ensure_ascii=False)[:2500])
# Spar iPaper
r = t("spar ipaper", "https://szorolap.spar.hu/spar/261203-1-spar-szorolap/")
if r is not None: print(sorted(set(re.findall(r'https://cdn\.ipaper\.io/[^"\'\s<>]+', r.text)))[:10]); print(r.text[:1500])
r = t("spar ipaper pdf", "https://szorolap.spar.hu/spar/261203-1-spar-szorolap/GetPDF.ashx")
r = t("spar www", "https://www.spar.hu/ajanlatok")
# Auchan iPaper
r = t("auchan ipaper", "https://reklamujsag.auchan.hu/online-katalogusok/2026/tr49/2026-12-03-12-09-heti-hipermarket-ajanlataink/")
if r is not None: print(sorted(set(re.findall(r'https://cdn\.ipaper\.io/[^"\'\s<>]+', r.text)))[:10]); print(r.text[:1500])
r = t("auchan katalogusok", "https://auchan.hu/katalogusok")
if r is not None: print(sorted(set(re.findall(r'https://reklamujsag\.auchan\.hu/[^"\'\s<>]+', r.text)))[:20])
# Tesco
r = t("tesco katalogus", "https://www.tesco.hu/akciok/katalogusok/hipermarket/tesco-ujsag-2026-12-03/1")
if r is not None: print(sorted(set(re.findall(r'"leafletUrl":"([^"]+)"', r.text)))[:5])
r = t("tesco katalogusok", "https://www.tesco.hu/akciok/katalogusok")
r = t("tesco pdf", "https://digitalcontent.api.tesco.com/v2/media/dotcom-sk/e2e3b723-1db3-4c99-bdbc-e0ff889b10c2/20261126003929690_2026_P40_HU_HM-CHM.pdf")
if r is not None and r.ok and r.content[:4] == b"%PDF":
    import pdfplumber
    with pdfplumber.open(io.BytesIO(r.content)) as pdf:
        print("pages", len(pdf.pages)); print(pdf.pages[2].extract_text()[:2000])

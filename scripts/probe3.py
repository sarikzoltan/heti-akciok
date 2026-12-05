import json, re, requests, io
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
     "Accept-Language": "hu-HU,hu;q=0.9"}
s = requests.Session(); s.headers.update(H)
def t(name, url, **kw):
    try:
        r = s.get(url, timeout=40, **kw)
        print(f"\n### {name}: {r.status_code} {r.headers.get('content-type','')} len={len(r.content)} final={r.url[:160]}")
        return r
    except Exception as e:
        print(f"\n### {name}: ERR {e!r}"); return None

# METRO
r = t("metro search", "https://termekek.metro.hu/searchdiscover/articlesearch/search", params={"storeId": "00010", "language": "hu-HU", "country": "HU", "rows": 40, "page": 1, "onlySearchable": "true", "query": "*", "filter": "promotion:true"})
if r is not None and r.ok:
    j = r.json(); print("amount", j.get("amount"), "pages", j.get("totalPages")); ids = sorted({x[:-4] for x in j["resultIds"]})[:10]
    r2 = t("metro betty", "https://termekek.metro.hu/evaluate.article.v1/betty-articles", params={"ids": ",".join(ids), "country": "HU", "locale": "hu-HU", "storeIds": "00010", "details": "true"})
    if r2 is not None and r2.ok:
        res = r2.json().get("result", {})
        for aid, a in list(res.items())[:3]:
            for vk, v in a["variants"].items():
                for bk, b in v["bundles"].items():
                    st = list((b.get("stores") or {}).values())[0]
                    spi = st.get("sellingPriceInfo") or {}
                    print(aid, b.get("description"), [c.get("name") for c in b.get("categories") or []][:1], spi.get("netPrice"), spi.get("shelfPrice"), spi.get("grossPrice"), spi.get("vatPercent"), json.dumps(spi.get("promotionLabels"))[:200], b.get("contentData"), b.get("basePriceContent"), b.get("basePriceContentMeasureUnit"))
r = t("metro menu", "https://termekek.metro.hu/searchdiscover/navigationmenu/menu_structure/country/HU/locale/hu-HU/store/00010")
if r is not None and r.ok: print(r.text[:1500])
# Müller
for u in ["https://www.mueller.hu/", "https://www.mueller.hu/ajanlatok/", "https://www.mueller.hu/akciok/", "https://www.mueller.hu/prospektusok/",
          "https://mueller-dam-bucket.s3.eu-central-1.amazonaws.com/?prefix=prod/hu/prospektusok/&max-keys=50",
          "https://mueller-dam-bucket.s3.eu-central-1.amazonaws.com/?list-type=2&prefix=prod/hu/prospektusok/drogerie/&max-keys=1000"]:
    r = t("mueller", u)
    if r is not None:
        print(r.text[:800].replace("\n", " "))
        print(sorted(set(re.findall(r'(prod/hu/prospektusok/[^<"\s]+\.pdf)', r.text)))[-15:])
        print(sorted(set(re.findall(r'https?://[^"\'\s<>]+\.pdf', r.text)))[:10])
r = t("munch mueller", "https://hello.munch.eco/hu/hun/akcios-ujsag/muller")
if r is not None: print(r.text[:300]); print(len(re.findall(r'Ft', r.text)))

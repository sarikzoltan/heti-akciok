import json, requests
s = requests.Session(); s.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36", "Accept-Language": "hu-HU"})
B = "https://product-search.services.dmtech.com/hu/search/static"
for extra in [{}, {"popularFacet": "Kiárusítás"}, {"popularFacet": "Új"}, {"isSale": "true"}]:
    p = {"pageSize": 60, "currentPage": 0, "query": "*", **extra}
    r = s.get(B, params=p, timeout=30)
    print("\n###", extra, r.status_code, len(r.content))
    if not r.ok: print(r.text[:300]); continue
    j = r.json(); prods = j.get("products") or []
    print("count", j.get("count"), "pages", j.get("totalPages"), "n", len(prods))
    prev = [x for x in prods if any(k in json.dumps(x.get("tileData"), ensure_ascii=False).lower() for k in ("previous", "strike", "crossed", "before", "eredeti", "korábbi"))]
    print("with previous-like:", len(prev))
    for x in (prev[:2] or prods[:1]):
        print(json.dumps({"t": x.get("title"), "b": x.get("brandName"), "td": x.get("tileData")}, ensure_ascii=False)[:1500])
# pageSize limit and scan for price hints over whole catalogue
tot, hits, keys = 0, 0, set()
for page in range(0, 300):
    r = s.get(B, params={"pageSize": 100, "currentPage": page, "query": "*"}, timeout=30)
    if not r.ok: print("scan stop", page, r.status_code); break
    j = r.json(); pr = j.get("products") or []
    if not pr: break
    for x in pr:
        tot += 1
        pz = (x.get("tileData") or {}).get("price") or {}
        keys |= set(((pz.get("price") or {}).keys()))
        if len((pz.get("price") or {}).keys() - {"current"}) > 0: hits += 1
    if page >= (j.get("totalPages") or 0) - 1: break
print("\nscan total", tot, "price keys", keys, "non-current price entries", hits)

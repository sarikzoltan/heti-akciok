import io, json, re, requests, pdfplumber
s = requests.Session(); s.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36", "Accept-Language": "hu-HU"})
r = s.get("https://www.prima.hu/aktualis-ajanlataink/", timeout=30)
print("page", r.status_code, len(r.text))
h = r.text
print("data-ids", sorted(set(re.findall(r'data-id="(\d+)"', h)))[:10])
print("fb3d", sorted(set(re.findall(r'3d-flip-book[^"\'\s<>]{0,80}', h)))[:10])
print("pdf in html", sorted(set(re.findall(r'[^"\'\s<>()]+\.pdf', h)))[:10])
print("OP imgs", sorted(set(re.findall(r'wp-content/uploads/\d{4}/\d{2}/[^"\'\s<>,]*OP_[^"\'\s<>,]*?\.(?:jpg|png|webp)', h)))[:20])
for u in ["https://www.prima.hu/wp-json/wp/v2/3d-flip-book?per_page=10&orderby=date", "https://www.prima.hu/wp-json/wp/v2/types"]:
    rr = s.get(u, timeout=30); print("\n", u, rr.status_code)
    try:
        j = rr.json()
        if isinstance(j, list):
            for x in j[:10]:
                print(" -", x.get("id"), x.get("date"), (x.get("title") or {}).get("rendered"), json.dumps(x.get("meta") or {}, ensure_ascii=False)[:300], [k for k in x.keys()][:30])
        else: print(list(j.keys())[:40])
    except Exception as e: print(rr.text[:300])
pdf = "https://www.prima.hu/wp-content/uploads/2025/11/cba_borkatalogus_tel_WEB_1028.pdf"
rp = s.get(pdf, timeout=60); print("\npdf", rp.status_code, len(rp.content))
if rp.ok:
    with pdfplumber.open(io.BytesIO(rp.content)) as p:
        print("pages", len(p.pages))
        for i in (0, 3, 8):
            if i < len(p.pages):
                print(f"\n--- page {i+1}\n", (p.pages[i].extract_text() or "")[:1800])

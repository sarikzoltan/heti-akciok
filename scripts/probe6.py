import json, os, re, requests
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
     "Accept-Language": "hu-HU,hu;q=0.9"}
os.makedirs("out", exist_ok=True)
r = requests.get("https://www.mueller.co.hu/prospektusok/", headers=H, timeout=40)
print("page", r.status_code, len(r.text))
open("out/prospektusok.html", "w", encoding="utf-8").write(r.text)
pdfs = sorted(set(re.findall(r'https?://[^"\'\s<>]+?\.pdf', r.text)))
print("\n".join(pdfs))
for u in pdfs:
    if "spielwaren" in u.lower(): continue
    p = requests.get(u, headers=H, timeout=90)
    fn = "out/" + ("drog" if "drogerie" in u.lower() else "pf" if re.search(r"/[^/]*pf\d", u.lower()) else "x") + ".pdf"
    open(fn, "wb").write(p.content)
    print(u, p.status_code, len(p.content), fn)

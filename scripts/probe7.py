import os, re, requests
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
     "Accept-Language": "hu-HU,hu;q=0.9"}
os.makedirs("out", exist_ok=True)
for name, u in [("robots", "https://www.ajanlatok.hu/robots.txt"),
                ("p1", "https://www.ajanlatok.hu/aruhazak/muller/akciok"),
                ("p2", "https://www.ajanlatok.hu/aruhazak/muller/akciok?sort=promo_popular_views_weekly_alpha&page=2"),
                ("ujsag", "https://www.ajanlatok.hu/aruhazak/muller/akcios-ujsag")]:
    try:
        r = requests.get(u, headers=H, timeout=40)
        print(name, r.status_code, len(r.text), r.headers.get("content-type"))
        open(f"out/{name}.html", "w", encoding="utf-8").write(r.text)
    except Exception as e:
        print(name, "ERR", e)

"""Felméri a láncok oldalait: mi érhető el géppel, milyen JSON/PDF/API linkek vannak.
Csak GitHub Actions alatt fut (a Claude munkaterületéről a boltok oldalai nem érhetők el)."""
import json, re, sys, urllib.request, urllib.error, gzip

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
URLS = sys.argv[1:] or [
    "https://endpoints.leaflets.schwarz/v4/overview?client_locale=lidl/hu-HU",
    "https://arfigyelo.gvh.hu/",
    "https://api.arfigyelo.gvh.hu/",
    "https://www.aldi.hu/hu/ajanlatok.html",
    "https://www.penny.hu/ajanlatok",
    "https://www.spar.hu/ajanlatok",
    "https://www.spar.hu/szorolapok",
    "https://www.tesco.hu/akciok/akcios-ujsag/",
    "https://auchan.hu/akciok",
    "https://www.rossmann.hu/hu/akciok",
]

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*", "Accept-Language": "hu-HU,hu;q=0.9", "Accept-Encoding": "gzip"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            b = r.read()
            if r.headers.get("Content-Encoding") == "gzip":
                b = gzip.decompress(b)
            return r.status, r.headers.get("Content-Type", ""), b.decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type", ""), e.read()[:2000].decode("utf-8", "replace")
    except Exception as e:
        return 0, "", repr(e)

for u in URLS:
    st, ct, body = get(u)
    print("=" * 100)
    print(f"{st} {ct} {len(body)} {u}")
    links = sorted(set(re.findall(r'''["'(]((?:https?:)?//[^"'()\s<>]+?(?:\.pdf|\.json|/api/[^"'()\s<>]*|\.js)(?:\?[^"'()\s<>]*)?)["')]''', body)))[:80]
    rel = sorted(set(re.findall(r'''["']((?:/[^"'\s<>]*)?(?:/api/|\.pdf|\.json)[^"'\s<>]*)["']''', body)))[:80]
    if links: print("LINKS:", *links, sep="\n  ")
    if rel: print("REL:", *rel, sep="\n  ")
    print("BODY:", body[:2500].replace("\n", " "))

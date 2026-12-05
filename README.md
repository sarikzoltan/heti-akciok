# Heti akciók egy helyen

Élelmiszer-, vegyiáru- és drogériaakciók a nagy magyar láncoktól, egy szűrhető oldalon.
Az oldal minden reggel automatikusan frissül (GitHub Actions, 5:30-kor indul, 6:00-ra kész).

**Oldal:** https://sarikzoltan.github.io/heti-akciok/

## Források
| Lánc | Forrás |
|---|---|
| Lidl | lidl.hu (a heti élelmiszer-ajánlat teljes listája) |
| Aldi | aldi.hu (a csütörtöki és hétfői ajánlat teljes listája) |
| Penny | penny.hu (a heti ajánlat teljes listája) |
| METRO | termekek.metro.hu (az összes promóció; bruttó ár, mellette a nettó) |
| Spar, Tesco, Auchan, Rossmann, dm, Müller | GVH Árfigyelő (arfigyelo.gvh.hu): a láncok által naponta jelentett akciós árak |

## Felépítés
- `scripts/collect.py` – gyűjtő, kimenete `site/data.json` és `site/status.json`
- `site/index.html` – az oldal
- `.github/workflows/update.yml` – napi frissítés és közzététel
- `.github/workflows/probe.yml` – hibakereséshez: tetszőleges szkript futtatása, eredmény a `probe-out` ágra

Az árak tájékoztató jellegűek.

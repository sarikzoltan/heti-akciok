# Heti akciók egy helyen

Élelmiszer-, vegyiáru- és drogériaakciók a nagy magyar láncoktól, egy szűrhető oldalon.
Az oldal minden reggel automatikusan frissül (GitHub Actions; óránként indul, és Budapesten 5 óra után
az első futás frissít, hogy 6:00-ra kész legyen).

**Oldal:** https://sarikzoltan.github.io/heti-akciok/

## Források
| Lánc | Forrás |
|---|---|
| Lidl | lidl.hu (a heti élelmiszer-ajánlat teljes listája) |
| Aldi | aldi.hu (a csütörtöki és hétfői ajánlat teljes listája) |
| Penny | penny.hu (a heti ajánlat teljes listája) |
| METRO | termekek.metro.hu (az összes promóció; bruttó ár, mellette a nettó) |
| dm | dm.hu (kiárusítás) |
| Spar, Tesco, Auchan, Rossmann | GVH Árfigyelő (arfigyelo.gvh.hu): a láncok által naponta jelentett akciós árak |
| Müller | heti prospektus (mueller.co.hu), kézzel / hétfői ütemezett feladattal, a Chrome-ban kiolvasva (`site/manual/muller.json`) |
| Príma | havi ajánlat (prima.hu), kézzel / havi ütemezett feladattal (`site/manual/prima.json`) |

## Figyelőlista
Az oldalon a **🔔 Figyelés** gomb nyitja. Két szintje van:

1. **A listám (böngészőben):** a mentett figyelések ebben a böngészőben maradnak. Az oldal 🔔 jellel mutatja a figyelt
   termékeket, a gombon pedig az új találatok számát; a „Mutasd” gomb kiszűri a figyelés találatait.
2. **E-mail értesítés (GitHub):** a „Mentés + e-mail értesítés” egy kitöltött GitHub-űrlapot nyit
   (`.github/ISSUE_TEMPLATE/figyeles.yml`). A létrehozott „Figyelés: …” issue-ba a figyelő (`scripts/watch.py`)
   egy percen belül visszaigazolást ír a mostani találatokkal (`.github/workflows/figyelo.yml`), utána minden reggel
   a napi frissítés után csak az újakat: új termék, új akciós időszak, vagy olcsóbb lett. A GitHub ezekről e-mailt
   küld a fiók címére. Módosítás: az issue szerkesztése (új visszaigazolás jön). Leállítás: az issue lezárása.
   Csak a repó tulajdonosának issue-i számítanak.

Keresés: szókezdetre, ékezet nélkül is (`kávé` megtalálja a „kávékapszulá”-t, a „tejeskávé”-t nem); több szó: mind
szerepeljen; `Lenor | Silan`: bármelyik; `"Milka tejcsokoládé"`: pontos kifejezés. Szűrők: max ár, min. kedvezmény,
boltok, kizárt szavak. A Müller márkaszintű százalékos kedvezményeit is figyeli.

A szabály kétszer van megírva (Python: `scripts/watch.py`, oldal: `site/index.html` WATCH-CORE blokk); a `tests/`
közös esetei és a valós adaton futó összevetés biztosítják, hogy ugyanazt találják (`.github/workflows/teszt.yml`).

## Felépítés
- `scripts/collect.py` – gyűjtő, kimenete `site/data.json` és `site/status.json`
- `scripts/watch.py` – e-mailes figyelő
- `scripts/muller_flyer.js`, `scripts/muller_build.py` – a Müller-prospektus kiolvasása (böngészőben) és a JSON összeállítása
- `site/index.html` – az oldal
- `.github/workflows/update.yml` – napi frissítés, figyelő és közzététel
- `.github/workflows/figyelo.yml` – azonnali visszaigazolás új / módosított figyelésnél
- `.github/workflows/teszt.yml` – tesztek
- `.github/workflows/probe.yml` – hibakereséshez: tetszőleges szkript futtatása, eredmény a `probe-out` ágra

Az árak tájékoztató jellegűek.

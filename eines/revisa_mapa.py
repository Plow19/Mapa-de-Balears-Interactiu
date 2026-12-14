"""Etapa 11 — Revisió final del contingut del mapa (només llegeix; no modifica res).

1. Toponímia: articles en majúscula, paraules en castellà, espais estranys i accents que no coincideixen
   amb el títol de l'article de la Viquipèdia.
2. Enllaços: compara la posició de cada element amb les coordenades del seu article a la Viquipèdia
   i avisa dels que queden massa lluny (enllaç probablement equivocat).
3. Mostra a l'atzar: 15 nuclis amb tota la informació, per revisar-los a mà.

Ús: python eines/revisa_mapa.py
Sortida: per pantalla i dades/revisio_enllacos.csv
"""

from __future__ import annotations

import collections
import csv
import math
import random
import re
import sys

from comu import DADES, api_viquipedia, llegeix_json, per_lots, titol
from territori import norm

wiki = llegeix_json(DADES / "wiki.json")
elements = []
for n in llegeix_json(DADES / "nuclis.json"):
    elements.append({**n, "tipus": "nucli"})
for b in llegeix_json(DADES / "barris_final.json"):
    elements.append({**b, "tipus": "barri"})
for f in llegeix_json(DADES / "illes.geojson")["features"]:
    p = f["properties"]
    elements.append({**p, "tipus": "illa", "categoria": p["tipus"]})
for c in llegeix_json(DADES / "cims.json"):
    elements.append({**c, "tipus": "cim"})
for f in llegeix_json(DADES / "torrents.geojson")["features"]:
    elements.append({**f["properties"], "tipus": "torrent"})
for f in llegeix_json(DADES / "embassaments.geojson")["features"]:
    elements.append({**f["properties"], "tipus": "embassament"})
for x in llegeix_json(DADES / "fars.json"):
    elements.append({**x, "tipus": "far"})
for f in llegeix_json(DADES / "platges.geojson")["features"]:
    elements.append({**f["properties"], "tipus": "platja"})
for x in llegeix_json(DADES / "badies.json"):
    elements.append({**x, "tipus": "badia"})
for x in llegeix_json(DADES / "caps.json"):
    elements.append({**x, "tipus": "cap"})
# Etapes 16-20: espais protegits, patrimoni, coves, rutes, miradors, colls i transport (la categoria és la figura)
for fitxer, tipus in (("espais.json", "espai"), ("patrimoni.json", "patrimoni"), ("coves.json", "cova"),
                      ("miradors.json", "mirador"), ("colls.json", "coll"), ("transport.json", "transport")):
    for x in llegeix_json(DADES / fitxer):
        elements.append({**x, "tipus": tipus, "categoria": x.get("figura")})
for fitxer, tipus in (("rutes.geojson", "ruta"), ("linies.geojson", "linia")):
    for f in llegeix_json(DADES / fitxer)["features"]:
        elements.append({**f["properties"], "tipus": tipus, "categoria": f["properties"].get("figura")})
for f in llegeix_json(DADES / "municipis.geojson")["features"]:
    p = f["properties"]
    elements.append({"id": f"mun:{p['ine']}", "nom": p["nom"], "lat": p["etiqueta"][1], "lon": p["etiqueta"][0],
                     "tipus": "municipi", "categoria": "Municipi", "municipi": p["nom"]})

# ====================================================================== 1. Toponímia
titol("1. Toponímia")
problemes_nom = []
PATRONS = [
    (r"^(Es|Sa|Ses|Na|El|La|Els|Les|S'|N'|L') ", "article inicial en majúscula"),
    (r" (Es|Sa|Ses|Na) ", "article en majúscula enmig del nom"),
    (r"\b(Isla|Islote|Puerto|Playa|Urbanización|Urbanizacion|Torre de|San|Calle|Barrio|Cala de los|del Mar|Los|Las|y)\b",
     "possible paraula en castellà"),
    (r"\s{2,}|^\s|\s$", "espais estranys"),
    (r"Ca'n|C'an", "grafia antiga (Ca'n)"),
]
for e in elements:
    for patro, motiu in PATRONS:
        if re.search(patro, e["nom"]):
            if e["nom"] == "Es Raiguer":
                continue  # decisió de l'usuari
            if e["tipus"] == "patrimoni" and motiu == "possible paraula en castellà" and "Torre de" in e["nom"]:
                continue  # «Torre de…» també és català (torres de defensa)
            problemes_nom.append((e["tipus"], e["nom"], e.get("municipi") or "", motiu))
# Accents: el nom coincideix amb el títol de l'article català sense accents, però no amb accents
for e in elements:
    w = wiki.get(e["id"])
    if not w or w["lang"] != "ca":
        continue
    t = re.sub(r"\s*\(.*?\)$", "", w["titol"])
    # (l'apòstrof tipogràfic «’» i el recte «'» compten igual)
    if norm(t) == norm(e["nom"]) and t.lower().replace("’", "'") != e["nom"].lower().replace("’", "'"):
        problemes_nom.append((e["tipus"], e["nom"], e.get("municipi") or "", f"accents/grafia diferent de l'article: «{t}»"))
for tipus, nom, mun, motiu in sorted(set(problemes_nom), key=lambda x: (x[3], x[1])):
    print(f"  · {tipus:8s} {nom:34s} {mun:24s} {motiu}")
print(f"  → {len(set(problemes_nom))} noms per revisar")

# ====================================================================== 2. Posició dels articles
titol("2. Enllaços: posició de l'article vs posició al mapa")
per_idioma = collections.defaultdict(set)
for e in elements:
    w = wiki.get(e["id"])
    if w:
        per_idioma[w["lang"]].add(w["titol"])
coords: dict[tuple[str, str], tuple[float, float]] = {}
for lang, titols in per_idioma.items():
    for lot in per_lots(sorted(titols), 50):
        r = api_viquipedia(lang, action="query", titles="|".join(lot), prop="coordinates", colimit="max", redirects=1)
        for pg in r["query"]["pages"]:
            c = (pg.get("coordinates") or [None])[0]
            if c:
                coords[(lang, pg["title"])] = (c["lat"], c["lon"])
print(f"  {len(coords)} articles amb coordenades de {sum(len(t) for t in per_idioma.values())}")

LLINDAR_KM = {"nucli": 4, "barri": 3, "illa": 6, "municipi": 15, "cim": 3, "torrent": 4, "embassament": 3, "far": 2, "platja": 2, "badia": 15, "cap": 2,
              # etapes 16-20 (els espais i les rutes són grans: l'article pot tenir el punt lluny de l'etiqueta)
              "espai": 25, "patrimoni": 2, "cova": 2, "mirador": 2, "coll": 2, "transport": 4, "ruta": 30, "linia": 60}
files, lluny = [], []
for e in elements:
    w = wiki.get(e["id"])
    if not w:
        continue
    c = coords.get((w["lang"], w["titol"]))
    if not c:
        dist = None
    else:
        # Els torrents són línies: es mesura des del punt del recorregut més proper a l'article.
        dist = min(math.hypot((c[0] - a) * 110.6, (c[1] - b) * 85.9) for a, b in (e.get("punts") or [[e["lat"], e["lon"]]]))
    fila = {"tipus": e["tipus"], "nom": e["nom"], "municipi": e.get("municipi") or "", "idioma": w["lang"],
            "article": w["titol"], "metode": w["metode"], "distancia_km": "" if dist is None else round(dist, 2)}
    files.append(fila)
    if dist is not None and dist > LLINDAR_KM[e["tipus"]] and e.get("categoria") != "illa_gran":
        lluny.append(fila)
with open(DADES / "revisio_enllacos.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(files[0]), delimiter=";")
    w.writeheader()
    w.writerows(sorted(files, key=lambda x: -(x["distancia_km"] or 0)))
dists = sorted(x["distancia_km"] for x in files if x["distancia_km"] != "")
print(f"  distància mediana: {dists[len(dists) // 2]:.2f} km · percentil 90: {dists[int(len(dists) * .9)]:.2f} km")
print(f"  sense coordenades a l'article: {sum(1 for x in files if x['distancia_km'] == '')}")
print(f"  massa lluny (nucli > 4 km, barri > 3, illa > 6, municipi > 15): {len(lluny)}")
for x in sorted(lluny, key=lambda x: -x["distancia_km"]):
    print(f"   ✗ {x['tipus']:8s} {x['nom']:30s} {x['municipi']:22s} → {x['idioma']}:{x['article']} "
          f"[{x['metode']}] a {x['distancia_km']} km")

# ====================================================================== 3. Mostra a l'atzar
titol("3. Mostra a l'atzar de 15 nuclis (llavor fixa: sempre els mateixos)")
random.seed(2026)
for n in random.sample([e for e in elements if e["tipus"] == "nucli"], 15):
    w = wiki.get(n["id"])
    c = coords.get((w["lang"], w["titol"])) if w else None
    d = f"{math.hypot((c[0] - n['lat']) * 110.6, (c[1] - n['lon']) * 85.9):.1f} km" if c else "—"
    print(f"  {n['categoria']:9s} {n['nom']:28s} {n['municipi']:24s} {n['comarca']:20s} "
          f"{(w['lang'] + ':' + w['titol']) if w else '(sense article)':40s} {d}")
# ====================================================================== 4. Articles per crear
titol("4. Llocs sense article en català (per crear-los a la Viquipèdia)")
ORDRE_CAT = {"Ciutat": 0, "Vila": 1, "Poble": 2, "Llogaret": 3, "Barri": 4, "illa_gran": 5, "illa": 6, "illot": 7,
             "Muntanya": 8, "Turó": 9, "Torrent": 10, "Embassament": 11, "Far": 12, "Platja": 13, "Cala": 14,
             "Badia": 15, "Cap": 16, "Punta": 17}
TIPUS_OSM = {"n": "node", "w": "way", "r": "relation"}
per_crear = []
for e in elements:
    if e["tipus"] == "municipi":
        continue
    w = wiki.get(e["id"])
    if w and w["lang"] == "ca":
        continue
    per_crear.append({
        "illa": e.get("illa") or e.get("prop_de") or "",
        "municipi": e.get("municipi") or "",
        "categoria": e.get("categoria") or "",
        "nom": e["nom"],
        "ara_enllaça_a": f"{w['lang']}:{w['titol']}" if w else "(res)",
        "lat": e["lat"],
        "lon": e["lon"],
        "osm": f"https://www.openstreetmap.org/{TIPUS_OSM[e['id'][0]]}/{e['id'][1:]}",
    })
per_crear.sort(key=lambda x: (x["illa"], x["municipi"], ORDRE_CAT.get(x["categoria"], 9), norm(x["nom"])))
with open(DADES / "articles_per_crear.csv", "w", encoding="utf-8-sig", newline="") as f:
    wr = csv.DictWriter(f, fieldnames=list(per_crear[0]), delimiter=";")
    wr.writeheader()
    wr.writerows(per_crear)
taula = collections.Counter((x["illa"], x["categoria"]) for x in per_crear)
cats = ["Vila", "Poble", "Llogaret", "Barri", "illa", "illot", "Muntanya", "Turó", "Torrent", "Embassament", "Far", "Platja", "Cala", "Cap", "Punta"]
print(f"  {'illa':12s} " + " ".join(f"{c:>9s}" for c in cats) + "     total")
for illa in sorted({x["illa"] for x in per_crear}):
    fila = [taula[(illa, c)] for c in cats]
    print(f"  {illa:12s} " + " ".join(f"{v:9d}" for v in fila) + f" {sum(fila):9d}")
amb_altre = sum(1 for x in per_crear if x["ara_enllaça_a"] != "(res)")
print(f"  total: {len(per_crear)} (dels quals {amb_altre} tenen article en castellà o anglès)")
print("  Informes: dades/revisio_enllacos.csv · dades/articles_per_crear.csv")
sys.exit(0)

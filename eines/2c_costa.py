"""Etapa 15 — Costa: platges i cales, badies, caps i puntes.

Entrada: dades/osm_platges.json, osm_cales.json, osm_caps.json, osm_municipis.json
Sortida:
    dades/platges.geojson   platges i cales (una sola capa): punt d'etiqueta + polígon de la platja si n'hi ha
    dades/badies.json       les badies grans (Palma, Alcúdia, Pollença…)
    dades/caps.json         caps i puntes

Ús: python eines/2c_costa.py

Decisions de l'usuari (2026-11-17):
  - «Costes» = caps i puntes.
  - Platges i cales en una sola capa: si una cala (natural=bay) i una platja (natural=beach) tenen el mateix nom i són
    a menys d'1 km, són un sol element. Les badies («Badia de…») van a una capa a part.
  - Els noms en castellà es tradueixen (territori.py), menys «Platja del Mago».
"""

from __future__ import annotations

import collections
import re
import sys

from shapely import set_precision
from shapely.geometry import MultiPolygon, Point, mapping
from shapely.ops import polylabel, unary_union
from shapely.prepared import prep

from comu import DADES, desa_json, llegeix_json, titol
from territori import (
    dist_km,
    geometria_element,
    km2,
    municipi_a_comarca,
    municipi_a_illa,
    nom_osm,
    norm,
    normalitza_nom,
    poligon_relacio,
)

DIST_MATEIX_LLOC = 1.0  # km: platja i cala (o dos trams de platja) amb el mateix nom més a prop són el mateix lloc
TOL_PLATGES = 0.00002  # graus ≈ 2 m: les platges són petites

# Badies que són cales (i entren a la capa de platges i cales): noms que comencen per cala, caló, racó, port, arenal…
# La resta de badies d'OSM sense platja ni Wikidata són racons de pesca («Pesquera…», «Banyera…», «Cova…») i no hi van.
NOM_CALA = re.compile(r"^((es|sa|s'|el|la|ses|na|en) ?)?(cal\w*|racó|raconada|raconet|racons|rincó|rinconada|port|"
                      r"portitxol\w*|portixol|arenal\w*|platj\w*|macar|codolar)\b", re.I)
NOM_BADIA = re.compile(r"^badia\b", re.I)
SUPERFICIE = {"sand": "sorra", "fine_sand": "sorra fina", "gravel": "grava", "pebblestone": "còdols",
              "rock": "roca", "shingle": "còdols", "sand;rock": "sorra i roca", "rock;sand": "sorra i roca"}

M2C = municipi_a_comarca()
M2I = municipi_a_illa()
municipis = []
for r in llegeix_json(DADES / "osm_municipis.json")["elements"]:
    g = poligon_relacio(r)
    municipis.append({"nom": normalitza_nom(nom_osm(r["tags"])), "geom": g, "prep": prep(g)})


def municipi_de(p: Point, max_km: float = 3.0) -> str | None:
    for m in municipis:
        if m["prep"].contains(p):
            return m["nom"]
    m = min(municipis, key=lambda m: m["geom"].distance(p))
    return m["nom"] if dist_km(m["geom"], p) <= max_km else None


def illa_de(p: Point, mun: str | None) -> str | None:
    """Cabrera és del municipi de Palma, però és una illa a part (igual que a l'etapa 13)."""
    if 39.10 <= p.y <= 39.25 and 2.85 <= p.x <= 3.05:
        return "Cabrera"
    return M2I[norm(mun)] if mun else None


def ubicacio(p: Point) -> dict:
    mun = municipi_de(p)
    return {"municipi": mun, "comarca": M2C.get(norm(mun)) if mun else None, "illa": illa_de(p, mun)}


def clau_lloc(nom: str) -> str:
    """Clau per saber si una platja i una cala són el mateix lloc: «Platja des Trenc» i «es Trenc» → «trenc»."""
    # Paraula per paraula, sense articles, partícules ni «platja»: «Cala de Sant Vicent» i «Platja Cala Sant Vicent»
    # → «calasantvicent». (Amb expressions regulars, la «sa» de «Sant» o la «de» de «des» es menjaven lletres.)
    paraules = norm(nom).replace("'", "' ").split()
    return "".join(re.sub(r"[^a-z0-9]", "", p) for p in paraules if p not in PARTICULES)


PARTICULES = {"de", "des", "del", "dels", "d'", "es", "sa", "ses", "s'", "el", "la", "els", "les", "l'", "na", "n'",
              "en", "platja", "platges", "platjeta"}


def punt(e: dict) -> Point:
    c = e if "lat" in e else e.get("center")
    return Point(c["lon"], c["lat"])


errors = []

# ======================================================================== Platges i cales
titol("Platges i cales")
items, desc = [], collections.Counter()
for e in llegeix_json(DADES / "osm_platges.json")["elements"]:
    t = e["tags"]
    nom = normalitza_nom(nom_osm(t))
    g = geometria_element(e) if e["type"] != "node" else None
    if g is not None and (g.is_empty or g.geom_type not in ("Polygon", "MultiPolygon")):
        g = None  # platja dibuixada com a línia oberta: només punt
    p = g.representative_point() if g is not None else punt(e)
    items.append({"origen": "platja", "e": e, "t": t, "nom": nom, "geom": g, "p": p})
for e in llegeix_json(DADES / "osm_cales.json")["elements"]:
    t = e["tags"]
    nom = normalitza_nom(nom_osm(t))
    items.append({"origen": "cala", "e": e, "t": t, "nom": nom, "geom": None, "p": punt(e)})

badies_crues = [x for x in items if x["origen"] == "cala" and NOM_BADIA.match(x["nom"])]
items = [x for x in items if not (x["origen"] == "cala" and NOM_BADIA.match(x["nom"]))]

# Agrupa (union-find): mateixa clau de nom i a menys d'1 km (de punt a polígon, si en té).
pare = list(range(len(items)))


def arrel(i):
    while pare[i] != i:
        pare[i] = pare[pare[i]]
        i = pare[i]
    return i


per_clau = collections.defaultdict(list)
for i, x in enumerate(items):
    per_clau[clau_lloc(x["nom"])].append(i)
for idxs in per_clau.values():
    for a in range(len(idxs)):
        for b in range(a + 1, len(idxs)):
            x, y = items[idxs[a]], items[idxs[b]]
            ga, gb = x["geom"] or x["p"], y["geom"] or y["p"]
            if dist_km(ga, gb) < DIST_MATEIX_LLOC:
                pare[arrel(idxs[a])] = arrel(idxs[b])
grups = collections.defaultdict(list)
for i, x in enumerate(items):
    grups[arrel(i)].append(x)

platges = []
for grup in grups.values():
    te_platja = any(x["origen"] == "platja" for x in grup)
    cales = [x for x in grup if x["origen"] == "cala"]
    amb_wd = [x for x in grup if "wikidata" in x["t"]]
    # Una cala sense platja ni Wikidata només entra si el nom diu que és una cala, un racó, un port…
    if not te_platja and not amb_wd and not any(NOM_CALA.match(x["nom"]) for x in cales):
        desc["racó sense platja (pesquera, banyera, cova…)"] += 1
        continue
    # Nom: el de la cala (és el topònim), si no el de l'element amb Wikidata, si no el més repetit
    if cales:
        nom = collections.Counter(x["nom"] for x in cales).most_common(1)[0][0]
    elif amb_wd:
        nom = amb_wd[0]["nom"]
    else:
        nom = collections.Counter(x["nom"] for x in grup).most_common(1)[0][0]
    # (norm treu els accents: «racó» → «raco»)
    es_cala = bool(cales) or bool(re.match(r"^((es|sa|s'|el|la) ?)?(cal\w*|raco\w*|racons|rinco\w*)", norm(nom)))
    poligons = [x["geom"] for x in grup if x["geom"] is not None]
    geom = None
    if poligons:
        u = unary_union(poligons)
        u = set_precision(u.simplify(TOL_PLATGES, preserve_topology=True), 1e-5)
        if not u.is_empty:
            geom = u if u.geom_type == "MultiPolygon" else MultiPolygon([u]) if u.geom_type == "Polygon" else None
    # Etiqueta: a la cala (dins l'aigua) si n'hi ha; si no, al punt més interior de la platja
    if cales:
        pe = cales[0]["p"]
    elif geom is not None:
        part = max(geom.geoms, key=lambda g: g.area)
        pe = polylabel(part, tolerance=0.00001)
    else:
        pe = grup[0]["p"]
    sup = next((SUPERFICIE.get(x["t"].get("surface", "")) for x in grup if x["t"].get("surface") in SUPERFICIE), None)
    principal = (amb_wd or cales or grup)[0]
    platges.append({"type": "Feature", "geometry": mapping(geom) if geom is not None else None, "properties": {
        k: v for k, v in {
            "id": f"{principal['e']['type'][0]}{principal['e']['id']}",
            "nom": nom,
            "categoria": "Cala" if es_cala else "Platja",
            "te_platja": te_platja,
            "superficie": sup,
            "area_km2": round(km2(geom), 5) if geom is not None else None,
            "lat": round(pe.y, 6),
            "lon": round(pe.x, 6),
            **ubicacio(pe),
            "wikidata": amb_wd[0]["t"]["wikidata"] if amb_wd else None,
            "wikipedia": next((x["t"]["wikipedia"] for x in grup if "wikipedia" in x["t"]), None),
            "ajuntats": len(grup) if len(grup) > 1 else None,
        }.items() if v is not None}})
fora = [f for f in platges if not f["properties"].get("municipi")]
for f in fora:
    desc["fora de les illes"] += 1
platges = [f for f in platges if f["properties"].get("municipi")]
platges.sort(key=lambda f: (f["properties"]["illa"] or "", norm(f["properties"]["nom"])))
c = collections.Counter(f["properties"]["categoria"] for f in platges)
print(f"  {len(platges)} llocs: Platja {c['Platja']} · Cala {c['Cala']} "
      f"(de {sum(1 for x in items if x['origen'] == 'platja')} platges i {sum(1 for x in items if x['origen'] == 'cala')} cales d'OSM)")
print(f"  ajuntats (platja + cala o diversos trams): {sum(1 for f in platges if f['properties'].get('ajuntats'))}")
print(f"  cales amb platja: {sum(1 for f in platges if f['properties']['categoria'] == 'Cala' and f['properties']['te_platja'])}"
      f" · amb polígon: {sum(1 for f in platges if f['geometry'])}")
print(f"  descartats: {dict(desc)}")
print(f"  per illa: {dict(collections.Counter(f['properties']['illa'] for f in platges))}")
# (Ses Illetes de Formentera no surt: a OSM no està marcada com a platja amb nom.)
for nom in ("Cala Macarella", "Platja des Trenc", "Cala Mondragó", "Cala Varques", "Platja del Mago", "Platges de Comte",
            "Cala Turqueta"):
    if not any(norm(f["properties"]["nom"]) == norm(nom) for f in platges):
        print(f"  · no hi ha «{nom}»")
if not any(f["properties"]["nom"] == "Cala Macarella" for f in platges):
    errors.append("no hi ha Cala Macarella")

# ======================================================================== Badies
titol("Badies")
badies, vist = [], set()
for x in badies_crues:
    if norm(x["nom"]) in vist:
        continue
    vist.add(norm(x["nom"]))
    badies.append({"id": f"{x['e']['type'][0]}{x['e']['id']}", "nom": x["nom"], "categoria": "Badia",
                   "lat": round(x["p"].y, 6), "lon": round(x["p"].x, 6), **ubicacio(x["p"]),
                   **{k: x["t"][k] for k in ("wikidata", "wikipedia") if k in x["t"]}})
print(f"  {len(badies)} badies: {', '.join(b['nom'] for b in badies)}")

# ======================================================================== Caps i puntes
titol("Caps i puntes")
caps, desc = [], collections.Counter()
for e in sorted(llegeix_json(DADES / "osm_caps.json")["elements"], key=lambda e: "wikidata" not in e["tags"]):
    t = e["tags"]
    nom = normalitza_nom(nom_osm(t))
    p = punt(e)
    if any(norm(nom) == norm(x["nom"]) and dist_km(p, Point(x["lon"], x["lat"])) < 0.5 for x in caps):
        desc["duplicat"] += 1
        continue
    loc = ubicacio(p)
    if not loc["municipi"]:
        desc["fora de les illes"] += 1
        continue
    caps.append({"id": f"{e['type'][0]}{e['id']}", "nom": nom,
                 "categoria": "Cap" if re.match(r"^cap\b", norm(nom)) else "Punta",
                 "lat": round(p.y, 6), "lon": round(p.x, 6), **loc,
                 **{k: t[k] for k in ("wikidata", "wikipedia") if k in t}})
caps.sort(key=lambda x: (x["illa"] or "", norm(x["nom"])))
c = collections.Counter(x["categoria"] for x in caps)
print(f"  {len(caps)} caps i puntes: Cap {c['Cap']} · Punta {c['Punta']} · descartats: {dict(desc)}")
for nom in ("Cap de Formentor", "Cap de ses Salines", "Cap de Cavalleria", "Cap de Barbaria"):
    if not any(norm(x["nom"]) == norm(nom) for x in caps):
        print(f"  · no hi ha «{nom}»")

# ======================================================================== Desar
ids = [f["properties"]["id"] for f in platges] + [b["id"] for b in badies] + [x["id"] for x in caps]
if len(ids) != len(set(ids)):
    errors.append("ids repetits")
cami = desa_json(DADES / "platges.geojson", {"type": "FeatureCollection", "features": platges}, compacte=True)
desa_json(DADES / "badies.json", badies)
desa_json(DADES / "caps.json", caps)
print(f"\nDesat: dades/platges.geojson ({len(platges)}, {cami.stat().st_size / 1024:,.0f} KB) · "
      f"dades/badies.json ({len(badies)}) · dades/caps.json ({len(caps)})")
for e in errors:
    print("  ✗", e)
if not errors:
    print("  ✓ Platges, cales, badies, caps i puntes correctes")
sys.exit(1 if errors else 0)

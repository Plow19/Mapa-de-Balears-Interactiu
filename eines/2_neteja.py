"""Etapa 3 — Neteja de dades.

Entrada: dades/osm_nuclis.json, osm_barris.json, osm_municipis.json, osm_illes.json, osm_illots_extra.json
Sortida:
    dades/nuclis.json   llista de nuclis (Ciutat / Vila / Poble / Llogaret)
    dades/barris.json   llista de barris segurs (suburb o amb wikidata) per a la capa «Barris»
    dades/barris_candidats.json  quarter/neighbourhood sense wikidata: l'etapa 5 hi afegeix els que tenen article
    dades/illes.json    illes i illots amb nom, deduplicats, amb geometria GeoJSON (sense simplificar)

Ús: python eines/2_neteja.py
"""

from __future__ import annotations

import collections
import sys

from shapely.geometry import Point, mapping
from shapely.prepared import prep

from comu import DADES, desa_json, llegeix_json, titol
from territori import (
    ILLES_EXCLOSES,
    ILLES_GRANS,
    WIKIDATA_NO_ILLA,
    dist_km,
    geometria_element,
    km2,
    municipi_a_comarca,
    municipi_a_illa,
    nom_osm,
    norm,
    normalitza_nom,
    poligon_relacio,
    punt_element,
)

M2C = municipi_a_comarca()
M2I = municipi_a_illa()


def id_osm(e: dict) -> str:
    return f"{e['type'][0]}{e['id']}"  # n123, w456, r789


def wiki_tags(t: dict) -> dict:
    return {k: t[k] for k in ("wikidata", "wikipedia") if k in t}


def arrodoneix(geojson: dict, dec: int = 6) -> dict:
    def r(c):
        if isinstance(c, (list, tuple)) and c and isinstance(c[0], (int, float)):
            return [round(c[0], dec), round(c[1], dec)]
        return [r(x) for x in c]

    return {"type": geojson["type"], "coordinates": r(geojson["coordinates"])}


# ======================================================================== Municipis (per a l'assignació)
titol("Municipis")
municipis = []
for r in llegeix_json(DADES / "osm_municipis.json")["elements"]:
    t = r["tags"]
    nom = normalitza_nom(nom_osm(t))
    # Cap de municipi com a id complet (n123, w456…): així no es pot confondre un node amb una via del mateix número.
    centre = next((f"{m['type'][0]}{m['ref']}" for m in r["members"] if m.get("role") == "admin_centre"), None)
    g = poligon_relacio(r)
    municipis.append({"nom": nom, "geom": g, "prep": prep(g), "admin_centre": centre, "wikidata": t.get("wikidata")})
sense_taula = [m["nom"] for m in municipis if norm(m["nom"]) not in M2C]
assert not sense_taula, f"Municipis sense comarca a territori.py: {sense_taula}"
print(f"  {len(municipis)} municipis; tots tenen comarca i illa a la taula")
caps = {m["admin_centre"]: m["nom"] for m in municipis}
wikidata_municipis = {m["wikidata"] for m in municipis}


def municipi_de(p: Point, max_km: float = 0.0) -> str | None:
    """Municipi que conté el punt; si cap el conté i max_km > 0, el més proper fins a max_km."""
    for m in municipis:
        if m["prep"].contains(p):  # geometria preparada: molt més ràpid
            return m["nom"]
    if max_km:
        m = min(municipis, key=lambda m: m["geom"].distance(p))
        if dist_km(m["geom"], p) <= max_km:
            return m["nom"]
    return None


# Polígons de les illes grans (per detectar punts a Cabrera, que és del municipi de Palma)
illes_osm = llegeix_json(DADES / "osm_illes.json")["elements"]
pol_grans = {}
for e in illes_osm:
    q = e["tags"].get("wikidata")
    if e["type"] != "node" and q in ILLES_GRANS.values():
        nom = next(k for k, v in ILLES_GRANS.items() if v == q)
        pol_grans[nom] = geometria_element(e)
assert set(pol_grans) == set(ILLES_GRANS), f"Falten illes grans: {set(ILLES_GRANS) - set(pol_grans)}"


CABRERA_AMPLIADA = prep(pol_grans["Cabrera"].buffer(0.01))  # es calcula una sola vegada (abans tardava 3 min)


def illa_de(p: Point, municipi: str | None) -> str:
    if CABRERA_AMPLIADA.contains(p):
        return "Cabrera"
    if municipi:
        return M2I[norm(municipi)]
    return min(pol_grans, key=lambda k: pol_grans[k].distance(p))


# ======================================================================== Nuclis
titol("Nuclis de població")
CATEGORIA_OSM = {"town": "Poble", "village": "Poble", "hamlet": "Llogaret"}
nuclis, descartats = [], []
for e in llegeix_json(DADES / "osm_nuclis.json")["elements"]:
    t = e["tags"]
    p = punt_element(e)
    es_cap = id_osm(e) in caps
    # Etiqueta genèrica del municipi que no n'és el cap (p. ex. el node «Marratxí»): és un duplicat.
    if not es_cap and t.get("wikidata") in wikidata_municipis and t["place"] != "city":
        descartats.append(f"{nom_osm(t)} ({t['place']}): mateix wikidata que el municipi i no n'és el cap")
        continue
    if t["place"] == "city":
        categoria = "Ciutat"
    elif es_cap:
        categoria = "Vila"
    else:
        categoria = CATEGORIA_OSM[t["place"]]
    municipi = municipi_de(p, max_km=2)
    nuclis.append({
        "id": id_osm(e),
        "nom": normalitza_nom(nom_osm(t)),
        "nom_osm": t.get("name"),
        "categoria": categoria,
        "place_osm": t["place"],
        "lat": round(p.y, 6),
        "lon": round(p.x, 6),
        "municipi": municipi,
        "comarca": M2C.get(norm(municipi)) if municipi else None,
        "illa": illa_de(p, municipi),
        "cap_de": caps.get(id_osm(e)),
        **wiki_tags(t),
    })

for d in descartats:
    print("  descartat:", d)
c = collections.Counter(n["categoria"] for n in nuclis)
print(f"  {len(nuclis)} nuclis: " + ", ".join(f"{k} {c[k]}" for k in ("Ciutat", "Vila", "Poble", "Llogaret")))
assert c["Ciutat"] == 1 and c["Vila"] == 66, (
    f"S'esperaven 1 ciutat i 66 viles i n'hi ha {c['Ciutat']} i {c['Vila']}: potser algun cap de municipi "
    "(admin_centre) ha canviat a OpenStreetMap. Reviseu-ho amb eines/revisa_osm.py.")
assert all(n["municipi"] for n in nuclis), "Hi ha nuclis sense municipi"
canvis = [(n["nom_osm"], n["nom"]) for n in nuclis if n["nom"] != n["nom_osm"]]
print(f"  noms normalitzats respecte de `name` d'OSM: {len(canvis)}")

# ======================================================================== Barris
titol("Barris")
noms_nuclis = collections.defaultdict(list)
for n in nuclis:
    noms_nuclis[norm(n["nom"])].append(Point(n["lon"], n["lat"]))

barris, desc_barris = [], collections.Counter()
for e in llegeix_json(DADES / "osm_barris.json")["elements"]:
    t = e["tags"]
    # Els quarter/neighbourhood sense wikidata queden com a *candidats*: a l'etapa 5 només
    # es mantenen si se'ls troba article a la Viquipèdia (p. ex. Llucmaçanes, Arenal d'en Castell).
    candidat = t["place"] != "suburb" and "wikidata" not in t
    nom = normalitza_nom(nom_osm(t))
    if not nom:
        desc_barris["sense nom"] += 1
        continue
    p = punt_element(e)
    if any(dist_km(p, q) < 2 for q in noms_nuclis.get(norm(nom), [])):
        desc_barris["ja és a nuclis"] += 1
        continue
    municipi = municipi_de(p, max_km=2)
    barris.append({
        "id": id_osm(e),
        "nom": nom,
        "nom_osm": t.get("name"),
        "categoria": "Barri",
        "place_osm": t["place"],
        "lat": round(p.y, 6),
        "lon": round(p.x, 6),
        "municipi": municipi,
        "comarca": M2C.get(norm(municipi)) if municipi else None,
        "illa": illa_de(p, municipi),
        "candidat": candidat,
        **wiki_tags(t),
    })

# Barris duplicats entre ells (mateix nom a < 1 km): ens quedam el que té wikidata.
barris.sort(key=lambda b: (b["candidat"], "wikidata" not in b, b["place_osm"] != "suburb"))
nets = []
for b in barris:
    pb = Point(b["lon"], b["lat"])
    if any(norm(b["nom"]) == norm(x["nom"]) and dist_km(pb, Point(x["lon"], x["lat"])) < 1 for x in nets):
        desc_barris["duplicat"] += 1
        continue
    nets.append(b)
nets.sort(key=lambda b: (b["municipi"] or "", norm(b["nom"])))
barris = [b for b in nets if not b["candidat"]]
barris_candidats = [b for b in nets if b["candidat"]]
for b in nets:
    del b["candidat"]
print(f"  {len(barris)} barris segurs (suburb o amb wikidata) · descartats: {dict(desc_barris)}")
print(f"  {len(barris_candidats)} barris candidats (sense wikidata): entraran a l'etapa 5 si tenen article")
print(f"  per municipi: {dict(collections.Counter(b['municipi'] for b in barris).most_common(8))}")

# ======================================================================== Illes i illots
titol("Illes i illots")
candidats, desc_illes = [], collections.Counter()
EXCLOSOS_EXTRA = {"Sector Calvià"}  # bare_rock que no és un illot

for origen, fitxer in (("principal", "osm_illes.json"), ("extra", "osm_illots_extra.json")):
    for e in llegeix_json(DADES / fitxer)["elements"]:
        t = e["tags"]
        nom = normalitza_nom(nom_osm(t))
        if not nom:
            desc_illes["sense nom"] += 1
            continue
        if t.get("wikidata") in WIKIDATA_NO_ILLA:
            desc_illes[f"no és una illa ({t['wikidata']})"] += 1
            continue
        if nom in ILLES_EXCLOSES:
            desc_illes["exclòs per l'usuari"] += 1
            continue
        if origen == "extra" and nom in EXCLOSOS_EXTRA:
            desc_illes["no és un illot"] += 1
            continue
        g = geometria_element(e)
        if g is None or g.is_empty:
            desc_illes["via oberta (tram de costa)"] += 1
            continue
        candidats.append({"e": e, "t": t, "nom": nom, "geom": g, "origen": origen})


def preferencia(c: dict):
    """Ordre per triar quin duplicat es queda: polígon > node, amb wikidata, consulta principal, més gran."""
    return (c["geom"].geom_type == "Point", "wikidata" not in c["t"], c["origen"] != "principal", -c["geom"].area)


def mateix(a: dict, b: dict) -> bool:
    if norm(a["nom"]) != norm(b["nom"]):
        return False
    pa, pb = a["geom"].representative_point(), b["geom"].representative_point()
    return dist_km(pa, pb) < 1 or a["geom"].buffer(0.005).contains(pb) or b["geom"].buffer(0.005).contains(pa)


candidats.sort(key=preferencia)
illes, duplicats = [], []
for c in candidats:
    if any(mateix(c, x) for x in illes):
        duplicats.append(f"{c['nom']} ({id_osm(c['e'])})")
        continue
    illes.append(c)
desc_illes["duplicat"] = len(duplicats)

sortida_illes = []
for c in illes:
    e, t, g = c["e"], c["t"], c["geom"]
    q = t.get("wikidata")
    gran = q in ILLES_GRANS.values() and g.geom_type != "Point"
    p = g.representative_point() if g.geom_type != "Point" else g
    municipi = municipi_de(p, max_km=15)
    if gran:
        grup = next(k for k, v in ILLES_GRANS.items() if v == q)
    else:
        grup = min(pol_grans, key=lambda k: pol_grans[k].distance(p))
    sortida_illes.append({
        "id": id_osm(e),
        "nom": c["nom"],
        "nom_osm": t.get("name"),
        "tipus": "illa_gran" if gran and grup != "Cabrera" else ("illa" if t.get("place") == "island" else "illot"),
        "lat": round(p.y, 6),
        "lon": round(p.x, 6),
        "area_km2": round(km2(g), 4) if g.geom_type != "Point" else None,
        "municipi": municipi,
        "prop_de": grup,
        **wiki_tags(t),
        "geometria": arrodoneix(mapping(g)) if g.geom_type != "Point" else None,
    })
sortida_illes.sort(key=lambda i: (i["tipus"] != "illa_gran", i["tipus"] != "illa", -(i["area_km2"] or 0)))

c = collections.Counter(i["tipus"] for i in sortida_illes)
print(f"  {len(sortida_illes)} illes i illots amb nom: {dict(c)}")
print(f"  descartats: {dict(desc_illes)}")
print(f"  duplicats ajuntats: {', '.join(duplicats)}")
print(f"  sense polígon (només punt): {sum(i['geometria'] is None for i in sortida_illes)}")
print(f"  per illa propera: {dict(collections.Counter(i['prop_de'] for i in sortida_illes))}")

# ======================================================================== Comprovacions finals
titol("Comprovacions")
errors = []
for llista, nom_llista in ((nuclis, "nuclis"), (barris, "barris"), (sortida_illes, "illes")):
    ids = [x["id"] for x in llista]
    if len(ids) != len(set(ids)):
        errors.append(f"{nom_llista}: ids repetits")
    if any(not x["nom"] for x in llista):
        errors.append(f"{nom_llista}: elements sense nom")
for nom in ("ses Margalides", "s'Espartar", "Illa Espartar", "es Vedrà", "Cabrera", "sa Dragonera", "Tagomago",
            "Illa de s'Espalmador", "Formentera", "Menorca"):
    n = sum(norm(i["nom"]) == norm(nom) for i in sortida_illes)
    if nom in ("s'Espartar",):
        continue  # a OSM es diu «Illa Espartar»
    if n != 1:
        errors.append(f"illes: «{nom}» hi és {n} vegades (s'esperava 1)")
for nom in ("Can Picafort", "sa Cabaneta", "Lluc", "Palma", "sa Calobra", "s'Aranjassa"):
    if not any(x["nom"] == nom for x in nuclis + barris):
        errors.append(f"nuclis/barris: no hi ha «{nom}»")
if any(x["nom"] == "Marratxí" for x in nuclis):
    errors.append("nuclis: el node genèric «Marratxí» no s'ha descartat")

if errors:
    for err in errors:
        print("  ✗", err)
else:
    print("  ✓ Sense duplicats d'id ni elements sense nom")
    print("  ✓ Illes clau presents una sola vegada; Can Picafort, sa Cabaneta, Lluc… correctes")

desa_json(DADES / "nuclis.json", nuclis)
desa_json(DADES / "barris.json", barris)
desa_json(DADES / "barris_candidats.json", barris_candidats)
desa_json(DADES / "illes.json", sortida_illes, compacte=True)
print(f"\nDesat: dades/nuclis.json ({len(nuclis)}), dades/barris.json ({len(barris)}), "
      f"dades/barris_candidats.json ({len(barris_candidats)}), dades/illes.json ({len(sortida_illes)})")
sys.exit(1 if errors else 0)

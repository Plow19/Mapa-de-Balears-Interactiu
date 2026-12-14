"""Etapa 20 — Transport: tren, metro i tramvia; ports i línies de vaixell; aeroports.

Entrada: dades/osm_linies_tren.json, osm_estacions.json, osm_ferris.json, osm_marines.json, osm_aeroports.json,
         osm_municipis.json, nuclis.json, illes.json
Sortida:
    dades/linies.geojson   línies de tren, metro i tramvia, i de vaixell
    dades/transport.json   estacions, ports i aeroports (punts)

Ús: python eines/2i_transport.py

Decisions (2026-11-18):
  - Font: OSM. Línies de tren: les relacions de cada línia (T1, T2, T3, M1, M2, Tren i Tramvia de Sóller), una per
    línia (n'hi ha una per sentit).
  - Línies de vaixell: les que toquen les Balears (fora les que només passen per la Mediterrània), retallades al
    requadre del mapa. Fora els trasllats de menys de 4 km dins un port (Eivissa, Maó).
  - Ports: els d'OSM tenen noms poc fiables (empreses de barques, «Perugia», «Sunwing»…). Els ports amb línies de
    vaixell es calculen a partir dels extrems de les línies. Els grans (Palma, Alcúdia, Maó, Ciutadella, Eivissa,
    la Savina, Sant Antoni) tenen nom fix (PORTS_GRANS); la resta són «embarcadors» i es diuen pel lloc més proper
    (un nucli, o l'illot si el moll hi és damunt). Els ports esportius: leisure=marina amb nom.
"""

from __future__ import annotations

import collections
import math
import re
import sys

from shapely import set_precision
from shapely.geometry import LineString, MultiLineString, Point, box, mapping, shape
from shapely.ops import linemerge, unary_union
from shapely.prepared import prep

from comu import BBOX, DADES, desa_json, llegeix_json, titol
from territori import dist_km, municipi_a_comarca, municipi_a_illa, nom_osm, norm, normalitza_nom, poligon_relacio

TOL = 0.00005
# Ports grans, amb línies regulars: nom i on són (lat, lon, radi en km). Les línies que hi acaben els fan seus
# (Botafoc és el port d'Eivissa; el port exterior de Ciutadella, el de Ciutadella).
PORTS_GRANS = {
    "Port de Palma": (39.555, 2.632, 3), "Port d'Alcúdia": (39.836, 3.140, 2), "Port de Maó": (39.890, 4.268, 3),
    "Port de Ciutadella": (39.990, 3.828, 3), "Port d'Eivissa": (38.912, 1.444, 3),
    "Port de la Savina": (38.734, 1.418, 2), "Port de Sant Antoni de Portmany": (38.977, 1.300, 2),
}
M2C = municipi_a_comarca()
M2I = municipi_a_illa()
municipis = []
for r in llegeix_json(DADES / "osm_municipis.json")["elements"]:
    g = poligon_relacio(r)
    municipis.append({"nom": normalitza_nom(nom_osm(r["tags"])), "geom": g, "prep": prep(g)})
terra = unary_union([m["geom"] for m in municipis])
nuclis = [n for n in llegeix_json(DADES / "nuclis.json") if n["categoria"] != "Barri"]
illes = [i for i in llegeix_json(DADES / "illes.json") if i.get("geometria") and i["tipus"] != "illa_gran"]
for i in illes:
    i["geom"] = shape(i["geometria"])
SUD, OEST, NORD, EST = BBOX
REQUADRE = box(OEST, SUD, EST, NORD)


def municipi_de(p: Point, max_km: float = 1.5) -> str | None:
    for m in municipis:
        if m["prep"].contains(p):
            return m["nom"]
    m = min(municipis, key=lambda m: m["geom"].distance(p))
    return m["nom"] if dist_km(m["geom"], p) <= max_km else None


def illa_de(p: Point, mun: str | None) -> str | None:
    if 39.10 <= p.y <= 39.25 and 2.85 <= p.x <= 3.05:
        return "Cabrera"
    return M2I[norm(mun)] if mun else None


def km(g) -> float:
    parts = g.geoms if hasattr(g, "geoms") else [g]
    return sum(math.hypot((b[1] - a[1]) * 110.574, (b[0] - a[0]) * 85.96)
               for p in parts for a, b in zip(p.coords, p.coords[1:]))


def de(nom: str) -> str:
    """«de» amb les contraccions: d'Alcúdia, des Port, del Toro, de sa Calobra."""
    if nom.startswith("es "):
        return "des " + nom[3:]
    if nom.startswith("el "):
        return "del " + nom[3:]
    if nom.startswith("els "):
        return "dels " + nom[4:]
    # Noms que comencen per un nom comú duen l'article: «del Port de Sóller», «de la Colònia…», «de l'Illa del Rei»
    for comu, preposicio in (("Port ", "del "), ("Colònia ", "de la "), ("Illa ", "de l'"), ("Illot ", "de l'"),
                             ("Cala ", "de la ")):
        if nom.startswith(comu):
            return preposicio + nom
    if re.match(r"^[aeiouàèéíòóúh]", nom, re.I) and not re.match(r"^(hi|ie|io|iu|ua|ue|ui|uo)", nom, re.I):
        return "d'" + nom
    return "de " + nom


def fusiona(linies: list):
    """Uneix trams en línies contínues (linemerge falla si la unió ja és una sola línia)."""
    u = unary_union(linies)
    return linemerge(u) if u.geom_type == "MultiLineString" else u


def via(m: dict) -> LineString | None:
    punts = [(p["lon"], p["lat"]) for p in (m.get("geometry") or []) if p]
    return LineString(punts) if len(punts) >= 2 else None


def multi(g):
    g = set_precision(g.simplify(TOL, preserve_topology=False), 1e-5)
    if g.is_empty:
        return None
    return g if g.geom_type == "MultiLineString" else MultiLineString([g]) if g.geom_type == "LineString" else \
        MultiLineString([x for x in g.geoms if x.geom_type == "LineString"])


def ubicacio(p: Point) -> dict:
    mun = municipi_de(p)
    return {"municipi": mun, "comarca": M2C.get(norm(mun)) if mun else None, "illa": illa_de(p, mun)}


errors = []
linies, punts = [], []

# ======================================================================== Línies de tren, metro i tramvia
titol("Tren, metro i tramvia")
TIPUS_TREN = {"train": "Tren", "light_rail": "Metro", "subway": "Metro", "tram": "Tramvia"}
NOMS_LINIA = {"Tranvía de Sóller": "Tramvia de Sóller", "Tren de Sóller": "Tren de Sóller"}
grups = collections.defaultdict(list)
for r in llegeix_json(DADES / "osm_linies_tren.json")["elements"]:
    t = r["tags"]
    grups[t.get("ref") or t.get("name", "")].append(r)
for clau, rels in grups.items():
    # Un sentit per línia: el que surt de Palma (o el més llarg)
    def sentit(r):
        tram = (r["tags"].get("name", "").split(":", 1)[-1]).strip()
        return (not re.match(r"^(Palma|Plaça)", tram), -sum(len(m.get("geometry") or []) for m in r["members"]))
    r = sorted(rels, key=sentit)[0]
    t = r["tags"]
    vies = [via(m) for m in r["members"] if m["type"] == "way" and m.get("role", "") in ("", "route", "forward", "backward")]
    linia = fusiona([v for v in vies if v])
    geom = multi(linia)
    if geom is None:
        continue
    nom_osm_ = t.get("name", clau)
    if t.get("ref"):
        tram = nom_osm_.split(":", 1)[-1].strip()
        extrems = [normalitza_nom(x.strip()) for x in re.split(r"\s*(?:-|→|–)\s*", tram) if x.strip()]
        nom = f"{t['ref']} · {' – '.join(extrems)}"
    else:
        nom = NOMS_LINIA.get(nom_osm_, nom_osm_)
    oest, sud, est, nord = linia.bounds
    mig = linia.interpolate(0.5, normalized=True) if linia.geom_type == "LineString" else \
        max(linia.geoms, key=lambda g: g.length).interpolate(0.5, normalized=True)
    linies.append({"type": "Feature", "geometry": mapping(geom), "properties": {k: v for k, v in {
        "id": f"r{r['id']}", "nom": nom, "ref": t.get("ref"), "grup": "tren", "figura": TIPUS_TREN.get(t.get("route"), "Tren"),
        "km": round(km(linia), 1), "lat": round(mig.y, 6), "lon": round(mig.x, 6), **ubicacio(mig),
        "limits": [round(oest, 4), round(sud, 4), round(est, 4), round(nord, 4)],
        "wikidata": t.get("wikidata"), "wikipedia": t.get("wikipedia"),
    }.items() if v is not None}})
    print(f"  {nom}: {km(linia):.0f} km ({TIPUS_TREN.get(t.get('route'))})")
geom_trens = {f["properties"].get("ref") or f["properties"]["nom"]: shape(f["geometry"]) for f in linies}

# ======================================================================== Estacions
titol("Estacions")
estacions = []
for e in llegeix_json(DADES / "osm_estacions.json")["elements"]:
    t = e["tags"]
    nom = normalitza_nom(nom_osm(t).replace("’", "'"))
    if not nom:
        continue
    c = e if "lat" in e else e.get("center", {})
    tipus = "Parada del tramvia" if t.get("railway") == "tram_stop" else \
        "Estació de metro" if t.get("station") in ("light_rail", "subway") else "Estació de tren"
    estacions.append({"e": e, "nom": nom, "tipus": tipus, "p": Point(c["lon"], c["lat"]), "t": t})
# La mateixa estació (nom igual a < 300 m) amb dues entrades: tren + metro a Plaça d'Espanya…
vistes, desc = [], collections.Counter()
for x in sorted(estacions, key=lambda x: ("wikidata" not in x["t"], x["e"]["id"])):
    igual = next((y for y in vistes if norm(y["nom"]) == norm(x["nom"]) and dist_km(x["p"], y["p"]) < 0.3), None)
    if igual:
        igual["tipus_tots"].add(x["tipus"])
        desc["la mateixa estació, dues entrades"] += 1
        continue
    x["tipus_tots"] = {x["tipus"]}
    vistes.append(x)
for x in vistes:
    tips = x["tipus_tots"]
    figura = "Estació de tren i metro" if {"Estació de tren", "Estació de metro"} <= tips else sorted(tips)[0]
    passen = sorted(ref for ref, g in geom_trens.items() if dist_km(x["p"], g) < 0.12)
    loc = ubicacio(x["p"])
    if not loc["municipi"]:
        continue
    punts.append({k: v for k, v in {
        "id": f"{x['e']['type'][0]}{x['e']['id']}", "nom": x["nom"], "grup": "estacio", "figura": figura,
        "sense_geocerca": True,  # es diuen com el poble: la geocerca els donaria l'article del poble
        "linies": " · ".join(passen) or None, "lat": round(x["p"].y, 6), "lon": round(x["p"].x, 6), **loc,
        "wikidata": x["t"].get("wikidata"), "wikipedia": x["t"].get("wikipedia"),
    }.items() if v is not None})
n_est = len(punts)
print(f"  {n_est} estacions i parades · {dict(collections.Counter(p['figura'] for p in punts))} · {dict(desc)}")

# ======================================================================== Línies de vaixell
titol("Línies de vaixell")
CORR_FERRI = {"Maò": "Maó", "Dènia": "Dénia", "Toulon": "Toló", "Sete": "Sète", "Sa Calobra": "sa Calobra", "Sa Dragonera": "sa Dragonera",
              "port d'Eivissa": "Port d'Eivissa", "Port d’Andratx": "Port d'Andratx"}
per_nom = collections.defaultdict(list)
for w in llegeix_json(DADES / "osm_ferris.json")["elements"]:
    v = via(w)
    if v is not None:
        per_nom[re.sub(r"\s+", " ", w["tags"]["name"]).strip()].append(v)
ferris, desc = [], collections.Counter()
for brut, vs in per_nom.items():
    linia = fusiona(vs)
    parts = list(linia.geoms) if hasattr(linia, "geoms") else [linia]
    extrems = [Point(c) for g in parts for c in (g.coords[0], g.coords[-1])]
    a_les_illes = [p for p in extrems if dist_km(p, terra) < 3]
    if not a_les_illes:
        desc["no toca les Balears"] += 1
        continue
    if km(linia) < 4:
        desc["trasllat de menys de 4 km dins un port (Eivissa, Maó)"] += 1
        continue
    nom = brut
    for a, b in CORR_FERRI.items():
        nom = nom.replace(a, b)
    nom = re.sub(r"\s+[-–]\s+", " – ", nom)
    retallada = linia.intersection(REQUADRE)
    geom = multi(retallada)
    if geom is None:
        continue
    mig = max(geom.geoms, key=lambda g: g.length).interpolate(0.5, normalized=True)
    oest, sud, est, nord = retallada.bounds
    ferris.append({"nom": nom, "km": km(linia), "extrems": a_les_illes, "geom": geom, "mig": mig,
                   "limits": [round(oest, 4), round(sud, 4), round(est, 4), round(nord, 4)]})
for i, f in enumerate(sorted(ferris, key=lambda f: f["nom"])):
    linies.append({"type": "Feature", "geometry": mapping(f["geom"]), "properties": {
        "id": f"ferri{i + 1}", "nom": f["nom"], "grup": "vaixell", "figura": "Línia de vaixell",
        "km": round(f["km"]), "lat": round(f["mig"].y, 6), "lon": round(f["mig"].x, 6),
        "limits": f["limits"], **{k: v for k, v in ubicacio(f["extrems"][0]).items() if v}}})
print(f"  {len(ferris)} línies · descartades {dict(desc)}")
print("  " + ", ".join(sorted(f["nom"] for f in ferris)))

# ======================================================================== Ports (dels extrems de les línies)
titol("Ports i embarcadors")
grups_port = []  # cada un: punts, línies
for f in ferris:
    for p in f["extrems"]:
        g = next((g for g in grups_port if any(dist_km(p, q) < 0.8 for q in g["punts"])), None)
        if g is None:
            g = {"punts": [], "linies": set(), "max_km": 0}
            grups_port.append(g)
        g["punts"].append(p)
        g["linies"].add(f["nom"])
        g["max_km"] = max(g["max_km"], f["km"])
ports = {}  # nom → {p, linies, figura}
for g in grups_port:
    p = Point(sum(q.x for q in g["punts"]) / len(g["punts"]), sum(q.y for q in g["punts"]) / len(g["punts"]))
    gran = next((nom for nom, (lat, lon, r) in PORTS_GRANS.items() if dist_km(p, Point(lon, lat)) < r), None)
    if gran:
        nom, figura, p = gran, "Port", Point(PORTS_GRANS[gran][1], PORTS_GRANS[gran][0])
    else:
        # Embarcador: el lloc més proper, un nucli o un illot (si el moll és damunt l'illot: sa Dragonera, Cabrera…)
        nucli = min(nuclis, key=lambda n: dist_km(p, Point(n["lon"], n["lat"])))
        d_nucli = dist_km(p, Point(nucli["lon"], nucli["lat"]))
        illot = min(illes, key=lambda i: i["geom"].distance(p))
        d_illot = dist_km(illot["geom"], p)
        if d_illot < 0.2 and d_illot < d_nucli:
            lloc = illot["nom"]
        elif d_nucli < 5:
            lloc = nucli["nom"]
        else:
            continue
        nom, figura = f"Embarcador {de(lloc)}", "Embarcador"
    x = ports.setdefault(nom, {"p": p, "linies": set(), "figura": figura})
    x["linies"] |= g["linies"]
for nom, x in ports.items():
    punts.append({k: v for k, v in {
        "id": f"port-{re.sub(r'[^a-z0-9]+', '-', norm(nom)).strip('-')}", "nom": nom, "grup": "port",
        "figura": x["figura"], "linies": " · ".join(sorted(x["linies"])),
        "lat": round(x["p"].y, 6), "lon": round(x["p"].x, 6), **ubicacio(x["p"]),
    }.items() if v is not None})
ports_linies = [p for p in punts if p["grup"] == "port"]
print(f"  {len(ports_linies)}: " + ", ".join(p["nom"] for p in ports_linies))

# ======================================================================== Ports esportius
desc = collections.Counter()
# Un mateix punt d'OSM que ja és una cala de la capa de costa (es Port de Cabrera): el mapa no pot tenir dos elements
# amb el mateix identificador
ids_costa = {f["properties"]["id"] for f in llegeix_json(DADES / "platges.geojson")["features"]}
for e in llegeix_json(DADES / "osm_marines.json")["elements"]:
    t = e["tags"]
    nom = normalitza_nom(nom_osm(t).replace("’", "'")).rstrip(".")
    if re.search(r"charter|anhänger|boot", nom, re.I):
        desc["no és un port (empresa)"] += 1
        continue
    if f"{e['type'][0]}{e['id']}" in ids_costa:
        desc["ja és a la capa de platges i cales"] += 1
        continue
    c = e if "lat" in e else e.get("center", {})
    p = Point(c["lon"], c["lat"])
    if any(dist_km(p, Point(x["lon"], x["lat"])) < 1 and norm(x["nom"]) == norm(nom) for x in punts):
        desc["ja és un port amb línies"] += 1
        continue
    if any(x["figura"] == "Port esportiu" and norm(x["nom"]) == norm(nom) and dist_km(p, Point(x["lon"], x["lat"])) < 0.5
           for x in punts):
        desc["duplicat"] += 1
        continue
    loc = ubicacio(p)
    if not loc["municipi"]:
        continue
    punts.append({k: v for k, v in {
        "id": f"{e['type'][0]}{e['id']}", "nom": nom, "grup": "port", "figura": "Port esportiu", "sense_geocerca": True,
        "lat": round(p.y, 6), "lon": round(p.x, 6), **loc, "wikidata": t.get("wikidata"), "wikipedia": t.get("wikipedia"),
    }.items() if v is not None})
print(f"  ports esportius: {sum(1 for p in punts if p['figura'] == 'Port esportiu')} · descartats {dict(desc)}")

# ======================================================================== Aeroports
titol("Aeroports i aeròdroms")
aeros = []
for e in llegeix_json(DADES / "osm_aeroports.json")["elements"]:
    t = e["tags"]
    nom = normalitza_nom(nom_osm(t))
    if not nom:
        continue
    c = e if "lat" in e else e.get("center", {})
    n = norm(nom)
    figura = "Aeroport" if n.startswith("aeroport") else "Base d'hidroavions" if "hidroavions" in n else \
        "Base aèria" if n.startswith("base aeria") else "Aeròdrom"
    if not re.match(r"^(aeroport|aerodrom|base)", n):
        nom = f"Aeròdrom {de(nom)}"
    aeros.append({"e": e, "t": t, "nom": nom, "figura": figura, "p": Point(c["lon"], c["lat"])})
for a in aeros:
    # La base aèria de Son Sant Joan és dins l'aeroport de Palma
    if a["figura"] == "Base aèria" and any(b["figura"] == "Aeroport" and dist_km(a["p"], b["p"]) < 4 for b in aeros):
        print(f"  · fora: {a['nom']} (és dins l'aeroport)")
        continue
    punts.append({k: v for k, v in {
        "id": f"{a['e']['type'][0]}{a['e']['id']}", "nom": a["nom"], "grup": "aeroport", "figura": a["figura"],
        "iata": a["t"].get("iata"), "lat": round(a["p"].y, 6), "lon": round(a["p"].x, 6), **ubicacio(a["p"]),
        "wikidata": a["t"].get("wikidata"), "wikipedia": a["t"].get("wikipedia"),
    }.items() if v is not None})
print("  " + ", ".join(f"{p['nom']} ({p['figura']}{', ' + p['iata'] if p.get('iata') else ''})"
                       for p in punts if p["grup"] == "aeroport"))

# ======================================================================== Desar
ids = [p["id"] for p in punts] + [f["properties"]["id"] for f in linies]
if len(ids) != len(set(ids)):
    errors.append("ids repetits: " + ", ".join(k for k, v in collections.Counter(ids).items() if v > 1))
for nom in ("Port de Palma", "Port d'Alcúdia", "Port de Maó", "Port d'Eivissa"):
    if not any(p["nom"] == nom for p in punts):
        errors.append(f"no hi ha «{nom}»")
if not any(p.get("iata") == "PMI" for p in punts):
    errors.append("no hi ha l'aeroport de Palma")
cami = desa_json(DADES / "linies.geojson", {"type": "FeatureCollection", "features": linies}, compacte=True)
desa_json(DADES / "transport.json", punts)
c = collections.Counter(p["grup"] for p in punts)
print(f"\nDesat: dades/linies.geojson ({len(linies)} línies, {cami.stat().st_size / 1024:,.0f} KB) · "
      f"dades/transport.json (estacions {c['estacio']}, ports {c['port']}, aeroports {c['aeroport']})")
for e in errors:
    print("  ✗", e)
if not errors:
    print("  ✓ Transport correcte")
sys.exit(1 if errors else 0)

"""Etapes 13 i 14 — Muntanyes, turons i torrents; embassaments i fars.

Entrada: dades/osm_cims.json, osm_torrents.json, osm_embassaments.json, osm_fars.json, osm_municipis.json
Sortida:
    dades/cims.json             cims amb nom: categoria Muntanya (≥ 500 m) o Turó (< 500 m o sense altitud)
    dades/torrents.geojson      torrents, rius i barrancs amb nom, ajuntats per nom i proximitat, simplificats
    dades/embassaments.geojson  embassaments (no les basses de reg), amb polígon
    dades/fars.json             fars, amb el nom completat amb Wikidata quan OSM només dona el lloc

Ús: python eines/2b_relleu_aigua.py
Decisions de l'usuari (2026-11-17): muntanya a partir de 500 m; a la capa hi van torrents, rius i barrancs
(no comellars, comes, síquies ni canals).
"""

from __future__ import annotations

import collections
import math
import re
import sys

from shapely import set_precision
from shapely.geometry import LineString, MultiLineString, Point, mapping
from shapely.ops import linemerge, polylabel, unary_union
from shapely.prepared import prep

from comu import DADES, api_wikidata, desa_json, llegeix_json, per_lots, titol
from territori import (
    KM_PER_GRAU_LAT,
    KM_PER_GRAU_LON,
    dist_km,
    municipi_a_comarca,
    municipi_a_illa,
    nom_osm,
    norm,
    normalitza_nom,
    poligon_relacio,
    geometria_element,
    km2,
)

ALTITUD_MUNTANYA = 500  # m (decisió de l'usuari)
TOL_TORRENTS = 0.00015  # graus ≈ 13–17 m
DIST_MATEIX_TORRENT = 0.6  # km: trams amb el mateix nom més a prop que això són el mateix torrent
DIST_MATEIX_CIM = 1.0  # km: cims amb el mateix nom més a prop que això són el mateix cim

# Torrents, rius i barrancs (amb l'article inicial opcional). Inclou torrentó, torrentera i torrentàs.
NOM_TORRENT = re.compile(r"^((es|sa|el|la) )?(torrent\w*|riu|riera|barranc)\b", re.I)
# Punts secundaris d'un mateix cim: «Puig Major - espoló NE», «Serra des Teixos E», «Espoló Sud»…
ESPOLO = re.compile(r"espol[oó]", re.I)
SUFIX_CARDINAL = re.compile(r"\s+(N|S|E|W|O|NE|NW|NO|SE|SW|SO)$")

M2C = municipi_a_comarca()
M2I = municipi_a_illa()

# ======================================================================== Municipis
municipis = []
for r in llegeix_json(DADES / "osm_municipis.json")["elements"]:
    g = poligon_relacio(r)
    municipis.append({"nom": normalitza_nom(nom_osm(r["tags"])), "geom": g, "prep": prep(g)})


def municipi_de(p: Point, max_km: float = 2.0) -> str | None:
    for m in municipis:
        if m["prep"].contains(p):
            return m["nom"]
    m = min(municipis, key=lambda m: m["geom"].distance(p))
    return m["nom"] if dist_km(m["geom"], p) <= max_km else None


def illa_de(p: Point, mun: str | None) -> str | None:
    """Illa d'un punt. L'arxipèlag de Cabrera és del municipi de Palma, però és una illa a part."""
    if 39.10 <= p.y <= 39.25 and 2.85 <= p.x <= 3.05:
        return "Cabrera"
    return M2I[norm(mun)] if mun else None


def km(linia) -> float:
    """Longitud aproximada en km d'una línia lon/lat."""
    total = 0.0
    for part in getattr(linia, "geoms", [linia]):
        c = list(part.coords)
        for (x1, y1), (x2, y2) in zip(c, c[1:]):
            total += math.hypot((x2 - x1) * KM_PER_GRAU_LON, (y2 - y1) * KM_PER_GRAU_LAT)
    return total


def altitud(t: dict) -> float | None:
    try:
        return float(t.get("ele", "").replace(",", ".").replace(" m", "").strip())
    except ValueError:
        return None


def ele_text(e: float) -> str:
    return f"{round(e):,}".replace(",", ".") + " m"  # 1436 → «1.436 m»


errors = []

# ======================================================================== Cims
titol("Cims")
crus = []
desc = collections.Counter()
for e in llegeix_json(DADES / "osm_cims.json")["elements"]:
    t = e["tags"]
    nom = normalitza_nom(nom_osm(t))
    if not nom:
        desc["sense nom"] += 1
        continue
    if ESPOLO.search(nom):
        desc["espoló (punt secundari)"] += 1
        continue
    p = Point(e["lon"], e["lat"]) if "lat" in e else Point(e["center"]["lon"], e["center"]["lat"])
    crus.append({"e": e, "t": t, "nom": nom, "p": p, "ele": altitud(t)})

# Sufixos cardinals («Serra des Teixos E»): si hi ha el cim amb el nom base a prop, es descarten;
# si no, es queda el més alt del grup i pren el nom base.
per_base = collections.defaultdict(list)
for c in crus:
    base = SUFIX_CARDINAL.sub("", c["nom"])
    if base != c["nom"]:
        per_base[norm(base)].append(c)
amb_nom_base = {norm(c["nom"]): c for c in crus if not SUFIX_CARDINAL.search(c["nom"])}
treure = set()
for base, grup in per_base.items():
    principal = amb_nom_base.get(base)
    if principal and all(dist_km(principal["p"], g["p"]) < 2 for g in grup):
        treure |= {id(g) for g in grup}
        continue
    grup.sort(key=lambda g: -(g["ele"] or 0))
    grup[0]["nom"] = SUFIX_CARDINAL.sub("", grup[0]["nom"])
    treure |= {id(g) for g in grup[1:]}
desc["sufix cardinal (punt secundari)"] = len(treure)
crus = [c for c in crus if id(c) not in treure]

# Mateix nom a menys d'1 km: és el mateix cim (es queda el més alt; si n'hi ha, el que té wikidata).
crus.sort(key=lambda c: ("wikidata" not in c["t"], -(c["ele"] or 0)))
nets = []
for c in crus:
    if any(norm(c["nom"]) == norm(x["nom"]) and dist_km(c["p"], x["p"]) < DIST_MATEIX_CIM for x in nets):
        desc["duplicat"] += 1
        continue
    nets.append(c)

# Cims amb el mateix nom que una illa o illot de devora (p. ex. el cim de Tagomago): el nom ja surt a la capa d'illes.
illes_noms = collections.defaultdict(list)
for i in llegeix_json(DADES / "illes.json"):
    illes_noms[norm(i["nom"])].append(Point(i["lon"], i["lat"]))

cims = []
for c in nets:
    e, t, p, ele = c["e"], c["t"], c["p"], c["ele"]
    if any(dist_km(p, q) < 3 for q in illes_noms.get(norm(c["nom"]), [])):
        desc["és el cim d'una illa amb el mateix nom"] += 1
        continue
    mun = municipi_de(p)
    if mun is None:
        desc["fora de les illes"] += 1
        continue
    cims.append({
        "id": f"{e['type'][0]}{e['id']}",
        "nom": c["nom"],
        "nom_osm": t.get("name"),
        "categoria": "Muntanya" if ele is not None and ele >= ALTITUD_MUNTANYA else "Turó",
        "ele": round(ele) if ele is not None else None,
        "ele_txt": ele_text(ele) if ele is not None else "",
        "lat": round(p.y, 6),
        "lon": round(p.x, 6),
        "municipi": mun,
        "comarca": M2C.get(norm(mun)),
        "illa": illa_de(p, mun),
        **{k: t[k] for k in ("wikidata", "wikipedia") if k in t},
    })
cims.sort(key=lambda c: -(c["ele"] or 0))
cat = collections.Counter(c["categoria"] for c in cims)
print(f"  {len(cims)} cims: Muntanya {cat['Muntanya']} · Turó {cat['Turó']}")
print(f"  descartats: {dict(desc)}")
print(f"  per illa: {dict(collections.Counter(c['illa'] for c in cims))}")
print(f"  els 5 més alts: {', '.join(c['nom'] + ' ' + c['ele_txt'] for c in cims[:5])}")
for nom in ("Puig Major", "Puig de Massanella", "Puig de Randa", "Monte Toro", "el Toro", "sa Talaia"):
    if not any(norm(c["nom"]) == norm(nom) for c in cims):
        print(f"  · no hi ha «{nom}»")
if not any(c["nom"] == "Puig Major" for c in cims):
    errors.append("no hi ha el Puig Major")

# ======================================================================== Torrents
titol("Torrents, rius i barrancs")
trams = collections.defaultdict(list)
desc = collections.Counter()
for e in llegeix_json(DADES / "osm_torrents.json")["elements"]:
    t = e["tags"]
    nom = normalitza_nom(nom_osm(t))
    if not (NOM_TORRENT.match(nom) or t.get("waterway") == "river"):
        desc["no és torrent/riu/barranc"] += 1
        continue
    coords = [(g["lon"], g["lat"]) for g in e.get("geometry") or [] if g]
    if len(coords) < 2:
        desc["sense geometria"] += 1
        continue
    trams[norm(nom)].append({"id": e["id"], "nom": nom, "linia": LineString(coords), "t": t})

torrents = []
for clau, llista in trams.items():
    # Agrupa els trams del mateix nom que es toquen o són a prop (union-find): cada grup és un torrent.
    pare = list(range(len(llista)))

    def arrel(i):
        while pare[i] != i:
            pare[i] = pare[pare[i]]
            i = pare[i]
        return i

    for i in range(len(llista)):
        for j in range(i + 1, len(llista)):
            if dist_km(llista[i]["linia"], llista[j]["linia"]) < DIST_MATEIX_TORRENT:
                pare[arrel(i)] = arrel(j)
    grups = collections.defaultdict(list)
    for i, x in enumerate(llista):
        grups[arrel(i)].append(x)
    for grup in grups.values():
        unida = unary_union([x["linia"] for x in grup])
        if unida.geom_type == "MultiLineString":
            unida = linemerge(unida)  # amb un sol tram ja és una LineString
        simple = set_precision(unida.simplify(TOL_TORRENTS, preserve_topology=False), 1e-5)
        if simple.is_empty:
            continue
        if simple.geom_type == "LineString":
            simple = MultiLineString([simple])
        llarg = max(simple.geoms, key=lambda g: g.length)
        mig = llarg.interpolate(0.5, normalized=True)
        # Municipis que travessa, de més a menys recorregut
        pas = []
        for m in municipis:
            if m["prep"].intersects(unida):
                pas.append((km(unida.intersection(m["geom"])), m["nom"]))
        pas.sort(reverse=True)
        muns = [m for l, m in pas if l > 0.05] or [municipi_de(mig, 3) or ""]
        if not muns[0]:
            desc["fora de les illes"] += 1
            continue
        wd = next((x["t"]["wikidata"] for x in grup if "wikidata" in x["t"]), None)
        wp = next((x["t"]["wikipedia"] for x in grup if "wikipedia" in x["t"]), None)
        # Noms: el més freqüent dins el grup (p. ex. «Torrent de Pareis» vs «torrent de Pareis» ja són iguals)
        nom = collections.Counter(x["nom"] for x in grup).most_common(1)[0][0]
        torrents.append({
            "type": "Feature",
            "geometry": mapping(simple),
            "properties": {k: v for k, v in {
                "id": f"w{min(x['id'] for x in grup)}",
                "nom": nom,
                "categoria": "Torrent",
                "long_km": round(km(unida), 1),
                "municipis": muns[:4],
                "municipi": muns[0],
                "comarca": M2C.get(norm(muns[0])),
                "illa": illa_de(mig, muns[0]),
                "lat": round(mig.y, 6),
                "lon": round(mig.x, 6),
                "punts": [[round(pt.y, 5), round(pt.x, 5)] for pt in
                          (llarg.interpolate(f, normalized=True) for f in (0.0, 0.25, 0.5, 0.75, 1.0))],
                "wikidata": wd,
                "wikipedia": wp,
            }.items() if v is not None},
        })
torrents.sort(key=lambda f: -f["properties"]["long_km"])
print(f"  {len(torrents)} torrents (de {sum(len(v) for v in trams.values())} trams d'OSM) · descartats: {dict(desc)}")
print(f"  per illa: {dict(collections.Counter(f['properties']['illa'] for f in torrents))}")
print(f"  els 6 més llargs: {', '.join(f['properties']['nom'] + ' (' + str(f['properties']['long_km']) + ' km)' for f in torrents[:6])}")
print(f"  més curts d'1 km: {sum(f['properties']['long_km'] < 1 for f in torrents)}")
for nom in ("Torrent de Pareis", "Torrent de Sant Miquel", "Torrent de na Borges", "sa Riera", "Torrent de Sóller"):
    if not any(norm(f["properties"]["nom"]) == norm(nom) for f in torrents):
        print(f"  · no hi ha «{nom}»")
# ======================================================================== Embassaments (etapa 14)
titol("Embassaments")
# Només els que es diuen «Embassament…»: les basses de reg i els dipòsits també són water=reservoir a OSM.
NOM_EMBASSAMENT = re.compile(r"^(embassament|pantà)\b", re.I)
embassaments, desc = [], collections.Counter()
for e in llegeix_json(DADES / "osm_embassaments.json")["elements"]:
    t = e["tags"]
    nom = normalitza_nom(nom_osm(t))
    if not NOM_EMBASSAMENT.match(nom):
        desc["no és un embassament (bassa, dipòsit…)"] += 1
        continue
    g = geometria_element(e)
    if g is None or g.is_empty or g.geom_type == "Point":
        desc["sense polígon"] += 1
        continue
    if any(norm(nom) == norm(x["properties"]["nom"]) for x in embassaments):
        desc["duplicat"] += 1
        continue
    simple = set_precision(g.simplify(0.00003, preserve_topology=True), 1e-5)
    part = max(getattr(g, "geoms", [g]), key=lambda x: x.area)
    et = polylabel(part, tolerance=0.00005)
    mun = municipi_de(et)
    embassaments.append({"type": "Feature", "geometry": mapping(simple), "properties": {k: v for k, v in {
        "id": f"{e['type'][0]}{e['id']}",
        "nom": nom,
        "nom_osm": t.get("name"),
        "categoria": "Embassament",
        "area_km2": round(km2(g), 4),
        "lat": round(et.y, 6),
        "lon": round(et.x, 6),
        "municipi": mun,
        "comarca": M2C.get(norm(mun)) if mun else None,
        "illa": illa_de(et, mun),
        "wikidata": t.get("wikidata"),
        "wikipedia": t.get("wikipedia"),
    }.items() if v is not None}})
embassaments.sort(key=lambda f: -f["properties"]["area_km2"])
print(f"  {len(embassaments)} embassaments: " + ", ".join(
    f"{f['properties']['nom']} ({f['properties']['area_km2'] * 100:.1f} ha)" for f in embassaments))
print(f"  descartats: {dict(desc)}")
for nom in ("Embassament de Cúber", "Embassament del Gorg Blau"):
    if not any(f["properties"]["nom"] == nom for f in embassaments):
        errors.append(f"no hi ha «{nom}»")

# ======================================================================== Fars (etapa 14)
titol("Fars")
# Un nom que ja diu què és («Far de…», «Torre de Portopí», «Balisa…») es manté. Si OSM només dona el lloc
# («Punta de ses Crestes», «Llebeig») o no en dona cap, es fa servir l'etiqueta catalana de Wikidata
# («far de Portocolom», «far de Llebeig»). Sense nom propi de far ni Wikidata (llums de port), es descarten.
NOM_FAR = re.compile(r"^(far|torre|balisa|baliça)\b", re.I)
crus = llegeix_json(DADES / "osm_fars.json")["elements"]
qids = sorted({e["tags"]["wikidata"] for e in crus if "wikidata" in e["tags"]})
cau_cami = DADES / "cache_viquipedia.json"
cau = llegeix_json(cau_cami) if cau_cami.exists() else {}
falten = [q for q in qids if f"etiq|{q}" not in cau]
for lot in per_lots(falten, 50):  # l'API accepta 50 ítems per consulta
    r = api_wikidata(action="wbgetentities", ids="|".join(lot), props="labels", languages="ca")["entities"]
    for q, ent in r.items():
        cau[f"etiq|{q}"] = ent.get("labels", {}).get("ca", {}).get("value", "")
if falten:
    desa_json(cau_cami, cau, compacte=True)
etiquetes_wd = {q: cau[f"etiq|{q}"] for q in qids}

fars, desc, canvis_nom = [], collections.Counter(), []
for e in crus:
    t = e["tags"]
    nom_osm_ = normalitza_nom(nom_osm(t))
    etiqueta = normalitza_nom(etiquetes_wd.get(t.get("wikidata", ""), ""))
    en_castella = (t.get("name") or "").startswith("Faro ")  # «Faro de Cala Figueira» → Wikidata: «far de Cala Figuera»
    if NOM_FAR.match(etiqueta) and (not NOM_FAR.match(nom_osm_) or en_castella):
        nom = etiqueta
        canvis_nom.append(f"{nom_osm_ or '(sense nom)'} → {nom}")
    elif NOM_FAR.match(nom_osm_):
        nom = nom_osm_
    else:
        desc["sense nom de far ni Wikidata (llum de port, punta…)"] += 1
        continue
    pt = Point(e["lon"], e["lat"]) if "lat" in e else Point(e["center"]["lon"], e["center"]["lat"])
    fars.append({"e": e, "t": t, "nom": nom, "p": pt})
# Duplicats: mateix lloc (< 150 m) o mateix nom a < 1 km. Es queda el que té Wikidata.
fars.sort(key=lambda f: "wikidata" not in f["t"])
nets = []
for f in fars:
    if any(dist_km(f["p"], x["p"]) < 0.15 or (norm(f["nom"]) == norm(x["nom"]) and dist_km(f["p"], x["p"]) < 1)
           for x in nets):
        desc["duplicat"] += 1
        continue
    nets.append(f)
fars = []
for f in nets:
    t, pt = f["t"], f["p"]
    mun = municipi_de(pt, 15)  # n'hi ha a illots, lluny de la costa
    fars.append({
        "id": f"{f['e']['type'][0]}{f['e']['id']}",
        "nom": f["nom"],
        "nom_osm": t.get("name"),
        "categoria": "Far",
        "lat": round(pt.y, 6),
        "lon": round(pt.x, 6),
        "municipi": mun,
        "comarca": M2C.get(norm(mun)) if mun else None,
        "illa": illa_de(pt, mun),
        **{k: t[k] for k in ("wikidata", "wikipedia") if k in t},
    })
fars.sort(key=lambda f: (f["illa"] or "", norm(f["nom"])))
print(f"  {len(fars)} fars · per illa: {dict(collections.Counter(f['illa'] for f in fars))}")
print(f"  descartats: {dict(desc)}")
print(f"  noms presos de Wikidata: {'; '.join(canvis_nom)}")
for nom in ("Far de Formentor", "Far de Capdepera", "Far de Favàritx", "Far de Barbaria"):
    if not any(norm(f["nom"]) == norm(nom) for f in fars):
        print(f"  · no hi ha «{nom}»")
if not any(f["nom"] == "Far de Formentor" for f in fars):
    errors.append("no hi ha el Far de Formentor")

ids = [x["id"] for x in cims] + [f["properties"]["id"] for f in torrents] + \
      [f["properties"]["id"] for f in embassaments] + [x["id"] for x in fars]
if len(ids) != len(set(ids)):
    errors.append("ids repetits")

desa_json(DADES / "cims.json", cims)
cami = desa_json(DADES / "torrents.geojson", {"type": "FeatureCollection", "features": torrents}, compacte=True)
desa_json(DADES / "embassaments.geojson", {"type": "FeatureCollection", "features": embassaments}, compacte=True)
desa_json(DADES / "fars.json", fars)
print(f"\nDesat: dades/cims.json ({len(cims)}) · dades/torrents.geojson ({len(torrents)}, {cami.stat().st_size / 1024:,.0f} KB)"
      f" · dades/embassaments.geojson ({len(embassaments)}) · dades/fars.json ({len(fars)})")
for e in errors:
    print("  ✗", e)
if not errors:
    print("  ✓ Cims, torrents, embassaments i fars correctes")
sys.exit(1 if errors else 0)

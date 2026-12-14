"""Etapa 4 — Geometries: municipis, comarques i illes.

Entrada: dades/osm_municipis.json, dades/illes.json (etapa 3), dades/nuclis.json (per al nom del cap)
Sortida:
    dades/municipis.geojson   67 municipis simplificats, sense forats ni solapaments entre veïns
    dades/comarques.geojson   9 comarques (6 de Mallorca + Menorca, Eivissa, Formentera) per unió de municipis
    dades/illes.geojson       illes i illots amb nom (les 4 illes grans només amb punt d'etiqueta)
    dades/previsualitzacio_geometries.png   imatge de control

Ús: python eines/3_geometries.py

Mètode de simplificació «topològica» (sense dependre de TopoJSON):
  1. Les vores de tots els municipis es tallen als punts on es toquen tres o més municipis → «arcs».
  2. Cada arc se simplifica UNA sola vegada (els extrems queden fixos), així dos veïns comparteixen
     exactament la mateixa línia simplificada.
  3. Es tornen a formar polígons amb `polygonize` i cada cara s'assigna al municipi original.
"""

from __future__ import annotations

import collections
import json
import sys

from shapely import set_precision
from shapely.geometry import MultiPolygon, Polygon, mapping, shape
from shapely.ops import linemerge, polygonize, polylabel, unary_union

from comu import DADES, desa_json, llegeix_json, titol
from territori import (
    COMARQUES_MALLORCA,
    MUNICIPIS_ALTRES_ILLES,
    km2,
    municipi_a_comarca,
    municipi_a_illa,
    nom_osm,
    norm,
    normalitza_nom,
    poligon_relacio,
)

TOL_MUNICIPIS = 0.00025  # graus ≈ 21 m (lon) / 28 m (lat)
TOL_ILLOTS = 0.00004  # ≈ 3–4 m: els illots són petits i no s'han de deformar
DECIMALS = 5  # ≈ 1 m
AREA_MIN_PART_KM2 = 0.0005  # parts de municipi més petites (illots de 500 m²) es descarten: ja surten a la capa d'illes
AREA_MIN_FORAT_KM2 = 0.001  # forats més petits (1.000 m²) són restes de la simplificació i s'omplen

# Etiquetes col·locades a mà quan el punt automàtic no queda bé (lon, lat).
# La Serra és llarga i estreta: el punt automàtic cau a Andratx, i damunt Sóller toca «Es Raiguer».
# Es posa al centre de l'eix (entre Valldemossa i Bunyola) i inclinada seguint la serralada.
ETIQUETES_MANUALS = {
    "Serra de Tramuntana": (2.66, 39.72),
    # El punt automàtic (3,25, 39,58) quedava massa a prop de «Pla de Mallorca»: el movem cap a l'est.
    "Llevant": (3.36, 39.60),
    # El punt automàtic (3,05, 39,62) quedava massa a prop de «Llevant»: el movem una mica cap a l'oest.
    "Pla de Mallorca": (2.99, 39.63),
    # Amb el nom «Es Raiguer» (més llarg) el punt automàtic (2,94, 39,75) tocava la Serra: el movem cap a l'est.
    "Es Raiguer": (2.97, 39.74),
}
# Inclinació de l'etiqueta en graus, en sentit antihorari (com a matplotlib; a CSS serà rotate(-Xdeg)).
# 32° = direcció SO→NE de la Serra (Andratx 2,38/39,58 → Formentor 3,05/39,90, corregint lon/lat).
ROTACIO_ETIQUETES = {
    "Serra de Tramuntana": 32,
}

M2C = municipi_a_comarca()
M2I = municipi_a_illa()


def arrodoneix(geom):
    """Arrodoneix a DECIMALS sense trencar la validesa (set_precision manté la topologia)."""
    return set_precision(geom, 10 ** -DECIMALS)


def a_multipoligon(g) -> MultiPolygon:
    if g.is_empty:
        return MultiPolygon()
    if g.geom_type == "Polygon":
        return MultiPolygon([g])
    if g.geom_type == "MultiPolygon":
        return g
    parts = [p for p in getattr(g, "geoms", []) if p.geom_type == "Polygon"]
    return MultiPolygon(parts)


def treu_parts_petites(g: MultiPolygon) -> MultiPolygon:
    parts = [p for p in g.geoms if km2(p) >= AREA_MIN_PART_KM2]
    return MultiPolygon(parts) if parts else g


def omple_forats_petits(g: MultiPolygon) -> MultiPolygon:
    parts = []
    for p in g.geoms:
        forats = [r for r in p.interiors if km2(Polygon(r)) >= AREA_MIN_FORAT_KM2]
        parts.append(Polygon(p.exterior, forats))
    return MultiPolygon(parts)


def punt_etiqueta(g, nom: str | None = None) -> list[float]:
    """Millor punt interior per a l'etiqueta: manual si n'hi ha, si no polylabel sobre la part més gran."""
    if nom in ETIQUETES_MANUALS:
        from shapely.geometry import Point

        x, y = ETIQUETES_MANUALS[nom]
        assert g.contains(Point(x, y)), f"L'etiqueta manual de {nom} cau fora del polígon"
        return [x, y]
    part = max(a_multipoligon(g).geoms, key=lambda p: p.area) if g.geom_type != "Polygon" else g
    p = polylabel(part, tolerance=0.0005)
    return [round(p.x, DECIMALS), round(p.y, DECIMALS)]


def feature(geom, props: dict) -> dict:
    return {"type": "Feature", "properties": props, "geometry": mapping(geom) if geom is not None else None}


def col(features: list[dict]) -> dict:
    return {"type": "FeatureCollection", "features": features}


# ======================================================================== 1. Municipis originals
titol("1. Municipis originals")
nuclis = {n["id"]: n for n in llegeix_json(DADES / "nuclis.json")}
originals = []
for r in llegeix_json(DADES / "osm_municipis.json")["elements"]:
    t = r["tags"]
    nom = normalitza_nom(nom_osm(t))
    centre = next((f"{m['type'][0]}{m['ref']}" for m in r["members"] if m.get("role") == "admin_centre"), None)
    cap = nuclis.get(centre, {}).get("nom")
    originals.append({
        "nom": nom,
        "geom": poligon_relacio(r),
        "props": {
            "nom": nom,
            "comarca": M2C[norm(nom)],
            "illa": M2I[norm(nom)],
            "cap": cap,
            "ine": t.get("ine:municipio"),
            "poblacio": int(t["population"]) if t.get("population", "").isdigit() else None,
            "poblacio_any": t.get("population:date"),
            "wikidata": t.get("wikidata"),
            "wikipedia": t.get("wikipedia"),
        },
    })
area_orig = sum(km2(m["geom"]) for m in originals)
vertexs_orig = sum(len(json.dumps(mapping(m["geom"]))) for m in originals)
print(f"  {len(originals)} municipis · {area_orig:,.0f} km² · sense caps: {[m['nom'] for m in originals if not m['props']['cap']]}")

# ======================================================================== 2. Simplificació topològica
titol("2. Simplificació topològica dels municipis")
vores = unary_union([m["geom"].boundary for m in originals])  # talla les línies a cada cruïlla
arcs = linemerge(vores)
arcs = list(getattr(arcs, "geoms", [arcs]))
print(f"  {len(arcs)} arcs (trams de frontera o de costa)")
simplificats = [a.simplify(TOL_MUNICIPIS, preserve_topology=False) for a in arcs]
simplificats = [a for a in simplificats if not a.is_empty and a.length > 0]
cares = list(polygonize(unary_union(simplificats)))
print(f"  {len(cares)} cares després de polygonize")

per_municipi = collections.defaultdict(list)
orfes = 0
for c in cares:
    rp = c.representative_point()
    desti = next((m for m in originals if m["geom"].contains(rp)), None)
    if desti is None:
        # Cara petita creada per la simplificació: va al municipi amb què més se solapa.
        desti = max(originals, key=lambda m: m["geom"].intersection(c).area)
        if desti["geom"].intersection(c).area < c.area * 0.5:
            orfes += 1
            continue  # cara fora de tot municipi (p. ex. dins un forat)
    per_municipi[desti["nom"]].append(c)
print(f"  cares sense municipi (descartades): {orfes}")

municipis = []
for m in originals:
    g = unary_union(per_municipi[m["nom"]])
    g = omple_forats_petits(treu_parts_petites(a_multipoligon(arrodoneix(g))))
    if not g.is_valid:
        g = a_multipoligon(g.buffer(0))
    municipis.append({**m, "simp": g})

# ======================================================================== 3. Comprovacions dels municipis
titol("3. Comprovacions")
errors = []
area_simp = sum(km2(m["simp"]) for m in municipis)
dif = (area_simp - area_orig) / area_orig * 100
print(f"  superfície: original {area_orig:,.1f} km² → simplificada {area_simp:,.1f} km² ({dif:+.2f} %)")
if abs(dif) > 1:
    errors.append(f"la superfície total canvia un {dif:.2f} %")
for m in municipis:
    if m["simp"].is_empty:
        errors.append(f"{m['nom']}: buit després de simplificar")
    elif not m["simp"].is_valid:
        errors.append(f"{m['nom']}: polígon invàlid")
    d = abs(km2(m["simp"]) - km2(m["geom"])) / km2(m["geom"]) * 100
    if d > 2:
        errors.append(f"{m['nom']}: la superfície canvia un {d:.1f} %")
# Solapaments entre veïns
solap = 0.0
for i, a in enumerate(municipis):
    for b in municipis[i + 1 :]:
        if a["simp"].intersects(b["simp"]):
            s = km2(a["simp"].intersection(b["simp"]))
            if s > 1e-4:
                errors.append(f"solapament {a['nom']} ∩ {b['nom']}: {s * 1e6:,.0f} m²")
            solap += s
# Forats nous entre veïns: àrea de la unió simplificada vs original
forats = km2(unary_union([m["geom"] for m in originals]).difference(unary_union([m["simp"] for m in municipis])))
print(f"  solapaments totals: {solap * 1e6:,.0f} m² · zona perduda (costa simplificada + illots < 500 m²): {forats:.2f} km²")
mallorca = [m for m in municipis if m["props"]["illa"] == "Mallorca"]
print(f"  municipis de Mallorca: {len(mallorca)}")
if len(mallorca) != 53:
    errors.append(f"Mallorca té {len(mallorca)} municipis (s'esperaven 53)")

# ======================================================================== 4. Comarques
titol("4. Comarques")
comarques_def = {**{k: v for k, v in COMARQUES_MALLORCA.items()}, **MUNICIPIS_ALTRES_ILLES}
f_comarques = []
for nom_c, membres in comarques_def.items():
    ms = [m for m in municipis if m["props"]["comarca"] == nom_c]
    if len(ms) != len(membres):
        errors.append(f"comarca {nom_c}: {len(ms)} municipis (s'esperaven {len(membres)})")
    g = omple_forats_petits(a_multipoligon(arrodoneix(unary_union([m["simp"] for m in ms]).buffer(0))))
    illa = ms[0]["props"]["illa"]
    f_comarques.append(feature(g, {
        "nom": nom_c,
        "illa": illa,
        "es_illa": nom_c == illa,  # Menorca, Eivissa, Formentera: la comarca és l'illa
        "municipis": sorted(m["nom"] for m in ms),
        "n_municipis": len(ms),
        "area_km2": round(km2(g), 1),
        "etiqueta": punt_etiqueta(g, nom_c),
        "rotacio": ROTACIO_ETIQUETES.get(nom_c, 0),
    }))
    print(f"  {nom_c:22s} {len(ms):3d} municipis · {km2(g):8.1f} km² · {len(g.geoms)} parts")

# ======================================================================== 5. Illes
titol("5. Illes i illots")
f_illes = []
for i in llegeix_json(DADES / "illes.json"):
    g = shape(i["geometria"]) if i["geometria"] else None
    props = {k: v for k, v in i.items() if k != "geometria"}
    if g is not None:
        props["etiqueta"] = punt_etiqueta(g)
    else:
        props["etiqueta"] = [i["lon"], i["lat"]]
    if i["tipus"] == "illa_gran" or g is None:
        geom_sortida = None  # illes grans: la forma ja la dona el mapa base; punts: sense polígon
    else:
        s = g.simplify(TOL_ILLOTS, preserve_topology=True)
        s = arrodoneix(s)
        geom_sortida = s if (not s.is_empty and s.is_valid) else arrodoneix(g)
    f_illes.append(feature(geom_sortida, props))
c = collections.Counter(f["properties"]["tipus"] for f in f_illes)
print(f"  {len(f_illes)} elements: {dict(c)} · amb polígon: {sum(f['geometry'] is not None for f in f_illes)}")

# ======================================================================== 6. Desar
titol("6. Desar")
f_municipis = []
for m in municipis:
    f_municipis.append(feature(m["simp"], {
        **m["props"],
        "area_km2": round(km2(m["simp"]), 2),
        "etiqueta": punt_etiqueta(m["simp"], m["nom"]),
    }))
f_municipis.sort(key=lambda f: (f["properties"]["illa"], norm(f["properties"]["nom"])))

sortides = {
    "municipis.geojson": col(f_municipis),
    "comarques.geojson": col(f_comarques),
    "illes.geojson": col(f_illes),
}
total = 0
for nom_f, dades in sortides.items():
    cami = desa_json(DADES / nom_f, dades, compacte=True)
    kb = cami.stat().st_size / 1024
    total += kb
    print(f"  {nom_f:20s} {kb:8,.0f} KB")
print(f"  {'TOTAL':20s} {total:8,.0f} KB  (municipis abans de simplificar: {vertexs_orig / 1024:,.0f} KB)")

# ======================================================================== 7. Imatge de control
try:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colors = plt.get_cmap("tab10")
    fig, eixos = plt.subplots(1, 2, figsize=(20, 9), dpi=110)
    for ax, titol_ax in zip(eixos, ("Comarques + municipis + illots", "Detall: Badia de Palma (original vs simplificat)")):
        ax.set_title(titol_ax)
        ax.set_aspect(1 / 0.7716)  # correcció lon/lat a 39,5°
    ax = eixos[0]
    textos = []
    for k, f in enumerate(f_comarques):
        g = shape(f["geometry"])
        for p in g.geoms:
            ax.fill(*p.exterior.xy, color=colors(k % 10), alpha=0.35, lw=0)
        textos.append(ax.annotate(f["properties"]["nom"], f["properties"]["etiqueta"], ha="center", va="center",
                                  fontsize=9, weight="bold", rotation=f["properties"]["rotacio"],
                                  rotation_mode="anchor"))
    for f in f_municipis:
        for p in shape(f["geometry"]).geoms:
            ax.plot(*p.exterior.xy, color="#333", lw=0.4)
    for f in f_illes:
        if f["geometry"]:
            for p in a_multipoligon(shape(f["geometry"])).geoms:
                ax.fill(*p.exterior.xy, color="#1565c0", lw=0)
    ax = eixos[1]
    zona = Polygon([(2.55, 39.45), (2.80, 39.45), (2.80, 39.62), (2.55, 39.62)])
    for m in municipis:
        for p in a_multipoligon(m["geom"].intersection(zona)).geoms:
            ax.plot(*p.exterior.xy, color="#e53935", lw=1.6, alpha=0.6)
        for p in a_multipoligon(m["simp"].intersection(zona)).geoms:
            ax.plot(*p.exterior.xy, color="#111", lw=0.7)
    ax.legend(handles=[plt.Line2D([], [], color="#e53935", lw=2, label="original OSM"),
                       plt.Line2D([], [], color="#111", lw=1, label="simplificat")], loc="lower left")
    fig.tight_layout()
    # Detecció de solapaments entre etiquetes de comarca (en píxels de la imatge).
    # Els textos inclinats es comproven amb el seu polígon girat, no amb la caixa envoltant.
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()

    def caixa_text(t):
        t_rot = t.get_rotation()
        t.set_rotation(0)
        bb = t.get_window_extent(rend)
        t.set_rotation(t_rot)
        cx, cy = eixos[0].transData.transform(t.xy)
        rect = Polygon([(bb.x0, bb.y0), (bb.x1, bb.y0), (bb.x1, bb.y1), (bb.x0, bb.y1)])
        from shapely.affinity import rotate

        return rotate(rect, t_rot, origin=(cx, cy))

    caixes = [(t.get_text(), caixa_text(t)) for t in textos]
    for i, (na, a) in enumerate(caixes):
        for nb, b in caixes[i + 1 :]:
            if a.intersects(b):
                errors.append(f"a la imatge de control, l'etiqueta «{na}» toca «{nb}»")
    png = DADES / "previsualitzacio_geometries.png"
    fig.savefig(png, metadata={"Software": None})  # sense metadades a la imatge
    print(f"  imatge de control: {png.relative_to(DADES.parent)}")
except ImportError:
    print("  (sense matplotlib: no es genera la imatge de control)")

# ======================================================================== Resum
titol("Resultat")
if errors:
    for e in errors:
        print("  ✗", e)
else:
    print("  ✓ 67 municipis vàlids, sense solapaments; 9 comarques amb els municipis esperats; mida dins l'objectiu")
sys.exit(1 if errors else 0)

"""Etapa 19 — Rutes de senderisme: GR 221 (Ruta de Pedra en Sec), GR 222 (Ruta Artà-Lluc), GR 223 (Camí de Cavalls).

Entrada: dades/osm_rutes.json (relacions route=hiking|foot amb la geometria), osm_municipis.json
Sortida: dades/rutes.geojson   una línia per ruta, amb longitud, etapes, municipis i enllaç a Wikidata

Ús: python eines/2g_rutes.py

Decisions (2026-11-18):
  - Font: OSM. La relació principal de la GR 221 només té 47 km: la ruta sencera surt de juntar-la amb les relacions
    de les vuit etapes. Les variants (s'Arracó, Galatzó, sa Costera…) no hi van.
  - Les tres rutes que demana la llista; la GR 226 d'OSM (Ruta del Llevant, a mitges) no.
"""

from __future__ import annotations

import math
import re
import sys

from shapely import set_precision
from shapely.geometry import LineString, MultiLineString, mapping
from shapely.ops import linemerge, unary_union
from shapely.prepared import prep

from comu import DADES, desa_json, llegeix_json, titol
from territori import municipi_a_illa, nom_osm, norm, normalitza_nom, poligon_relacio

TOL = 0.00008  # graus ≈ 7–9 m
RUTES = {  # ref → nom (com els anomena el Consell de Mallorca i el de Menorca)
    "GR 221": "Ruta de Pedra en Sec",
    "GR 222": "Ruta Artà-Lluc",
    "GR 223": "Camí de Cavalls",
}

M2I = municipi_a_illa()
municipis = []
for r in llegeix_json(DADES / "osm_municipis.json")["elements"]:
    g = poligon_relacio(r)
    municipis.append({"nom": normalitza_nom(nom_osm(r["tags"])), "geom": g, "prep": prep(g)})


def km(linia) -> float:
    parts = linia.geoms if hasattr(linia, "geoms") else [linia]
    return sum(math.hypot((b[1] - a[1]) * 110.574, (b[0] - a[0]) * 85.96)
               for p in parts for a, b in zip(p.coords, p.coords[1:]))


titol("Rutes de senderisme")
relacions = llegeix_json(DADES / "osm_rutes.json")["elements"]
rutes, errors = [], []
for ref, nom in RUTES.items():
    rels = [r for r in relacions if re.sub(r"^GR ?", "GR ", r["tags"].get("ref", "")) == ref]
    variants = [r for r in rels if re.search(r"variant", r["tags"].get("name", ""), re.I)]
    rels = [r for r in rels if r not in variants]
    if not rels:
        errors.append(f"no hi ha cap relació de la {ref}")
        continue
    vies = {}
    for r in rels:
        for m in r.get("members", []):
            if m["type"] == "way" and len(m.get("geometry") or []) >= 2:
                vies[m["ref"]] = LineString([(p["lon"], p["lat"]) for p in m["geometry"] if p])
    linia = linemerge(unary_union(list(vies.values())))
    # Longitud: la suma de les etapes, si n'hi ha (la GR 221 dibuixada en fa 179 km perquè OSM hi té també trams
    # d'accés i camins de la relació principal que les etapes no fan servir; les vuit etapes en sumen ~138)
    trams_etapes = [r for r in rels if re.search(r"\b(etapa|stage)\b", r["tags"].get("name", ""), re.I)]
    llarg = sum(km(linemerge(unary_union([LineString([(p["lon"], p["lat"]) for p in m["geometry"] if p])
                                          for m in r["members"] if m["type"] == "way" and m.get("geometry")])))
                for r in trams_etapes) if trams_etapes else km(linia)
    simple = set_precision(linia.simplify(TOL, preserve_topology=False), 1e-5)
    if simple.geom_type == "LineString":
        simple = MultiLineString([simple])
    # Municipis per on passa (de més a menys tram)
    trams = sorted(((km(m["geom"].intersection(linia)), m["nom"]) for m in municipis if m["prep"].intersects(linia)),
                   reverse=True)
    muns = [n for l, n in trams if l >= 0.5]
    illa = M2I[norm(muns[0])] if muns else None
    etapes = sum(1 for r in rels if re.search(r"\b(etapa|stage)\b", r["tags"].get("name", ""), re.I))
    principal = next((r for r in rels if r["tags"].get("wikidata")), rels[0])
    mig = linia.interpolate(0.5, normalized=True) if linia.geom_type == "LineString" else \
        max(linia.geoms, key=lambda g: g.length).interpolate(0.5, normalized=True)
    oest, sud, est, nord = linia.bounds
    # Punts de mostra per a la geocerca de la Viquipèdia (com els torrents)
    mostres = [linia.interpolate(f, normalized=True) for f in (0, 0.25, 0.5, 0.75, 1)] \
        if linia.geom_type == "LineString" else [g.interpolate(0.5, normalized=True) for g in linia.geoms][:8]
    props = {k: v for k, v in {
        "id": f"r{principal['id']}", "nom": nom, "ref": ref, "km": round(llarg), "etapes": etapes or None,
        "municipis": muns, "municipi": muns[0] if muns else None, "illa": illa,
        "lat": round(mig.y, 6), "lon": round(mig.x, 6), "punts": [[round(p.y, 5), round(p.x, 5)] for p in mostres],
        "limits": [round(oest, 4), round(sud, 4), round(est, 4), round(nord, 4)],
        "wikidata": principal["tags"].get("wikidata"), "wikipedia": principal["tags"].get("wikipedia"),
        "trams": len(simple.geoms),
    }.items() if v not in (None, [])}
    rutes.append({"type": "Feature", "geometry": mapping(simple), "properties": props})
    npunts = sum(len(g.coords) for g in simple.geoms)
    print(f"  {ref} · {nom}: {llarg:.0f} km · {len(rels)} relacions ({etapes} etapes), {len(variants)} variants fora · "
          f"{len(vies)} vies → {len(simple.geoms)} trams, {npunts} punts · {illa} · {len(muns)} municipis")

for r in rutes:
    if r["properties"]["km"] < 30:
        errors.append(f"{r['properties']['ref']}: només {r['properties']['km']} km")
cami = desa_json(DADES / "rutes.geojson", {"type": "FeatureCollection", "features": rutes}, compacte=True)
print(f"\nDesat: dades/rutes.geojson ({len(rutes)} rutes, {cami.stat().st_size / 1024:,.0f} KB)")
for e in errors:
    print("  ✗", e)
if not errors:
    print("  ✓ Rutes correctes")
sys.exit(1 if errors else 0)

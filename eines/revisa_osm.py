"""Revisió de qualitat de les dades baixades a l'etapa 2.

Ús: python eines/revisa_osm.py
No modifica res: només mostra problemes i estadístiques.
"""

from __future__ import annotations

import collections
import math
import unicodedata

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union

from comu import BBOX, DADES, llegeix_json, titol
from territori import COMARQUES_MALLORCA

LAT0 = math.radians(39.5)


def km2(geom) -> float:
    """Àrea aproximada en km² (projecció equirectangular a lat 39,5°; error < 1 %)."""
    return geom.area * 111.32 * math.cos(LAT0) * 110.574


def norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn").replace("’", "'")


def linies(geometria: list[dict]) -> LineString | None:
    coords = [(p["lon"], p["lat"]) for p in geometria if p]
    return LineString(coords) if len(coords) >= 2 else None


def poligon_relacio(rel: dict):
    """Munta el (multi)polígon d'una relació OSM amb `out geom`."""
    outer, inner = [], []
    for m in rel.get("members", []):
        if m.get("type") != "way" or not m.get("geometry"):
            continue
        l = linies(m["geometry"])
        if l is None:
            continue
        (inner if m.get("role") == "inner" else outer).append(l)
    exterior = unary_union(list(polygonize(unary_union(outer))))
    if inner:
        exterior = exterior.difference(unary_union(list(polygonize(unary_union(inner)))))
    return exterior


def poligon_via(via: dict):
    g = via.get("geometry") or []
    coords = [(p["lon"], p["lat"]) for p in g]
    if len(coords) >= 4 and coords[0] == coords[-1]:
        return Polygon(coords)
    return None


def nom(t: dict) -> str:
    return t.get("name:ca") or t.get("name") or ""


problemes: list[str] = []


def problema(text: str) -> None:
    problemes.append(text)
    print("  ✗", text)


# ======================================================================== MUNICIPIS
titol("1. Termes municipals")
municipis = llegeix_json(DADES / "osm_municipis.json")["elements"]
pol_mun = {}
for r in municipis:
    t = r["tags"]
    g = poligon_relacio(r)
    pol_mun[nom(t)] = g
    if g.is_empty:
        problema(f"{nom(t)}: no s'ha pogut muntar el polígon")
    elif not g.is_valid:
        problema(f"{nom(t)}: polígon invàlid")
    if t.get("name") != t.get("name:ca"):
        print(f"  · name ≠ name:ca: {t.get('name')!r} / {t.get('name:ca')!r}")
    if not t.get("wikipedia", "").startswith("ca:"):
        problema(f"{nom(t)}: wikipedia no en català ({t.get('wikipedia')})")
    if not t.get("ine:municipio", "").startswith("07") and not t.get("ref:ine", "").startswith("07"):
        print(f"  · {nom(t)}: sense codi INE 07xxx ({t.get('ine:municipio') or t.get('ref:ine')})")

# Solapaments i forats entre municipis
noms_m = list(pol_mun)
for i, a in enumerate(noms_m):
    for b in noms_m[i + 1 :]:
        s = pol_mun[a].intersection(pol_mun[b])
        if not s.is_empty and km2(s) > 0.01:
            problema(f"Solapament {a} ∩ {b}: {km2(s):.3f} km²")

unio_mun = unary_union(list(pol_mun.values()))
print(f"  Superfície total municipis: {km2(unio_mun):,.0f} km² (oficial Balears ≈ 4.992 km²)")
print("  Municipis per mida (els 3 més grans i els 3 més petits):")
per_mida = sorted(pol_mun.items(), key=lambda kv: km2(kv[1]))
for n, g in per_mida[-3:][::-1] + per_mida[:3]:
    print(f"    {n:30s} {km2(g):8.1f} km²")

# Comprovació contra la taula de comarques del PLA.md (§6.3)
COMARQUES = COMARQUES_MALLORCA  # una sola taula: la de territori.py
osm_norm = {norm(n): n for n in pol_mun}
taula = [m for ms in COMARQUES.values() for m in ms]
falten = [m for m in taula if norm(m) not in osm_norm]
print(f"  Municipis a la taula de comarques de Mallorca: {len(taula)} · trobats a OSM: {len(taula) - len(falten)}")
for m in falten:
    problema(f"Municipi de la taula de comarques no trobat a OSM pel nom: {m!r}")
resta = sorted(n for k, n in osm_norm.items() if k not in {norm(m) for m in taula})
print(f"  Municipis fora de Mallorca ({len(resta)}): {', '.join(resta)}")

# ======================================================================== ILLES
titol("2. Illes i illots")
illes = llegeix_json(DADES / "osm_illes.json")["elements"]
pol_illa = {}
for e in illes:
    t = e["tags"]
    if e["type"] == "relation":
        g = poligon_relacio(e)
    elif e["type"] == "way":
        g = poligon_via(e)
    else:
        g = Point(e["lon"], e["lat"])
    if e["type"] != "node" and (g is None or g.is_empty):
        problema(f"Illa {e['type']}/{e['id']} {nom(t)!r}: sense polígon tancat")
    if t.get("place") == "island":
        a = km2(g) if g is not None and g.geom_type != "Point" else 0
        print(f"  island {e['type']:8s} {nom(t) or '(sense nom)':28s} {a:9.2f} km²  {t.get('wikidata', '')}")
    pol_illa[(e["type"], e["id"])] = g

REFERENCIA = {"Mallorca": 3640, "Menorca": 695, "Eivissa": 572, "Formentera": 83, "Cabrera": 15.7}
print("  Superfícies de referència (km², aprox.):", REFERENCIA)

# Duplicats per nom
amb_nom = [e for e in illes if nom(e["tags"])]
per_nom = collections.defaultdict(list)
for e in amb_nom:
    per_nom[norm(nom(e["tags"]))].append(e)
print(f"  Amb nom: {len(amb_nom)} · noms únics: {len(per_nom)}")
for k, es in per_nom.items():
    if len(es) < 2:
        continue
    pts = [pol_illa[(e["type"], e["id"])].representative_point() for e in es]
    dist = max(p.distance(q) for p in pts for q in pts) * 111
    tipus = "MATEIX (dedupicar)" if dist < 1 else "diferents (llunyans)"
    print(f"    {nom(es[0]['tags'])!r} ×{len(es)} · separació màx. {dist:.1f} km → {tipus}")

# Noms amb majúscula inicial en articles (toponímia: sa/ses/es/na en minúscula)
maj = [nom(e["tags"]) for e in amb_nom if nom(e["tags"]).split(" ")[0] in ("Sa", "Ses", "Es", "Na", "S'illot")]
print(f"  Noms que comencen amb article en majúscula ({len(maj)}): {', '.join(sorted(maj)[:20])}{' …' if len(maj) > 20 else ''}")

# ======================================================================== ILLOTS EXTRA
titol("3. Illots extra (sense etiqueta place)")
extra = llegeix_json(DADES / "osm_illots_extra.json")["elements"]
for e in extra:
    g = poligon_via(e)
    estat = f"tancada, {km2(g) * 1e6:,.0f} m²" if g is not None else "OBERTA (tram de costa → descartar)"
    print(f"  {e['tags'].get('natural'):10s} {e['tags'].get('name'):28s} {estat}")

# ======================================================================== NUCLIS
titol("4. Nuclis de població")
nuclis = llegeix_json(DADES / "osm_nuclis.json")["elements"]
print("  Ciutat i viles:", ", ".join(sorted(nom(e["tags"]) for e in nuclis if e["tags"]["place"] in ("city", "town"))))
sense_ca = [e["tags"]["name"] for e in nuclis if "name:ca" not in e["tags"]]
print(f"  Sense name:ca ({len(sense_ca)}): {', '.join(sorted(sense_ca))}")
difer = [(e["tags"]["name"], e["tags"]["name:ca"]) for e in nuclis if "name:ca" in e["tags"] and e["tags"]["name"] != e["tags"]["name:ca"]]
print(f"  name ≠ name:ca ({len(difer)}):")
for a, b in difer:
    print(f"    {a!r} → {b!r}")

fora_bbox = [nom(e["tags"]) for e in nuclis if not (BBOX[0] <= e["lat"] <= BBOX[2] and BBOX[1] <= e["lon"] <= BBOX[3])]
if fora_bbox:
    problema(f"Nuclis fora de la bbox: {fora_bbox}")

# Cada nucli dins un municipi?
assignats = collections.Counter()
fora = []
for e in nuclis:
    p = Point(e["lon"], e["lat"])
    dins = [m for m, g in pol_mun.items() if g.contains(p)]
    if len(dins) == 1:
        assignats[dins[0]] += 1
    else:
        dist = min(g.distance(p) for g in pol_mun.values()) * 111000
        fora.append((nom(e["tags"]), e["tags"]["place"], len(dins), round(dist)))
print(f"  Nuclis dins exactament 1 municipi: {sum(assignats.values())} / {len(nuclis)}")
for f in fora:
    problema(f"Nucli {f[0]!r} ({f[1]}) dins {f[2]} municipis; distància al més proper {f[3]} m")
sense = [m for m in pol_mun if assignats[m] == 0]
print(f"  Municipis sense cap nucli ({len(sense)}): {', '.join(sense) or '—'}")

# El nucli principal de cada municipi hi és?
noms_nuclis = {norm(nom(e["tags"])) for e in nuclis} | {norm(e["tags"]["name"]) for e in nuclis}
sense_cap = [m for m in pol_mun if norm(m) not in noms_nuclis]
print(f"  Municipis sense nucli homònim ({len(sense_cap)}): {', '.join(sorted(sense_cap))}")

# Duplicats de nom entre nuclis
c = collections.Counter(norm(nom(e["tags"])) for e in nuclis)
rep = {k: v for k, v in c.items() if v > 1}
print(f"  Noms de nucli repetits ({len(rep)}):")
for k in rep:
    es = [e for e in nuclis if norm(nom(e["tags"])) == k]
    llocs = "; ".join(f"{e['tags']['place']} ({e['lat']:.3f},{e['lon']:.3f})" for e in es)
    print(f"    {nom(es[0]['tags'])!r}: {llocs}")

# Wikipedia/wikidata incoherents
for e in nuclis:
    t = e["tags"]
    if "wikipedia" in t and "wikidata" not in t:
        print(f"  · {nom(t)}: té wikipedia ({t['wikipedia']}) però no wikidata")

# ======================================================================== RESUM
titol("Resum")
print(f"{len(problemes)} problemes detectats" if problemes else "Cap problema greu detectat.")
for p in problemes:
    print("  -", p)

"""Etapa 20 — Miradors i colls.

Entrada: dades/osm_miradors.json (tourism=viewpoint), osm_colls.json (natural=saddle, mountain_pass=yes), osm_municipis.json
Sortida: dades/miradors.json, dades/colls.json

Ús: python eines/2h_miradors_colls.py

Decisions (2026-11-18):
  - Font: OSM. Miradors amb nom (fora els que només es diuen «Mirador» i els que no són un topònim). Colls: només
    els que el nom diu que ho són (coll, collet, collada, portell); els «Pas de…» no.
  - Dues capes: «Miradors» (al grup «Rutes i miradors») i «Colls» (a «Relleu i aigua»).
"""

from __future__ import annotations

import collections
import re
import sys

from shapely.geometry import Point
from shapely.prepared import prep

from comu import DADES, desa_json, llegeix_json, titol
from territori import dist_km, municipi_a_comarca, municipi_a_illa, nom_osm, norm, normalitza_nom, poligon_relacio

# Colls: «Pas de…» no hi va (a Mallorca és un pas de camí entre penyals, i a OSM molts són l'inici o el final
# d'un tram d'excursió: «Pas de s'Ullastre (final)»)
NOM_COLL = re.compile(r"^((es|sa|s'|el|la|ses|na|en)\s*)?(coll|colls|collet|collada|collado|portell|portella)\b")
# Miradors amb un nom que no és un topònim: «es Vedra & Sunset view», «Vista Atardecer», «#9 es Refugi»
NO_TOPONIM = re.compile(r"sunset|\bview\b|atardecer|puesta|&|#|\bfinca\b", re.I)
NOMS_BUITS = {"mirador", "miradouro", "viewpoint", "vista", "punt de vista", "mirador panoramic"}

M2C = municipi_a_comarca()
M2I = municipi_a_illa()
municipis = []
for r in llegeix_json(DADES / "osm_municipis.json")["elements"]:
    g = poligon_relacio(r)
    municipis.append({"nom": normalitza_nom(nom_osm(r["tags"])), "geom": g, "prep": prep(g)})


def municipi_de(p: Point, max_km: float = 1.0) -> str | None:
    for m in municipis:
        if m["prep"].contains(p):
            return m["nom"]
    m = min(municipis, key=lambda m: m["geom"].distance(p))
    return m["nom"] if dist_km(m["geom"], p) <= max_km else None


def illa_de(p: Point, mun: str | None) -> str | None:
    if 39.10 <= p.y <= 39.25 and 2.85 <= p.x <= 3.05:
        return "Cabrera"
    return M2I[norm(mun)] if mun else None


def altitud(t: dict) -> float | None:
    m = re.match(r"^\s*(-?\d+(?:[.,]\d+)?)", t.get("ele", ""))
    return float(m[1].replace(",", ".")) if m else None


def parts_nom(brut: str) -> tuple[str, str | None]:
    brut = re.sub(r"(\w)' (\w)", r"\1'\2", brut.replace("’", "'"))  # «Coll d' en Salleres» → «d'en»
    if brut.isupper():  # «MIRADOR CALA NEGRA» → «Mirador Cala Negra»
        brut = " ".join(w.capitalize() for w in brut.split())
    trossos = [x.strip() for x in re.split(r"\s+(?:o|/)\s+", brut) if x.strip()]
    return normalitza_nom(trossos[0]), " · ".join(normalitza_nom(x) for x in trossos[1:]) or None


def processa(fitxer: str, figura: str, accepta) -> tuple[list[dict], collections.Counter]:
    llista, desc = [], collections.Counter()
    for e in llegeix_json(DADES / fitxer)["elements"]:
        t = e["tags"]
        brut = nom_osm(t).strip()
        if not accepta(norm(brut)):
            desc["el nom no ho diu, o no és un topònim («Mirador», «Sunset view», «Pas de…»)"] += 1
            continue
        c = e if "lat" in e else e.get("center", {})
        p = Point(c["lon"], c["lat"])
        mun = municipi_de(p)
        if not mun:
            desc["fora de les illes"] += 1
            continue
        nom, altres = parts_nom(brut)
        ele = altitud(t)
        llista.append({k: v for k, v in {
            "id": f"{e['type'][0]}{e['id']}", "nom": nom, "altres": altres, "figura": figura,
            "lat": round(c["lat"], 6), "lon": round(c["lon"], 6), "municipi": mun, "comarca": M2C.get(norm(mun)),
            "illa": illa_de(p, mun), "ele": round(ele) if ele is not None else None,
            "ele_txt": f"{round(ele):,} m".replace(",", ".") if ele is not None else None,
            "notable": bool(t.get("wikidata") or t.get("wikipedia")),
            "wikidata": t.get("wikidata"), "wikipedia": t.get("wikipedia"),
        }.items() if v is not None})
    # Duplicats: el mateix nom a menys de 300 m (es queda el que té Wikidata)
    llista.sort(key=lambda x: (not x["notable"], x["id"]))
    nets = []
    for x in llista:
        if any(norm(x["nom"]) == norm(y["nom"]) and dist_km(Point(x["lon"], x["lat"]), Point(y["lon"], y["lat"])) < 0.3
               for y in nets):
            desc["duplicat (mateix nom a < 300 m)"] += 1
            continue
        nets.append(x)
    return sorted(nets, key=lambda x: (x["illa"] or "", norm(x["nom"]))), desc


def altres_llocs() -> list[tuple[str, Point]]:
    """Noms i posició dels elements de les altres capes (cims, caps, fars, platges, nuclis, patrimoni, coves…)."""
    llocs = []
    for fitxer in ("nuclis.json", "illes.json", "cims.json", "fars.json", "badies.json", "caps.json", "patrimoni.json",
                   "coves.json"):
        if (DADES / fitxer).exists():
            llocs += [(norm(x["nom"]), Point(x["lon"], x["lat"])) for x in llegeix_json(DADES / fitxer) if "lat" in x]
    for fitxer in ("platges.geojson", "embassaments.geojson"):
        if (DADES / fitxer).exists():
            llocs += [(norm(f["properties"]["nom"]), Point(f["properties"]["lon"], f["properties"]["lat"]))
                      for f in llegeix_json(DADES / fitxer)["features"] if "lat" in f["properties"]]
    return llocs


errors = []
titol("Miradors")
miradors, desc = processa("osm_miradors.json", "Mirador",
                          lambda n: len(n) > 2 and n not in NOMS_BUITS and not NO_TOPONIM.search(n))
# Miradors que es diuen com el lloc on són («Cap de Formentor», «Cala Mesquida», «Coves d'Artà»): el lloc ja és al
# mapa (amb el seu article); el mirador repetit hi faria nosa i passaria per davant al cercador.
llocs = altres_llocs()
abans = len(miradors)
miradors = [x for x in miradors if not any(n == norm(x["nom"]) and dist_km(p, Point(x["lon"], x["lat"])) < 1.5
                                            for n, p in llocs)]
desc["es diu com un lloc de prop que ja és al mapa"] = abans - len(miradors)
print(f"  {len(miradors)} miradors · amb Wikidata {sum(x['notable'] for x in miradors)} · descartats {dict(desc)}")
print(f"  per illa: {dict(collections.Counter(x['illa'] for x in miradors).most_common())}")
titol("Colls")
colls, desc = processa("osm_colls.json", "Coll", lambda n: bool(NOM_COLL.match(n)))
print(f"  {len(colls)} colls · amb altitud {sum(1 for x in colls if 'ele' in x)} · descartats {dict(desc)}")
print(f"  per illa: {dict(collections.Counter(x['illa'] for x in colls).most_common())}")
# Un mateix punt d'OSM que és coll i mirador alhora («Coll des Vent»): va als colls (el mapa no pot tenir dos elements
# amb el mateix identificador)
ids_colls = {x["id"] for x in colls}
dobles = [x["nom"] for x in miradors if x["id"] in ids_colls]
miradors = [x for x in miradors if x["id"] not in ids_colls]
if dobles:
    print(f"  · coll i mirador alhora (es queda com a coll): {', '.join(dobles)}")
for nom, ll in (("Mirador des Colomer", miradors), ("Coll de Sóller", colls)):
    if not any(norm(x["nom"]) == norm(nom) for x in ll):
        errors.append(f"no hi ha «{nom}»")
desa_json(DADES / "miradors.json", miradors)
desa_json(DADES / "colls.json", colls)
print(f"\nDesat: dades/miradors.json ({len(miradors)}) · dades/colls.json ({len(colls)})")
for e in errors:
    print("  ✗", e)
if not errors:
    print("  ✓ Miradors i colls correctes")
sys.exit(1 if errors else 0)

"""Etapa 21 — Població de cada nucli i escut i bandera dels municipis.

Entrada: dades/nuclis.json, osm_nuclis.json (etiquetes population i population:date), municipis.geojson
Sortida:
    dades/poblacio.json   id del nucli → {"pob": habitants, "any": any, "font": "OSM" | "Wikidata"}
    dades/simbols.json    id del municipi (mun:INE) → {"escut": fitxer de Commons, "bandera": fitxer de Commons}
    dades/wikidata_nuclis_municipis.json   memòria de les consultes a Wikidata (es refà amb --força)

Ús: python eines/2j_poblacio_escuts.py [--força]

Decisions (2026-11-23):
  - Població: la d'OSM (293 nuclis, gairebé tota del 2025, de l'INE) i, si no n'hi ha o la de Wikidata (P1082) és més
    nova, la de Wikidata. Els 86 nuclis sense cap de les dues queden sense població.
  - Escut (P94) i bandera (P41) de Wikidata; les imatges es mostren des de Wikimedia Commons.
"""

from __future__ import annotations

import collections
import re
import sys

from comu import DADES, api_wikidata, desa_json, llegeix_json, per_lots, titol

MEMORIA = DADES / "wikidata_nuclis_municipis.json"


def any_de(text: str | None) -> int | None:
    m = re.match(r"^\+?(\d{4})", text or "")
    return int(m[1]) if m else None


def habitants(text: str | None) -> int | None:
    t = re.sub(r"[\s.,]", "", text or "")
    return int(t) if t.isdigit() else None


titol("Wikidata (població dels nuclis, escuts i banderes)")
nuclis = llegeix_json(DADES / "nuclis.json")
municipis = [f["properties"] for f in llegeix_json(DADES / "municipis.geojson")["features"]]
qids = sorted({n["wikidata"] for n in nuclis if n.get("wikidata")} | {m["wikidata"] for m in municipis if m.get("wikidata")})
forca = "--força" in sys.argv or "--forca" in sys.argv
memoria = {} if forca or not MEMORIA.exists() else llegeix_json(MEMORIA)
falten = [q for q in qids if q not in memoria]
for lot in per_lots(falten, 50):
    r = api_wikidata(action="wbgetentities", ids="|".join(lot), props="claims")
    for q, e in r.get("entities", {}).items():
        cl = e.get("claims", {})
        pobs = []
        for c in cl.get("P1082", []):
            v = c["mainsnak"].get("datavalue", {}).get("value", {})
            data = next((t["datavalue"]["value"]["time"] for t in c.get("qualifiers", {}).get("P585", [])
                         if "datavalue" in t), None)
            if v.get("amount"):
                pobs.append([int(float(v["amount"])), any_de(data)])
        fitxer = lambda p: next((c["mainsnak"]["datavalue"]["value"] for c in cl.get(p, [])  # noqa: E731
                                 if c["mainsnak"].get("snaktype") == "value"), None)
        memoria[q] = {"poblacio": pobs, "escut": fitxer("P94"), "bandera": fitxer("P41")}
if falten:
    desa_json(MEMORIA, memoria)
print(f"  {len(qids)} ítems ({len(falten)} consultats ara)")

# ======================================================================== Població dels nuclis
titol("Població dels nuclis")
osm = {f"{e['type'][0]}{e['id']}": e["tags"] for e in llegeix_json(DADES / "osm_nuclis.json")["elements"]}
poblacio, fonts = {}, collections.Counter()
for n in nuclis:
    t = osm.get(n["id"], {})
    opcions = []
    if habitants(t.get("population")) is not None:
        opcions.append((any_de(t.get("population:date")) or 0, 1, habitants(t["population"]), "OSM"))
    wd = memoria.get(n.get("wikidata") or "", {}).get("poblacio", [])
    if wd:
        pob, a = max(wd, key=lambda x: x[1] or 0)
        opcions.append((a or 0, 0, pob, "Wikidata"))
    if not opcions:
        fonts["sense dades"] += 1
        continue
    a, _, pob, font = max(opcions)  # la més nova; si són del mateix any, la d'OSM
    if pob <= 0:
        fonts["zero"] += 1
        continue
    poblacio[n["id"]] = {k: v for k, v in {"pob": pob, "any": a or None, "font": font}.items() if v is not None}
    fonts[font] += 1
print(f"  {len(poblacio)} de {len(nuclis)} nuclis amb població · {dict(fonts)}")
anys = collections.Counter(x.get("any") for x in poblacio.values())
print(f"  anys: {dict(anys.most_common(6))}")
for nom in ("Pina", "Biniali", "Port de Pollença", "Palma"):
    n = next((n for n in nuclis if n["nom"] == nom), None)
    print(f"  · {nom}: {poblacio.get(n['id']) if n else '—'}")

# ======================================================================== Escuts i banderes
titol("Escuts i banderes dels municipis")
simbols = {}
for m in municipis:
    x = memoria.get(m.get("wikidata") or "", {})
    s = {k: x[k] for k in ("escut", "bandera") if x.get(k)}
    if s:
        simbols[f"mun:{m['ine']}"] = s
print(f"  {len(simbols)} de {len(municipis)} municipis · escut {sum('escut' in s for s in simbols.values())} · "
      f"bandera {sum('bandera' in s for s in simbols.values())}")

errors = []
if len(poblacio) < 250:
    errors.append(f"només {len(poblacio)} nuclis amb població")
if sum("escut" in s for s in simbols.values()) < 60:
    errors.append("falten escuts")
desa_json(DADES / "poblacio.json", poblacio)
desa_json(DADES / "simbols.json", simbols)
print("\nDesat: dades/poblacio.json · dades/simbols.json")
for e in errors:
    print("  ✗", e)
if not errors:
    print("  ✓ Població i símbols correctes")
sys.exit(1 if errors else 0)

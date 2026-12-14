"""Etapa 18 — Coves i avencs.

Entrada: dades/osm_coves.json (natural=cave_entrance amb nom), wikidata_patrimoni.json (1c_descarrega_patrimoni.py),
         patrimoni.json (2e_patrimoni.py: les coves arqueològiques ja hi són i aquí no es repeteixen),
         osm_municipis.json
Sortida: dades/coves.json   un element per cova: nom, figura (Cova, Cova turística, Avenc, Balma…), si és notable

Ús: python eines/2f_coves.py

Decisions (2026-11-18):
  - Font: OSM (972 entrades de cova amb nom, la majoria del catàleg espeleològic) + les coves de Wikidata que tenen
    article i no són a OSM.
  - «Notables» (es veuen des de més lluny): les que tenen article o enllaç a Wikidata, i les turístiques. La resta,
    només de prop.
  - Fora: mines, pedreres, fonts i clots (dolines), i les coves arqueològiques que ja són a la capa de jaciments.
  - Noms en castellà traduïts («Cueva» → «Cova»), com a l'etapa 15. «Coves del Drach» es manté (decisió de l'usuari).
  - «Cova d'en Besso o Genovesa»: el primer és el nom; el segon surt a la fitxa com a «També».
"""

from __future__ import annotations

import collections
import difflib
import re
import sys
import urllib.parse

from shapely.geometry import Point
from shapely.prepared import prep

from comu import DADES, desa_json, llegeix_json, titol
from territori import dist_km, municipi_a_comarca, municipi_a_illa, nom_osm, norm, normalitza_nom, poligon_relacio

# Primera paraula del nom (després de l'article): és una cova?
COVA_NOM = re.compile(r"^((sa|es|ses|s'|na|en)\s*)?(cova|coves|coveta|covetes|avenc|avencs|balma|balmes|escletxa|"
                      r"crull|forat|cueva|cuevas)\b")
NO_COVA = re.compile(r"^((sa|es|ses|s'|na|en)\s*)?(mina|mines|pedrera|font|clot|pou|sinia)\b")
TIPUS_COVA = {"Q35509", "Q2232001", "Q2455463"}  # cova, cova turística, cova d'estalactites (comprovats a les dades)
FIGURES = [(r"^((sa|es|ses|s')\s*)?avencs?\b", "Avenc"), (r"^((sa|es|ses|s')\s*)?balm", "Balma"),
           (r"^((sa|es|ses|s')\s*)?escletxa", "Escletxa")]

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


def tradueix(nom: str) -> str:
    """Castellà → català: «Cueva de…» → «Cova de…»."""
    nom = re.sub(r"^Cuevas\b", "Coves", nom)
    return re.sub(r"^Cueva\b", "Cova", nom)


def parts_nom(nom: str) -> tuple[str, str | None]:
    """«Cova d'en Besso o Genovesa» → («Cova d'en Besso», «Genovesa»); també amb «/» i « - »."""
    trossos = [t.strip() for t in re.split(r"\s+(?:o|/|-|–)\s+", tradueix(nom.strip())) if t.strip()]
    return normalitza_nom(trossos[0]), " · ".join(normalitza_nom(t) for t in trossos[1:]) or None


def figura(nom: str, turistica: bool) -> str:
    if turistica:
        return "Cova turística"
    n = norm(nom)
    return next((f for p, f in FIGURES if re.match(p, n)), "Cova")


GENERICS = re.compile(r"\b(cova|coves|coveta|avenc|balma|de|des|del|dels|d|sa|ses|es|s|la|el|en|na|n)\b")


def clau(nom: str) -> str:
    return re.sub(r"[^a-z0-9]", "", GENERICS.sub(" ", norm(nom).replace("'", " ")))


def semblant(a: str, b: str) -> bool:
    return bool(a and b) and difflib.SequenceMatcher(None, a, b).ratio() >= 0.85


titol("Coves i avencs")
wd = {it["qid"]: it for it in llegeix_json(DADES / "wikidata_patrimoni.json")["items"]}
patrimoni = llegeix_json(DADES / "patrimoni.json")
qids_patrimoni = {e["id"] for e in patrimoni}
coves_patrimoni = [e for e in patrimoni if e["figura"] in ("Cova", "Hipogeu", "Església rupestre")
                   or "cova" in norm(e["nom"])]


def ja_es_patrimoni(nom: str, p: Point, qid: str | None) -> bool:
    if qid and qid in qids_patrimoni:
        return True
    return any(clau(e["nom"]) == clau(nom) and dist_km(p, Point(e["lon"], e["lat"])) < 0.5 for e in coves_patrimoni)


coves, desc = [], collections.Counter()
qids_osm = set()
for e in llegeix_json(DADES / "osm_coves.json")["elements"]:
    t = e["tags"]
    brut = nom_osm(t)
    qid = t.get("wikidata", "").strip() or None
    it = wd.get(qid) if qid else None
    turistica = t.get("tourism") == "attraction" or bool(it and "Q2232001" in it["tipus"])
    notable = bool(qid or t.get("wikipedia") or turistica)
    n = norm(tradueix(brut))
    if NO_COVA.match(n) or (not COVA_NOM.match(n) and not notable):
        desc["no és una cova (mina, pedrera, font, clot…) o el nom no ho diu"] += 1
        continue
    c = e if "lat" in e else e.get("center", {})
    p = Point(c["lon"], c["lat"])
    nom, altres = parts_nom(brut)
    if ja_es_patrimoni(nom, p, qid):
        desc["ja és a la capa de jaciments"] += 1
        continue
    mun = municipi_de(p)
    if not mun:
        desc["fora de les illes"] += 1
        continue
    if qid:
        qids_osm.add(qid)
    coves.append({k: v for k, v in {
        "id": f"{e['type'][0]}{e['id']}", "nom": nom, "altres": altres, "figura": figura(nom, turistica),
        "notable": notable, "lat": round(c["lat"], 6), "lon": round(c["lon"], 6), "municipi": mun,
        "comarca": M2C.get(norm(mun)), "illa": illa_de(p, mun), "wikidata": qid, "wikipedia": t.get("wikipedia"),
        "imatge": urllib.parse.unquote(it["imatge"]) if it and it.get("imatge") else None,
    }.items() if v is not None})

# Coves de Wikidata amb article que no són a OSM (o no hi estan enllaçades)
for qid, it in wd.items():
    if not (set(it["tipus"]) & TIPUS_COVA) or qid in qids_osm or not it["viquipedia"]:
        continue
    etiqueta = it["ca"] or it["es"]
    if not etiqueta:
        continue
    nom, altres = parts_nom(etiqueta)
    p = Point(it["lon"], it["lat"])
    if ja_es_patrimoni(nom, p, qid):
        continue
    # Nom igual o molt semblant: «Coves del Drach» (OSM) i «coves del Drac» (Wikidata) són la mateixa cova
    igual = next((x for x in coves if (norm(x["nom"]) == norm(nom) or semblant(clau(x["nom"]), clau(nom)))
                  and dist_km(p, Point(x["lon"], x["lat"])) < 0.5), None)
    if igual:  # la mateixa cova d'OSM, sense l'enllaç: se li posa
        igual.update({"wikidata": qid, "notable": True})
        if "Q2232001" in it["tipus"]:
            igual["figura"] = "Cova turística"
        if it.get("imatge") and "imatge" not in igual:
            igual["imatge"] = urllib.parse.unquote(it["imatge"])
        desc["Wikidata: la mateixa cova d'OSM (s'hi afegeix l'enllaç)"] += 1
        continue
    mun = municipi_de(p)
    if not mun:
        continue
    coves.append({k: v for k, v in {
        "id": qid, "nom": nom, "altres": altres, "figura": figura(nom, "Q2232001" in it["tipus"]), "notable": True,
        "lat": it["lat"], "lon": it["lon"], "municipi": mun, "comarca": M2C.get(norm(mun)), "illa": illa_de(p, mun),
        "wikidata": qid, "imatge": urllib.parse.unquote(it["imatge"]) if it.get("imatge") else None,
    }.items() if v is not None})
    desc["Wikidata: cova amb article que no és a OSM"] += 1

# Duplicats: el mateix nom a menys de 200 m (dues boques de la mateixa cova). Es queda la notable.
coves.sort(key=lambda x: (not x["notable"], x["id"]))
nets = []
for x in coves:
    if any(norm(x["nom"]) == norm(y["nom"]) and dist_km(Point(x["lon"], x["lat"]), Point(y["lon"], y["lat"])) < 0.2
           for y in nets):
        desc["duplicat (mateix nom a < 200 m)"] += 1
        continue
    nets.append(x)
coves = sorted(nets, key=lambda x: (x["illa"] or "", norm(x["nom"])))

errors = []
c = collections.Counter(x["figura"] for x in coves)
print(f"  {len(coves)} coves · notables {sum(x['notable'] for x in coves)} · figures: {dict(c.most_common())}")
print(f"  per illa: {dict(collections.Counter(x['illa'] for x in coves).most_common())}")
print(f"  descartats: {dict(desc)}")
print("  notables:", ", ".join(x["nom"] for x in coves if x["notable"]))
for nom in ("Coves del Drach", "Coves dels Hams", "Coves d'Artà", "Coves de Campanet"):
    if not any(norm(x["nom"]) == norm(nom) for x in coves):
        errors.append(f"no hi ha «{nom}»")
desa_json(DADES / "coves.json", coves)
print(f"\nDesat: dades/coves.json ({len(coves)} coves i avencs)")
for e in errors:
    print("  ✗", e)
if not errors:
    print("  ✓ Coves correctes")
sys.exit(1 if errors else 0)

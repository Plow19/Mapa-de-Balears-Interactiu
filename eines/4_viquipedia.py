"""Etapa 5 — Enllaços a la Viquipèdia (català → castellà → anglès).

Entrada: dades/nuclis.json, barris.json, barris_candidats.json, illes.json (etapa 3)
         dades/municipis.geojson, comarques.geojson (etapa 4)
         dades/cims.json, torrents.geojson, embassaments.geojson, fars.json (etapes 13 i 14)
         dades/platges.geojson, badies.json, caps.json (etapa 15), espais.json (etapa 16), patrimoni.json (etapes 17-18),
         coves.json (etapa 18), rutes.geojson (etapa 19), miradors.json, colls.json, transport.json i
         linies.geojson (etapa 20)
Sortida:
    dades/wiki.json            id d'element → {"lang", "titol", "metode"} (o null si no té article)
    dades/barris_final.json    barris segurs + candidats amb article (la capa «Barris»)
    dades/informe_wiki.csv     informe per revisar i per saber quins articles falten (s'obre amb Excel)
    dades/cache_viquipedia.json  memòria cau de les consultes (es pot esborrar per refer-ho tot)

Ús: python eines/4_viquipedia.py

Ordre per a cada element i idioma (ca, després es, després en):
  1. sitelink de Wikidata (si l'element té `wikidata`), si no és una redirecció cap a un altre tema
  2. etiqueta `wikipedia` d'OSM en aquell idioma (amb la mateixa condició)
  3. geocerca: articles amb coordenades a prop i amb el mateix nom (comparació normalitzada)
  4. títol exacte (només cims, torrents, embassaments i fars), amb condicions (vegeu `cerca_per_titol`)
Després: excepcions manuals (`WIKI_MANUAL`, `ARTICLES_COMARQUES`) i comprovació que cap títol sigui una
desambiguació. Totes les consultes es guarden a la memòria cau element per element: afegir elements nous
només consulta el que és nou.
"""

from __future__ import annotations

import collections
import csv
import difflib
import math
import re
import sys
import time

from comu import DADES, api_viquipedia, api_wikidata, desa_json, llegeix_json, per_lots, titol
from territori import norm

IDIOMES = ("ca", "es", "en")
CACHE = DADES / "cache_viquipedia.json"

# Articles de les comarques (comprovats a mà a ca.wikipedia el 2026-11-11).
ARTICLES_COMARQUES = {
    "Palma": "Palma",
    "Serra de Tramuntana": "Serra de Tramuntana (comarca)",
    "Es Raiguer": "El Raiguer",  # «Raiguer» sol és el terme de geomorfologia; «Es Raiguer» hi redirigeix
    "Pla de Mallorca": "Pla de Mallorca",
    "Migjorn": "Migjorn (Mallorca)",  # «Migjorn» és una desambiguació
    "Llevant": "Llevant (Mallorca)",  # «Llevant» redirigeix a «Est»
    "Menorca": "Menorca",
    "Eivissa": "Eivissa",  # l'illa; el municipi és «Eivissa (municipi)»
    "Formentera": "Formentera",
}

# Enllaços decidits a mà (id de l'element → article), que tenen prioritat sobre la resolució automàtica.
# None = sense enllaç.
WIKI_MANUAL: dict[str, dict | None] = {
    # Sant Josep de sa Talaia (poble, cap de municipi). En català només hi ha l'article del municipi;
    # l'usuari prefereix l'article propi del poble, en anglès («Village in Balearic Islands»).
    "n1075503042": {"lang": "en", "titol": "Sant Josep de sa Talaia"},
    # sa Riera (Palma): l'article «Sa Riera» és una desambiguació; el del torrent és «Torrent de la Riera».
    "w73492372": {"lang": "ca", "titol": "Torrent de la Riera"},
}

# Radi de la geocerca (metres) segons el tipus d'element.
RADI = {"nucli": 3000, "barri": 1500, "illa": 2000, "municipi": 5000, "cim": 1500, "torrent": 2500, "embassament": 2000, "far": 1500,
        "platja": 1500, "badia": 6000, "cap": 1500, "espai": 5000,
        "patrimoni": 800, "cova": 800, "ruta": 3000,
        "mirador": 600, "coll": 800, "transport": 1500, "linia": 3000}

# ---------------------------------------------------------------------- Memòria cau

cache: dict = llegeix_json(CACHE) if CACHE.exists() else {}
_noves = 0


def desa_cache(forca: bool = False) -> None:
    global _noves
    if forca or _noves >= 50:
        desa_json(CACHE, cache, compacte=True)
        _noves = 0


MIDA_QUADRAT = 0.2  # graus (≈ 17 × 22 km); 0,5° és massa gran per a l'API («toobig»)
MAX_GEOSEARCH = 500


def _quadrat(lang: str, sud: float, oest: float, mida: float) -> list[dict]:
    """Tots els articles amb coordenades dins un quadrat. Si n'hi ha 500 (el màxim), el divideix en 4."""
    global _noves
    clau = f"bbox|{lang}|{sud:.4f}|{oest:.4f}|{mida:.4f}"
    if clau not in cache:
        r = api_viquipedia(lang, action="query", list="geosearch", gsnamespace=0, gslimit=MAX_GEOSEARCH,
                           gsbbox=f"{sud + mida}|{oest}|{sud}|{oest + mida}")  # dalt|esquerra|baix|dreta
        cache[clau] = [{"t": x["title"], "lat": x["lat"], "lon": x["lon"]} for x in r["query"]["geosearch"]]
        _noves += 1
        desa_cache()
    arts = cache[clau]
    if len(arts) >= MAX_GEOSEARCH and mida > 0.02:
        m = mida / 2
        return [a for ds in (0, m) for do in (0, m) for a in _quadrat(lang, sud + ds, oest + do, m)]
    return arts


_articles_zona: dict[tuple[str, int, int], list[dict]] = {}


def articles_a_prop(lang: str, lat: float, lon: float, radi_m: float) -> list[tuple[float, str]]:
    """(distància en m, títol) dels articles a menys de `radi_m`, ordenats per distància.

    Llegeix els quadrats de 0,2° que toquen el cercle (cada quadrat es consulta una sola vegada per idioma).
    """
    marge = radi_m / 85000 + 0.001  # graus de longitud aproximats (85 km/grau a 39,5°)
    resultats = {}
    for i in range(int((lat - marge) // MIDA_QUADRAT), int((lat + marge) // MIDA_QUADRAT) + 1):
        for j in range(int((lon - marge) // MIDA_QUADRAT), int((lon + marge) // MIDA_QUADRAT) + 1):
            k = (lang, i, j)
            if k not in _articles_zona:
                _articles_zona[k] = _quadrat(lang, round(i * MIDA_QUADRAT, 4), round(j * MIDA_QUADRAT, 4), MIDA_QUADRAT)
            for a in _articles_zona[k]:
                d = math.hypot((a["lat"] - lat) * 110574, (a["lon"] - lon) * 85960)
                if d <= radi_m:
                    resultats[a["t"]] = min(d, resultats.get(a["t"], d))
    return sorted((d, t) for t, d in resultats.items())


# ---------------------------------------------------------------------- Comparació de noms

# Paraules genèriques que es poden ometre en comparar, segons el tipus d'element.
# «Escull» NO hi és: un escull no és l'illa del mateix nom (Escull de sa Conillera ≠ sa Conillera).
# Als nuclis i barris NO es treuen les paraules d'illa: «Binissafúller» ≠ «Illot de Binissafúller».
_GEN_ILLA = re.compile(r"^(illa|illes|illot|illots|illeta|isla|islote|islotes)\s+")
_GEN_POBLACIO = re.compile(r"^(barri|barriada|urbanitzacio|urbanizacion|nucli|poble)\s+")
# Platges: «Platja des Trenc» ↔ article «Es Trenc»; «Platja de Cala Millor» ↔ «Cala Millor» (si l'article és del poble,
# el pas 2c ho detecta i no l'enllaça).
_GEN_PLATJA = re.compile(r"^(platja|platges|platjeta|playa)\s+")
_GEN_CAP = re.compile(r"(?!)")  # no coincideix mai
SENSE_GENERICS = {"patrimoni", "cova", "ruta", "espai", "mirador", "coll", "transport", "linia"}
_TE_GEN_ILLA = re.compile(r"^(illa|illes|illot|illots|illeta|isla|islote|islotes)\b")
_ARTICLES = re.compile(r"^(es|sa|ses|na|en|el|la|els|les|los|las|de|des|del|dels)\s+")
_APOSTROFS = re.compile(r"^(s|n|l|d)'")


def _sense_articles(s: str) -> str:
    return _APOSTROFS.sub("", _ARTICLES.sub("", s))


def clau_nom(s: str, tipus: str = "nucli") -> str:
    """Clau per comparar un topònim amb un títol d'article.

    «Illa de s'Espalmador», «S'Espalmador» i «Espalmador» → «espalmador» (tipus illa);
    «Sant Jordi (Palma)» → «santjordi»; «Can Picafort» → «canpicafort».
    """
    # Patrimoni, coves, rutes i espais: no es treu cap paraula genèrica (la possessió «Crestatx» no és
    # l'article «Urbanització de Crestatx»)
    gen = _GEN_ILLA if tipus == "illa" else _GEN_PLATJA if tipus == "platja" else \
        _GEN_CAP if tipus in SENSE_GENERICS else _GEN_POBLACIO
    s = re.sub(r"\s*\(.*?\)\s*", " ", norm(s)).strip()  # treu el parèntesi de desambiguació
    while True:  # treu prefixos genèrics i articles, repetidament
        n = _sense_articles(gen.sub("", s))
        if n == s:
            break
        s = n
    return re.sub(r"[^a-z0-9]", "", s)


def te_generic_illa(s: str) -> bool:
    """«Illa de sa Torre», «s'Illot», «Isla Cana» → True; «es Vedrà», «Cala Salada» → False."""
    s = re.sub(r"\s*\(.*?\)\s*", " ", norm(s)).strip()
    return bool(_TE_GEN_ILLA.match(_sense_articles(s)))


def cerca_per_nom(lang: str, element: dict, tipus: str) -> str | None:
    """Article més proper amb el mateix nom (clau normalitzada), o None."""
    claus = {clau_nom(element["nom"], tipus)}
    if element.get("nom_osm"):
        claus.add(clau_nom(element["nom_osm"], tipus))
    claus.discard("")
    if not claus:
        return None
    # Un illot que es diu «Illa…/Illot…» només pot anar a un article que també ho digui:
    # així «Illeta de Cala Salada» no s'enllaça a la platja «Cala Salada» ni «Isla Cana» a «Es Caná».
    exigeix_generic = tipus == "illa" and te_generic_illa(element["nom"])
    radi = RADI[tipus]
    if tipus == "illa" and element.get("area_km2"):
        radi = int(min(10000, max(radi, (element["area_km2"] ** 0.5) * 1000)))
    # Els torrents són línies: es cerca al voltant de diversos punts del recorregut (naixement, mig, desembocadura…).
    punts = element.get("punts") or [[element["lat"], element["lon"]]]
    trobats = {}
    for lat, lon in punts:
        for d, t in articles_a_prop(lang, lat, lon, radi):
            trobats[t] = min(d, trobats.get(t, d))
    for t, _ in sorted(trobats.items(), key=lambda x: x[1]):  # del més proper al més llunyà
        if clau_nom(t, tipus) in claus and (not exigeix_generic or te_generic_illa(t)):
            return t
    return None


# ---------------------------------------------------------------------- Elements

titol("Elements")
elements: list[dict] = []  # cada un: id, tipus, nom, nom_osm, lat, lon, wikidata, wikipedia, ...


def afegeix(llista: list[dict], tipus: str) -> None:
    for x in llista:
        elements.append({**x, "_tipus": tipus})


afegeix(llegeix_json(DADES / "nuclis.json"), "nucli")
afegeix(llegeix_json(DADES / "barris.json"), "barri")
candidats = llegeix_json(DADES / "barris_candidats.json")
afegeix(candidats, "barri_candidat")
afegeix(llegeix_json(DADES / "illes.json"), "illa")
afegeix(llegeix_json(DADES / "cims.json"), "cim")
afegeix([f["properties"] for f in llegeix_json(DADES / "torrents.geojson")["features"]], "torrent")
afegeix([f["properties"] for f in llegeix_json(DADES / "embassaments.geojson")["features"]], "embassament")
afegeix(llegeix_json(DADES / "fars.json"), "far")
afegeix([f["properties"] for f in llegeix_json(DADES / "platges.geojson")["features"]], "platja")
afegeix(llegeix_json(DADES / "badies.json"), "badia")
afegeix(llegeix_json(DADES / "caps.json"), "cap")
# Espais protegits (etapa 16): l'ítem de Wikidata o l'article els posa 2d_espais_protegits.py (comprovats a mà).
afegeix(llegeix_json(DADES / "espais.json"), "espai")
# Patrimoni (etapa 17): tots tenen ítem de Wikidata (és la font)
afegeix(llegeix_json(DADES / "patrimoni.json"), "patrimoni")
afegeix(llegeix_json(DADES / "coves.json"), "cova")
afegeix([f["properties"] for f in llegeix_json(DADES / "rutes.geojson")["features"]], "ruta")
afegeix(llegeix_json(DADES / "miradors.json"), "mirador")
afegeix(llegeix_json(DADES / "colls.json"), "coll")
afegeix(llegeix_json(DADES / "transport.json"), "transport")
afegeix([f["properties"] for f in llegeix_json(DADES / "linies.geojson")["features"]], "linia")
for f in llegeix_json(DADES / "municipis.geojson")["features"]:
    p = f["properties"]
    elements.append({"id": f"mun:{p['ine']}", "nom": p["nom"], "lat": p["etiqueta"][1], "lon": p["etiqueta"][0],
                     "wikidata": p.get("wikidata"), "wikipedia": p.get("wikipedia"), "municipi": p["nom"],
                     "illa": p["illa"], "categoria": "Municipi", "_tipus": "municipi"})
for f in llegeix_json(DADES / "comarques.geojson")["features"]:
    p = f["properties"]
    elements.append({"id": f"com:{p['nom']}", "nom": p["nom"], "lat": p["etiqueta"][1], "lon": p["etiqueta"][0],
                     "illa": p["illa"], "categoria": "Comarca", "_tipus": "comarca"})
print("  " + ", ".join(f"{k}: {v}" for k, v in collections.Counter(e["_tipus"] for e in elements).items()))

# ---------------------------------------------------------------------- 1. Wikidata
titol("1. Sitelinks de Wikidata")
qids = sorted({e["wikidata"] for e in elements if e.get("wikidata")})
sitelinks: dict[str, dict[str, str]] = {}
for lot in per_lots([q for q in qids if f"wd2|{q}" not in cache], 50):
    r = api_wikidata(action="wbgetentities", ids="|".join(lot), props="sitelinks", sitefilter="cawiki|eswiki|enwiki")
    for q, ent in r["entities"].items():
        cache[f"wd2|{q}"] = {s[:-4]: v["title"] for s, v in ent.get("sitelinks", {}).items()}
    _noves += 1
for q in qids:
    sitelinks[q] = cache.get(f"wd2|{q}", {})
desa_cache(forca=True)
print(f"  {len(qids)} ítems de Wikidata · amb article en català: {sum('ca' in s for s in sitelinks.values())}")

# Wikidata i OSM poden enllaçar a una REDIRECCIÓ. Dos casos:
#  - cap a un ALTRE tema: p. ex. «Sant Francesc de s'Estany» → «Sant Josep de sa Talaia», o
#    «Penyals d'Honor» → «Comuna de Bunyola». Aquests enllaços es descarten i es passa al mètode o idioma següent.
#  - cap al MATEIX tema amb una altra grafia: «Puig de sa Talaia» → «Puig de la Talaia», «Puig de Son Nassi» →
#    «Puig de Son Nasi». Aquests es mantenen (el pas 3 ja segueix la redirecció fins al títol final).
# Es distingeixen comparant els noms: si el títol de destinació s'assembla prou a l'original, és el mateix tema.
titol("1b. Detecció d'enllaços que són redireccions")
candidats_titols = collections.defaultdict(set)
for e in elements:
    for lang, t in sitelinks.get(e.get("wikidata") or "", {}).items():
        candidats_titols[lang].add(t)
    osm_lang, _, osm_titol = (e.get("wikipedia") or "").partition(":")
    if osm_lang in IDIOMES and osm_titol:
        candidats_titols[osm_lang].add(osm_titol)
desti_redireccio: dict[tuple[str, str], str] = {}
for lang, titols in candidats_titols.items():
    for lot in per_lots(sorted(t for t in titols if f"redir3|{lang}|{t}" not in cache), 50):
        r = api_viquipedia(lang, action="query", titles="|".join(lot), redirects=1)
        normalitzats = {x["to"]: x["from"] for x in r["query"].get("normalized", [])}
        desti = {normalitzats.get(x["from"], x["from"]): x["to"] for x in r["query"].get("redirects", [])}
        for t in lot:
            cache[f"redir3|{lang}|{t}"] = desti.get(t, "")  # "" = no és una redirecció
        _noves += 1
    for t in titols:
        if cache[f"redir3|{lang}|{t}"]:
            desti_redireccio[(lang, t)] = cache[f"redir3|{lang}|{t}"]
desa_cache(forca=True)


def mateix_tema(a: str, b: str) -> bool:
    return difflib.SequenceMatcher(None, clau_nom(a), clau_nom(b)).ratio() >= 0.75


redireccions_previes = {k for k, d in desti_redireccio.items() if not mateix_tema(k[1], d)}
for (lang, t), d in sorted(desti_redireccio.items()):
    accio = "es descarta (un altre tema)" if (lang, t) in redireccions_previes else "es manté (mateix tema)"
    print(f"  {lang}: «{t}» → «{d}»: {accio}")


def es_redireccio(lang: str, t: str) -> bool:
    """Cert si l'enllaç és una redirecció cap a un ALTRE tema (s'ha de descartar)."""
    return (lang, t) in redireccions_previes

# ---------------------------------------------------------------------- 1c. Cerca pel títol (cims, torrents, embassaments, fars)
# Molts articles de torrents i muntanyes no tenen coordenades (p. ex. «Torrent de Pareis») i la geocerca no els
# troba. Per a aquests tipus es prova també el títol exacte, amb condicions: el nom ha de ser únic al mapa, l'article
# no pot ser una desambiguació i, si té coordenades, han de ser a menys de 10 km de l'element.
TIPUS_PER_TITOL = {"cim", "torrent", "embassament", "far", "platja", "badia", "cap", "coll"}
BALEARS_TEXT = re.compile(r"mallorca|menorca|eivissa|ibiza|formentera|cabrera|balear|pitiuses|pitiusas")
GENERIC_RELLEU = re.compile(r"^((es|sa|el|la|ses|na|en) )?(puig|penya|penyal|serra|morro|mola|moleta|talaia|coll|cap|turo|pujol|puget|muntanya|torrent\w*|riu|riera|barranc|embassament|far|balisa|torre|cal\w*|raco\w*|platj\w*|arenal\w*|badia|punta|port\w*)\b")
DIST_MAX_TITOL_KM = 10
recompte_noms = collections.Counter((e["_tipus"], norm(e["nom"])) for e in elements if e["_tipus"] in TIPUS_PER_TITOL)


def titol_candidat(nom: str) -> str:
    return nom[:1].upper() + nom[1:]


info_titols: dict[tuple[str, str], dict] = {}
titol("1c. Títols de cims, torrents, embassaments i fars")
for lang in IDIOMES:
    titols = sorted({titol_candidat(e["nom"]) for e in elements if e["_tipus"] in TIPUS_PER_TITOL})
    # Memòria cau títol per títol (clau «tit3|idioma|títol»): afegir elements nous només consulta els títols nous.
    falten = [t for t in titols if f"tit3|{lang}|{t}" not in cache]
    for lot in per_lots(falten, 50):
        if lot:
            r = api_viquipedia(lang, action="query", titles="|".join(lot), redirects=1, coprimary="all",
                               colimit="max", prop="coordinates|pageprops|description", ppprop="disambiguation")
            q = r["query"]
            cami = {x["from"]: x["to"] for x in q.get("normalized", []) + q.get("redirects", [])}
            pagines = {pg["title"]: pg for pg in q["pages"]}
            res = {}
            for t in lot:
                final = t
                for _ in range(3):
                    final = cami.get(final, final)
                pg = pagines.get(final, {"missing": True})
                c = (pg.get("coordinates") or [None])[0]
                res[t] = {"existeix": not pg.get("missing"), "desambig": "disambiguation" in pg.get("pageprops", {}),
                          "final": final, "coord": [c["lat"], c["lon"]] if c else None,
                          "descripcio": pg.get("description", "")}
            for t, info in res.items():
                cache[f"tit3|{lang}|{t}"] = info
            _noves += 1
            desa_cache()
    for t in titols:
        info_titols[(lang, t)] = cache[f"tit3|{lang}|{t}"]
desa_cache(forca=True)
print(f"  {sum(1 for v in info_titols.values() if v['existeix'] and not v['desambig'])} títols existents de "
      f"{len(info_titols)} consultats")


def cerca_per_titol(lang: str, e: dict, tipus: str) -> str | None:
    if tipus not in TIPUS_PER_TITOL or recompte_noms[(tipus, norm(e["nom"]))] != 1:
        return None
    candidat = titol_candidat(e["nom"])
    info = info_titols.get((lang, candidat))
    if not info or not info["existeix"] or info["desambig"]:
        return None
    # Si el títol redirigeix, la destinació ha de ser el mateix tema (p. ex. «Torrent de Biniaraix» →
    # «Barranc de Biniaraix» sí; «Torrent de Son Bordils» → «Torrent de Muro» o «els Castellots» → una llista, no).
    if info["final"] != candidat and not mateix_tema(candidat, info["final"]):
        return None
    # Noms sense paraula genèrica («Ferrer», «Graner», «el Putxet») poden ser qualsevol cosa (un llinatge, un barri
    # de Barcelona…): només s'accepten si l'article té coordenades a prop.
    if not info["coord"] and not GENERIC_RELLEU.match(norm(e["nom"])):
        return None
    # Sense coordenades, la descripció de l'article ha de dir que és a les Balears (p. ex. «torrent de Mallorca»):
    # hi ha molts «Puig Mitjà» o «Torrent de…» a Catalunya i al País Valencià.
    if not info["coord"] and not BALEARS_TEXT.search(norm(info.get("descripcio", ""))):
        return None
    if info["coord"]:
        punts = e.get("punts") or [[e["lat"], e["lon"]]]
        lat, lon = info["coord"]
        if min(math.hypot((lat - a) * 110.574, (lon - b) * 85.96) for a, b in punts) > DIST_MAX_TITOL_KM:
            return None
    return info["final"]


# ---------------------------------------------------------------------- 2. Resolució
titol("2. Resolució ca → es → en")
resultat: dict[str, dict | None] = {}
t0 = time.time()
pendents = [e for e in elements if e["_tipus"] != "comarca"]
for i, e in enumerate(pendents, 1):
    tipus = "barri" if e["_tipus"] == "barri_candidat" else e["_tipus"]
    sl = sitelinks.get(e.get("wikidata") or "", {})
    osm_lang, _, osm_titol = (e.get("wikipedia") or "").partition(":")
    trobat = None
    for lang in IDIOMES:
        if lang in sl and not es_redireccio(lang, sl[lang]):
            trobat = {"lang": lang, "titol": sl[lang], "metode": "wikidata"}
        elif osm_lang == lang and osm_titol and not es_redireccio(lang, osm_titol):
            trobat = {"lang": lang, "titol": osm_titol, "metode": "osm"}
        elif e.get("sense_geocerca"):
            # Estacions i ports esportius: es diuen com el poble («Bunyola», «Port de Pollença») i la geocerca
            # els donaria l'article del poble. Només l'enllaç de Wikidata o d'OSM.
            pass
        else:
            t = cerca_per_nom(lang, e, tipus)
            if t:
                trobat = {"lang": lang, "titol": t, "metode": "geocerca"}
            else:
                t = cerca_per_titol(lang, e, tipus)
                if t:
                    trobat = {"lang": lang, "titol": t, "metode": "titol"}
        if trobat:
            break
    resultat[e["id"]] = trobat
    if i % 100 == 0 or i == len(pendents):
        print(f"  {i}/{len(pendents)} · {time.time() - t0:.0f} s", flush=True)
desa_cache(forca=True)

# Un article trobat pel títol no es pot repetir: si un altre element ja el té per un mètode més fiable, es descarta;
# si el tenen diversos elements pel títol, només es queda el que té exactament aquell nom
# (p. ex. «Torrent dels Jueus» de Pollença redirigeix a «Torrent des Jueus», que és el de Llucmajor).
per_titol_article = collections.defaultdict(list)
for e in pendents:
    w = resultat.get(e["id"])
    if w:
        per_titol_article[w["titol"]].append(e)
descartats_titol = []
for t, es in per_titol_article.items():
    # Els espais protegits enllacen a mà l'article del lloc que protegeixen (el monument natural del Torrent de
    # Pareis → «Torrent de Pareis»): no compten, i el torrent conserva el seu enllaç.
    es = [e for e in es if e["_tipus"] != "espai"]
    per_t = [e for e in es if resultat[e["id"]]["metode"] == "titol"]
    if not per_t or len(es) == 1:
        continue
    altres = [e for e in es if resultat[e["id"]]["metode"] != "titol"]
    for e in per_t:
        if altres or titol_candidat(e["nom"]) != t:
            descartats_titol.append(f"{e['nom']} → {t}")
            resultat[e["id"]] = None
for d in descartats_titol:
    print(f"  · descartat (article ja assignat a un altre element): {d}")

# Línies de tren i metro: el número de la línia ha de sortir al títol de l'article. (A OSM, la relació de la T1 du
# l'ítem de Wikidata de la T2: «Línea T2 (SFM)».)
for e in pendents:
    w = resultat.get(e["id"])
    if e["_tipus"] == "linia" and e.get("ref") and w:
        num = re.sub(r"\D", "", e["ref"])
        if num and num not in re.findall(r"\d+", w["titol"]):
            print(f"  · descartat: {e['nom']} → «{w['titol']}» (és l'article d'una altra línia)")
            resultat[e["id"]] = None

# ---------------------------------------------------------------------- 2c. Platges i pobles amb el mateix article
# Moltes cales es diuen igual que el poble del costat (Cala Agulla, Cala Ferrera…) i la Viquipèdia en té un sol article.
# Es mira la descripció de l'article: si parla d'un nucli de població i no d'una platja, la platja no l'enllaça
# (el poble sí). Si parla d'una platja o cala, l'enllacen tots dos.
titol("2c. Platges i pobles amb el mateix article")
POBLACIO_TEXT = re.compile(r"nucli|poble|localitat|urbanitzaci|llogaret|barri|entitat de poblaci|nucleo|localidad|"
                           r"urbanizaci|pedania|village|town|settlement|hamlet|resort|municipi|municipio")
PLATJA_TEXT = re.compile(r"platja|cala|playa|beach|cove|bay|badia|arenal|ensenada")
titols_poblacio = {(w["lang"], w["titol"]) for e in pendents if e["_tipus"] in ("nucli", "barri", "barri_candidat")
                   for w in [resultat.get(e["id"])] if w}
conflictes = [e for e in pendents if e["_tipus"] == "platja" and resultat.get(e["id"])
              and (resultat[e["id"]]["lang"], resultat[e["id"]]["titol"]) in titols_poblacio]
for lang in IDIOMES:
    falten = sorted({resultat[e["id"]]["titol"] for e in conflictes if resultat[e["id"]]["lang"] == lang
                     and f"desc|{lang}|{resultat[e['id']]['titol']}" not in cache})
    for lot in per_lots(falten, 50):
        r = api_viquipedia(lang, action="query", titles="|".join(lot), prop="description", redirects=1)
        q = r["query"]
        cami = {x["from"]: x["to"] for x in q.get("normalized", []) + q.get("redirects", [])}
        desc_per_titol = {pg["title"]: pg.get("description", "") for pg in q["pages"]}
        for t in lot:
            cache[f"desc|{lang}|{t}"] = desc_per_titol.get(cami.get(t, t), "")
        _noves += 1
desa_cache(forca=True)
for e in conflictes:
    w = resultat[e["id"]]
    d = norm(cache.get(f"desc|{w['lang']}|{w['titol']}", ""))
    if POBLACIO_TEXT.search(d) and not PLATJA_TEXT.search(d):
        print(f"  · {e['nom']}: l'article «{w['titol']}» és del poble ({d[:50]}) → la platja queda sense enllaç")
        resultat[e["id"]] = None
print(f"  {len(conflictes)} platges/cales comparteixen article amb un poble o barri")

for e in elements:
    if e["_tipus"] == "comarca":
        resultat[e["id"]] = {"lang": "ca", "titol": ARTICLES_COMARQUES[e["nom"]], "metode": "manual"}
for k, w in WIKI_MANUAL.items():
    if k not in resultat:
        # Pot passar si OpenStreetMap canvia l'element: no s'atura la construcció, però s'avisa.
        print(f"  ATENCIÓ: WIKI_MANUAL fa referència a {k}, que ja no existeix. Reviseu-ho a 4_viquipedia.py.")
        continue
    resultat[k] = {**w, "metode": "manual"} if w else None

# ---------------------------------------------------------------------- 3. Comprovació dels títols
titol("3. Comprovació dels títols (existeixen, no són desambiguacions)")
per_idioma = collections.defaultdict(set)
for w in resultat.values():
    if w:
        per_idioma[w["lang"]].add(w["titol"])
problemes = []
redireccions: dict[tuple[str, str], str] = {}
# També a la memòria cau, títol per títol (`--actualitza-viquipedia` l'esborra quan es vol tornar a comprovar tot).
for lang, titols in per_idioma.items():
    for lot in per_lots(sorted(t for t in titols if f"chk|{lang}|{t}" not in cache), 50):
        r = api_viquipedia(lang, action="query", titles="|".join(lot), redirects=1, prop="pageprops", ppprop="disambiguation")
        q = r["query"]
        cami = {x["from"]: x["to"] for x in q.get("normalized", []) + q.get("redirects", [])}
        pagines = {pg["title"]: pg for pg in q["pages"]}
        for t in lot:
            final = t
            for _ in range(3):
                final = cami.get(final, final)
            pg = pagines.get(final, {"missing": True})
            problema = ("no existeix" if pg.get("missing") else
                        "és una pàgina de desambiguació" if "disambiguation" in pg.get("pageprops", {}) else "")
            cache[f"chk|{lang}|{t}"] = {"final": final, "problema": problema}
        _noves += 1
    for t in titols:
        info = cache[f"chk|{lang}|{t}"]
        if info["final"] != t:
            redireccions[(lang, t)] = info["final"]
        if info["problema"]:
            problemes.append(f"{lang}: «{info['final']}» {info['problema']}")
desa_cache(forca=True)


def titol_final(lang: str, t: str) -> str:
    vist = set()
    while (lang, t) in redireccions and t not in vist:
        vist.add(t)
        t = redireccions[(lang, t)]
    return t


dolents = {p.split("«")[1].split("»")[0] for p in problemes}
for k, w in resultat.items():
    if w:
        w["titol"] = titol_final(w["lang"], w["titol"])
        if w["titol"] in dolents:
            resultat[k] = None  # millor sense enllaç que un enllaç dolent
for p in problemes:
    print("  ·", p, "→ s'ha descartat l'enllaç (correcte)")
print(f"  {sum(len(t) for t in per_idioma.values())} títols comprovats · redireccions resoltes: {len(redireccions)}")

# ---------------------------------------------------------------------- 4. Barris finals
barris_final = llegeix_json(DADES / "barris.json") + [b for b in candidats if resultat.get(b["id"])]
barris_final.sort(key=lambda b: (b["municipi"] or "", norm(b["nom"])))
for b in candidats:
    if not resultat.get(b["id"]):
        resultat.pop(b["id"], None)  # els candidats sense article no surten al mapa

# ---------------------------------------------------------------------- 5. Desar i informe
desa_json(DADES / "wiki.json", resultat)
desa_json(DADES / "barris_final.json", barris_final)

ordre_tipus = {"comarca": 0, "municipi": 1, "nucli": 2, "barri": 3, "barri_candidat": 3, "illa": 4, "cim": 5, "torrent": 6, "embassament": 7, "far": 8, "platja": 9, "badia": 10, "cap": 11, "espai": 12, "patrimoni": 13, "cova": 14, "ruta": 15, "mirador": 16, "coll": 17, "transport": 18, "linia": 19}
files = []
for e in sorted(elements, key=lambda e: (ordre_tipus[e["_tipus"]], e.get("illa") or "", e.get("municipi") or "", norm(e["nom"]))):
    if e["id"] not in resultat:
        continue
    w = resultat[e["id"]] or {}
    url = f"https://{w['lang']}.wikipedia.org/wiki/{w['titol'].replace(' ', '_')}" if w else ""
    files.append({
        "tipus": "barri" if e["_tipus"] == "barri_candidat" else e["_tipus"],
        "categoria": e.get("categoria") or e.get("figura") or e.get("tipus") or "",
        "nom": e["nom"],
        "municipi": e.get("municipi") or "",
        "illa": e.get("illa") or e.get("prop_de") or "",
        "idioma": w.get("lang", "—"),
        "titol": w.get("titol", ""),
        "metode": w.get("metode", "cap"),
        "wikidata": e.get("wikidata") or "",
        "url": url,
        "lat": e["lat"],
        "lon": e["lon"],
    })
with open(DADES / "informe_wiki.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(files[0]), delimiter=";")
    w.writeheader()
    w.writerows(files)

titol("Resum")
taula = collections.defaultdict(collections.Counter)
for fila in files:
    taula[fila["tipus"]][fila["idioma"]] += 1
print(f"  {'tipus':10s} {'total':>6s} {'ca':>6s} {'es':>6s} {'en':>6s} {'cap':>6s}")
for tipus, c in taula.items():
    print(f"  {tipus:10s} {sum(c.values()):6d} {c['ca']:6d} {c['es']:6d} {c['en']:6d} {c['—']:6d}")
metodes = collections.Counter(f["metode"] for f in files)
print(f"  mètodes: {dict(metodes)}")
print(f"  barris: {len(llegeix_json(DADES / 'barris.json'))} segurs + {len(barris_final) - len(llegeix_json(DADES / 'barris.json'))} candidats amb article = {len(barris_final)}")
print("  Desat: dades/wiki.json, dades/barris_final.json, dades/informe_wiki.csv")
sys.exit(1 if problemes and len(problemes) > 10 else 0)

"""Etapa 10 (s'avança per poder provar les capes) — Construcció del fitxer únic.

Entrada: font/plantilla.html + dades/ (nuclis.json, barris_final.json, municipis.geojson, comarques.geojson,
         illes.geojson, cims.json, torrents.geojson, embassaments.geojson, fars.json, platges.geojson, badies.json,
         caps.json, espais.json, espais.geojson, patrimoni.json, coves.json, rutes.geojson, miradors.json, colls.json, transport.json, linies.geojson, wiki.json, osm_metadades.json)
Sortida: Mallorca_interactiu.html (a l'arrel del projecte), amb totes les dades incrustades.

Ús: python eines/5_construeix.py
"""

from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from datetime import datetime

from comu import ARREL, DADES, FONT, SORTIDA_HTML, llegeix_json, titol

MARCADOR = "/*__DADES__*/null"
RANG = {"Ciutat": 0, "Vila": 1, "Poble": 2, "Llogaret": 3, "Barri": 4}

wiki = llegeix_json(DADES / "wiki.json")


def w(id_: str) -> str | None:
    """Enllaç a la Viquipèdia compactat com «ca|Títol» (o None)."""
    x = wiki.get(id_)
    return f"{x['lang']}|{x['titol']}" if x else None


def net(props: dict) -> dict:
    """Treu les propietats buides (None) per estalviar espai."""
    return {k: v for k, v in props.items() if v is not None}


def punt(lon: float, lat: float, props: dict) -> dict:
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(lon, 5), round(lat, 5)]},
            "properties": net(props)}


def col(features: list) -> dict:
    return {"type": "FeatureCollection", "features": features}


titol("Dades")

# ---------------------------------------------------------------- Nuclis i barris (punts)
POBLACIO = llegeix_json(DADES / "poblacio.json")  # etapa 21
SIMBOLS = llegeix_json(DADES / "simbols.json")
nuclis = [punt(n["lon"], n["lat"], {
    "id": n["id"], "nom": n["nom"], "cat": n["categoria"], "rang": RANG[n["categoria"]],
    "mun": n["municipi"], "com": n["comarca"], "illa": n["illa"], "w": w(n["id"]),
    "pob": POBLACIO.get(n["id"], {}).get("pob"), "pob_any": POBLACIO.get(n["id"], {}).get("any"),
}) for n in llegeix_json(DADES / "nuclis.json")]
barris = [punt(b["lon"], b["lat"], {
    "id": b["id"], "nom": b["nom"], "cat": "Barri", "rang": RANG["Barri"],
    "mun": b["municipi"], "com": b["comarca"], "illa": b["illa"], "w": w(b["id"]),
}) for b in llegeix_json(DADES / "barris_final.json")]

# ---------------------------------------------------------------- Municipis
municipis, municipis_et = [], []
for f in llegeix_json(DADES / "municipis.geojson")["features"]:
    p = f["properties"]
    id_ = f"mun:{p['ine']}"
    props = {"id": id_, "nom": p["nom"], "cat": "Municipi", "com": p["comarca"], "illa": p["illa"], "cap": p["cap"],
             "pob": p.get("poblacio"), "pob_any": p.get("poblacio_any"), "area": p["area_km2"], "w": w(id_),
             "escut": SIMBOLS.get(id_, {}).get("escut"), "bandera": SIMBOLS.get(id_, {}).get("bandera")}
    municipis.append({"type": "Feature", "geometry": f["geometry"], "properties": net(props)})
    municipis_et.append(punt(*p["etiqueta"], {"id": id_, "nom": p["nom"]}))

# ---------------------------------------------------------------- Comarques
comarques, comarques_et = [], []
for i, f in enumerate(llegeix_json(DADES / "comarques.geojson")["features"]):
    p = f["properties"]
    id_ = f"com:{p['nom']}"
    props = {"id": id_, "nom": p["nom"], "cat": "Comarca", "illa": p["illa"], "n": p["n_municipis"],
             "area": p["area_km2"], "color": i, "w": w(id_)}
    comarques.append({"type": "Feature", "geometry": f["geometry"], "properties": net(props)})
    props_et = {"id": id_, "nom": p["nom"], "es_illa": p.get("es_illa", False), "area": p["area_km2"]}
    rot = p.get("rotacio", 0)
    if rot:
        # Etiqueta inclinada: va damunt una línia invisible amb aquesta direcció (MapLibre calcula la col·lisió
        # lletra per lletra; amb `text-rotate` reservaria tot el rectangle del text girat i xocaria amb tot).
        lon, lat = p["etiqueta"]
        mitja = 0.5  # mitja longitud de la línia, en graus de latitud (si és curta, el text no hi cap i no surt)
        dlon = mitja * math.cos(math.radians(rot)) / math.cos(math.radians(lat))
        dlat = mitja * math.sin(math.radians(rot))
        comarques_et.append({"type": "Feature", "properties": props_et, "geometry": {
            "type": "LineString", "coordinates": [[round(lon - dlon, 5), round(lat - dlat, 5)],
                                                  [round(lon + dlon, 5), round(lat + dlat, 5)]]}})
    else:
        comarques_et.append(punt(*p["etiqueta"], props_et))

# ---------------------------------------------------------------- Illes
# Els noms de les 4 illes grans van dins la mar, al costat de l'illa (com als atles): si anassin al centre
# taparien les viles de l'interior. (lon, lat)
# «anc» = quin punt del text cau a la coordenada (left = el text comença allà i s'allarga cap a l'est).
ETIQUETES_ILLES_GRANS = {
    "Mallorca": ((2.50, 39.36), "center"),   # al sud-oest, davant la Badia de Palma
    "Menorca": ((3.98, 39.78), "center"),    # al sud
    "Eivissa": ((1.66, 39.02), "left"),      # a l'est
    "Formentera": ((1.62, 38.70), "left"),   # a l'est de la Mola
}
illes, illes_et = [], []
for f in llegeix_json(DADES / "illes.geojson")["features"]:
    p = f["properties"]
    props = {"id": p["id"], "nom": p["nom"], "cat": {"illa_gran": "Illa", "illa": "Illa", "illot": "Illot"}[p["tipus"]],
             "tipus": p["tipus"], "area": p.get("area_km2"), "mun": p.get("municipi"), "prop": p.get("prop_de"),
             "w": w(p["id"])}
    if f["geometry"]:
        illes.append({"type": "Feature", "geometry": f["geometry"], "properties": net(props)})
    if p["tipus"] == "illa_gran":
        lloc, anc = ETIQUETES_ILLES_GRANS[p["nom"]]
        illes_et.append(punt(*lloc, {**props, "anc": anc}))
    else:
        illes_et.append(punt(*p["etiqueta"], props))

# ---------------------------------------------------------------- Muntanyes, turons i torrents (etapa 13)
cims = [punt(c["lon"], c["lat"], {
    "id": c["id"], "nom": c["nom"], "cat": c["categoria"], "ele": c["ele"], "ele_txt": c["ele_txt"],
    "mun": c["municipi"], "com": c["comarca"], "illa": c["illa"], "w": w(c["id"]),
}) for c in llegeix_json(DADES / "cims.json")]
torrents = []
for f in llegeix_json(DADES / "torrents.geojson")["features"]:
    p = f["properties"]
    torrents.append({"type": "Feature", "geometry": f["geometry"], "properties": net({
        "id": p["id"], "nom": p["nom"], "cat": "Torrent", "long": p["long_km"], "mun": p["municipi"],
        "muns": " · ".join(p["municipis"]), "com": p["comarca"], "illa": p["illa"], "lat": p["lat"], "lon": p["lon"],
        "w": w(p["id"]),
    })})

# ---------------------------------------------------------------- Embassaments i fars (etapa 14)
embassaments, embassaments_et = [], []
for f in llegeix_json(DADES / "embassaments.geojson")["features"]:
    p = f["properties"]
    props = net({"id": p["id"], "nom": p["nom"], "cat": "Embassament", "area": p["area_km2"], "mun": p.get("municipi"),
                 "com": p.get("comarca"), "illa": p.get("illa"), "w": w(p["id"])})
    embassaments.append({"type": "Feature", "geometry": f["geometry"], "properties": props})
    embassaments_et.append(punt(p["lon"], p["lat"], {"id": p["id"], "nom": p["nom"], "area": p["area_km2"]}))
fars = [punt(x["lon"], x["lat"], {
    "id": x["id"], "nom": x["nom"], "cat": "Far", "mun": x.get("municipi"), "com": x.get("comarca"),
    "illa": x.get("illa"), "w": w(x["id"]),
}) for x in llegeix_json(DADES / "fars.json")]

# ---------------------------------------------------------------- Costa: platges i cales, badies, caps (etapa 15)
platges, platges_et = [], []
for f in llegeix_json(DADES / "platges.geojson")["features"]:
    p = f["properties"]
    if f["geometry"]:
        platges.append({"type": "Feature", "geometry": f["geometry"], "properties": {"id": p["id"]}})
    platges_et.append(punt(p["lon"], p["lat"], {
        "id": p["id"], "nom": p["nom"], "cat": p["categoria"], "platja": p["te_platja"], "sup": p.get("superficie"),
        "area": p.get("area_km2"), "mun": p.get("municipi"), "com": p.get("comarca"), "illa": p.get("illa"),
        "w": w(p["id"]),
    }))
badies = [punt(x["lon"], x["lat"], {"id": x["id"], "nom": x["nom"], "cat": "Badia", "mun": x.get("municipi"),
                                     "illa": x.get("illa"), "w": w(x["id"])}) for x in llegeix_json(DADES / "badies.json")]
caps = [punt(x["lon"], x["lat"], {"id": x["id"], "nom": x["nom"], "cat": x["categoria"], "mun": x.get("municipi"),
                                   "com": x.get("comarca"), "illa": x.get("illa"), "w": w(x["id"])})
        for x in llegeix_json(DADES / "caps.json")]

# ---------------------------------------------------------------- Espais protegits (etapa 16)
# Polígons: cada espai pot tenir una part terrestre («t») i una de marina («m»), que van a capes diferents.
# L'etiqueta (i la fitxa) és una sola per espai, a la part terrestre si en té.
espais_info = {x["id"]: x for x in llegeix_json(DADES / "espais.json")}
espais = []
for f in llegeix_json(DADES / "espais.geojson")["features"]:
    p = f["properties"]
    x = espais_info[p["id"]]
    espais.append({"type": "Feature", "geometry": f["geometry"], "properties": {
        "id": p["id"], "part": p["part"], "ha": (x.get("ha_terra") or 0) + (x.get("ha_mar") or 0)}})


def llista_municipis(muns: list[str]) -> str | None:
    """«Escorca · Pollença · Bunyola i 15 més»: la fitxa no pot dur els 18 municipis de la Serra."""
    if len(muns) <= 4:
        return " · ".join(muns) or None
    return f"{' · '.join(muns[:3])} i {len(muns) - 3} més"


espais_et = [punt(x["lon"], x["lat"], {
    "id": x["id"], "nom": x["nom"], "cat": "EspaiT" if x["etiqueta"] == "t" else "EspaiM", "fig": x["figura"],
    "parts": x["parts"], "ha_t": x.get("ha_terra"), "ha_m": x.get("ha_mar"),
    "ha": (x.get("ha_terra") or 0) + (x.get("ha_mar") or 0), "gran": x["ha_etiqueta"] >= 1500,
    "muns": llista_municipis(x.get("municipis", [])), "mun": x.get("municipi"), "com": x.get("comarca"),
    "illa": x.get("illa"), "norma": x.get("norma"), "url": x.get("url"),
    "zones": ", ".join(x["zones"]) if x.get("zones") else None, "gestio": x.get("gestio"),
    "lim": x["limits"], "w": w(x["id"]),
}) for x in espais_info.values()]

# ---------------------------------------------------------------- Patrimoni (etapa 17)
CAT_PATRIMONI = {"jaciment": "Jaciment", "castell": "Castell", "torre": "Torre", "santuari": "Santuari",
                 "possessio": "Possessió"}
patrimoni = [punt(x["lon"], x["lat"], {
    "id": x["id"], "nom": x["nom"], "cat": CAT_PATRIMONI[x["grup"]], "fig": x["figura"], "alt": x.get("altres"),
    "prot": x.get("proteccio"), "img": x.get("imatge"), "mun": x.get("municipi"), "com": x.get("comarca"),
    "illa": x.get("illa"), "w": w(x["id"]),
}) for x in llegeix_json(DADES / "patrimoni.json")]

# ---------------------------------------------------------------- Coves (etapa 18). «gran» = notable (es veu de més lluny)
coves = [punt(x["lon"], x["lat"], {
    "id": x["id"], "nom": x["nom"], "cat": "Cova", "fig": x["figura"], "alt": x.get("altres"), "gran": x["notable"],
    "img": x.get("imatge"), "mun": x.get("municipi"), "com": x.get("comarca"), "illa": x.get("illa"), "w": w(x["id"]),
}) for x in llegeix_json(DADES / "coves.json")]

# ---------------------------------------------------------------- Rutes de senderisme (etapa 19)
rutes = []
for f in llegeix_json(DADES / "rutes.geojson")["features"]:
    p = f["properties"]
    rutes.append({"type": "Feature", "geometry": f["geometry"], "properties": net({
        "id": p["id"], "nom": p["nom"], "ref": p["ref"], "cat": "Ruta", "fig": f"Sender de gran recorregut · {p['ref']}",
        "km": p["km"], "etapes": p.get("etapes"), "muns": llista_municipis(p.get("municipis", [])), "mun": p.get("municipi"),
        "illa": p.get("illa"), "lim": p["limits"], "w": w(p["id"]),
    })})

# ---------------------------------------------------------------- Miradors, colls i transport (etapa 20)
miradors = [punt(x["lon"], x["lat"], {
    "id": x["id"], "nom": x["nom"], "cat": "Mirador", "fig": x["figura"], "alt": x.get("altres"), "gran": x["notable"],
    "mun": x.get("municipi"), "com": x.get("comarca"), "illa": x.get("illa"), "w": w(x["id"]),
}) for x in llegeix_json(DADES / "miradors.json")]
colls = [punt(x["lon"], x["lat"], {
    "id": x["id"], "nom": x["nom"], "cat": "Coll", "fig": x["figura"], "alt": x.get("altres"), "ele": x.get("ele"),
    "ele_txt": x.get("ele_txt"), "mun": x.get("municipi"), "com": x.get("comarca"), "illa": x.get("illa"), "w": w(x["id"]),
}) for x in llegeix_json(DADES / "colls.json")]
CAT_TRANSPORT = {"estacio": "Estació", "port": "Port", "aeroport": "Aeroport"}
transport = [punt(x["lon"], x["lat"], {
    "id": x["id"], "nom": x["nom"], "cat": CAT_TRANSPORT[x["grup"]], "fig": x["figura"], "linies": x.get("linies"),
    "iata": x.get("iata"), "mun": x.get("municipi"), "com": x.get("comarca"), "illa": x.get("illa"), "w": w(x["id"]),
}) for x in llegeix_json(DADES / "transport.json")]
linies = []
for f in llegeix_json(DADES / "linies.geojson")["features"]:
    p = f["properties"]
    linies.append({"type": "Feature", "geometry": f["geometry"], "properties": net({
        "id": p["id"], "nom": p["nom"], "cat": "LiniaTren" if p["grup"] == "tren" else "LiniaVaixell", "grup": p["grup"],
        "fig": p["figura"], "km": p["km"], "mun": p.get("municipi"), "illa": p.get("illa"), "lim": p["limits"],
        "w": w(p["id"]),
    })})

# ---------------------------------------------------------------- Data de les dades
meta = llegeix_json(DADES / "osm_metadades.json")
dates = [v.get("osm_base") for v in meta.values() if v.get("osm_base")]
data = datetime.fromisoformat(max(dates).replace("Z", "+00:00")).strftime("%d/%m/%Y") if dates else ""

DADES_MAPA = {
    "data": data,
    "nuclis": col(nuclis),
    "barris": col(barris),
    "municipis": col(municipis),
    "municipis_et": col(municipis_et),
    "comarques": col(comarques),
    "comarques_et": col(comarques_et),
    "illes": col(illes),
    "illes_et": col(illes_et),
    "cims": col(cims),
    "torrents": col(torrents),
    "embassaments": col(embassaments),
    "embassaments_et": col(embassaments_et),
    "fars": col(fars),
    "platges": col(platges),
    "platges_et": col(platges_et),
    "badies": col(badies),
    "caps": col(caps),
    "espais": col(espais),
    "espais_et": col(espais_et),
    "patrimoni": col(patrimoni),
    "coves": col(coves),
    "rutes": col(rutes),
    "miradors": col(miradors),
    "colls": col(colls),
    "transport": col(transport),
    "linies": col(linies),
}

# ---------------------------------------------------------------- Illa de cada element (etapa 22: filtre per illa)
# «il» = lletres de les illes on és l'element: M Mallorca, N Menorca, E Eivissa, F Formentera, C Cabrera
# (Palma: «MC»; ses Salines d'Eivissa i Formentera: «EF»). El filtre per illa de la plantilla fa servir
# ["in", lletra, ["get", "il"]]. Ordre: la propietat «illa» de l'element; si no en té, la geometria
# (caixes de cada illa amb els seus illots); si no, la del mateix identificador en una altra capa.
LLETRA_ILLA = {"Mallorca": "M", "Menorca": "N", "Eivissa": "E", "Formentera": "F", "Cabrera": "C"}
CAIXES_ILLA = {  # (oest, sud, est, nord)
    "M": (2.25, 39.25, 3.52, 40.02), "C": (2.80, 39.05, 3.12, 39.25), "N": (3.75, 39.75, 4.40, 40.15),
    "E": (1.10, 38.805, 1.72, 39.16), "F": (1.30, 38.60, 1.66, 38.805),
}
ORDRE_ILLES = "MNEFC"


def illa_de_punt(lon: float, lat: float) -> str | None:
    return next((k for k, (o, s, e, n) in CAIXES_ILLA.items() if o <= lon <= e and s <= lat <= n), None)


def posicions(geom: dict, extrems: bool = False):
    """Totes les posicions d'una geometria (o només els extrems de cada línia, per a les línies de vaixell)."""
    def visita(c):
        if isinstance(c[0], (int, float)):
            yield c
        elif extrems and isinstance(c[0][0], (int, float)):
            yield c[0]
            yield c[-1]
        else:
            for x in c:
                yield from visita(x)
    return visita(geom["coordinates"]) if geom else iter(())


def lletres_text(illa: str | None) -> set[str]:
    return {k for nom, k in LLETRA_ILLA.items() if illa and nom in illa}  # «Eivissa i Formentera» → E i F


per_id: dict[str, set[str]] = {}
for v in DADES_MAPA.values():
    for f in v["features"] if isinstance(v, dict) else []:
        if f["properties"].get("illa"):
            per_id.setdefault(f["properties"]["id"], set()).update(lletres_text(f["properties"]["illa"]))
sense_illa = []
for k, v in DADES_MAPA.items():
    for f in v["features"] if isinstance(v, dict) else []:
        p, g = f["properties"], f["geometry"]
        ll = lletres_text(p.get("illa"))
        if not ll or (g and g["type"] != "Point"):  # Palma (polígon) també és a Cabrera
            ll |= {x for x in (illa_de_punt(*c[:2]) for c in posicions(g, extrems=p.get("grup") == "vaixell")) if x}
        if not ll:
            ll = set(per_id.get(p["id"], ()))
        if not ll:
            sense_illa.append(f"{k}:{p['id']}")
        p["il"] = "".join(x for x in ORDRE_ILLES if x in ll)
print(f"  illa de cada element: {sum(len(v['features']) for v in DADES_MAPA.values() if isinstance(v, dict))} "
      f"elements, {len(sense_illa)} sense illa {sense_illa[:5]}")

for k, v in DADES_MAPA.items():
    if isinstance(v, dict):
        print(f"  {k:14s} {len(v['features']):4d} elements · {len(json.dumps(v, ensure_ascii=False)) / 1024:7,.0f} KB")

# ---------------------------------------------------------------- Incrustació
titol("Construcció")
plantilla = (FONT / "plantilla.html").read_text(encoding="utf-8")
if plantilla.count(MARCADOR) != 1:
    sys.exit(f"✗ La plantilla ha de contenir el marcador {MARCADOR} exactament una vegada")
js = json.dumps(DADES_MAPA, ensure_ascii=False, separators=(",", ":"))
# Seguretat: cap «<» dins el <script> (ni «</script>», ni «<!--», ni «<script»), encara que un nom d'OSM o de la
# Viquipèdia en dugués. \u003c és el mateix caràcter per a JSON i JavaScript.
js = js.replace("<", "\\u003c")
html = plantilla.replace(MARCADOR, js)
# Comentari de procedència just després del <!DOCTYPE html>
ara = datetime.now().strftime("%d/%m/%Y %H:%M")
html = html.replace("<!DOCTYPE html>", f"<!DOCTYPE html>\n<!-- Mapa interactiu de les Illes Balears · generat el {ara} "
                                       f"amb eines/5_construeix.py · dades d'OpenStreetMap del {data} -->", 1)

# ---------------------------------------------------------------- Comprovacions del fitxer final
errors = []
# 1. Cap referència a fitxers locals: tot ha de ser dins l'HTML o a internet (CDN, rajoles, Viquipèdia).
for atribut, valor in re.findall(r'\b(src|href)="([^"]*)"', html):
    if not re.match(r"^(https?:|#|mailto:|data:)", valor):
        errors.append(f"referència local: {atribut}=\"{valor}\"")
# 2. Les dades incrustades es poden tornar a llegir i quadren amb les originals.
ini = html.index("const DADES = ") + len("const DADES = ")
fi = html.index(";\n", ini)
try:
    llegit = json.loads(html[ini:fi])
    if llegit != DADES_MAPA:
        errors.append("les dades incrustades no coincideixen amb les originals")
except json.JSONDecodeError as e:
    errors.append(f"les dades incrustades no són JSON vàlid: {e}")
# 3. No queda cap marcador sense substituir.
if "__DADES__" in html:
    errors.append("ha quedat el marcador __DADES__ sense substituir")
# 3b. Cap identificador repetit entre capes: la fitxa busca les dades per l'identificador (cercaElement), i si dues
#     capes el comparteixen, una mostraria les dades de l'altra. (Revisió de l'etapa 20: un node d'OSM era cala i
#     port esportiu alhora, i un altre, coll i mirador.)
INDEXADES = ["nuclis", "barris", "municipis", "comarques", "illes_et", "cims", "torrents", "embassaments", "fars",
             "platges_et", "badies", "caps", "espais_et", "patrimoni", "coves", "rutes", "miradors", "colls",
             "transport", "linies"]
on_es = {}
for c in INDEXADES:
    for f in DADES_MAPA[c]["features"]:
        i = f["properties"]["id"]
        if i in on_es and on_es[i] != c:
            errors.append(f"identificador repetit {i}: és a «{on_es[i]}» i a «{c}»")
        on_es[i] = c
# 4. Sintaxi del JavaScript (si hi ha Node.js): un error de sintaxi deixaria el mapa en blanc.
node = shutil.which("node")
if node:
    for k, js_bloc in enumerate(re.findall(r"<script>([\s\S]*?)</script>", html)):
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tmp:
            tmp.write(js_bloc)
        r = subprocess.run([node, "--check", tmp.name], capture_output=True, text=True, encoding="utf-8")
        Path(tmp.name).unlink(missing_ok=True)
        if r.returncode:
            linies = r.stderr.strip().splitlines()
            motiu = next((l for l in linies if "Error" in l), linies[-1] if linies else "?")
            errors.append(f"error de sintaxi al JavaScript (bloc {k + 1}): {motiu[:200]}")
else:
    print("  (sense Node.js: no es comprova la sintaxi del JavaScript)")
# 5. Dominis externs que fa servir (informatiu).
dominis = sorted(set(re.findall(r"https://([a-z0-9.-]+\.[a-z]{2,})/", html)))

SORTIDA_HTML.write_text(html, encoding="utf-8", newline="\n")
mb = SORTIDA_HTML.stat().st_size / 1024 / 1024
print(f"  {SORTIDA_HTML.relative_to(ARREL)} · {mb:.2f} MB · dades del {data}")
print(f"  dominis externs: {', '.join(dominis)}")
if errors:
    for e in errors:
        print("  ✗", e)
    sys.exit(1)
# (Sense límit de mida: l'objectiu de 3 MB es va treure el 2026-11-18, decisió de l'usuari.)
print("  ✓ Sense referències a fitxers locals · dades incrustades vàlides"
      + (" · JavaScript sense errors de sintaxi" if node else ""))

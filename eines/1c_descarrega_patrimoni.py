"""Etapes 17-19 — Descàrrega del patrimoni (Wikidata): jaciments, castells, torres, santuaris, coves i possessions.

Desa a dades/wikidata_patrimoni.json tots els ítems amb coordenades dins les Balears que són béns protegits
(codi BIC, P808, o una protecció, P1435) o que són d'algun dels tipus que interessen (talaiot, naveta, torre de
sentinella, castell…). Per a cada ítem: coordenades, etiquetes (ca, es), tipus (P31), protecció, imatge (P18) i en
quines Viquipèdies (ca, es, en) té article. Els filtra i classifica l'script 2e_patrimoni.py.

Dues passes, per no carregar el servei SPARQL (limita les consultes pesades: HTTP 429):
  1. SPARQL: la llista d'ítems amb les seves propietats (una sola consulta)
  2. API de Wikidata (wbgetentities, lots de 50): els articles de cada ítem

Ús:
    python eines/1c_descarrega_patrimoni.py            # només baixa el que encara no hi és
    python eines/1c_descarrega_patrimoni.py --força    # torna a baixar-ho tot
"""

from __future__ import annotations

import collections
import re
import sys
import urllib.parse
from datetime import datetime, timezone

from comu import BBOX, DADES, ErrorHTTP, api_wikidata, desa_json, get_json, llegeix_json, per_lots, titol

SPARQL = "https://query.wikidata.org/sparql"
FITXER = DADES / "wikidata_patrimoni.json"

# Tipus que entren encara que l'ítem no tengui codi BIC ni protecció (identificadors comprovats a les dades).
TIPUS_EXTRA = {
    "Q1234547": "talaiot", "Q1234523": "naveta d'enterrament", "Q4885086": "naveta d'habitació",
    "Q20102367": "poblat talaiòtic", "Q947103": "torre de sentinella", "Q20034791": "torre de defensa",
    "Q81917": "torrassa", "Q23413": "castell", "Q1404207": "castell roquer", "Q1785071": "fort", "Q57831": "fortalesa",
    # Etapa 18: santuaris, ermites, monestirs, convents i oratoris; coves (molts no són BIC)
    "Q10631691": "santuari", "Q29553": "santuari", "Q840482": "santuari marià", "Q513550": "eremitori",
    "Q56750657": "ermita", "Q44613": "monestir", "Q6021560": "monestir", "Q96371565": "antic monestir",
    "Q9134984": "monestir secularitzat", "Q1128397": "convent", "Q76529788": "convent franciscà", "Q580499": "oratori",
    "Q35509": "cova", "Q2232001": "cova turística", "Q2455463": "cueva de estalactitas",
}

# Fitxers d'OSM amb enllaços a Wikidata que completen la llista, i l'etiqueta que en diu el tipus
FONTS_OSM = {"osm_patrimoni.json": "historic", "osm_santuaris.json": None, "osm_coves.json": "natural"}


def tipus_osm(tags: dict, clau: str | None) -> str:
    """historic=castle → «castle»; un santuari d'OSM → «place_of_worship» (o «monastery»)."""
    if clau:
        return tags.get(clau, "")
    return "monastery" if "monastery" in (tags.get("amenity"), tags.get("historic"), tags.get("building")) \
        else "place_of_worship"

CONSULTA = """SELECT ?item ?coord ?tipus ?tipusLabel ?prot ?protLabel ?bic ?img ?lca ?les WHERE {{
  SERVICE wikibase:box {{ ?item wdt:P625 ?coord .
    bd:serviceParam wikibase:cornerSouthWest "Point({oest} {sud})"^^geo:wktLiteral .
    bd:serviceParam wikibase:cornerNorthEast "Point({est} {nord})"^^geo:wktLiteral . }}
  {{ ?item wdt:P808 [] }} UNION {{ ?item wdt:P1435 [] }} UNION {{ VALUES ?t {{ {tipus} }} ?item wdt:P31 ?t }}
  OPTIONAL {{ ?item wdt:P31 ?tipus }}
  OPTIONAL {{ ?item wdt:P1435 ?prot }}
  OPTIONAL {{ ?item wdt:P808 ?bic }}
  OPTIONAL {{ ?item wdt:P18 ?img }}
  OPTIONAL {{ ?item rdfs:label ?lca FILTER(lang(?lca) = "ca") }}
  OPTIONAL {{ ?item rdfs:label ?les FILTER(lang(?les) = "es") }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "ca,es,en". }}
}}"""


def llista_sparql() -> list[dict]:
    sud, oest, nord, est = BBOX
    q = CONSULTA.format(sud=sud, oest=oest, nord=nord, est=est, tipus=" ".join(f"wd:{t}" for t in TIPUS_EXTRA))
    print("  consultant Wikidata (SPARQL)…")
    r = get_json(SPARQL, {"query": q, "format": "json"}, intents=1, timeout=180)  # sense reintents: vegeu main()
    # Una fila per combinació (tipus × protecció × imatge): s'ajunten per ítem.
    items: dict[str, dict] = {}
    for b in r["results"]["bindings"]:
        qid = b["item"]["value"].rsplit("/", 1)[-1]
        lon, lat = b["coord"]["value"].removeprefix("Point(").removesuffix(")").split()
        it = items.setdefault(qid, {"qid": qid, "lat": round(float(lat), 6), "lon": round(float(lon), 6),
                                    "ca": None, "es": None, "tipus": {}, "proteccio": {}, "bic": None, "imatge": None})
        if "lca" in b:
            it["ca"] = b["lca"]["value"]
        if "les" in b:
            it["es"] = b["les"]["value"]
        if "tipus" in b:
            it["tipus"][b["tipus"]["value"].rsplit("/", 1)[-1]] = b.get("tipusLabel", {}).get("value", "")
        if "prot" in b:
            it["proteccio"][b["prot"]["value"].rsplit("/", 1)[-1]] = b.get("protLabel", {}).get("value", "")
        if "bic" in b:
            it["bic"] = b["bic"]["value"]
        if "img" in b and not it["imatge"]:
            it["imatge"] = b["img"]["value"].rsplit("/", 1)[-1]  # nom del fitxer a Commons (codificat per a URL)
    return sorted(items.values(), key=lambda x: x["qid"])


def etiqueta(ent: dict, lang: str) -> str | None:
    return ent.get("labels", {}).get(lang, {}).get("value")


def valors(ent: dict, prop: str) -> list:
    return [c["mainsnak"].get("datavalue", {}).get("value") for c in ent.get("claims", {}).get(prop, [])
            if c["mainsnak"].get("snaktype") == "value"]


def completa_amb_osm(items: list[dict]) -> bool:
    """Afegeix a `items` els ítems enllaçats des d'OSM que encara no hi són, i anota a tots l'etiqueta historic=*
    d'OSM (ajuda a classificar-los). Torna True si ha canviat alguna cosa."""
    per_qid = {it["qid"]: it for it in items}
    osm = {}
    for fitxer, clau in FONTS_OSM.items():
        if not (DADES / fitxer).exists():
            continue
        for e in llegeix_json(DADES / fitxer)["elements"]:
            q = e["tags"].get("wikidata", "").strip()
            if re.fullmatch(r"Q\d+", q) and q not in osm:
                c = e if "lat" in e else e.get("center", {})
                osm[q] = {"historic": tipus_osm(e["tags"], clau), "id": f"{e['type'][0]}{e['id']}",
                          "lat": c.get("lat"), "lon": c.get("lon")}
    canvis = False
    for q, o in osm.items():
        if q in per_qid and per_qid[q].get("osm") != o["historic"]:
            per_qid[q]["osm"] = o["historic"]
            canvis = True
    nous = [q for q in osm if q not in per_qid]
    if not nous:
        return canvis
    print(f"  {len(nous)} ítems enllaçats des d'OSM que no hi eren: se'n demanen les dades…")
    afegeix_entitats(items, nous, osm)
    return True


# Classes que es cerquen amb el cercador de Wikidata (haswbstatement), no amb SPARQL: n'hi ha moltes que no són BIC
CLASSES_CERCA = {"Q2110788": "possessió"}  # etapa 19: les possessions de Mallorca (~470)


def completa_per_classe(items: list[dict]) -> bool:
    """Afegeix els ítems de les classes de CLASSES_CERCA que no hi són (cercador de l'API, no SPARQL)."""
    per_qid = {it["qid"] for it in items}
    nous = []
    for classe, nom in CLASSES_CERCA.items():
        trobats, cont = [], {}
        while True:
            r = api_wikidata(action="query", list="search", srsearch=f"haswbstatement:P31={classe}", srlimit=500,
                             srnamespace=0, **cont)
            trobats += [x["title"] for x in r["query"]["search"]]
            if "continue" not in r:
                break
            cont = {"sroffset": r["continue"]["sroffset"]}
        falten = [q for q in trobats if q not in per_qid and q not in nous]
        print(f"  {nom}: {len(trobats)} ítems a Wikidata · {len(falten)} de nous")
        nous += falten
    if nous:
        afegeix_entitats(items, nous, {})
    return bool(nous)


def afegeix_entitats(items: list[dict], nous: list[str], osm: dict) -> None:
    """Demana les dades de `nous` (wbgetentities) i les afegeix a `items`. `osm`: qid → element d'OSM que l'enllaça."""
    entitats = {}
    for lot in per_lots(nous, 50):
        r = api_wikidata(action="wbgetentities", ids="|".join(lot), props="labels|claims|sitelinks",
                         languages="ca|es", sitefilter="cawiki|eswiki|enwiki")
        entitats.update(r.get("entities", {}))
    # Noms dels tipus (P31) i de les proteccions (P1435) que surten
    refs = {v["id"] for ent in entitats.values() for p in ("P31", "P1435") for v in valors(ent, p) if isinstance(v, dict)}
    noms = {}
    for lot in per_lots(sorted(refs), 50):
        r = api_wikidata(action="wbgetentities", ids="|".join(lot), props="labels", languages="ca|es|en")
        for q, ent in r.get("entities", {}).items():
            noms[q] = etiqueta(ent, "ca") or etiqueta(ent, "es") or etiqueta(ent, "en") or q
    descartats = []
    sud, oest, nord, est = BBOX
    for q in nous:
        ent, o = entitats.get(q), osm.get(q, {"lat": None, "lon": None, "historic": None})
        if not ent or "missing" in ent:
            continue
        coord = next((v for v in valors(ent, "P625") if isinstance(v, dict)), None)
        lat, lon = (coord["latitude"], coord["longitude"]) if coord else (o["lat"], o["lon"])
        if lat is None or not (sud <= lat <= nord and oest <= lon <= est):
            continue  # sense coordenades, o fora de les Balears
        # L'enllaç d'OSM pot apuntar a una altra cosa (p. ex. una llista d'articles): les coordenades han de quadrar
        if o["lat"] is not None and ((lat - o["lat"]) * 110.6) ** 2 + ((lon - o["lon"]) * 86) ** 2 > 2 ** 2:
            descartats.append(f"{q} ({etiqueta(ent, 'ca') or etiqueta(ent, 'es')})")
            continue
        imatges = valors(ent, "P18")
        items.append({
            "qid": q, "lat": round(lat, 6), "lon": round(lon, 6),
            "ca": etiqueta(ent, "ca"), "es": etiqueta(ent, "es"),
            "tipus": {v["id"]: noms.get(v["id"], "") for v in valors(ent, "P31") if isinstance(v, dict)},
            "proteccio": {v["id"]: noms.get(v["id"], "") for v in valors(ent, "P1435") if isinstance(v, dict)},
            "bic": next(iter(valors(ent, "P808")), None),
            "imatge": urllib.parse.quote(imatges[0].replace(" ", "_")) if imatges else None,
            "viquipedia": [l for l in ("ca", "es", "en") if f"{l}wiki" in ent.get("sitelinks", {})],
            **({"osm": o["historic"]} if o["historic"] else {}),
        })
    if descartats:
        print(f"  · enllaços d'OSM que no quadren (coordenades a més de 2 km): {', '.join(descartats)}")
    items.sort(key=lambda x: x["qid"])


def main() -> int:
    forca = "--força" in sys.argv or "--forca" in sys.argv
    titol("Patrimoni (Wikidata)")
    vell = llegeix_json(FITXER) if FITXER.exists() else None
    dades = vell if vell and not forca else None
    if dades is None:
        try:
            llista = llista_sparql()
        except ErrorHTTP as e:
            # El servei SPARQL limita les consultes (HTTP 429, i demana esperar fins a 17 minuts): amb la llista
            # anterior el mapa es pot construir igualment.
            if not vell:
                raise
            print(f"ATENCIÓ: Wikidata (SPARQL) no respon ara ({str(e)[-60:]}); es fa servir la llista anterior, "
                  f"del {vell['_descarregat'][:10]}. Torna-ho a provar més tard amb --força.")
            dades = vell
        else:
            dades = {"_descarregat": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                     "_font": "Wikidata (query.wikidata.org i wbgetentities)", "items": llista}
            desa_json(FITXER, dades, compacte=True)
    else:
        print(f"  ja existeix {FITXER.name}; no torn a fer la consulta SPARQL (usa --força per refer-ho)")
    items = dades["items"]

    # Articles de la Viquipèdia (ca, es, en) de cada ítem que encara no els té
    falten = [it for it in items if "viquipedia" not in it]
    if falten:
        print(f"  consultant els articles de {len(falten)} ítems (lots de 50)…")
        per_qid = {it["qid"]: it for it in falten}
        for lot in per_lots(list(per_qid), 50):
            r = api_wikidata(action="wbgetentities", ids="|".join(lot), props="sitelinks",
                             sitefilter="cawiki|eswiki|enwiki")
            for qid, ent in r["entities"].items():
                enllacos = ent.get("sitelinks", {})
                per_qid[qid]["viquipedia"] = [l for l in ("ca", "es", "en") if f"{l}wiki" in enllacos]
        for it in falten:
            it.pop("articles", None)
            it.setdefault("viquipedia", [])
        desa_json(FITXER, dades, compacte=True)

    # Complement d'OSM: jaciments, castells, torres, santuaris i coves que a OSM duen enllaç a Wikidata però que no
    # són a la llista (Pol·lència, Ca na Costa, sa Caleta, Torre de Sanitja…). Se'n demanen les dades a l'API.
    if completa_amb_osm(items):
        desa_json(FITXER, dades, compacte=True)
    # Possessions (etapa 19): amb el cercador de Wikidata, perquè la majoria no són BIC i el SPARQL va limitat
    if completa_per_classe(items):
        desa_json(FITXER, dades, compacte=True)

    c = collections.Counter(t for it in items for t in it["tipus"].values())
    print(f"  {len(items)} ítems · baixat el {dades['_descarregat'][:10]} · {FITXER.stat().st_size / 1024:,.0f} KB")
    print(f"  amb article (ca, es o en): {sum(1 for it in items if it['viquipedia'])} · "
          f"amb imatge: {sum(1 for it in items if it['imatge'])}")
    print("  tipus més freqüents:", ", ".join(f"{k} {v}" for k, v in c.most_common(12)))
    if len(items) < 1500:
        print(f"ATENCIÓ: només {len(items)} ítems (n'hi solia haver uns 2.200)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

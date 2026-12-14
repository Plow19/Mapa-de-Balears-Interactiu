"""Etapes 17-19 — Patrimoni: talaiots, navetes i jaciments; castells; torres; santuaris i ermites; possessions.

Entrada: dades/wikidata_patrimoni.json (1c_descarrega_patrimoni.py), osm_municipis.json
Sortida: dades/patrimoni.json   un element per bé: grup («jaciment», «castell», «torre»), figura, nom, on és, protecció,
                                imatge de Commons i ítem de Wikidata

Ús: python eines/2e_patrimoni.py

Decisions (2026-11-18):
  - Font: Wikidata (els béns d'interès cultural de les Balears hi són gairebé tots, amb tipus i article). OSM en té
    molts menys i sense classificar.
  - Tres capes: talaiots, navetes i jaciments · castells i fortaleses · torres de defensa i talaies.
  - Jaciments: hi entren els talaiots, navetes, taules, poblats i dòlmens, i qualsevol altre jaciment que tengui
    article a la Viquipèdia. Els ~900 jaciments genèrics sense article (sobretot el catàleg de Menorca) no hi van.
  - Fora: creus de terme, cases fortes i possessions, esglésies (aniran amb «Santuaris, monestirs i ermites»).
  - Noms amb dues parts («Talaiot de Son Massot / Sa Barraca de l'Amo»): la primera és el nom; la segona, «També».
"""

from __future__ import annotations

import collections
import re
import sys
import urllib.parse

from shapely.geometry import Point
from shapely.prepared import prep

from comu import DADES, desa_json, llegeix_json, titol
from territori import dist_km, municipi_a_comarca, municipi_a_illa, nom_osm, norm, normalitza_nom, poligon_relacio

# Tipus de Wikidata (P31) → grup. Identificadors comprovats a les dades (2026-11-18).
TIPUS_CASTELL = {"Q23413": "castell", "Q1404207": "castell roquer", "Q1785071": "fort", "Q57831": "fortalesa",
                 "Q57821": "fortificació", "Q16748868": "muralla urbana"}
TIPUS_TORRE = {"Q947103": "torre de sentinella", "Q20034791": "torre de defensa", "Q81917": "torrassa"}
TIPUS_JACIMENT = {"Q839954": "jaciment arqueològic", "Q1234547": "talaiot", "Q1234523": "naveta d'enterrament",
                  "Q4885086": "naveta d'habitació", "Q20102367": "poblat talaiòtic", "Q200141": "necròpolis",
                  "Q665247": "hipogeu", "Q48794661": "zona arqueològica", "Q164240": "megàlit",
                  "Q20918933": "basílica paleocristiana", "Q918230": "vil·la romana",
                  "Q2916962": "sepulcre", "Q1708422": "assentament arqueològic", "Q125857579": "necròpolis púnica",
                  "Q107317722": "santuari talaiòtic"}
# Una cova (Q35509) és un jaciment només si és un bé protegit (les coves amb restes prehistòriques ho són);
# les altres (Drac, Hams, Artà…) van a la capa de coves (2f_coves.py).
TIPUS_COVA = "Q35509"
# Etapa 18: santuaris, ermites, monestirs, convents i oratoris
TIPUS_SANTUARI = {"Q10631691": "santuari", "Q29553": "santuari", "Q840482": "santuari marià", "Q513550": "eremitori",
                  "Q56750657": "ermita", "Q44613": "monestir", "Q6021560": "monestir", "Q96371565": "antic monestir",
                  "Q9134984": "monestir secularitzat", "Q1128397": "convent", "Q76529788": "convent franciscà",
                  "Q580499": "oratori", "Q64732764": "església rupestre"}
SANTUARI_NOM = re.compile(r"^(santuari|ermita|eremitori|monestir|convent|cartoixa|oratori)\b")
FIGURA_SANTUARI = [
    (r"^santuari", "Santuari"), (r"^(ermita|eremitori)", "Ermita"), (r"\bcartoixa\b", "Cartoixa"),
    (r"\bmonestir\b", "Monestir"), (r"\bconvent\b", "Convent"), (r"\boratori\b", "Oratori"),
]
FIGURA_SANTUARI_PER_TIPUS = {"santuari": "Santuari", "santuari marià": "Santuari", "eremitori": "Ermita",
                             "ermita": "Ermita", "monestir": "Monestir", "antic monestir": "Monestir",
                             "monestir secularitzat": "Monestir", "convent": "Convent", "convent franciscà": "Convent",
                             "oratori": "Oratori", "església rupestre": "Església rupestre"}
# Convents i oratoris (sobretot de ciutat) només si tenen article
SANTUARIS_AMB_ARTICLE = {"Convent", "Oratori"}
# Etapa 19: possessions de Mallorca (totes; si l'ítem també és castell, torre, jaciment o santuari, va a aquell grup)
TIPUS_POSSESSIO = "Q2110788"
# Ítems que no són el monument: una llista d'articles, o una illa, muntanya, cap, platja o llac (OSM de vegades
# enllaça el jaciment a l'ítem del lloc: la necròpolis de l'Illot des Porros → l'illot)
TIPUS_NO = {"Q13406463", "Q23442", "Q8502", "Q185113", "Q40080", "Q23397"}
# Tipus genèrics («monument», «torre»): el grup es decideix pel nom.
TIPUS_GENERICS = {"Q4989906": "monument", "Q12518": "torre"}

# Figura (el que surt a la fitxa) segons el nom; si el nom no diu res, segons el tipus. L'ordre importa:
# «Poblat i hipogeus de Torre d'en Galmés» és un poblat; «Naveta i hipogeu de…», una naveta.
FIGURA_JACIMENT = [
    (r"\b(pol.lentia|pol.lencia|sanisera)\b", "Ciutat romana"), (r"\bsantuari\b", "Santuari talaiòtic"),
    (r"\btaula\b", "Taula"), (r"\bnavet", "Naveta"), (r"\btalai[ao]ts?\b", "Talaiot"),
    (r"\b(poblat|assentament)", "Poblat"), (r"\bnecropoli", "Necròpolis"),
    (r"\b(hipogeu|coves? artificials?)", "Hipogeu"), (r"\b(dolmen|sepulcre megal)", "Dòlmen"),
    (r"\bbasilica\b", "Basílica paleocristiana"), (r"\b(roma|roman[ae]?s?|vil.la)\b", "Restes romanes"),
    (r"\bcov(a|es)\b", "Cova"),
]
FIGURA_PER_TIPUS = {"talaiot": "Talaiot", "naveta d'enterrament": "Naveta", "naveta d'habitació": "Naveta",
                    "poblat talaiòtic": "Poblat", "necròpolis": "Necròpolis", "hipogeu": "Hipogeu",
                    "megàlit": "Megàlit", "basílica paleocristiana": "Basílica paleocristiana",
                    "vil·la romana": "Restes romanes", "cova": "Cova", "sepulcre": "Sepulcre",
                    "assentament arqueològic": "Poblat", "necròpolis púnica": "Necròpolis",
                    "santuari talaiòtic": "Santuari talaiòtic"}
FIGURA_CASTELL_PER_TIPUS = {"castell": "Castell", "castell roquer": "Castell", "fort": "Fort", "fortalesa": "Fortalesa",
                            "fortificació": "Fortificació", "muralla urbana": "Murades"}
# Jaciments que entren encara que no tenguin article (els que demana la llista: talaiots, navetes…)
FIGURES_SEMPRE = {"Talaiot", "Naveta", "Taula", "Poblat", "Dòlmen"}
FIGURA_CASTELL = [
    (r"\b(murad|muralla|recinte (e?mmurallat|murat))", "Murades"), (r"\bbastio\b", "Bastió"),
    (r"\bbateria\b", "Bateria"), (r"\bforti\b", "Fortí"), (r"\bpalau\b|\balmudaina\b", "Palau"), (r"\besglesia\b", "Església fortificada"),
    (r"\bfortalesa\b", "Fortalesa"), (r"\bfort\b", "Fort"), (r"\bcastell\b", "Castell"),
]
# Torres genèriques (P31 «torre») que no són de defensa
NO_TORRE = re.compile(r"fabrica|electricitat|palau|campanar|esglesia|torre major|molí|moli\b")
TORRE_NOM = re.compile(r"^(torre|torrassa|talaia|castell)\b")
# Grup segons l'etiqueta historic=* d'OSM, quan Wikidata no en diu el tipus
GRUP_OSM = {"archaeological_site": "jaciment", "castle": "castell", "fort": "castell", "tower": "torre",
            "martello_tower": "torre"}
# Creus de terme, cases fortes, possessions i esglésies: no hi van encara que OSM els marqui com a castell o jaciment
TIPUS_FORA = {"Q2309609", "Q1408475", "Q2110788", "Q16970"}
# Santuaris d'OSM (amenity=place_of_worship o monastery)
OSM_SANTUARI = {"place_of_worship", "monastery"}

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
    """Cabrera és del municipi de Palma, però és una illa a part (igual que a les etapes 13 a 16)."""
    if 39.10 <= p.y <= 39.25 and 2.85 <= p.x <= 3.05:
        return "Cabrera"
    return M2I[norm(mun)] if mun else None


def figura(nom: str, tipus: set[str], taula: list[tuple[str, str]], per_tipus: dict[str, str], defecte: str) -> str:
    n = norm(nom)
    for patro, fig in taula:
        if re.search(patro, n):
            return fig
    for t in tipus:
        if t in per_tipus:
            return per_tipus[t]
    return defecte


def parts_nom(etiqueta: str) -> tuple[str, str | None]:
    """«Talaiot de Son Massot / Sa Barraca de l'Amo» → («Talaiot de Son Massot», «sa Barraca de l'Amo»)."""
    trossos = [t.strip() for t in re.split(r"\s+[/–-]\s+", etiqueta) if t.strip()]
    # «Torre del puig de Missa», «Necròpolis de cala es Canutells» → «Puig», «Cala» (són noms propis)
    trossos = [re.sub(r"\b(de|del|des) (puig|cala|cap|coll|port|turó|serral)\b",
                      lambda m: f"{m[1]} {m[2].capitalize()}", t) for t in trossos]
    nom = normalitza_nom(trossos[0])
    altres = " · ".join(normalitza_nom(t) for t in trossos[1:]) or None
    return nom, altres


titol("Classificació")
dades = llegeix_json(DADES / "wikidata_patrimoni.json")
elements, desc = [], collections.Counter()
sense_ca = []
for it in dades["items"]:
    tipus = set(it["tipus"])
    etiqueta = (it["ca"] or it["es"] or "").replace("’", "'")  # apòstrof recte: «Ca n’Alou» → «Ca n'Alou»
    if not etiqueta:
        desc["sense nom"] += 1
        continue
    if not it["ca"]:
        sense_ca.append(etiqueta)
    nom, altres = parts_nom(etiqueta)
    n = norm(etiqueta)
    noms_tipus = {TIPUS_CASTELL.get(t) or TIPUS_TORRE.get(t) or TIPUS_JACIMENT.get(t) or TIPUS_GENERICS.get(t) for t in tipus}
    noms_tipus.discard(None)
    # (si també és d'un tipus de patrimoni, sí que hi va: «Torre de na Seca» és muntanya i torre; na Guardis, illot
    # i jaciment)
    patrimoni = tipus & (set(TIPUS_CASTELL) | set(TIPUS_TORRE) | set(TIPUS_JACIMENT) | set(TIPUS_SANTUARI))
    if "Q13406463" in tipus or (tipus & TIPUS_NO and not patrimoni) or re.match(r"far\b", n):
        desc["no és un lloc, o és un far (ja són a la seva capa)"] += 1
        continue
    if "Q2232001" in tipus:  # cova turística (Coves del Drac, que també és jaciment BIC): va a la capa de coves
        desc["cova turística (va a la capa de coves)"] += 1
        continue
    cova_bic = TIPUS_COVA in tipus and (it["bic"] or it["proteccio"])
    if tipus & set(TIPUS_CASTELL):
        grup = "castell"
    elif tipus & set(TIPUS_TORRE) or (tipus & {"Q12518"} and TORRE_NOM.match(n) and not NO_TORRE.search(n)):
        grup = "torre"
    elif tipus & set(TIPUS_JACIMENT) or cova_bic or \
            (tipus & {"Q4989906"} and any(re.search(p, n) for p, _ in FIGURA_JACIMENT)):
        grup = "jaciment"
    elif tipus & set(TIPUS_SANTUARI) or SANTUARI_NOM.match(n) or it.get("osm") in OSM_SANTUARI:
        grup = "santuari"
    elif TIPUS_POSSESSIO in tipus:
        grup = "possessio"
    elif it.get("osm") in GRUP_OSM and not tipus & TIPUS_FORA:
        grup = GRUP_OSM[it["osm"]]
        if grup == "castell" and n.startswith("torre"):
            grup = "torre"
    else:
        desc["altres tipus (creus, cases fortes, esglésies…)"] += 1
        continue
    if grup == "castell":
        fig = figura(etiqueta, noms_tipus, FIGURA_CASTELL, FIGURA_CASTELL_PER_TIPUS, "Castell")
    elif grup == "torre":
        fig = "Torrassa" if "torrassa" in noms_tipus or n.startswith("torrassa") else \
            "Talaia" if n.startswith("talaia") else "Torre de defensa"
    elif grup == "possessio":
        fig = "Possessió"
    elif grup == "santuari":
        fig = figura(etiqueta, {TIPUS_SANTUARI[t] for t in tipus if t in TIPUS_SANTUARI}, FIGURA_SANTUARI,
                     FIGURA_SANTUARI_PER_TIPUS, "Santuari")
        if fig in SANTUARIS_AMB_ARTICLE and not it["viquipedia"]:
            desc["convent o oratori sense article"] += 1
            continue
    else:
        fig = figura(etiqueta, noms_tipus, FIGURA_JACIMENT, FIGURA_PER_TIPUS, "Jaciment arqueològic")
        if not it["viquipedia"] and fig not in FIGURES_SEMPRE:
            desc["jaciment sense article (no és talaiot, naveta, taula, poblat ni dòlmen)"] += 1
            continue
    p = Point(it["lon"], it["lat"])
    mun = municipi_de(p)
    if not mun:
        desc["fora de les illes"] += 1
        continue
    proteccio = sorted({v[:1].upper() + v[1:] for v in it["proteccio"].values()
                        if re.search(r"inter[eè]s cultural|catalogat|patrimoni de la humanitat", v, re.I)})
    elements.append({k: v for k, v in {
        "id": it["qid"], "nom": nom, "altres": altres, "grup": grup, "figura": fig,
        "lat": it["lat"], "lon": it["lon"], "municipi": mun, "comarca": M2C.get(norm(mun)), "illa": illa_de(p, mun),
        "proteccio": " · ".join(proteccio) or None, "bic": it["bic"],
        "imatge": urllib.parse.unquote(it["imatge"]) if it["imatge"] else None,
        "wikidata": it["qid"], "viquipedia": it["viquipedia"] or None,
    }.items() if v is not None})

# Santuaris d'OSM que no són a la llista de Wikidata (ermites i oratoris rurals, sobretot)
qids = {it["qid"] for it in dades["items"]}
for e in llegeix_json(DADES / "osm_santuaris.json")["elements"]:
    t = e["tags"]
    if t.get("wikidata") in qids or not nom_osm(t):
        continue
    nom, altres = parts_nom(nom_osm(t))
    fig = figura(nom_osm(t), set(), FIGURA_SANTUARI, {}, "")
    if not fig or (fig in SANTUARIS_AMB_ARTICLE and not t.get("wikipedia")):
        desc["santuari d'OSM sense nom clar («Convent», «Santa Teresa»…), o convent/oratori sense article"] += 1
        continue
    c = e if "lat" in e else e.get("center", {})
    p = Point(c["lon"], c["lat"])
    mun = municipi_de(p)
    if not mun:
        desc["fora de les illes"] += 1
        continue
    elements.append({k: v for k, v in {
        "id": f"{e['type'][0]}{e['id']}", "nom": nom, "altres": altres, "grup": "santuari", "figura": fig,
        "lat": round(c["lat"], 6), "lon": round(c["lon"], 6), "municipi": mun, "comarca": M2C.get(norm(mun)),
        "illa": illa_de(p, mun), "wikipedia": t.get("wikipedia"),
    }.items() if v is not None})

GENERICS_LLOC = re.compile(r"\b(poblat|talaiotic|prehistoric|prehistorica|prehistoriques|conjunt|restes|jaciment|"
                           r"arqueologic|assentament|murat|santuari|ermita|eremitori|monestir|convent|oratori|cartoixa|"
                           r"nostra|senyora|mare|deu|de|des|del|d|sa|ses|es|s|la|el|en|na|n)\b")


def clau_lloc(e: dict) -> str:
    """Figura + nom del lloc: «Poblat prehistòric de Capocorb Vell» i «Poblat talaiòtic de Capocorb Vell» →
    «Poblat|capocorbvell» (el mateix jaciment, amb dos ítems a Wikidata). Als santuaris no compta la figura:
    «Ermita de Bonany» (OSM) i «Santuari de Bonany» (Wikidata) són el mateix lloc."""
    davant = "santuari" if e["grup"] == "santuari" else e["figura"]
    nom = re.sub(r"\bso n'", "son ", norm(e["nom"]))  # «So n'Amer» = «Son Amer»
    return davant + "|" + re.sub(r"[^a-z0-9]", "", GENERICS_LLOC.sub(" ", nom.replace("'", " ")))


def mateix_conjunt(e: dict, x: dict) -> bool:
    """Una basílica o església dins un santuari (Basílica de la Mare de Déu de Lluc ↔ Santuari de Lluc)."""
    return e["grup"] == x["grup"] == "santuari" and bool(re.match(r"(basilica|esglesia)\b", norm(e["nom"]))) \
        and dist_km(Point(e["lon"], e["lat"]), Point(x["lon"], x["lat"])) < 0.3


# Duplicats: el mateix nom (o la mateixa figura i el mateix lloc) a menys de 500 m. Es queda el que té article o imatge.
elements.sort(key=lambda e: (not (e.get("viquipedia") or e.get("wikipedia")), not e.get("imatge"), e["id"]))
nets = []
for e in elements:
    if any(((norm(e["nom"]) == norm(x["nom"]) or clau_lloc(e) == clau_lloc(x))
            and dist_km(Point(e["lon"], e["lat"]), Point(x["lon"], x["lat"])) < 0.5) or mateix_conjunt(e, x)
           for x in nets):
        desc["duplicat (mateix nom a < 500 m, o la basílica d'un santuari)"] += 1
        continue
    nets.append(e)
elements = sorted(nets, key=lambda e: (e["grup"], e["illa"] or "", norm(e["nom"])))

errors = []
for grup in ("jaciment", "castell", "torre", "santuari", "possessio"):
    es = [e for e in elements if e["grup"] == grup]
    c = collections.Counter(e["figura"] for e in es)
    illes = collections.Counter(e["illa"] for e in es)
    print(f"  {grup}: {len(es)} · amb article {sum(1 for e in es if e.get('viquipedia'))} · "
          f"amb imatge {sum(1 for e in es if e.get('imatge'))}")
    print(f"     figures: {dict(c.most_common())}")
    print(f"     per illa: {dict(illes.most_common())}")
print(f"  descartats: {dict(desc)}")
if sense_ca:
    print(f"  sense etiqueta en català ({len(sense_ca)}; es fa servir la castellana): {', '.join(sense_ca[:12])}…")
for nom in ("Naveta des Tudons", "Castell de Bellver", "Castell de Capdepera", "Torre de Fornells", "Raixa", "Alfàbia"):
    if not any(norm(e["nom"]) == norm(nom) for e in elements):
        errors.append(f"no hi ha «{nom}»")

desa_json(DADES / "patrimoni.json", elements)
print(f"\nDesat: dades/patrimoni.json ({len(elements)} elements de patrimoni)")
for e in errors:
    print("  ✗", e)
if not errors:
    print("  ✓ Patrimoni correcte")
sys.exit(1 if errors else 0)

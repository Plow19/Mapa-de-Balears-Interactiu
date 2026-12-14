"""Etapa 16 — Espais protegits: espais naturals (parcs, paratges, reserves i monuments naturals) i reserves marines.

Entrada: dades/ideib_enp.geojson, ideib_reserves_marines.geojson (1b_descarrega_ideib.py), osm_municipis.json
Sortida:
    dades/espais.json       un element per espai: nom, figura, superfícies, municipis, norma, Viquipèdia…
    dades/espais.geojson    polígons: per a cada espai, la part terrestre («t») i la marina («m») per separat

Ús: python eines/2d_espais_protegits.py

Decisions (2026-11-17):
  - Fonts oficials del Govern (IDEIB), no OpenStreetMap: a OSM hi falten la Serra de Tramuntana i diverses reserves
    marines, i n'hi ha de duplicades o mal etiquetades.
  - Espais naturals protegits (llei 5/2005): un element per espai, amb la part terrestre i la marina (si en té).
  - Reserves marines: un element per reserva. Les zones internes (reserva integral, usos restringits…) s'ajunten a
    la seva reserva, i les zones sense nom de reserva (illa del Toro, Malgrats, illa del Sec…) van a la reserva que
    les conté.
  - No s'hi posa la Xarxa Natura 2000 (LIC/ZEPA): són més de 100 àrees que se superposen i cobririen tota la costa.
"""

from __future__ import annotations

import collections
import re
import sys
from datetime import datetime, timezone

from shapely import set_precision
from shapely.geometry import MultiPolygon, Point, Polygon, mapping, shape
from shapely.ops import polylabel, unary_union
from shapely.prepared import prep

from comu import DADES, desa_json, llegeix_json, titol
from territori import dist_km, km2, municipi_a_comarca, municipi_a_illa, nom_osm, norm, normalitza_nom, poligon_relacio

TOL = 0.0002            # graus ≈ 17–22 m (els municipis es simplifiquen a 0,00025)
PART_MINIMA_HA = 0.5    # parts terrestres més petites (illots, retalls) no es dibuixen
FORAT_MAXIM_HA = 2.0    # forats més petits dins la part marina (illots) es tapen

# Ítems de Wikidata dels espais naturals (per codi d'espai), comprovats a mà el 2026-11-17 (cerca per WDPA ID).
WIKIDATA_ENP = {
    "ES530002": "Q1968721",   # Parc Nacional Maritimoterrestre de l'Arxipèlag de Cabrera
    "ES530001": "Q2052009",   # Parc Natural de s'Albufera de Mallorca
    "ES530003": "Q429216",    # Parc Natural de Mondragó
    "ES530004": "Q1530661",   # Parc Natural de s'Albufera des Grau
    "ES530007": "Q1740347",   # Parc Natural de la Península de Llevant
    "ES530010": "Q2274441",   # Parc Natural de ses Salines d'Eivissa i Formentera
    "ES0000037": "Q89912060", # Parc Natural Maritimoterrestre es Trenc-Salobrar de Campos (només en castellà)
    "ES530009": "Q19367603",  # Reserva Natural Especial de s'Albufereta
}
# Espais sense ítem propi amb article: l'article que en parla (comprovat a mà el 2026-11-17).
WIKIPEDIA_ENP = {
    "ES530005": "ca:Dragonera",                  # «Parc Natural de sa Dragonera» hi redirigeix
    "ES530016": "ca:Torrent de Pareis",          # Monument Natural del Torrent de Pareis
    "ES530006": "ca:Fonts Ufanes",               # Monument Natural de ses Fonts Ufanes
    "ES530018": "ca:Serra de Tramuntana",        # Paratge Natural de la Serra de Tramuntana
    "ES530013": "ca:Illots de Ponent d'Eivissa", # Reserva Natural dels illots de Ponent
    "ES530015": "ca:Es Vedrà",                   # Reserva Natural des Vedrà i es Vedranell
    "ES530012": "ca:Cap de Ferrutx",             # Reserva Natural de Cap Farrutx
    "ES530008": "ca:Parc natural de ses Salines",  # Reserves naturals de ses Salines (són dins el parc)
}

# Reserves marines: (clau, patró del nom a la IDEIB, nom oficial). L'ordre importa (el primer que coincideix).
# Noms com a la llista oficial del Govern («Les reserves marines a les Illes Balears», caib.es/sites/reservesmarines,
# comprovada el 2026-11-17: hi diu que n'hi ha dotze). La IDEIB en dona algun en castellà o abreujat.
RESERVES_MARINES = [
    ("dragonera", r"dragonera", "Reserva Marina de sa Dragonera"),
    ("ponent", r"ponent de mallorca", "Reserva Marina de les Illes del Ponent de Mallorca, el Toro, les Malgrats i el Sec"),
    ("palma", r"badia de palma", "Reserva Marina de la Badia de Palma"),
    ("migjorn", r"migjorn de mallorca", "Reserva Marina del Migjorn de Mallorca"),
    # La IDEIB: «del Levante de Mallorca-Cala Rajada» (la part autonòmica i la de Cala Rajada, estatal, juntes)
    ("llevant", r"(levante|llevant) de mallorca", "Reserva Marina del Llevant de Mallorca"),
    ("nord-menorca", r"nord de menorca", "Reserva Marina del Nord de Menorca"),
    ("aire", r"illa de l'aire", "Reserva Marina de l'Illa de l'Aire"),
    ("freus", r"freus d'eivissa", "Reserva Marina dels Freus d'Eivissa i Formentera"),
    ("tagomago", r"tagomago", "Reserva Marina de la costa nord-est d'Eivissa-Tagomago"),
    ("vedra", r"vedra", "Reserva Marina des Vedrà-Vedranell"),
    ("bledes", r"bledes", "Reserva Marina de ses Bledes"),
    ("sa-creu", r"punta de sa creu", "Reserva Marina de la Punta de sa Creu"),
]
ZONES = {
    "Reserva integral": "reserva integral",
    "Zona de protecció màxima": "zona de protecció màxima",
    "Zona d'alta protecció": "zones d'alta protecció",
    "Zona de protecció especial": "zones de protecció especial",
    "Zona d'us restringit": "zones d'usos restringits",
    "Zona especial de busseig": "zones especials de busseig",
    "Zona de veda de pesca recreativa": "zona de veda de pesca recreativa",
    "Zona de protecció pesquera": "zona de protecció pesquera",
}
MESOS = {"enero": "gener", "febrero": "febrer", "marzo": "març", "abril": "abril", "mayo": "maig", "junio": "juny",
         "julio": "juliol", "agosto": "agost", "septiembre": "setembre", "octubre": "octubre",
         "noviembre": "novembre", "diciembre": "desembre"}
NORMA = re.compile(r"^(Decret|Decreto|Llei|Ley|Ordre|Orden)\s+(\d+/\d{4})", re.I)
TRAD_NORMA = {"decreto": "Decret", "decret": "Decret", "ley": "Llei", "llei": "Llei", "orden": "Ordre", "ordre": "Ordre"}

ORDRE_ILLES = ["Mallorca", "Menorca", "Eivissa", "Formentera", "Cabrera"]
M2C = municipi_a_comarca()
M2I = municipi_a_illa()
municipis = []
for r in llegeix_json(DADES / "osm_municipis.json")["elements"]:
    g = poligon_relacio(r)
    municipis.append({"nom": normalitza_nom(nom_osm(r["tags"])), "geom": g, "prep": prep(g)})



def url_segura(url: str | None) -> str | None:
    """Enllaç d'una norma: només http(s); els del Govern (caib.es) passen a https (revisió de seguretat 2026-12-10)."""
    url = (url or "").strip()
    if not re.match(r"^https?://", url, re.I):
        return None
    return re.sub(r"^http://((?:[a-z0-9-]+\.)*caib\.es/)", r"https://\1", url, flags=re.I)

def illa_de(p: Point, mun: str | None) -> str | None:
    """Cabrera és del municipi de Palma, però és una illa a part (igual que a les etapes 13 i 15)."""
    if 39.10 <= p.y <= 39.25 and 2.85 <= p.x <= 3.05:
        return "Cabrera"
    return M2I[norm(mun)] if mun else None


def apostrofs(s: str) -> str:
    return s.replace("’", "'").replace("´", "'").strip()


def ha(g) -> float:
    return km2(g) * 100


def neteja(g, terra: bool):
    """Simplifica. A terra treu les parts minúscules (illots, retalls); a la mar tapa els forats petits (illots)."""
    g = g if g.is_valid else g.buffer(0)
    parts = list(g.geoms) if hasattr(g, "geoms") else [g]
    parts = [p for p in parts if isinstance(p, Polygon) and not p.is_empty]
    if not parts:
        return None
    if terra:
        gran = max(parts, key=lambda p: p.area)
        parts = [p for p in parts if p is gran or ha(p) >= PART_MINIMA_HA]
    else:
        parts = [Polygon(p.exterior, [f for f in p.interiors if ha(Polygon(f)) >= FORAT_MAXIM_HA]) for p in parts]
    s = MultiPolygon(parts).simplify(TOL, preserve_topology=True)
    s = set_precision(s, 1e-5)
    s = s if s.is_valid else s.buffer(0)
    if s.is_empty:
        return None
    return s if s.geom_type == "MultiPolygon" else MultiPolygon([s]) if s.geom_type == "Polygon" else \
        MultiPolygon([p for p in s.geoms if p.geom_type == "Polygon"])


def municipis_de(g, terra: bool) -> list[str]:
    """Municipis que toca: a terra, els que en contenen una part que compta; a la mar, els de la costa del costat."""
    if terra:
        trossos = []
        for m in municipis:
            if m["prep"].intersects(g):
                a = ha(m["geom"].intersection(g))
                if a >= 25 or a >= ha(g) * 0.02:
                    trossos.append((a, m["nom"]))
        return [n for _, n in sorted(trossos, reverse=True)]
    a_prop = [(dist_km(m["geom"], g), m["nom"]) for m in municipis]
    return [n for d, n in sorted(a_prop) if d <= 0.6]


def punt_etiqueta(g) -> Point:
    part = max(g.geoms, key=lambda p: p.area)
    return polylabel(part, tolerance=0.0003)


def norma_curta(text: str | None) -> str | None:
    """«Decret 7/2021, de 22 de febrer, pel qual…» → «Decret 7/2021»; «Decreto 45/2018» → «Decret 45/2018»."""
    t = apostrofs(text or "")
    m = NORMA.match(t)
    if m:
        return f"{TRAD_NORMA[m[1].lower()]} {m[2]}"
    m = re.match(r"^Acord del Consell de Govern de (\d+ de \w+ de \d{4})", t)
    if m:
        return f"Acord del Consell de Govern ({m[1]})"
    m = re.match(r"^Resolución de (\d+) de (\w+) de (\d{4})", t)
    if m and m[2] in MESOS:
        return f"Resolució de {m[1]} de {MESOS[m[2]]} de {m[3]}"
    return None


def norma_quadra(norma: str, p: dict) -> bool:
    """L'any de la norma («Decret 26/2019») és el de DATA_NORMA (mil·lisegons)? Si no hi ha data, es dona per bo."""
    if not p.get("DATA_NORMA"):
        return True
    any_data = datetime.fromtimestamp(p["DATA_NORMA"] / 1000, tz=timezone.utc).year
    return norma.endswith(f"/{any_data}")


def normes_de(ps: list[dict]) -> collections.Counter:
    """Normes (curtes) d'unes zones, només les que quadren amb la seva data."""
    return collections.Counter(n for p in ps for n in [norma_curta(p.get("NORMA"))] if n and norma_quadra(n, p))


errors, avisos = [], []
espais, poligons = [], []


def afegeix(id_: str, nom: str, figura: str, tipus: str, parts: dict, extra: dict) -> None:
    """parts: {"t": geometria terrestre, "m": geometria marina} (ja netes)."""
    parts = {k: v for k, v in parts.items() if v is not None}
    if not parts:
        avisos.append(f"{nom}: sense geometria")
        return
    principal = "t" if "t" in parts else "m"
    pe = punt_etiqueta(parts[principal])
    muns = municipis_de(parts[principal], terra=principal == "t")
    if not muns and principal == "t":
        muns = municipis_de(parts["t"], terra=False)
    illes = []
    for mun in muns:
        i = illa_de(pe, mun) if mun == muns[0] else M2I[norm(mun)]
        if i and i not in illes:
            illes.append(i)
    if 39.10 <= pe.y <= 39.25 and 2.85 <= pe.x <= 3.05:
        illes = ["Cabrera"]
    illes.sort(key=lambda i: ORDRE_ILLES.index(i) if i in ORDRE_ILLES else 9)
    tot = unary_union(list(parts.values()))
    oest, sud, est, nord = tot.bounds
    espais.append({k: v for k, v in {
        "id": id_, "nom": nom, "figura": figura, "tipus": tipus,
        "parts": "".join(sorted(parts)),  # «t», «m» o «mt»
        "etiqueta": principal,
        "lat": round(pe.y, 6), "lon": round(pe.x, 6),
        "municipis": muns, "municipi": muns[0] if muns else None,
        "comarca": M2C.get(norm(muns[0])) if muns else None,
        "illa": " i ".join(illes) if illes else None,
        "limits": [round(oest, 4), round(sud, 4), round(est, 4), round(nord, 4)],
        # Superfície de la part on va l'etiqueta: decideix des de quin zoom surt el nom
        "ha_etiqueta": round(ha(max(parts[principal].geoms, key=lambda q: q.area))),
        **extra,
    }.items() if v not in (None, [], "")})
    for k, g in parts.items():
        poligons.append({"type": "Feature", "geometry": mapping(g), "properties": {"id": id_, "part": k}})


# ======================================================================== Espais naturals protegits
titol("Espais naturals protegits (parcs, paratges, reserves i monuments naturals)")
per_codi = collections.defaultdict(list)
for f in llegeix_json(DADES / "ideib_enp.geojson")["features"]:
    per_codi[f["properties"]["SITE_CODE"]].append(f)
for codi, fs in per_codi.items():
    p0 = fs[0]["properties"]
    nom = apostrofs(p0["SITE_NAME"])
    if len({apostrofs(f["properties"]["SITE_NAME"]) for f in fs}) > 1:
        errors.append(f"{codi}: noms diferents per al mateix codi")
    parts, sup = {}, {}
    for k, terra in (("t", True), ("m", False)):
        trossos = [f for f in fs if (f["properties"]["AMBIT"] or "").startswith("Terr" if terra else "Mar")]
        if trossos:
            geoms = [shape(f["geometry"]) for f in trossos if f["geometry"]]
            geoms = [g if g.is_valid else g.buffer(0) for g in geoms]
            parts[k] = neteja(unary_union(geoms), terra)
            sup[k] = round(sum(f["properties"]["SUP_HA_IB"] or 0 for f in trossos))
    if any((f["properties"]["AMBIT"] or "")[:3] not in ("Ter", "Mar") for f in fs):
        errors.append(f"{nom}: àmbit desconegut")
    figura = (p0["Figura"] or "").strip()
    figura = figura[:1].upper() + figura[1:]
    afegeix(f"enp:{codi}", nom, figura, "enp", parts, {
        "ha_terra": sup.get("t"), "ha_mar": sup.get("m"),
        "norma": norma_curta(p0.get("DECLARACIO")),
        "url": url_segura(p0.get("URL_DECLA")),
        "codi": codi,
        "wikidata": WIKIDATA_ENP.get(codi),
        "wikipedia": WIKIPEDIA_ENP.get(codi),
    })
n_enp = len(espais)
c = collections.Counter(e["figura"] for e in espais)
print(f"  {n_enp} espais naturals: " + ", ".join(f"{k} {v}" for k, v in sorted(c.items())))
print(f"  amb part terrestre: {sum('t' in e['parts'] for e in espais)} · amb part marina: {sum('m' in e['parts'] for e in espais)}")

# ======================================================================== Reserves marines
titol("Reserves marines")
grups = collections.defaultdict(list)  # clau → [(propietats, geometria)]
per_nom = set()  # zones que són de la reserva pel nom (no per estar-hi a dins)
sense_nom = []
buides = []
for f in llegeix_json(DADES / "ideib_reserves_marines.geojson")["features"]:
    p = f["properties"]
    g = shape(f["geometry"]) if f["geometry"] else None
    g = g if g is None or g.is_valid else g.buffer(0)
    if g is None or g.is_empty or ha(g) < 0.01:
        buides.append(apostrofs(p["NOM"]))
        continue
    nom = norm(apostrofs(p["NOM"]))
    clau = next((k for k, patro, _ in RESERVES_MARINES if re.search(patro, nom)), None)
    if clau and nom.startswith("reserva"):
        grups[clau].append((p, g))
        per_nom.add(id(p))
    else:
        sense_nom.append((p, g))
# Les zones sense nom de reserva («Zona d'alta protecció de l'Illa del Toro»…) van a la reserva que les conté
unides = {k: unary_union([g for _, g in v]) for k, v in grups.items()}
for p, g in sense_nom:
    clau, frac = max(((k, u.intersection(g).area / g.area) for k, u in unides.items()), key=lambda x: x[1])
    if frac < 0.5:
        clau, d = min(((k, dist_km(u, g)) for k, u in unides.items()), key=lambda x: x[1])
        if d > 1.0:
            clau = f"x-{len(grups)}"
            avisos.append(f"zona sense reserva: «{apostrofs(p['NOM'])}» (a {d:.1f} km de la més propera): va a part")
    grups[clau].append((p, g))
    print(f"  · «{apostrofs(p['NOM'])}» → {dict((k, n) for k, _, n in RESERVES_MARINES).get(clau, clau)}")
if buides:
    print(f"  · sense geometria (no hi van): {', '.join(sorted(set(buides)))}")
for k, _, nom in RESERVES_MARINES:
    if k not in grups:
        errors.append(f"no hi ha la «{nom}»")
for clau, trossos in grups.items():
    nom = dict((k, n) for k, _, n in RESERVES_MARINES).get(clau) or apostrofs(trossos[0][0]["NOM"])
    g = neteja(unary_union([g for _, g in trossos]), terra=False)
    # Norma i enllaç: només de les zones que duen el nom de la reserva (la de l'entorn dels Calafats no és la de
    # sa Dragonera) i amb l'any de la norma igual al de la data (el Nord de Menorca hi diu «Decret 26/2025», que és
    # del Ponent de Mallorca, amb data del 2019). Primer les zones «Reserva marina»; si no, les altres.
    propies = [p for p, _ in trossos if id(p) in per_nom]
    reserva = [p for p in propies if p["PROTECCIO"] == "Reserva marina"]
    normes = normes_de(reserva) or normes_de(propies)
    norma = normes.most_common(1)[0][0] if normes else None
    if norma:
        font_url = [p for p in propies if norma_curta(p.get("NORMA")) == norma]
    else:
        font_url = reserva or propies
    urls = collections.Counter((p.get("URL") or "").strip() for p in font_url if (p.get("URL") or "").strip())
    zones = sorted({ZONES[p["PROTECCIO"]] for p, _ in trossos if p["PROTECCIO"] in ZONES},
                   key=list(ZONES.values()).index)
    desconegudes = {p["PROTECCIO"] for p, _ in trossos if p["PROTECCIO"] not in ZONES and p["PROTECCIO"] != "Reserva marina"}
    if desconegudes:
        avisos.append(f"{nom}: tipus de zona desconeguts {desconegudes}")
    competencia = {(p.get("COMPETENT") or "").lower() for p, _ in trossos} - {""}
    gestio = " i ".join(x for x in ("estatal", "autonòmica") if x in competencia) or None
    afegeix(f"rm:{clau}", nom, "Reserva marina", "reserva_marina", {"m": g}, {
        "ha_mar": round(ha(g)), "norma": norma, "url": url_segura(urls.most_common(1)[0][0]) if urls else None,
        "zones": zones, "gestio": gestio,
    })
print(f"  {len(espais) - n_enp} reserves marines (de {sum(len(v) for v in grups.values())} zones de la IDEIB)")

# ======================================================================== Comprovacions i desar
ids = [e["id"] for e in espais]
if len(ids) != len(set(ids)):
    errors.append("ids repetits")
for e in espais:
    if not e.get("illa"):
        errors.append(f"{e['nom']}: sense illa")
for nom in ("Parc Nacional Maritimoterrestre de l'Arxipèlag de Cabrera", "Paratge Natural de la Serra de Tramuntana",
            "Parc Natural de s'Albufera de Mallorca", "Parc Natural de s'Albufera des Grau",
            "Reserva Marina del Migjorn de Mallorca"):
    if not any(e["nom"] == nom for e in espais):
        errors.append(f"no hi ha «{nom}»")
print()
for e in sorted(espais, key=lambda e: (e["tipus"], e["illa"], e["nom"])):
    sup = " + ".join(f"{e[k]:,} ha {t}".replace(",", ".") for k, t in (("ha_terra", "terra"), ("ha_mar", "mar")) if e.get(k))
    muns = ", ".join(e.get("municipis", [])[:3]) + ("…" if len(e.get("municipis", [])) > 3 else "")
    print(f"  {e['parts']:2s} {e['figura']:24s} {e['nom'][:58]:58s} {sup:28s} {e['illa']:20s} {muns}")
cami = desa_json(DADES / "espais.geojson", {"type": "FeatureCollection", "features": poligons}, compacte=True)
desa_json(DADES / "espais.json", espais)
print(f"\nDesat: dades/espais.json ({len(espais)} espais protegits: {n_enp} naturals, {len(espais) - n_enp} reserves marines) · "
      f"dades/espais.geojson ({len(poligons)} polígons, {cami.stat().st_size / 1024:,.0f} KB)")
for a in avisos:
    print("  ATENCIÓ:", a)
for e in errors:
    print("  ✗", e)
if not errors:
    print("  ✓ Espais protegits correctes")
sys.exit(1 if errors else 0)

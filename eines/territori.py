"""Taules territorials (municipi → illa / comarca) i utilitats geomètriques i de noms.

Compartit per les etapes 3 (neteja), 4 (geometries) i 5 (Viquipèdia) i pels scripts de revisió.
"""

from __future__ import annotations

import math
import re
import unicodedata

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union

# ======================================================================== Taules

# Comarques de Mallorca (PLA.md §6.3). Noms tal com surten a `name:ca` d'OSM.
COMARQUES_MALLORCA: dict[str, list[str]] = {
    "Palma": ["Palma"],
    "Serra de Tramuntana": ["Andratx", "Banyalbufar", "Bunyola", "Calvià", "Deià", "Escorca", "Esporles",
                            "Estellencs", "Fornalutx", "Pollença", "Puigpunyent", "Sóller", "Valldemossa"],
    "Es Raiguer": ["Alaró", "Alcúdia", "Binissalem", "Búger", "Campanet", "Consell", "Inca", "Lloseta",
                "Mancor de la Vall", "Marratxí", "sa Pobla", "Santa Maria del Camí", "Selva"],
    "Pla de Mallorca": ["Algaida", "Ariany", "Costitx", "Lloret de Vistalegre", "Llubí", "Maria de la Salut",
                        "Montuïri", "Muro", "Petra", "Porreres", "Sant Joan", "Santa Eugènia",
                        "Santa Margalida", "Sencelles", "Sineu", "Vilafranca de Bonany"],
    "Migjorn": ["Campos", "Felanitx", "Llucmajor", "ses Salines", "Santanyí"],
    "Llevant": ["Artà", "Capdepera", "Manacor", "Sant Llorenç des Cardassar", "Son Servera"],
}

MUNICIPIS_ALTRES_ILLES: dict[str, list[str]] = {
    "Menorca": ["Alaior", "Ciutadella", "es Castell", "Ferreries", "Maó", "es Mercadal", "es Migjorn Gran",
                "Sant Lluís"],
    "Eivissa": ["Eivissa", "Sant Antoni de Portmany", "Sant Joan de Labritja", "Sant Josep de sa Talaia",
                "Santa Eulària des Riu"],
    "Formentera": ["Formentera"],
}

# Illes grans: nom → wikidata de l'illa (no del municipi ni del consell).
ILLES_GRANS = {
    "Mallorca": "Q8828",
    "Menorca": "Q52636",
    "Eivissa": "Q52631",
    "Formentera": "Q31916364",
    "Cabrera": "Q52650",
}

# Wikidata que NO són illes encara que a OSM duguin place=island.
WIKIDATA_NO_ILLA = {"Q8349974"}  # Consell de Formentera


def _norm_clau(s: str) -> str:
    return norm(s)


def municipi_a_comarca() -> dict[str, str]:
    """Clau normalitzada del municipi → nom de la comarca."""
    r = {}
    for comarca, ms in COMARQUES_MALLORCA.items():
        for m in ms:
            r[_norm_clau(m)] = comarca
    for illa, ms in MUNICIPIS_ALTRES_ILLES.items():
        for m in ms:
            r[_norm_clau(m)] = illa  # a les altres illes, la comarca és l'illa
    return r


def municipi_a_illa() -> dict[str, str]:
    r = {}
    for ms in COMARQUES_MALLORCA.values():
        for m in ms:
            r[_norm_clau(m)] = "Mallorca"
    for illa, ms in MUNICIPIS_ALTRES_ILLES.items():
        for m in ms:
            r[_norm_clau(m)] = illa
    return r


# ======================================================================== Noms


def norm(s: str) -> str:
    """Clau de comparació: minúscules, sense accents ni apòstrofs tipogràfics."""
    s = unicodedata.normalize("NFD", s.lower().strip())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s.replace("’", "'").replace("·", ".")


_ARTICLE = re.compile(r"^(Es|Sa|Ses|Na|En|El|La|Els|Les)(?= )")
_ARTICLE_MIG = re.compile(r"(?<= )(Es|Sa|Ses|Na)(?= )")  # «Sant Vicent de Sa Cala» → «de sa Cala»
_APOSTROF = re.compile(r"^([SNLsnl])'(\w)")  # també «s'illot gros» → «s'Illot…»

# Paraules genèriques que, a l'inici del nom, van en majúscula («illot de s'Estopa» → «Illot de s'Estopa»).
_GENERIC_INICIAL = re.compile(r"^(illa|illot|illeta|illots|escull|esculls|pedra|llosa|cala|punta|faralló|"
                              r"puig|penya|penyal|serra|serral|morro|mola|moleta|talaia|cuculla|coll|turó|pujol|puget|"
                              r"muntanya|torrent|torrentó|torrentera|riu|riera|barranc|xaragall|"
                              r"embassament|far|balisa|baliça|"
                              r"cala|caló|caleta|racó|platja|arenal|badia|cap|macar|codolar|"
                              # patrimoni (etapa 17): «torre de Can Pere» → «Torre de Can Pere»
                              r"torre|torrassa|talaiot|talaiots|naveta|navetes|necròpolis|necròpoli|poblat|"
                              r"castell|fortalesa|fort|cova|coves|hipogeu|hipogeus|dolmen|basílica|jaciment|restes|"
                              r"conjunt|assentament|habitació|habitacions|murada|murades|bastió|bateria|recinte|sepulcre|església|"
                              # santuaris i coves (etapa 18): «ermita de Sant Onofre» → «Ermita de Sant Onofre»
                              r"santuari|ermita|monestir|convent|oratori|cartoixa|capella|"
                              r"coveta|covetes|avenc|avencs|balma|balmes|escletxa|crull|forat|"
                              # possessions (etapa 19): «ca s'Amitger» → «Ca s'Amitger»
                              r"ca|can|cas|cal|son|"
                              # miradors, colls i transport (etapa 20): «mirador de na Burguesa» → «Mirador…»
                              r"mirador|pas|collada|collet|portell|portella|estació|port|aeroport|aeròdrom|embarcador)\b")

# Errors puntuals d'OSM (nom ja normalitzat → nom correcte). Revisats a l'etapa 11 (2026-11-11).
CORRECCIONS = {
    "Isla des Porros": "Illot des Porros",  # name:ca barreja castellà i català (nom triat per l'usuari)
    "Escuil Petitt": "Escull Petit",
    "Camp den Serralta": "Camp d'en Serralta",
    "Farralló d'Albarca": "Faralló d'Albarca",
    "Malvi Gros": "Malví Gros",  # com «Malví Pla», el del costat
    "s'Illot gros": "s'Illot Gros",
    "s'Illot petit": "s'Illot Petit",
    "es Calafat gros": "es Calafat Gros",
    "es Calafat petit": "es Calafat Petit",
    "Escull de cala en Regau": "Escull de Cala en Regau",
    # Noms en castellà a OSM → català (Viquipèdia, «Illots de les Pitiüses», que cita la GEC). Decisió de l'usuari.
    "Isla Cana": "Illa des Canar",
    "Isla Eulalia": "Illa de Santa Eulària",
    "Isla Redona": "Illa Redona",
    "Islot Punta Negra": "Illot de Punta Negra",
    # Platges amb el nom en castellà (decisió de l'usuari, etapa 15: es tradueixen, menys «Platja del Mago»).
    # La regla de «Racò»/«Calò» ja s'ha aplicat abans de buscar aquí.
    "Playa Caló Roig": "Caló Roig",
    "Playa Racó des Mart": "Racó des Mart",
    "Playa de Son Xoriguer": "Platja de Son Xoriguer",
    "Playa Arenal d'en Castell": "Platja de l'Arenal d'en Castell",
    "Portinatx Playa Porto": "Platja des Port de Portinatx",
    "Portinatx S'Arenal Gros": "s'Arenal Gros",  # el nom del poble anava davant del de la platja
    "Portinatx S'Arenal Petit": "s'Arenal Petit",
    "la Calita": "sa Caleta",
    "S' Illiot des Rencli": "s'Illot des Renclí",
    "Racó de San Josep": "Racó de Sant Josep",
    "Cala de Sant Vicent o Cala San Vicente": "Cala de Sant Vicent",  # dos noms en un
    "Cala de Aubarca": "Cala d'Aubarca",
    "Punta de San Llorenç": "Punta de Sant Llorenç",
    "s'Arenal de San Antonio": "s'Arenal de Sant Antoni",
    # «Isla Negra del Este» es manté: no se n'ha trobat el nom català (decisió de l'usuari).
    # Santuaris i coves (etapa 18)
    "Ermita de Santa Llucia": "Ermita de Santa Llúcia",  # accent (Manacor)
    # «Coves del Drach» es manté així, com a OSM (decisió de l'usuari, 2026-11-18), encara que la Viquipèdia digui «Drac»
}

# Illes i illots amb nom que no s'han de mostrar (decisió de l'usuari): nom estrany, segurament un error d'OSM.
ILLES_EXCLOSES = {"Gran Irland"}


def normalitza_nom(nom: str) -> str:
    """Toponímia balear: article en minúscula (sa Pobla, es Castell, s'Arenal, na Xamena, de sa Cala),
    `Ca'n` → `Can` (Can Picafort), majúscula després de l'apòstrof (s'Illot) i correccions puntuals."""
    n = " ".join(nom.replace("’", "'").split())  # apòstrof recte a tot arreu («Cala d’Or» → «Cala d'Or»)
    n = re.sub(r"\bCa'n ", "Can ", n)
    n = _ARTICLE.sub(lambda m: m.group(1).lower(), n)
    n = _ARTICLE_MIG.sub(lambda m: m.group(1).lower(), n)
    n = _APOSTROF.sub(lambda m: m.group(1).lower() + "'" + m.group(2).upper(), n)
    n = re.sub(r"^Ila ", "Illa ", n)    # errors de picar d'OSM
    n = re.sub(r"^Ilot ", "Illot ", n)
    n = re.sub(r"\bd'es ", "des ", n)   # grafia antiga: «Illa d'es Fonoll Marí» → «Illa des Fonoll Marí»
    n = _GENERIC_INICIAL.sub(lambda m: m.group(1).capitalize(), n)
    n = re.sub(r"(?<= )son (?=[A-ZÀ-Ú])", "Son ", n)  # «Serra de son Torrella» → «Serra de Son Torrella»
    n = re.sub(r"(?<= )den (?=[A-ZÀ-Ú])", "d'en ", n)  # «Far den Caragol» → «Far d'en Caragol»
    n = re.sub(r"^Faro (?=de |del |des |d')", "Far ", n)  # castellà: «Faro de la Riba» → «Far de la Riba»
    n = re.sub(r"\b([Rr])ac[oò](?= )", r"\1acó", n)  # «Racò Fondo», «Raco de…» → «Racó…» (accent)
    n = re.sub(r"\b([Cc])alò\b", r"\1aló", n)  # «Calò de sa Cabra» → «Caló de sa Cabra»
    return CORRECCIONS.get(n, n)


def nom_osm(tags: dict) -> str:
    return tags.get("name:ca") or tags.get("name") or ""


# ======================================================================== Geometria

LAT0 = math.radians(39.5)
KM_PER_GRAU_LAT = 110.574
KM_PER_GRAU_LON = 111.32 * math.cos(LAT0)


def km2(geom) -> float:
    """Àrea aproximada en km² (equirectangular a lat 39,5°; error < 1 % a les Balears)."""
    return geom.area * KM_PER_GRAU_LON * KM_PER_GRAU_LAT


def dist_km(a, b) -> float:
    """Distància aproximada en km entre dues geometries shapely (lon/lat)."""
    # Escalam per tenir km en ambdós eixos abans de mesurar.
    from shapely.affinity import scale

    sa = scale(a, KM_PER_GRAU_LON, KM_PER_GRAU_LAT, origin=(0, 0))
    sb = scale(b, KM_PER_GRAU_LON, KM_PER_GRAU_LAT, origin=(0, 0))
    return sa.distance(sb)


def _linia(geometria: list[dict]) -> LineString | None:
    coords = [(p["lon"], p["lat"]) for p in geometria if p]
    return LineString(coords) if len(coords) >= 2 else None


def poligon_relacio(rel: dict):
    """(Multi)polígon d'una relació OSM baixada amb `out geom`. Els membres `inner` fan forats."""
    outer, inner = [], []
    for m in rel.get("members", []):
        if m.get("type") != "way" or not m.get("geometry"):
            continue
        l = _linia(m["geometry"])
        if l is not None:
            (inner if m.get("role") == "inner" else outer).append(l)
    g = unary_union(list(polygonize(unary_union(outer))))
    if inner:
        g = g.difference(unary_union(list(polygonize(unary_union(inner)))))
    return g if g.is_valid else g.buffer(0)


def poligon_via(via: dict) -> Polygon | None:
    """Polígon d'una via tancada; None si és oberta."""
    coords = [(p["lon"], p["lat"]) for p in (via.get("geometry") or [])]
    if len(coords) >= 4 and coords[0] == coords[-1]:
        p = Polygon(coords)
        return p if p.is_valid else p.buffer(0)
    return None


def geometria_element(e: dict):
    """Geometria shapely de qualsevol element OSM (node → Point)."""
    if e["type"] == "node":
        return Point(e["lon"], e["lat"])
    if e["type"] == "relation":
        return poligon_relacio(e)
    return poligon_via(e)


def punt_element(e: dict) -> Point:
    """Punt representatiu: node, `center` d'Overpass o punt interior del polígon."""
    if "lat" in e:
        return Point(e["lon"], e["lat"])
    if "center" in e:
        return Point(e["center"]["lon"], e["center"]["lat"])
    g = geometria_element(e)
    return g.representative_point()

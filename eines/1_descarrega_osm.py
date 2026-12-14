"""Etapa 2 — Descàrrega de dades d'OpenStreetMap (Overpass).

Desa les respostes en brut a `dades/osm_*.json` i un resum a `dades/osm_metadades.json`.

Ús:
    python eines/1_descarrega_osm.py            # només baixa el que encara no hi és
    python eines/1_descarrega_osm.py --força    # torna a baixar-ho tot

Vegeu PLA.md §6 per a l'explicació de cada consulta.
"""

from __future__ import annotations

import collections
import sys
from datetime import datetime, timezone

from comu import BBOX_OVERPASS, DADES, desa_json, llegeix_json, overpass, titol

# nom del fitxer -> (descripció, consulta Overpass, valor esperat aproximat)
CONSULTES: dict[str, tuple[str, str, int]] = {
    "osm_nuclis.json": (
        "Nuclis de població (city/town/village/hamlet)",
        # nwr: per si algun nucli està dibuixat com a àrea; `center` dona un punt a tots.
        f'nwr["place"~"^(city|town|village|hamlet)$"]({BBOX_OVERPASS});\nout tags center;',
        384,
    ),
    "osm_municipis.json": (
        "Termes municipals (admin_level=8), amb geometria",
        # Per àrea de la comunitat: dona exactament els 67 municipis de les Balears.
        'area["ISO3166-2"="ES-IB"]->.ib;\n'
        'relation(area.ib)["boundary"="administrative"]["admin_level"="8"];\n'
        "out geom;",
        67,
    ),
    "osm_illes.json": (
        "Illes i illots (place=island|islet), per bbox, amb geometria",
        # Per bbox, NO per àrea: l'àrea administrativa deixa fora els illots de mar endins.
        f'nwr["place"~"^(island|islet)$"]({BBOX_OVERPASS});\nout geom;',
        399,
    ),
    "osm_illots_extra.json": (
        "Illots sense etiqueta place (costa o roca amb nom), amb geometria",
        "(\n"
        f'  way["natural"="coastline"]["name"][!"place"]({BBOX_OVERPASS});\n'
        f'  way["natural"="bare_rock"]["name"~"^(Illa|Illot|Escull|Es |Ses |Sa |Na |S.)",i]({BBOX_OVERPASS});\n'
        ");\nout geom;",
        18,
    ),
    "osm_barris.json": (
        "Barris i suburbis (suburb/quarter/neighbourhood); es filtren a l'etapa 3",
        f'nwr["place"~"^(suburb|quarter|neighbourhood)$"]({BBOX_OVERPASS});\nout tags center;',
        511,
    ),
    "osm_cims.json": (
        "Cims i turons (natural=peak|hill); es filtren a l'etapa 13",
        f'nwr["natural"~"^(peak|hill)$"]({BBOX_OVERPASS});\nout tags center;',
        1449,
    ),
    "osm_torrents.json": (
        "Cursos d'aigua amb nom (waterway=river|stream), amb geometria; es filtren a l'etapa 13",
        f'way["waterway"~"^(river|stream)$"]["name"]({BBOX_OVERPASS});\nout geom;',
        1955,
    ),
    "osm_embassaments.json": (
        "Embassaments i basses amb nom (water=reservoir, landuse=reservoir), amb geometria; es filtren a l'etapa 14",
        f'(nwr["water"="reservoir"]["name"]({BBOX_OVERPASS});nwr["landuse"="reservoir"]["name"]({BBOX_OVERPASS}););\nout geom;',
        17,
    ),
    "osm_fars.json": (
        "Fars (man_made=lighthouse); es filtren a l'etapa 14",
        f'nwr["man_made"="lighthouse"]({BBOX_OVERPASS});\nout tags center;',
        60,
    ),
    "osm_platges.json": (
        "Platges amb nom (natural=beach), amb geometria; es filtren a l'etapa 15",
        f'nwr["natural"="beach"]["name"]({BBOX_OVERPASS});\nout geom;',
        456,
    ),
    "osm_cales.json": (
        "Cales, racons i badies (natural=bay); es filtren a l'etapa 15",
        f'nwr["natural"="bay"]["name"]({BBOX_OVERPASS});\nout tags center;',
        503,
    ),
    "osm_caps.json": (
        "Caps i puntes (natural=cape); es filtren a l'etapa 15",
        f'nwr["natural"="cape"]["name"]({BBOX_OVERPASS});\nout tags center;',
        484,
    ),
    "osm_patrimoni.json": (
        "Jaciments, castells i torres amb enllaç a Wikidata; completen la llista de Wikidata a l'etapa 17",
        f'nwr["historic"~"^(archaeological_site|castle|tower|martello_tower|fort)$"]["wikidata"]({BBOX_OVERPASS});'
        "\nout tags center;",
        196,
    ),
    "osm_santuaris.json": (
        "Santuaris, ermites, monestirs, convents i oratoris; es filtren a l'etapa 18",
        f'(nwr["amenity"="place_of_worship"]["name"~"^(Santuari|Ermita|Monestir|Convent|Cartoixa|Oratori|Eremitori|'
        f'Santuario|Ermitorio|Monasterio|Convento)",i]({BBOX_OVERPASS});'
        f'nwr["amenity"="monastery"]({BBOX_OVERPASS});nwr["historic"="monastery"]({BBOX_OVERPASS});'
        f'nwr["building"="monastery"]["name"]({BBOX_OVERPASS}););'
        "\nout tags center;",
        50,
    ),
    "osm_coves.json": (
        "Coves, avencs i balmes amb nom (natural=cave_entrance); es filtren a l'etapa 18",
        f'nwr["natural"="cave_entrance"]["name"]({BBOX_OVERPASS});\nout tags center;',
        972,
    ),
    "osm_rutes.json": (
        "Rutes de senderisme GR 221, GR 222 i GR 223 (relacions, amb les etapes i la geometria); etapa 19",
        f'relation["route"~"^(hiking|foot)$"]["ref"~"^GR ?22[123]$"]({BBOX_OVERPASS});\nout geom;',
        18,
    ),
    # Etapa 20: miradors, colls i transport
    "osm_miradors.json": (
        "Miradors amb nom (tourism=viewpoint); etapa 20",
        f'nwr["tourism"="viewpoint"]["name"]({BBOX_OVERPASS});\nout tags center;',
        238,
    ),
    "osm_colls.json": (
        "Colls amb nom (natural=saddle, mountain_pass=yes); etapa 20",
        f'(nwr["natural"="saddle"]["name"]({BBOX_OVERPASS});nwr["mountain_pass"="yes"]["name"]({BBOX_OVERPASS}););'
        "\nout tags center;",
        612,
    ),
    "osm_estacions.json": (
        "Estacions de tren i metro i parades del tramvia; etapa 20",
        f'(nwr["railway"~"^(station|halt|tram_stop)$"]({BBOX_OVERPASS});'
        f'nwr["public_transport"="station"]["train"="yes"]({BBOX_OVERPASS}););\nout tags center;',
        55,
    ),
    "osm_linies_tren.json": (
        "Línies de tren, metro i tramvia (relacions, amb la geometria); etapa 20",
        f'relation["route"~"^(train|tram|subway|light_rail)$"]({BBOX_OVERPASS});\nout geom;',
        12,
    ),
    "osm_ferris.json": (
        "Línies de vaixell (vies route=ferry amb nom, amb la geometria); etapa 20",
        f'way["route"="ferry"]["name"]({BBOX_OVERPASS});\nout geom;',
        35,
    ),
    "osm_marines.json": (
        "Ports esportius amb nom (leisure=marina); etapa 20",
        f'nwr["leisure"="marina"]["name"]({BBOX_OVERPASS});\nout tags center;',
        62,
    ),
    "osm_aeroports.json": (
        "Aeroports i aeròdroms (aeroway=aerodrome); etapa 20",
        f'nwr["aeroway"~"^(aerodrome|airport)$"]({BBOX_OVERPASS});\nout tags center;',
        11,
    ),
}


def resum(elements: list[dict]) -> dict:
    tipus = collections.Counter(e["type"] for e in elements)
    place = collections.Counter(e.get("tags", {}).get("place", "-") for e in elements)
    amb = lambda k: sum(k in e.get("tags", {}) for e in elements)  # noqa: E731
    return {
        "total": len(elements),
        "per_tipus_osm": dict(tipus),
        "per_place": dict(place),
        "amb_nom": amb("name"),
        "amb_name_ca": amb("name:ca"),
        "amb_wikidata": amb("wikidata"),
        "amb_wikipedia": amb("wikipedia"),
    }


def main() -> int:
    forca = "--força" in sys.argv or "--forca" in sys.argv
    meta_cami = DADES / "osm_metadades.json"
    meta = llegeix_json(meta_cami) if meta_cami.exists() and not forca else {}
    avisos = []

    for fitxer, (descripcio, consulta, esperat) in CONSULTES.items():
        titol(descripcio)
        cami = DADES / fitxer
        if cami.exists() and not forca:
            print(f"  ja existeix {fitxer}; no el torn a baixar (usa --força per refer-ho)")
            elements = llegeix_json(cami)["elements"]
        else:
            print("  consultant Overpass…")
            resposta = overpass(consulta)
            elements = resposta["elements"]
            desa_json(cami, resposta, compacte=True)
            meta[fitxer] = {
                "descripcio": descripcio,
                "descarregat": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "osm_base": resposta.get("osm3s", {}).get("timestamp_osm_base"),
                "consulta": consulta,
            }
        r = resum(elements)
        meta.setdefault(fitxer, {})["resum"] = r
        mida_kb = cami.stat().st_size / 1024
        print(f"  {r['total']} elements (esperat ≈ {esperat}) · {mida_kb:,.0f} KB")
        print(f"  tipus OSM: {r['per_tipus_osm']}")
        print(f"  place: {r['per_place']}")
        print(f"  amb nom: {r['amb_nom']} · name:ca: {r['amb_name_ca']} · wikidata: {r['amb_wikidata']} · wikipedia: {r['amb_wikipedia']}")
        # Avís si s'allunya més d'un 10 % del valor esperat.
        if abs(r["total"] - esperat) > max(2, esperat * 0.10):
            avisos.append(f"{fitxer}: {r['total']} elements, esperats ≈ {esperat}")

    desa_json(meta_cami, meta)
    titol("Resultat")
    if avisos:
        print("ATENCIÓ, xifres diferents de les esperades:")
        for a in avisos:
            print("  -", a)
    else:
        print("Totes les xifres quadren amb les esperades.")
    print(f"Metadades a {meta_cami.relative_to(DADES.parent)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

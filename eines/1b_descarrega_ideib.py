"""Etapa 16 — Descàrrega dels espais protegits oficials (IDEIB, Govern de les Illes Balears).

Desa les respostes en GeoJSON (coordenades en graus, WGS84) a:
    dades/ideib_enp.geojson               Límits dels espais naturals protegits (parcs, paratges, reserves naturals,
                                          monuments naturals), amb la part terrestre i la marina separades
    dades/ideib_reserves_marines.geojson  Límits de les reserves marines i de les seves zones

Ús:
    python eines/1b_descarrega_ideib.py            # només baixa el que encara no hi és
    python eines/1b_descarrega_ideib.py --força    # torna a baixar-ho tot

Fonts (serveis ArcGIS REST públics de la IDEIB):
  - GOIB_NATURA_ENP_IB, capa 35 «Límits Espais Naturals Protegits Illes Balears»
    © Direcció General de Medi Natural i Gestió Forestal (Govern de les Illes Balears)
  - GOIB_ReservesMarines, capa 1 «Límits Reserves Marines Illes Balears»
    © Direcció General de Pesca i Medi Marí (Govern de les Illes Balears)
Vegeu PLA.md §6.8.
"""

from __future__ import annotations

import sys
from datetime import datetime, timezone

from comu import DADES, desa_json, get_json, llegeix_json, titol

SERVEIS = "https://ideib.caib.es/geoserveis/rest/services/public"

# nom del fitxer -> (descripció, camí de la capa, nombre esperat d'elements)
CAPES = {
    "ideib_enp.geojson": ("Espais naturals protegits (IDEIB)", "GOIB_NATURA_ENP_IB/MapServer/35", 26),
    "ideib_reserves_marines.geojson": ("Reserves marines (IDEIB)", "GOIB_ReservesMarines/MapServer/1", 80),
}

PARAMS = {
    "where": "1=1",
    "outFields": "*",
    "returnGeometry": "true",
    "outSR": "4326",
    "f": "geojson",
    "geometryPrecision": "6",
    # El servidor simplifica a ≈ 5 m: la meitat de mida i de temps. Després se simplifica més (2d_espais_protegits).
    "maxAllowableOffset": "0.00005",
}


def main() -> int:
    forca = "--força" in sys.argv or "--forca" in sys.argv
    avisos = []
    for fitxer, (descripcio, cami_capa, esperat) in CAPES.items():
        titol(descripcio)
        cami = DADES / fitxer
        if cami.exists() and not forca:
            print(f"  ja existeix {fitxer}; no el torn a baixar (usa --força per refer-ho)")
            dades = llegeix_json(cami)
        else:
            print("  consultant la IDEIB (pot tardar un minut)…")
            dades = get_json(f"{SERVEIS}/{cami_capa}/query", PARAMS, intents=4, espera=15, timeout=300)
            if "features" not in dades:
                print(f"  ✗ resposta inesperada: {str(dades)[:200]}")
                return 1
            dades["_descarregat"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            dades["_font"] = f"{SERVEIS}/{cami_capa}"
            desa_json(cami, dades, compacte=True)
        n = len(dades["features"])
        print(f"  {n} elements (esperat ≈ {esperat}) · {cami.stat().st_size / 1024:,.0f} KB"
              f" · baixat el {dades.get('_descarregat', '?')[:10]}")
        if dades.get("exceededTransferLimit"):
            avisos.append(f"{fitxer}: el servidor no ho ha retornat tot (exceededTransferLimit)")
        if abs(n - esperat) > max(2, esperat * 0.10):
            avisos.append(f"{fitxer}: {n} elements, esperats ≈ {esperat}")
    titol("Resultat")
    if avisos:
        print("ATENCIÓ, xifres diferents de les esperades:")
        for a in avisos:
            print("  -", a)
    else:
        print("Totes les xifres quadren amb les esperades.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

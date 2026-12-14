"""Refà tot el mapa d'un cop: dades → neteja → geometries → Viquipèdia → Mallorca_interactiu.html.

Ús:
    python eines/construeix_tot.py                 # amb les dades ja descarregades (ràpid, ~30 s)
    python eines/construeix_tot.py --actualitza    # torna a baixar OpenStreetMap i la IDEIB i a consultar la Viquipèdia
                                                   # (lent: ~15 min, per la cortesia amb els servidors)
    python eines/construeix_tot.py --actualitza-osm          # només torna a baixar OpenStreetMap (i la IDEIB)
    python eines/construeix_tot.py --actualitza-viquipedia   # només torna a consultar la Viquipèdia
    python eines/construeix_tot.py --proves        # al final, executa les proves automàtiques del mapa

S'atura al primer pas que falli. Els passos són els de les etapes 2 a 5, 13 a 21 i 10 (vegeu ETAPES.md).
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
EINES = Path(__file__).resolve().parent
ARREL = EINES.parent
DADES = ARREL / "dades"


def executa(nom: str, args: list[str], descripcio: str) -> float:
    print(f"\n▶ {descripcio}  ({nom} {' '.join(args)})".rstrip())
    t0 = time.time()
    entorn = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run([sys.executable, str(EINES / nom), *args], cwd=ARREL, env=entorn,
                       capture_output=True, text=True, encoding="utf-8")
    sortida = r.stdout.rstrip().splitlines()
    # Del que diu cada pas, en mostram només les línies importants (resultats, avisos i errors).
    for linia in sortida:
        if any(m in linia for m in ("✓", "✗", "ATENCIÓ", "Desat", "MB", "elements (esperat", "nuclis:", "barris",
                                    "illes i illots amb nom", "cims:", "torrents (de", "embassaments:", "fars ·", "llocs: Platja", "badies:",
                                    "caps i puntes:", "jaciment:", "castell:", "torre:", "santuari:", "possessio:", " coves · ", " km · ", " miradors · ", " colls · ", "Desat: dades/linies", "nuclis amb població", "· escut ")):
            print("  " + linia.strip())
    durada = time.time() - t0
    if r.returncode:
        print("\n".join(sortida[-15:]))
        print(r.stderr[-3000:])
        print(f"\n✗ El pas «{descripcio}» ha fallat (codi {r.returncode}). S'atura la construcció.")
        sys.exit(r.returncode)
    print(f"  · {durada:.0f} s")
    return durada


def main() -> int:
    ap = argparse.ArgumentParser(description="Refà tot el mapa d'un cop.")
    ap.add_argument("--actualitza", action="store_true", help="torna a baixar OSM i a consultar la Viquipèdia")
    ap.add_argument("--actualitza-osm", action="store_true")
    ap.add_argument("--actualitza-viquipedia", action="store_true")
    ap.add_argument("--proves", action="store_true", help="executa les proves automàtiques al final")
    a = ap.parse_args()
    osm = a.actualitza or a.actualitza_osm
    viquipedia = a.actualitza or a.actualitza_viquipedia

    t0 = time.time()
    if viquipedia:
        cau = DADES / "cache_viquipedia.json"
        if cau.exists():
            cau.unlink()
            print("· Esborrada la memòria cau de la Viquipèdia: es tornarà a consultar tot")

    executa("1_descarrega_osm.py", ["--força"] if osm else [], "Etapa 2 · Dades d'OpenStreetMap")
    executa("1b_descarrega_ideib.py", ["--força"] if osm else [], "Etapa 16 · Espais protegits de la IDEIB")
    executa("1c_descarrega_patrimoni.py", ["--força"] if osm else [], "Etapa 17 · Patrimoni de Wikidata")
    if osm:
        executa("revisa_osm.py", [], "Revisió de qualitat de les dades noves")
    executa("2_neteja.py", [], "Etapa 3 · Neteja")
    executa("2b_relleu_aigua.py", [], "Etapes 13-14 · Muntanyes, torrents, embassaments i fars")
    executa("2c_costa.py", [], "Etapa 15 · Platges i cales, badies, caps i puntes")
    executa("2d_espais_protegits.py", [], "Etapa 16 · Espais naturals i reserves marines")
    executa("2e_patrimoni.py", [], "Etapes 17-19 · Talaiots, castells, torres, santuaris i possessions")
    executa("2f_coves.py", [], "Etapa 18 · Coves i avencs")
    executa("2g_rutes.py", [], "Etapa 19 · Rutes de senderisme")
    executa("2h_miradors_colls.py", [], "Etapa 20 · Miradors i colls")
    executa("2i_transport.py", [], "Etapa 20 · Tren, ports i aeroports")
    executa("2j_poblacio_escuts.py", ["--força"] if viquipedia else [], "Etapa 21 · Població, escuts i banderes")
    executa("3_geometries.py", [], "Etapa 4 · Geometries")
    executa("4_viquipedia.py", [], "Etapa 5 · Enllaços a la Viquipèdia")
    executa("5_construeix.py", [], "Etapa 10 · Fitxer únic")
    if a.proves:
        executa("proves/totes.py", [], "Proves automàtiques")

    print(f"\n✓ Fet en {time.time() - t0:.0f} s → {ARREL / 'Mallorca_interactiu.html'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

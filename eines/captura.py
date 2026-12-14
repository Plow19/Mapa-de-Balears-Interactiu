"""Captures de pantalla i errors de consola del mapa, amb el Chrome instal·lat (Playwright).

Ús:
    python eines/captura.py                          # plantilla, relleu i clar, escriptori i mòbil
    python eines/captura.py Mallorca_interactiu.html # un altre fitxer
    python eines/captura.py --zoom 11 --centre 39.57,2.65   # acostat a Palma

Desa les imatges a dades/captures/ i mostra els errors de la consola del navegador.
Espera que el mapa base estigui dibuixat (marca `data-mapa-base="llest"` de la plantilla).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

from comu import ARREL, DADES

SORTIDA = DADES / "captures"
MIDES = {"escriptori": (1400, 900), "mobil": (400, 820)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("fitxer", nargs="?", default=str(ARREL / "font" / "plantilla.html"))
    ap.add_argument("--bases", default="relleu,clar")
    ap.add_argument("--mides", default="escriptori,mobil")
    ap.add_argument("--zoom", type=float)
    ap.add_argument("--centre", help="lat,lon")
    ap.add_argument("--accio", help="codi JS per executar abans de la captura (p. ex. obrir un popup)")
    ap.add_argument("--nom", default="", help="sufix per als noms dels fitxers")
    a = ap.parse_args()

    SORTIDA.mkdir(parents=True, exist_ok=True)
    url = Path(a.fitxer).resolve().as_uri()
    errors_totals = 0
    with sync_playwright() as p:
        nav = p.chromium.launch(channel="chrome", args=["--enable-unsafe-swiftshader", "--use-angle=swiftshader"])
        for mida in a.mides.split(","):
            w, h = MIDES[mida]
            for base in a.bases.split(","):
                ctx = nav.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
                pag = ctx.new_page()
                consola = []
                pag.on("console", lambda m: consola.append(f"{m.type}: {m.text}") if m.type in ("error", "warning") else None)
                pag.on("pageerror", lambda e: consola.append(f"pageerror: {e}"))
                # La preferència de mapa base es posa abans de carregar la pàgina.
                pag.add_init_script(f"try{{localStorage.setItem('mapa-balears:v1', JSON.stringify({{base:'{base}'}}))}}catch(e){{}}")
                pag.goto(url)
                try:
                    pag.wait_for_selector('html[data-mapa-base="llest"]', timeout=45000)
                except Exception:
                    consola.append("TIMEOUT: el mapa base no s'ha acabat de dibuixar en 45 s")
                if a.zoom or a.centre:
                    lat, lon = (float(x) for x in a.centre.split(",")) if a.centre else (None, None)
                    # Primer s'esborra la marca i després es mou el mapa (si no, l'«idle» pot arribar abans).
                    pag.evaluate("document.documentElement.dataset.mapaBase = ''")
                    pag.evaluate(f"mapa.setView([{lat}, {lon}], {a.zoom or 'mapa.getZoom()'}, {{animate:false}})"
                                 if a.centre else f"mapa.setZoom({a.zoom}, {{animate:false}})")
                    try:
                        pag.wait_for_selector('html[data-mapa-base="llest"]', timeout=30000)
                    except Exception:
                        consola.append("TIMEOUT després de moure el mapa")
                if a.accio:
                    pag.evaluate(a.accio)
                    pag.wait_for_timeout(2500)
                pag.wait_for_timeout(400)
                fitxer = SORTIDA / f"{Path(a.fitxer).stem}_{base}_{mida}{('_' + a.nom) if a.nom else ''}.png"
                pag.screenshot(path=str(fitxer))
                print(f"{fitxer.relative_to(ARREL)}")
                for c in consola:
                    print("   ", c)
                errors_totals += sum(c.startswith(("error", "pageerror", "TIMEOUT")) for c in consola)
                ctx.close()
        nav.close()
    print(f"\n{errors_totals} errors a la consola" if errors_totals else "\nSense errors a la consola")
    return 1 if errors_totals else 0


if __name__ == "__main__":
    sys.exit(main())

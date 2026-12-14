"""Utilitats compartides per les proves del mapa (Playwright + Chrome instal·lat)."""
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ARREL = Path(__file__).resolve().parents[2]
URL = (ARREL / "Mallorca_interactiu.html").as_uri()
CAPT = ARREL / "dades" / "captures"
ARGS_GL = ["--enable-unsafe-swiftshader", "--use-angle=swiftshader"]

JS_FITXA = """() => { const e = document.querySelector('.leaflet-popup .fitxa');
  return e ? e.innerText.split(String.fromCharCode(10)).filter(Boolean).join(' | ') : null; }"""


class Comprovacions:
    """Recull comprovacions i errors JS; al final, `acaba()` imprimeix el resum i surt amb 1 si alguna falla."""

    def __init__(self):
        self.fallades = []
        self.errors_js = []

    def escolta(self, pagina):
        pagina.on("pageerror", lambda e: self.errors_js.append(str(e)))
        return pagina

    def comprova(self, condicio, descripcio, detall=""):
        print(f"  {'✓' if condicio else '✗'} {descripcio}{(' → ' + str(detall)) if detall != '' else ''}")
        if not condicio:
            self.fallades.append(descripcio)
        return condicio

    def acaba(self):
        if self.fallades:
            print(f"✗ {len(self.fallades)} comprovacions fallades: {self.fallades}")
        print("errors JS:", "cap" if not self.errors_js and not self.fallades else (self.errors_js or "vegeu les comprovacions"))
        sys.exit(1 if self.fallades or self.errors_js else 0)


def obre(navegador, amplada=1400, alcada=900):
    pg = navegador.new_page(viewport={"width": amplada, "height": alcada})
    pg.add_init_script("try { localStorage.clear() } catch (e) {}")
    return pg


def espera_mapa(pg, timeout=60000):
    pg.wait_for_selector('html[data-mapa-base="llest"]', timeout=timeout)


def ves(pg, lat, lon, z):
    # (triggerRepaint: si el mapa ja hi era i no es mou, MapLibre no tornaria a avisar que ha acabat de dibuixar)
    pg.evaluate("([lat, lon, z]) => { document.documentElement.dataset.mapaBase = '';"
                " mapa.setView([lat, lon], z, {animate: false});"
                " if (typeof glDades !== 'undefined' && glDades) glDades.triggerRepaint(); }", [lat, lon, z])
    espera_mapa(pg, 30000)


def pantalla(pg, lat, lon):
    return pg.evaluate("([lat, lon]) => { const p = mapa.latLngToContainerPoint([lat, lon]);"
                       " const r = mapa.getContainer().getBoundingClientRect(); return [p.x + r.left, p.y + r.top]; }",
                       [lat, lon])


def clica(pg, lat, lon):
    x, y = pantalla(pg, lat, lon)
    pg.mouse.click(x, y)
    pg.wait_for_timeout(400)
    return pg.evaluate(JS_FITXA)


def coords(pg, nom, coleccio="nuclis"):
    return pg.evaluate("([n, c]) => DADES[c].features.find(x => x.properties.nom === n).geometry.coordinates",
                       [nom, coleccio])

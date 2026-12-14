"""Si el mapa base (OpenFreeMap) no respon, el mapa ha de mostrar igualment les dades (mapa de reserva)."""
from playwright.sync_api import sync_playwright

from comu_proves import ARGS_GL, CAPT, URL, Comprovacions, espera_mapa, obre

c = Comprovacions()
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", args=ARGS_GL)
    pg = c.escolta(obre(b))
    pg.route("**/tiles.openfreemap.org/styles/**", lambda route: route.abort())  # l'estil no arriba
    pg.goto(URL)
    espera_mapa(pg)
    c.comprova(pg.evaluate("!!document.querySelector('.avis-mapa')"), "surt l'avís de mapa base no disponible",
               pg.evaluate("document.querySelector('.avis-mapa') && document.querySelector('.avis-mapa').textContent"))
    c.comprova(pg.evaluate("!!glDades && !!glDades.getLayer('terra')"), "es dibuixa la terra amb els municipis")
    c.comprova(pg.evaluate("glDades.queryRenderedFeatures({layers: ['nucli-ciutat', 'nucli-vila']}).length") > 0,
               "es veuen Palma i les viles")
    pg.fill("#cerca", "inca")
    pg.wait_for_timeout(150)
    pg.keyboard.press("Enter")
    pg.wait_for_function("() => document.querySelector('.fitxa-resum')", timeout=20000)
    c.comprova(True, "el cercador i la fitxa funcionen")
    pg.screenshot(path=str(CAPT / "mapa_reserva.png"))
    b.close()
c.acaba()

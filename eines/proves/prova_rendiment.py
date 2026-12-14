"""Rendiment amb totes les capes enceses: fotogrames per segon movent el mapa i cost de detectar què hi ha
sota el ratolí. Es fa amb WebGL per programari (SwiftShader): un ordinador amb targeta gràfica anirà més ràpid.
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8")
ARREL = Path(__file__).resolve().parents[2]
URL = (ARREL / "Mallorca_interactiu.html").as_uri()

JS_FPS = """async ([accio, ms]) => {
  let frames = 0, pitjor = 0, ant = performance.now();
  let viu = true;
  const compta = t => { frames++; pitjor = Math.max(pitjor, t - ant); ant = t; if (viu) requestAnimationFrame(compta); };
  requestAnimationFrame(compta);
  const t0 = performance.now();
  eval(accio);
  await new Promise(r => setTimeout(r, ms));
  viu = false;
  return { fps: Math.round(frames / ((performance.now() - t0) / 1000)), pitjor_ms: Math.round(pitjor) };
}"""

with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", args=["--enable-unsafe-swiftshader", "--use-angle=swiftshader"])
    pg = b.new_page(viewport={"width": 1400, "height": 900})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script("localStorage.clear()")
    t0 = pg.evaluate("performance.now()")
    pg.goto(URL)
    pg.wait_for_selector('html[data-mapa-base="llest"]', timeout=60000)
    carrega = pg.evaluate("performance.now()")
    print(f"Càrrega fins al mapa dibuixat: {carrega / 1000:.1f} s (inclou baixar el mapa base)")
    pg.evaluate("totesLesCapes(true)")
    pg.wait_for_timeout(1500)
    print("Totes les capes enceses:", pg.evaluate("Object.values(estatCapes).every(Boolean)"))
    proves = [
        ("Vol de les Balears a Palma (zoom 7.75 → 13)", "mapa.flyTo([39.57, 2.65], 13, {duration: 3})", 3500),
        ("Desplaçament continu a zoom 12 (Palma → Inca)", "mapa.panTo([39.72, 2.91], {duration: 3})", 3500),
        ("Allunyar fins a totes les illes", "vistaInicial(true)", 2500),
    ]
    for nom, accio, ms in proves:
        r = pg.evaluate(JS_FPS, [accio, ms])
        print(f"  {nom:48s} {r['fps']:3d} fps · pitjor fotograma {r['pitjor_ms']} ms")
    pg.evaluate("mapa.setView([39.57, 2.65], 13, {animate: false})")
    pg.wait_for_timeout(2500)
    ms = pg.evaluate("""() => { const t = performance.now(); for (let i = 0; i < 200; i++)
        elementA(L.latLng(39.57 + (i % 20) * 0.002, 2.62 + Math.floor(i / 20) * 0.006));
        return (performance.now() - t) / 200; }""")
    print(f"  Detectar l'element sota el ratolí: {ms:.2f} ms per consulta (200 consultes)")
    mem = pg.evaluate("performance.memory ? Math.round(performance.memory.usedJSHeapSize / 1048576) : null")
    print(f"  Memòria JavaScript: {mem} MB")
    print("errors JS:", errs or "cap")
    b.close()

"""Prova el mapa a Chrome, Edge i Firefox, a escriptori i a mòbil (Playwright).

Firefox: cal `python -m playwright install firefox` (una sola vegada).
Desa captures a dades/captures/navegador_*.png.
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8")
ARREL = Path(__file__).resolve().parents[2]
URL = (ARREL / "Mallorca_interactiu.html").as_uri()
CAPT = ARREL / "dades" / "captures"
ARGS_GL = ["--enable-unsafe-swiftshader", "--use-angle=swiftshader"]

JS_ESTAT = """() => ({
  capesGL: GRUPS_CAPES.flatMap(g => g.capes.flatMap(c => c.gl)).filter(id => glDades.getLayer(id)).length,
  capesEsperades: GRUPS_CAPES.flatMap(g => g.capes.flatMap(c => c.gl)).length,
  nomsVisibles: glDades.queryRenderedFeatures({layers: ['nucli-ciutat', 'nucli-vila']}).length,
  caselles: document.querySelectorAll('input[data-capa]:not(:disabled)').length,
  atribucio: document.querySelector('.leaflet-control-attribution').textContent.trim(),
})"""

errors_totals = 0
with sync_playwright() as p:
    navegadors = [("Chrome", lambda: p.chromium.launch(channel="chrome", args=ARGS_GL)),
                  ("Edge", lambda: p.chromium.launch(channel="msedge", args=ARGS_GL)),
                  ("Firefox", lambda: p.firefox.launch())]
    for nom, obre in navegadors:
        try:
            b = obre()
        except Exception as e:  # noqa: BLE001
            print(f"== {nom}: no disponible ({str(e).splitlines()[0][:100]})")
            continue
        for mida, (w, h) in (("escriptori", (1400, 900)), ("mobil", (400, 820))):
            pg = b.new_page(viewport={"width": w, "height": h})
            errs = []
            pg.on("pageerror", lambda e, errs=errs: errs.append(f"pageerror: {e}"))
            pg.on("console", lambda m, errs=errs: errs.append(f"console: {m.text}") if m.type == "error" else None)
            pg.add_init_script("try { localStorage.clear() } catch (e) {}")
            pg.goto(URL)
            try:
                pg.wait_for_selector('html[data-mapa-base="llest"]', timeout=60000)
            except Exception:  # noqa: BLE001
                errs.append("TIMEOUT: el mapa no s'ha dibuixat en 60 s")
                print(f"== {nom} · {mida}: ✗ {errs}")
                errors_totals += 1
                pg.close()
                continue
            estat = pg.evaluate(JS_ESTAT)
            pg.screenshot(path=str(CAPT / f"navegador_{nom.lower()}_{mida}.png"))
            # Cerca + fitxa amb la Viquipèdia
            if mida == "mobil":
                pg.click("#obre-llegenda")
                pg.wait_for_timeout(300)
            pg.fill("#cerca", "deia")
            pg.wait_for_timeout(200)
            pg.keyboard.press("Enter")
            try:
                pg.wait_for_function("() => document.querySelector('.fitxa-resum') || document.querySelector('.fitxa-error')",
                                     timeout=20000)
                fitxa = pg.evaluate("document.querySelector('.fitxa h3').textContent + (document.querySelector('.fitxa-resum') ? ' + resum' : ' (sense resum)')")
            except Exception:  # noqa: BLE001
                fitxa = "✗ no s'ha obert"
                errs.append("la fitxa no s'ha obert")
            pg.wait_for_timeout(1500)
            pg.screenshot(path=str(CAPT / f"navegador_{nom.lower()}_{mida}_fitxa.png"))
            # Apagar una capa
            pg.evaluate("canviaCapa('vila', false)")
            apagada = pg.evaluate("glDades.getLayoutProperty('nucli-vila', 'visibility')") == "none"
            ok = not errs and estat["capesGL"] == estat["capesEsperades"] and estat["nomsVisibles"] > 0 and apagada
            errors_totals += 0 if ok else 1
            print(f"== {nom} {b.version} · {mida}: {'✓' if ok else '✗'} capes {estat['capesGL']} · "
                  f"noms visibles {estat['nomsVisibles']} · caselles {estat['caselles']} · fitxa: {fitxa} · "
                  f"apagar capa: {'sí' if apagada else 'NO'}")
            print(f"   atribució: {estat['atribucio']}")
            for e in errs:
                print("   ✗", e)
            pg.close()
        b.close()

print(f"\n{'✓ Tot correcte a tots els navegadors' if not errors_totals else f'✗ {errors_totals} proves amb problemes'}")
print("errors JS:", "cap" if not errors_totals else errors_totals)
sys.exit(1 if errors_totals else 0)

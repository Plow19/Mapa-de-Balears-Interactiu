"""Dues cerques seguides molt ràpides: només s'ha de quedar oberta la fitxa de la segona."""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8")
ARREL = Path(__file__).resolve().parents[2]
URL = (ARREL / "Mallorca_interactiu.html").as_uri()

with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", args=["--enable-unsafe-swiftshader", "--use-angle=swiftshader"])
    pg = b.new_page(viewport={"width": 1400, "height": 900})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script("localStorage.clear()")
    pg.goto(URL)
    pg.wait_for_selector('html[data-mapa-base="llest"]', timeout=45000)
    for nom in ("Pollença", "Santanyí"):
        pg.fill("#cerca", nom)
        pg.wait_for_timeout(100)
        pg.keyboard.press("Enter")
        pg.wait_for_timeout(300)  # la segona arriba abans que acabi el vol de la primera
    pg.wait_for_timeout(3500)
    fitxes = pg.evaluate("[...document.querySelectorAll('.leaflet-popup .fitxa h3')].map(h => h.textContent)")
    print("fitxes obertes:", fitxes, "→", "correcte" if fitxes == ["Santanyí"] else "INCORRECTE")
    print("errors JS:", errs or "cap" if fitxes == ["Santanyí"] else ["fitxa incorrecta"])
    b.close()

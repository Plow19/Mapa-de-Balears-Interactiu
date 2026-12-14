"""Etapa 22: filtre per illa amb els botons «Vés a…» i enllaç per compartir (l'estat va a l'adreça)."""
from playwright.sync_api import sync_playwright

from comu_proves import ARGS_GL, CAPT, JS_FITXA, URL, Comprovacions, espera_mapa, obre

# Lletres de l'illa dels elements dibuixats ara mateix a les capes de punts
JS_ILLES_VISIBLES = """() => {
  const capes = INTERACTIUS.filter(id => glDades.getLayer(id) && glDades.getLayoutProperty(id, 'visibility') === 'visible');
  const f = glDades.queryRenderedFeatures({ layers: capes });
  return { n: f.length, illes: [...new Set(f.map(x => x.properties.il))].sort() };
}"""
JS_COMPTE = "id => document.querySelector(`[data-compte=\"${id}\"]`).textContent"


def espera_idle(pg):
    pg.evaluate("document.documentElement.dataset.mapaBase = ''; glDades.triggerRepaint()")
    espera_mapa(pg, 30000)


c = Comprovacions()
with sync_playwright() as p:
    nav = p.chromium.launch(channel="chrome", args=ARGS_GL)
    ctx = nav.new_context(viewport={"width": 1400, "height": 900}, permissions=["clipboard-read", "clipboard-write"])
    pg = c.escolta(ctx.new_page())
    pg.add_init_script("try { localStorage.clear() } catch (e) {}")
    pg.goto(URL)
    espera_mapa(pg)
    pg.wait_for_function("glDades !== null")

    print("Botons «Vés a…»")
    botons = pg.eval_on_selector_all("#illes-botons button", "bs => bs.map(b => b.textContent)")
    c.comprova(botons == ["Totes", "Mallorca", "Menorca", "Eivissa", "Formentera", "Cabrera"], "hi ha els 6 botons", botons)
    c.comprova(pg.evaluate("DADES.nuclis.features.every(f => f.properties.il)"), "tots els nuclis duen l'illa (il)")
    total_pobles = pg.evaluate(JS_COMPTE, "poble")

    pg.click('#illes-botons button[data-illa="N"]')
    pg.wait_for_timeout(1500)
    espera_idle(pg)
    c.comprova(pg.get_attribute('#illes-botons button[data-illa="N"]', "aria-pressed") == "true", "Menorca queda marcat")
    centre = pg.evaluate("[mapa.getCenter().lat, mapa.getCenter().lng]")
    c.comprova(39.8 < centre[0] < 40.1 and 3.8 < centre[1] < 4.3, "el mapa va a Menorca", centre)
    vis = pg.evaluate(JS_ILLES_VISIBLES)
    c.comprova(vis["n"] > 20 and all("N" in x for x in vis["illes"]), "només es veuen llocs de Menorca", vis)
    pobles_menorca = pg.evaluate(JS_COMPTE, "poble")
    c.comprova(pobles_menorca != total_pobles, "els comptes de la llegenda són de Menorca", f"{total_pobles} → {pobles_menorca}")
    c.comprova(not pg.is_hidden("#illes-nota") and "Menorca" in pg.inner_text("#illes-nota"), "nota del filtre",
               pg.inner_text("#illes-nota"))
    c.comprova("illa=menorca" in pg.evaluate("location.hash"), "l'adreça duu l'illa", pg.evaluate("location.hash"))

    # Amb el filtre, el cercador posa davant els llocs de l'illa: «sant» → Sant Lluís o Sant Climent, no Sant Antoni
    pg.fill("#cerca", "sant")
    pg.wait_for_timeout(300)
    primer = pg.inner_text("#resultats li:first-child .r-sub")
    c.comprova("Menorca" in primer, "«sant» amb Menorca triat: primer un lloc de Menorca", primer)

    # Anar a un lloc d'una altra illa canvia el filtre a la seva
    pg.fill("#cerca", "soller")
    pg.wait_for_timeout(300)
    pg.keyboard.press("Enter")
    pg.wait_for_selector(".leaflet-popup .fitxa h3:text-is('Sóller')", timeout=10000)
    pg.wait_for_timeout(600)
    c.comprova(pg.evaluate("illaFiltre") == "M", "en anar a Sóller, el filtre passa a Mallorca", pg.evaluate("illaFiltre"))
    hash_ = pg.evaluate("escriuAdreca(), location.hash")
    c.comprova("illa=mallorca" in hash_ and "lloc=" in hash_, "l'adreça duu l'illa i la fitxa oberta", hash_)

    # Capes i mapa base a l'adreça
    pg.click('input[data-capa="far"]')
    pg.click('label[for="base-clar"]')
    hash_ = pg.evaluate("escriuAdreca(), location.hash")
    c.comprova("base=clar" in hash_ and "capes=" in hash_ and "far" not in hash_.split("capes=")[1].split(","),
               "l'adreça duu el mapa base i les capes", hash_)

    # Botó de copiar l'enllaç
    pg.click(".boto-comparteix")
    pg.wait_for_selector(".avis-breu", timeout=3000)
    copiat = pg.evaluate("navigator.clipboard.readText()")
    c.comprova(copiat.endswith(hash_) and copiat.startswith("file:"), "el botó copia l'enllaç", copiat[-90:])
    c.comprova("Enllaç copiat" in pg.inner_text(".avis-breu"), "avís «Enllaç copiat»", pg.inner_text(".avis-breu"))
    pg.screenshot(path=str(CAPT / "etapa22_enllac.png"))

    print("Obrir l'enllaç en una pestanya nova (sense preferències desades)")
    pg2 = c.escolta(ctx.new_page())
    pg2.add_init_script("try { localStorage.clear() } catch (e) {}")
    pg2.goto(copiat)
    espera_mapa(pg2)
    pg2.wait_for_selector(".leaflet-popup .fitxa h3:text-is('Sóller')", timeout=10000)
    c.comprova(True, "s'obre la fitxa de Sóller")
    c.comprova(pg2.evaluate("illaFiltre") == "M" and pg2.get_attribute('#illes-botons button[data-illa="M"]', "aria-pressed") == "true",
               "amb el filtre de Mallorca")
    c.comprova(pg2.is_checked("#base-clar"), "amb el mapa base «Clar»")
    c.comprova(not pg2.evaluate("estatCapes.far") and not pg2.is_checked('input[data-capa="far"]')
               and pg2.evaluate("estatCapes.poble"), "amb les mateixes capes")
    a = pg.evaluate("[mapa.getCenter().lat, mapa.getCenter().lng, mapa.getZoom()]")
    b = pg2.evaluate("[mapa.getCenter().lat, mapa.getCenter().lng, mapa.getZoom()]")
    c.comprova(abs(a[0] - b[0]) < 0.02 and abs(a[1] - b[1]) < 0.02 and abs(a[2] - b[2]) < 0.3, "a la mateixa vista", f"{a} / {b}")
    c.comprova(pg2.evaluate("localStorage.getItem('mapa-balears:v1')") is None,
               "obrir un enllaç no canvia les preferències desades")
    pg2.close()

    print("Tornar a «Totes»")
    pg.evaluate("mapa.closePopup()")
    pg.click('#illes-botons button:text-is("Totes")')
    pg.wait_for_timeout(1500)
    espera_idle(pg)
    vis = pg.evaluate(JS_ILLES_VISIBLES)
    c.comprova(pg.evaluate("illaFiltre") is None and len({x[0] for x in vis["illes"] if x}) >= 3,
               "es tornen a veure totes les illes", vis)
    c.comprova(pg.evaluate(JS_COMPTE, "poble") == total_pobles and pg.is_hidden("#illes-nota"), "comptes de totes les illes")
    hash_ = pg.evaluate("escriuAdreca(), location.hash")
    c.comprova("illa=" not in hash_ and "lloc=" not in hash_, "l'adreça ja no duu illa ni fitxa", hash_)

    print("Adreça escrita a mà")
    pg.evaluate("location.hash = '#14/39.5696/2.6502&lloc=' + encodeURIComponent(DADES.patrimoni.features.find(f => f.properties.nom === 'Castell de Bellver').properties.id)")
    pg.wait_for_selector(".leaflet-popup .fitxa h3:text-is('Castell de Bellver')", timeout=10000)
    c.comprova(True, "canviar l'adreça obre la fitxa que diu (Castell de Bellver)")
    pg.evaluate("location.hash = '#illa=eivissa'")
    pg.wait_for_timeout(500)
    centre = pg.evaluate("[mapa.getCenter().lat, mapa.getCenter().lng]")
    c.comprova(pg.evaluate("illaFiltre") == "E" and 38.8 < centre[0] < 39.2 and 1.1 < centre[1] < 1.7,
               "«#illa=eivissa» va a Eivissa i la filtra", centre)
    pg.evaluate("location.hash = '#qualsevol-cosa'")
    pg.wait_for_timeout(300)
    c.comprova(True, "una adreça que no és del mapa no fa res")
    nav.close()

c.acaba()

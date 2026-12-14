"""Etapa 23: mapes base «Satèl·lit» (PNOA) i «1956» (IDEIB); eina per mesurar distàncies i altituds."""
import math
import re

from playwright.sync_api import sync_playwright

from comu_proves import ARGS_GL, CAPT, URL, Comprovacions, coords, espera_mapa, obre, pantalla, ves

JS_VISIBILITAT = "id => glDades.getLayer(id) ? glDades.getLayoutProperty(id, 'visibility') : 'no hi és'"
JS_ATRIBUCIO = "() => document.querySelector('.leaflet-control-attribution').innerText"
JS_ETIQUETES = "() => [...document.querySelectorAll('.mesura-etiqueta')].map(t => t.textContent)"


def distancia(a, b):
    """Haversine amb el mateix radi que Leaflet (6.371 km), en metres. a, b = (lat, lon)."""
    f1, f2 = math.radians(a[0]), math.radians(b[0])
    df, dl = f2 - f1, math.radians(b[1] - a[1])
    h = math.sin(df / 2) ** 2 + math.cos(f1) * math.cos(f2) * math.sin(dl / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def km(m):
    return f"{m / 1000:.2f}".replace(".", ",") + " km" if m < 10000 else f"{m / 1000:.1f}".replace(".", ",") + " km"


c = Comprovacions()
with sync_playwright() as p:
    nav = p.chromium.launch(channel="chrome", args=ARGS_GL)
    pg = c.escolta(obre(nav))
    respostes = []
    pg.on("response", lambda r: respostes.append((r.url, r.status)))
    pg.goto(URL)
    espera_mapa(pg)
    pg.wait_for_function("glDades !== null")

    print("Mapes base")
    c.comprova(pg.eval_on_selector_all('input[name="base"]', "xs => xs.map(x => x.value)") == ["relleu", "clar", "satelit", "1956"],
               "quatre mapes base")
    ves(pg, 39.57, 2.65, 13)
    pg.click('label[for="base-satelit"]')
    espera_mapa(pg, 30000)
    pg.wait_for_timeout(1500)
    pnoa = [s for u, s in respostes if "ign.es/wmts/pnoa-ma" in u]
    c.comprova(pg.evaluate(JS_VISIBILITAT, "orto-actual") == "visible" and pg.evaluate(JS_VISIBILITAT, "ombrejat") == "none",
               "«Satèl·lit» mostra l'ortofoto i amaga l'ombrejat")
    c.comprova(len(pnoa) > 0 and all(s == 200 for s in pnoa), "rajoles del PNOA (IGN) carregades", f"{len(pnoa)} rajoles")
    c.comprova("PNOA" in pg.evaluate(JS_ATRIBUCIO), "atribució del PNOA")
    pg.screenshot(path=str(CAPT / "etapa23_satelit.png"))

    pg.click('label[for="base-1956"]')
    pg.wait_for_function("() => performance.getEntriesByType('resource').some(e => e.name.includes('GOIB_Ortofoto_1956'))", timeout=30000)
    espera_mapa(pg, 60000)
    pg.wait_for_timeout(2500)
    v1956 = [s for u, s in respostes if "GOIB_Ortofoto_1956" in u]
    c.comprova(pg.evaluate(JS_VISIBILITAT, "orto-1956") == "visible" and pg.evaluate(JS_VISIBILITAT, "orto-actual") == "none",
               "«1956» mostra l'ortofoto de 1956")
    c.comprova(len(v1956) > 0 and all(s == 200 for s in v1956), "rajoles de 1956 (IDEIB) carregades", f"{len(v1956)} rajoles")
    atr = pg.evaluate(JS_ATRIBUCIO)
    c.comprova("1956" in atr and "PNOA" not in atr, "atribució de 1956 (i no la del PNOA)")
    pg.screenshot(path=str(CAPT / "etapa23_1956.png"))
    c.comprova("base=1956" in pg.evaluate("escriuAdreca(), location.hash"), "l'enllaç duu el mapa base")

    pg2 = c.escolta(obre(nav))
    pg2.goto(URL + "#13/39.5700/2.6500&base=satelit")
    espera_mapa(pg2)
    pg2.wait_for_function("glDades !== null")
    c.comprova(pg2.is_checked("#base-satelit") and pg2.evaluate(JS_VISIBILITAT, "orto-actual") == "visible",
               "un enllaç amb «base=satelit» obre el satèl·lit")
    pg2.close()

    pg.click('label[for="base-relleu"]')
    c.comprova(pg.evaluate(JS_VISIBILITAT, "orto-1956") == "none" and pg.evaluate(JS_VISIBILITAT, "ombrejat") == "visible",
               "tornar a «Relleu»")

    print("Mesura")
    randa = coords(pg, "Puig de Randa", "cims")  # [lon, lat]
    ves(pg, randa[1] - 0.006, randa[0] + 0.004, 14)
    pg.click(".boto-mesura")
    c.comprova(pg.is_visible(".mesura") and pg.get_attribute(".boto-mesura", "aria-pressed") == "true", "el botó obre el panell")
    punts = [(randa[1], randa[0]), (randa[1] - 0.012, randa[0] + 0.004), (randa[1] - 0.012, randa[0] + 0.016)]
    x, y = pantalla(pg, *punts[0])
    pg.mouse.click(x, y)
    pg.wait_for_function("() => document.querySelector('.mesura-etiqueta') && !document.querySelector('.mesura-etiqueta').textContent.includes('…')",
                         timeout=20000)
    et = pg.evaluate(JS_ETIQUETES)
    alt = int(re.sub(r"\D", "", et[0])) if re.search(r"\d", et[0]) else None
    c.comprova(alt is not None and abs(alt - 540) <= 15 and "≈" not in et[0], "altitud del Puig de Randa (MDT de l'IDEIB, 540 m)", et)
    c.comprova(pg.locator(".leaflet-popup").count() == 0, "mentre es mesura, el clic no obre la fitxa del cim")
    for pt in punts[1:]:
        x, y = pantalla(pg, *pt)
        pg.mouse.click(x, y)
        pg.wait_for_timeout(300)
    pg.wait_for_function("() => [...document.querySelectorAll('.mesura-etiqueta')].every(t => !t.textContent.includes('…'))", timeout=20000)
    pg.wait_for_function("() => !document.querySelector('.mesura-perfil').hidden", timeout=20000)
    esperada = distancia(punts[0], punts[1]) + distancia(punts[1], punts[2])
    dist = pg.inner_text('[data-camp="dist"]')
    total = float(dist.split(" km")[0].replace(",", ".")) * 1000 if " km" in dist else 0
    c.comprova(abs(total - esperada) < 0.01 * esperada and "3 punts" in dist, "distància total", f"{dist} (esperada {km(esperada)})")
    et = pg.evaluate(JS_ETIQUETES)
    # (els clics cauen al píxel: a z14, ~7 m; s'admet un 1 %)
    tram = float(et[1].split(" km")[0].replace(",", ".")) * 1000 if len(et) == 3 and " km" in et[1] else 0
    c.comprova(abs(tram - distancia(punts[0], punts[1])) < 0.01 * tram + 10, "distància acumulada a cada punt",
               f"{et} (esperada {km(distancia(punts[0], punts[1]))})")
    desn = pg.inner_text('[data-camp="desn"]')
    m = re.match(r"\+([\d.]+) m / −([\d.]+) m", desn)
    c.comprova(bool(m) and int(m[2].replace(".", "")) > 150, "desnivell (baixa del cim)", desn)
    c.comprova(pg.locator(".mesura-perfil path").count() == 2, "perfil dibuixat")
    pg.mouse.move(*pantalla(pg, randa[1] - 0.004, randa[0] - 0.006))
    pg.wait_for_selector(".mesura-cursor", timeout=5000)
    c.comprova("Altitud" in pg.inner_text(".mesura-cursor"), "el cursor mostra la distància i l'altitud",
               pg.inner_text(".mesura-cursor").replace("\n", " | "))
    c.comprova("IDEIB" in pg.evaluate(JS_ATRIBUCIO), "atribució de les altituds")
    pg.screenshot(path=str(CAPT / "etapa23_mesura.png"))

    pg.keyboard.press("Backspace")
    pg.wait_for_timeout(300)
    c.comprova(len(pg.evaluate(JS_ETIQUETES)) == 2, "Retrocés treu el darrer punt")
    pg.click('.mesura [data-accio="esborra"]')
    pg.wait_for_timeout(300)
    c.comprova(len(pg.evaluate(JS_ETIQUETES)) == 0 and pg.is_visible(".mesura-ajuda"), "«Esborra» treu tots els punts",
               f"{pg.evaluate(JS_ETIQUETES)} · punts {pg.evaluate('mesura.punts.length')} · ajuda {pg.is_visible('.mesura-ajuda')}")
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(300)
    c.comprova(pg.is_hidden(".mesura") and not pg.evaluate("mesurant") and "IDEIB" not in pg.evaluate(JS_ATRIBUCIO),
               "Esc tanca la mesura")
    x, y = pantalla(pg, randa[1], randa[0])
    pg.mouse.click(x, y)
    pg.wait_for_selector(".leaflet-popup .fitxa", timeout=10000)
    c.comprova(True, "després, el clic torna a obrir fitxes", pg.inner_text(".leaflet-popup .fitxa h3"))

    print("Mesura al mòbil")
    mob = c.escolta(obre(nav, 390, 800))
    mob.goto(URL)
    espera_mapa(mob)
    mob.wait_for_function("glDades !== null")
    mob.click(".boto-mesura")
    caixa = mob.locator(".mesura").bounding_box()
    c.comprova(caixa and caixa["x"] >= 0 and caixa["x"] + caixa["width"] <= 390 and caixa["y"] + caixa["height"] <= 800,
               "el panell cap a la pantalla del mòbil", caixa)
    mob.close()
    nav.close()

c.acaba()

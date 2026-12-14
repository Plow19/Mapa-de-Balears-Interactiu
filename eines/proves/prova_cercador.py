"""Cercador i botons de la llegenda (etapa 8): cada consulta ha de donar el resultat esperat en primer lloc."""
from playwright.sync_api import sync_playwright

from comu_proves import ARGS_GL, CAPT, JS_FITXA, URL, Comprovacions, espera_mapa, obre

JS_RESULTATS = """() => [...document.querySelectorAll('#resultats li')].map(li =>
  li.classList.contains('r-buit') ? li.textContent :
  li.querySelector('.r-nom').textContent + ' [' + li.querySelector('.r-sub').textContent + ']')"""

# consulta → (primer resultat esperat, altres que han de sortir)
CONSULTES = {
    "soller": ("Sóller [Vila · Mallorca]", ["Port de Sóller"]),
    "pobla": ("sa Pobla [Vila · Mallorca]", []),
    "arenal": ("s'Arenal [Barri · Palma, Mallorca]", ["s'Arenal de Llucmajor"]),
    "palma": ("Palma [Ciutat · Mallorca]", ["Palmanova"]),
    "ses salines": ("ses Salines [Vila · Mallorca]", ["es Mercadal, Menorca", "Sant Josep de sa Talaia, Eivissa"]),
    "vedra": ("es Vedrà [Illot", ["es Vedranell", "Sant Agustí des Vedrà"]),  # coincidència exacta sense l'article
    "raiguer": ("Es Raiguer [Comarca · Mallorca]", []),
    "mallorca": ("Mallorca [Illa]", ["Pla de Mallorca"]),
    "pil·la": ("es Pil·larí", []),
    "formentera": ("Formentera [Illa]", []),
    "puig major": ("Puig Major [Muntanya · 1.436 m", []),
    "pareis": ("Torrent de Pareis [Torrent", []),
    "randa": ("Randa", ["Puig de Randa [Muntanya · 540 m"]),
    # (des de l'etapa 19 surt primer la possessió «Cúber», que té exactament aquest nom; l'embassament, segon)
    "cuber": ("Cúber [Possessió", ["Embassament de Cúber [Embassament"]),
    "far de formentor": ("Far de Formentor [Far · Pollença, Mallorca]", []),
    "ensiola": ("Far de n'Ensiola [Far · Palma, Cabrera]", []),
    "macarella": ("Cala Macarella [Cala · Ciutadella, Menorca]", []),  # «macarelleta» no comença per «macarella»
    "macarelleta": ("Cala Macarelleta [Cala · Ciutadella, Menorca]", []),
    "trenc": ("Platja des Trenc [Platja · Campos, Mallorca]", []),
    "badia de palma": ("Badia de Palma [Badia", []),
    "cap de formentor": ("Cap de Formentor [Cap", []),
    # Espais protegits (etapa 16): darrere platges i torrents del mateix nom, però per davant d'illots i llogarets
    "albufera des grau": ("Parc Natural de s'Albufera des Grau [Parc natural · Menorca]", []),
    "parc nacional": ("Parc Nacional Maritimoterrestre de l'Arxipèlag de Cabrera [Parc nacional · Cabrera]", []),
    "reserva marina": ("Reserva Marina", ["Reserva Marina de sa Dragonera [Reserva marina · Mallorca]"]),
    "tramuntana": ("Serra de Tramuntana [Comarca", ["Paratge Natural de la Serra de Tramuntana [Paratge natural"]),
    "mondrago": ("", ["Parc Natural de Mondragó [Parc natural · Mallorca]"]),
    "toro": ("", ["Santuari de la Verge del Toro [Santuari", "Reserva Marina de les Illes del Ponent de Mallorca, el Toro, les Malgrats i el Sec"]),
    "illa del toro": ("Illa del Toro [Illot", []),
    # Patrimoni (etapa 17)
    "bellver": ("Castell de Bellver [Castell · Palma, Mallorca]", []),
    "naveta des tudons": ("Naveta des Tudons [Naveta · Ciutadella, Menorca]", []),
    "pollencia": ("Pol·lència [Ciutat romana · Alcúdia, Mallorca]", []),
    "torre de fornells": ("Torre de Fornells [Torre de defensa · es Mercadal, Menorca]", []),
    "barraca de l'amo": ("Talaiot de Son Massot [Talaiot · Calvià, Mallorca]", []),  # l'altre nom del talaiot
    # Santuaris i coves (etapa 18)
    "santuari de lluc": ("Santuari de Lluc [Santuari · Escorca, Mallorca]", []),
    "cartoixa": ("Cartoixa de Valldemossa [Cartoixa · Valldemossa, Mallorca]", []),
    "bonany": ("Vilafranca de Bonany [Vila", ["Ermita de Bonany [Ermita · Petra, Mallorca]"]),
    "coves del drach": ("Coves del Drach [Cova turística · Manacor, Mallorca]", []),
    "drac": ("Coves del Drach [Cova turística · Manacor, Mallorca]", []),  # la coneguda primer, no «Cova del Drac» de Felanitx
    "hams": ("Coves dels Hams [Cova turística · Manacor, Mallorca]", []),
    # Rutes i possessions (etapa 19)
    "cami de cavalls": ("Camí de Cavalls [GR 223 · Menorca]", []),
    "gr 221": ("Ruta de Pedra en Sec [GR 221 · Mallorca]", []),  # pel codi
    "pedra en sec": ("Ruta de Pedra en Sec [GR 221 · Mallorca]", []),
    "raixa": ("Raixa [Possessió · Bunyola, Mallorca]", []),
    "son marroig": ("Son Marroig [Possessió · Deià, Mallorca]", []),
    # Miradors, colls i transport (etapa 20)
    "mirador des colomer": ("Mirador des Colomer [Mirador · Pollença, Mallorca]", []),
    "coll de soller": ("Coll de Sóller [Coll · 497 m · Bunyola, Mallorca]", []),
    "aeroport de menorca": ("Aeroport de Menorca [Aeroport · Maó, Menorca]", []),
    "pmi": ("Aeroport de Palma - Son Sant Joan [Aeroport", []),  # pel codi IATA
    "port de palma": ("Port de Palma [Port · Palma, Mallorca]", []),
    "tramvia": ("Tramvia de Sóller [Tramvia · Mallorca]", []),
}

c = Comprovacions()
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", args=ARGS_GL)
    pg = c.escolta(obre(b))
    pg.goto(URL)
    espera_mapa(pg)

    print("== Consultes")
    for q, (primer, altres) in CONSULTES.items():
        pg.fill("#cerca", q)
        pg.wait_for_timeout(150)
        res = pg.evaluate(JS_RESULTATS)
        text = " ".join(res)
        c.comprova(bool(res) and res[0].startswith(primer) and all(a in text for a in altres), f"«{q}»", res[:3])
    pg.fill("#cerca", "xyzw")
    pg.wait_for_timeout(150)
    c.comprova(pg.evaluate(JS_RESULTATS) == ["Cap lloc coincideix amb «xyzw»"], "consulta sense resultats")

    print("== Triar amb el teclat un llogaret (capa apagada)")
    pg.fill("#cerca", "biniali")
    pg.wait_for_timeout(150)
    pg.keyboard.press("Enter")
    pg.wait_for_timeout(2600)
    c.comprova(pg.evaluate("estatCapes.llogaret") and pg.is_checked('input[data-capa="llogaret"]'),
               "encén la capa de llogarets i marca la casella")
    c.comprova(pg.evaluate("mapa.getZoom()") == 14.5, "s'hi acosta (zoom 14,5)", pg.evaluate("mapa.getZoom()"))
    f = pg.evaluate(JS_FITXA)
    c.comprova(bool(f) and f.startswith("LLOGARET | Biniali | Sencelles"), "obre la fitxa", f and f[:60])
    c.comprova(pg.evaluate("!!document.querySelector('.senyal')"), "mostra el senyal que batega")
    pg.screenshot(path=str(CAPT / "cercador_biniali.png"))

    print("== Fletxes + Enter (2n resultat)")
    pg.fill("#cerca", "sant joan")
    pg.wait_for_timeout(150)
    pg.keyboard.press("ArrowDown")
    pg.keyboard.press("Enter")
    pg.wait_for_timeout(2600)
    f = pg.evaluate(JS_FITXA)
    c.comprova(bool(f) and f.startswith("MUNICIPI | Sant Joan"), "↓ + Enter tria el 2n resultat (municipi)", f and f[:50])

    print("== Un espai protegit amb la capa apagada: l'encén i l'enquadra")
    pg.evaluate("mapa.closePopup(); canviaCapa('espai-mar', false)")
    pg.fill("#cerca", "reserva marina de les illes del ponent")
    pg.wait_for_timeout(150)
    pg.keyboard.press("Enter")
    pg.wait_for_timeout(2600)
    f = pg.evaluate(JS_FITXA)
    c.comprova(bool(f) and f.startswith("RESERVA MARINA | Reserva Marina de les Illes del Ponent de Mallorca, el Toro"),
               "obre la fitxa", f and f[:90])
    c.comprova(pg.evaluate("estatCapes['espai-mar']") and pg.is_checked('input[data-capa="espai-mar"]'),
               "encén la capa d'espais marins i marca la casella")
    c.comprova(pg.evaluate("mapa.getBounds().contains([39.46, 2.48])") and 10.5 <= pg.evaluate("mapa.getZoom()") <= 14,
               "enquadra la reserva", f"zoom {pg.evaluate('mapa.getZoom()')}")

    print("== Municipi, comarca i illa s'enquadren sencers")
    for q, esperat in (("escorca", "MUNICIPI | Escorca"), ("es raiguer", "COMARCA | Es Raiguer"), ("formentera", "ILLA | Formentera")):
        pg.fill("#cerca", q)
        pg.wait_for_timeout(150)
        pg.keyboard.press("Enter")
        pg.wait_for_timeout(2600)
        f = pg.evaluate(JS_FITXA)
        c.comprova(bool(f) and f.startswith(esperat), f"«{q}»", f"zoom {pg.evaluate('mapa.getZoom()')}")

    print("== Caselles de grup i casella general (tres estats)")
    JS_VISIBLES = ("GRUPS_CAPES.flatMap(g => g.capes.flatMap(c => c.gl))"
                   ".filter(id => glDades.getLayoutProperty(id, 'visibility') === 'visible').length")
    JS_ESTAT = """i => { const e = document.querySelector(i); return e.indeterminate ? 'algunes' : e.checked ? 'totes' : 'cap'; }"""
    idx_costa = pg.evaluate("GRUPS_CAPES.findIndex(g => g.titol === 'Costa')")
    sel_costa = f'input[data-grup="{idx_costa}"]'
    # Estat inicial: a «Costa», caps i puntes apagats → «algunes»
    c.comprova(pg.evaluate(JS_ESTAT, sel_costa) == "algunes", "grup «Costa» comença amb «–» (algunes capes)")
    c.comprova(pg.evaluate(JS_ESTAT, "#totes-capes") == "algunes", "la casella general també comença amb «–»")
    pg.click(sel_costa)  # «–» → les encén totes
    c.comprova(pg.evaluate("GRUPS_CAPES.find(g => g.titol === 'Costa').capes.every(c => estatCapes[c.id])"),
               "clic al grup «Costa»: encén totes les seves capes")
    c.comprova(pg.evaluate(JS_ESTAT, sel_costa) == "totes", "el grup queda marcat")
    pg.click(sel_costa)  # totes → cap
    c.comprova(pg.evaluate("GRUPS_CAPES.find(g => g.titol === 'Costa').capes.every(c => !estatCapes[c.id])")
               and pg.evaluate("glDades.getLayoutProperty('nucli-far', 'visibility')") == "none",
               "segon clic: les apaga totes (també al mapa)")
    c.comprova(pg.evaluate("estatCapes.ciutat && estatCapes.termes"), "els altres grups no canvien")
    pg.click('input[data-capa="far"]')  # una sola capa del grup → «algunes»
    c.comprova(pg.evaluate(JS_ESTAT, sel_costa) == "algunes", "marcar una sola capa posa el grup a «–»")
    # Casella general
    pg.click("#totes-capes")  # «–» → totes
    c.comprova(pg.evaluate("Object.values(estatCapes).every(v => v)")
               and pg.evaluate("[...document.querySelectorAll('input[data-capa], input[data-grup]')].every(i => i.checked && !i.indeterminate)"),
               "casella general: encén totes les capes i marca totes les caselles",
               pg.evaluate("document.getElementById('compte-actives').textContent"))
    pg.click("#totes-capes")  # totes → cap
    c.comprova(pg.evaluate(JS_VISIBLES) == 0 and pg.evaluate("Object.values(estatCapes).every(v => !v)"),
               "segon clic: les apaga totes", pg.evaluate("document.getElementById('compte-actives').textContent"))
    pg.click("#totes-capes")
    c.comprova(pg.evaluate("JSON.parse(localStorage.getItem('mapa-balears:v1')).capes.cap") is True,
               "l'estat es desa al navegador")

    print("== Drecera «/»")
    pg.evaluate("mapa.closePopup(); document.activeElement.blur()")
    pg.click("#mapa", position={"x": 500, "y": 450})
    pg.keyboard.press("/")
    c.comprova(pg.evaluate("document.activeElement.id") == "cerca", "«/» posa el cursor al cercador")

    print("== Mòbil")
    m = c.escolta(obre(b, 400, 820))
    m.goto(URL)
    espera_mapa(m)
    m.click("#obre-llegenda")
    m.wait_for_timeout(400)
    c.comprova(m.evaluate("document.activeElement.id") == "cerca", "en obrir el calaix, el cursor va al cercador")
    m.keyboard.press("Escape")
    m.wait_for_timeout(300)
    c.comprova(m.evaluate("document.body.classList.contains('llegenda-tancada')"), "Esc tanca el calaix")
    c.comprova(m.evaluate("document.activeElement.id") == "obre-llegenda", "el focus torna al botó «Cerca i capes»")
    m.click("#obre-llegenda")
    m.wait_for_timeout(400)
    m.fill("#cerca", "deia")
    m.wait_for_timeout(200)
    m.screenshot(path=str(CAPT / "cercador_mobil_llista.png"))
    m.keyboard.press("Enter")
    m.wait_for_timeout(2600)
    c.comprova(m.evaluate("document.body.classList.contains('llegenda-tancada')"), "triar un resultat tanca el calaix")
    f = m.evaluate(JS_FITXA)
    c.comprova(bool(f) and f.startswith("VILA | Deià"), "i obre la fitxa", f and f[:30])
    b.close()
c.acaba()

"""Interacció real amb el ratolí: ressaltat, clics a cada tipus d'element i caselles de la llegenda."""
from playwright.sync_api import sync_playwright

from comu_proves import ARGS_GL, URL, Comprovacions, clica, coords, espera_mapa, obre, pantalla, ves

c = Comprovacions()
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", args=ARGS_GL)
    pg = c.escolta(obre(b))
    pg.goto(URL)
    espera_mapa(pg)
    # Aquesta prova és de municipis, pobles i illots: s'apaguen les capes de relleu i aigua, que tenen prioritat
    # en clicar (un torrent passa just pel punt de Sencelles que es fa servir). Els torrents es proven a part.
    pg.evaluate("canviaCapa('torrent', false); canviaCapa('muntanya', false)")

    ves(pg, 39.63, 2.92, 11)
    x, y = pantalla(pg, 39.62, 2.93)
    pg.mouse.move(x, y)
    pg.wait_for_timeout(400)
    c.comprova(pg.evaluate("mapa.getContainer().style.cursor") == "pointer", "el cursor canvia damunt un municipi")
    id_sencelles = pg.evaluate("DADES.municipis.features.find(f => f.properties.nom === 'Sencelles').properties.id")
    c.comprova(pg.evaluate("ressaltat && ressaltat.id") == id_sencelles, "es ressalta el municipi de sota (Sencelles)",
               pg.evaluate("ressaltat && ressaltat.id"))

    f = clica(pg, 39.62, 2.93)
    c.comprova(bool(f) and f.startswith("MUNICIPI | Sencelles"), "clic a un municipi obre la seva fitxa", f)

    lon, lat = coords(pg, "Pina")
    pg.evaluate("mapa.closePopup()")
    ves(pg, lat, lon, 12)  # centrat i prou a prop perquè el nom hi càpiga
    f = clica(pg, lat, lon)
    c.comprova(bool(f) and f.startswith("POBLE | Pina"), "clic al punt d'un poble obre el poble", f)

    lon, lat = coords(pg, "Biniali")  # llogaret: la capa és apagada per defecte → ha d'obrir el municipi
    pg.evaluate("mapa.closePopup()")
    ves(pg, lat, lon, 13)
    f = clica(pg, lat, lon)
    c.comprova(bool(f) and f.startswith("MUNICIPI | Sencelles"), "amb els llogarets apagats, Biniali no es pot clicar", f)

    ves(pg, 38.868, 1.20, 13)
    f = clica(pg, 38.8675, 1.1985)
    c.comprova(bool(f) and "es Vedrà" in f and "Terme de Sant Josep" in f, "clic a un illot (es Vedrà)", f)

    pg.evaluate("mapa.closePopup()")
    pg.click('input[data-capa="poble"]')
    pg.wait_for_timeout(300)
    c.comprova(pg.evaluate("glDades.getLayoutProperty('nucli-poble', 'visibility')") == "none", "desmarcar Pobles els amaga")
    c.comprova(pg.evaluate("JSON.parse(localStorage.getItem('mapa-balears:v1')).capes.poble") is False,
               "la preferència es desa")

    pg.click('input[data-capa="comarques"]')
    pg.click('input[data-capa="termes"]')
    # Sense noms de població: on cau cada nom varia segons el zoom i podria tapar el punt del clic.
    pg.evaluate("['ciutat', 'vila', 'poble'].forEach(id => canviaCapa(id, false))")
    ves(pg, 39.63, 2.92, 10)
    f = clica(pg, 39.60, 3.00)
    c.comprova(bool(f) and f.startswith("COMARCA | Pla de Mallorca"), "clic a una comarca (termes apagats)", f)
    f = clica(pg, 39.30, 2.40)
    c.comprova(not f or "Pla de Mallorca" not in f, "clic a la mar no obre res nou")

    # Relleu i aigua: clic damunt la línia d'un torrent i damunt el triangle d'una muntanya
    # (sense coves: just al mig del Torrent de Pareis hi ha l'entrada d'un avenc, que té prioritat en clicar)
    pg.evaluate("mapa.closePopup(); canviaCapa('torrent', true); canviaCapa('muntanya', true); canviaCapa('comarques', false);"
                "canviaCapa('cova', false)")
    lon, lat = pg.evaluate("""(() => { const g = DADES.torrents.features.find(f => f.properties.nom === 'Torrent de Pareis').geometry;
        const parts = g.type === 'MultiLineString' ? g.coordinates : [g.coordinates]; const l = parts[0];
        return l[Math.floor(l.length / 2)]; })()""")
    ves(pg, lat, lon, 14)
    f = clica(pg, lat, lon)
    c.comprova(bool(f) and f.startswith("TORRENT | Torrent de Pareis"), "clic a la línia d'un torrent", f and f[:60])
    lon, lat = coords(pg, "Puig de Massanella", "cims")
    pg.evaluate("mapa.closePopup()")
    ves(pg, lat, lon, 12)
    f = clica(pg, lat, lon)
    c.comprova(bool(f) and f.startswith("MUNTANYA | Puig de Massanella") and "1.365 m" in f, "clic a una muntanya", f and f[:70])

    # Embassaments i fars
    lon, lat = pg.evaluate("DADES.embassaments_et.features.find(f => f.properties.nom === 'Embassament de Cúber').geometry.coordinates")
    pg.evaluate("mapa.closePopup()")
    ves(pg, lat - 0.002, lon, 14)
    f = clica(pg, lat - 0.002, lon)
    c.comprova(bool(f) and f.startswith("EMBASSAMENT | Embassament de Cúber"), "clic a un embassament", f and f[:60])
    lon, lat = coords(pg, "Far de Formentor", "fars")
    pg.evaluate("mapa.closePopup()")
    ves(pg, lat, lon, 13)
    f = clica(pg, lat, lon)
    c.comprova(bool(f) and f.startswith("FAR | Far de Formentor"), "clic a un far", f and f[:50])

    # Platja: clic damunt el polígon de sorra (la capa de platges té el polígon i el punt d'etiqueta)
    lon, lat = pg.evaluate("""(() => { const id = DADES.platges_et.features.find(f => f.properties.nom === 'Platja des Trenc').properties.id;
        const g = DADES.platges.features.find(f => f.properties.id === id).geometry;
        const anell = g.coordinates[0][0]; return anell[Math.floor(anell.length / 3)]; })()""")
    pg.evaluate("mapa.closePopup()")
    ves(pg, lat, lon, 16)
    f = clica(pg, lat, lon)
    c.comprova(bool(f) and f.startswith("PLATJA | Platja des Trenc"), "clic a la sorra d'una platja", f and f[:50])

    # Patrimoni: clic a la icona d'un castell
    lon, lat = coords(pg, "Castell de Bellver", "patrimoni")
    pg.evaluate("mapa.closePopup()")
    ves(pg, lat, lon, 14)
    f = clica(pg, lat, lon)
    c.comprova(bool(f) and f.startswith("CASTELL | Castell de Bellver"), "clic a un castell", f and f[:50])

    # Coves: clic a la icona d'una cova turística
    lon, lat = coords(pg, "Coves del Drach", "coves")
    pg.evaluate("mapa.closePopup(); canviaCapa('cova', true)")
    ves(pg, lat, lon, 14)
    f = clica(pg, lat, lon)
    c.comprova(bool(f) and f.startswith("COVA TURÍSTICA | Coves del Drach"), "clic a una cova", f and f[:50])

    # Rutes: clic damunt la línia del Camí de Cavalls (sense els punts de la costa, que hi tenen prioritat)
    lon, lat = pg.evaluate("""(() => { const g = DADES.rutes.features.find(f => f.properties.ref === 'GR 223').geometry;
        const l = g.coordinates[0]; return l[Math.floor(l.length / 3)]; })()""")
    pg.evaluate("mapa.closePopup(); ['platja', 'cap', 'far', 'jaciment', 'torre', 'cova', 'possessio', 'illes']"
                ".forEach(id => canviaCapa(id, false))")
    ves(pg, lat, lon, 14)
    f = clica(pg, lat, lon)
    c.comprova(bool(f) and f.startswith("SENDER DE GRAN RECORREGUT · GR 223 | Camí de Cavalls"), "clic a una ruta", f and f[:60])

    # Transport: clic damunt la via del tren (T3, entre Petra i Manacor)
    lon, lat = pg.evaluate("""(() => { const g = DADES.linies.features.find(f => f.properties.nom === 'T3 · Palma – Manacor').geometry;
        const l = g.coordinates.reduce((a, b) => b.length > a.length ? b : a); return l[Math.floor(l.length * 0.85)]; })()""")
    pg.evaluate("mapa.closePopup(); ['torrent', 'termes', 'possessio', 'jaciment', 'coll', 'cova'].forEach(id => canviaCapa(id, false))")
    ves(pg, lat, lon, 14)
    f = clica(pg, lat, lon)
    c.comprova(bool(f) and f.startswith("TREN | T3 · Palma – Manacor"), "clic a la via del tren", f and f[:50])

    # Espais protegits: clic al fons (sense els noms, que també obririen la fitxa). Una reserva natural dins un parc
    # natural: guanya la petita. A la mar, una reserva marina.
    pg.evaluate("""mapa.closePopup(); ['platja', 'torrent', 'muntanya', 'termes', 'far', 'cap', 'illes'].forEach(id => canviaCapa(id, false));
        ['text-espai-terra', 'text-espai-terra-petit', 'text-espai-mar', 'text-espai-mar-petit']
          .forEach(id => glDades.setLayoutProperty(id, 'visibility', 'none'));""")
    lloc = "n => DADES.espais_et.features.find(f => f.properties.nom === n).geometry.coordinates"
    for nom, esperat, z in (("Reserva Natural de Cap Farrutx", "RESERVA NATURAL | Reserva Natural de Cap Farrutx", 13),
                            ("Parc Natural de la Península de Llevant", "PARC NATURAL | Parc Natural de la Península de Llevant", 12),
                            ("Reserva Marina de la Badia de Palma", "RESERVA MARINA | Reserva Marina de la Badia de Palma", 13)):
        lon, lat = pg.evaluate(lloc, nom)
        pg.evaluate("mapa.closePopup()")
        ves(pg, lat, lon, z)
        x, y = pantalla(pg, lat, lon)
        pg.mouse.move(x, y)
        pg.wait_for_timeout(300)
        ressaltat = pg.evaluate("ressaltat && ressaltat.source + ':' + ressaltat.id")
        f = clica(pg, lat, lon)
        c.comprova(bool(f) and f.startswith(esperat) and (ressaltat or "").startswith("espais:"),
                   f"clic dins «{nom}» (i es ressalta)", f"{f and f[:60]} · {ressaltat}")
    b.close()
c.acaba()

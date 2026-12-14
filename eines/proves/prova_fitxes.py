"""Fitxes amb la Viquipèdia (etapa 9): un cas de cada tipus, en els tres idiomes, sense article i sense connexió."""
import json
import re

from playwright.sync_api import sync_playwright

from comu_proves import ARGS_GL, ARREL, CAPT, URL, Comprovacions, espera_mapa, obre

wiki = json.loads((ARREL / "dades" / "wiki.json").read_text(encoding="utf-8"))
nuclis = json.loads((ARREL / "dades" / "nuclis.json").read_text(encoding="utf-8"))
SENSE = next(n["nom"] for n in nuclis if n["categoria"] == "Llogaret" and not wiki.get(n["id"]) and n["illa"] == "Mallorca")

JS = """() => { const fs = document.querySelectorAll('.leaflet-popup .fitxa'); const f = fs[fs.length - 1];
  if (!f) return null; const q = s => f.querySelector(s);
  return { cat: q('.fitxa-cat') && q('.fitxa-cat').textContent, nom: q('h3') && q('h3').textContent,
    lloc: q('.fitxa-lloc') && q('.fitxa-lloc').textContent,
    dades: [...f.querySelectorAll('.fitxa-dades dt')].map(dt => dt.textContent + ': ' + dt.nextElementSibling.textContent).join(' · '),
    imatge: !!q('.fitxa-img'), resum: !!q('.fitxa-resum'), avis: q('.fitxa-avis') && q('.fitxa-avis').textContent,
    boto: q('.fitxa-boto') && q('.fitxa-boto').href, sense: !!q('.fitxa-sense'), error: !!q('.fitxa-error'),
    simbols: f.querySelectorAll('.fitxa-simbols img').length }; }"""

# (nom|categoria, què s'espera)
CASOS = [
    ("Inca", lambda r: r["resum"] and r["imatge"] and "ca.wikipedia.org/wiki/Inca" in r["boto"] and not r["avis"]),
    ("Sant Francesc de s'Estany", lambda r: r["resum"] and "en.wikipedia.org" in r["boto"] and "anglès" in (r["avis"] or "")),
    ("Cala Serena", lambda r: r["resum"] and "es.wikipedia.org" in r["boto"] and "castellà" in (r["avis"] or "")),
    (SENSE, lambda r: r["sense"] and not r["boto"]),
    ("Sencelles|Municipi", lambda r: "Població" in r["dades"] and "Superfície" in r["dades"] and r["resum"]),
    ("Es Raiguer", lambda r: r["cat"] == "Comarca" and "Municipis: 13" in r["dades"] and "El_Raiguer" in r["boto"]),
    ("es Vedrà", lambda r: r["cat"].startswith("Illot") and "61 ha" in r["dades"] and r["lloc"] == "Terme de Sant Josep de sa Talaia"),
    ("sa Dragonera", lambda r: r["lloc"] == "Terme d'Andratx"),
    ("ses Margalides", lambda r: "m²" in r["dades"]),
    ("Sant Josep de sa Talaia", lambda r: "en.wikipedia.org" in r["boto"]),
    ("Puig Major", lambda r: r["cat"] == "Muntanya" and "Altitud: 1.436 m" in r["dades"] and "Puig_Major" in r["boto"]),
    ("Torrent de Pareis", lambda r: r["cat"] == "Torrent" and "Longitud" in r["dades"] and "Torrent_de_Pareis" in r["boto"]),
    ("Embassament de Cúber", lambda r: r["cat"] == "Embassament" and "Superfície: 53 ha" in r["dades"]
                                       and "Embassament_de_C" in r["boto"]),
    ("Far de Formentor", lambda r: r["cat"] == "Far" and "Far_de_Formentor" in r["boto"] and r["imatge"]),
    ("Far de n'Ensiola", lambda r: r["cat"] == "Far" and r["lloc"] == "Palma · Cabrera"),
    ("Cala Macarella", lambda r: r["cat"] == "Cala" and "Platja: sí" in r["dades"] and r["boto"]),
    ("Platja des Trenc", lambda r: r["cat"] == "Platja" and r["boto"]),
    ("Platja del Mago", lambda r: r["cat"] == "Platja" and r["nom"] == "Platja del Mago"),
    ("Badia de Palma", lambda r: r["cat"] == "Badia" and "Badia_de_Palma" in (r["boto"] or "")),
    ("sa Riera", lambda r: r["cat"] == "Torrent" and "Torrent_de_la_Riera" in r["boto"] and "Palma" in r["lloc"]),
    # Espais protegits (etapa 16): la categoria és la figura; superfície terrestre i marina; norma amb enllaç
    ("Parc Nacional Maritimoterrestre de l'Arxipèlag de Cabrera",
     lambda r: r["cat"] == "Parc nacional" and "Superfície terrestre: 13,1 km²" in r["dades"]
     and "Superfície marina: 894,9 km²" in r["dades"] and "Arxip" in (r["boto"] or "") and "Cabrera" in r["lloc"]),
    ("Parc Natural de sa Dragonera", lambda r: r["cat"] == "Parc natural" and "wiki/Dragonera" in (r["boto"] or "")
     and r["lloc"] == "Andratx · Mallorca"),
    # Patrimoni (etapa 17): figura, protecció, l'altre nom i la foto de Commons si no hi ha article
    ("Castell de Bellver", lambda r: r["cat"] == "Castell" and "Castell_de_Bellver" in (r["boto"] or "") and r["imatge"]),
    ("Naveta des Tudons", lambda r: r["cat"] == "Naveta" and "Protecció: Bé d'interès cultural" in r["dades"] and r["resum"]),
    ("Talaiot de Son Massot", lambda r: r["cat"] == "Talaiot" and "També: sa Barraca de l'Amo" in r["dades"] and r["sense"]),
    ("Conjunt prehistòric del Puig d'en Canals", lambda r: r["cat"] == "Poblat" and r["sense"] and r["imatge"]),
    # Santuaris i coves (etapa 18)
    ("Santuari de Lluc", lambda r: r["cat"] == "Santuari" and "Escorca" in r["lloc"] and r["resum"] and r["boto"]),
    ("Coves del Drach", lambda r: r["cat"] == "Cova turística" and "Manacor" in r["lloc"] and r["resum"]
                                  and "Coves_del_Drac" in (r["boto"] or "")),
    # Població dels nuclis i escut del municipi (etapa 21)
    ("Pina", lambda r: r["cat"] == "Poble" and re.search(r"Població: [\d.]+ hab\. \(20\d\d\)", r["dades"])),
    ("Sóller|Municipi", lambda r: r["simbols"] >= 1 and "Població" in r["dades"]),
    # Rutes i possessions (etapa 19)
    ("Camí de Cavalls", lambda r: r["cat"] == "Sender de gran recorregut · GR 223" and "Longitud: 185 km" in r["dades"]
                                  and "Menorca" in r["lloc"] and "Cam%C3%AD_de_Cavalls" in (r["boto"] or "")),
    ("Ruta de Pedra en Sec", lambda r: "Etapes: 8" in r["dades"] and r["resum"]),
    ("Raixa", lambda r: r["cat"] == "Possessió" and "Bunyola" in r["lloc"] and r["resum"]),
    # Miradors, colls i transport (etapa 20)
    ("Port de Palma", lambda r: r["cat"] == "Port" and "Barcelona – Palma" in r["dades"] and r["resum"]),
    ("Aeroport de Menorca", lambda r: r["cat"] == "Aeroport" and "Codi IATA: MAH" in r["dades"] and r["resum"]),
    ("Coll de Sóller", lambda r: r["cat"] == "Coll" and "Altitud: 497 m" in r["dades"]),
    ("T1 · Palma – Inca", lambda r: r["cat"] == "Tren" and "Longitud" in r["dades"] and r["sense"]),  # sense l'article de la T2
    ("Reserva Marina de les Illes del Ponent de Mallorca, el Toro, les Malgrats i el Sec",
     lambda r: r["cat"] == "Reserva marina" and "Norma: Decret 26/2025" in r["dades"] and "Zones:" in r["dades"] and r["sense"]),
]


def tria(pg, nom):
    nom, _, cat = nom.partition("|")
    if pg.evaluate("document.body.classList.contains('llegenda-tancada')"):
        pg.click("#obre-llegenda")
        pg.wait_for_timeout(300)
    pg.fill("#cerca", nom)
    pg.wait_for_timeout(150)
    idx = pg.evaluate("([n, c]) => resultatsActuals.findIndex(e => e.p.nom === n && (!c || e.cat === c))", [nom, cat])
    pg.evaluate("i => vesA(resultatsActuals[i])", max(idx, 0))
    # S'espera l'estat final de la zona de la Viquipèdia (resum, «sense article» o missatge d'error) de la fitxa
    # d'AQUEST lloc: la fitxa anterior es queda uns 200 ms a la pàgina mentre s'esvaeix i no ha de comptar.
    pg.wait_for_function("""n => [...document.querySelectorAll('.leaflet-popup .fitxa')].some(f =>
        f.querySelector('h3').textContent === n && f.querySelector('.fitxa-resum, .fitxa-sense, .fitxa-error'))""",
                         arg=nom, timeout=25000)
    pg.wait_for_timeout(1200)


c = Comprovacions()
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", args=ARGS_GL)
    pg = c.escolta(obre(b))
    pg.goto(URL)
    espera_mapa(pg)
    for nom, esperat in CASOS:
        tria(pg, nom)
        r = pg.evaluate(JS)
        c.comprova(bool(r) and bool(esperat(r)), nom.split("|")[0], {k: v for k, v in r.items() if v} if r else None)
    pg.screenshot(path=str(CAPT / "fitxa_exemple.png"))

    print("== Sense connexió amb la Viquipèdia")
    pg.route("**/*.wikipedia.org/api/**", lambda route: route.abort())
    pg.evaluate("resums.clear()")
    tria(pg, "Alaró")
    r = pg.evaluate(JS)
    c.comprova(r["error"] and "ca.wikipedia.org/wiki/Alar" in (r["boto"] or ""), "missatge d'error + enllaç directe")

    print("== Mòbil")
    m = c.escolta(obre(b, 400, 820))
    m.goto(URL)
    espera_mapa(m)
    tria(m, "Valldemossa")
    m.screenshot(path=str(CAPT / "fitxa_mobil.png"))
    c.comprova(m.evaluate("document.scrollingElement.scrollLeft === 0 && document.body.scrollLeft === 0"),
               "la pàgina no s'ha desplaçat")
    c.comprova(m.evaluate("""() => { const r = document.querySelector('.leaflet-popup').getBoundingClientRect();
        return r.left >= 0 && r.right <= innerWidth && r.top >= 0; }"""), "la fitxa cap dins la pantalla")
    b.close()
c.acaba()

"""Revisió de totes les capes: caselles, fitxes, cercador i clic, amb mostres de cada col·lecció i categoria.

Comprova, per a cada capa de la llegenda i cada col·lecció de dades:
  1. que les capes de MapLibre existeixen i que la casella les encén i les apaga
  2. que el compte de la llegenda és un nombre
  3. que la fitxa de mostres de cada categoria no té textos buits («undefined», «null», «NaN»…)
  4. que el cercador troba les mostres pel nom, i que en triar-ne una s'obre la seva fitxa
  5. que, amb totes les capes enceses, cada capa de punts té elements que es poden clicar al seu lloc
  6. que no hi ha errors ni avisos de MapLibre a la consola mentre es recorren les illes
(La Viquipèdia queda tallada: aquí no es comprova el resum, que ja ho fa prova_fitxes.py.)
"""
import re

from playwright.sync_api import sync_playwright

from comu_proves import ARGS_GL, URL, Comprovacions, espera_mapa, obre, ves

COL·LECCIONS = None  # (es llegeix de la pàgina)
MOSTRES_PER_CATEGORIA = 2
MOSTRES_CERCADOR = 4

c = Comprovacions()
avisos = []
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", args=ARGS_GL)
    pg = c.escolta(obre(b))
    pg.on("console", lambda m: avisos.append(f"{m.type}: {m.text[:160]}") if m.type in ("warning", "error") else None)
    pg.route("**/*.wikipedia.org/api/**", lambda route: route.abort())
    pg.route("**/commons.wikimedia.org/**", lambda route: route.abort())
    pg.goto(URL)
    espera_mapa(pg)

    print("== 1-2. Capes de la llegenda")
    r = pg.evaluate("""() => {
      const res = [];
      for (const g of GRUPS_CAPES) for (const cp of g.capes) {
        const falten = cp.gl.filter(id => !glDades.getLayer(id));
        const n = cp.compte(DADES);
        const abans = estatCapes[cp.id];
        canviaCapa(cp.id, false);
        const apagades = cp.gl.every(id => !glDades.getLayer(id) || glDades.getLayoutProperty(id, 'visibility') === 'none');
        canviaCapa(cp.id, true);
        const enceses = cp.gl.every(id => !glDades.getLayer(id) || glDades.getLayoutProperty(id, 'visibility') === 'visible');
        canviaCapa(cp.id, abans);
        res.push({ grup: g.titol, id: cp.id, falten, n, apagades, enceses });
      }
      return res;
    }""")
    for x in r:
        ok = not x["falten"] and isinstance(x["n"], int) and x["n"] > 0 and x["apagades"] and x["enceses"]
        if not ok:
            c.comprova(False, f"capa «{x['id']}» ({x['grup']})", x)
    c.comprova(all(not x["falten"] for x in r), f"les {sum(len(x['falten']) == 0 for x in r)} capes de la llegenda existeixen")
    c.comprova(all(x["apagades"] and x["enceses"] for x in r), "cada casella apaga i encén les seves capes")
    c.comprova(all(isinstance(x["n"], int) and x["n"] > 0 for x in r), "tots els comptes de la llegenda són nombres > 0",
               ", ".join(f"{x['id']} {x['n']}" for x in r))

    print("== 3. Fitxes de mostra de cada categoria")
    mostres = pg.evaluate("""(n) => {
      const cols = ["nuclis", "barris", "municipis", "comarques", "illes_et", "cims", "torrents", "embassaments", "fars",
                    "platges_et", "badies", "caps", "espais_et", "patrimoni", "coves", "rutes", "miradors", "colls",
                    "transport", "linies"];
      const res = [];
      for (const col of cols) {
        const per = new Map();
        for (const f of DADES[col].features) {
          const k = (f.properties.cat || "") + "|" + (f.properties.fig || "");
          if (!per.has(k)) per.set(k, []);
          per.get(k).push(f);
        }
        for (const [k, fs] of per) {
          for (let i = 0; i < Math.min(n, fs.length); i++) {
            const f = fs[Math.floor(i * fs.length / n)];
            const pp = f.properties;
            let ll = pp.lat != null ? [pp.lat, pp.lon] : null;
            if (!ll) { let c = f.geometry.coordinates; while (Array.isArray(c[0])) c = c[0]; ll = [c[1], c[0]]; }
            res.push({ col, k, id: pp.id, nom: pp.nom, ll });
          }
        }
      }
      return res;
    }""", MOSTRES_PER_CATEGORIA)
    dolentes = []
    for m in mostres:
        t = pg.evaluate("""([id, ll]) => {
          const f = cercaElement(id); obreFitxa(f, L.latLng(ll[0], ll[1]));
          const totes = document.querySelectorAll('.leaflet-popup .fitxa');  // l'anterior s'esvaeix encara uns 200 ms
          const e = totes[totes.length - 1];
          return e ? { text: e.innerText, cat: e.querySelector('.fitxa-cat').textContent, h3: e.querySelector('h3').textContent } : null;
        }""", [m["id"], m["ll"]])
        mal = (not t or re.search(r"undefined|\bnull\b|\bNaN\b|\[object", t["text"]) or not t["cat"].strip()
               or t["h3"] != m["nom"])
        if mal:
            dolentes.append(f"{m['col']} {m['k']} «{m['nom']}»: {t and t['text'][:120]!r}")
    pg.evaluate("mapa.closePopup()")
    c.comprova(not dolentes, f"{len(mostres)} fitxes de mostra ({len({m['col'] + m['k'] for m in mostres})} categories) "
               "sense textos buits", dolentes[:6])

    print("== 4. Cercador")
    falten = pg.evaluate("""(n) => {
      const cols = ["nuclis", "barris", "municipis", "comarques", "illes_et", "cims", "torrents", "embassaments", "fars",
                    "platges_et", "badies", "caps", "espais_et", "patrimoni", "coves", "rutes", "miradors", "colls",
                    "transport", "linies"];
      const falten = [];
      let total = 0;
      for (const col of cols) {
        const fs = DADES[col].features;
        for (let i = 0; i < Math.min(n, fs.length); i++) {
          const pp = fs[Math.floor(i * fs.length / n)].properties;
          total++;
          const r = cerca(pp.nom);
          if (!r.some(e => e.p.id === pp.id || e.p.nom === pp.nom)) falten.push(col + ": " + pp.nom);
        }
      }
      return { falten, total };
    }""", MOSTRES_CERCADOR)
    c.comprova(not falten["falten"], f"el cercador troba les {falten['total']} mostres pel nom", falten["falten"][:8])
    # Triar un resultat de cada col·lecció: s'hi va i s'obre la seva fitxa (prova vesA amb punts, línies i polígons)
    obertes, errors_vesa = 0, []
    for col in ("nuclis", "municipis", "comarques", "illes_et", "cims", "torrents", "embassaments", "platges_et",
                "espais_et", "patrimoni", "coves", "rutes", "miradors", "colls", "transport", "linies"):
        nom = pg.evaluate("c => DADES[c].features[Math.floor(DADES[c].features.length / 3)].properties.nom", col)
        idx = pg.evaluate("""([c, n]) => { resultatsActuals = cerca(n);
            const id = DADES[c].features[Math.floor(DADES[c].features.length / 3)].properties.id;
            return resultatsActuals.findIndex(e => e.p.id === id); }""", [col, nom])
        if idx < 0:
            errors_vesa.append(f"{col}: «{nom}» no surt al cercador")
            continue
        try:
            pg.evaluate("i => vesA(resultatsActuals[i])", idx)
            pg.wait_for_function("""n => [...document.querySelectorAll('.leaflet-popup .fitxa h3')].some(h => h.textContent === n)""",
                                 arg=nom, timeout=8000)
            obertes += 1
        except Exception as e:  # noqa: BLE001
            errors_vesa.append(f"{col}: «{nom}» → {str(e)[:100]}")
    c.comprova(not errors_vesa, f"triar un resultat obre la fitxa ({obertes} col·leccions)", errors_vesa)

    print("== 5. Clic a cada capa de punts (totes enceses, zoom 15)")
    pg.evaluate("mapa.closePopup(); totesLesCapes(true)")
    capes_punts = pg.evaluate("""() => INTERACTIUS.filter(id => id.startsWith('nucli-'))""")
    resultat = {}
    for capa in capes_punts:
        mostra = pg.evaluate("""(capa) => {
          const l = glDades.getLayer(capa); if (!l) return [];
          // Els elements que van a aquesta capa: la mateixa condició que el filtre de la capa
          const id = capa.replace('nucli-', '');
          const cat = CATEGORIES.find(c => c.id === id || (id === 'cova-petita' && c.id === 'cova'));
          const dins = x => {
            const pp = x.properties;
            if (id === 'cova') return pp.gran === true;
            if (id === 'cova-petita') return pp.gran === false;
            if (id === 'port') return pp.cat === 'Port' && pp.fig !== 'Port esportiu';
            if (id === 'esportiu') return pp.fig === 'Port esportiu';
            return !cat.cat || pp.cat === cat.cat;
          };
          const fs = DADES[l.source].features.filter(x => x.geometry.type === 'Point' && dins(x));
          return [0.17, 0.41, 0.63, 0.87].map(t => fs[Math.floor(t * fs.length)]).filter(Boolean)
            .map(x => ({ id: x.properties.id, ll: [x.geometry.coordinates[1], x.geometry.coordinates[0]] }));
        }""", capa)
        clicables = vistes = 0
        for m in mostra:
            ves(pg, m["ll"][0], m["ll"][1], 15)
            r = pg.evaluate("""([capa, id, ll]) => {
              const pt = glDades.project([ll[1], ll[0]]);
              const a = glDades.queryRenderedFeatures([[pt.x - 6, pt.y - 6], [pt.x + 6, pt.y + 6]], { layers: [capa] });
              if (!a.some(f => f.properties.id === id)) return 'no-es-veu';
              const e = elementA(L.latLng(ll[0], ll[1]));
              return e && e.properties.id === id ? 'ok' : 'tapat:' + (e ? e.layer.id : '-');
            }""", [capa, m["id"], m["ll"]])
            if r != "no-es-veu":
                vistes += 1
            if r == "ok":
                clicables += 1
        resultat[capa] = (clicables, vistes, len(mostra))
    sense = [k for k, (cl, vi, n) in resultat.items() if n and cl == 0]
    c.comprova(not sense, f"cada capa de punts té elements clicables ({len(resultat)} capes)",
               " · ".join(f"{k.removeprefix('nucli-')} {cl}/{vi}" for k, (cl, vi, n) in resultat.items()))

    print("== 6. Recorregut per les illes amb totes les capes (consola)")
    avisos.clear()
    for lat, lon, z in ((39.6, 2.9, 9), (39.7, 2.75, 12), (39.57, 2.65, 14), (39.95, 4.05, 11), (39.89, 4.26, 14),
                        (38.98, 1.43, 11), (38.91, 1.44, 14), (38.70, 1.45, 12), (39.15, 2.94, 13)):
        ves(pg, lat, lon, z)
        pg.wait_for_timeout(400)
    propis = [a for a in avisos if "wikipedia" not in a and "commons" not in a and "ERR_FAILED" not in a]
    c.comprova(not propis, "sense errors ni avisos a la consola", propis[:6])
    b.close()
c.acaba()

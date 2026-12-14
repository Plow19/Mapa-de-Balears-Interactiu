# Etapes del projecte — Mapa interactiu de les Illes Balears

Checklist de feina. Els detalls tècnics (URLs, consultes, xifres) són a [PLA.md](PLA.md); les referències `§` hi apunten.
Marca cada casella amb `[x]` quan estigui feta.

**Resum**

| Etapa | Nom | Estat |
|---|---|---|
| 0 | Investigació i planificació | ✅ Feta |
| 1 | Preparació de l'entorn | ✅ Feta |
| 2 | Descàrrega de dades d'OpenStreetMap | ✅ Feta |
| 3 | Neteja de dades | ✅ Feta |
| 4 | Geometries: municipis, comarques i illes | ✅ Feta |
| 5 | Enllaços a la Viquipèdia (ca → es → en) | ✅ Feta |
| 6 | Mapa base i esquelet HTML | ✅ Feta |
| 7 | Capes de dades al mapa | ✅ Feta |
| 8 | Llegenda | ✅ Feta |
| 9 | Popups de la Viquipèdia | ✅ Feta |
| 10 | Construcció del fitxer únic | ✅ Feta |
| 11 | Proves i repàs final | ✅ Feta |
| — | Revisió exhaustiva | ✅ Feta |
| 13 | Muntanyes, turons i torrents | ✅ Feta |
| 14 | Embassaments i fars | ✅ Feta |
| — | Revisió profunda (etapes 0–14) | ✅ Feta |
| 15 | Platges i cales, badies, caps i puntes | ✅ Feta |
| 16 | Espais protegits: espais naturals (terrestres i marins) i reserves marines | ✅ Feta |
| 17 | Patrimoni: talaiots, navetes i jaciments; castells; torres de defensa | ✅ Feta |
| 18 | Santuaris, monestirs i ermites; coves i avencs | ✅ Feta |
| 19 | Rutes de senderisme (GR) i possessions | ✅ Feta |
| 20 | Miradors i colls; transport (tren, ports, aeroports) | ✅ Feta |
| — | Revisió funcional (etapes 0–20) | ✅ Feta |
| 21 | Població dels nuclis; escut i bandera dels municipis | ✅ Feta |
| 12 | Publicació (opcional) | ⬜ |

---

## Etapa 0 — Investigació i planificació ✅

- [x] Analitzar els mapes d'exemple (turismomallorca, mapgenie, witcher3map, quartermaester)
- [x] Triar la tecnologia: Leaflet
- [x] Decidir l'estil: realista, amb dos mapes base (relleu i clar)
- [x] Decidir les capes: ciutats, viles, pobles, llogarets, termes, comarques, illes i illots
- [x] Decidir l'idioma de la Viquipèdia: ca → es → en
- [x] Decidir el comportament del clic: popup
- [x] Comprovar les fonts de dades i els servidors de rajoles
- [x] Definir les comarques (6 a Mallorca + Menorca, Eivissa, Formentera)
- [x] Revisar la llista d'illots (consulta per bbox + consulta complementària)
- [x] Crear [PLA.md](PLA.md) i aquest ETAPES.md

## Etapa 1 — Preparació de l'entorn

- [x] Crear les carpetes `font/`, `eines/` i `dades/` (§9)
- [x] Instal·lar `shapely` (`pip install shapely`) i comprovar que s'importa → shapely 2.2.0, Python 3.14.7
- [x] Crear `eines/comu.py` amb funcions compartides:
  - [x] Petició HTTP amb `User-Agent` propi (sense correu)
  - [x] Reintents amb espera creixent i servidor Overpass alternatiu (`overpass.kumi.systems`)
  - [x] Llegir i escriure JSON en UTF-8 (Windows usa cp1252 per defecte!) + consola en UTF-8
  - [x] Extra: `api_wikidata`, `api_viquipedia`, `per_lots` (de 50 en 50) i les constants `BBOX` i camins
- [x] ~~(Opcional) Inicialitzar git~~. Descartat per l'usuari.

**Fet quan:** les carpetes existeixen i `python -c "import shapely"` funciona.
**Prova:** `python eines/comu.py` comprova Overpass, Wikidata, la Viquipèdia i el JSON UTF-8. ✅ Passa (2026-11-11).

## Etapa 2 — Descàrrega de dades d'OpenStreetMap

Script: `eines/1_descarrega_osm.py` → desa les respostes en brut a `dades/osm_*.json`

- [x] Nuclis de població: `place=city|town|village|hamlet` (§6.1) → **384** (1 ciutat, 16 viles, 172 pobles, 195 llogarets). Tots tenen nom, 348 amb `name:ca`, 146 amb wikidata
- [x] Termes municipals: `admin_level=8` amb `out geom` (§6.2) → **67**, tots amb `name:ca`, wikidata i wikipedia (3,6 MB)
- [x] Illes i illots, consulta principal **per bbox** amb `out geom` (§6.4) → **399** (15 illes, 384 illots). 196 amb nom, 46 amb wikidata (3,4 MB)
- [x] Illots, consulta complementària: `coastline`/`bare_rock` amb nom sense `place` (§6.4) → **18**
- [x] Barris i suburbis (afegit després de la revisió): `suburb|quarter|neighbourhood` → **511**, a `osm_barris.json`
- [x] Mostrar per pantalla un resum de quantitats i comparar-lo amb els valors esperats (avisa si es desvia > 10 %)
- [x] Guardar la data de descàrrega a `dades/osm_metadades.json` (data, `timestamp_osm_base` i consulta). Dades OSM del 2026-11-11

**Fet quan:** hi ha els 4 fitxers a `dades/` i les xifres quadren amb les esperades. ✅

> ⚠️ Lliçó apresa: a Overpass, `out tags geom` **no** dona la geometria de les relacions. S'ha d'usar `out geom` (ja corregit a l'script).
> L'script no torna a baixar els fitxers que ja existeixen; per refrescar-los: `python eines/1_descarrega_osm.py --força`.

## Etapa 3 — Neteja de dades ✅

Scripts:
- `eines/2_neteja.py` (neteja)
- `eines/territori.py` (taules municipi → illa/comarca, normalització de noms, geometria)
- `eines/revisa_osm.py` (revisió prèvia; només llegeix)

Sortida: `dades/nuclis.json` (383) · `dades/barris.json` (81) · `dades/barris_candidats.json` (415) · `dades/illes.json` (196)

**Nuclis**
- [x] Nom: `name:ca` si n'hi ha; si no, `name`
- [x] Normalització de la toponímia (`normalitza_nom`):
  - Article en minúscula a l'inici i enmig del nom: `Sa Canal` → `sa Canal`, `Sant Vicent de Sa Cala` → `Sant Vicent de sa Cala`
  - `Ca'n` → `Can`: `Can Picafort`
  - Majúscula després de l'apòstrof: `s'Illot`
  - Correccions puntuals a `CORRECCIONS`
- [x] Categoria per cap de municipi (`admin_centre`): **Ciutat 1 · Vila 66 · Poble 121 · Llogaret 195**
- [x] Descartat el node genèric «Marratxí»: té el mateix wikidata que el municipi i el cap és sa Cabaneta
- [x] Assignats el **municipi**, la **comarca** i l'**illa** a cada nucli. Cap queda sense assignar. Per illa: Mallorca 224 · Eivissa 88 · Menorca 56 · Formentera 15
- [x] Noms repetits que són llocs diferents (ses Salines ×3, Son Negre, Son Bieló, Son Carrió): es mantenen tots. Al popup es mostrarà el municipi
- [x] «George Sand», «Petersberg», «Stella Maris», «Urbanització Porroig»… són urbanitzacions reals i es mantenen
- Nota: Portocristo, s'Arenal de Llucmajor, Sant Francesc de Formentera i ses Illetes es diuen així a OSM

**Barris** (capa pròpia, desactivada per defecte)
- [x] Segurs: tots els `suburb` + els `quarter`/`neighbourhood` amb wikidata → **81** (63 a Palma). Duplicats i barris que ja són nuclis, fora
- [x] Candidats: 415 `quarter`/`neighbourhood` sense wikidata → `barris_candidats.json`. **A l'etapa 5 només hi entren els que tenen article** (així entren Llucmaçanes i Arenal d'en Castell)
- Establiments, Son Sardina, Sant Jordi, sa Casa Blanca i Gènova ja són `village` → surten a «Pobles» (municipi de Palma)

**Illes i illots**
- [x] Descartats: 203 sense nom, el Consell de Formentera (Q8349974), 2 trams de costa oberts i «Sector Calvià»
- [x] Duplicats ajuntats (14): Esculls d'en Ramon, Esculls d'en Marçal, na Bosc, Menorca (node), sa Gorra, Escull de sa Conillera, Illa des Conills… Criteri: mateix nom i (< 1 km o dins el polígon de l'altre). Preferència: polígon > punt, amb wikidata
- [x] Resultat: **196** = 4 illes grans + 7 illes (Cabrera, sa Dragonera, s'Espalmador, Illa des Conills, sa Conillera, Tagomago, Illa des Bosc) + 185 illots
- [x] Normalitzats 26 noms (`Es Pantaleu` → `es Pantaleu`, `S'illot Pla` → `s'Illot Pla`…). Correccions: `Isla d'es Porros` → `Illot des Porros`, `Escuil Petitt` → `Escull Petit`
- [x] Cada illot té el municipi més proper (fins a 15 km) i l'illa gran del costat (`prop_de`)
- [x] Geometria GeoJSON guardada (sense simplificar). Només 7 illots són un punt sense polígon
- [x] Comprovat: ses Margalides, Illa Espartar, es Vedrà, Cabrera, sa Dragonera, Tagomago, s'Espalmador, Formentera i Menorca hi són **una sola vegada**
- [x] Els 3 «Porros» són illots diferents (Can Picafort, Sanitja, costa nord de Menorca)

**Municipis** (revisats)
- [x] 67 polígons vàlids, sense solapaments. Superfície total 4.967 km² (oficial ≈ 4.992)
- [x] Els 53 noms de la taula de comarques de Mallorca coincideixen amb OSM; els 14 de les altres illes, també (`territori.py`)
- [x] Tots tenen `wikipedia=ca:`

**Decisions de l'usuari (2026-11-11)**
- [x] Categories per caps de municipi (Ciutat = Palma, Vila = cap de municipi, Poble, Llogaret). Casos especials: Marratxí → sa Cabaneta · Escorca → Lluc · Ciutadella → Ciutadella de Menorca · Formentera → Sant Francesc de Formentera
- [x] Barris en una capa pròpia, desactivada per defecte

**Fet quan:** `dades/nuclis.json` i la llista neta d'illes no tenen duplicats ni elements sense nom. ✅ (l'script ho comprova i surt amb error si no és així)

## Etapa 4 — Geometries: municipis, comarques i illes ✅

Script: `eines/3_geometries.py` (tarda ~5 s)

Sortida: `dades/municipis.geojson` (327 KB) · `dades/comarques.geojson` (223 KB) · `dades/illes.geojson` (170 KB) · **total 719 KB** · `dades/previsualitzacio_geometries.png`

- [x] Muntar els polígons dels 67 municipis a partir de `out geom` (multipolígons, forats)
- [x] Simplificar **topològicament** (tolerància 0,00025° ≈ 25 m) i arrodonir les coordenades a 5 decimals (≈ 1 m)
  - Les vores es tallen en arcs a cada cruïlla. Cada arc se simplifica una sola vegada i després es tornen a formar els polígons. Així els veïns comparteixen exactament la mateixa línia: **0 m² de solapaments, sense escletxes**
  - Superfície: 4.967,2 → 4.967,3 km² (+0,00 %). Municipis: 2,5 MB → 327 KB
  - Es descarten les parts de municipi < 500 m² (illots, que ja surten a la capa d'illes) i s'omplen els forats < 1.000 m² (restes de la simplificació)
- [x] Taula municipi → comarca (`territori.py`). Mallorca: **53** ✅
- [x] Comarques per **unió (dissolve)** dels municipis: Palma (1), Serra de Tramuntana (13), Es Raiguer (13), Pla de Mallorca (16), Migjorn (5), Llevant (5), Menorca (8), Eivissa (5), Formentera (1). Palma inclou Cabrera
- [x] Punt d'etiqueta de comarques, municipis i illes amb **polylabel** (el punt més interior de la part més gran)
  - Excepcions manuals a `ETIQUETES_MANUALS`: **Serra de Tramuntana** → entre Valldemossa i Bunyola (2,66, 39,72), **inclinada 32° seguint la serralada** (`ROTACIO_ETIQUETES` → propietat `rotacio`). El punt automàtic queia a Andratx, i damunt Sóller tocava «Es Raiguer». L'script comprova que el punt manual cau dins el polígon
  - **Llevant** → (3,32, 39,575), entre Manacor i Sant Llorenç. El punt automàtic quedava massa a prop de «Pla de Mallorca»
  - **Es Raiguer** → (2,97, 39,74). Amb el nom més llarg, el punt automàtic tocava «Serra de Tramuntana»
  - L'script detecta si dues etiquetes de comarca se solapen a la imatge de control (tenint en compte la rotació) i ho marca com a error
- [x] Illes i illots: polígon simplificat (≈ 4 m) + punt d'etiqueta. **Les 4 illes grans, sense polígon** (la forma la dona el mapa base); només duen l'etiqueta
- [x] Propietats dels municipis: nom, comarca, illa, cap, codi INE, població (OSM 2025), wikidata, wikipedia, àrea, etiqueta
- [x] Desar `municipis.geojson`, `comarques.geojson` i `illes.geojson`
- [x] Mida total 719 KB → dins l'objectiu (tot l'HTML < 3 MB)
- [x] Imatge de control revisada: les comarques i els municipis encaixen. Al detall de la Badia de Palma, la línia simplificada queda damunt l'original

**Fet quan:** els tres GeoJSON s'obren bé i encaixen amb la costa. ✅ (l'script comprova validesa, solapaments, superfícies i nombre de municipis per comarca, i surt amb error si alguna cosa falla)

## Etapa 5 — Enllaços a la Viquipèdia (ca → es → en) ✅

Script: `eines/4_viquipedia.py` (§7). Primera execució ~14 min; amb la memòria cau, ~1 min.

Sortida:
- `dades/wiki.json`: id → `{lang, titol, metode}` o `null`
- `dades/barris_final.json`: 112 barris
- `dades/informe_wiki.csv`: s'obre amb Excel; separador `;`
- `dades/cache_viquipedia.json`: memòria cau. Si s'esborra, es refà tot

**Resultat (2026-11-11)**

| Tipus | Total | ca | es | en | Sense article |
|---|---|---|---|---|---|
| Comarques | 9 | 9 | 0 | 0 | 0 |
| Municipis | 67 | 67 | 0 | 0 | 0 |
| Nuclis | 383 | 231 | 11 | 4 | 137 |
| Barris | 112 | 93 | 4 | 0 | 15 |
| Illes i illots | 195 | 56 | 5 | 1 | 133 |
| Cims *(etapa 13)* | 858 | 79 | 1 | 2 | 776 |
| Torrents *(etapa 13)* | 437 | 42 | 0 | 0 | 395 |
| Embassaments *(etapa 14)* | 4 | 2 | 0 | 0 | 2 |
| Fars *(etapa 14)* | 42 | 11 | 18 | 0 | 13 |
| Platges i cales *(etapa 15)* | 671 | 194 | 14 | 3 | 460 |
| Badies *(etapa 15)* | 7 | 4 | 0 | 0 | 3 |
| Caps i puntes *(etapa 15)* | 484 | 23 | 0 | 1 | 460 |
| Espais protegits *(etapa 16)* | 32 | 15 | 1 | 0 | 16 |
| Patrimoni *(etapes 17-19)* | 1.222 | 627 | 9 | 2 | 584 |
| Coves *(etapa 18)* | 843 | 13 | 1 | 0 | 829 |
| Rutes *(etapa 19)* | 3 | 3 | 0 | 0 | 0 |
| Miradors *(etapa 20)* | 191 | 5 | 0 | 0 | 186 |
| Colls *(etapa 20)* | 261 | 2 | 0 | 0 | 259 |
| Estacions, ports i aeroports *(etapa 20)* | 137 | 34 | 2 | 1 | 100 |
| Línies de tren i vaixell *(etapa 20)* | 28 | 4 | 2 | 0 | 22 |

- [x] Els elements amb `wikidata` → sitelinks per lots de 50: `cawiki` → `eswiki` → `enwiki` (255 ítems, 227 amb article en català)
- [x] Ordre per idioma: 1) sitelink de Wikidata · 2) etiqueta `wikipedia` d'OSM · 3) geocerca. Primer es proven els tres mètodes en català, després en castellà i després en anglès
- [x] Geocerca **per quadrats de 0,2°** (`gsbbox`, fins a 500 articles per quadrat; es divideix en 4 si s'arriba al màxim) i comparació en local
  - El primer intent, amb una consulta per element, va rebre `HTTP 429 Too Many Requests`
  - Radis: nuclis 3 km · barris 1,5 km · illes 2 km o més segons la mida
- [x] `comu.py`: respecta `Retry-After`, reintenta els errors de saturació de l'API (`cirrussearch-too-busy-error`, `maxlag`…) i fa com a màxim 1 consulta per segon
- [x] Comparació de noms (`clau_nom`): sense accents, articles ni parèntesis de desambiguació. Regles estrictes:
  - «Escull» no es treu: un escull ≠ l'illa del mateix nom
  - Si l'illot es diu «Illa…/Illot…», l'article també ho ha de dir. Evita «Illeta de Cala Salada» → la platja i «Isla Cana» → «Es Caná»
  - Als nuclis i barris no es treuen les paraules d'illa: «Binissafúller» ≠ «Illot de Binissafúller»
- [x] Es comproven tots els títols: existeixen, no són desambiguacions i les redireccions es resolen
- [x] **Enllaços que són redireccions a un altre tema → es descarten** abans de triar, i es passa a l'idioma següent
  - Exemple: el sitelink català de Sant Francesc de s'Estany (Q7419087, insígnia «sitelink to redirect») portava a l'article de Sant Josep. Ara va a **en:Sant Francesc de s'Estany**
  - També detectats: es:Binibeca Nou, es:Can Picafort
- [x] Excepcions decidides per l'usuari a `WIKI_MANUAL` (tenen prioritat):
  - Poble de **Sant Josep de sa Talaia** → **en:Sant Josep de sa Talaia** (l'article del poble). El municipi continua amb ca:Sant Josep de sa Talaia
- [x] Desat `{lang, titol, metode}` o `null` per a cada element (nuclis, barris, municipis, comarques, illes)
- [x] **Barris candidats**: 31 dels 415 tenen article i passen a la capa «Barris» (81 + 31 = **112**). Hi entren Llucmaçanes i Arenal d'en Castell
- [x] Comarques a mà (`ARTICLES_COMARQUES`): «Serra de Tramuntana (comarca)», «El Raiguer» per a la comarca **Es Raiguer** («Raiguer» sol és el terme de geomorfologia), «Pla de Mallorca», «Migjorn (Mallorca)», «Llevant (Mallorca)», «Palma», «Menorca», «Eivissa», «Formentera»
- [x] Informe `dades/informe_wiki.csv` amb aquestes columnes: tipus, categoria, nom, municipi, illa, idioma, títol, mètode, wikidata, url, lat, lon
- [x] Revisió a mà de les coincidències per geocerca. S'han corregit 6 enllaços dolents: Binissafúller, Escull de sa Conillera, Isla Cana, Escull de Cala del Pilar, Illeta de Cala Salada i Illa de Castevi
- Acceptats tot i ser dubtosos:
  - Les viles comparteixen article amb el seu municipi (la Viquipèdia en té un de sol)
  - L'illot «s'Illot» (Manacor) → l'article del poble «L'Illot»
  - El barri «ses Païsses» (Artà) → el poblat talaiòtic

**Fet quan:** tots els elements tenen el camp `wiki` i l'informe està revisat. ✅

> 💡 Per crear articles que falten: filtra `informe_wiki.csv` per `metode = cap`. Hi ha 137 nuclis, 15 barris i 135 illots sense article. També n'hi ha en castellà o anglès que no tenen versió en català.

## Etapa 6 — Mapa base i esquelet HTML ✅

Fitxer: `font/plantilla.html` · Proves: `python eines/captura.py` (Playwright + Chrome instal·lat → `dades/captures/`, i mostra els errors de consola)

- [x] Estructura: mapa a pantalla completa + panell de llegenda a la dreta (320 px), amb títol, «Mapa base», seccions de capes i peu amb les fonts
- [x] Leaflet 1.9.4 des de CDN, amb versió fixa i hash d'integritat (SRI) comprovat
- [x] Vista inicial: totes les Balears (`fitBounds`). `maxBounds` una mica més ample. Botó 🏠 per tornar a la vista inicial
- [x] **Canvi de mapes base respecte del PLA** (comprovat amb rajoles reals):
  - ❌ CARTO Voyager ara demana clau d'API (les rajoles diuen «API KEY REQUIRED»)
  - ❌ tile.openstreetmap.org bloqueja l'ús des d'un fitxer local («418 Access blocked»)
  - ❌ OpenTopoMap, Esri i IGN porten els noms dibuixats a la imatge, i quedarien duplicats amb les nostres etiquetes
  - ✅ **OpenFreeMap** (vectorial, sense clau, estil «liberty») amb **MapLibre GL 4.7.1** + `maplibre-gl-leaflet` 0.0.22. Se'n treuen tots els noms i icones (capes `symbol`). Els noms els posen les nostres capes
- [x] Mapa base **Relleu**: el mateix + ombrejat (`hillshade`) calculat del MDT *Terrain Tiles* (Mapzen/AWS, sense clau), posat davall de l'aigua perquè no es vegi el fons marí
- [x] Mapa base **Clar**: el mateix sense ombrejat, estil net semblant al de turismomallorca. El canvi és instantani (només s'activa o desactiva la capa d'ombrejat)
- [x] Mar en un blau suau (`#a9cfe2`) en lloc del blau saturat de l'estil original
- [x] Atribucions correctes: OpenFreeMap, OpenMapTiles, OpenStreetMap i, en mode relleu, Terrain Tiles. Escala en km
- [x] Marcador `/*__DADES__*/null` on s'incrustaran les dades. Sense dades, les capes de la llegenda surten desactivades
- [x] Preferències del visitant a `localStorage` (mapa base, llegenda oberta/tancada), protegides amb try/catch
- [x] Mòbil (< 720 px): la llegenda és un calaix lateral que s'obre amb el botó «Capes». El mapa es recalcula després de tancar-la
- [x] Si el mapa base no es pot carregar (sense internet), surt un avís
- [x] Proves: relleu i clar, a escriptori (1400×900) i mòbil (400×820), **sense errors a la consola**

**Fet quan:** en obrir la plantilla surten les Balears i es pot canviar de mapa base. ✅

> Nota: Chrome en mode `--headless --screenshot` no espera el WebGL i dona captures buides. Per això es fa servir `eines/captura.py`, que espera la marca `data-mapa-base="llest"` de la plantilla.

## Etapa 7 — Capes de dades al mapa ✅

Fitxer: `font/plantilla.html` (secció «Capes de dades»). Es construeix amb `python eines/5_construeix.py` → `Mallorca_interactiu.html`

**Decisió tècnica:** les capes es dibuixen **dins MapLibre** (el mateix motor del mapa base), no amb marcadors de Leaflet.
- MapLibre **evita que les etiquetes se sobreposin**: a cada zoom mostra les que hi caben, amb prioritat per ordre de capa
- Les lletres són Noto Sans (normal, negreta i cursiva) d'OpenFreeMap, amb halo clar perquè es llegeixin damunt el relleu
- Leaflet continua fent els controls, els popups i els clics. Per saber què hi ha sota el ratolí es fa servir `queryRenderedFeatures`
- ⚠️ El connector posa **zoom MapLibre = zoom Leaflet − 1**. Al codi tots els zooms s'escriuen en zoom de Leaflet i `Z()`/`Zmin()` els converteixen
- Vista inicial: zoom ≈ 8,75 a l'escriptori (1400 px) i ≈ 7,25 al mòbil (400 px)

**Capes**
- [x] **Ciutat / Viles / Pobles / Llogarets / Barris**: icona dibuixada amb `canvas` + nom **a la mateixa capa**. Si el nom no hi cap, el punt tampoc no surt (si no, a zoom baix hi havia molts punts sense nom)
  - Icones: ciutat ◉, vila ●, poble ○, llogaret · gris, barri ▪ marró (cursiva)
  - El nom es posa a la dreta, a l'esquerra, a dalt o a baix del punt, allà on hi càpiga (`text-variable-anchor`)
- [x] Visibilitat segons el zoom (Leaflet): ciutat sempre · viles ≥ 7 · pobles ≥ 9,5 · llogarets ≥ 11,5 · barris ≥ 11,5 · noms de municipi ≥ 10 · illes petites ≥ 8,5 · illots ≥ 11 · illes grans < 10 · comarques < 10,5
- [x] **Termes municipals**: línia lila discontínua. En passar-hi el ratolí, el municipi es ressalta (`feature-state`). Noms en majúscules espaiades a partir del zoom 10
- [x] **Comarques**: colors suaus semitransparents + nom en majúscules
  - **Serra de Tramuntana**: el nom va inclinat **damunt una línia invisible** (`symbol-placement: line-center`). Amb `text-rotate`, MapLibre reservava tot el rectangle del text girat i el nom no sortia mai
  - Quan la capa és activa, els noms de comarca tenen prioritat sobre les viles, i les grans es col·loquen primer
  - Menorca, Eivissa i Formentera no duen nom de comarca, perquè ja hi ha el de l'illa
  - Posicions manuals revisades (`3_geometries.py`): Pla de Mallorca (2,99, 39,63) i Llevant (3,36, 39,60). Al zoom inicial de l'escriptori es veuen totes cinc
- [x] **Illes i illots**: noms en cursiva blava
  - **Illes grans** en majúscules espaiades **dins la mar, al costat de l'illa** (`5_construeix.py`). Al centre taparien les viles
  - Els polígons dels illots serveixen per clicar-los i es ressalten amb el ratolí
- [x] Ordre de capes: comarques → termes → illes → icones i noms. Prioritat dels noms: ciutat > illes grans > comarques (si són actives) > viles > pobles > illes > llogarets > barris > illots
- [x] Les etiquetes i els punts es poden clicar. Ordre de preferència: punt/nom > illot > municipi > comarca
- [x] Clic → fitxa bàsica (categoria, nom, municipi/comarca/illa). **L'etapa 9 hi afegirà la Viquipèdia**
- [x] Fluid amb totes les capes activades (WebGL)
- [x] Proves amb ratolí real (Playwright):
  - el ressaltat del municipi i el cursor
  - el clic a un municipi, un poble, un illot i una comarca
  - el clic a la mar, que no obre res
  - desmarcar una capa i comprovar que la preferència es desa
  - Sense errors JS

**Fet quan:** totes les capes es veuen bé a tots els nivells de zoom i no se sobreposen massa. ✅

## Etapa 8 — Llegenda ✅

- [x] Secció **Mapa base**: botons Relleu / Clar (etapa 6)
- [x] Secció **Població**: caselles de Ciutat, Viles, Pobles, Llogarets i Barris, amb el comptador de cada una (etapa 7)
- [x] Secció **Divisions**: caselles de Termes municipals, Comarques i Illes i illots (etapa 7)
- [x] Botons **Mostra-ho tot / Amaga-ho tot**. Actualitzen les caselles i desen la preferència
  - **Substituïts (2026-11-17)** per una casella general **«Totes les capes»** amb comptador («11 de 16») i una **casella a cada títol de grup** (Població, Divisions, Relleu i aigua, Costa)
  - Totes dues són de **tres estats**: marcada (totes enceses), buida (cap) o «–» (algunes). Clic amb «–» → les encén totes; clic amb totes → les apaga
  - Es mantenen sincronitzades amb les caselles de capa, també quan el cercador encén una capa tota sola (`posaCapes`, `actualitzaCaselles`)
  - Proves: 10 comprovacions a `prova_cercador.py` (estat inicial «–», encendre/apagar un grup sense tocar els altres, casella general, es desa)
- [x] **Cercador** a dalt de la llegenda, amb autocompletat, per a nuclis, barris, municipis, comarques, illes i illots (~990 noms):
  - No importen els accents, les majúscules ni l'article: «soller» → Sóller, «pobla» → sa Pobla, «pil·la» → es Pil·larí
  - Ordre:
    1. Coincidència exacta
    2. Comença igual (sense comptar l'article)
    3. Una paraula comença igual
    4. Conté el text
  - Dins cada grup: ciutat > vila > illa gran > municipi > poble/comarca > illa > llogaret > barri > illot
  - Fins a 8 resultats. Cada un mostra la icona de la capa, el nom amb la coincidència ressaltada i la categoria · municipi, illa. Així es distingeixen els noms repetits (ses Salines ×3…)
  - Teclat: ↑ ↓, Enter i Esc. Drecera **«/»** per anar al cercador. Accessible: `combobox` i `listbox` ARIA
  - En triar un lloc:
    - si la capa és apagada (p. ex. un llogaret), l'encén
    - s'hi acosta (els punts amb zoom segons la categoria; els municipis, les comarques i les illes s'enquadren sencers)
    - l'assenyala amb un **cercle que batega**
    - n'obre la fitxa
  - Al mòbil, en triar un resultat es tanca la llegenda perquè es vegi el mapa
  - Les illes grans (sense polígon) s'enquadren amb els seus municipis
- [x] Icona o color de mostra al costat de cada capa (etapa 6)
- [x] Plegable (botó ×). Al mòbil és un calaix lateral que s'obre amb el botó flotant **«Cerca i capes»** (etapa 6; el nom s'ha canviat perquè es vegi que hi ha el cercador)
- [x] Recordar l'estat de les caselles amb `localStorage` (etapa 7)
- [x] Proves amb Playwright:
  - 10 consultes, inclosa una sense resultats
  - triar amb Enter i amb les fletxes
  - municipi, comarca i illa
  - mostra/amaga-ho tot
  - la drecera «/»
  - el mòbil
  - **Sense errors JS**

**Fet quan:** cada casella mostra i amaga la seva capa correctament i el cercador troba els pobles. ✅

## Etapa 9 — Popups de la Viquipèdia ✅

Fitxer: `font/plantilla.html` (secció «Fitxa (popup) amb la Viquipèdia»)

- [x] En clicar: la fitxa s'obre de seguida amb la categoria, el nom i on és, i un **esquelet animat** mentre carrega el resum
- [x] Crida a l'API REST `https://{lang}.wikipedia.org/api/rest_v1/page/summary/{títol}`. Comprovat: accepta CORS des d'un fitxer local (`access-control-allow-origin: *`). Temps màxim de 9 s
- [x] Fitxa:
  - **foto** (miniatura de l'article, 140 px, `object-fit: cover`)
  - resum (màxim 6 línies)
  - botó **«Llegeix-ne més a la Viquipèdia ↗»**, que s'obre en una pestanya nova
  - crèdit «Text: Viquipèdia · CC BY-SA»
- [x] Si l'article és en castellà o en anglès: avís «Article en castellà/anglès: encara no n'hi ha en català», el botó diu «Llegeix l'article en anglès» i el resum du l'atribut `lang`
- [x] Dades pròpies:
  - per a tots: municipi, comarca i illa
  - **municipis**: cap, població (OSM 2025) i superfície
  - **comarques**: nombre de municipis i superfície
  - **illes i illots**: superfície (en ha si és petit)
- [x] Sense article: «Encara no hi ha cap article a la Viquipèdia sobre aquest lloc» + enllaç **«Cerca-ho a la Viquipèdia»**. És una cerca, no un enllaç d'edició, perquè un nom repetit (p. ex. ses Salines de Menorca) no obri l'article d'un altre lloc
- [x] Error de xarxa: «No s'ha pogut carregar el resum (sense connexió?)» + enllaç directe a l'article
- [x] Memòria cau dels resums (`Map`): cada article es demana una sola vegada. Si falla, es pot tornar a provar
- [x] La fitxa es reajusta i es reenquadra quan arriba el resum o la foto (`popup.update()`)
- [x] Mòbil: la fitxa cap dins la pantalla. **Corregit**: el calaix de la llegenda tancat ara és `visibility: hidden` (no s'hi pot entrar amb el tabulador) i la pàgina és `overflow: clip` (ja no es pot desplaçar per accident)
- [x] Proves (Playwright):
  - Inca (ca + foto)
  - Sant Francesc de s'Estany (en)
  - Cala Serena (es)
  - Port des Canonge (sense article)
  - Sencelles municipi (població 4.077 hab.)
  - Es Raiguer (comarca)
  - es Vedrà (illot, 61 ha)
  - Sant Josep (manual, en)
  - Viquipèdia bloquejada (missatge d'error)
  - mòbil
  - **Sense errors JS**

**Fet quan:** els popups funcionen per a nuclis, municipis, comarques i illes, en els tres idiomes i sense article. ✅

> 🧪 Proves automàtiques guardades a `eines/proves/` (`prova_interaccio.py`, `prova_cercador.py`, `prova_fitxes.py`). Per executar-les totes: `python eines/proves/totes.py`.

## Etapa 10 — Construcció del fitxer únic ✅

Scripts: `eines/5_construeix.py` (construcció) · `eines/construeix_tot.py` (tot el procés d'un cop)

- [x] Llegir `font/plantilla.html` i incrustar-hi totes les dades de `dades/` (avançat a l'etapa 7 per poder provar les capes)
- [x] Generar **`Mallorca_interactiu.html`** a l'arrel del projecte (**0,89 MB**). Duu un comentari amb la data de generació i la de les dades d'OSM
- [x] Mostrar la mida final (l'objectiu de 3 MB es va treure el 2026-11-18: ara és només informativa)
- [x] Comprovacions automàtiques del fitxer final (surt amb error si alguna falla):
  - **cap referència a fitxers locals** (tots els `src`/`href` són `https:`, `#` o `data:`)
  - les dades incrustades es tornen a llegir i **coincideixen exactament** amb les originals
  - no queda cap marcador `__DADES__`
  - llista informativa dels dominis externs: unpkg.com (Leaflet/MapLibre), tiles.openfreemap.org, s3.amazonaws.com (relleu), *.wikipedia.org…
- [x] **`construeix_tot.py`**: executa les etapes 2 → 3 → 4 → 5 → 10 seguides i s'atura al primer error
  - `python eines/construeix_tot.py` → amb les dades descarregades (~20 s)
  - `--actualitza` → torna a baixar OpenStreetMap i a consultar la Viquipèdia (lent, ~15 min). També `--actualitza-osm` i `--actualitza-viquipedia` per separat
  - `--proves` → al final executa `eines/proves/totes.py` (~100 s)
  - Comprovat: amb les mateixes dades, el resultat és **idèntic** a la construcció anterior
- [x] **Prova del «sol fitxer»**: s'ha copiat `Mallorca_interactiu.html` **sol** a una altra carpeta (sense `dades/` ni res més) i s'ha obert amb **Edge 157** (el navegador per defecte del doble clic a Windows) i **Chrome 157**. Funcionen el mapa, les 17 capes, la llegenda, el cercador i la fitxa amb la Viquipèdia, **sense errors**

**Fet quan:** amb un sol fitxer i doble clic, el mapa funciona complet. ✅ (cal connexió a internet per al mapa base i la Viquipèdia)

## Etapa 11 — Proves i repàs final ✅

Scripts: `eines/revisa_mapa.py` (revisió de contingut) · `eines/proves/` (proves automàtiques; totes: `python eines/proves/totes.py`)

**Revisió del codi (abans de l'etapa)**, amb tres millores:
- dues cerques molt seguides: només s'obre la fitxa de la darrera (prova `prova_cerca_rapida.py`)
- `100dvh` per a l'alçada real als mòbils
- marge superior de la fitxa al mòbil, perquè no quedi davall el botó «Cerca i capes»

**Navegadors i mides**
- [x] Doble clic: a Windows els `.html` s'obren amb **Edge** (`MSEdgeHTM`). El fitxer sol, copiat a una altra carpeta, funciona (etapa 10)
- [x] Provar a **Chrome 157, Edge 157 i Firefox 159** (`prova_navegadors.py`): les 17 capes, els noms, el cercador, la fitxa amb la Viquipèdia i apagar capes. **Sense errors**. Firefox és el de Playwright (`python -m playwright install firefox`); a l'ordinador no n'hi ha cap d'instal·lat
- [x] Mòbil (400×820) als tres navegadors: correcte

**Contingut** (`revisa_mapa.py`)
- [x] **Toponímia** revisada. Correccions noves a `territori.py`:
  - Regles generals:
    - `Ila`/`Ilot` → `Illa`/`Illot`
    - `d'es` → `des` (grafia normativa)
    - majúscula a la paraula genèrica inicial (`illot de s'Estopa` → `Illot de s'Estopa`)
    - majúscula després de `s'` encara que l'original ja fos en minúscula
  - Puntuals:
    - `Farralló d'Albarca` → `Faralló d'Albarca`
    - `Malvi Gros` → `Malví Gros`
    - `s'Illot Gros`/`Petit`
    - `es Calafat Gros`/`Petit`
    - `Escull de Cala en Regau`
  - Noms en castellà (decisió de l'usuari, font: Viquipèdia «Illots de les Pitiüses» / GEC):
    - `Isla Cana` → **Illa des Canar**
    - `Isla Eulalia` → **Illa de Santa Eulària**
    - `Isla Redona` → **Illa Redona**
    - `Islot Punta Negra` → **Illot de Punta Negra**
  - Es mantenen (decisió de l'usuari): «Isla Negra del Este» (sense nom català conegut), «Maioris Dècima», «Los Delfines» (nom real de la urbanització)
  - Tret (decisió de l'usuari): l'illot «Gran Irland» (nom estrany, error d'OSM) → 195 illes i illots
- [x] **Tots els enllaços comprovats** (no només 10–15): es compara la posició de cada element amb les coordenades del seu article
  - Distància mediana **0,18 km**; el 90 % a menys d'1,45 km
  - Només 1 queda lluny: **Portals Vells** (4,9 km), però és correcte: l'article parla de la zona i té les coordenades a la cala
  - Informe: `dades/revisio_enllacos.csv`
- [x] Mostra a l'atzar de 15 nuclis (llavor fixa): municipi, comarca i article correctes en tots els que en tenen
- [x] **4 illes grans, Cabrera i 5 illots** (sa Dragonera, es Vedrà, Illa de l'Aire, s'Espalmador, Tagomago, ses Margalides): surten al cercador, amb la superfície i l'article correctes. Correccions a la fitxa:
  - «Terme **d'**Andratx», «Terme **des** Castell»: contraccions catalanes (funció `de()`)
  - superfícies molt petites en m² («ses Margalides: 100 m²» en lloc de «0 ha»)
- [x] **Informe d'articles per crear**: `dades/articles_per_crear.csv`. Inclou illa, municipi, categoria, nom, l'enllaç actual (si n'hi ha en es/en), les coordenades i l'enllaç a OSM
  - **310 llocs** sense article en català: Mallorca 113, Eivissa 99, Menorca 69, Formentera 15, Cabrera 14. Són sobretot llogarets i illots
  - 25 d'aquests tenen article en castellà o anglès
- [x] **Rendiment** amb totes les capes enceses (`prova_rendiment.py`, WebGL per programari, és a dir, el cas pitjor):
  - càrrega en 3,5 s
  - 30–140 fps movent el mapa
  - 0,4 ms per detectar l'element sota el ratolí
  - 65 MB de memòria
- [x] **Atribucions visibles**: «Leaflet | OpenFreeMap © OpenMapTiles © OpenStreetMap, Relleu: Terrain Tiles (Mapzen/AWS)» a la cantonada; «Dades: © OpenStreetMap · Viquipèdia» al peu de la llegenda; «Text: Viquipèdia/Wikipedia · CC BY-SA» a cada fitxa. (CARTO i OpenTopoMap ja no es fan servir: vegeu l'etapa 6)

**Fet quan:** tot funciona i no hi ha errors a la consola del navegador. ✅

## Revisió exhaustiva (2026-11-11) ✅

S'han revisat tots els fitxers: 13 scripts de Python, la plantilla HTML (≈1.250 línies), 9 proves, la documentació, les dades i el fitxer final. No s'ha trobat cap error que afectàs l'ús normal del mapa. S'han corregit aquests punts febles:

**Robustesa**
- [x] `comu.py`: **escriptura atòmica** dels JSON (fitxer temporal + substitució). Un Ctrl+C a mitges ja no pot deixar la memòria cau espatllada
- [x] `comu.py`: els errors HTTP definitius (400, 404…) ja no es reintenten; només el 408, el 429 i els 5xx
- [x] `2_neteja.py` i `3_geometries.py`: el cap de municipi s'identifica amb l'id complet d'OSM (`n123`, `w456`…), no només amb el número
- [x] `2_neteja.py`: missatge clar si no surten 66 viles (pista: revisar `admin_centre` amb `revisa_osm.py`)
- [x] `4_viquipedia.py`: una excepció manual (`WIKI_MANUAL`) d'un element que ja no existeix és un **avís**, no atura la construcció
- [x] `revisa_osm.py`: fa servir la taula de comarques de `territori.py` (n'hi havia una còpia que es podia desfasar)
- [x] **Mapa de reserva**: si OpenFreeMap no respon, abans el mapa quedava **buit**. Ara es dibuixa la terra amb els municipis i es veuen tots els pobles, els límits, el cercador i les fitxes (prova `prova_reserva.py`). L'avís va a baix perquè no tapi les fitxes
- [x] `5_construeix.py`: **comprova la sintaxi del JavaScript** amb Node.js abans de donar el fitxer per bo (un error de sintaxi deixaria el mapa en blanc). Comprovat que detecta un error introduït a propòsit

**Accessibilitat i llicències**
- [x] Contrast del gris clar (comptadors, títols de secció, peu): **2,87:1 → 4,62:1** (WCAG AA)
- [x] El mapa és `role="region"` (abans `application`, que desorienta els lectors de pantalla)
- [x] Mòbil: en obrir el calaix, el focus va al cercador. **Esc** el tanca i el focus torna al botó «Cerca i capes»
- [x] `prefers-reduced-motion`: el cercador salta al lloc sense animació de vol
- [x] Atribució d'OSM correcta: «© **col·laboradors d'OpenStreetMap**» i, al peu, les dades amb llicència **ODbL** (són una base de dades derivada d'OSM). També al mapa de reserva

**Proves**
- [x] Les proves **fallen si el resultat no és l'esperat** (abans només fallaven si hi havia errors de JavaScript). Mòdul comú `eines/proves/comu_proves.py`
- [x] Comprovacions per prova: interacció 10 · cercador 27 · fitxes 13 · mapa de reserva 4 · cerques ràpides 1 · navegadors 6 (Chrome, Edge, Firefox × escriptori/mòbil). **Totes passen**
- [x] Corregida una prova que deia «clic a un poble» amb un llogaret (Biniali); ara es fa amb Pina

**Documentació i ordre**
- [x] `PLA.md` actualitzat (tecnologia, Viquipèdia, comportament del mapa, limitacions conegudes, idees). Ja no parla de CARTO/OpenTopoMap ni de la cerca antiga
- [x] Esborrades 10 captures de proves antigues (`dades/captures`: 13 → 9 MB)

**Limitacions que queden** (detall a `PLA.md` §11):
- cal connexió a internet
- l'estil d'OpenFreeMap no té versió fixa
- l'API REST antiga de la Viquipèdia algun dia es podria retirar
- les fotos no duen el crèdit de l'autor
- no hi ha mode fosc ni enllaç directe a un lloc

## Etapa 13 — Muntanyes, turons i torrents ✅

Script: `eines/2b_relleu_aigua.py` (s'executa després de la neteja; inclòs a `construeix_tot.py`)

Sortida: `dades/cims.json` (858) · `dades/torrents.geojson` (438 → **437** des de l'etapa 14: la regla «den» → «d'en» va ajuntar dos trams del mateix torrent, 336 KB). Mapa final: **1,38 MB**

**Decisions de l'usuari (2026-11-17)**
- **Muntanya = 500 m o més; turó = menys de 500 m** (o sense altitud). A OSM gairebé tots duen `natural=peak` (només 3 són `hill`), així que es classifiquen per altitud
- **Torrents**: hi entren els torrents, rius i barrancs. Queden fora els comellars, les comes, les síquies i els canals

**Dades** (OSM, `1_descarrega_osm.py`)
- [x] `osm_cims.json`: 1.449 `natural=peak|hill`. 875 tenen nom
- [x] `osm_torrents.json`: 1.955 trams de `waterway=river|stream` amb nom, amb geometria

**Cims** → 858: **199 muntanyes** i **659 turons** (Mallorca 649 · Eivissa 204 · Formentera 5 · Menorca 3)
- [x] Fora: 574 sense nom; punts secundaris d'un mateix cim («Puig Major - espoló NE», «Espoló Sud»…); els sufixos cardinals («Serra des Teixos E/W») s'ajunten al cim principal; 6 duplicats; 3 cims amb el nom d'una illa propera (Tagomago, Illa des Bosc…)
- [x] Cada cim té altitud («1.436 m»), municipi, comarca i illa
- Menorca només en té 3 perquè a OSM no n'hi ha més amb nom (el Toro, s'Enclusa, Puig de Lanzell)

**Torrents** → 438 (Mallorca 383 · Eivissa 33 · Menorca 11 · Formentera 11)
- [x] Filtre pel nom: `torrent*` (torrent, torrentó, torrentera, torrentàs), riu, riera, barranc, també amb l'article davant («Es Torrent…»), + `waterway=river`
- [x] Trams del mateix nom a menys de 600 m s'ajunten en un sol torrent. Els noms repetits llunyans es mantenen com a torrents diferents
- [x] Simplificats (≈ 15 m), amb la longitud, els municipis que travessen (de més a menys recorregut) i 5 punts del recorregut per cercar l'article
- Els més llargs: Torrent de na Borges 26,9 km · sa Riera 20,4 · Torrent de Coanegra 19,4 · Torrent de Sant Miquel 18,2 · Riu de Santa Eulària 16,5

**Toponímia** (`territori.py`)
- [x] Majúscula a la paraula genèrica inicial: «moleta de Cals Reis» → «Moleta…», «cuculla de Fartàritx» → «Cuculla…», «torrent de Pareis» → «Torrent…»
- [x] «son» → «Son» enmig del nom («Serra de son Torrella» → «Serra de Son Torrella»)

**Viquipèdia** (`4_viquipedia.py`) → cims: 79 ca · 1 es · 2 en · torrents: 42 ca
- [x] Els torrents es cerquen al voltant de 5 punts del recorregut, no només del centre
- [x] **Mètode nou: títol exacte**, per a cims i torrents. Molts articles no tenen coordenades: p. ex. el **Torrent de Pareis**, de Lluc o de Solleric. Condicions:
  - el nom ha de ser únic al mapa
  - l'article no pot ser una desambiguació
  - si té coordenades, han de ser a menys de 10 km
  - si no en té, la descripció ha de parlar de les Balears (així es va evitar un «Puig Mitjà» de Catalunya, a 311 km)
  - un nom sense paraula genèrica («Ferrer», «Graner») necessita coordenades
- [x] Si el títol és una redirecció, la destinació s'ha d'assemblar al nom («Torrent de Son Bordils» → «Torrent de Muro», no)
- [x] Un article trobat pel títol no es pot repetir a dos elements
- [x] **Redireccions revisades**: es mantenen si apunten al mateix tema amb una altra grafia («Puig de sa Talaia» → «Puig de la Talaia», «Puig de Son Nassi» → «…Nasi»). Es descarten si apunten a un altre tema («Penyals d'Honor» → «Comuna de Bunyola», Sant Francesc de s'Estany → Sant Josep)
- [x] Excepció manual: **sa Riera** → «Torrent de la Riera» («Sa Riera» és una desambiguació)

**Mapa** (`font/plantilla.html`)
- [x] Grup nou a la llegenda, **«Relleu i aigua»**:
  - Muntanyes (≥ 500 m) ✔ per defecte
  - Turons ☐
  - Torrents ✔
- [x] Muntanyes i turons: triangle marró amb el nom i l'**altitud a sota**. Els més alts es col·loquen primer. Muntanyes a partir del zoom 8,5 (es veuen ja a la vista inicial), turons a partir de l'11,5. Tenen menys prioritat que les viles i els pobles
- [x] Torrents: línia blava a partir del zoom 9, nom en cursiva **al llarg de la línia** a partir de l'11,5, i ressaltat en passar-hi el ratolí
- [x] Fitxa: muntanya/turó amb «Altitud»; torrent amb «Longitud» i els municipis que travessa
- [x] Cercador: «puig major» → Puig Major · 1.436 m; «pareis» → Torrent de Pareis; en triar un torrent, s'enquadra tot el recorregut
- [x] Rendiment amb tot encès: càrrega en 4,2 s, 26–141 fps (WebGL per programari)

**Proves** (totes passen, als 3 navegadors)
- Clic a la línia del Torrent de Pareis i al triangle del Puig de Massanella
- Cerques «puig major», «pareis», «randa»
- Fitxes del Puig Major, el Torrent de Pareis i sa Riera
- La prova de navegadors compta les capes automàticament (ara 22)

**Per revisar (opcional)**
- Grafies diferents de l'article: «Torrent de Xiclati» (art.: Xiclatí), «Torrent de na Móra» (art.: na Mora)
- «Torrent de San Fontanella» (Formentera), probablement «sa Fontanella»
- Alguns cims enllaçats per l'etiqueta Wikidata d'OSM tenen l'article a 3–12 km (p. ex. Puig de Sant Nofre). Les coordenades dels articles són aproximades i l'enllaç és el que posa OSM

## Etapa 14 — Embassaments i fars ✅

Script: `eines/2b_relleu_aigua.py` (el mateix de l'etapa 13, ampliat)

Sortida: `dades/embassaments.geojson` (4) · `dades/fars.json` (42). Mapa final: **1,39 MB**

**Dades** (`1_descarrega_osm.py`)
- [x] `osm_embassaments.json`: 17 `water=reservoir` / `landuse=reservoir` amb nom, amb polígon
- [x] `osm_fars.json`: 60 `man_made=lighthouse`

**Embassaments** → **4**:
- Gorg Blau (59 ha)
- Cúber (53 ha)
- Coma de Son Torrella (1,4 ha)
- ses Comes (0,6 ha)
- [x] Només els que es diuen «Embassament…». Les basses de reg i els dipòsits (13) queden fora, encara que a OSM també siguin `reservoir`
- [x] Polígon, superfície, punt d'etiqueta (polylabel) i municipi

**Fars** → **42**: Mallorca 19 · Menorca 9 · Eivissa 5 · Formentera 5 · Cabrera 4
- [x] Si el nom d'OSM ja diu què és («Far…», «Torre de Portopí», «Balisa…»), es manté
- [x] Si OSM només dona el lloc o res, es fa servir l'**etiqueta catalana de Wikidata**:
  - Punta de ses Crestes → **Far de Portocolom**
  - Cap de ses Salines → **Far des Cap de ses Salines**
  - Llebeig → **Far de Llebeig**
  - Tramuntana → **Far de Tramuntana**
  - (sense nom) → **Far de la Savina**
  - (sense nom) → **Balisa de la Torre d'en Beu**
- [x] Nom en castellà a OSM: es prefereix Wikidata («Faro de Cala Figueira» → **Far de Cala Figuera**). Regla general: «Faro de…» → «Far de…»
- [x] Fora: 17 llums de port sense nom de far ni Wikidata («sa Puntassa», «punta de sa Torre»…) i 1 duplicat (Porto Cristo)
- [x] **Cabrera com a illa pròpia** (també per als cims): és del municipi de Palma, però la fitxa diu «Palma · Cabrera»

**Toponímia** (`territori.py`)
- [x] «den» → «d'en» (Far d'en Caragol)
- [x] Majúscula a «Embassament», «Far» i «Balisa» a l'inici del nom (Embassament de ses Comes)

**Viquipèdia** → embassaments: 2 amb article (Cúber, Gorg Blau) · fars: 29 amb article (11 ca, 18 es)
- [x] Embassaments i fars també passen per la cerca pel títol exacte
- [x] **Memòria cau de la cerca pel títol, títol per títol** (abans per lots de 50: en afegir elements nous, tots els lots canviaven i es tornava a consultar tot, 8 min). Ara una actualització normal tarda < 1 min
- [x] Revisió de distàncies: només el Far de Maó queda a 4,5 km del seu article. És correcte: l'article situa el far a l'entrada del port

**Mapa** (`font/plantilla.html`)
- [x] Llegenda:
  - «Relleu i aigua» → **Embassaments** ✔
  - grup nou **«Costa»** → **Fars** ✔
- [x] Embassaments: aigua blava una mica més intensa que el mar, vora blava, ressaltat en passar-hi el ratolí. Nom en cursiva: els grans des del zoom 10, amb prioritat sobre les muntanyes; els petits des del 13
- [x] Fars: icona de torre vermella amb franja blanca i llum groga, nom en vermell, des del zoom 9
- [x] Fitxa: embassament amb la superfície; far amb el municipi i l'illa
- [x] Cercador: «cuber» → Embassament de Cúber (els embassaments van per davant de les muntanyes); «ensiola» → Far de n'Ensiola · Cabrera
- [x] Torrents una mica més gruixuts (damunt el relleu gairebé no es veien)
- [x] Fitxa: ja no repeteix la comarca quan es diu igual que el municipi (abans «Palma · Palma · Mallorca»)

**Proves** (totes passen, als 3 navegadors)
- Clic a l'Embassament de Cúber i al Far de Formentor
- Cerques «cuber», «far de formentor» i «ensiola»
- Fitxes de Cúber (53 ha), Formentor i n'Ensiola

## Revisió profunda (2026-11-17) ✅

S'han tornat a revisar tots els scripts, la plantilla i les dades, sobretot el que s'ha afegit a les etapes 13 i 14. No s'ha trobat cap error que afectàs el que es veu al mapa. S'han corregit aquests punts febles:

**Dades** (comprovació automàtica de tot el que hi ha dins `Mallorca_interactiu.html`)
- [x] **2.097 elements**, cap id repetit entre capes, tots amb entrada a `wiki.json` i el mateix enllaç incrustat
- [x] Totes les coordenades dins les Balears; tots els municipis i illes vàlids; cap muntanya de menys de 500 m
- [x] Les regles de noms noves (etapes 13–14) també s'apliquen a les capes antigues, i tots els canvis són correctes:
  - «Cap den Font» → **Cap d'en Font** (nucli)
  - «es Secar de son Sardina» → **…de Son Sardina** (barri)
  - 19 cims amb «son» → «Son»
  - 6 torrents amb «den» → «d'en»
- Dos «Puig Roig» a 1,4 km són correctes: són els dos cims del Puig Roig (1.003 i 844 m)

**Viquipèdia** (`4_viquipedia.py`)
- [x] **Totes les consultes, a la memòria cau element per element.** Abans les de Wikidata i les de redireccions es guardaven per lots de 50 (fràgil: en afegir elements, es tornava a consultar tot), i la comprovació final dels títols no es guardava
  - Una execució normal ha passat d'**1–2 min a < 1 s**, amb un `wiki.json` idèntic
- [x] Memòria cau neta: tretes les claus dels formats antics (**2,4 MB → 0,7 MB**)
- [x] Capçalera de l'script al dia (tipus nous, mètode del títol, excepcions). Treta una resta de pedaç (`if True:`)

**Etapes 13–14** (`2b_relleu_aigua.py`)
- [x] Torrents: l'illa també fa servir la regla de Cabrera (consistència amb cims i fars)
- [x] Etiquetes dels fars a Wikidata per lots de 50 i a la memòria cau per ítem (abans fallaria amb més de 50 fars amb Wikidata)

**Mapa** (`font/plantilla.html`)
- [x] **Llegenda**: amb les capes noves, a 900 px d'alçada el grup «Costa» quedava amagat
  - Files més compactes: ara tot hi cap a partir de ~860 px
  - En pantalles més baixes, una **ombra** a baix (i a dalt) indica que hi ha més capes per desplaçar
- [x] Cims sense altitud (10): l'etiqueta ja no deixa una línia buida a sota del nom
- [x] Tret codi mort (`ambAltitud`)

**Proves**: totes passen (interacció, cercador, fitxes, cerques ràpides, mapa de reserva, Chrome/Edge/Firefox × escriptori/mòbil).

## Etapa 15 — Platges i cales, badies, caps i puntes ✅

Script: `eines/2c_costa.py` (inclòs a `construeix_tot.py`). Mapa final: **1,83 MB**

**Decisions de l'usuari (2026-11-17)**
- **«Costes» = caps i puntes**
- **Platges i cales en una sola capa**; les **badies, en una capa a part**
- Els noms en castellà es tradueixen, **menys «Platja del Mago»** (OSM ja en té aquest nom català)

**Dades** (`1_descarrega_osm.py`)
- [x] `osm_platges.json`: 456 `natural=beach` amb nom, amb polígon
- [x] `osm_cales.json`: 503 `natural=bay`
- [x] `osm_caps.json`: 484 `natural=cape`

**Platges i cales** → **671** (235 platges · 436 cales; Mallorca 276 · Menorca 210 · Eivissa 144 · Formentera 50 · Cabrera 6)
- [x] Una platja i una cala amb el mateix nom, a menys d'1 km, són **un sol element** (121 casos; p. ex. Cala Macarella = la cala + la platja)
  - La comparació és paraula per paraula, sense articles, partícules ni «Platja»: «Platja Cala Sant Vicent» = «Cala de Sant Vicent», «Platja des Trenc» = «es Trenc»
- [x] Categoria **Cala** si hi ha una badia o el nom diu cala, caló o racó. Si no, **Platja**. Si té platja i de quin tipus (sorra, còdols, grava, roca) segons OSM
- [x] Fora: 152 racons sense platja ni Wikidata que són llocs de pesca («Pesquera…», «Banyera…», «Cova…», «Clot…»)
- [x] El polígon de sorra es dibuixa (407 platges en tenen). L'etiqueta va a la cala (dins l'aigua) o al centre de la platja
- Ses Illetes de Formentera no hi és: a OSM no està marcada com a platja amb nom. Cala Comte és «**Platges de Comte**», que és el nom català

**Badies** → **7**: Palma, Alcúdia, Pollença, Fornells, Sant Antoni, Talamanca, Xarraca (noms que comencen per «Badia»)

**Caps i puntes** → **484** (72 caps · 412 puntes)

**Toponímia** (`territori.py`)
- [x] Traduïts:
  - Playa Caló Roig → **Caló Roig**
  - Playa Racó des Mart → **Racó des Mart**
  - Playa de Son Xoriguer → **Platja de Son Xoriguer**
  - Playa Arenal d'en Castell → **Platja de l'Arenal d'en Castell**
  - Portinatx Playa Porto → **Platja des Port de Portinatx**
  - La Calita → **sa Caleta**
  - Punta de San Llorenç → **Punta de Sant Llorenç**
  - s'Arenal de San Antonio → **s'Arenal de Sant Antoni**
  - Racó de San Josep → **Racó de Sant Josep**
- [x] Regles generals:
  - «Racò»/«Raco» → **Racó**; «Calò» → **Caló**
  - majúscula a cala, caló, racó, platja, punta, cap… a l'inici del nom
- [x] Puntuals:
  - «Cala de Sant Vicent o Cala San Vicente» → **Cala de Sant Vicent**
  - «Cala de Aubarca» → **Cala d'Aubarca**
  - «Portinatx S'Arenal Gros/Petit» → **s'Arenal Gros/Petit**
  - «S' Illiot des Rencli» → **s'Illot des Renclí**

**Viquipèdia** → platges i cales: 211 amb article (194 ca) · badies 4 · caps 24
- [x] Per a platges, «Platja de…» es compara sense «Platja» (així «Platja des Trenc» troba l'article «Es Trenc»)
- [x] **Cales i pobles amb el mateix article** (68 casos): es mira la descripció de l'article. Si parla d'un nucli de població i no d'una platja, **la platja no l'enllaça** i el poble sí (17 casos: Cala Millor, Cala d'Or, Cala Galdana, Can Pastilla, s'Arenal…). Si l'article és de la platja, l'enllacen tots dos

**Mapa** (`font/plantilla.html`)
- [x] Grup «Costa»:
  - Fars ✔
  - **Platges i cales** ✔
  - **Badies** ✔
  - **Caps i puntes** ☐ (n'hi ha 484 i atapeirien la costa)
- [x] Platges: sorra de color clar amb vora daurada (des del zoom 11), punt daurat i nom en marró. Cales sense platja: punt i nom en blau. Les platges grans es col·loquen primer
- [x] Badies: nom en cursiva blava dins la mar, del zoom 8,5 al 13
- [x] Caps i puntes: punt gris i nom en cursiva petita, des del zoom 12,5
- [x] Fitxa:
  - cala: «Platja: sí, de sorra» o «no»
  - platja: el tipus de platja
  - totes dues: la superfície de sorra
- [x] Cercador:
  - «macarella» → Cala Macarella
  - «trenc» → Platja des Trenc (de Campos)
  - «badia de palma»
  - «cap de formentor»
- [x] Cercador, altres millores:
  - Desempat: els llocs **amb article** van primer (abans sortia primer una «Platja es Trenc» de Menorca sense article)
  - Els torrents passen per davant de les platges («pareis» → Torrent de Pareis)
- [x] Llegenda compactada (títols de secció) perquè encara hi càpiga tot a 900 px

**Proves** (totes passen, als 3 navegadors)
- Clic a la sorra de la Platja des Trenc
- Cerques: macarella, macarelleta, trenc, badia de palma, cap de formentor
- Fitxes: Cala Macarella, Platja des Trenc, Platja del Mago, Badia de Palma
- La prova de fitxes ara espera l'estat final del resum (havia fallat dues vegades per pressa)

**Per revisar (opcional)**
- Accents diferents de l'article: «Cala Bóta» (art.: Bota), «Cala Caldés» (art.: Caldes), «Cala Carbò» (art.: Carbó)
- «Monte de oro» (Calvià) i «Ca los Camps» (Artà): noms propis dubtosos que no s'han tocat

## Etapa 16 — Espais protegits: espais naturals i reserves marines ✅

Scripts: `eines/1b_descarrega_ideib.py` i `eines/2d_espais_protegits.py` (inclosos a `construeix_tot.py`). Mapa final: **2,21 MB**

**Decisions (2026-11-17)**
- **Font oficial: IDEIB (Govern de les Illes Balears)**, no OpenStreetMap. A OSM hi falten la Serra de Tramuntana i diverses reserves marines, i n'hi ha de duplicades o mal etiquetades (64 elements desordenats)
- «Espais protegits» = els **espais naturals protegits** (parcs, paratges, reserves i monuments naturals) + les **reserves marines**
- **No hi va la Xarxa Natura 2000** (LIC/ZEPA/ZEC): són més de 100 àrees que se superposen i cobririen gairebé tota la costa. Es podria afegir com a capa apagada si es vol
- Dues capes, **terrestre** i **marina**: un parc amb part de terra i part de mar (Cabrera, Llevant, es Trenc…) és un sol element, i cada part va a la seva capa

**Dades** (`1b_descarrega_ideib.py`, serveis ArcGIS REST públics)
- [x] `ideib_enp.geojson`: `GOIB_NATURA_ENP_IB` capa 35, 26 polígons (part terrestre i part marina per separat) · © DG de Medi Natural i Gestió Forestal
- [x] `ideib_reserves_marines.geojson`: `GOIB_ReservesMarines` capa 1, 80 zones · © DG de Pesca i Medi Marí
- [x] El servidor ja simplifica a ≈ 5 m (`maxAllowableOffset`): 1,6 MB en lloc de 17 MB, i un minut menys

**Espais naturals** → **20** (7 parcs naturals, 1 parc nacional, 1 paratge, 6 reserves naturals, 2 reserves especials, 1 reserva integral, 2 monuments naturals)
- [x] Un element per codi d'espai; superfícies oficials (ha) de la part terrestre i de la marina
- [x] Norma vigent amb enllaç (BOIB/BOE): «Decret 7/2021», «Llei 2/2017», «Acord del Consell de Govern (16 de març de 2007)»…
- Ses Salines: el **parc natural** només té part marina a la IDEIB; la terra són les «Reserves naturals de ses Salines» (un altre element)

**Reserves marines** → **12** (de 79 zones; «Reserva Marina Illes Malgrats» no té geometria)
- [x] Les zones d'una reserva (reserva integral, usos restringits, veda…) s'ajunten. Les zones sense nom de reserva van a la que les conté: illa del Toro, Malgrats, illa del Sec i badia de Santa Ponça → **Ponent de Mallorca**; entorn dels illots dels Calafats → **sa Dragonera**
- [x] Fitxa: zones, gestió (estatal i/o autonòmica) i norma. La norma només surt de les zones amb el nom de la reserva i si l'any quadra amb la data (la IDEIB posa «Decret 26/2025» al Nord de Menorca, amb data del 2019 → s'hi queda el «Decret 26/2019»)
- [x] Noms **oficials**, com a la llista del Govern («Les reserves marines a les Illes Balears», web de reserves marines; hi diu que n'hi ha dotze i unes 66.750 ha; al mapa en sumen 66.323):
  - «Reserva Marina del Levante de Mallorca-Cala Rajada» → **Reserva Marina del Llevant de Mallorca** (inclou la de Cala Rajada, estatal)
  - «Reserva Marina costa nord-est Eivissa Tagomago» → **Reserva Marina de la costa nord-est d'Eivissa-Tagomago**
  - «Reserva Marina es Vedrà - Vedranell» → **Reserva Marina des Vedrà-Vedranell**
  - «Reserva marina punta de sa creu» → **Reserva Marina de la Punta de sa Creu**
  - «Reserva Marina del Ponent de Mallorca» → **Reserva Marina de les Illes del Ponent de Mallorca, el Toro, les Malgrats i el Sec** (Decret 26/2025)

**Geometria**: simplificada a 0,0002° (≈ 20 m). A terra es treuen les parts de menys de 0,5 ha (illots, retalls); a la mar es tapen els forats de menys de 2 ha (illots). 38 polígons, 366 KB

**Viquipèdia** → 16 espais naturals amb article (15 ca, 1 es); cap reserva marina en té
- [x] Ítems de Wikidata trobats pel codi WDPA (`P809`) i comprovats a mà (`WIKIDATA_ENP`)
- [x] Espais sense ítem propi: l'article del lloc (`WIKIPEDIA_ENP`): sa Dragonera → «Dragonera» (el títol del parc hi redirigeix), Torrent de Pareis, Fonts Ufanes, Serra de Tramuntana, Illots de Ponent d'Eivissa, Es Vedrà, Cap de Ferrutx; les reserves naturals de ses Salines → «Parc natural de ses Salines»
- [x] La regla «un article trobat pel títol no es repeteix» no compta els espais: el monument natural del Torrent de Pareis havia llevat l'enllaç al torrent

**Mapa** (`font/plantilla.html`)
- [x] Grup nou «Espais protegits», tot encès:
  - **Espais naturals terrestres** (19): verd translúcid amb vora verda
  - **Espais marins i reserves marines** (19): ratllat diagonal blau verdós amb vora
- [x] Noms en cursiva (verd a terra, blau verdós a la mar). Els grans (part principal ≥ 1.500 ha) des del zoom 9,5, per davant de cims i fars; els petits des del zoom 11,5, amb poca prioritat. Si el centre està ocupat, el nom pot anar a sobre o a sota
- [x] Clic: els noms de municipi, pobles, cims, platges, torrents i illots tenen prioritat; després, el fons de l'espai. Si n'hi ha dos de superposats, **guanya el més petit** (Reserva Natural de Cap Farrutx dins el Parc Natural de Llevant). Ressaltat de les dues parts (terra i mar) en passar-hi el ratolí
- [x] Fitxa: la figura com a categoria («Parc natural», «Reserva marina»…), municipis i illa, superfície terrestre i marina, zones, gestió i norma (enllaç)
- [x] Cercador: els espais van darrere platges i torrents del mateix nom («trenc» → Platja des Trenc; «pareis» → Torrent de Pareis) i s'enquadren sencers
- [x] Peu de la llegenda: «espais protegits: IDEIB (Govern de les Illes Balears)»
- MapLibre no admet el zoom dins un «case» (el gruix de vora ressaltat): `vora()` posa el «case» dins cada valor

**Proves** (totes passen, als 3 navegadors)
- Clics: Reserva Natural de Cap Farrutx (dins el parc de Llevant), Parc Natural de Llevant, Reserva Marina de la Badia de Palma, amb ressaltat
- Cerques: albufera des grau, parc nacional, reserva marina, tramuntana, mondrago; i una reserva amb la capa apagada (l'encén i l'enquadra)
- Fitxes: Parc Nacional de Cabrera (superfícies), Parc Natural de sa Dragonera, Reserva Marina del Ponent de Mallorca (norma)
- La prova de fitxes ara espera la fitxa **del lloc triat**: l'anterior es queda 200 ms a la pàgina mentre s'esvaeix i de vegades es prenia per bona

**Revisió (2026-11-17)** ✅
- [x] **Noms de les reserves marines**: comprovats amb la llista oficial del Govern i corregits (vegeu més amunt)
- [x] **Enllaços a la Viquipèdia**: la «Llista d'espais naturals de les Illes Balears» de la Viquipèdia enllaça igual el paratge de la Tramuntana («Serra de Tramuntana») i sa Dragonera («Dragonera»). Els articles de Dragonera, Torrent de Pareis, Fonts Ufanes, Illots de Ponent, Es Vedrà i Parc natural de ses Salines parlen de la protecció; els de Serra de Tramuntana i Cap de Ferrutx són del lloc protegit
  - Les reserves especials i integrals de la Tramuntana queden sense enllaç (la llista de la Viquipèdia també les enllaça a «Serra de Tramuntana», però l'article no en parla)
  - Cap Viquipèdia (ca, es, en) té articles de les reserves marines de les Balears
- [x] **Xarxa Natura 2000: fora**. Són 214 àrees (180 codis) que sumen 1,6 milions d'ha amb superposicions (més del triple de la terra de les Balears); les estatals («Canal de Menorca», «Canal de Ibiza», «Espacio marino…») cobreixen quasi tota la mar entre les illes. Si es volgués, una capa apagada només amb les de gestió autonòmica (`GOIB_NATURA_N2000_IB`, capes 9, 11 i 12)

## Etapa 17 — Patrimoni: talaiots, navetes i jaciments; castells; torres de defensa ✅

Scripts: `eines/1c_descarrega_patrimoni.py` i `eines/2e_patrimoni.py` (inclosos a `construeix_tot.py`). Mapa final: **2,42 MB**

**Decisions (2026-11-18)**
- **Font: Wikidata.** Hi ha els béns d'interès cultural de les Balears amb tipus, codi BIC, foto i article (2.221 ítems). OSM en té pocs i sense classificar
- Tres capes al grup nou «Patrimoni», totes enceses:
  - **Talaiots, navetes i jaciments**
  - **Castells i fortaleses**
  - **Torres de defensa i talaies**
- Jaciments: hi entren tots els talaiots, navetes, taules, poblats i dòlmens, i els altres jaciments **només si tenen article** (fora: ~940 jaciments genèrics sense article, sobretot del catàleg de Menorca)
- Fora: creus de terme, cases fortes i possessions, esglésies, santuaris i monestirs (aniran a «Santuaris, monestirs i ermites» i «Possessions»), i els fars (ja tenen capa)

**Dades** (`1c_descarrega_patrimoni.py`)
- [x] SPARQL (una consulta): ítems dins les Balears amb codi BIC (P808), protecció (P1435) o d'un tipus que interessa
- [x] Articles (ca, es, en) amb l'API de Wikidata en lots de 50: el SPARQL amb els articles era massa pesat (HTTP 429)
- [x] **Complement d'OSM**: jaciments, castells i torres que OSM enllaça a Wikidata però que allà no tenen codi BIC (38): **Pol·lència**, Ca na Costa, sa Caleta, Puig de sa Morisca, Calescoves, Torre de Sanitja… Es descarten si les coordenades no quadren (a més de 2 km)

**Classificació** (`2e_patrimoni.py`) → **684**
- Grup pel tipus de Wikidata (P31); si és genèric («monument», «torre») o no en té, pel nom o per l'etiqueta `historic` d'OSM
- Figura pel nom (que és més fiable que el tipus): «Poblat i hipogeus de Torre d'en Galmés» → Poblat
- **Jaciments: 531** (Talaiot 188 · Poblat 143 · Naveta 45 · Cova 41 · Dòlmen 8 · Taula 4 · Ciutat romana 2…) · Mallorca 312, Menorca 214, Eivissa 3, Formentera 2
- **Castells i fortaleses: 31** (Bellver, Alaró, Santueri, Capdepera, Castell del Rei, Sant Felip, la Mola, Almudaina, murades d'Eivissa…)
- **Torres: 122** (torres de defensa 94, torrasses 14, talaies 14) · Mallorca 54, Eivissa 38, Menorca 25, Formentera 5
- [x] Noms amb dues parts («Talaiot de Son Massot / Sa Barraca de l'Amo»): el primer és el nom; el segon surt a la fitxa com a «També» i també es pot cercar
- [x] Duplicats (mateix nom, o mateixa figura i mateix lloc, a < 500 m): 18. P. ex. «Poblat prehistòric» i «Poblat talaiòtic de Capocorb Vell»
- [x] Exclosos: ítems que són una llista, una illa o una muntanya (OSM enllaça la necròpolis de l'Illot des Porros a l'illot), si no són també de patrimoni
- [x] Majúscula a l'inici: torre, talaiot, naveta, castell… (`territori.py`); «Torre del puig de Missa» → «Torre del Puig de Missa»
- «Pol·lència» es manté així: és el títol de l'article de la Viquipèdia («Pol·lència (Mallorca)»)

**Viquipèdia** → 292 amb article (286 ca, 4 es, 2 en), tots per l'enllaç de Wikidata

**Mapa** (`font/plantilla.html`)
- [x] Icones dibuixades: talaiot (con de pedra, ocre), castell (merlets i porta, gris pissarra), torre (alta amb merlets, marró)
- [x] Zooms: castells des del 9,5 (per davant de cims i fars), torres des del 10,5, jaciments des de l'11,5 (poca prioritat; els que tenen article, primer)
- [x] Fitxa: la figura com a categoria («Talaiot», «Torre de defensa»…), «També», «Protecció: Bé d'interès cultural»
- [x] **Foto de Wikimedia Commons** (P18) quan el lloc no té article, o l'article no en té, amb el crèdit
- [x] Cercador: també per l'altre nom («barraca de l'amo» → Talaiot de Son Massot)
- [x] Peu de la llegenda: «patrimoni: Wikidata»

**Proves** (totes passen, als 3 navegadors)
- Cerques: bellver, naveta des tudons, pollencia, torre de fornells, barraca de l'amo
- Fitxes: Castell de Bellver, Naveta des Tudons, Talaiot de Son Massot («També»), Conjunt prehistòric del Puig d'en Canals (foto de Commons sense article)
- Clic a un castell (Bellver)

**Limitacions**
- Eivissa i Formentera tenen pocs jaciments: a Wikidata gairebé no hi són (ses Païsses de Cala d'Hort, Cap de Barbaria… només són a OSM, sense enllaç)
- Torres i castells que només són a OSM sense enllaç a Wikidata (Torre de Binibeca Vell, bateries…) no hi són

## Etapa 18 — Santuaris, monestirs i ermites; coves i avencs ✅

Scripts: `eines/2e_patrimoni.py` (santuaris, dins el patrimoni) i `eines/2f_coves.py` (nou). Dades: `1_descarrega_osm.py`
(`osm_santuaris.json`, `osm_coves.json`) i `1c_descarrega_patrimoni.py` (tipus nous). Mapa final: **2,64 MB**

**Decisions (2026-11-18)**
- Santuaris: capa nova al grup «Patrimoni». Coves: capa nova a «Relleu i aigua». Totes dues enceses
- Santuaris: santuaris, ermites, monestirs, cartoixes i esglésies rupestres, tots; **convents i oratoris només si tenen article** (molts són de ciutat)
- Coves: totes les entrades de cova amb nom d'OSM (catàleg espeleològic). Les **notables** (amb article o enllaç a Wikidata, i les turístiques) es veuen des del zoom 10,5; la resta (avencs, balmes…), des del 13,5
- Fora: mines, pedreres, fonts i clots; i les coves arqueològiques, que ja són a la capa de jaciments

**Dades**
- [x] Wikidata: tipus nous a la consulta (santuari, eremitori, ermita, monestir, convent, oratori, cova, cova turística…), comprovats amb una consulta de descoberta pels noms
- [x] OSM: `amenity=place_of_worship` amb nom de santuari, ermita, monestir, convent…, i `amenity|historic=monastery` (50); `natural=cave_entrance` amb nom (972)
- [x] Si el servei SPARQL limita la consulta (HTTP 429, demana esperar fins a 17 minuts), la construcció continua amb la llista anterior i avisa
- [x] El complement d'OSM també llegeix els santuaris i les coves que OSM enllaça a Wikidata

**Santuaris, monestirs i ermites** → **80** (Ermita 33 · Convent 19 · Santuari 14 · Monestir 7 · Oratori 5 · Cartoixa 1 · Església rupestre 1) · Mallorca 72, Menorca 6, Eivissa 2 · 55 amb article
- [x] De Wikidata (tipus o nom) i d'OSM (ermites i oratoris rurals que no hi són, com l'Ermita de Crestatx)
- [x] Duplicats entre les dues fonts: «So n'Amer» = «Son Amer»; «Nostra Senyora» i «Mare de Déu» no compten; la Basílica de Lluc és dins el Santuari de Lluc (una basílica o església a menys de 300 m d'un santuari)
- [x] Majúscula a l'inici: santuari, ermita, convent… («ermita de Sant Onofre» → «Ermita de Sant Onofre»). «Ermita de Santa Llucia» → **Llúcia**

**Coves i avencs** → **843** (Cova 600 · Avenc 168 · Balma 40 · Escletxa 27 · Cova turística 8) · 28 notables · Mallorca 781, Menorca 36, Eivissa 11, Formentera 11, Cabrera 4
- [x] Notables: Coves del Drach, dels Hams, d'Artà, de Campanet, de Gènova, Cova d'en Xoroi, es Culleram, Avenc de Son Pou, Cova des Pas de Vallgornera…
- [x] «Coves del Drach» va a les coves encara que a Wikidata també sigui un jaciment BIC (és una cova turística)
- [x] Noms: «Cueva» → «Cova»; «Cova d'en Besso o Genovesa» → nom + «També»
- [x] **«Coves del Drach» es manté** com a OSM (decisió de l'usuari), encara que la Viquipèdia i Wikidata diguin «Drac». L'ítem de Wikidata («coves del Drac») s'hi uneix perquè els noms s'assemblen (≥ 85 %) i són a menys de 500 m
- [x] Duplicats: el mateix nom a menys de 200 m (dues boques de la mateixa cova); les coves que ja són jaciments no es repeteixen

**Viquipèdia**: santuaris 55 amb article · coves 14 (13 ca, 1 es). Tots els enllaços vénen de Wikidata o d'OSM

**Patrimoni després de la nova consulta**: 533 jaciments, 31 castells, 127 torres (5 més que a l'etapa 17)

**Mapa** (`font/plantilla.html`)
- [x] Icones: capella amb creu (granat) i turó amb la boca fosca (marró)
- [x] Santuaris des del zoom 10,5, per davant de cims i fars; coves notables des del 10,5; la resta, des del 13,5 i amb poca prioritat
- [x] Fitxa: la figura («Ermita», «Cova turística», «Avenc»…), «També», foto de Commons si no hi ha article

**Proves** (totes passen, als 3 navegadors)
- Cerques: santuari de lluc, cartoixa, bonany (Vilafranca primer i l'ermita després), coves del drach, drac, hams, illa del toro
- Fitxes: Santuari de Lluc, Coves del Drach
- Clic a una cova (Coves del Drach)
- La prova del torrent apaga les coves: just al mig del Torrent de Pareis hi ha l'entrada de l'Avenc de la Figuera

## Etapa 19 — Rutes de senderisme (GR) i possessions ✅

Scripts: `eines/2g_rutes.py` (nou) i `eines/2e_patrimoni.py` (possessions). Dades: `1_descarrega_osm.py` (`osm_rutes.json`)
i `1c_descarrega_patrimoni.py` (possessions). Mapa final: **2,85 MB**. Després d'aquesta etapa, l'usuari va treure el límit de 3 MB

**Decisions (2026-11-18)**
- Rutes: grup nou «Rutes», amb la capa «Rutes de senderisme (GR)», encesa: GR 221, GR 222 i GR 223. Sense variants
- Possessions: capa nova al grup «Patrimoni», encesa, des del zoom 12. Totes les de Wikidata (només n'hi ha a Mallorca: a Menorca són «llocs», que és una altra classe)

**Rutes** (OSM, relacions `route=hiking|foot` amb `ref` GR 221/222/223) → **3**
- [x] **GR 221 · Ruta de Pedra en Sec**: la relació principal només té 47 km (el tram de Port d'Andratx a la Trapa i trams de Sóller); les etapes, la resta. Es dibuixen totes dues (179 km de línia) sense les 6 variants. **Longitud: 137 km** (la suma de les 8 etapes)
- [x] **GR 222 · Ruta Artà-Lluc**: 45 km (a OSM la ruta és incompleta)
- [x] **GR 223 · Camí de Cavalls**: 185 km
- [x] Simplificades a ≈ 8 m: 94 KB. Municipis per on passen (≥ 0,5 km), illa, etapes
- [x] Viquipèdia: les tres en català (GR 222 per la geocerca: «Ruta Artà - Lluc»)

**Possessions** (Wikidata, classe possessió Q2110788, amb el **cercador de l'API** —`haswbstatement`— perquè el SPARQL anava limitat) → **451**, totes a Mallorca, 285 amb article, 110 amb foto
- [x] Si l'ítem també és castell, torre, jaciment o santuari, va a aquell grup
- [x] Majúscula a l'inici: «ca s'Amitger» → «Ca s'Amitger» (ca, can, cas, cal, son). Apòstrof recte: «Ca n’Alou» → «Ca n'Alou»
- [x] Viquipèdia: 11 trobades per la geocerca, comprovades: 10 són articles de la possessió («cases de possessió d'Alaró»…). La de **Crestatx** anava a «Urbanització de Crestatx»: ara la comparació de noms no treu «urbanització», «barri» ni «poble» per al patrimoni, les coves, les rutes ni els espais

**Mapa** (`font/plantilla.html`)
- [x] Rutes: línia vermella discontínua damunt una vora blanca (com les marques dels GR) i el codi «GR 221» al llarg de la línia. Ressaltat en passar-hi el ratolí
- [x] Fitxa de ruta: «Sender de gran recorregut · GR 221», municipis, longitud i etapes
- [x] Possessions: icona de casa de pagès (verd oliva)
- [x] Cercador: les rutes també pel codi («gr 221»); s'enquadren senceres i la fitxa s'obre al mig del tram més llarg
- «cuber» ara dona primer la possessió «Cúber» (coincidència exacta) i després l'embassament

**Proves** (totes passen, als 3 navegadors)
- Cerques: cami de cavalls, gr 221, pedra en sec, raixa, son marroig; «cuber» actualitzada
- Fitxes: Camí de Cavalls (185 km), Ruta de Pedra en Sec (8 etapes), Raixa
- Clic damunt la línia del Camí de Cavalls
- La prova de fitxes va trobar un error: en triar una ruta al cercador, la fitxa no trobava on obrir-se (la geometria és una línia)

## Etapa 20 — Miradors i colls; transport (tren, ports i vaixells, aeroports) ✅

Scripts: `eines/2h_miradors_colls.py` i `eines/2i_transport.py` (nous). Dades: `1_descarrega_osm.py` (7 consultes noves).
Mapa final: **3,02 MB** (sense límit de mida des d'aquesta etapa: decisió de l'usuari)

**Decisions (2026-11-18)**
- Miradors i colls, en dues capes: **Colls** a «Relleu i aigua» (des del zoom 12,5) i **Miradors** al grup «Rutes i miradors» (abans «Rutes»), des de l'11,5
- Grup nou **«Transport»**: «Tren, metro i tramvia» (línies i estacions), «Ports i línies de vaixell», «Aeroports». Tot encès
- Font: OSM

**Miradors** → **191** (Mallorca 156, Menorca 24, Eivissa 7, Formentera 3, Cabrera 1)
- [x] Fora els que només es diuen «Mirador» i els noms que no són un topònim («es Vedra & Sunset view», «Vista Atardecer», «#9 es Refugi»). Majúscules arreglades («MIRADOR CALA NEGRA» → «Mirador Cala Negra»)
- [x] Fora els 36 que es diuen com el lloc on són i que ja és al mapa («Cap de Formentor», «Cala Mesquida», «Coves d'Artà»…): passaven per davant del lloc al cercador

**Colls** → **261** (Mallorca 244, Eivissa 11, Cabrera 5, Menorca 1) · 109 amb altitud (surt a sota del nom, com els cims)
- [x] Només els que el nom diu que són colls (coll, collet, collada, portell). Els «Pas de…» no hi van: són passos de camí, i molts són l'inici o el final d'un tram d'excursió («Pas de s'Ullastre (final)»)
- [x] «Coll d' en Salleres» → «Coll d'en Salleres»

**Tren, metro i tramvia** → **7 línies** (T1, T2, T3, M1, M2, Tren de Sóller, Tramvia de Sóller; un sentit per línia) i **53 estacions i parades**, amb les línies que hi passen
- [x] Línia fosca amb traços blancs, com als mapes; estacions amb icona de tren
- [x] A OSM, la relació de la **T1** du l'ítem de Wikidata de la **T2**: ara el número de la línia ha de sortir al títol de l'article, i la T1 queda sense enllaç

**Ports i línies de vaixell** → **21 línies** (Barcelona, València, Dénia, Gandia, Toló i Sète amb les illes; Palma–Eivissa, Palma–Maó, Ciutadella–Alcúdia, Eivissa–Formentera, Colònia de Sant Jordi–Cabrera, Port de Sóller–sa Calobra, Port d'Andratx–sa Dragonera), retallades al requadre del mapa
- [x] Fora les que només passen per la Mediterrània (Marsella–Tànger…) i els trasllats de menys de 4 km dins un port
- [x] **Ports**: els noms d'OSM no serveixen («Perugia», «Starfish Boat»…). Es calculen dels extrems de les línies: **7 ports** amb nom fix (Palma, Alcúdia, Maó, Ciutadella, Eivissa, la Savina, Sant Antoni) i **6 embarcadors** pel lloc més proper (del Port de Sóller, de sa Calobra, de la Colònia de Sant Jordi, de Cabrera, del Port d'Andratx, de sa Dragonera). La fitxa diu quines línies hi arriben
- [x] **61 ports esportius** (leisure=marina amb nom)
- [x] «Dènia» → «Dénia»; «Toulon» → «Toló»; «Maò» → «Maó»

**Aeroports** → **10**: Palma (PMI), Menorca (MAH), Eivissa (IBZ); aeròdroms de Son Bonet, Sant Lluís, Binissalem, Son Noviet, Portocristo i ses Salines; base d'hidroavions del Port de Pollença. La base aèria de Son Sant Joan és dins l'aeroport de Palma i no hi va. Codi IATA a la fitxa i al cercador («pmi»)

**Viquipèdia**: miradors 5 · colls 2 · estacions, ports i aeroports 37 · línies 6
- [x] Estacions i ports esportius **sense geocerca**: es diuen com el poble («Bunyola», «Port de Pollença») i en treien l'article del poble. Només l'enllaç de Wikidata o d'OSM

**Mapa** (`font/plantilla.html`)
- [x] Icones noves: coll (dues muntanyes i el pas), prismàtics, tren, àncora (ports amb línies), veler (ports esportius), avió
- [x] Línies de vaixell: discontínues blaves amb el nom al llarg; es poden clicar i ressaltar
- [x] Ports amb línies i aeroports per davant de cims, castells i santuaris (el santuari de la Bona Nova tapava el port de Palma)

**Proves** (totes passen, als 3 navegadors)
- Cerques: mirador des colomer, coll de soller, aeroport de menorca, pmi, port de palma, tramvia
- Fitxes: Port de Palma (línies), Aeroport de Menorca (MAH), Coll de Sóller (497 m), T1 (sense l'article de la T2)
- Clic damunt la via del tren (T3)

## Revisió funcional (2026-11-18) ✅

Revisió de tot el mapa després de les etapes 16-20 (30 capes, ~7.000 elements).

**Dades**
- [x] **Identificadors repetits entre capes** (la fitxa busca les dades per l'identificador i en mostraria les d'una altra capa): un node d'OSM era cala i port esportiu alhora («es Port», Cabrera) i un altre, coll i mirador («Coll des Vent»). Ara es queden només a una capa (cala; coll), i **la construcció s'atura** si mai n'hi ha cap de repetit
- [x] Apòstrof recte a tots els noms («Cala d’Or» → «Cala d'Or»), a `normalitza_nom`
- [x] Cap punt fora del requadre, cap enllaç mal format, cap nom buit
- [x] `pyflakes`: dos imports sobrers i una variable que tapava una funció (`prep`), arreglats
- [x] `revisa_mapa.py` ampliat a les capes noves (toponímia i distància a l'article). Només surt una distància a revisar (el Palmer, 2,2 km, enllaç de Wikidata) i tres noms: «Cova des Masdéu»/«es Masdéu» (l'article diu Masdeu) i «Puerto Portals» (nom comercial). Fora falses alarmes: «Torre de…» (també és català) i ’/' als títols

**Mapa** — prova nova `prova_totes_capes.py` (a la bateria):
- [x] Les 30 capes existeixen; cada casella les encén i les apaga; els comptes són nombres
- [x] 153 fitxes de mostra de 85 categories sense textos buits («undefined», «null», «NaN»)
- [x] El cercador troba 79 mostres de totes les col·leccions, i en triar-ne una s'obre la seva fitxa (punts, línies i polígons)
- [x] A les 23 capes de punts, tots els elements que es veuen es poden clicar al seu lloc
- [x] Cap error ni avís a la consola recorrent les illes amb totes les capes enceses
- [x] Llegenda: es desplaça bé a l'escriptori i al mòbil
- [x] Rendiment amb tot encès: càrrega 3,9 s; 18–127 fps (WebGL per programari); 0,85 ms per saber què hi ha sota el ratolí; 190 MB de memòria
- Les proves: `ves()` ara força un redibuixat (si el mapa no es movia, l'espera no acabava mai)

## Etapa 21 — Població dels nuclis; escut i bandera dels municipis ✅

Script: `eines/2j_poblacio_escuts.py` (nou, inclòs a `construeix_tot.py`)

- [x] **Població** a la fitxa de ciutats, viles, pobles i llogarets: «Població: 529 hab. (2025)»
  - Font: OSM (`population` i `population:date`, de l'INE; 291 nuclis, quasi tots del 2025) i Wikidata (P1082) si és més nova o OSM no en té (ara no n'aporta cap de nou)
  - 92 nuclis sense dades (sobretot llogarets i urbanitzacions petites)
- [x] **Escut** (66 de 67 municipis) i **bandera** (24) de Wikidata (P94, P41), a la dreta del títol de la fitxa del municipi, des de Wikimedia Commons
- [x] La consulta a Wikidata es guarda a `dades/wikidata_nuclis_municipis.json` (es refà amb `--actualitza-viquipedia`)
- [x] Proves: fitxa de Pina (població) i del municipi de Sóller (escut)

## Etapa 22 — Enllaç per compartir; filtre per illa i botons «Vés a…» ✅

- [x] **Illa de cada element**: `5_construeix.py` posa `il` a tots (lletres M, N, E, F, C) a partir de la propietat `illa`, de la geometria (caixes de cada illa) o de l'element del mateix identificador; Palma és «MC», ses Salines d'Eivissa i Formentera «EF», les línies de vaixell entre illes duen les dues
- [x] **Botons «Vés a…»** a la llegenda (Totes · Mallorca · Menorca · Eivissa · Formentera · Cabrera): hi van i filtren les capes; els comptes de la llegenda passen a ser de l'illa; nota «Només es mostren els llocs de …»
- [x] Cercador: amb una illa triada, els seus llocs primer; anar a un lloc d'una altra illa hi canvia el filtre
- [x] **Enllaç per compartir**: l'adreça duu l'estat (`#13/39.7724/2.7150&illa=mallorca&lloc=n624674984&base=clar&capes=…`) i es manté al dia; botó 🔗 davall del 🏠 que la copia (avís «Enllaç copiat»; si no es pot copiar, la mostra seleccionada; al mòbil, el menú de compartir)
- [x] Obrir un enllaç (o canviar l'adreça a mà) posa la vista, l'illa, el mapa base, les capes i la fitxa, sense tocar les preferències desades; en carregar la pàgina ja no es desa res
- [x] Prova nova `eines/proves/prova_enllac.py` (a `totes.py`)

## Etapa 23 — Mapes base satèl·lit i 1956; mesurar distàncies i altitud ✅

- [x] **Satèl·lit**: ortofoto PNOA de l'IGN (WMTS en la projecció del mapa web; ràpid)
- [x] **1956**: ortofoto del vol de 1956-57 de l'IDEIB (servei `export` reprojectat, rajoles de 512 px; ~1 s per rajola)
- [x] Selector de mapa base amb 4 opcions (2 × 2); atribució segons el mapa base; l'enllaç duu `base=satelit` o `base=1956`
- [x] MDT de l'ombrejat a z13 (a z14 hi ha una franja sense dades que travessa Menorca)
- [x] **Eina 📏 Mesura**: punts amb distància acumulada i altitud (MDT de l'IDEIB: Puig de Randa 536 m, OSM 540 m); total, altitud del darrer punt, desnivell +/− i perfil (Terrain Tiles z13, aproximats); altitud del cursor; Desfés/Retrocés, Esborra, Esc
- [x] Mentre es mesura, els clics no obren fitxes; en tancar-la tot torna a ser com abans
- [x] Prova nova `eines/proves/prova_mesura.py` (a `totes.py`)

## Etapa 12 — Publicació ✅ (2026-12-14)

- [x] Repositori públic a GitHub: https://github.com/Plow19/Mapa-de-Balears-Interactiu (branca `main`)
- [x] GitHub Pages des de `main` (arrel): **https://plow19.github.io/Mapa-de-Balears-Interactiu/**
- [x] `index.html` porta al mapa (`Mallorca_interactiu.html`) conservant l'enllaç (`#…`)
- [x] `README.md`: què és, com es refà, fonts i crèdits
- [x] `.gitignore`: fora `dades/captures/` i `__pycache__/`
- [x] Commits amb el correu privat de GitHub (configurat només en aquest repositori)
- [x] Comprovat des d'internet: dades, fitxa amb la Viquipèdia, enllaç compartit i satèl·lit
- [ ] (Pendent de decidir) Llicència del codi

---

## Idees per al futur (fora de l'abast actual)

- [ ] Platges
- [ ] Cims i muntanyes
- [ ] Fars
- [ ] Monuments i museus
- [ ] Població de cada nucli (Wikidata P1082) al popup
- [ ] Cercador avançat i filtres per illa

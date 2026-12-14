# Mapa interactiu de les Illes Balears — Pla de treball

Document d'orientació per construir el mapa. Recull les decisions preses, les dades verificades i com funciona.
L'estat detallat de cada etapa és a [ETAPES.md](ETAPES.md). Última actualització: 2026-11-11 (revisió exhaustiva).

---

## 1. Objectiu

Un mapa interactiu de les Illes Balears, a l'estil de [turismomallorca.com/mapa](https://www.turismomallorca.com/mapa), amb una llegenda lateral com la de [mapgenie.io](https://mapgenie.io/skyrim/maps/skyrim):

- En obrir el fitxer surt el mapa de les Balears sencer.
- **Llegenda a la dreta** per activar o desactivar capes.
- **Clic sobre un poble o sobre el seu nom** → finestreta amb el resum de l'article de la Viquipèdia i un enllaç a l'article.

## 2. Decisions preses

| Tema | Decisió |
|---|---|
| Fitxer final | **`Mallorca_interactiu.html`**, un sol fitxer que s'obre amb doble clic (les dades van incrustades dins). |
| Estil | Realista. **Dos mapes base a triar**: (a) amb relleu, (b) net i clar com el de turismomallorca. |
| Quins nuclis | **Tots** (ciutats, viles, pobles, llogarets), tinguin article o no. |
| Idioma de l'article | **Català → si no n'hi ha, castellà → si no n'hi ha, anglès.** |
| Clic | **Finestreta (popup)** amb títol, foto, resum i botó «Llegeix més a la Viquipèdia». |
| Capes (per ara) | Ciutats, viles, pobles, llogarets, termes municipals, comarques, illes i illots. |
| Relleu i aigua (2026-11-17) | **Muntanyes (≥ 500 m)**, **turons (< 500 m)** i **torrents** (torrents, rius i barrancs; sense comellars, comes ni síquies). Vegeu §6.5. |
| Embassaments i fars (2026-11-17) | Els 4 embassaments (no les basses de reg) i 42 fars, a la llegenda «Relleu i aigua» i «Costa». Vegeu §6.6. |
| Costa (2026-11-17) | **Platges i cales** en una sola capa (platja + cala del mateix nom = un element), **badies** a part i **caps i puntes**. Es tradueixen els noms en castellà, menys «Platja del Mago». Vegeu §6.7. |
| Espais protegits (2026-11-17) | **Espais naturals protegits** (parcs, paratges, reserves i monuments naturals) i **reserves marines**, de la **IDEIB** (Govern), no d'OSM. Dues capes: terrestre i marina (un parc amb terra i mar és un sol element). Sense Xarxa Natura 2000. Vegeu §6.8. |
| Patrimoni (2026-11-18) | **Wikidata** (béns d'interès cultural) + els que OSM hi enllaça. Tres capes: **talaiots, navetes i jaciments** (els genèrics només si tenen article), **castells i fortaleses**, **torres de defensa i talaies**. Foto de Commons si no hi ha article. Vegeu §6.9. |
| Santuaris i coves (2026-11-18) | **Santuaris, monestirs i ermites** al grup «Patrimoni» (Wikidata + OSM; convents i oratoris només amb article). **Coves i avencs** a «Relleu i aigua» (OSM `natural=cave_entrance` + Wikidata): les notables des del zoom 10,5, la resta des del 13,5. Vegeu §6.10. |
| Rutes i possessions (2026-11-18) | **Rutes de senderisme** (GR 221, GR 222, GR 223; OSM, sense variants) en un grup nou «Rutes». **Possessions** de Mallorca (Wikidata, 451) al grup «Patrimoni». Vegeu §6.11. |
| Miradors, colls i transport (2026-11-18) | **Colls** a «Relleu i aigua», **Miradors** a «Rutes i miradors» i grup nou **«Transport»** (tren/metro/tramvia, ports i línies de vaixell, aeroports). OSM. Sense límit de mida. Vegeu §6.12. |
| Població i símbols (2026-11-23) | **Població** a la fitxa de cada nucli (OSM `population`, de l'INE; Wikidata si és més nova) i **escut i bandera** dels municipis (Wikidata P94/P41, imatges de Commons). Script `eines/2j_poblacio_escuts.py`. |
| Enllaç i filtre per illa (2026-11-23) | L'**adreça** de la pàgina duu l'estat (`#zoom/lat/lon&illa=…&lloc=…&base=clar&capes=…`) i el botó 🔗 la copia. Botons **«Vés a…»** (Totes, Mallorca, Menorca, Eivissa, Formentera, Cabrera) que hi van i **filtren** les capes, els comptes de la llegenda i l'ordre del cercador. Cada element du `il` (lletres de les illes), calculat a `5_construeix.py`. |
| Satèl·lit, 1956 i mesura (2026-11-24) | Mapes base **Satèl·lit** (PNOA, IGN) i **1956** (IDEIB). Eina **📏 Mesura**: distància acumulada i altitud de cada punt (MDT de l'IDEIB, servei `identify` de `public/GOIB_Altimetria_IB`, capa 3; erra uns pocs metres), desnivell i perfil aproximats (Terrain Tiles z13, ~15 m per píxel; els cims hi surten uns metres més baixos), i l'altitud aproximada del cursor. |

## 3. Què fan els mapes d'exemple (investigació)

| Web | Tecnologia | Idea que n'agafam |
|---|---|---|
| turismomallorca.com/mapa | Mapbox GL (plataforma Civitatis) | Llista de categories amb icones (*Pueblos, Playa, Museo…*), cada element amb coordenades i enllaç. |
| mapgenie.io | MapLibre GL + rajoles pròpies | Llegenda lateral amb caselles, icones, comptadors, cercador, «mostra/amaga-ho tot». |
| witcher3map.com | Leaflet (codi obert) | Capes activables i popups sobre marcadors. |
| quartermaester.info | Google Maps API + imatge pròpia | Noms i regions dibuixats damunt el mapa. |

Patró comú: **mapa base de rajoles + capes de dades (punts / polígons) + llegenda que commuta capes + clic que obre informació.**

## 4. Tecnologia escollida

- **[Leaflet](https://leafletjs.com/) 1.9.4**: controls, popups i clics.
- **MapLibre GL 4.7.1** dins Leaflet (`@maplibre/maplibre-gl-leaflet` 0.0.22): dibuixa el mapa base vectorial **i les nostres capes**, amb detecció de col·lisions entre etiquetes.
  - ⚠️ El connector posa zoom de MapLibre = zoom de Leaflet − 1. Al codi s'escriuen zooms de Leaflet i `Z()` els converteix.
- Tot des d'unpkg, **amb versió fixa i hash d'integritat (SRI)**. Sense framework: HTML + CSS + JS dins un sol fitxer.
- Fitxes: es criden **en directe** a l'API REST de la Viquipèdia en clicar,
  `https://{lang}.wikipedia.org/api/rest_v1/page/summary/{títol}`
  (accepta CORS amb `*`, així que funciona també des de `file://`).
- Construcció i proves: Python 3.14 + `shapely` (geometria) + `playwright` (proves amb Chrome, Edge i Firefox).

## 5. Mapes base (actualitzat a l'etapa 6)

Se fa servir **OpenFreeMap** (vectorial, sense clau), dibuixat amb **MapLibre GL 4.7.1** dins Leaflet (`@maplibre/maplibre-gl-leaflet` 0.0.22).
Estil: `https://tiles.openfreemap.org/styles/liberty`, **sense capes `symbol`**: cap nom ni icona del mapa base. Els noms els posen les nostres capes.

| Opció | Com es fa |
|---|---|
| **Relleu** (per defecte) | Estil anterior + capa `hillshade` amb el MDT *Terrain Tiles* (`https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png`, Mapzen/AWS, sense clau), davall de l'aigua |
| **Clar** | Estil anterior sense ombrejat: net i clar, com el de turismomallorca |
| **Satèl·lit** (etapa 23) | Ortofoto **PNOA** de l'IGN (WMTS `GoogleMapsCompatible`, `https://www.ign.es/wmts/pnoa-ma`, CORS obert, CC BY 4.0), damunt el mapa base i davall de les nostres capes |
| **1956** (etapa 23) | Ortofoto del **vol de 1956-57** de l'IDEIB (`imatges/GOIB_Ortofoto_1956_IB`). Les seves rajoles són en UTM 31N (EPSG:25831), i per això cada rajola de 512 px es demana al servei `export` amb `bbox={bbox-epsg-3857}` (~1 s per rajola: va més lenta). Atribució: IDEIB/ICGIB, vol del CECAF |

Mar: `#a9cfe2`. Selector de mapa base a dalt de la llegenda (control segmentat de 2 × 2). Les ortofotos s'afegeixen ocultes (`afegeixOrtos`) i no descarreguen res fins que es trien.

MDT de *Terrain Tiles*: `maxzoom` 13, no 14. A z14 hi ha una franja sense dades (fila 6203) que travessa Menorca, i les dades de z13 són les mateixes.

Descartats (comprovat el 2026-11-11):
- CARTO: demana clau d'API
- tile.openstreetmap.org: bloqueja l'ús des d'un fitxer local (418)
- OpenTopoMap, Esri Topo/Street i IGN: porten els noms dibuixats a la imatge, i quedarien duplicats amb les nostres etiquetes

## 6. Dades: fonts i xifres verificades

Totes les dades es descarreguen **una sola vegada** amb un script i queden incrustades a l'HTML.

### 6.1 Nuclis de població: OpenStreetMap (Overpass)
- Consulta: `node["place"~"^(city|town|village|hamlet)$"]` dins les Balears.
- Resultat (nov. 2026): **384 nuclis** a OSM: 1 `city` (Palma), 16 `town`, 172 `village`, 195 `hamlet`. Al mapa en queden **383** (es descarta el node genèric «Marratxí»).
- Tenen `wikidata`: **146**; tenen `wikipedia`: 141. La resta s'ha de cercar (vegeu §7).
- Nom: s'usa `name:ca` si existeix; si no, `name`.
- **Categories (decidit amb l'usuari): per caps de municipi, no les d'OSM**, que són incoherents (Alcúdia és `village` i Cala en Porter és `town`):
  - **Ciutat** = Palma
  - **Vila** = els altres 66 caps de municipi (membre `admin_centre` de cada relació municipal; els 67 el tenen)
  - **Poble** = la resta de `town`/`village`
  - **Llogaret** = `hamlet`
- **Barris** (capa pròpia, desactivada per defecte): `dades/osm_barris.json` (511). Criteri: tots els `suburb` + els `quarter`/`neighbourhood` amb wikidata (≈ 90).

### 6.2 Termes municipals: OpenStreetMap
- `relation["boundary"="administrative"]["admin_level"="8"]` → **67 municipis** (53 Mallorca, 8 Menorca, 5 Eivissa, 1 Formentera).
- **Tots 67 tenen `wikipedia=ca:…` i `wikidata`.** Enllaç resolt directament.
- Geometria: `out geom` d'Overpass, muntada en polígons amb **shapely** (`pip install shapely`; ara no hi és instal·lat) i simplificada (~20–50 m) perquè el fitxer no pesi massa.
- Alternativa ràpida si costa: TopoJSON de `es-atlas@0.6.0/es/municipalities.json` (unpkg). Té els 67 municipis (codi INE `07xxx`), però amb poca resolució: no quadra bé amb la costa a zoom alt.

### 6.3 Comarques
No són oficials. A la Viquipèdia («Comarques de Mallorca») n'hi ha **6** per a Mallorca:

| Comarca | Municipis |
|---|---|
| **Palma** | Palma (inclou l'arxipèlag de Cabrera) |
| **Serra de Tramuntana** (13) | Andratx, Banyalbufar, Bunyola, Calvià, Deià, Escorca, Esporles, Estellencs, Fornalutx, Pollença, Puigpunyent, Sóller, Valldemossa |
| **Es Raiguer** (13) | Alaró, Alcúdia, Binissalem, Búger, Campanet, Consell, Inca, Lloseta, Mancor de la Vall, Marratxí, sa Pobla, Santa Maria del Camí, Selva |
| **Pla de Mallorca** (16) | Algaida, Ariany, Costitx, Lloret de Vistalegre, Llubí, Maria de la Salut, Montuïri, Muro, Petra, Porreres, Sant Joan, Santa Eugènia, Santa Margalida, Sencelles, Sineu, Vilafranca de Bonany |
| **Migjorn** (5) | Campos, Felanitx, Llucmajor, ses Salines, Santanyí |
| **Llevant** (5) | Artà, Capdepera, Manacor, Sant Llorenç des Cardassar, Son Servera |

Total: 53 municipis. Quadra amb OSM.
- Per a **Menorca, Eivissa i Formentera**, **cada illa fa de comarca** (decidit amb l'usuari). Comarques resultants: Menorca, Eivissa, Formentera.
- Geometria: **unió (dissolve) dels polígons municipals** de cada comarca amb shapely.
- Cada comarca té un color propi semitransparent i el nom al centre.
- Clic: article de la comarca (p. ex. «Es Raiguer» → article «El Raiguer», «Pla de Mallorca»).

### 6.4 Illes i illots: OpenStreetMap
**Consulta principal**
- ⚠️ **No s'ha de fer per àrea** (`ISO3166-2=ES-IB`). Així només en surten 36, perquè l'àrea administrativa deixa fora quasi tots els illots de mar endins.
- **Fer-la sempre amb bbox**: `nwr["place"~"^(island|islet)$"](38.55,1.0,40.2,4.45); out tags center;` (o `out geom` per a les formes).
- Resultat verificat (nov. 2026): **399 elements**:

  | Tipus | Quantitat |
  |---|---|
  | `island` | 15 (6 relacions, 5 vies, 4 nodes) |
  | `islet` | 384 (359 vies, 21 nodes, 4 relacions) |

  - **196** tenen nom (≈188 noms únics), **46** tenen wikidata i 36 tenen wikipedia.
  - La bbox no arriba a les Columbretes (lon 0,68) ni a la costa valenciana.
- Comprovat que hi són:
  - Illes: Mallorca, Menorca, Eivissa, Formentera, Cabrera, sa Dragonera, sa Conillera, Illa de s'Espalmador, Tagomago, Illa des Conills, Illa des Bosc.
  - Illots: s'Espardell, Illa de l'Aire, Illa d'en Colom, Illa del Rei, es Vedrà, es Vedranell, es Malgrat, Illa de ses Bledes, es Pantaleu, Illa dels Porros, Illa del Toro, es Penjats, na Moltona, na Foradada, Illa de ses Rates.

**Consulta complementària** (illots que no tenen l'etiqueta `place`)
- Alguns illots estan dibuixats només com a costa o roca, sense `place`. Per exemple, **ses Margalides** (`natural=coastline`) i **Illa Espartar** (`natural=bare_rock`, Q20106702).
- Consulta: `way["natural"="coastline"]["name"][!"place"]` + `way["natural"="bare_rock"]["name"~"^(Illa|Illot|Escull|…)"]` dins la mateixa bbox → **18 elements**.
- Filtres:
  - Quedar-se només amb **vies tancades** (el primer node igual que el darrer). Les obertes són trams de costa de l'illa gran (p. ex. «es Corral des Marbres», «Ses Piquetes»).
  - Descartar els que no són illots: «Moll de Ponent», «Sector Calvià».
  - Descartar els que ja surten a la consulta principal: Illa des Conills, sa Gorra, Escull de sa Conillera.
- Afegeixen unes **12–15 illetes** més: ses Margalides, s'Espartar, Illa d'en Forn, s'Espardelló, es Vaixell, Illa de Monfi, diversos esculls…

**Neteja**
- Hi ha **duplicats**: Menorca (node + relació), Formentera (2 relacions: Q31916364 i Q8349974), Illa de ses Bledes, Illa des Conills, Illa Plana, Illa des Pas, es Faralló, na Bosc…
  - Dedupicar per nom + proximitat (< 1 km). Quedar-se amb el polígon i, si n'hi ha diversos, el que tengui wikidata.
  - Ull: alguns noms repetits són illots diferents i llunyans (p. ex. «Illa Plana» n'hi ha més d'una). Aquests no s'han d'ajuntar.
- Formentera: verificar quin Q-id és l'illa i quin és el municipi o l'arxipèlag (l'illa ha de ser la de l'article «Formentera»).

**Visualització**
- Les 4 illes grans: nom gran en cursiva, sense polígon (la forma ja la dona el mapa base).
- Illes petites i illots **amb nom**: etiqueta en cursiva blava (estil de toponímia marina) a partir de z ≥ 11 (les illes petites de més de ~1 km², a partir de z ≥ 9). Clic → popup.
- Illots **sense nom** (~200): no es mostren.
- Els illots també passen per la resolució de Viquipèdia de §7. Amb només 46 wikidata, la majoria aniran per geocerca o quedaran sense article.

### 6.5 Muntanyes, turons i torrents (etapa 13)
- Cims: `nwr["natural"~"^(peak|hill)$"]` → 1.449 (875 amb nom). OSM no distingeix muntanya de turó (només 3 `hill`), i per això es classifiquen per **altitud: ≥ 500 m muntanya**. Es descarten els punts secundaris (espolons, «… E/W») i els cims que duen el nom d'una illa propera. Resultat: 199 muntanyes i 659 turons.
- Torrents: `way["waterway"~"^(river|stream)$"]["name"]` → 1.955 trams. Hi entren els noms `torrent*`, `riu`, `riera` i `barranc` (amb l'article davant opcional), i els `river`. Els trams del mateix nom a < 600 m s'ajunten. Resultat: 437 torrents (336 KB).
- Script: `eines/2b_relleu_aigua.py`.

### 6.6 Embassaments i fars (etapa 14)
- Embassaments: `water=reservoir` o `landuse=reservoir` amb nom (17). Només els que es diuen «Embassament…»: Gorg Blau, Cúber, Coma de Son Torrella i ses Comes.
- Fars: `man_made=lighthouse` (60). El nom es completa amb l'etiqueta catalana de Wikidata quan OSM només dona el lloc o és en castellà. Es descarten les llums sense nom de far ni Wikidata, i queden 42.
- Script: `eines/2b_relleu_aigua.py`.

### 6.7 Platges i cales, badies, caps i puntes (etapa 15)
- Platges: `natural=beach` amb nom (456, polígons). Cales: `natural=bay` (503, punts). Caps i puntes: `natural=cape` (484).
- Una platja i una cala amb el mateix nom (comparat paraula per paraula, sense articles ni «Platja») a < 1 km → un sol element. Les badies sense platja ni Wikidata que no es diuen cala/caló/racó/port… són llocs de pesca i no hi van.
- Badies: les 7 que es diuen «Badia…».
- Viquipèdia: si una cala comparteix article amb un poble i la descripció és d'un nucli de població, la cala queda sense enllaç.
- Script: `eines/2c_costa.py`. Resultat: 671 platges i cales, 7 badies, 484 caps i puntes.

### 6.8 Espais protegits (etapa 16)
- Font: **IDEIB** (Govern de les Illes Balears), serveis ArcGIS REST públics:
  - `GOIB_NATURA_ENP_IB/MapServer/35`: límits dels espais naturals protegits (26 polígons, terra i mar per separat)
  - `GOIB_ReservesMarines/MapServer/1`: límits de les reserves marines (80 zones)
  - Consulta: `…/query?where=1=1&outFields=*&outSR=4326&f=geojson&maxAllowableOffset=0.00005`
- OSM no serveix: hi falten la Serra de Tramuntana i reserves marines, i n'hi ha de duplicades.
- Les zones de cada reserva marina s'ajunten; les que no duen el nom d'una reserva van a la que les conté.
- Scripts: `eines/1b_descarrega_ideib.py` i `eines/2d_espais_protegits.py`. Resultat: 20 espais naturals i 12 reserves marines.

### 6.9 Patrimoni (etapa 17)
- Font: **Wikidata**. SPARQL per a la llista (ítems dins les Balears amb P808 codi BIC, P1435 protecció o d'un tipus de patrimoni) i `wbgetentities` per als articles. Més els ítems que OSM enllaça des de `historic=archaeological_site|castle|tower|martello_tower|fort` (Pol·lència, Ca na Costa, sa Caleta…).
- Classificació pel tipus (P31), pel nom i per l'etiqueta `historic` d'OSM. Jaciments genèrics només si tenen article.
- Scripts: `eines/1c_descarrega_patrimoni.py` i `eines/2e_patrimoni.py`. Resultat: 531 jaciments, 31 castells, 122 torres.

### 6.10 Santuaris i coves (etapa 18)
- Santuaris: Wikidata (tipus santuari, eremitori, ermita, monestir, convent, oratori) + OSM (`amenity=place_of_worship` amb nom de santuari, ermita…, i `monastery`). Duplicats entre fonts pel nom del lloc.
- Coves: OSM `natural=cave_entrance` amb nom (fora mines, pedreres, fonts i clots) + coves de Wikidata amb article. Notables: amb article o Wikidata, o turístiques.
- Scripts: `eines/2e_patrimoni.py` (santuaris) i `eines/2f_coves.py`. Resultat: 80 santuaris, 843 coves (28 notables).

### 6.11 Rutes i possessions (etapa 19)
- Rutes: OSM, relacions `route=hiking|foot` amb `ref` GR 221/222/223. La GR 221 = relació principal + les 8 etapes (sense variants); longitud = suma de les etapes.
- Possessions: Wikidata, classe possessió (Q2110788), amb el cercador de l'API (`haswbstatement:P31=Q2110788`) i `wbgetentities`.
- Scripts: `eines/2g_rutes.py` i `eines/2e_patrimoni.py`. Resultat: 3 rutes, 451 possessions.

### 6.12 Miradors, colls i transport (etapa 20)
- OSM: `tourism=viewpoint` i `natural=saddle|mountain_pass=yes` amb nom; relacions `route=train|tram|light_rail|subway`; vies `route=ferry` amb nom; `railway=station|halt|tram_stop`; `leisure=marina`; `aeroway=aerodrome`.
- Ports amb línies: calculats dels extrems de les línies de vaixell (7 ports grans amb nom fix, la resta embarcadors).
- Scripts: `eines/2h_miradors_colls.py` i `eines/2i_transport.py`. Resultat: 191 miradors, 261 colls, 7 línies de tren, 53 estacions, 21 línies de vaixell, 74 ports, 10 aeroports.

## 7. Resolució de l'article de la Viquipèdia (ca → es → en)

S'executa **en temps de construcció** (`eines/4_viquipedia.py`) i el resultat es guarda a `dades/wiki.json` (`{lang, titol, metode}` o `null`).

Per a cada element es prova primer en català, després en castellà i després en anglès. En cada idioma:
1. **Sitelink de Wikidata**, si l'element té `wikidata`. Es descarta si és una **redirecció** cap a un altre article (p. ex. Sant Francesc de s'Estany → Sant Josep).
2. **Etiqueta `wikipedia` d'OSM** en aquell idioma (també es descarta si és una redirecció).
3. **Geocerca**: articles amb coordenades a prop, amb el mateix nom normalitzat (sense accents, articles ni parèntesi de desambiguació).
   - Es consulta **per quadrats de 0,2°** (`list=geosearch&gsbbox=…`, fins a 500 articles per quadrat) i la comparació es fa en local. Una consulta per element feia saltar el límit de l'API («429 Too Many Requests»).
   - Radis: nuclis 3 km · barris 1,5 km · illes 2 km o més.
   - Regles estrictes: un escull ≠ l'illa del mateix nom. Un illot «Illa…/Illot…» només pot anar a un article que també ho digui. Un poble no pot anar a l'article d'un illot.
4. **Títol exacte** (només cims i torrents, perquè molts articles no tenen coordenades, com el del Torrent de Pareis). Condicions:
   - el nom ha de ser únic al mapa i l'article no pot ser una desambiguació
   - si té coordenades, han de ser a < 10 km; si no en té, la descripció ha de parlar de les Balears
   - una redirecció només val si la destinació s'assembla al nom
   - un article no es pot repetir a dos elements

Redireccions de Wikidata/OSM: es mantenen si apunten al mateix tema amb una altra grafia («Puig de sa Talaia» → «Puig de la Talaia») i es descarten si apunten a un altre tema («Penyals d'Honor» → «Comuna de Bunyola»).

A més:
- **Excepcions manuals** (`WIKI_MANUAL`) decidides per l'usuari, p. ex. el poble de Sant Josep → en:Sant Josep de sa Talaia.
- Comarques amb el títol posat a mà (`ARTICLES_COMARQUES`), p. ex. Es Raiguer → «El Raiguer».
- Sense article: la fitxa ofereix **«Cerca-ho a la Viquipèdia»** (una cerca, no un enllaç d'edició, perquè un nom repetit no obri l'article d'un altre lloc).
- Informes: `dades/informe_wiki.csv` (tots) i `dades/articles_per_crear.csv` (els que no tenen article en català).

Bones pràctiques amb les API:
- `User-Agent` propi, sense correu (quan hi hagi adreça pública, s'hi pot afegir).
- Wikidata per lots de 50.
- Com a màxim **1 consulta per segon** a la Viquipèdia, `maxlag=5`, i es respecta `Retry-After`.
- Memòria cau a `dades/cache_viquipedia.json`, **element per element** (ítem de Wikidata, títol, quadrat de geocerca): afegir elements nous només consulta el que és nou, i una execució normal tarda < 1 s. `construeix_tot.py --actualitza-viquipedia` l'esborra per tornar-ho a consultar tot.
- Overpass: reintents amb espera creixent i servidor alternatiu `overpass.kumi.systems`.

## 8. Comportament del mapa

> Resum del que hi ha implementat. Els valors exactes (zooms, colors, prioritats) són a [ETAPES.md](ETAPES.md), etapes 6–9, i al codi (`font/plantilla.html`).

### Llegenda (panell dret; al mòbil, calaix amb el botó «Cerca i capes»)

```
┌ Illes Balears ─────────────── × ┐
│ 🔍 Cerca un poble, municipi…  / │
├ Mapa base ──────────────────────┤
│ [ Relleu ] [ Clar ]             │
│ ▣ Totes les capes      25 de 30 │
├ ▣ POBLACIÓ ─────────────────────┤
│ ☑ ◉ Ciutat                   1  │
│ ☑ ● Viles                   66  │
│ ☑ ○ Pobles                 121  │
│ ☐ · Llogarets              195  │
│ ☐ ▪ Barris                 112  │
├ ▣ DIVISIONS ────────────────────┤
│ ☑ ┄ Termes municipals       67  │
│ ☐ ▦ Comarques                9  │
│ ☑ Aa Illes i illots        195  │
├ ▣ RELLEU I AIGUA ───────────────┤
│ ☑ ▲ Muntanyes (≥ 500 m)    199  │
│ ☐ ▲ Turons                 659  │
│ ☑ ⋀ Colls                  261  │
│ ☑ ∿ Torrents               437  │
│ ☑ ⬭ Embassaments             4  │
│ ☑ ◠ Coves i avencs         843  │
├ ▣ COSTA ────────────────────────┤
│ ☑ 🗼 Fars                   42  │
│ ☑ ⬭ Platges i cales       671  │
│ ☑ ◡ Badies                  7  │
│ ☐ ▸ Caps i puntes         484  │
├ ▣ ESPAIS PROTEGITS ─────────────┤
│ ☑ ▩ Espais naturals terr.  19  │
│ ☑ ▨ Espais marins i res.   19  │
├ ▣ PATRIMONI ────────────────────┤
│ ☑ ⏶ Talaiots, navetes…    533  │
│ ☑ ♜ Castells i fortaleses  31  │
│ ☑ ♖ Torres de defensa     127  │
│ ☑ ⛪ Santuaris i ermites    80  │
│ ☑ ⌂ Possessions           451  │
├ ▣ RUTES I MIRADORS ─────────────┤
│ ☑ ┅ Rutes de senderisme     3  │
│ ☑ ◎ Miradors              191  │
├ ▣ TRANSPORT ────────────────────┤
│ ☑ ┿ Tren, metro i tramvia   7  │
│ ☑ ⚓ Ports i línies vaixell 74 │
│ ☑ ✈ Aeroports              10  │
├─────────────────────────────────┤
│ Dades: © col·laboradors d'OSM   │
│ (ODbL) · Viquipèdia · IDEIB ·   │
│ Wikidata · data                 │
└─────────────────────────────────┘
(▣ = casella de tres estats: totes / cap / «–» algunes)
```

### Etiquetes i punts (MapLibre)
- Cada punt i el seu nom són **una sola peça**: si el nom no hi cap, el punt tampoc no surt.
- Zooms (Leaflet): ciutat sempre · viles ≥ 7 · pobles ≥ 9,5 · llogarets i barris ≥ 11,5 · noms de municipi ≥ 10 · illes petites ≥ 8,5 · illots ≥ 11 · illes grans < 10 · comarques < 10,5.
- Prioritat: ciutat > illes grans > comarques (si són actives) > viles > pobles > illes > llogarets > barris > illots.
- Illes grans: el nom va dins la mar, al costat de l'illa. Serra de Tramuntana: el nom va inclinat damunt una línia invisible.

### Fitxa (popup)
- S'obre de seguida amb la categoria, el nom i on és, i un esquelet animat mentre arriba el resum.
- Foto, resum (6 línies), botó «Llegeix-ne més a la Viquipèdia ↗» i crèdit CC BY-SA.
- Avís si l'article és en castellà o en anglès.
- Dades pròpies: municipis (cap, població, superfície), comarques (municipis, superfície), illes (superfície en km², ha o m²), cims (altitud), torrents (longitud), platges i cales, embassaments, i espais protegits (figura, superfície terrestre i marina, zones, gestió i norma amb enllaç).
- Contraccions catalanes: «Terme d'Andratx», «Terme des Castell».

### Altres
- Vista inicial: totes les Balears. Botó 🏠 per tornar-hi. `maxBounds` una mica més ample.
- **Enllaç per compartir** (etapa 22): l'adreça sempre duu la vista, l'illa triada, la fitxa oberta, el mapa base i les capes (només si no són les de sempre); el botó 🔗 la copia (al mòbil, el menú de compartir del sistema). Obrir un enllaç no canvia les preferències desades del visitant. Mentre el mapa no estigui publicat, l'enllaç és el del fitxer local.
- **Mesura** (etapa 23): botó 📏 davall del 🔗. Mentre és activa, cada clic afegeix un punt (no obre fitxes) i el doble clic no amplia. Etiqueta a cada punt amb la distància acumulada i l'altitud; panell amb la distància, l'altitud del darrer punt, el desnivell (+/−, amb un llindar de 5 m perquè el soroll del model no s'acumuli) i el perfil. Amb ratolí, una línia provisional fins al cursor i la seva altitud. «Desfés» o Retrocés treu el darrer punt, «Esborra» els treu tots, Esc o × tanca.
- **Filtre per illa** (etapa 22): botons «Vés a…» a la llegenda. Amaguen els llocs de les altres illes (filtre de MapLibre `["in", lletra, ["get", "il"]]` afegit al de cada capa), els comptes passen a ser de l'illa i el cercador hi posa davant els seus llocs. Si es tria al cercador un lloc d'una altra illa, el filtre passa a aquella illa. Cabrera té botó propi; el terme de Palma és a Mallorca i a Cabrera.
- Ressaltat del municipi, la comarca o l'illot en passar-hi el ratolí; el cursor indica què es pot clicar.
- Cercador amb autocompletat (accents i article indiferents), teclat (↑ ↓ Enter Esc) i drecera «/».
- Si el mapa base no carrega: **mapa de reserva** amb la terra dibuixada amb els municipis, i les dades es veuen igualment.
- Accessibilitat: contrast AA, `role="region"`, combobox ARIA al cercador, Esc tanca el calaix del mòbil, i es respecta `prefers-reduced-motion`.
- Atribucions: a la cantonada (Leaflet, OpenFreeMap, OpenMapTiles, col·laboradors d'OSM; segons el mapa base, Terrain Tiles, PNOA/IGN o IDEIB 1956; mentre es mesura, MDT de l'IDEIB i Terrain Tiles), al peu (OSM amb ODbL, Viquipèdia i IDEIB per als espais protegits) i a cada fitxa (CC BY-SA).

## 9. Estructura del projecte

```
Mapa Mallorca/
├── PLA.md                      ← aquest document
├── ETAPES.md                   ← checklist de progrés
├── Mallorca_interactiu.html    ← RESULTAT FINAL (generat)
├── font/
│   ├── plantilla.html          ← HTML/CSS/JS del mapa amb un marcador /*__DADES__*/
├── eines/
│   ├── comu.py                 ← HTTP, Overpass, Wikimedia, JSON UTF-8, camins
│   ├── territori.py            ← taules municipi→illa/comarca, normalització de noms, geometria
│   ├── revisa_osm.py           ← revisió de qualitat de les dades OSM (només llegeix)
│   ├── revisa_mapa.py          ← revisió final: toponímia, posició dels enllaços, articles per crear
│   ├── captura.py              ← captures de pantalla + errors de consola (Playwright)
│   ├── proves/                 ← proves automàtiques (Playwright); totes: python eines/proves/totes.py
│   ├── 1_descarrega_osm.py     ← etapa 2: Overpass → dades/osm_*.json
│   ├── 1b_descarrega_ideib.py  ← etapa 16: espais protegits de la IDEIB → dades/ideib_*.geojson
│   ├── 1c_descarrega_patrimoni.py ← etapa 17: patrimoni de Wikidata → dades/wikidata_patrimoni.json
│   ├── 2_neteja.py             ← etapa 3: nuclis, barris, illes nets
│   ├── 2b_relleu_aigua.py      ← etapes 13-14: cims, torrents, embassaments i fars
│   ├── 2c_costa.py             ← etapa 15: platges i cales, badies, caps i puntes
│   ├── 2d_espais_protegits.py  ← etapa 16: espais naturals i reserves marines
│   ├── 2e_patrimoni.py         ← etapes 17-18: talaiots i jaciments, castells, torres, santuaris
│   ├── 2f_coves.py             ← etapa 18: coves i avencs
│   ├── 2g_rutes.py             ← etapa 19: rutes de senderisme (GR)
│   ├── 2h_miradors_colls.py    ← etapa 20: miradors i colls
│   ├── 2i_transport.py         ← etapa 20: tren, ports i línies de vaixell, aeroports
│   ├── 3_geometries.py         ← etapa 4: municipis, comarques (dissolve), illes → GeoJSON simplificat
│   ├── 4_viquipedia.py         ← etapa 5: resolució ca→es→en + informe
│   ├── 5_construeix.py         ← etapa 10: incrusta dades a plantilla.html → Mallorca_interactiu.html
│   └── construeix_tot.py       ← tot el procés d'un cop (--actualitza per baixar dades noves, --proves)
└── dades/                      ← dades intermèdies (es poden regenerar)
    ├── osm_*.json              ← dades en brut (etapa 2)
    ├── nuclis.json · barris.json · barris_candidats.json · illes.json   (etapa 3)
    ├── municipis.geojson · comarques.geojson · illes.geojson           (etapa 4)
    ├── informe_wiki.csv                                                (etapa 5)
    └── revisio_enllacos.csv · articles_per_crear.csv                   (etapa 11)
```

- Python 3.14. Dependències: `shapely` (construcció) i `playwright` (proves; Firefox amb `python -m playwright install firefox`). Les peticions es fan amb `urllib` (biblioteca estàndard). Node.js (opcional) per comprovar la sintaxi del JavaScript.
- Mida de `Mallorca_interactiu.html`: **sense límit** (l'objectiu de 3 MB es va treure el 2026-11-18, decisió de l'usuari). Fa 2,85 MB amb l'etapa 19; la construcció en mostra la mida.

## 10. Fases de feina

> La checklist detallada i actualitzada és a **[ETAPES.md](ETAPES.md)**. Aquest apartat només n'és un resum.

1. **Dades OSM**: descarregar nuclis, municipis i illes (amb bbox). Revisar xifres i noms.
2. **Geometries**: polígons municipals, dissolve per comarques, simplificació. Comprovar que la suma de municipis per comarca és 53.
3. **Viquipèdia**: resolució ca → es → en i informe CSV. Revisar a mà els casos dubtosos de la geocerca.
4. **Plantilla HTML**: mapa, dos mapes base, llegenda, etiquetes per zoom, popups.
5. **Construcció** del fitxer únic i proves: doble clic des de l'Explorador, Chrome/Edge/Firefox, amplada de mòbil.
6. **Repàs**: noms en català correctes (`sa`/`ses`/`es` en minúscula com a la toponímia oficial), atribucions, rendiment amb tots els llogarets activats.

## 11. Pendents, limitacions conegudes i idees per al futur

**Fet:**
- [x] Comarques de Menorca i les Pitiüses: cada illa és una comarca (§6.3).
- [x] Llista d'illots revisada: consulta per bbox + consulta complementària (§6.4).

**Limitacions conegudes** (revisió exhaustiva del 2026-11-11):
- Cal **connexió a internet**: el mapa base, les lletres i la Viquipèdia són en línia (les dades del mapa van dins el fitxer).
- L'estil d'OpenFreeMap («liberty») no té versió fixa: si en canvien els noms de capa, l'ombrejat es podria col·locar en un altre lloc. Si no carrega, hi ha el mapa de reserva.
- L'API REST `rest_v1/page/summary` de la Viquipèdia és l'antiga: Wikimedia la vol substituir algun dia. Si deixa de funcionar, la fitxa mostra l'error i l'enllaç directe a l'article.
- Les fotos de les fitxes són miniatures de Wikimedia Commons sense el crèdit de l'autor (com fan les previsualitzacions de la mateixa Viquipèdia).
- No hi ha mode fosc ni enllaç directe a un lloc (p. ex. `…#Sóller`).

**Idees per al futur:**
- [ ] Enllaç directe a un lloc o a una vista (`#lloc` a l'adreça), útil per compartir.
- [ ] Esglésies; filtres per illa; Xarxa Natura 2000. (Cims i torrents: etapa 13. Embassaments i fars: etapa 14. Platges, cales, badies i caps: etapa 15. Espais protegits: etapa 16. Patrimoni: etapa 17. Santuaris i coves: etapa 18.)
- [ ] Publicació amb enllaç públic (GitHub Pages) i, llavors, afegir l'adreça al `User-Agent`.

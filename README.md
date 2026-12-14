# Mapa interactiu de les Illes Balears

Mapa de Mallorca, Menorca, Eivissa, Formentera i Cabrera amb pobles, llogarets, termes, comarques, muntanyes, torrents, platges, espais protegits, patrimoni, rutes, miradors i transport. Cada lloc obre una fitxa amb el resum de la Viquipèdia, en català si l'article existeix.

**Obre el mapa:** https://plow19.github.io/Mapa-de-Balears-Interactiu/

Tot el mapa és un sol fitxer, [`Mallorca_interactiu.html`](Mallorca_interactiu.html), amb les dades a dins. També funciona si el baixes i l'obres directament al navegador.

## Què hi ha

- **Llegenda** amb 30 capes en 8 grups. Cada capa es pot encendre o apagar, i diu quants llocs té.
- **Cercador** de pobles, cims, platges, monuments i altres llocs. Troba el nom amb o sense accents i article.
- **Mapes base:** relleu, clar, satèl·lit (PNOA) i ortofoto de 1956.
- **«Vés a…»:** et du a una illa i hi deixa només els seus llocs.
- **Enllaç per compartir:** l'adreça de la pàgina guarda la vista, les capes i la fitxa oberta.
- **Mesura de distàncies, altituds i desnivell**, amb el perfil del recorregut.
- Funciona al mòbil.

## Com es refà

Calen Python 3 (provat amb la 3.14) i [Shapely](https://shapely.readthedocs.io/). Per a les proves automàtiques també calen [Playwright](https://playwright.dev/python/) i Google Chrome; Edge i Firefox són opcionals.

```
pip install shapely playwright
python eines/construeix_tot.py                # refà el mapa amb les dades desades a dades/
python eines/construeix_tot.py --actualitza   # torna a baixar OSM, IDEIB i Wikidata i a consultar la Viquipèdia
python eines/construeix_tot.py --proves       # i al final executa les proves (uns 20 minuts)
```

Els passos van numerats a `eines/`:

| Pas | Què fa |
|---|---|
| `1*` | Baixa les dades d'OSM, de l'IDEIB i de Wikidata |
| `2*` | Les neteja i les classifica |
| `3` | Fa els termes, les comarques i les illes |
| `4` | Busca l'article de la Viquipèdia de cada lloc |
| `5` | Posa les dades dins la plantilla `font/plantilla.html` i fa el fitxer final |

La toponímia es corregeix a `eines/territori.py`. Les decisions del projecte són a [`PLA.md`](PLA.md) i la feina feta, etapa per etapa, a [`ETAPES.md`](ETAPES.md).

## Fonts i crèdits

- **Dades:** © col·laboradors d'[OpenStreetMap](https://www.openstreetmap.org/copyright), amb llicència [ODbL](https://opendatacommons.org/licenses/odbl/).
- **Espais protegits, ortofoto de 1956 i altituds:** [IDEIB](https://ideib.caib.es), del Govern de les Illes Balears. El vol de 1956-57 és del CECAF.
- **Patrimoni, població, escuts i banderes:** [Wikidata](https://www.wikidata.org). Les imatges són de [Wikimedia Commons](https://commons.wikimedia.org).
- **Textes de les fitxes:** [Viquipèdia](https://ca.wikipedia.org) i Wikipedia, amb llicència CC BY-SA.
- **Mapa base:** [OpenFreeMap](https://openfreemap.org) i [OpenMapTiles](https://www.openmaptiles.org/).
- **Relleu:** [Terrain Tiles](https://github.com/tilezen/joerd/blob/master/docs/attribution.md) (Mapzen/AWS).
- **Satèl·lit:** [PNOA](https://pnoa.ign.es), © Instituto Geográfico Nacional.
- **Biblioteques:** [Leaflet](https://leafletjs.com) i [MapLibre GL](https://maplibre.org).

## Llicència

El codi (eines, plantilla i el codi del mapa) és [MIT](LICENSE). Les dades conserven les seves llicències: les d'OpenStreetMap, també les que hi ha dins el mapa, són ODbL, els textos de la Viquipèdia són CC BY-SA i Wikidata és CC0.

"""Funcions compartides per tots els scripts de construcció del mapa.

Ús des d'un altre script de `eines/`:
    from comu import DADES, overpass, llegeix_json, desa_json, ...
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

# Windows fa servir cp1252 per defecte a la consola: forçam UTF-8 perquè
# els noms amb accents (Sóller, Santanyí, s'Espartar...) es vegin bé.
for _flux in (sys.stdout, sys.stderr):
    try:
        _flux.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

# ---------------------------------------------------------------- Camins

ARREL = Path(__file__).resolve().parent.parent
DADES = ARREL / "dades"
FONT = ARREL / "font"
EINES = ARREL / "eines"
SORTIDA_HTML = ARREL / "Mallorca_interactiu.html"

DADES.mkdir(exist_ok=True)

# ---------------------------------------------------------------- Constants

# La política de Wikimedia recomana posar-hi una forma de contacte (URL del projecte o correu).
# Quan el projecte tengui una adreça pública (etapa 12), afegiu-la aquí.
USER_AGENT = "MapaBalears/0.1 (projecte personal; mapa interactiu de les Illes Balears)"

# Caixa que conté totes les Balears (sud, oest, nord, est). Exclou les
# Columbretes (lon 0,68) i la costa valenciana. Vegeu PLA.md §6.4.
BBOX = (38.55, 1.0, 40.2, 4.45)
BBOX_OVERPASS = ",".join(str(x) for x in BBOX)

SERVIDORS_OVERPASS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]

# ---------------------------------------------------------------- JSON (UTF-8)


def llegeix_json(cami: Path | str) -> Any:
    with open(cami, encoding="utf-8") as f:
        return json.load(f)


def desa_json(cami: Path | str, dades: Any, compacte: bool = False) -> Path:
    """Desa en UTF-8 de manera atòmica: s'escriu a un fitxer temporal i després se substitueix l'original.
    Així, si l'script s'atura a mitges (p. ex. Ctrl+C), el fitxer anterior no queda espatllat."""
    cami = Path(cami)
    cami.parent.mkdir(parents=True, exist_ok=True)
    temporal = cami.with_name(cami.name + ".tmp")
    with open(temporal, "w", encoding="utf-8", newline="\n") as f:
        if compacte:
            json.dump(dades, f, ensure_ascii=False, separators=(",", ":"))
        else:
            json.dump(dades, f, ensure_ascii=False, indent=1)
    temporal.replace(cami)
    return cami


# ---------------------------------------------------------------- HTTP


class ErrorHTTP(RuntimeError):
    pass


def _peticio(url: str, dades: dict | None, timeout: float) -> bytes:
    cos = urllib.parse.urlencode(dades).encode("utf-8") if dades is not None else None
    req = urllib.request.Request(
        url,
        data=cos,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def get_json(
    url: str,
    params: dict | None = None,
    *,
    post: dict | None = None,
    intents: int = 5,
    espera: float = 5.0,
    timeout: float = 120.0,
) -> Any:
    """GET (o POST si `post`) que retorna JSON, amb reintents i espera creixent."""
    if params:
        url = f"{url}{'&' if '?' in url else '?'}{urllib.parse.urlencode(params)}"
    darrer_error: Exception | None = None
    for intent in range(1, intents + 1):
        retry_after = 0.0
        try:
            cru = _peticio(url, post, timeout)
            text = cru.decode("utf-8")
            if not text.lstrip().startswith(("{", "[")):
                # Overpass torna text pla quan va saturat (502/504 "at capacity").
                raise ErrorHTTP(f"Resposta no JSON: {text[:120]!r}")
            dades = json.loads(text)
            # L'API de Wikimedia pot respondre 200 amb un error de saturació dins el JSON.
            codi = dades.get("error", {}).get("code", "") if isinstance(dades, dict) else ""
            if codi in ERRORS_API_REINTENTABLES:
                raise ErrorHTTP(f"error de l'API: {codi}")
            return dades
        except (urllib.error.URLError, TimeoutError, ErrorHTTP, json.JSONDecodeError) as e:
            darrer_error = e
            if isinstance(e, urllib.error.HTTPError) and 400 <= e.code < 500 and e.code not in (408, 429):
                break  # error definitiu (p. ex. 400, 404): no té sentit tornar-ho a provar
            if isinstance(e, urllib.error.HTTPError) and e.headers.get("Retry-After", "").isdigit():
                retry_after = float(e.headers["Retry-After"])
            if intent < intents:
                t = max(espera * 2 ** (intent - 1), retry_after)
                print(f"  ! intent {intent}/{intents} fallit ({_resum_error(e)}); esper {t:.0f}s", file=sys.stderr)
                time.sleep(t)
    raise ErrorHTTP(f"No s'ha pogut obtenir {url[:100]}…: {darrer_error}")


# Errors que l'API de Wikimedia retorna dins un 200 quan va saturada: s'han de reintentar.
ERRORS_API_REINTENTABLES = {"cirrussearch-too-busy-error", "ratelimited", "maxlag", "internal_api_error_DBQueryError"}


def _resum_error(e: Exception) -> str:
    if isinstance(e, urllib.error.HTTPError):
        return f"HTTP {e.code}"
    return str(e)[:80]


# ---------------------------------------------------------------- Overpass


def overpass(consulta: str, *, timeout_servidor: int = 120) -> dict:
    """Executa una consulta Overpass QL provant tots els servidors per torns.

    La consulta ha de ser el cos sense la capçalera `[out:json]`; s'hi afegeix aquí.
    """
    q = f"[out:json][timeout:{timeout_servidor}];\n{consulta}"
    errors = []
    for ronda in range(3):
        for servidor in SERVIDORS_OVERPASS:
            try:
                return get_json(servidor, post={"data": q}, intents=2, espera=10, timeout=timeout_servidor + 30)
            except ErrorHTTP as e:
                errors.append(f"{servidor}: {e}")
                print(f"  ! {servidor} no respon; prov el següent", file=sys.stderr)
        t = 30 * (ronda + 1)
        print(f"  ! cap servidor Overpass disponible; esper {t}s (ronda {ronda + 1}/3)", file=sys.stderr)
        time.sleep(t)
    raise ErrorHTTP("Overpass no disponible:\n" + "\n".join(errors))


# ---------------------------------------------------------------- Wikimedia


def api_viquipedia(lang: str, **params) -> dict:
    """Crida l'API d'acció (`w/api.php`) de la Viquipèdia de l'idioma `lang`."""
    params = {"format": "json", "formatversion": "2", "maxlag": "5", **params}
    resultat = get_json(f"https://{lang}.wikipedia.org/w/api.php", params, intents=7, espera=10, timeout=60)
    time.sleep(1.0)  # cortesia amb els servidors de Wikimedia (una consulta per segon)
    return resultat


def api_wikidata(**params) -> dict:
    params = {"format": "json", "formatversion": "2", **params}
    resultat = get_json("https://www.wikidata.org/w/api.php", params, espera=2, timeout=60)
    time.sleep(0.1)
    return resultat


def per_lots(seq: list, mida: int = 50):
    """Divideix una llista en trossos de `mida` (les API de Wikimedia accepten 50 ids)."""
    for i in range(0, len(seq), mida):
        yield seq[i : i + mida]


# ---------------------------------------------------------------- Diversos


def titol(text: str) -> None:
    print(f"\n=== {text} ===")


if __name__ == "__main__":
    # Prova ràpida: python eines/comu.py
    titol("Prova de comu.py")
    print("Arrel:", ARREL)
    r = overpass(f'node["place"="city"]({BBOX_OVERPASS});out tags;')
    print("Overpass OK:", [e["tags"].get("name") for e in r["elements"]])
    w = api_wikidata(action="wbgetentities", ids="Q8828", props="sitelinks", sitefilter="cawiki")
    print("Wikidata OK:", w["entities"]["Q8828"]["sitelinks"]["cawiki"]["title"])
    v = api_viquipedia("ca", action="query", titles="Sóller", prop="coordinates")
    print("Viquipèdia OK:", v["query"]["pages"][0]["title"], v["query"]["pages"][0].get("coordinates"))
    p = DADES / "_prova.json"
    desa_json(p, {"nom": "Santanyí", "illa": "s'Espartar"})
    assert llegeix_json(p)["nom"] == "Santanyí"
    p.unlink()
    print("JSON UTF-8 OK")

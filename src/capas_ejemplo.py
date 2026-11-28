"""Escribe las capas del mapa del ejemplo en web/datos/ejemplo/ (orden #66, etapa 1).

Son las del contrato de datos, con cifras ficticias y `"ejemplo": true`:

- `relieve/`: teselas terrarium de un relieve sintético, una ladera que sube hacia el noreste
  y una loma al noreste de la escuela, codificadas con `src.relieve.terrarium_encode` y
  `write_png`, y su `relieve.json`. La altura en el punto es la de `ejemplo/escuela.json`.
- `edificios.geojson`, `calor.geojson` y `agua.geojson`: los volúmenes, los cuadros de calor y
  las líneas de agua de `web/direcciones/escuela-esquema.json`, colocados en el punto del
  ejemplo, 13,7; −89,2. El agua del esquema baja hacia la esquina suroeste, y la ladera también.
- `cobertura.png` y `capas.json`: una cobertura del suelo inventada con cuatro clases de
  WorldCover, con sus colores de `src.capas.PALETA`.

Nada de esto sale de NASADEM, Landsat, WorldCover ni Open Buildings, y ningún archivo lo
pretende: cada uno lleva el aviso de que sus cifras son ficticias.

Uso, desde la raíz del repositorio:

    python -m src.capas_ejemplo
"""

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

from src.capas import PALETA, poligono, posicion
from src.recortes import RAIZ, generado, guardar_json
from src.relieve import (
    inward_bounds,
    pixel_centers,
    quantize,
    terrarium_encode,
    tiles_for,
    write_png,
)

ESQUEMA = "web/direcciones/escuela-esquema.json"
DESTINO = "web/datos/ejemplo"
REPO = "https://github.com/jofavalle/sarcae-lat/blob/main/"
COMANDO = "python -m src.capas_ejemplo"

# El punto del ejemplo (docs/contrato-datos.md) y su altura, la de ejemplo/escuela.json.
LAT, LON = 13.7, -89.2
ALTITUD_M = 412.3

# El recorte: un cuadrado de 1,2 km de lado centrado en la escuela, que cubre los cuadros de
# calor del esquema (700 × 500 m) con margen.
MEDIO_LADO_M = 600.0
ZOOMS = (13, 14, 15)
PRECISION_M = 0.25

# El relieve sintético, en metros sobre la altura de la escuela: una ladera que sube hacia el
# noreste, un 3,5 % hacia el este y un 5 % hacia el norte, y una loma de 30 m al noreste.
LADERA = (0.035, 0.05)
LOMA = {"x": 320.0, "y": 260.0, "alto_m": 30.0, "sigma_m": 130.0}

# La cobertura: celdas de 10 m, como las de WorldCover.
CELDA_COBERTURA_M = 10.0

# Lo inventado del calor y del agua, que el esquema no trae.
ESCENAS = 20
LANDSAT = {"periodo": {"desde": "2024-01-01", "hasta": "2025-12-31"},
           "escenas": ESCENAS, "hora_local": "10:15"}
# Celdas que desaguan en el extremo aguas abajo de cada línea del esquema; la última junta
# las otras tres y la canaleta.
ACUMULACION = (60, 75, 55, 210)
PUNTO_BAJO = {"relleno_m": 0.5, "area_m2": 60}

AVISO = ("Capas de ejemplo con cifras ficticias: un relieve sintético, con una ladera y una "
         "loma, y el esquema de una escuela tipo colocado en el punto del ejemplo. No son de "
         "ninguna escuela ni salen de NASADEM, Landsat, WorldCover ni Open Buildings.")
LIMITE_AGUA = ("Ejemplo: las líneas están dibujadas a mano sobre el esquema de una escuela tipo, "
               "no calculadas sobre un relieve. Muestran por dónde tendería a correr el agua y "
               "dónde tiende a juntarse; no simulan caudal ni profundidad.")
LIMITE_CALOR = ("Ejemplo: temperaturas de superficie inventadas. Landsat estima la de techos y "
                "suelos cuando pasa el satélite, no la del aire.")
LIMITE_EDIFICIOS = ("Ejemplo: volúmenes de una escuela tipo, dibujados a mano: solo contornos y "
                    "alturas. Las alturas de los edificios reales son estimaciones.")


def _sha256(texto: str) -> str:
    return "sha256:" + hashlib.sha256(texto.encode("utf-8")).hexdigest()


def fuentes(texto_esquema: str) -> list:
    return [{
        "nombre": "SARCAE-LAT, capas de ejemplo del mapa",
        "version": "1",
        "licencia": "CC-BY-4.0",
        "url": REPO + "src/capas_ejemplo.py",
        "atribucion": "Capas de ejemplo de SARCAE-LAT, con cifras ficticias",
    }, {
        "nombre": "Esquema de una escuela tipo, dibujo del equipo Itzpapálotl",
        "version": _sha256(texto_esquema),
        "licencia": "CC-BY-4.0",
        "url": REPO + ESQUEMA,
    }]


def cabecera(fs: list, procedencia: dict) -> dict:
    return {"contrato": 1, "ejemplo": True, "aviso": AVISO, "generado": procedencia,
            "fuentes": fs}


# Metros locales y grados, como en web/direcciones/mapa.js: x hacia el este, y hacia el norte.

M_POR_GRADO_LAT = 110540.0
M_POR_GRADO_LON = 111320.0 * math.cos(math.radians(LAT))


def a_lonlat(x, y):
    return LON + np.asarray(x) / M_POR_GRADO_LON, LAT + np.asarray(y) / M_POR_GRADO_LAT


def a_metros(lon, lat):
    return (np.asarray(lon) - LON) * M_POR_GRADO_LON, (np.asarray(lat) - LAT) * M_POR_GRADO_LAT


def recorte() -> dict:
    (oeste, este), (sur, norte) = a_lonlat([-MEDIO_LADO_M, MEDIO_LADO_M],
                                           [-MEDIO_LADO_M, MEDIO_LADO_M])
    return {"oeste": float(oeste), "este": float(este), "sur": float(sur), "norte": float(norte)}


# El relieve

def _loma(x, y):
    r2 = (np.asarray(x) - LOMA["x"]) ** 2 + (np.asarray(y) - LOMA["y"]) ** 2
    return LOMA["alto_m"] * np.exp(-r2 / (2 * LOMA["sigma_m"] ** 2))


def altura(x, y):
    """La altura sintética en metros: `ALTITUD_M` en la escuela, el origen."""
    x, y = np.asarray(x, dtype="float64"), np.asarray(y, dtype="float64")
    return ALTITUD_M + LADERA[0] * x + LADERA[1] * y + _loma(x, y) - _loma(0.0, 0.0)


def teselas() -> dict:
    """Las teselas que cubren el recorte, como {"z/x/y.png": rgb}."""
    caja = recorte()
    salida = {}
    for z in ZOOMS:
        for x, y in tiles_for(caja, z):
            lon, lat = pixel_centers(z, x, y)
            mx, my = a_metros(lon, lat)
            salida[f"{z}/{x}/{y}.png"] = terrarium_encode(quantize(altura(mx, my), PRECISION_M))
    return salida


def relieve(fs, procedencia, nombres) -> dict:
    caja = recorte()
    malla = np.linspace(-MEDIO_LADO_M, MEDIO_LADO_M, 241)
    gx, gy = np.meshgrid(malla, malla)
    alturas = altura(gx, gy)
    return {
        **cabecera(fs[:1], procedencia),
        "escuela": "ejemplo",
        "granulos": ["sintetico"],
        "bounds": inward_bounds(caja),
        "minzoom": min(ZOOMS),
        "maxzoom": max(ZOOMS),
        "precision_m": PRECISION_M,
        "altitud_escuela_m": round(float(altura(0.0, 0.0)), 1),
        "punto": {"lat": LAT, "lon": LON},
        "lado_km": 2 * MEDIO_LADO_M / 1000,
        "relieve": {"ladera": {"este": LADERA[0], "norte": LADERA[1]}, "loma": LOMA},
        "proyeccion": "EPSG:3857",
        "codificacion": "terrarium",
        "tamano_px": 256,
        "elevacion_recorte_m": {"min": math.floor(alturas.min()),
                                "max": math.ceil(alturas.max())},
        "teselas": sorted(nombres),
    }


# Las capas del esquema

def _rect(x0, y0, x1, y1):
    xs, ys = a_lonlat([x0, x1, x1, x0, x0], [y0, y0, y1, y1, y0])
    return poligono([list(zip(xs.tolist(), ys.tolist()))])


def _linea(puntos):
    xs, ys = a_lonlat([p[0] for p in puntos], [p[1] for p in puntos])
    return [posicion(xy) for xy in zip(xs.tolist(), ys.tolist())]


def _coleccion(fs, procedencia, rasgos, **metadatos):
    return {"type": "FeatureCollection",
            "metadatos": {**cabecera(fs, procedencia), **metadatos},
            "features": rasgos}


def edificios(esquema, fs, procedencia) -> dict:
    rasgos = [{"type": "Feature",
               "properties": {"altura": round(float(v["altura"]), 1), "base": 0.0,
                              "altura_supuesta": False},
               "geometry": {"type": "Polygon",
                            "coordinates": _rect(v["x0"], v["y0"], v["x1"], v["y1"])}}
              for v in esquema["volumenes"]]
    return _coleccion(fs, procedencia, rasgos, limite=LIMITE_EDIFICIOS)


def calor(esquema, fs, procedencia) -> dict:
    e = esquema["entorno_calor"]
    lado = e["lado_m"]
    rasgos = []
    for i, fila in enumerate(e["valores"]):           # de sur a norte
        for j, t in enumerate(fila):                  # de oeste a este
            x0, y0 = e["x0"] + j * lado, e["y0"] + i * lado
            rasgos.append({"type": "Feature",
                           "properties": {"t_superficie_c": round(float(t), 1),
                                          "n_escenas": ESCENAS, "sin_dato": False},
                           "geometry": {"type": "Polygon",
                                        "coordinates": _rect(x0, y0, x0 + lado, y0 + lado)}})
    return _coleccion(fs, procedencia, rasgos, limite=LIMITE_CALOR)


def agua(esquema, fs, procedencia) -> dict:
    a = esquema["agua"]
    if len(a["lineas"]) != len(ACUMULACION):
        raise ValueError("el esquema no tiene las líneas de agua que espera ACUMULACION")
    rasgos = [{"type": "Feature",
               "properties": {"tipo": "escorrentia", "acumulacion_celdas": n},
               "geometry": {"type": "LineString", "coordinates": _linea(linea)}}
              for linea, n in zip(a["lineas"], ACUMULACION)]
    lon, lat = a_lonlat(*a["punto_bajo"])
    rasgos.append({"type": "Feature",
                   "properties": {"tipo": "punto_bajo", **PUNTO_BAJO},
                   "geometry": {"type": "Point", "coordinates": posicion((float(lon), float(lat)))}})
    return _coleccion(fs, procedencia, rasgos, limite=LIMITE_AGUA)


# La cobertura

def clase_cobertura(x, y):
    """La clase de WorldCover inventada de cada celda, por su centro en metros."""
    x, y = np.asarray(x), np.asarray(y)
    clase = np.full(np.broadcast(x, y).shape, 30, dtype=np.int16)        # pastos
    clase = np.where(y < -250, 40, clase)                                # cultivos al sur
    clase = np.where((np.abs(x) < 260) & (np.abs(y) < 200), 50, clase)   # el barrio
    r = np.hypot(x - LOMA["x"], y - LOMA["y"])
    return np.where(r < 200, 10, clase)                                  # arbolado en la loma


def cobertura():
    n = int(2 * MEDIO_LADO_M / CELDA_COBERTURA_M)
    centros = -MEDIO_LADO_M + CELDA_COBERTURA_M * (np.arange(n) + 0.5)
    gx, gy = np.meshgrid(centros, centros[::-1])     # la fila 0 es la del norte
    clases = clase_cobertura(gx, gy)
    colores = {c: list(bytes.fromhex(PALETA[c][1][1:])) for c in np.unique(clases).tolist()}
    rgb = np.zeros((n, n, 3), dtype=np.uint8)
    for c, color in colores.items():
        rgb[clases == c] = color
    leyenda = [{"clase": c, "nombre": PALETA[c][0], "color": PALETA[c][1]} for c in sorted(colores)]
    caja = recorte()
    esquinas = [posicion(xy) for xy in ((caja["oeste"], caja["norte"]), (caja["este"], caja["norte"]),
                                       (caja["este"], caja["sur"]), (caja["oeste"], caja["sur"]))]
    return rgb, leyenda, esquinas


def documentos(raiz: Path, procedencia: dict) -> tuple:
    """Lo que se escribe: ({nombre: JSON}, {tesela: rgb}, rgb de la cobertura)."""
    texto = (raiz / ESQUEMA).read_text(encoding="utf-8")
    esquema = json.loads(texto)
    fs = fuentes(texto)
    mosaico = teselas()
    rgb, leyenda, esquinas = cobertura()
    ed = edificios(esquema, fs, procedencia)
    capas = {
        **cabecera(fs, procedencia),
        "cobertura": {"esquinas": esquinas},
        "clases": leyenda,
        "landsat": LANDSAT,
        "edificios": {"con_altura": len(ed["features"]), "sin_altura": 0},
    }
    jsons = {
        "relieve/relieve.json": relieve(fs, procedencia, mosaico),
        "edificios.geojson": ed,
        "calor.geojson": calor(esquema, fs, procedencia),
        "agua.geojson": agua(esquema, fs, procedencia),
        "capas.json": capas,
    }
    return jsons, mosaico, rgb


def escribir(raiz: Path, procedencia: dict) -> list:
    destino = raiz / DESTINO
    jsons, mosaico, rgb = documentos(raiz, procedencia)
    carpeta = destino / "relieve"
    sobran = sorted(p.relative_to(carpeta).as_posix() for p in carpeta.rglob("*.png")
                    if p.relative_to(carpeta).as_posix() not in mosaico) if carpeta.is_dir() else []
    if sobran:
        sys.exit(f"{carpeta.relative_to(raiz).as_posix()} tiene teselas que este script no escribe "
                 f"({', '.join(sobran)}): se quitan a mano antes de regenerar.")
    for nombre, matriz in mosaico.items():
        write_png(carpeta / nombre, matriz)
    write_png(destino / "cobertura.png", rgb)
    for nombre, datos in jsons.items():
        (destino / nombre).parent.mkdir(parents=True, exist_ok=True)
        guardar_json(destino / nombre, datos)
    return [f"relieve/{n}" for n in sorted(mosaico)] + ["cobertura.png", *jsons]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.parse_args(argv)
    escritos = escribir(RAIZ, generado(COMANDO))
    teselas_n = sum(n.endswith(".png") and n.startswith("relieve/") for n in escritos)
    print(f"{teselas_n} teselas de relieve (zum {min(ZOOMS)} a {max(ZOOMS)}), cobertura.png y "
          f"{len(escritos) - teselas_n - 1} JSON, escritos en {DESTINO}")
    print(f"altura en el punto: {altura(0.0, 0.0):.1f} m")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

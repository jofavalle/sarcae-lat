"""Recorte versionado de CHIRPS v3.0 diario de cada escuela, desde la exportación de Earth Engine.

Lee los tres CSV que exporta `gee/chirps.js`, bajados de Drive a una carpeta de
`data/raw/chirps/` que no se versiona ni se edita:

- `chirps_diaria.csv`: `escuela`, `fecha` (día UTC) y `mm`, de `UCSB-CHC/CHIRPS/V3/DAILY_RNL`;
- `chirps_diaria-sat.csv`: lo mismo, de `UCSB-CHC/CHIRPS/V3/DAILY_SAT`;
- `chirps_pixeles.csv`: `escuela`, `lat` y `lon` del centro del píxel de cada escuela.

Y escribe en `recortes/<escuela>/chirps/`:

- `diaria.csv`: `fecha` y `mm`, de `DAILY_RNL`, de 1981 a 2025;
- `diaria-sat.csv`: lo mismo, de `DAILY_SAT`, de 1998 a 2025;
- `pixel.json`: el centro del píxel de 0,05° que contiene la escuela, y qué hay en cada CSV;
- `manifiesto.json`, con `src.recortes`.

Los valores pasan como los escribe Earth Engine, con el mismo texto; las filas se ordenan por
fecha, porque Earth Engine no las ordena. Antes se comprueba que cada escuela tenga cada día
una sola vez, sin huecos, sin vacíos (un píxel enmascarado) y sin negativos, y que su píxel la
contenga.

Uso, desde la raíz del repositorio:

    python -m src.chirps_recorte --origen data/raw/chirps/20261128 --fecha-descarga 2026-11-28

`--fecha-descarga` es el día de la exportación, que la cita de CHIRPS pide como fecha de
acceso. `--escuela` limita el recorte a una sede; `--destino` cambia la carpeta `recortes/`.
"""

import argparse
import csv
import json
import math
import sys
from datetime import date
from pathlib import Path

import pandas as pd

from src.recortes import escribir, guardar_json

ROOT = Path(__file__).resolve().parents[1]
RECORTES = ROOT / "recortes"
ESCUELAS_JSON = ROOT / "web" / "datos" / "escuelas.json"

HASTA = "2025-12-31"
# Archivo del recorte: archivo de la exportación, colección, primer día y con qué se reparte
# la péntada.
VARIANTES = {
    "diaria.csv": {"exportacion": "chirps_diaria.csv",
                   "coleccion": "UCSB-CHC/CHIRPS/V3/DAILY_RNL", "desde": "1981-01-01",
                   "reparto": "la lluvia diaria de ERA5"},
    "diaria-sat.csv": {"exportacion": "chirps_diaria-sat.csv",
                       "coleccion": "UCSB-CHC/CHIRPS/V3/DAILY_SAT", "desde": "1998-01-01",
                       "reparto": "la lluvia diaria de IMERG Late V07"},
}
PIXELES = "chirps_pixeles.csv"
RESOLUCION = 0.05
TOL_GRADOS = 1e-6

FUENTE = "CHIRPS v3.0"
VERSION = ("v3.0, diaria final, en Google Earth Engine: UCSB-CHC/CHIRPS/V3/DAILY_RNL "
           "(1981-2025) y UCSB-CHC/CHIRPS/V3/DAILY_SAT (1998-2025)")
LICENCIA = "CC-BY-4.0"
URL_LICENCIA = "https://creativecommons.org/licenses/by/4.0/"
DIA = ("día UTC: el valor del día D reparte la lluvia de cerca de las 00:00 UTC de D a las "
       "00:00 UTC de D+1 (Climate Hazards Center, CHIRPS v3.0, daily/final/readme.txt)")


def cita(fecha_acceso: str) -> str:
    """La del README, con la fecha de acceso."""
    return ("Climate Hazards Center Infrared Precipitation with Stations version 3 (CHIRPS3) "
            f"Data Repository: https://doi.org/10.15780/G2JQ0P (2025). Data was accessed on "
            f"{fecha_acceso}.")


def atribucion(fecha_acceso: str) -> str:
    return (cita(fecha_acceso) + " Recorte: el píxel de 0,05° que contiene la escuela, "
            "exportado con Google Earth Engine de UCSB-CHC/CHIRPS/V3/DAILY_RNL y "
            "UCSB-CHC/CHIRPS/V3/DAILY_SAT; los valores no se modifican.")


# Lectura y comprobaciones

def leer_csv(ruta: Path, columnas: list) -> list:
    """Las filas de un CSV como texto, si la cabecera es `columnas` y cada fila las tiene."""
    with open(ruta, encoding="utf-8", newline="") as f:
        lector = csv.reader(f)
        cabecera = next(lector, None)
        if cabecera != columnas:
            raise ValueError(f"{ruta.name}: la cabecera es {cabecera}, y se espera "
                             f"{','.join(columnas)}")
        filas = [tuple(fila) for fila in lector]
    for numero, fila in enumerate(filas, start=2):
        if len(fila) != len(columnas):
            raise ValueError(f"{ruta.name}, línea {numero}: se esperan {len(columnas)} columnas")
    return filas


def dias_validos(filas: list, desde: str, nombre: str, hasta: str = HASTA) -> list:
    """Las filas (fecha, mm), ordenadas por fecha, si cubren cada día de desde a hasta una
    sola vez y cada valor es un número no negativo."""
    ordenadas = sorted(filas, key=lambda fila: fila[0])
    for fecha, mm in ordenadas:
        if not mm.strip():
            raise ValueError(f"{nombre}: {fecha} sin valor (¿píxel enmascarado?)")
        valor = float(mm)
        if not math.isfinite(valor) or valor < 0:
            raise ValueError(f"{nombre}: {fecha} con {mm} mm")
    fechas = [fila[0] for fila in ordenadas]
    esperadas = pd.date_range(desde, hasta, freq="D").strftime("%Y-%m-%d").tolist()
    if fechas != esperadas:
        faltan = sorted(set(esperadas) - set(fechas))
        sobran = sorted(set(fechas) - set(esperadas))
        repetidas = len(fechas) - len(set(fechas))
        raise ValueError(f"{nombre}: {len(fechas)} filas y se esperan {len(esperadas)} días, "
                         f"de {desde} a {hasta}; faltan {len(faltan)}"
                         f"{' (' + faltan[0] + '…)' if faltan else ''}, sobran {len(sobran)}"
                         f"{' (' + sobran[0] + '…)' if sobran else ''} y hay {repetidas} "
                         "repetidas")
    return ordenadas


def filas_diarias(ruta: Path, desde: str, hasta: str = HASTA) -> list:
    """Las filas (fecha, mm) de un CSV del recorte, que ya tiene que estar en orden."""
    filas = leer_csv(ruta, ["fecha", "mm"])
    if dias_validos(filas, desde, ruta.name, hasta) != filas:
        raise ValueError(f"{ruta.name}: las filas no están en orden de fecha")
    return filas


def leer_exportacion(origen: Path) -> dict:
    """Los tres CSV de `gee/chirps.js`: las series de cada escuela y el centro de su píxel."""
    origen = Path(origen)
    series = {}
    for nombre, variante in VARIANTES.items():
        por_escuela = {}
        for escuela, fecha, mm in leer_csv(origen / variante["exportacion"],
                                           ["escuela", "fecha", "mm"]):
            por_escuela.setdefault(escuela, []).append((fecha, mm))
        series[nombre] = por_escuela
    pixeles = {}
    for escuela, lat, lon in leer_csv(origen / PIXELES, ["escuela", "lat", "lon"]):
        if escuela in pixeles:
            raise ValueError(f"{PIXELES}: {escuela} repetida")
        pixeles[escuela] = {"lat": float(lat), "lon": float(lon)}
    return {"series": series, "pixeles": pixeles}


def pixel_de(pixeles: dict, escuela: str, lat: float, lon: float) -> dict:
    """El centro del píxel de la escuela, si el píxel contiene el punto."""
    if escuela not in pixeles:
        raise ValueError(f"{PIXELES}: falta {escuela}")
    centro = pixeles[escuela]
    mitad = RESOLUCION / 2 + TOL_GRADOS
    if abs(centro["lat"] - lat) > mitad or abs(centro["lon"] - lon) > mitad:
        raise ValueError(f"{escuela}: el píxel de centro {centro} no contiene {lat}, {lon}")
    return centro


# Escritura

def escribir_csv(ruta: Path, filas: list) -> None:
    with open(ruta, "w", encoding="utf-8", newline="\n") as f:
        f.write("fecha,mm\n")
        for fecha, mm in filas:
            f.write(f"{fecha},{mm}\n")


def recortar(escuela: dict, exportacion: dict, destino: Path, fecha_descarga: str) -> dict:
    """Escribe el recorte de una escuela y devuelve su `pixel.json`."""
    slug = escuela["slug"]
    tablas = {}
    for nombre, variante in VARIANTES.items():
        filas = exportacion["series"][nombre].get(slug)
        if not filas:
            raise ValueError(f"{variante['exportacion']}: no trae filas de {slug}")
        tablas[nombre] = dias_validos(filas, variante["desde"],
                                      f"{variante['exportacion']} ({slug})")
    centro = pixel_de(exportacion["pixeles"], slug, escuela["lat"], escuela["lon"])

    destino = Path(destino).resolve()
    destino.mkdir(parents=True, exist_ok=True)
    for nombre, filas in tablas.items():
        escribir_csv(destino / nombre, filas)
    pixel = {
        "escuela": slug,
        "punto_pedido": {"lat": escuela["lat"], "lon": escuela["lon"]},
        # Earth Engine da el centro con un error de flotante de 1e-6° (13.9749993 por 13.975):
        # a 5 decimales, cerca de 1 m en una rejilla de 0,05°, sale el centro exacto.
        "pixel_centro": {"lat": round(centro["lat"], 5), "lon": round(centro["lon"], 5)},
        "resolucion": RESOLUCION,
        "unidad": "grados",
        "dia": DIA,
        "archivos": {nombre: {"coleccion": v["coleccion"], "desde": v["desde"], "hasta": HASTA,
                              "dias": len(tablas[nombre]),
                              "reparto": f"la péntada de CHIRPS v3.0 repartida con {v['reparto']}"}
                     for nombre, v in VARIANTES.items()},
    }
    guardar_json(destino / "pixel.json", pixel)
    escribir(destino, fuente=FUENTE, version=VERSION, licencia=LICENCIA,
             url_licencia=URL_LICENCIA, atribucion=atribucion(fecha_descarga),
             fecha_descarga=fecha_descarga)
    return pixel


def escuelas(slugs=None) -> list:
    with open(ESCUELAS_JSON, encoding="utf-8") as f:
        todas = json.load(f)["escuelas"]
    if not slugs:
        return todas
    elegidas = [e for e in todas if e["slug"] in slugs]
    if len(elegidas) != len(set(slugs)):
        raise SystemExit(f"no están en web/datos/escuelas.json: "
                         f"{sorted(set(slugs) - {e['slug'] for e in elegidas})}")
    return elegidas


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--origen", type=Path, required=True,
                        help="carpeta con los CSV de gee/chirps.js, en data/raw/chirps/")
    parser.add_argument("--fecha-descarga", required=True,
                        help="día de la exportación, AAAA-MM-DD: la fecha de acceso de la cita")
    parser.add_argument("--escuela", action="append", help="slug; por defecto, las tres")
    parser.add_argument("--destino", type=Path, default=RECORTES,
                        help="carpeta de los recortes; por defecto recortes/")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if date.fromisoformat(args.fecha_descarga).isoformat() != args.fecha_descarga:
        parser.error("--fecha-descarga va como AAAA-MM-DD")
    exportacion = leer_exportacion(args.origen)
    for escuela in escuelas(args.escuela):
        carpeta = args.destino / escuela["slug"] / "chirps"
        pixel = recortar(escuela, exportacion, carpeta, args.fecha_descarga)
        dias = ", ".join(f"{n} {a['dias']} días" for n, a in pixel["archivos"].items())
        print(f"{escuela['slug']}: píxel {pixel['pixel_centro']['lat']}, "
              f"{pixel['pixel_centro']['lon']}; {dias}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

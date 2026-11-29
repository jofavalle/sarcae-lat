"""Escribe web/img/globo.svg: el globo de puntos de la portada (orden #127).

La tierra es una malla de puntos sobre la esfera, en proyección ortográfica centrada en el
Atlántico, al este de Sudamérica (LON0, LAT0), para que América Latina quede entera en la
parte que se ve: la portada pega el globo al borde derecho y lo recorta allí (CAJA). Cada punto
es tierra si cae dentro de un país de Natural Earth 1:110m, y su grosor y su opacidad bajan
hacia el borde del disco, como en una esfera. Encima van, rellenos, los países de las escuelas
de web/datos/escuelas.json, y una marca en el punto de cada escuela, con el ancla hacia la que
la portada pone su rótulo (ANCLAS), para que los rótulos no se monten.

El SVG no lleva colores: lo pinta estilo/portada.css con los tokens, porque portada.js lo pone
dentro de la página. Natural Earth es de dominio público.

La fuente se descarga en memoria desde su versión fijada y se comprueba su SHA-256: no se guarda
en data/. Con --geojson se usa una copia local, que tiene que dar el mismo SHA-256.

Uso:
    python -m src.globo
    python -m src.globo --geojson ne_110m_admin_0_countries.geojson
"""

import argparse
import gzip
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

import numpy as np

from src.recortes import RAIZ, generado

URL = ("https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/"
       "ne_110m_admin_0_countries.geojson")
VERSION = "5.1.2"
SHA256 = "6866c877d39cba9c357620878839b336d569f8c662d3cfab4cb1dbe2d39c977f"
ESCUELAS = RAIZ / "web" / "datos" / "escuelas.json"
DESTINO = RAIZ / "web" / "img" / "globo.svg"
COMANDO = "python -m src.globo"

# El centro de la vista, en grados, y el radio del disco en unidades del SVG. Con LAT0 bajo el
# ecuador, el norte se ve de canto y el globo se lee como una esfera.
LON0, LAT0 = -55.0, -8.0
R = 500
# Lo que se ve del disco, con su centro en (0, 0) y la y hacia abajo: x, y, ancho y alto. A la
# derecha se corta en 0,45 R, y arriba y abajo, fuera de América Latina.
CAJA = (-560, -380, 785, 800)
# Separación de la malla, en grados de arco: filas de latitud y, en cada una, puntos a la misma
# distancia sobre la esfera.
PASO = 1.6
# Los puntos muy pegados al borde del disco no se dibujan: se verían como una raya.
COS_MINIMO = 0.06
# Clases de profundidad: hasta qué coseno del ángulo al centro llega cada una y su grosor.
CLASES = ((0.3, 2.2), (0.55, 3.0), (0.8, 3.8), (1.01, 4.6))
ANCLAS = {"sv-88118": "no", "co-nicolas-esguerra": "se", "ve-rafael-maria-baralt": "ne"}
ANCLA_POR_DEFECTO = "e"
RADIO_MARCA = 7
MAX_BYTES = 40_000

RAD = np.pi / 180


def proyectar(lon, lat):
    """Proyección ortográfica: x e y en unidades del SVG (y hacia abajo) y el coseno del ángulo
    al centro, que es positivo en la cara que se ve y 1 en el centro."""
    lon = np.asarray(lon, dtype=float) * RAD
    lat = np.asarray(lat, dtype=float) * RAD
    lon0, lat0 = LON0 * RAD, LAT0 * RAD
    d = lon - lon0
    x = R * np.cos(lat) * np.sin(d)
    y = -R * (np.cos(lat0) * np.sin(lat) - np.sin(lat0) * np.cos(lat) * np.cos(d))
    cos_c = np.sin(lat0) * np.sin(lat) + np.cos(lat0) * np.cos(lat) * np.cos(d)
    return x, y, cos_c


def malla(paso=PASO):
    """Longitudes y latitudes de la malla: filas cada `paso` grados, y en cada fila tantos puntos
    como quepan a `paso` grados de arco, con lo que la malla es casi uniforme sobre la esfera."""
    lons, lats = [], []
    for lat in np.arange(-90 + paso / 2, 90, paso):
        n = max(1, round(360 * np.cos(lat * RAD) / paso))
        lons.append(-180 + (np.arange(n) + 0.5) * 360 / n)
        lats.append(np.full(n, lat))
    return np.concatenate(lons), np.concatenate(lats)


def anillos(geometria):
    """Los anillos de un Polygon o un MultiPolygon, exteriores y huecos, como arrays (n, 2)."""
    if geometria["type"] == "Polygon":
        poligonos = [geometria["coordinates"]]
    elif geometria["type"] == "MultiPolygon":
        poligonos = geometria["coordinates"]
    else:
        return []
    return [np.asarray(a, dtype=float) for p in poligonos for a in p]


def dentro(lon, lat, lista_anillos):
    """Qué puntos caen dentro de los anillos, por la regla par-impar: un hueco resta lo que su
    exterior suma. Los anillos de países distintos no se solapan."""
    lon = np.asarray(lon, dtype=float)
    lat = np.asarray(lat, dtype=float)
    resultado = np.zeros(lon.shape, dtype=bool)
    for anillo in lista_anillos:
        (x0, y0), (x1, y1) = anillo.min(axis=0), anillo.max(axis=0)
        cerca = (lon >= x0) & (lon <= x1) & (lat >= y0) & (lat <= y1)
        if not cerca.any():
            continue
        px, py = lon[cerca][:, None], lat[cerca][:, None]
        ax, ay = anillo[:-1, 0][None, :], anillo[:-1, 1][None, :]
        bx, by = anillo[1:, 0][None, :], anillo[1:, 1][None, :]
        cruza = (ay > py) != (by > py)
        with np.errstate(divide="ignore", invalid="ignore"):
            corte = ax + (py - ay) * (bx - ax) / (by - ay)
        impar = np.logical_xor.reduce(cruza & (px < corte), axis=1)
        resultado[cerca] ^= impar
    return resultado


def visible(x, y, cos_c):
    cx, cy, ancho, alto = CAJA
    return (cos_c > COS_MINIMO) & (x >= cx) & (x <= cx + ancho) & (y >= cy) & (y <= cy + alto)


def ruta_de_puntos(x, y):
    """Un solo `path` de puntos: cada uno es un trazo de largo 0 con la punta redonda. Van en
    filas, y cada movimiento es relativo al anterior, para que pese poco."""
    orden = np.lexsort((x, y))
    partes, px, py = [], 0, 0
    for i, (xi, yi) in enumerate(zip(np.rint(x[orden]).astype(int), np.rint(y[orden]).astype(int))):
        partes.append(f"M{xi} {yi}h0" if i == 0 else f"m{xi - px} {yi - py}h0")
        px, py = xi, yi
    return "".join(partes)


def ruta_de_anillos(lista_anillos):
    partes = []
    for anillo in lista_anillos:
        x, y, _ = proyectar(anillo[:, 0], anillo[:, 1])
        pts = [f"{a} {b}" for a, b in zip(np.rint(x).astype(int), np.rint(y).astype(int))]
        partes.append("M" + "L".join(pts) + "Z")
    return "".join(partes)


def texto_xml(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def svg(paises, escuelas, comentario):
    """El SVG entero, como texto. `paises` es la lista de features de Natural Earth."""
    tierra = [a for f in paises for a in anillos(f["geometry"])]
    lon, lat = malla()
    x, y, cos_c = proyectar(lon, lat)
    ve = visible(x, y, cos_c)
    en_tierra = np.zeros(lon.shape, dtype=bool)
    en_tierra[ve] = dentro(lon[ve], lat[ve], tierra)

    capas, desde = [], COS_MINIMO
    for i, (hasta, grosor) in enumerate(CLASES, start=1):
        m = en_tierra & (cos_c > desde) & (cos_c <= hasta)
        if m.any():
            capas.append(f'<path class="globo-puntos p{i}" stroke-width="{grosor}" d="{ruta_de_puntos(x[m], y[m])}"/>')
        desde = hasta

    por_iso = {f["properties"].get("ISO_A2"): f for f in paises}
    isos = list(dict.fromkeys(e["iso_pais"] for e in escuelas))
    resaltados = [
        f'<path class="globo-pais" data-iso="{iso}" d="{ruta_de_anillos(anillos(por_iso[iso]["geometry"]))}"/>'
        for iso in isos if iso in por_iso
    ]
    marcas = []
    for e in escuelas:
        mx, my, mc = proyectar(e["lon"], e["lat"])
        if mc <= 0:
            raise ValueError(f"{e['slug']} cae en la cara oculta del globo: hay que mover LON0 o LAT0")
        mx, my = round(float(mx)), round(float(my))
        ancla = ANCLAS.get(e["slug"], ANCLA_POR_DEFECTO)
        marcas.append(f'<circle class="globo-pulso" cx="{mx}" cy="{my}" r="{RADIO_MARCA}"/>'
                      f'<circle class="globo-marca" data-slug="{texto_xml(e["slug"])}" data-iso="{e["iso_pais"]}" '
                      f'data-ancla="{ancla}" cx="{mx}" cy="{my}" r="{RADIO_MARCA}"/>')

    nombres = "; ".join(f'{e["nombre"]}, en {e["municipio"]}, {e["pais"]}' for e in escuelas)
    cx, cy, ancho, alto = CAJA
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{cx} {cy} {ancho} {alto}" class="globo-svg" role="img" aria-labelledby="globo-t globo-d">',
        f"<!-- {texto_xml(comentario).replace('--', '-')} -->",
        '<title id="globo-t">Globo con América Latina y las escuelas de la demo</title>',
        f'<desc id="globo-d">La tierra en puntos, con El Salvador, Colombia y Venezuela resaltados y una marca en cada escuela: {texto_xml(nombres)}.</desc>',
        '<defs>'
        '<radialGradient id="globo-mar" cx="0.38" cy="0.3" r="0.78"><stop offset="0" class="globo-mar-luz"/><stop offset="1" class="globo-mar-borde"/></radialGradient>'
        '<radialGradient id="globo-aire"><stop offset="0.86" class="globo-aire-0"/><stop offset="0.93" class="globo-aire-1"/><stop offset="1" class="globo-aire-0"/></radialGradient>'
        '</defs>',
        f'<circle r="{round(R * 1.08)}" fill="url(#globo-aire)"/>',
        f'<circle r="{R}" fill="url(#globo-mar)"/>',
        f'<circle class="globo-borde" r="{R}"/>',
        '<g class="globo-tierra" aria-hidden="true">', *capas, "</g>",
        '<g class="globo-paises">', *resaltados, "</g>",
        '<g class="globo-marcas">', *marcas, "</g>",
        "</svg>",
        "",
    ])


def leer_fuente(ruta=None):
    datos = Path(ruta).read_bytes() if ruta else urllib.request.urlopen(URL, timeout=60).read()
    suma = hashlib.sha256(datos).hexdigest()
    if suma != SHA256:
        raise ValueError(f"Natural Earth no es la versión fijada: SHA-256 {suma}, se esperaba {SHA256}")
    return json.loads(datos.decode("utf-8"))["features"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--geojson", help="copia local de ne_110m_admin_0_countries.geojson (v5.1.2)")
    args = parser.parse_args(argv)
    try:
        paises = leer_fuente(args.geojson)
    except (OSError, ValueError) as error:
        print(f"No se pudo leer Natural Earth: {error}", file=sys.stderr)
        return 1
    escuelas = json.loads(ESCUELAS.read_text(encoding="utf-8"))["escuelas"]
    g = generado(COMANDO)
    comentario = (f"Generado con {COMANDO} (commit {g['commit']}, {g['utc']}). "
                  f"Fuente: Natural Earth 1:110m Cultural Vectors, Admin 0 - Countries, versión {VERSION}, "
                  f"dominio público, {URL}, SHA-256 {SHA256}. Colores: estilo/portada.css.")
    texto = svg(paises, escuelas, comentario)
    contenido = texto.encode("utf-8")
    if len(contenido) > MAX_BYTES:
        print(f"{DESTINO.name}: {len(contenido)} bytes, más que {MAX_BYTES}", file=sys.stderr)
        return 1
    DESTINO.write_bytes(contenido)
    print(f"{DESTINO.relative_to(RAIZ).as_posix()}: {len(contenido) / 1000:.1f} KB, "
          f"{len(gzip.compress(contenido, compresslevel=9)) / 1000:.1f} KB con gzip -9, "
          f"{len(escuelas)} escuelas")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Maqueta en STL de cada escuela, para imprimirla en 3D (orden #75).

Lee `recortes/<slug>/nasadem/elevacion.csv` y `web/datos/<slug>/edificios.geojson`, y escribe
`web/datos/<slug>/maqueta.stl` y `maqueta-stl.json`: un cuadrado de 1 km centrado en la escuela,
con el relieve y los volúmenes de los edificios, a escala 1:5000 (200 mm de lado) y con la
vertical exagerada ×2. Solo volúmenes: contornos exteriores y alturas estimadas, sin interiores.

La maqueta, en mm, con el origen en la esquina suroeste de la base:

- el relieve, una malla regular de 10 m muestreada con el bilineal sobre el recorte, sobre una
  base de 5 mm por debajo de su punto más bajo;
- cada edificio, un sólido aparte, de 1 mm por debajo del terreno más bajo de su huella hasta el
  terreno más alto de su huella más su altura por dos. La huella se encoge 0,05 m hacia su
  centroide, para que dos edificios contiguos no compartan aristas (#75);
- los polígonos, triangulados por recorte de orejas.

El STL es binario, con una cabecera fija y sin fechas. `--comprobar` lee el archivo y comprueba
que cada sólido es cerrado y está bien orientado: cada arista la comparten exactamente dos
triángulos, en sentidos opuestos, y el volumen con signo de cada sólido es positivo.

Uso, desde la raíz del repositorio:

    python -m src.stl --todas
    python -m src.stl --escuela sv-88118
    python -m src.stl --todas --comprobar

Solo usa numpy y la biblioteca estándar: ninguna biblioteca de mallas.
"""

import argparse
import json
import math
import struct
import sys

import numpy as np

from . import recortes
from .agua import RADIO_M, plano_local
from .capas import fuente
from .presupuesto import kb
from .relieve import bilinear, crop_path, grid_from_csv

RAIZ_DATOS = recortes.RAIZ / "web" / "datos"
ARCHIVO_STL = "maqueta.stl"
ARCHIVO_JSON = "maqueta-stl.json"
CONTRATO = 1

ESCALA = 5000
EXAGERACION = 2
LADO_M = 1000.0
PASO_M = 10.0
BASE_MM = 5.0
HUNDIMIENTO_MM = 1.0          # lo que el edificio baja por debajo del terreno más bajo de su huella
ENCOGER_M = 0.05              # lo que se acerca a su centroide el vértice más lejano de la huella
CUANTO_MM = 0.001             # las coordenadas se redondean a esto antes de pasar a float32
MAX_BYTES = 3_000_000
TOLERANCIA_MM = 0.001         # la del cotejo de --comprobar con el cálculo desde el recorte

MM_POR_M = 1000.0 / ESCALA                # en planta: 0,2 mm por metro
MM_POR_M_Z = MM_POR_M * EXAGERACION       # en vertical: 0,4 mm por metro
LADO_MM = LADO_M * MM_POR_M
EPS = 1e-12                               # en mm²: por debajo, tres puntos están alineados

REGISTRO = np.dtype([("normal", "<f4", (3,)), ("v", "<f4", (3, 3)), ("atributo", "<u2")])

LIMITE = ("La maqueta muestra volúmenes estimados: el relieve de NASADEM, con la vertical "
          "exagerada ×2, y los contornos exteriores de los edificios de Open Buildings, con "
          "alturas estimadas por satélite y un error medio de 1,5 m. No tiene interiores, "
          "puertas ni accesos.")


# Los polígonos

def _cruz(a, b, c) -> float:
    """El doble del área con signo del triángulo abc: positiva si gira en sentido antihorario."""
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _area(puntos) -> float:
    return sum(_cruz((0.0, 0.0), puntos[k - 1], puntos[k]) for k in range(len(puntos))) / 2.0


def limpiar(puntos) -> list:
    """La huella sin el punto de cierre, sin vértices repetidos ni alineados y en sentido
    antihorario. ValueError si no le queda área."""
    anillo = []
    for p in puntos:
        p = (float(p[0]), float(p[1]))
        if not anillo or p != anillo[-1]:
            anillo.append(p)
    while len(anillo) > 1 and anillo[0] == anillo[-1]:
        anillo.pop()
    k = 0
    while len(anillo) >= 3 and k < len(anillo):
        if abs(_cruz(anillo[k - 1], anillo[k], anillo[(k + 1) % len(anillo)])) <= EPS:
            del anillo[k]
            k = 0
        else:
            k += 1
    if len(anillo) < 3 or abs(_area(anillo)) <= EPS:
        raise ValueError("la huella no tiene área")
    return anillo if _area(anillo) > 0 else anillo[::-1]


def encoger(puntos, distancia: float) -> list:
    """La huella, encogida hacia su centroide: el vértice más lejano se acerca `distancia`."""
    if distancia <= 0:
        return list(puntos)
    a = _area(puntos)
    cx = sum((p[0] + q[0]) * _cruz((0.0, 0.0), p, q) for p, q in zip(puntos, puntos[1:] + puntos[:1]))
    cy = sum((p[1] + q[1]) * _cruz((0.0, 0.0), p, q) for p, q in zip(puntos, puntos[1:] + puntos[:1]))
    cx, cy = cx / (6.0 * a), cy / (6.0 * a)
    radio = max(math.hypot(x - cx, y - cy) for x, y in puntos)
    if radio <= distancia:
        raise ValueError("la huella es más pequeña que lo que se encoge")
    s = 1.0 - distancia / radio
    return [(cx + s * (x - cx), cy + s * (y - cy)) for x, y in puntos]


def _dentro_triangulo(p, a, b, c) -> bool:
    return _cruz(a, b, p) >= 0 and _cruz(b, c, p) >= 0 and _cruz(c, a, p) >= 0


def triangular(puntos) -> list:
    """Recorte de orejas de un polígono simple en sentido antihorario: n − 2 triángulos, como
    índices de `puntos`, también en sentido antihorario. ValueError si no encuentra oreja."""
    quedan = list(range(len(puntos)))
    triangulos = []
    while len(quedan) > 3:
        m = len(quedan)
        for k in range(m):
            a, b, c = quedan[k - 1], quedan[k], quedan[(k + 1) % m]
            if _cruz(puntos[a], puntos[b], puntos[c]) <= EPS:
                continue
            if any(_dentro_triangulo(puntos[q], puntos[a], puntos[b], puntos[c])
                   for q in quedan if q not in (a, b, c)):
                continue
            triangulos.append((a, b, c))
            del quedan[k]
            break
        else:
            raise ValueError("el polígono no es simple: no tiene orejas")
    if _cruz(*(puntos[q] for q in quedan)) <= EPS:
        raise ValueError("el último triángulo no tiene área")
    triangulos.append(tuple(quedan))
    return triangulos


# El relieve

def muestrear(grid, lat0: float, lon0: float, lado_m=LADO_M, paso_m=PASO_M) -> np.ndarray:
    """Las alturas en m de la malla regular de la maqueta, con el bilineal sobre el recorte:
    filas de sur a norte y columnas de oeste a este, centrada en (lat0, lon0)."""
    n = round(lado_m / paso_m)
    t = np.linspace(-lado_m / 2.0, lado_m / 2.0, n + 1)
    x, y = np.meshgrid(t, t)
    lat = lat0 + np.degrees(y / RADIO_M)
    lon = lon0 + np.degrees(x / (RADIO_M * math.cos(math.radians(lat0))))
    alturas, fuera = bilinear(grid, lat, lon)
    if fuera:
        raise ValueError(f"el cuadrado de la maqueta se sale del recorte en {fuera} nodos")
    return alturas


def en_malla(z: np.ndarray, gx, gy) -> np.ndarray:
    """La superficie del relieve en coordenadas de la malla (columna, fila), con la misma
    triangulación que la cara de arriba: la diagonal de cada celda va del suroeste al noreste."""
    n = z.shape[0] - 1
    gx, gy = np.asarray(gx, dtype="float64"), np.asarray(gy, dtype="float64")
    j = np.clip(np.floor(gx).astype("int64"), 0, n - 1)
    i = np.clip(np.floor(gy).astype("int64"), 0, n - 1)
    u, v = gx - j, gy - i
    z00, z01, z10, z11 = z[i, j], z[i, j + 1], z[i + 1, j], z[i + 1, j + 1]
    return np.where(u >= v, z00 + u * (z01 - z00) + v * (z11 - z01),
                    z00 + v * (z10 - z00) + u * (z11 - z10))


def _dentro_poligono(px, py, puntos) -> np.ndarray:
    dentro = np.zeros(np.shape(px), dtype=bool)
    for (xa, ya), (xb, yb) in zip(puntos, puntos[1:] + puntos[:1]):
        if ya == yb:
            continue
        dentro ^= ((ya > py) != (yb > py)) & (px < xa + (py - ya) * (xb - xa) / (yb - ya))
    return dentro


def terreno_bajo(z: np.ndarray, paso: float, puntos) -> tuple:
    """El mínimo y el máximo de la superficie del relieve bajo una huella. La superficie es
    lineal en cada triángulo, así que basta con mirar los vértices de la huella, los nodos de la
    malla que quedan dentro y los cruces de sus aristas con las aristas de la malla."""
    g = [(x / paso, y / paso) for x, y in puntos]
    xs, ys = [p[0] for p in g], [p[1] for p in g]
    for a, b in zip(g, g[1:] + g[:1]):
        # Las aristas de la malla: columnas, filas y diagonales (fila − columna entera).
        for fa, fb in ((a[0], b[0]), (a[1], b[1]), (a[1] - a[0], b[1] - b[0])):
            if fa == fb:
                continue
            for m in range(math.ceil(min(fa, fb)), math.floor(max(fa, fb)) + 1):
                t = (m - fa) / (fb - fa)
                xs.append(a[0] + t * (b[0] - a[0]))
                ys.append(a[1] + t * (b[1] - a[1]))
    n = z.shape[0] - 1
    j0, j1 = max(0, math.ceil(min(xs))), min(n, math.floor(max(xs)))
    i0, i1 = max(0, math.ceil(min(ys))), min(n, math.floor(max(ys)))
    if j0 <= j1 and i0 <= i1:
        jj, ii = np.meshgrid(np.arange(j0, j1 + 1), np.arange(i0, i1 + 1))
        dentro = _dentro_poligono(jj.astype(float), ii.astype(float), g)
        xs.extend(jj[dentro].tolist())
        ys.extend(ii[dentro].tolist())
    alturas = en_malla(z, xs, ys)
    return float(alturas.min()), float(alturas.max())


# Los sólidos, como listas de triángulos (k, 3, 3) en mm

def solido_relieve(z: np.ndarray, paso: float) -> np.ndarray:
    """El relieve cerrado: la superficie, cuatro paredes verticales y el fondo en z = 0."""
    n = z.shape[0] - 1
    xs, ys = np.meshgrid(np.arange(n + 1) * paso, np.arange(n + 1) * paso)
    nodo = np.stack([xs, ys, z], axis=-1)
    p00, p01, p10, p11 = nodo[:-1, :-1], nodo[:-1, 1:], nodo[1:, :-1], nodo[1:, 1:]
    arriba = np.concatenate([np.stack([p00, p01, p11], axis=-2).reshape(-1, 3, 3),
                             np.stack([p00, p11, p10], axis=-2).reshape(-1, 3, 3)])
    # El borde, en sentido antihorario visto desde arriba: sur, este, norte y oeste.
    a = np.concatenate([nodo[0, :-1], nodo[:-1, -1], nodo[-1, :0:-1], nodo[:0:-1, 0]])
    b = np.roll(a, -1, axis=0)
    a0, b0 = a.copy(), b.copy()
    a0[:, 2] = b0[:, 2] = 0.0
    centro = np.broadcast_to([n * paso / 2.0, n * paso / 2.0, 0.0], a.shape)
    return np.concatenate([arriba,
                           np.stack([a0, b0, b], axis=1), np.stack([a0, b, a], axis=1),
                           np.stack([centro, b0, a0], axis=1)])


def solido_edificio(puntos, triangulos, z0: float, z1: float) -> np.ndarray:
    """El prisma de una huella en sentido antihorario, de z0 a z1."""
    p = np.asarray(puntos, dtype="float64")
    m = len(p)
    bajo = np.column_stack([p, np.full(m, z0)])
    alto = np.column_stack([p, np.full(m, z1)])
    t = np.asarray(triangulos)
    a = np.arange(m)
    b = np.roll(a, -1)
    return np.concatenate([alto[t], bajo[t[:, ::-1]],
                           np.stack([bajo[a], bajo[b], alto[b]], axis=1),
                           np.stack([bajo[a], alto[b], alto[a]], axis=1)])


def maqueta(alturas: np.ndarray, huellas, encoger_mm=ENCOGER_M * MM_POR_M) -> tuple:
    """Los sólidos de la maqueta, el relieve primero, y lo que se contó por el camino.

    `alturas` es la malla en m de `muestrear`; `huellas`, una lista de (anillo en mm, altura en
    m). Un edificio que se sale del cuadrado o que no se puede triangular se deja fuera.
    """
    z = BASE_MM + (alturas - alturas.min()) * MM_POR_M_Z
    paso = LADO_MM / (z.shape[0] - 1)
    solidos = [solido_relieve(z, paso)]
    cuenta = {"edificios": 0, "fuera": 0, "descartados": 0}
    for anillo, altura in huellas:
        if any(not (0.0 <= x <= LADO_MM and 0.0 <= y <= LADO_MM) for x, y in anillo):
            cuenta["fuera"] += 1
            continue
        try:
            puntos = encoger(limpiar(anillo), encoger_mm)
            triangulos = triangular(puntos)
        except ValueError:
            cuenta["descartados"] += 1
            continue
        bajo, alto = terreno_bajo(z, paso, puntos)
        solidos.append(solido_edificio(puntos, triangulos, bajo - HUNDIMIENTO_MM,
                                       alto + altura * MM_POR_M_Z))
        cuenta["edificios"] += 1
    return solidos, cuenta


def huellas(edificios: dict, lat0: float, lon0: float) -> list:
    """(anillo en mm, altura en m) de cada polígono de edificios.geojson: el contorno exterior,
    en el plano local de la escuela y con el origen en la esquina suroeste del cuadrado."""
    metros = plano_local(lat0, lon0)
    salida = []
    for rasgo in edificios["features"]:
        g = rasgo["geometry"]
        poligonos = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        for poligono in poligonos:
            anillo = [((x + LADO_M / 2.0) * MM_POR_M, (y + LADO_M / 2.0) * MM_POR_M)
                      for x, y in map(metros, poligono[0])]
            salida.append((anillo, float(rasgo["properties"]["altura"])))
    return salida


# El STL

def cabecera(slug: str) -> bytes:
    return f"SARCAE-LAT maqueta {slug} 1:{ESCALA} x{EXAGERACION}".encode("ascii").ljust(80, b"\0")


def binario(triangulos: np.ndarray, encabezado: bytes) -> bytes:
    """El STL binario: las coordenadas, redondeadas a CUANTO_MM y en float32."""
    v = (np.round(np.asarray(triangulos, dtype="float64") / CUANTO_MM) * CUANTO_MM + 0.0)
    registros = np.zeros(len(v), dtype=REGISTRO)
    registros["v"] = v
    v = registros["v"].astype("float64")
    normal = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    largo = np.linalg.norm(normal, axis=1, keepdims=True)
    registros["normal"] = np.divide(normal, largo, out=np.zeros_like(normal), where=largo > 0)
    return encabezado + struct.pack("<I", len(v)) + registros.tobytes()


def leer(datos: bytes) -> np.ndarray:
    """Los vértices (n, 3, 3) de un STL binario. ValueError si no está completo."""
    if len(datos) < 84:
        raise ValueError("no es un STL binario: mide menos de 84 bytes")
    n = struct.unpack_from("<I", datos, 80)[0]
    if len(datos) != 84 + 50 * n:
        raise ValueError(f"no es un STL binario completo: {len(datos)} bytes, y con {n} "
                         f"triángulos son {84 + 50 * n}")
    return np.frombuffer(datos, dtype=REGISTRO, count=n, offset=84)["v"]


def _raiz(padre: list, k: int) -> int:
    while padre[k] != k:
        padre[k] = padre[padre[k]]
        k = padre[k]
    return k


def analizar(datos: bytes) -> dict:
    """Lo que dice el STL de sí mismo: triángulos, degenerados, si es cerrado y bien
    orientado, el volumen con signo de cada sólido (las componentes unidas por aristas) y las
    medidas en mm."""
    v = leer(datos)
    n = len(v)
    _, indices = np.unique(v.reshape(-1, 3), axis=0, return_inverse=True)
    t = indices.reshape(n, 3).astype("int64")
    w = v.astype("float64")
    area = np.linalg.norm(np.cross(w[:, 1] - w[:, 0], w[:, 2] - w[:, 0]), axis=1)
    degenerados = int(np.count_nonzero((t[:, 0] == t[:, 1]) | (t[:, 1] == t[:, 2])
                                       | (t[:, 2] == t[:, 0]) | (area == 0)))
    base = int(t.max()) + 1
    origen = t.reshape(-1)
    destino = t[:, [1, 2, 0]].reshape(-1)
    directas = origen * base + destino
    cerrado = (len(np.unique(directas)) == len(directas)
               and bool(np.isin(destino * base + origen, directas).all()))

    # Los sólidos: los triángulos unidos por aristas compartidas.
    padre = list(range(n))
    arista = np.minimum(origen, destino) * base + np.maximum(origen, destino)
    orden = np.argsort(arista, kind="stable")
    tri = (orden // 3).tolist()
    clave = arista[orden].tolist()
    for k in range(1, len(clave)):
        if clave[k] == clave[k - 1]:
            ra, rb = _raiz(padre, tri[k - 1]), _raiz(padre, tri[k])
            if ra != rb:
                padre[max(ra, rb)] = min(ra, rb)
    solido = np.array([_raiz(padre, k) for k in range(n)])
    _, solido = np.unique(solido, return_inverse=True)
    volumen = np.einsum("ij,ij->i", w[:, 0], np.cross(w[:, 1], w[:, 2])) / 6.0
    plano = w.reshape(-1, 3)
    return {
        "triangulos": n,
        "bytes": len(datos),
        "cabecera": datos[:80],
        "degenerados": degenerados,
        "cerrado": bool(cerrado and not degenerados),
        "volumenes": np.bincount(solido, weights=volumen),
        "minimo": plano.min(axis=0),
        "medidas": plano.max(axis=0) - plano.min(axis=0),
    }


def controles(analisis: dict, slug: str) -> list:
    """(nombre, ok, detalle) de lo que tiene que cumplir cualquier STL de la maqueta."""
    a = analisis
    volumenes = a["volumenes"]
    return [
        ("cabecera", a["cabecera"] == cabecera(slug),
         a["cabecera"].rstrip(b"\0").decode("ascii", "replace")),
        ("cabe en 3 MB", a["bytes"] <= MAX_BYTES,
         f"{kb(a['bytes'])} KB de {MAX_BYTES // 1000} KB"),
        ("sin triángulos degenerados", a["degenerados"] == 0, f"{a['degenerados']} degenerados"),
        ("cerrado y bien orientado", a["cerrado"],
         "cada arista, en dos triángulos de sentidos opuestos" if a["cerrado"]
         else "hay aristas abiertas, repetidas o con el mismo sentido"),
        ("volumen con signo positivo", bool((volumenes > 0).all()),
         f"en {int(np.count_nonzero(volumenes > 0))} de {len(volumenes)} sólidos; el menor, "
         f"{_mm(volumenes.min(), 2)} mm³"),
    ]


def _mm(valor: float, decimales: int = 1) -> str:
    return f"{valor:.{decimales}f}".replace(".", ",")


def _miles(n: int) -> str:
    return f"{n:,}".replace(",", " ")


def resumen(slug: str, a: dict) -> str:
    x, y, z = a["medidas"]
    return (f"{slug}: {_miles(a['triangulos'])} triángulos, {kb(a['bytes'])} KB de "
            f"{MAX_BYTES // 1000} KB, cerrado: {'sí' if a['cerrado'] else 'no'}, "
            f"{len(a['volumenes'])} sólidos, {_mm(x)} × {_mm(y)} × {_mm(z)} mm")


# La escuela

def preparar(slug: str, escuela: dict) -> dict:
    """El STL y lo que lleva maqueta-stl.json, calculados desde el recorte y edificios.geojson."""
    grid = grid_from_csv(crop_path(slug).read_bytes().decode("utf-8"))
    edificios = json.loads((RAIZ_DATOS / slug / "edificios.geojson").read_text(encoding="utf-8"))
    lat0, lon0 = float(escuela["lat"]), float(escuela["lon"])
    alturas = muestrear(grid, lat0, lon0)
    solidos, cuenta = maqueta(alturas, huellas(edificios, lat0, lon0))
    datos = binario(np.concatenate(solidos), cabecera(slug))
    fuentes = [fuente(crop_path(slug).parent), *edificios["metadatos"]["fuentes"]]
    return {"datos": datos, "cuenta": cuenta, "fuentes": fuentes,
            "alturas_m": (float(alturas.min()), float(alturas.max()))}


def documento(slug: str, analisis: dict, cuenta: dict, fuentes: list, generado: dict) -> dict:
    x, y, z = (round(float(m), 1) for m in analisis["medidas"])
    return {
        "contrato": CONTRATO,
        "generado": generado,
        "fuentes": fuentes,
        "escuela": slug,
        "escala": f"1:{ESCALA}",
        "exageracion": EXAGERACION,
        "lado_mm": round(LADO_MM),
        "base_mm": round(BASE_MM),
        "paso_relieve_m": round(PASO_M),
        "medidas_mm": {"x": x, "y": y, "z": z},
        "edificios": cuenta["edificios"],
        "edificios_fuera": cuenta["fuera"],
        "edificios_descartados": cuenta["descartados"],
        "triangulos": analisis["triangulos"],
        "bytes": analisis["bytes"],
        "limite": LIMITE,
    }


def comprobar(slug: str, preparado: dict) -> list:
    """El STL y el JSON en disco: los controles del STL, su descripción y el cotejo con el
    cálculo desde el recorte."""
    carpeta = RAIZ_DATOS / slug
    datos = (carpeta / ARCHIVO_STL).read_bytes()
    a = analizar(datos)
    print(resumen(slug, a))
    resultados = controles(a, slug)
    d = json.loads((carpeta / ARCHIVO_JSON).read_text(encoding="utf-8"))
    esperado = documento(slug, a, preparado["cuenta"], preparado["fuentes"], d.get("generado"))
    distintos = [k for k in esperado if d.get(k) != esperado[k]]
    resultados.append((f"{ARCHIVO_JSON} describe el STL", not distintos,
                       "triangulos, bytes, medidas, edificios y fuentes coinciden" if not distintos
                       else f"no coinciden: {', '.join(distintos)}"))
    resultados.append(("sólidos", len(a["volumenes"]) == 1 + d.get("edificios", -1),
                       f"el relieve y {len(a['volumenes']) - 1} edificios"))
    nuevo = leer(preparado["datos"])
    viejo = leer(datos)
    if nuevo.shape == viejo.shape:
        diferencia = float(np.abs(nuevo.astype("float64") - viejo).max())
        resultados.append(("coincide con el cálculo desde el recorte",
                           diferencia <= TOLERANCIA_MM,
                           f"diferencia máxima {_mm(diferencia, 3)} mm"))
    else:
        resultados.append(("coincide con el cálculo desde el recorte", False,
                           f"{len(viejo)} triángulos en disco y {len(nuevo)} calculados"))
    return resultados


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--escuela", metavar="SLUG")
    grupo.add_argument("--todas", action="store_true")
    parser.add_argument("--comprobar", action="store_true",
                        help="comprueba el STL y su JSON en disco, sin escribir")
    args = parser.parse_args(argv)
    escuelas = json.loads((RAIZ_DATOS / "escuelas.json").read_text(encoding="utf-8"))["escuelas"]
    elegidas = [e for e in escuelas if args.todas or e["slug"] == args.escuela]
    if not elegidas:
        parser.error(f"escuela desconocida: {args.escuela}")

    comando = "python -m src.stl " + ("--todas" if args.todas else f"--escuela {args.escuela}")
    estado = 0
    for escuela in elegidas:
        slug = escuela["slug"]
        try:
            preparado = preparar(slug, escuela)
            if args.comprobar:
                resultados = comprobar(slug, preparado)
            else:
                a = analizar(preparado["datos"])
                print(resumen(slug, a))
                resultados = controles(a, slug)
                if all(ok for _, ok, _ in resultados):
                    carpeta = RAIZ_DATOS / slug
                    (carpeta / ARCHIVO_STL).write_bytes(preparado["datos"])
                    recortes.guardar_json(carpeta / ARCHIVO_JSON, documento(
                        slug, a, preparado["cuenta"], preparado["fuentes"],
                        recortes.generado(comando)))
            cuenta = preparado["cuenta"]
            print(f"  {cuenta['edificios']} edificios; fuera del cuadrado, {cuenta['fuera']}; "
                  f"sin triangular, {cuenta['descartados']}")
            for nombre, ok, detalle in resultados:
                print(f"  [{'OK' if ok else 'FALLA'}] {nombre}: {detalle}")
                estado |= 0 if ok else 1
            if not args.comprobar and all(ok for _, ok, _ in resultados):
                print(f"  guardado en web/datos/{slug}/{ARCHIVO_STL} y {ARCHIVO_JSON}")
        except (OSError, ValueError, KeyError, TypeError) as error:
            print(f"{slug}: {error}")
            estado = 1
    print("stl en orden" if estado == 0 else "stl con fallos")
    return estado


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())

"""Pruebas de la maqueta en STL, sin red y con relieves y edificios fabricados (#75).

Las huellas van en mm de la maqueta, dentro del cuadrado de 200 mm, y las alturas del relieve
en m, en una malla de 21 × 21 nodos (10 mm de paso en la maqueta).
"""

import math

import numpy as np

import src.contrato as contrato
import src.stl as stl

# Una L en sentido antihorario: 40 × 20 mm abajo y 20 × 40 mm a la izquierda, 1600 mm².
L = [(60.0, 60.0), (100.0, 60.0), (100.0, 80.0), (80.0, 80.0), (80.0, 120.0), (60.0, 120.0)]


def ladera(n=20, pendiente=0.05):
    """Un plano que sube hacia el este: 0,05 m por metro, en una malla de n × n celdas."""
    x_m = np.arange(n + 1) * (stl.LADO_M / n)
    return np.tile(100.0 + pendiente * x_m, (n + 1, 1))


def modelo(huellas, alturas=None, **kw):
    solidos, cuenta = stl.maqueta(ladera() if alturas is None else alturas, huellas, **kw)
    datos = stl.binario(np.concatenate(solidos), stl.cabecera("prueba"))
    return datos, stl.analizar(datos), cuenta


def test_la_l_sobre_la_ladera_es_cerrada_y_con_volumen_positivo():
    datos, a, cuenta = modelo([(L, 6.0)])
    assert cuenta == {"edificios": 1, "fuera": 0, "descartados": 0}
    assert a["degenerados"] == 0
    assert a["cerrado"]
    assert len(a["volumenes"]) == 2
    assert (a["volumenes"] > 0).all()
    assert [nombre for nombre, ok, _ in stl.controles(a, "prueba") if not ok] == []


def test_el_recorte_de_orejas_de_la_l():
    triangulos = stl.triangular(L)
    assert len(triangulos) == len(L) - 2
    areas = [stl._cruz(*(L[k] for k in t)) / 2 for t in triangulos]
    assert all(area > 0 for area in areas)
    assert math.isclose(sum(areas), 1600.0)


def test_el_techo_y_la_base_salen_del_terreno_bajo_la_huella():
    alturas = ladera()
    z = stl.BASE_MM + (alturas - alturas.min()) * stl.MM_POR_M_Z
    paso = stl.LADO_MM / (z.shape[0] - 1)
    solidos, _ = stl.maqueta(alturas, [(L, 6.0)])
    edificio = solidos[1].reshape(-1, 3)
    puntos = stl.encoger(stl.limpiar(L), stl.ENCOGER_M * stl.MM_POR_M)
    bajo, alto = stl.terreno_bajo(z, paso, puntos)
    # En la ladera, el terreno sube hacia el este: 0,05 m/m × 5 m/mm × 0,4 = 0,1 mm por mm.
    assert math.isclose(alto - bajo, 0.1 * (max(x for x, _ in puntos) - min(x for x, _ in puntos)))
    assert math.isclose(edificio[:, 2].max(), alto + 6.0 * 2 / 5000 * 1000)
    assert math.isclose(edificio[:, 2].min(), bajo - 1.0)


def test_el_terreno_bajo_la_huella_mira_los_cruces_con_la_malla():
    # Una cresta en la columna 10 y nada más: la huella la cruza entre dos filas de nodos, sin
    # ningún nodo dentro. En sus cuatro vértices la superficie está a 5 m, a medio camino de la
    # cresta, así que el máximo solo sale de los cruces de sus aristas con la malla.
    z = np.zeros((21, 21))
    z[:, 10] = 10.0
    huella = [(9.5, 5.2), (10.5, 5.2), (10.5, 5.8), (9.5, 5.8)]
    assert stl.en_malla(z, [x for x, _ in huella], [y for _, y in huella]).tolist() == [5.0] * 4
    assert stl.terreno_bajo(z, 1.0, huella) == (5.0, 10.0)
    # Y un pico en un nodo que queda dentro de la huella.
    z = np.zeros((21, 21))
    z[7, 7] = 3.0
    assert stl.terreno_bajo(z, 1.0, [(6.5, 6.5), (7.5, 6.5), (7.5, 7.5), (6.5, 7.5)])[1] == 3.0


def test_dos_edificios_contiguos_no_comparten_aristas():
    a = [(60.0, 60.0), (80.0, 60.0), (80.0, 80.0), (60.0, 80.0)]
    b = [(80.0, 60.0), (100.0, 60.0), (100.0, 80.0), (80.0, 80.0)]
    plano = np.full((21, 21), 100.0)
    _, encogidos, _ = modelo([(a, 4.0), (b, 4.0)], plano)
    assert encogidos["cerrado"] and len(encogidos["volumenes"]) == 3
    # Sin encoger, las dos paredes del medio comparten aristas, y el archivo no es cerrado.
    _, exactos, _ = modelo([(a, 4.0), (b, 4.0)], plano, encoger_mm=0.0)
    assert not exactos["cerrado"]


def test_un_triangulo_invertido_abre_la_malla():
    datos, a, _ = modelo([(L, 6.0)])
    assert a["cerrado"]
    v = stl.leer(datos).copy()
    v[0] = v[0][[0, 2, 1]]
    invertido = stl.binario(v, stl.cabecera("prueba"))
    assert not stl.analizar(invertido)["cerrado"]


def test_el_edificio_que_se_sale_del_cuadrado_se_cuenta_y_se_deja_fuera():
    fuera = [(190.0, 10.0), (205.0, 10.0), (205.0, 20.0), (190.0, 20.0)]
    _, a, cuenta = modelo([(L, 6.0), (fuera, 3.0)])
    assert cuenta == {"edificios": 1, "fuera": 1, "descartados": 0}
    assert a["cerrado"] and len(a["volumenes"]) == 2


def test_la_huella_de_la_escuela_queda_en_el_centro():
    lat0, lon0, d = 13.97567, -89.34056, 0.0001
    cuadrado = [[lon0 - d, lat0 - d], [lon0 + d, lat0 - d], [lon0 + d, lat0 + d],
                [lon0 - d, lat0 + d], [lon0 - d, lat0 - d]]
    rasgo = {"geometry": {"type": "Polygon", "coordinates": [cuadrado]},
             "properties": {"altura": 3.0}}
    [(anillo, altura)] = stl.huellas({"features": [rasgo]}, lat0, lon0)
    assert altura == 3.0
    xs, ys = [x for x, _ in anillo], [y for _, y in anillo]
    assert math.isclose((min(xs) + max(xs)) / 2, 100.0) and math.isclose((min(ys) + max(ys)) / 2, 100.0)
    lado_mm = math.radians(2 * d) * stl.RADIO_M * stl.MM_POR_M
    assert math.isclose(max(ys) - min(ys), lado_mm)
    assert math.isclose(max(xs) - min(xs), lado_mm * math.cos(math.radians(lat0)))


def test_la_cabecera_el_tamano_y_el_contrato():
    datos, a, cuenta = modelo([(L, 6.0)])
    assert len(datos[:80]) == 80
    assert datos[:80].rstrip(b"\0") == b"SARCAE-LAT maqueta prueba 1:5000 x2"
    assert len(datos) == 84 + 50 * a["triangulos"]
    assert np.allclose(a["minimo"], 0.0) and math.isclose(a["medidas"][0], 200.0)
    fuentes = [{"nombre": "NASADEM_HGT", "version": "001", "licencia": "CC0-1.0",
                "url": "https://www.earthdata.nasa.gov/data/catalog/lpcloud-nasadem-hgt-001"}]
    generado = {"utc": "2026-11-28T18:00:00+00:00", "commit": "34c5eb7",
                "comando": "python -m src.stl --escuela prueba"}
    d = stl.documento("prueba", a, cuenta, fuentes, generado)
    e = contrato.Errores()
    contrato.validar_maqueta_stl(e, d, "prueba", False, {"maqueta.stl": datos})
    assert e.lista == []
    assert d["escala"] == "1:5000" and d["exageracion"] == 2 and d["lado_mm"] == 200

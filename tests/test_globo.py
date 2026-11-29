"""Pruebas del globo de puntos de la portada (src/globo.py, orden #127), sin red.

Natural Earth no se descarga: los países se fabrican a mano, como cuadrados en grados, y se
comprueba también el globo versionado en web/img/globo.svg.
"""

import json
import re
import xml.etree.ElementTree as ET

import numpy as np
import pytest

import src.globo as globo

SVG = globo.DESTINO
NS = {"s": "http://www.w3.org/2000/svg"}


def cuadrado(lon0, lat0, lon1, lat1):
    return [[lon0, lat0], [lon1, lat0], [lon1, lat1], [lon0, lat1], [lon0, lat0]]


def pais(iso, *anillos):
    return {"properties": {"ISO_A2": iso}, "geometry": {"type": "Polygon", "coordinates": list(anillos)}}


def test_el_centro_cae_en_el_origen_y_a_90_grados_en_el_borde():
    x, y, c = globo.proyectar(globo.LON0, globo.LAT0)
    assert abs(x) < 1e-9 and abs(y) < 1e-9 and c == pytest.approx(1)
    # A 90° al este del centro, sobre el ecuador de la vista: en el borde del disco.
    x, y, c = globo.proyectar(globo.LON0 + 90, 0)
    assert np.hypot(x, y) == pytest.approx(globo.R, rel=1e-6)
    assert c == pytest.approx(0, abs=1e-9)
    # La cara opuesta tiene el coseno negativo, y el norte queda arriba (y negativa).
    assert globo.proyectar(globo.LON0 + 180, -globo.LAT0)[2] == pytest.approx(-1)
    assert globo.proyectar(globo.LON0, globo.LAT0 + 30)[1] < 0


def test_la_malla_es_casi_uniforme_sobre_la_esfera():
    lon, lat = globo.malla(10)
    # Cerca del polo caben menos puntos por fila que en el ecuador.
    assert (lat == lat.max()).sum() < (np.abs(lat) == np.abs(lat).min()).sum() / 2
    assert lon.min() > -180 and lon.max() < 180


def test_dentro_cuenta_los_huecos_por_par_impar():
    exterior = np.asarray(cuadrado(0, 0, 10, 10), dtype=float)
    hueco = np.asarray(cuadrado(4, 4, 6, 6), dtype=float)
    puntos = np.array([[1, 1], [5, 5], [11, 5], [9.9, 9.9]])
    assert globo.dentro(puntos[:, 0], puntos[:, 1], [exterior, hueco]).tolist() == [True, False, False, True]


def test_el_svg_lleva_una_marca_por_escuela_y_los_paises_de_las_escuelas():
    escuelas = [
        {"slug": "uno", "nombre": "Escuela Uno", "municipio": "A", "pais": "País A", "iso_pais": "AA", "lat": 5, "lon": -70},
        {"slug": "dos", "nombre": "Escuela Dos", "municipio": "B", "pais": "País B", "iso_pais": "BB", "lat": -10, "lon": -50},
    ]
    paises = [pais("AA", cuadrado(-75, 0, -65, 10)), pais("BB", cuadrado(-55, -15, -45, -5)), pais("CC", cuadrado(-40, 0, -30, 10))]
    texto = globo.svg(paises, escuelas, "prueba")
    raiz = ET.fromstring(texto)
    marcas = raiz.findall(".//s:circle[@class='globo-marca']", NS)
    assert [m.get("data-slug") for m in marcas] == ["uno", "dos"]
    assert {p.get("data-iso") for p in raiz.findall(".//s:path[@class='globo-pais']", NS)} == {"AA", "BB"}
    assert raiz.findall(".//s:path[@class]", NS), "sin puntos de tierra"


def test_una_escuela_en_la_cara_oculta_es_un_error():
    lejos = [{"slug": "x", "nombre": "X", "municipio": "X", "pais": "X", "iso_pais": "XX",
              "lat": -globo.LAT0, "lon": globo.LON0 + 180}]
    with pytest.raises(ValueError, match="cara oculta"):
        globo.svg([], lejos, "prueba")


def test_el_globo_versionado_lleva_las_escuelas_de_escuelas_json():
    escuelas = json.loads(globo.ESCUELAS.read_text(encoding="utf-8"))["escuelas"]
    texto = SVG.read_text(encoding="utf-8")
    raiz = ET.fromstring(texto)
    marcas = {m.get("data-slug"): m for m in raiz.findall(".//s:circle[@class='globo-marca']", NS)}
    assert set(marcas) == {e["slug"] for e in escuelas}
    x, y, ancho, alto = map(float, raiz.get("viewBox").split())
    for m in marcas.values():
        assert x <= float(m.get("cx")) <= x + ancho and y <= float(m.get("cy")) <= y + alto
        assert m.get("data-ancla") in {"no", "ne", "so", "se", "o", "e"}
    assert {p.get("data-iso") for p in raiz.findall(".//s:path[@class='globo-pais']", NS)} == {e["iso_pais"] for e in escuelas}
    assert len(texto.encode("utf-8")) <= globo.MAX_BYTES
    assert globo.SHA256 in texto and "dominio público" in texto
    # Sin colores escritos: los pone portada.css con los tokens.
    assert not re.search(r'(fill|stroke|stop-color)="#', texto)

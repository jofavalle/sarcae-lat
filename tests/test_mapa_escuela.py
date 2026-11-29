"""Pruebas de cómo el mapa marca la escuela (orden #127): el edificio que contiene su punto o el
más grande a menos de 30 m, y el aro. Importan `web/js/mapa-capas.js` con Node, y se
saltan si Node no está instalado. Los edificios se fabrican a mano, como cuadrados en metros
alrededor de un punto.
"""

import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
PUNTO = {"lat": 13.7, "lon": -89.2}

pytestmark = pytest.mark.skipif(NODE is None, reason="hace falta Node para importar el módulo del mapa")


def cuadrado(dx, dy, lado=10):
    """Un edificio cuadrado de `lado` m con el centro a (dx, dy) m del punto."""
    kx = 111320 * math.cos(math.radians(PUNTO["lat"]))
    ky = 110540
    x0, y0 = PUNTO["lon"] + (dx - lado / 2) / kx, PUNTO["lat"] + (dy - lado / 2) / ky
    x1, y1 = PUNTO["lon"] + (dx + lado / 2) / kx, PUNTO["lat"] + (dy + lado / 2) / ky
    anillo = [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]
    return {"type": "Feature", "properties": {"altura": 6.0, "base": 0}, "geometry": {"type": "Polygon", "coordinates": [anillo]}}


def ejecutar(casos):
    modulo = (RAIZ / "web" / "js" / "mapa-capas.js").as_uri()
    programa = f"""
        import {{ edificioDeLaEscuela, estilo, radioDelAro }} from "{modulo}";
        const casos = JSON.parse(process.argv[1]);
        const punto = {json.dumps(PUNTO)};
        const colores = {{ fondo: "#000000", muro: "#cccccc", muroSupuesto: "#777777", accion: "#ffa45c", texto: "#ffffff" }};
        console.log(JSON.stringify(casos.map((edificios) => {{
          const en = edificioDeLaEscuela(edificios, punto);
          const e = estilo({{ capas: {{ edificios }}, urls: {{}}, colores, punto, sol: null, capa: "sombra", vista: "3d" }});
          return {{
            en, aro: radioDelAro(punto, edificios, en),
            capas: e.layers.map((l) => l.id),
            marcados: e.sources.edificios?.data.features.map((f, i) => f.properties.escuela ? i : null).filter((i) => i !== null) ?? [],
            original: edificios?.features.some((f) => "escuela" in f.properties) ?? false,
          }};
        }})));
    """
    salida = subprocess.run([NODE, "--input-type=module", "-e", programa, json.dumps(casos)],
                            capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(salida.stdout)


def coleccion(*features):
    return {"type": "FeatureCollection", "features": list(features)}


def test_marca_el_que_contiene_el_punto_y_si_no_el_mas_grande_de_los_cercanos():
    contiene, grande, igual, lejos = ejecutar([
        coleccion(cuadrado(40, 0), cuadrado(0, 0), cuadrado(15, 15)),
        # Un cobertizo de 2 m a 7 m del punto y un edificio de 30 m con el borde a 15 m.
        coleccion(cuadrado(8, 0, lado=2), cuadrado(-30, 0, lado=30), cuadrado(80, 0, lado=40)),
        # Dos del mismo tamaño: el que tiene el borde más cerca.
        coleccion(cuadrado(25, 0), cuadrado(0, 32)),
        coleccion(cuadrado(45, 0), cuadrado(0, -50)),
    ])
    assert contiene["en"] == {"indice": 1, "como": "contiene", "distancia": 0}
    assert contiene["marcados"] == [1]
    # Sin ninguno que lo contenga, el más grande de los que tienen el borde a menos de 30 m.
    assert grande["en"]["indice"] == 1 and grande["en"]["como"] == "cercano"
    assert grande["en"]["distancia"] == pytest.approx(15, abs=0.5)
    assert igual["en"]["indice"] == 0 and igual["en"]["distancia"] == pytest.approx(20, abs=0.5)
    assert lejos["en"] is None and lejos["marcados"] == []
    # El aro llega a lo más lejano del edificio más 10 m; sin edificio, 25 m.
    assert contiene["aro"] == pytest.approx(10 + math.hypot(5, 5), abs=0.5)
    assert lejos["aro"] == 25
    # La marca va en una copia: los datos cargados no cambian.
    assert not any(c["original"] for c in (contiene, grande, igual, lejos))


def test_el_aro_esta_aunque_no_haya_edificios():
    con, sin = ejecutar([coleccion(cuadrado(0, 0)), None])
    for r in (con, sin):
        assert {"suelo-escuela", "aro-escuela", "escuela"} <= set(r["capas"])
    assert "volumenes" in con["capas"] and "volumenes" not in sin["capas"]


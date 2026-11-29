"""Escribe web/datos/comun/maqueta-generica.json desde la escuela tipo (órdenes #65 y #133).

Toma de docs/maqueta/escuela-tipo.json los volúmenes, superficies, cubiertas, escaleras, árboles
y agua, en metros. La escuela tipo tiene la forma de conjunto de una escuela de San Pablo
Tacachico, generalizada (orden #133): una C de dos plantas abierta al norte, con un patio
techado junto a la abertura, un patio central en terrazas cruzado por un canal con una losa
encima, y una escalera en el centro del ala del fondo. No lleva puntos geográficos: el sol sale
de la escuela elegida.

Añade lo que la escuela tipo no tiene: la zona baja, el rectángulo del patio central donde el
canal se sale cuando llueve fuerte, alrededor de la losa, y dos rutas de evacuación
hipotéticas, la A y la B, que salen del mismo punto, el pie de la escalera, y llegan al patio
techado. Ninguna es la recomendada: la interfaz las compara con su largo, sus metros al sol y
sus metros por la zona baja, y con una pregunta para conversar. Sin puertas ni accesos.

Uso: python -m src.maqueta_generica
"""

import argparse
import copy
import hashlib
import json

from src.recortes import RAIZ, generado, guardar_json

ESQUEMA = "docs/maqueta/escuela-tipo.json"
DESTINO = "web/datos/comun/maqueta-generica.json"
REPO = "https://github.com/jofavalle/sarcae-lat/blob/main/"
CLAVES = ("terreno", "superficies", "volumenes", "cubiertas", "bordes", "escaleras", "arboles", "agua")

# x0, y0, x1, y1 en metros, como las superficies: la franja del patio central que cruza el
# canal, de 16 m de ancho, con la losa en el centro.
ZONA_BAJA = {"x0": -8, "y0": -3, "x1": 8, "y1": 2}

# Los segmentos van en ejes, para que el largo se pueda sumar a mano: la A mide 15 + 15 + 4 =
# 34 m y rodea por el pasillo del ala oeste, donde el canal va cubierto; la B mide 15 m y cruza
# el patio central por la losa, 5 de ellos por la zona baja. Las dos terminan un metro dentro
# del patio techado, que empieza en y = 9.
RUTAS = [
    {"id": "a", "nombre": "Ruta A", "hasta": "el patio techado, por el pasillo del ala oeste",
     "puntos": [[0, -5], [-15, -5], [-15, 10], [-11, 10]]},
    {"id": "b", "nombre": "Ruta B", "hasta": "el patio techado, por la losa del canal",
     "puntos": [[0, -5], [0, 10]]},
]

AVISO = (
    "Maqueta genérica: no es la escuela. Toma la forma de conjunto de una escuela de San Pablo "
    "Tacachico, generalizada y sin copiarla, por la seguridad de quienes la ocupan: son los "
    "volúmenes de una escuela tipo de casco urbano, sin distribución interior, puertas ni "
    "accesos. El sol y las sombras son los de la escuela elegida. Las rutas son hipotéticas, "
    "sobre una escuela genérica."
)

OPEN_BUILDINGS = [{
    "nombre": "Google Open Buildings v3, Google Research: contornos 8 y 23 del recorte de la "
              "escuela ancla, generalizados a rectángulos en ejes y redondeados al metro",
    "version": "v3",
    "licencia": "CC-BY-4.0",
    "url": "https://sites.research.google/gr/open-buildings/",
}, {
    "nombre": "Google Open Buildings 2.5D Temporal, Google Research: alturas de 2023, "
              "redondeadas a 0,5 m",
    "version": "Temporal v1",
    "licencia": "CC-BY-4.0",
    "url": "https://sites.research.google/gr/open-buildings/temporal/",
}]


def _sha256(texto):
    return "sha256:" + hashlib.sha256(texto.encode("utf-8")).hexdigest()


def documento(raiz, procedencia):
    texto = (raiz / ESQUEMA).read_text(encoding="utf-8")
    esquema = json.loads(texto)
    datos = {
        "contrato": 1,
        "generado": procedencia,
        "fuentes": [{
            "nombre": "Escuela tipo con la forma de conjunto de una escuela de San Pablo "
                      "Tacachico, dibujo del equipo Itzpapálotl",
            "version": _sha256(texto),
            "licencia": "CC-BY-4.0",
            "url": REPO + ESQUEMA,
        }, *copy.deepcopy(OPEN_BUILDINGS), {
            "nombre": "Zona baja y rutas hipotéticas, dibujo del equipo Itzpapálotl",
            "version": _sha256(json.dumps({"zona_baja": ZONA_BAJA, "rutas": RUTAS}, sort_keys=True)),
            "licencia": "CC-BY-4.0",
            "url": REPO + "src/maqueta_generica.py",
        }],
        "aviso": AVISO,
        "unidades": esquema["unidades"],
    }
    for clave in CLAVES:
        datos[clave] = esquema[clave]
    datos["agua"] = {**esquema["agua"], "zona_baja": copy.deepcopy(ZONA_BAJA)}
    datos["rutas"] = copy.deepcopy(RUTAS)
    return datos


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.parse_args(argv)
    datos = documento(RAIZ, generado("python -m src.maqueta_generica"))
    guardar_json(RAIZ / DESTINO, datos)
    print(f"{len(datos['volumenes'])} volúmenes, {len(datos['cubiertas'])} cubiertas, "
          f"{len(datos['escaleras'])} escaleras, {len(datos['arboles'])} árboles y "
          f"{len(datos['rutas'])} rutas, escritos en {DESTINO}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

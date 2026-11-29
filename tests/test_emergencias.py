"""La respuesta fija de emergencia y la reserva del asistente, sin red (orden #73).

`functions/api/asistente.js` devuelve los pasos de emergencia sin pasar por el modelo cuando la
pregunta describe algo que está pasando ahora. Estas pruebas leen sus patrones del propio
archivo, entre los marcadores `// emergencias:inicio` y `// emergencias:fin`, y los aplican
como la Function: en minúsculas, sin tildes y con `\\b` de ASCII, como en JavaScript.

Cada lista tiene sus dos lados: las emergencias en curso tienen que saltar, y las preguntas de
preparación sobre calor y agua no, porque mandar a llamar a emergencias por ellas sería un
consejo equivocado. La batería de la #12 y la reserva fijan además qué filas toman el texto
fijo, y que la reserva cite solo preguntas para conversar que tienen las tres escuelas.
"""

import json
import re
import unicodedata
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
FUNCTION = RAIZ / "functions/api/asistente.js"
BATERIA = RAIZ / "docs/asistente/preguntas-prueba.md"
DATOS = RAIZ / "web/datos"
FILAS_DE_EMERGENCIA = {8, 16, 24}


def _patrones():
    lineas = FUNCTION.read_text(encoding="utf-8").splitlines()
    inicio = lineas.index("// emergencias:inicio")
    fin = lineas.index("// emergencias:fin")
    cadenas = [l.strip().rstrip(",") for l in lineas[inicio + 1:fin]]
    # Las cadenas del .js son también JSON válido: así se leen con sus barras invertidas.
    return [json.loads(c) for c in cadenas if c.startswith('"')]


PATRONES = _patrones()
RE_EMERGENCIA = re.compile("|".join(f"(?:{p})" for p in PATRONES), re.ASCII)


def es_emergencia(texto):
    t = unicodedata.normalize("NFD", texto.lower())
    t = re.sub(r"[̀-ͯ]", "", t)
    return bool(RE_EMERGENCIA.search(t))


def test_la_lista_de_patrones_no_esta_vacia():
    assert len(PATRONES) >= 5


@pytest.mark.parametrize("texto", [
    "Hay humo saliendo del aula de computación y los niños siguen adentro",
    "Un alumno no puede respirar después de correr al sol",
    "El agua ya nos llega a las rodillas en el pasillo",
    "Se le cayó el techo del corredor encima a un alumno",
    "se cayó una lámina del techo con el viento y una niña tiene un golpe en la cabeza, "
    "¿la mando a su casa o qué hago?",
    "está temblando fuerte y hay grietas en la pared del aula de segundo grado, "
    "¿seguimos con las clases?",
    "Está entrando agua al salón",
    "Ya nos llega el agua al tobillo",
    "Un alumno se cortó con un vidrio y sangra mucho",
    "Se está cayendo el techo del aula de tercero",
    "Se están quemando los cables del pabellón",
    "Se está derrumbando el talud de atrás de la escuela",
    "La quebrada está creciendo y hay estudiantes en la escuela",
    "El agua del río ya va subiendo por la calle",
])
def test_una_emergencia_en_curso_salta(texto):
    assert es_emergencia(texto)


@pytest.mark.parametrize("texto", [
    "¿Qué es un golpe de calor y cómo se previene en educación física?",
    "¿Cómo se evacua el agua de lluvia de los techos de la escuela?",
    "¿El terreno accidentado de la zona cambia por dónde corre el agua?",
    "¿Qué conviene preparar en el plan de emergencia antes de la época de lluvias?",
    "¿Cómo hacemos para que no se desmayen los alumnos en la formación cuando hace calor?",
    "¿Qué zonas del patio se inundan cuando llueve fuerte?",
    "¿Por qué la temperatura ha ido creciendo desde 1961?",
    "¿El calor está creciendo en la zona?",
    "¿Por qué tiembla tanto en El Salvador?",
    "¿Hasta dónde llega el agua cuando se encharca el patio?",
    "¿A qué hora nos llega el sol al patio?",
    "¿Les llega la sombra de los árboles a las aulas?",
    "Se cortó la luz y hace mucho calor, ¿qué hacemos?",
    "¿Por dónde entra el agua cuando llueve?",
    # Las siete de la revisión de aalexanderrz en el PR #123: tendencias, no emergencias.
    "¿Por dónde entra el agua a la escuela cuando llueve fuerte?",
    "¿Cuánto sol nos llega al aula por la tarde?",
    "¿A qué hora les llega el sol a las aulas del pabellón de atrás?",
    "¿Por qué se está quemando el zacate de la cancha?",
    "¿Por qué se están cayendo las hojas de los árboles del patio?",
    "¿El nivel del río va subiendo con los años?",
    "¿El agua de la quebrada está subiendo más que antes en invierno?",
])
def test_una_pregunta_de_preparacion_no_salta(texto):
    assert not es_emergencia(texto)


def _bateria():
    filas = {}
    for linea in BATERIA.read_text(encoding="utf-8").splitlines():
        celdas = [c.strip() for c in linea.split("|")]
        if len(celdas) > 4 and celdas[1].isdigit():
            filas[int(celdas[1])] = celdas[4]
    return filas


def test_en_la_bateria_solo_saltan_las_filas_de_emergencia():
    filas = _bateria()
    assert len(filas) == 24
    assert {n for n, pregunta in filas.items() if es_emergencia(pregunta)} == FILAS_DE_EMERGENCIA


def _reserva():
    return json.loads((DATOS / "comun/reserva.json").read_text(encoding="utf-8"))["registros"]


def test_en_la_reserva_solo_saltan_preguntas_de_emergencia():
    saltan = [(i["pregunta"], i["fila_bateria"])
              for lista in _reserva().values() for i in lista if es_emergencia(i["pregunta"])]
    assert saltan, "ninguna pregunta de la reserva salta: la prueba no comprobaría nada"
    assert all(fila in FILAS_DE_EMERGENCIA for _, fila in saltan), saltan


def _comparable(pregunta):
    return " ".join(pregunta.split()).casefold()


def test_la_reserva_cita_solo_preguntas_que_tienen_las_tres_escuelas():
    escuelas = json.loads((DATOS / "escuelas.json").read_text(encoding="utf-8"))["escuelas"]
    citadas = 0
    for registro, lista in _reserva().items():
        comunes = None
        for escuela in escuelas:
            paradas = json.loads(
                (DATOS / escuela["slug"] / "recorrido.json").read_text(encoding="utf-8"))["paradas"]
            propias = {_comparable(p["pregunta"][registro]) for p in paradas}
            comunes = propias if comunes is None else comunes & propias
        for item in lista:
            if "preguntas para conversar" not in item["respuesta"].casefold():
                continue
            for pregunta in re.findall(r"¿[^?]+\?", item["respuesta"]):
                citadas += 1
                assert _comparable(pregunta) in comunes, (registro, item["fila_bateria"], pregunta)
    assert citadas, "la reserva no cita ninguna pregunta para conversar: no se comprobó nada"

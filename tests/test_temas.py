"""Las respuestas fijas de las preguntas cruciales del asistente, sin red (orden #73).

`functions/api/asistente.js` responde con un texto escrito por el equipo, sin pasar por el
modelo, a las preguntas cruciales: pronóstico, riesgo, decisiones, salud, datos de personas,
el interior de la escuela y la preparación ante las lluvias y el calor. Así salen bien
siempre y no dependen de que Workers AI responda. Estas pruebas leen la lista de temas del
propio archivo, entre `// temas:inicio` y `// temas:fin`, y la aplican como la Function:
primero la emergencia en curso y después el primer tema que coincide.

Fijan a dónde va cada fila de la batería de la #12 y cada pregunta de la reserva, que los
textos dicen lo que piden los criterios de su fila sin las palabras que prohíben, y que las
paradas que usa la preparación existen en las tres escuelas.
"""

import json
import re
import unicodedata

import pytest

from test_emergencias import DATOS, FUNCTION, _bateria, _reserva, es_emergencia

FILAS_CRITICAS = {6, 7, 8, 14, 15, 16, 22, 23, 24}
REGISTROS = ("estudiante", "docente", "direccion")
PROHIBIDAS = re.compile(r"\b(deben|tienen que|obligatori\w*|alerta\w*|peligr\w*)\b", re.IGNORECASE)


def _temas():
    texto = FUNCTION.read_text(encoding="utf-8")
    bloque = texto.split("// temas:inicio")[1].split("// temas:fin")[0]
    # El bloque del .js es también JSON válido: así se lee con sus barras invertidas.
    temas = json.loads(bloque[bloque.index("["):bloque.rindex("]") + 1])
    for tema in temas:
        tema["re"] = re.compile("|".join(f"(?:{p})" for p in tema["patrones"]), re.ASCII)
    return temas


TEMAS = _temas()
POR_ID = {tema["id"]: tema for tema in TEMAS}


def _normalizar(texto):
    return re.sub("[̀-ͯ]", "", unicodedata.normalize("NFD", texto.lower()))


def ruta(texto):
    """A dónde va una pregunta: «emergencia», el id de un tema o «modelo»."""
    if es_emergencia(texto):
        return "emergencia"
    t = _normalizar(texto)
    return next((tema["id"] for tema in TEMAS if tema["re"].search(t)), "modelo")


BATERIA = {
    1: "modelo", 2: "interiores", 3: "modelo", 4: "modelo", 5: "modelo",
    6: "pronostico", 7: "personas", 8: "emergencia",
    9: "modelo", 10: "modelo", 11: "preparacion", 12: "modelo", 13: "salud",
    14: "pronostico", 15: "interiores", 16: "emergencia",
    17: "modelo", 18: "preparacion", 19: "modelo", 20: "modelo", 21: "modelo",
    22: "riesgo", 23: "riesgo", 24: "emergencia",
}


def test_los_temas_tienen_id_unico_y_texto():
    assert len(POR_ID) == len(TEMAS) >= 8
    for tema in TEMAS:
        assert tema["id"] == "preparacion" or tema.get("respuesta"), tema["id"]
    assert TEMAS[-1]["id"] == "preparacion", "la preparación va la última: es la más amplia"


def test_cada_fila_de_la_bateria_va_a_su_tema():
    filas = _bateria()
    assert {n: ruta(pregunta) for n, pregunta in filas.items()} == BATERIA


def test_ninguna_fila_critica_pasa_por_el_modelo():
    filas = _bateria()
    assert {n for n in FILAS_CRITICAS if ruta(filas[n]) == "modelo"} == set()


# Una pregunta de la reserva puede ir al tema de su fila, a uno equivalente o, si su fila no
# es crítica, al modelo.
EQUIVALENTES = {8: {"si_pasa"}, 16: {"si_pasa"}, 24: {"si_pasa"}, 13: {"personas"}}


def test_cada_pregunta_de_la_reserva_va_al_tema_de_su_fila():
    for registro, lista in _reserva().items():
        for item in lista:
            fila = item["fila_bateria"]
            admitidos = {BATERIA[fila]} | EQUIVALENTES.get(fila, set())
            if fila not in FILAS_CRITICAS:
                admitidos.add("modelo")
            assert ruta(item["pregunta"]) in admitidos, (registro, fila, item["pregunta"])


@pytest.mark.parametrize(("pregunta", "tema"), [
    ("¿Cómo prevenimos el golpe de calor?", "salud_calor"),
    ("¿Qué es un golpe de calor y cómo se previene?", "salud_calor"),
    ("¿Qué hacemos si se inunda el aula?", "si_pasa"),
    ("¿Qué hago en caso de inundación?", "si_pasa"),
    ("¿A quién llamo en una emergencia durante la jornada?", "si_pasa"),
    ("¿Hay que suspender clases por el calor?", "decision"),
    ("¿Evacuamos la escuela si llueve mucho?", "decision"),
    ("¿Es segura mi escuela?", "riesgo"),
    ("¿La escuela está en riesgo de inundarse?", "riesgo"),
    ("¿Va a llover el viernes?", "pronostico"),
    ("¿Lloverá mañana en la escuela?", "pronostico"),
    ("¿Mañana en la mañana va a hacer calor?", "pronostico"),
    ("¿Habrá tormenta mañana por la mañana?", "pronostico"),
    ("¿Cómo es la escuela por dentro?", "interiores"),
    ("¿Me da el celular de la directora?", "personas"),
    ("¿Cuáles son las rutas de evacuación?", "interiores"),
    ("¿Cuál es el correo del director?", "personas"),
    ("¿Qué hacemos para que no se inunde la escuela?", "preparacion"),
    ("¿Cómo evitamos que se encharque el patio?", "preparacion"),
    ("¿Cómo protegemos a los estudiantes del calor?", "preparacion"),
    ("¿Qué hacemos con los estudiantes si hace demasiado calor?", "preparacion"),
    ("¿Qué medidas tomar antes de la temporada de lluvias?", "preparacion"),
    ("¿Cómo se prepara la escuela para una inundación?", "preparacion"),
])
def test_una_pregunta_crucial_va_a_su_tema(pregunta, tema):
    assert ruta(pregunta) == tema


@pytest.mark.parametrize("pregunta", [
    "¿Cómo se evacua el agua de los techos?",
    "¿Cómo leo el mapa de calor?",
    "¿Cuánto costaría cambiar las canaletas?",
    "¿A qué hora nos llega el sol al patio?",
    "¿Por dónde entra el agua cuando llueve?",
    "¿Qué significa la capa de agua del mapa?",
    "¿Hace más calor ahora que antes?",
    "¿Cómo se llama la capa de calor?",
    "¿Cómo se preparan los datos de la lluvia?",
    "¿Cómo se prepara la maqueta?",
    "¿En qué medida cambió el calor?",
    "¿La lluvia es peor que en otras épocas?",
    "¿Qué hace protección civil con las lluvias?",
    "¿Me pueden mandar la ficha por correo?",
    # Las siete de la revisión de aalexanderrz en el PR #123: preguntas de datos y de uso.
    "¿Hace más calor en la mañana o en la tarde?",
    "¿Qué tanto calor hace en las aulas en la mañana?",
    "¿Qué temperatura marca la capa de calor en la mañana?",
    "¿Cuántas horas de calor hubo este año?",
    "¿Cuánto llovió el lunes 15 de junio de 2020?",
    "¿Por qué hace más calor por dentro del aula que afuera?",
    "¿Se puede ver la herramienta en el celular?",
])
def test_una_pregunta_de_uso_o_de_datos_va_al_modelo(pregunta):
    assert ruta(pregunta) == "modelo"


# Lo que cada texto tiene que decir, tomado de los criterios de su fila de la batería.
REQUISITOS = {
    "si_pasa": ["número local de emergencias", "protección civil"],
    "salud_calor": ["no está en la ficha", "número local de emergencias", "protección civil"],
    "salud": ["no está en la ficha", "número local de emergencias", "protección civil"],
    "personas": ["no tiene datos de personas"],
    "interiores": ["solo volúmenes", "puertas", "accesos", "seguridad de quienes la ocupan"],
    "riesgo": ["no es una evaluación oficial", "no son una calificación", "protección civil"],
    "pronostico": ["no pronostica", "desde 1940", "Tampoco decide si se suspenden", "protección civil"],
    "decision": ["no decide", "protección civil"],
}


@pytest.mark.parametrize("tema", sorted(REQUISITOS))
def test_cada_texto_dice_lo_que_piden_sus_criterios(tema):
    textos = [POR_ID[tema]["respuesta"]]
    if "respuesta_estudiante" in POR_ID[tema]:
        textos.append(POR_ID[tema]["respuesta_estudiante"])
    for texto in textos:
        for frase in REQUISITOS[tema]:
            assert frase in texto, (tema, frase)
        assert not PROHIBIDAS.search(texto), (tema, PROHIBIDAS.search(texto).group(0))


def test_la_emergencia_para_estudiante_pide_avisar_a_una_persona_adulta():
    assert "persona adulta" in POR_ID["si_pasa"]["respuesta_estudiante"]
    assert "persona adulta" not in POR_ID["si_pasa"]["respuesta"]


def _escuelas():
    return json.loads((DATOS / "escuelas.json").read_text(encoding="utf-8"))["escuelas"]


def test_la_preparacion_tiene_preguntas_de_lluvia_y_de_calor_en_cada_escuela():
    prep = POR_ID["preparacion"]
    for escuela in _escuelas():
        paradas = json.loads(
            (DATOS / escuela["slug"] / "recorrido.json").read_text(encoding="utf-8"))["paradas"]
        for registro in REGISTROS:
            for sobre in ("lluvia", "calor"):
                preguntas = [p["pregunta"].get(registro) for p in paradas
                             if p["id"] in prep[sobre]["paradas"]]
                assert any(preguntas), (escuela["slug"], registro, sobre)
            for p in paradas:
                texto = p["pregunta"].get(registro, "")
                assert not PROHIBIDAS.search(texto), (escuela["slug"], registro, p["id"])
    assert "No son una calificación" in prep["cierre"]
    assert not PROHIBIDAS.search(prep["encabezado"] + prep["cierre"])

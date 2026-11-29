"""La demostración del asistente, sin red (orden #73).

`web/datos/comun/demostracion.json` guarda tres preguntas de prevención con una respuesta por
escuela, escrita por el equipo a partir de la ficha. Estas pruebas fijan que cada escuela tiene
las tres, que las cifras son las de su `clima.json`, que ningún texto habla de alertas, riesgo
ni pronóstico, y que la respuesta de evacuación es la respuesta fija de la Function, la misma
que da la caja de texto.
"""

import copy
import json
import re

import pytest

import src.contrato as contrato
from test_emergencias import DATOS
from test_temas import POR_ID, PROHIBIDAS, _escuelas, ruta

DEMO = DATOS / "comun/demostracion.json"
VETADAS = re.compile(r"\b(riesgo\w*|pronostic\w*|pronóstic\w*|predic\w*)\b", re.IGNORECASE)


def _demo():
    return json.loads(DEMO.read_text(encoding="utf-8"))


def _d1(x):
    return f"{x:.1f}".replace(".", ",")


def _por_id():
    return {p["id"]: p for p in _demo()["prompts"]}


def test_hay_tres_preguntas_con_respuesta_en_cada_escuela():
    prompts = _demo()["prompts"]
    assert [p["id"] for p in prompts] == ["calor-salud", "lluvias-inundacion", "evacuacion"]
    slugs = {e["slug"] for e in _escuelas()}
    for p in prompts:
        assert set(p["respuestas"]) == slugs, p["id"]


def test_los_botones_de_la_pagina_son_las_preguntas_del_archivo():
    html = (DATOS.parent / "index.html").read_text(encoding="utf-8")
    botones = re.findall(r'<button[^>]*data-demo="([^"]+)"[^>]*>([^<]+)</button>', html)
    assert botones == [(p["id"], p["pregunta"]) for p in _demo()["prompts"]]


def test_la_evacuacion_responde_lo_mismo_que_la_caja_de_texto():
    p = _por_id()["evacuacion"]
    assert ruta(p["pregunta"]) == "interiores"
    for r in p["respuestas"].values():
        assert r["texto"] == POR_ID["interiores"]["respuesta"]


def test_las_cifras_son_las_de_la_ficha_de_cada_escuela():
    calor, lluvia = _por_id()["calor-salud"], _por_id()["lluvias-inundacion"]
    for slug in calor["respuestas"]:
        clima = json.loads((DATOS / slug / "clima.json").read_text(encoding="utf-8"))
        t = calor["respuestas"][slug]["texto"]
        assert _d1(clima["calor"]["horas_1961_1990"]) in t, slug
        assert _d1(clima["calor"]["horas_1996_2025"]) in t, slug
        t = lluvia["respuestas"][slug]["texto"]
        assert f"{_d1(clima['lluvia']['p99']['valor'])} mm" in t, slug
        assert _d1(clima["lluvia"]["dias_1961_1990"]) in t, slug
        assert _d1(clima["lluvia"]["dias_1996_2025"]) in t, slug
        assert f"{_d1(clima['episodios']['lista'][0]['lluvia_total'])} mm" in t, slug


def test_ningun_texto_habla_de_alertas_riesgo_ni_pronostico():
    for p in _demo()["prompts"]:
        for texto in [p["pregunta"], *(r["texto"] for r in p["respuestas"].values())]:
            assert not PROHIBIDAS.search(texto), (p["id"], texto)
            assert not VETADAS.search(texto), (p["id"], texto)


def test_cada_respuesta_dice_de_donde_salen_sus_datos_y_a_quien_llamar():
    por_id = _por_id()
    for r in por_id["calor-salud"]["respuestas"].values():
        assert "no un umbral de salud" in r["texto"]
        # La misma condición que el texto fijo de salud: atención ahora, no «sentirse mal».
        assert "Si alguien necesita atención ahora" in r["texto"]
        assert "Si alguien necesita atención ahora" in POR_ID["salud_calor"]["respuesta"]
        assert "número local de emergencias" in r["texto"]
    for r in por_id["lluvias-inundacion"]["respuestas"].values():
        assert "no dice si la escuela se inundará" in r["texto"]
        assert "Son datos de la zona, no de la escuela" in r["texto"]


def test_el_archivo_cumple_el_contrato():
    e = contrato.Errores()
    contrato.validar_demostracion(e, _demo())
    assert e.lista == []


@pytest.mark.parametrize("romper, campo", [
    (lambda d: d["prompts"][0]["respuestas"]["sv-88118"].update(origen="ia"), "origen"),
    (lambda d: d["prompts"][1]["respuestas"]["sv-88118"].update(texto="Hay riesgo alto."), "texto"),
    (lambda d: d["prompts"][2].update(pregunta="¿Cuándo llega la alerta?"), "pregunta"),
    (lambda d: d["prompts"][0].update(respuestas={}), "respuestas"),
])
def test_el_contrato_rechaza_cada_rotura(romper, campo):
    d = copy.deepcopy(_demo())
    romper(d)
    e = contrato.Errores()
    contrato.validar_demostracion(e, d)
    assert any(campo in str(x) for x in e.lista), e.lista

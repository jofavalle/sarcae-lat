"""La guía de antes, durante y después de las situaciones (#139) y los días de más calor de
clima.json, validados con el contrato."""

import copy
import json
from pathlib import Path

from src import contrato

ROOT = Path(__file__).resolve().parents[1]
GUIA = ROOT / "web/datos/comun/guia-situaciones.json"


def _errores(validar, d, *args):
    e = contrato.Errores()
    validar(e, d, *args)
    return [c for c, _ in e.lista]


def test_la_guia_versionada_cumple_y_nombra_lugares_de_la_maqueta():
    guia = json.loads(GUIA.read_text(encoding="utf-8"))
    assert _errores(contrato.validar_guia, guia) == []
    assert set(guia["situaciones"]) == {"calor", "lluvia", "evacuacion"}


def test_la_guia_rechaza_palabras_vetadas_y_frases_sin_lugar():
    guia = json.loads(GUIA.read_text(encoding="utf-8"))
    mala = copy.deepcopy(guia)
    mala["situaciones"]["lluvia"]["docente"]["durante"]["texto"] = "Hay riesgo en el canal."
    mala["situaciones"]["calor"]["estudiante"]["antes"]["texto"] = "Bebe agua antes de salir."
    del mala["situaciones"]["evacuacion"]["direccion"]["despues"]
    campos = _errores(contrato.validar_guia, mala)
    assert "situaciones.lluvia.docente.durante.texto" in campos
    assert "situaciones.calor.estudiante.antes.texto" in campos
    assert "situaciones.evacuacion.direccion.despues" in campos


def test_los_dias_de_mas_calor_van_en_orden_y_en_dias_de_clase():
    clima = json.loads((ROOT / "web/datos/sv-88118/clima.json").read_text(encoding="utf-8"))
    lista = clima["dias_calor"]["lista"]
    assert [d["fecha"] for d in lista] == ["2023-05-19", "2005-04-14", "2017-04-06"]
    malo = copy.deepcopy(clima)
    malo["dias_calor"]["lista"][0]["fecha"] = "2023-05-20"    # un sábado
    malo["dias_calor"]["lista"][1]["media"] = 40.0            # más que el primero
    malo["dias_calor"]["lista"][2]["temperatura"][10] += 5     # la media ya no cuadra
    campos = _errores(contrato.validar_clima, malo, "sv-88118", False, {})
    assert "dias_calor.lista[0].fecha" in campos
    assert "dias_calor.lista[1].media" in campos
    assert "dias_calor.lista[2].media" in campos

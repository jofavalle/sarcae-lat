"""Pruebas de la ficha de validación, con `metrics.json` fabricados.

Los datos se fabrican en cada prueba: los `metrics.json` reales viven en `experiments/` y
la ficha solo los resume. La serie fabricada tiene solución conocida, y los decimales se
eligen para comprobar el redondeo a una décima del contrato.
"""

import json

import pytest

import src.validacion_ficha as vf

FICHA_ANCLA = {"slug": "sv-88118", "ancla": True,
               "estacion": {"id": "ESI0000MSSA", "distancia_km": 20.5}}
FICHA_CO = {"slug": "co-nicolas-esguerra", "ancla": False,
            "estacion": {"id": "COI0000SKBO", "distancia_km": 8.1}}


def metrics_ancla() -> dict:
    return {
        "estacion": {"id": "ESI0000MSSA", "nombre": "SANTA ANA/EL PALMAR",
                     "z_estacion_m": 660.0},
        "total": {
            "horas": 5772, "dias": 692,
            "sin_correccion": {"sesgo_k": -0.1788, "error_cuadratico_medio_k": 1.5982},
            "con_correccion": {"sesgo_k": -0.0734, "error_cuadratico_medio_k": 1.5899},
        },
        "por_anio": {"2024": {}, "2025": {}},
        "commit": "d543fab7a3e8286824675116b7d449cae72118f6",
    }


def metrics_replicas() -> dict:
    def bloque(sesgo, ecm):
        return {"sin_correccion": {"sesgo_k": sesgo, "error_cuadratico_medio_k": ecm},
                "con_correccion": {"sesgo_k": sesgo - 0.7,
                                   "error_cuadratico_medio_k": ecm - 0.5}}
    return {
        "estaciones": {
            "COI0000SKBO": {
                "nombre": "Bogotá/El Dorado", "z_estacion_m": 2548.4,
                "total": {"dias": 716, "media": bloque(1.4797, 1.7601),
                          "maxima": bloque(0.03, 1.8005),
                          "minima": bloque(3.0714, 3.4084)},
                "por_anio": {"2024": {}, "2025": {}},
            },
        },
        "commit": "abcdef1",
    }


def test_ancla_documento_horario_con_horas(tmp_path):
    doc = vf.documento_validacion("sv-88118", FICHA_ANCLA, "validacion-ancla",
                                  metrics_ancla(), tmp_path / "20261128-validacion-ancla",
                                  20.5)
    assert doc["estado"] == "publicada" and doc["motivo"] is None
    assert doc["estacion"] == {
        "nombre": "Santa Ana/El Palmar",  # el metrics la trae en mayúsculas
        "fuente": vf.ESTACIONES_FUENTE["validacion-ancla"],
        "distancia": {"valor": 20.5, "unidad": "km"},
        "altitud": {"valor": 660.0, "unidad": "m"},
    }
    assert doc["periodo"] == {"desde": "2024-01-01", "hasta": "2025-12-31"}
    assert doc["unidad"] == "K"
    assert len(doc["variables"]) == 1
    v = doc["variables"][0]
    assert v["id"] == "horaria"
    assert v["emparejados"] == {"valor": 5772, "unidad": "horas"}
    assert v["sin_correccion"] == {"sesgo": -0.2, "error_cuadratico_medio": 1.6}
    assert v["con_correccion"] == {"sesgo": -0.1, "error_cuadratico_medio": 1.6}
    assert doc["experimento"] == {"ruta": "experiments/20261128-validacion-ancla",
                                  "commit": "d543fab7a3e8286824675116b7d449cae72118f6"}
    assert set(doc["texto"]) == {"estudiante", "docente", "direccion"}


def test_replica_documento_con_tres_variables_en_dias(tmp_path):
    doc = vf.documento_validacion("co-nicolas-esguerra", FICHA_CO, "validacion-replicas",
                                  metrics_replicas(),
                                  tmp_path / "20261128-validacion-replicas", 8.1)
    assert doc["estacion"]["altitud"] == {"valor": 2548.4, "unidad": "m"}
    assert [v["id"] for v in doc["variables"]] == ["media", "maxima", "minima"]
    for v in doc["variables"]:
        assert v["emparejados"] == {"valor": 716, "unidad": "días"}
        assert v["con_correccion"]["sesgo"] == pytest.approx(
            v["sin_correccion"]["sesgo"] - 0.7, abs=0.11)
    media = doc["variables"][0]
    assert media["sin_correccion"] == {"sesgo": 1.5, "error_cuadratico_medio": 1.8}
    # 0,03 K se redondea a 0,0, no a −0,0.
    assert doc["variables"][1]["sin_correccion"]["sesgo"] == 0.0


def test_retirada_no_lleva_cifras(tmp_path, monkeypatch):
    monkeypatch.setitem(vf.RETIRADAS, "sv-88118", "el retador dijo que no, el AAAA-MM-DD")
    doc = vf.documento_validacion("sv-88118", FICHA_ANCLA, "validacion-ancla",
                                  metrics_ancla(), tmp_path / "x-validacion-ancla", 20.5)
    assert doc["estado"] == "retirada"
    assert doc["motivo"].startswith("el retador")
    assert "variables" not in doc and "estacion" not in doc


def test_experimento_reciente_elige_la_fecha_mayor(tmp_path):
    for nombre in ("20261120-validacion-ancla", "20261128-validacion-ancla",
                   "20261128-validacion-replicas"):
        (tmp_path / nombre).mkdir()
    elegida = vf.experimento_reciente(tmp_path, "validacion-ancla")
    assert elegida.name == "20261128-validacion-ancla"


def test_experimento_reciente_falla_si_no_hay(tmp_path):
    with pytest.raises(SystemExit, match="validacion-ancla"):
        vf.experimento_reciente(tmp_path, "validacion-ancla")


def test_tipo_de_escuela():
    assert vf.tipo_de(FICHA_ANCLA) == "validacion-ancla"
    assert vf.tipo_de(FICHA_CO) == "validacion-replicas"


def test_con_cabecera_y_sin_generado():
    cuerpo = {"escuela": "x"}
    doc = vf.con_cabecera(cuerpo, {"utc": "t", "commit": "c", "comando": "cmd"},
                          vf.FUENTES["validacion-ancla"])
    assert doc["contrato"] == 1 and doc["escuela"] == "x"
    assert "generado" not in vf._sin_generado(doc)


def test_entradas_lee_los_dos_experimentos(tmp_path):
    for tipo, metrics in (("validacion-ancla", metrics_ancla()),
                          ("validacion-replicas", metrics_replicas())):
        carpeta = tmp_path / f"20261128-{tipo}"
        carpeta.mkdir()
        (carpeta / "metrics.json").write_text(json.dumps(metrics), encoding="utf-8")
    encontrados = vf.entradas(tmp_path)
    assert encontrados["validacion-ancla"][1]["estacion"]["id"] == "ESI0000MSSA"
    assert "COI0000SKBO" in encontrados["validacion-replicas"][1]["estaciones"]

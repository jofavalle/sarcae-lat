"""src/generar.py: el orden de los generadores y la comparación con lo versionado (orden #80).

Las pruebas de la comparación montan un repositorio mínimo en una carpeta temporal, con un
generador falso, `src/falso.py`, que escribe un JSON, un PNG y un STL. Lo versionado se
cambia en cada prueba.
"""

import json
import struct
import subprocess
import sys
import zlib
from pathlib import Path

import pytest

from src import generar

ORDEN = ["src.relieve", "src.indicadores", "src.capas", "src.agua", "src.recorrido",
         "src.validacion_ficha", "src.stl", "src.material"]

FILAS = [bytes([0]) + bytes((x * y + y) % 256 for x in range(48)) for y in range(32)]

FALSO = '''
import json, os, struct, sys, zlib
from pathlib import Path

def png(nivel):
    filas = [bytes([0]) + bytes((x * y + y) % 256 for x in range(48)) for y in range(32)]
    def trozo(tipo, datos):
        return (struct.pack(">I", len(datos)) + tipo + datos
                + struct.pack(">I", zlib.crc32(tipo + datos) & 0xFFFFFFFF))
    ihdr = struct.pack(">IIBBBBB", 48, 32, 8, 0, 0, 0, 0)
    return (b"\\x89PNG\\r\\n\\x1a\\n" + trozo(b"IHDR", ihdr)
            + trozo(b"IDAT", zlib.compress(b"".join(filas), nivel)) + trozo(b"IEND", b""))

if Path("data").exists():
    sys.exit("la copia trae data/")
if os.environ.get("FALSO_FALLA"):
    sys.exit(3)
datos = Path("web/datos")
(datos / "a.json").write_text(json.dumps(
    {"generado": {"utc": "otra hora"}, "valor": 1}), encoding="utf-8")
(datos / "b.png").write_bytes(png(9))
(datos / "c.stl").write_bytes(b"solid falso\\n" + bytes(range(64)))
print("escritos a.json, b.png y c.stl", " ".join(sys.argv[1:]))
'''


def png(filas, nivel):
    def trozo(tipo, datos):
        return (struct.pack(">I", len(datos)) + tipo + datos
                + struct.pack(">I", zlib.crc32(tipo + datos) & 0xFFFFFFFF))
    ihdr = struct.pack(">IIBBBBB", 48, len(filas), 8, 0, 0, 0, 0)
    return (generar.PNG + trozo(b"IHDR", ihdr)
            + trozo(b"IDAT", zlib.compress(b"".join(filas), nivel)) + trozo(b"IEND", b""))


PASO = (generar.Paso("falso", "src.falso"),)


@pytest.fixture
def repo(tmp_path):
    """Un repositorio con lo versionado igual a lo que escribe src/falso.py, salvo el bloque
    generado del JSON y la compresión del PNG."""
    (tmp_path / "src").mkdir()
    (tmp_path / "src/__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "src/falso.py").write_text(FALSO, encoding="utf-8")
    datos = tmp_path / "web/datos"
    datos.mkdir(parents=True)
    (datos / "escuelas.json").write_text(json.dumps(
        {"escuelas": [{"slug": "uno"}, {"slug": "dos"}]}), encoding="utf-8")
    (datos / "a.json").write_text(json.dumps(
        {"generado": {"utc": "2026-11-28T00:00:00+00:00"}, "valor": 1}), encoding="utf-8")
    (datos / "b.png").write_bytes(png(FILAS, 1))
    (datos / "c.stl").write_bytes(b"solid falso\n" + bytes(range(64)))
    return tmp_path


def comprobar(repo, capsys, pasos=PASO):
    estado = generar.main(["--todas", "--comprobar"], repo=repo, pasos=pasos)
    return estado, capsys.readouterr().out


def test_orden_de_los_generadores():
    modulos = [p.modulo for p in generar.PASOS]
    assert modulos[:len(ORDEN)] == ORDEN
    assert modulos[len(ORDEN):] == ["src.maqueta_generica", "src.capas_ejemplo"]
    relieve = generar.PASOS[0]
    assert "--desde-recorte" in relieve.argumentos
    assert relieve.vaciar == "web/datos/{escuela}/relieve"
    for paso in generar.PASOS:
        assert (generar.RAIZ / Path(*paso.modulo.split("."))).with_suffix(".py").is_file()
        assert not any("data" in a for a in paso.argumentos)
    assert not any(c == "data" or c.startswith("data/") for c in generar.COPIA)


def test_llamadas_en_orden_y_por_escuela(repo, monkeypatch, capsys):
    """Los pasos se llaman en su orden; los que llevan {escuela}, una vez por escuela."""
    llamadas = []
    real = subprocess.run

    def registrar(orden, **opciones):
        if orden[:2] == [sys.executable, "-m"]:
            llamadas.append(orden[2:])
            return subprocess.CompletedProcess(orden, 0, "", "")
        return real(orden, **opciones)

    monkeypatch.setattr(generar.subprocess, "run", registrar)
    pasos = (generar.Paso("uno", "src.a", ("--escuela", "{escuela}")),
             generar.Paso("dos", "src.b", ("--todas",)),
             generar.Paso("tres", "src.c"))
    estado, salida = comprobar(repo, capsys, pasos)
    assert estado == 0, salida
    assert llamadas == [["src.a", "--escuela", "uno"], ["src.a", "--escuela", "dos"],
                        ["src.b", "--todas"], ["src.c"]]
    assert generar.PASOS[0].llamadas(["uno"]) == [
        (["--escuela", "uno", "--desde-recorte"], "web/datos/uno/relieve")]


def test_igual_sin_generado_y_con_otra_compresion(repo, capsys):
    antes = {r: r.read_bytes() for r in (repo / "web/datos").iterdir()}
    estado, salida = comprobar(repo, capsys)
    assert estado == 0, salida
    assert "igual a lo versionado: 3 archivos, 1 PNG con los mismos píxeles" in salida
    assert "datos en orden: los 1 generadores dan lo versionado" in salida
    # --comprobar no escribe en el repositorio.
    assert {r: r.read_bytes() for r in (repo / "web/datos").iterdir()} == antes


@pytest.mark.parametrize("archivo, contenido", [
    ("a.json", json.dumps({"generado": {}, "valor": 2})),
    ("a.json", json.dumps({"generado": {}, "valor": True})),
    ("b.png", png([bytes([0]) + bytes([255]) * 48] + FILAS[1:], 9)),
    ("c.stl", b"solid falso\n" + bytes(range(63)) + b"\x00"),
])
def test_una_diferencia_se_detecta(repo, capsys, archivo, contenido):
    ruta = repo / "web/datos" / archivo
    if isinstance(contenido, str):
        ruta.write_text(contenido, encoding="utf-8")
    else:
        ruta.write_bytes(contenido)
    estado, salida = comprobar(repo, capsys)
    assert estado == 1
    assert f"web/datos/{archivo}: difiere" in salida
    assert "datos con diferencias: 1 de 1 generadores" in salida


def test_un_archivo_sin_versionar_o_que_ya_no_se_genera(repo, capsys):
    (repo / "web/datos/c.stl").unlink()
    viejo = repo / "web/datos/uno/viejo.png"
    viejo.parent.mkdir()
    viejo.write_bytes(png(FILAS, 9))
    pasos = (generar.Paso("falso", "src.falso", vaciar="web/datos/uno"),)
    estado, salida = comprobar(repo, capsys, pasos)
    assert estado == 1
    assert "web/datos/c.stl: no está versionado" in salida
    assert "web/datos/uno/viejo.png: ya no se genera" in salida
    assert viejo.is_file()  # se vacía en la copia, no en el repositorio


def test_un_generador_que_falla_para_todo(repo, capsys, monkeypatch):
    monkeypatch.setenv("FALSO_FALLA", "1")
    estado, salida = comprobar(repo, capsys, PASO * 2)
    assert estado == 1
    assert "[FALLA] falso: el generador salió con 3; no se sigue" in salida
    assert salida.count("python -m src.falso") == 1


def test_la_copia_no_trae_data(repo, capsys):
    (repo / "data/raw").mkdir(parents=True)
    estado, salida = comprobar(repo, capsys)
    assert estado == 0, salida


def test_sin_comprobar_escribe_solo_lo_que_cambia(repo, capsys):
    (repo / "web/datos/c.stl").write_bytes(b"otro")
    png_antes = (repo / "web/datos/b.png").read_bytes()
    json_antes = (repo / "web/datos/a.json").read_bytes()
    assert generar.main(["--todas"], repo=repo, pasos=PASO) == 0
    salida = capsys.readouterr().out
    assert "escritos en el repositorio: 1 archivos que cambian; 2 ya estaban al día" in salida
    assert (repo / "web/datos/c.stl").read_bytes().startswith(b"solid falso")
    assert (repo / "web/datos/b.png").read_bytes() == png_antes
    assert (repo / "web/datos/a.json").read_bytes() == json_antes

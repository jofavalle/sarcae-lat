"""Regenera todo web/datos/ desde recortes/, sin cuentas, o comprueba que lo versionado sigue al día (orden #80).

Llama, en orden, a los generadores del proyecto, cada uno con su propio comando:

 1. el relieve, desde el recorte de NASADEM (`src.relieve --escuela <slug> --desde-recorte`);
 2. los indicadores de ERA5 (`src.indicadores --escuela <slug>`);
 3. las capas del mapa (`src.capas --todas`);
 4. el agua (`src.agua --todas`);
 5. el recorrido (`src.recorrido --escuela <slug>`);
 6. la validación en la ficha (`src.validacion_ficha --todas`);
 7. el STL (`src.stl --todas`);
 8. el material: los límites y el glosario (`src.material`);
 9. la maqueta genérica (`src.maqueta_generica`);
10. las capas del ejemplo (`src.capas_ejemplo`).

Las escuelas son las de `web/datos/escuelas.json`, en su orden. Cada generador lee de
`recortes/`, `docs/` y `experiments/`, y de lo que escribieron los anteriores. Nunca lee de
`data/raw/`.

Los generadores corren siempre en una copia temporal de las carpetas de COPIA, sin `data/`:
un generador que buscara `data/raw/` fallaría. Antes del relieve se vacía su carpeta en la
copia, porque `src.relieve` no escribe sobre teselas de otra ejecución. Después, cada archivo
que escribe un paso se compara con el del repositorio: los JSON y GeoJSON sin su bloque
`generado`; los PNG por su cabecera y sus píxeles descomprimidos, byte a byte, porque la
compresión depende del zlib de cada Python; y el resto, como los STL, byte a byte.

- Con `--comprobar`, no se escribe nada en el repositorio, y sale con 1 si algo difiere. En un
  clon limpio, el repositorio es lo versionado.
- Sin `--comprobar`, se copian al repositorio los archivos que cambian. Los que no cambian
  conservan su bloque `generado`. No se borra nada: si un generador ya no escribe un archivo
  versionado, se avisa, para quitarlo a mano.
"""

import argparse
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
ESCUELAS = "web/datos/escuelas.json"
# Lo que leen y escriben los generadores. data/ no está, a propósito.
COPIA = ("src", "recortes", "web/datos", "web/direcciones", "docs", "experiments")
ESCUELA = "{escuela}"
JSON = {".json", ".geojson"}
PNG = b"\x89PNG\r\n\x1a\n"
MAX_LISTA = 20


@dataclass(frozen=True)
class Paso:
    nombre: str
    modulo: str
    argumentos: tuple = ()
    vaciar: str = ""  # carpeta que el generador quiere vacía, con {escuela} si va por escuela

    def llamadas(self, escuelas) -> list:
        """[(argumentos, carpeta que vaciar o "")]: una por escuela si llevan {escuela}."""
        if ESCUELA in self.argumentos:
            return [([a.replace(ESCUELA, e) for a in self.argumentos],
                     self.vaciar.replace(ESCUELA, e)) for e in escuelas]
        return [(list(self.argumentos), self.vaciar)]


PASOS = (
    Paso("relieve", "src.relieve", ("--escuela", ESCUELA, "--desde-recorte"),
         vaciar=f"web/datos/{ESCUELA}/relieve"),
    Paso("indicadores", "src.indicadores", ("--escuela", ESCUELA)),
    Paso("capas", "src.capas", ("--todas",)),
    Paso("agua", "src.agua", ("--todas",)),
    Paso("recorrido", "src.recorrido", ("--escuela", ESCUELA)),
    Paso("validación en la ficha", "src.validacion_ficha", ("--todas",)),
    Paso("STL", "src.stl", ("--todas",)),
    Paso("material", "src.material"),
    Paso("maqueta genérica", "src.maqueta_generica"),
    Paso("ejemplo", "src.capas_ejemplo"),
)


def escuelas_de(raiz: Path) -> list:
    datos = json.loads((raiz / ESCUELAS).read_text(encoding="utf-8"))
    return [e["slug"] for e in datos["escuelas"]]


def fotografia(raiz: Path) -> dict:
    """{ruta relativa: (tamaño, mtime_ns)} de los archivos de las carpetas de COPIA."""
    archivos = {}
    for carpeta in COPIA:
        for ruta in (raiz / carpeta).rglob("*"):
            if ruta.is_file() and "__pycache__" not in ruta.parts:
                estado = ruta.stat()
                archivos[ruta.relative_to(raiz).as_posix()] = (estado.st_size, estado.st_mtime_ns)
    return archivos


def copiar(origen: Path, destino: Path) -> None:
    for carpeta in COPIA:
        if (origen / carpeta).is_dir():
            shutil.copytree(origen / carpeta, destino / carpeta,
                            ignore=shutil.ignore_patterns("__pycache__"))


def sin_generado(valor):
    if isinstance(valor, dict):
        return {k: sin_generado(v) for k, v in valor.items() if k != "generado"}
    if isinstance(valor, list):
        return [sin_generado(v) for v in valor]
    return valor


def contenido_png(datos: bytes):
    """(fragmentos que no son IDAT, filas de píxeles descomprimidas), o None si no es un PNG.

    Las filas son las que comprime write_png, con su byte de filtro: dos PNG con el mismo
    contenido son iguales aunque los haya comprimido otro zlib.
    """
    if not datos.startswith(PNG):
        return None
    fragmentos, idat, i = [], [], len(PNG)
    try:
        while i < len(datos):
            largo = struct.unpack(">I", datos[i:i + 4])[0]
            tipo, cuerpo = datos[i + 4:i + 8], datos[i + 8:i + 8 + largo]
            if tipo == b"IDAT":
                idat.append(cuerpo)
            else:
                fragmentos.append((tipo, cuerpo))
            i += 12 + largo
        return fragmentos, zlib.decompress(b"".join(idat))
    except (struct.error, zlib.error):
        return None


def comparar(a: Path, b: Path):
    """"bytes" o "píxeles" si son iguales, o None.

    Los JSON, sin su bloque generado. Los PNG, byte a byte o, si no, por sus píxeles: la
    compresión depende del zlib de cada Python (zlib-ng en el 3.14 de Windows, zlib en el
    3.13 y en casi todo Linux), no del código ni de los datos. El resto, como los STL, byte a
    byte.
    """
    uno, otro = a.read_bytes(), b.read_bytes()
    if a.suffix in JSON:
        try:
            uno, otro = (json.loads(d.decode("utf-8")) for d in (uno, otro))
        except ValueError:
            return "bytes" if uno == otro else None
        # json.dumps distingue 1 de 1.0 y de true, que en Python son iguales.
        return "bytes" if (json.dumps(sin_generado(uno), ensure_ascii=False)
                           == json.dumps(sin_generado(otro), ensure_ascii=False)) else None
    if uno == otro:
        return "bytes"
    if a.suffix == ".png":
        pixeles = contenido_png(uno)
        if pixeles is not None and pixeles == contenido_png(otro):
            return "píxeles"
    return None


def diferencias(rutas, copia: Path, repo: Path) -> tuple:
    """([(ruta, motivo)] de las rutas escritas en la copia que no son como en el repositorio,
    número de PNG iguales solo en sus píxeles)."""
    distintos, por_pixeles = [], 0
    for ruta in sorted(rutas):
        if not (repo / ruta).is_file():
            distintos.append((ruta, "no está versionado"))
            continue
        igual = comparar(copia / ruta, repo / ruta)
        if igual is None:
            distintos.append((ruta, "difiere"))
        por_pixeles += igual == "píxeles"
    return distintos, por_pixeles


def entorno(repo: Path) -> dict:
    """El de este proceso, con la salida en UTF-8 y, si repo es un clon de git, su GIT_DIR:
    así el bloque generado de lo que se escribe lleva el commit del repositorio."""
    variables = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    git = subprocess.run(["git", "rev-parse", "--absolute-git-dir"], cwd=repo,
                         capture_output=True, text=True)
    if git.returncode == 0 and git.stdout.strip():
        variables["GIT_DIR"] = git.stdout.strip()
    return variables


def vaciar(copia: Path, carpeta: str) -> None:
    destino = (copia / carpeta).resolve()
    if copia.resolve() not in destino.parents:
        raise ValueError(f"{carpeta} no está dentro de la copia")
    if destino.is_dir():
        shutil.rmtree(destino)


def regenerar(copia: Path, repo: Path, pasos, comprobando: bool):
    """Ejecuta los pasos en la copia. Devuelve (escritos, borrados, pasos distintos), o None
    si un generador falla."""
    variables = entorno(repo)
    escuelas = escuelas_de(copia)
    print(f"escuelas: {', '.join(escuelas)}")
    escritos, borrados, pasos_distintos = set(), set(), 0
    for i, paso in enumerate(pasos, 1):
        antes = fotografia(copia)
        print(f"{i}. {paso.nombre}")
        for argumentos, carpeta in paso.llamadas(escuelas):
            if carpeta:
                vaciar(copia, carpeta)
            print(f"   python -m {' '.join([paso.modulo, *argumentos])}")
            hecho = subprocess.run([sys.executable, "-m", paso.modulo, *argumentos], cwd=copia,
                                   env=variables, capture_output=True, text=True,
                                   encoding="utf-8", errors="replace")
            if hecho.returncode != 0:
                for linea in (hecho.stdout + hecho.stderr).rstrip().splitlines()[-40:]:
                    print(f"     | {linea}")
                print(f"   [FALLA] {paso.nombre}: el generador salió con {hecho.returncode}; "
                      "no se sigue")
                return None
        despues = fotografia(copia)
        nuevos = {r for r, e in despues.items() if antes.get(r) != e}
        quitados = {r for r in set(antes) - set(despues) if (repo / r).is_file()}
        escritos |= nuevos
        borrados = (borrados | quitados) - set(despues)
        distintos, por_pixeles = diferencias(nuevos, copia, repo)
        distintos += [(r, "ya no se genera") for r in sorted(quitados)]
        if not distintos:
            nota = (f", {por_pixeles} PNG con los mismos píxeles y otra compresión"
                    if por_pixeles else "")
            print(f"   igual a lo versionado: {len(nuevos)} archivos{nota}")
            continue
        pasos_distintos += 1
        etiqueta = "[FALLA] distinto" if comprobando else "distinto"
        print(f"   {etiqueta} de lo versionado: {len(distintos)} de {len(nuevos)} archivos")
        for ruta, motivo in distintos[:MAX_LISTA]:
            print(f"     {ruta}: {motivo}")
        if len(distintos) > MAX_LISTA:
            print(f"     y {len(distintos) - MAX_LISTA} más")
    return escritos, borrados, pasos_distintos


def escribir(copia: Path, repo: Path, escritos, borrados) -> None:
    cambian = [r for r, _ in diferencias(escritos, copia, repo)[0]]
    for ruta in cambian:
        (repo / ruta).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(copia / ruta, repo / ruta)
    print(f"escritos en el repositorio: {len(cambian)} archivos que cambian; "
          f"{len(escritos) - len(cambian)} ya estaban al día")
    for ruta in sorted(borrados):
        print(f"   sobra {ruta}: ya no lo escribe ningún generador; se quita a mano")


def main(argv=None, repo: Path = RAIZ, pasos=PASOS) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--todas", action="store_true", required=True,
                        help="todas las escuelas de web/datos/escuelas.json y los datos comunes")
    parser.add_argument("--comprobar", action="store_true",
                        help="compara lo regenerado con lo versionado, sin escribir en el "
                             "repositorio")
    args = parser.parse_args(argv)
    with tempfile.TemporaryDirectory(prefix="sarcae-generar-") as temporal:
        copia = Path(temporal)
        copiar(repo, copia)
        print(f"copia temporal de {', '.join(c + '/' for c in COPIA)}, sin data/")
        hecho = regenerar(copia, repo, pasos, args.comprobar)
        if hecho is None:
            return 1
        escritos, borrados, pasos_distintos = hecho
        if not args.comprobar:
            escribir(copia, repo, escritos, borrados)
            return 0
    if pasos_distintos:
        print(f"datos con diferencias: {pasos_distintos} de {len(pasos)} generadores")
        return 1
    print(f"datos en orden: los {len(pasos)} generadores dan lo versionado")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())

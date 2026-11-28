"""Imprime la ficha de cada escuela en los tres registros: los PDF del material educativo, en
`web/material/`, con `material.json`, que la ficha lee para enlazarlos (orden #74).

Sirve `web/` con `http.server` en un puerto libre de localhost, nunca desde una ruta de
archivo, y llama a Edge o a Chrome sin interfaz sobre `?escuela=<slug>&registro=<registro>`,
con `--no-pdf-header-footer`: así ningún PDF lleva una ruta del disco. Lo que entra en el papel
lo decide `web/estilo/imprimir.css`. Mientras imprime, el servidor no sirve `material/`: cada
PDF sale igual haya o no un `material.json` de una ejecución anterior.

Busca el navegador en sus rutas habituales, primero Edge y después Chrome, o lo recibe con
`--navegador`. Cada PDF tiene 4 páginas y 500 KB como mucho; si alguno se pasa, no escribe
`material.json` y sale con 1.

`--comprobar` no genera nada: verifica que cada PDF empieza por `%PDF`, que tiene 4 páginas y
500 KB como mucho, que no lleva ninguna dirección local ni de archivo, y que está en
`material.json` con esas páginas y esos KB.

Uso, desde la raíz del repositorio:

    python -m src.imprimir --todas
    python -m src.imprimir --comprobar
    python -m src.imprimir --todas --navegador "C:/Program Files/Google/Chrome/Application/chrome.exe"

Solo usa la biblioteca estándar.
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from src.contrato import Errores, validar_material
from src.recortes import RAIZ, generado, guardar_json

WEB = RAIZ / "web"
MATERIAL = WEB / "material"
ESCUELAS = WEB / "datos" / "escuelas.json"
HOJA = "web/estilo/imprimir.css"
REGISTROS = ("estudiante", "docente", "direccion")
COMANDO = "python -m src.imprimir --todas"
REPO = "https://github.com/jofavalle/sarcae-lat/blob/main/"

MAX_PAGINAS = 4
MAX_KB = 500
# Tiempo virtual que el navegador deja a la página para cargar sus JSON y pintarlos antes de
# imprimir: app.js los pide con fetch después del evento load. No es tiempo de reloj.
PRESUPUESTO_MS = 15000
ESPERA_S = 120
# La ventana en que se pinta la página: ficha.js dibuja las series anuales al ancho de su caja,
# y la hoja de impresión las escala al del papel. Con 1000 px de ancho salen algo más bajas.
VENTANA = "1000,1300"

# Las rutas habituales, en el orden en que se prueban: primero Edge, después Chrome.
_PROGRAMAS = [os.environ.get(v) for v in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
RUTAS_NAVEGADOR = [
    *(Path(p, "Microsoft/Edge/Application/msedge.exe") for p in _PROGRAMAS if p),
    *(Path(p, "Google/Chrome/Application/chrome.exe") for p in _PROGRAMAS if p),
    Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
    Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
]
NOMBRES_NAVEGADOR = ("microsoft-edge", "microsoft-edge-stable", "google-chrome",
                     "google-chrome-stable", "chromium", "chromium-browser")

# Lo que un PDF no puede llevar: una dirección de archivo o la del servidor local.
DIRECCIONES_LOCALES = (b"file:", b"127.0.0.1", b"localhost")
PAGINA = re.compile(rb"/Type\s*/Page(?![A-Za-z])")


def archivo_pdf(slug, registro):
    return f"{slug}-{registro}.pdf"


def escuelas():
    """Los slugs de escuelas.json, en su orden."""
    datos = json.loads(ESCUELAS.read_text(encoding="utf-8"))
    return [e["slug"] for e in datos["escuelas"]]


def buscar_navegador(dado=None):
    if dado:
        ruta = Path(dado)
        if not ruta.is_file():
            raise FileNotFoundError(f"--navegador: {dado} no es un archivo")
        return ruta
    for ruta in RUTAS_NAVEGADOR:
        if ruta.is_file():
            return ruta
    for nombre in NOMBRES_NAVEGADOR:
        encontrado = shutil.which(nombre)
        if encontrado:
            return Path(encontrado)
    raise FileNotFoundError("no encuentro Edge ni Chrome en sus rutas habituales: "
                            "pásalo con --navegador")


# El servidor

class _Pagina(SimpleHTTPRequestHandler):
    """Sirve web/ sin escribir cada petición, con los tipos que exige un módulo de JavaScript
    (en Windows, el registro puede dar .js como text/plain), y sin `material/`."""

    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json",
        ".css": "text/css", ".woff2": "font/woff2", ".svg": "image/svg+xml",
        ".geojson": "application/geo+json",
    }

    def do_GET(self):
        if self.path.split("?", 1)[0].startswith("/material/"):
            self.send_error(404)
            return
        super().do_GET()

    def do_HEAD(self):
        if self.path.split("?", 1)[0].startswith("/material/"):
            self.send_error(404)
            return
        super().do_HEAD()

    def log_message(self, formato, *args):
        pass


class Servidor:
    """web/ en http://127.0.0.1:<puerto libre>/, en un hilo, mientras dura el bloque with."""

    def __enter__(self):
        self.http = ThreadingHTTPServer(("127.0.0.1", 0), partial(_Pagina, directory=str(WEB)))
        self.url = f"http://127.0.0.1:{self.http.server_address[1]}/"
        self.hilo = threading.Thread(target=self.http.serve_forever, daemon=True)
        self.hilo.start()
        return self

    def __exit__(self, *_):
        self.http.shutdown()
        self.http.server_close()


# Los PDF

def paginas(datos: bytes) -> int:
    """Las páginas de un PDF: sus objetos /Type /Page, sin contar los nodos /Pages."""
    return len(PAGINA.findall(datos))


def kb(n_bytes: int) -> float:
    """KB de 1000 bytes con una décima, redondeando la mitad hacia arriba, como
    src.presupuesto.kb."""
    return ((n_bytes + 50) // 100) / 10


def medir(ruta: Path):
    """(páginas, KB, problemas) de un PDF."""
    if not ruta.is_file():
        return None, None, ["falta"]
    datos = ruta.read_bytes()
    problemas = []
    if not datos.startswith(b"%PDF"):
        problemas.append("no empieza por %PDF")
    n = paginas(datos)
    if n == 0:
        problemas.append("no se pudieron contar sus páginas")
    elif n > MAX_PAGINAS:
        problemas.append(f"tiene {n} páginas, y el máximo es {MAX_PAGINAS}")
    peso = kb(len(datos))
    if peso > MAX_KB:
        problemas.append(f"pesa {peso} KB, y el máximo es {MAX_KB}")
    for direccion in DIRECCIONES_LOCALES:
        if direccion in datos:
            problemas.append(f"lleva una dirección local ({direccion.decode()})")
    return n, peso, problemas


def imprimir(navegador: Path, url: str, destino: Path, perfil: str):
    """Imprime url en destino con el navegador sin interfaz. Devuelve el error, o None.

    El destino va como ruta absoluta: en Windows, el navegador cambia su carpeta de trabajo a
    la de su programa al arrancar, y una relativa acabaría allí. La ruta solo va en la orden;
    dentro del PDF no queda, porque la página llega por HTTP y sin cabeceras."""
    destino.unlink(missing_ok=True)
    orden = [
        str(navegador), "--headless", "--disable-gpu", "--no-first-run",
        "--no-default-browser-check", f"--user-data-dir={perfil}",
        f"--window-size={VENTANA}", f"--virtual-time-budget={PRESUPUESTO_MS}",
        "--no-pdf-header-footer", f"--print-to-pdf={destino}",
        url,
    ]
    try:
        r = subprocess.run(orden, cwd=RAIZ, capture_output=True, text=True,
                           errors="replace", timeout=ESPERA_S)
    except subprocess.TimeoutExpired:
        return f"el navegador no terminó en {ESPERA_S} s"
    if not destino.is_file():
        lineas = (r.stderr or r.stdout).strip().splitlines()
        # La salida del navegador trae ruido de otros componentes: se busca la de la impresión.
        motivo = next((l for l in reversed(lineas) if "headless" in l or "pdf" in l.lower()),
                      lineas[-1] if lineas else "")
        return "el navegador no escribió el PDF" + (f": {motivo.split('] ', 1)[-1]}" if motivo else "")
    return None


def documento(pdfs):
    hoja = (RAIZ / HOJA).read_bytes()
    return {
        "contrato": 1,
        "generado": generado(COMANDO),
        "fuentes": [{
            "nombre": "Ficha de SARCAE-LAT para imprimir, del equipo Itzpapálotl",
            "version": "sha256:" + hashlib.sha256(hoja).hexdigest(),
            "licencia": "CC-BY-4.0",
            "url": REPO + HOJA,
        }],
        "pdfs": pdfs,
    }


# La salida

def _tabla(filas):
    """Una fila por PDF: escuela, registro, páginas, KB y estado."""
    cabeza = ("Escuela", "Registro", "Páginas", "KB", "Estado")
    texto = [(s, r, "—" if n is None else str(n), "—" if k is None else f"{k:.1f}", e)
             for s, r, n, k, e in filas]
    anchos = [max(len(c), *(len(f[i]) for f in texto)) for i, c in enumerate(cabeza)]
    alinear = ("<", "<", ">", ">", "<")
    for fila in [cabeza, *texto]:
        print("  ".join(f"{v:{a}{w}}" for v, a, w in zip(fila, alinear, anchos)).rstrip())


def todas(navegador: Path) -> int:
    MATERIAL.mkdir(parents=True, exist_ok=True)
    filas, pdfs, fallos = [], [], 0
    print(f"Navegador: {navegador.name}")
    with Servidor() as servidor, tempfile.TemporaryDirectory(
            prefix="sarcae-imprimir-", ignore_cleanup_errors=True) as perfil:
        for slug in escuelas():
            for registro in REGISTROS:
                destino = MATERIAL / archivo_pdf(slug, registro)
                url = f"{servidor.url}?escuela={slug}&registro={registro}"
                error = imprimir(navegador, url, destino, perfil)
                n, peso, problemas = medir(destino) if error is None else (None, None, [error])
                fallos += bool(problemas)
                filas.append((slug, registro, n, peso, "; ".join(problemas) or "en orden"))
                if not problemas:
                    pdfs.append({"escuela": slug, "registro": registro,
                                 "archivo": destino.name, "paginas": n, "kb": peso})
    _tabla(filas)
    print()
    if fallos:
        print(f"{fallos} PDF con problemas: material.json no se escribe")
        return 1
    guardar_json(MATERIAL / "material.json", documento(pdfs))
    print(f"{len(pdfs)} PDF y material.json, escritos en web/material/")
    return 0


def comprobar() -> int:
    ruta = MATERIAL / "material.json"
    errores = []
    material = {}
    if not ruta.is_file():
        errores.append("material.json: falta")
    else:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        e = Errores()
        validar_material(e, datos, MATERIAL)
        errores += [f"material.json: {campo}: {mensaje}" for campo, mensaje in e.lista]
        for p in datos.get("pdfs", []) if isinstance(datos, dict) else []:
            if isinstance(p, dict):
                material[(p.get("escuela"), p.get("registro"))] = p

    filas, fallos = [], 0
    previstos = set()
    for slug in escuelas():
        for registro in REGISTROS:
            previstos.add((slug, registro))
            nombre = archivo_pdf(slug, registro)
            n, peso, problemas = medir(MATERIAL / nombre)
            entrada = material.get((slug, registro))
            if entrada is None:
                problemas.append("no está en material.json")
            elif n is not None:
                if entrada.get("archivo") != nombre:
                    problemas.append(f"material.json lo llama {entrada.get('archivo')!r}")
                if entrada.get("paginas") != n or entrada.get("kb") != peso:
                    problemas.append(f"material.json dice {entrada.get('paginas')} páginas y "
                                     f"{entrada.get('kb')} KB")
            fallos += bool(problemas)
            filas.append((slug, registro, n, peso, "; ".join(problemas) or "en orden"))
    for slug, registro in sorted(set(material) - previstos, key=str):
        errores.append(f"material.json: {slug}, {registro}: no es una escuela y un registro "
                       "de escuelas.json")

    _tabla(filas)
    print()
    for error in errores:
        print(error)
    if fallos or errores:
        print(f"{fallos + len(errores)} problemas en el material para imprimir")
        return 1
    print(f"{len(filas)} PDF en orden, y en material.json")
    return 0


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    modo = parser.add_mutually_exclusive_group(required=True)
    modo.add_argument("--todas", action="store_true",
                      help="imprime los PDF de todas las escuelas en los tres registros")
    modo.add_argument("--comprobar", action="store_true",
                      help="verifica los PDF y material.json, sin generar nada")
    parser.add_argument("--navegador", help="la ruta de Edge o de Chrome, si no está en las "
                                            "habituales")
    args = parser.parse_args(argv)
    if args.comprobar:
        return comprobar()
    try:
        navegador = buscar_navegador(args.navegador)
    except FileNotFoundError as error:
        print(error)
        return 1
    return todas(navegador)


if __name__ == "__main__":
    raise SystemExit(main())

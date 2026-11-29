"""Captura la imagen de la portada, web/img/portada-3d.webp: el mapa 3D de la escuela ancla,
tal como lo dibuja el sitio (orden #127).

Sirve web/ en local con el servidor de src/imprimir.py, abre Edge o Chrome sin interfaz y lo
maneja por el protocolo de DevTools (CDP), con un cliente WebSocket mínimo de la biblioteca
estándar. Así el sitio no lleva ningún código para la captura:

1. abre `?escuela=<ancla>#explorar`, que está en 3D, y cierra la guía de la primera visita;
2. fija el lienzo en ANCHO × ALTO píxeles, para que la imagen salga con esa proporción;
3. pulsa «Abrir el mapa», espera a que MapLibre no tenga nada pendiente (su evento idle) y
   acerca la cámara a la escuela (ZOOM_EXTRA, INCLINACION y RUMBO);
4. oculta los mandos de MapLibre, porque la imagen lleva los créditos en su pie, en index.html;
5. guarda en WebP el recuadro del lienzo, con `Page.captureScreenshot`.

El WebGL sin interfaz va por SwiftShader, en la CPU. Si el navegador no lo tiene, el mapa no se
abre y la captura sale con 1; con --con-ventana se usa un navegador visible, con la GPU.

Uso, desde la raíz del repositorio:

    python -m src.captura
    python -m src.captura --calidad 60 --navegador "C:/Program Files/Google/Chrome/Application/chrome.exe"
"""

import argparse
import base64
import json
import os
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from src.imprimir import ESCUELAS, Servidor, buscar_navegador
from src.recortes import RAIZ

DESTINO = RAIZ / "web" / "img" / "portada-3d.webp"
# La imagen, en píxeles: la misma proporción que width y height de su <img> en index.html.
ANCHO, ALTO = 720, 450
CALIDAD = 40
# La imagen cuenta en la fila de imágenes de la portada de la ADR-001, con el globo.
MAX_BYTES = 30_000
ESPERA_S = 120
VENTANA = (1440, 1000)
# La cámara de la imagen, más cerca y menos inclinada que la del sitio, para que la escuela
# quede en el centro y el horizonte no se lleve la mitad de arriba: zum que se suma al del
# sitio, inclinación y rumbo, en grados.
ZOOM_EXTRA, INCLINACION, RUMBO = 0.5, 52, -25


def ancla():
    """La fila de la escuela ancla de escuelas.json."""
    datos = json.loads(ESCUELAS.read_text(encoding="utf-8"))["escuelas"]
    return next((e for e in datos if e.get("ancla")), datos[0])


# El cliente WebSocket: lo justo para hablar con DevTools en local (RFC 6455).

class WebSocket:
    def __init__(self, url):
        resto = url.removeprefix("ws://")
        anfitrion, _, ruta = resto.partition("/")
        host, _, puerto = anfitrion.partition(":")
        self.s = socket.create_connection((host, int(puerto)), timeout=ESPERA_S)
        clave = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((f"GET /{ruta} HTTP/1.1\r\nHost: {anfitrion}\r\nUpgrade: websocket\r\n"
                        f"Connection: Upgrade\r\nSec-WebSocket-Key: {clave}\r\n"
                        "Sec-WebSocket-Version: 13\r\n\r\n").encode())
        respuesta = b""
        while b"\r\n\r\n" not in respuesta:
            trozo = self.s.recv(4096)
            if not trozo:
                raise ConnectionError("DevTools cerró la conexión")
            respuesta += trozo
        if b" 101 " not in respuesta.split(b"\r\n", 1)[0]:
            raise ConnectionError(respuesta.split(b"\r\n", 1)[0].decode(errors="replace"))
        self.pendiente = respuesta.split(b"\r\n\r\n", 1)[1]

    def _leer(self, n):
        while len(self.pendiente) < n:
            trozo = self.s.recv(65536)
            if not trozo:
                raise ConnectionError("DevTools cerró la conexión")
            self.pendiente += trozo
        datos, self.pendiente = self.pendiente[:n], self.pendiente[n:]
        return datos

    def enviar(self, texto):
        datos = texto.encode()
        n = len(datos)
        cabeza = bytes([0x81])
        if n < 126:
            cabeza += bytes([0x80 | n])
        elif n < 65536:
            cabeza += bytes([0x80 | 126]) + struct.pack(">H", n)
        else:
            cabeza += bytes([0x80 | 127]) + struct.pack(">Q", n)
        mascara = os.urandom(4)
        self.s.sendall(cabeza + mascara + bytes(b ^ mascara[i % 4] for i, b in enumerate(datos)))

    def recibir(self):
        mensaje = b""
        while True:
            b0, b1 = self._leer(2)
            n = b1 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._leer(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._leer(8))[0]
            mascara = self._leer(4) if b1 & 0x80 else None
            datos = self._leer(n)
            if mascara:
                datos = bytes(b ^ mascara[i % 4] for i, b in enumerate(datos))
            if b0 & 0x0F == 0x8:
                raise ConnectionError("DevTools cerró la conexión")
            if b0 & 0x0F in (0x9, 0xA):
                continue
            mensaje += datos
            if b0 & 0x80:
                return mensaje.decode()

    def close(self):
        self.s.close()


class DevTools:
    def __init__(self, url):
        self.ws = WebSocket(url)
        self.n = 0

    def __call__(self, metodo, **params):
        self.n += 1
        self.ws.enviar(json.dumps({"id": self.n, "method": metodo, "params": params}))
        while True:
            respuesta = json.loads(self.ws.recibir())
            if respuesta.get("id") == self.n:
                if "error" in respuesta:
                    raise RuntimeError(f"{metodo}: {respuesta['error'].get('message')}")
                return respuesta.get("result", {})

    def evaluar(self, expresion):
        r = self("Runtime.evaluate", expression=expresion, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in r:
            detalle = r["exceptionDetails"]
            raise RuntimeError(detalle.get("exception", {}).get("description") or detalle.get("text"))
        return r.get("result", {}).get("value")

    def esperar(self, expresion, plazo=ESPERA_S, que="la página"):
        limite = time.monotonic() + plazo
        while time.monotonic() < limite:
            if self.evaluar(expresion):
                return
            time.sleep(0.3)
        raise TimeoutError(f"{que} no estuvo lista en {plazo} s")


# Lo que se hace en la página. El lienzo se fija antes de abrir el mapa, para que MapLibre
# encuadre la escuela con ese tamaño.
FIJAR = f"""(() => {{
  document.getElementById("guia")?.close();
  const s = document.createElement("style");
  s.textContent = `#explorar .lienzo {{ width: {ANCHO}px; height: {ALTO}px; aspect-ratio: auto; }}
    .mapa-lienzo {{ border: 0; border-radius: 0; }}`;
  document.head.append(s);
  return true;
}})()"""
ABRIR = "document.querySelector('.mapa-pedir button')?.click(), true"
CAMARA = """new Promise((ok) => {{
  const m = document.getElementById("mapa").mapa;
  m.jumpTo({{ center: [{lon}, {lat}], zoom: m.getZoom() + {zoom}, pitch: {pitch}, bearing: {rumbo} }});
  m.once("idle", () => ok(true));
  m.triggerRepaint();
}})"""
QUIETO = """new Promise((ok, mal) => {
  const t0 = Date.now();
  (function mirar() {
    const m = document.getElementById("mapa")?.mapa;
    if (m && m.loaded() && m.areTilesLoaded()) { m.once("idle", () => ok(true)); m.triggerRepaint(); }
    else if (document.querySelector("#mapa .mapa-aviso")) mal(new Error(document.querySelector("#mapa .mapa-aviso").textContent));
    else if (Date.now() - t0 > 90000) mal(new Error("el mapa no terminó de cargar"));
    else setTimeout(mirar, 300);
  })();
})"""
LIMPIAR = """new Promise((ok) => {
  const s = document.createElement("style");
  s.textContent = ".maplibregl-control-container, .mapa-rotulo, .mapa-estado { display: none !important; }";
  document.head.append(s);
  requestAnimationFrame(() => requestAnimationFrame(() => {
    // El recorte de captureScreenshot va en coordenadas del documento, no de la ventana.
    const r = document.querySelector(".mapa-lienzo").getBoundingClientRect();
    ok({ x: r.x + scrollX, y: r.y + scrollY, width: r.width, height: r.height });
  }));
})"""


def capturar(navegador, calidad, con_ventana):
    with Servidor() as servidor, tempfile.TemporaryDirectory(prefix="sarcae-captura-", ignore_cleanup_errors=True) as perfil:
        orden = [str(navegador), "--remote-debugging-port=0", f"--user-data-dir={perfil}",
                 "--no-first-run", "--no-default-browser-check",
                 f"--window-size={VENTANA[0]},{VENTANA[1]}", "about:blank"]
        if not con_ventana:
            orden[1:1] = ["--headless=new", "--enable-unsafe-swiftshader", "--use-angle=swiftshader",
                          "--ignore-gpu-blocklist"]
        proceso = subprocess.Popen(orden, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            # El navegador escribe su puerto en DevToolsActivePort, dentro del perfil.
            archivo = Path(perfil, "DevToolsActivePort")
            limite = time.monotonic() + 30
            while not archivo.is_file() or not archivo.read_text().strip():
                if time.monotonic() > limite or proceso.poll() is not None:
                    raise RuntimeError("el navegador no abrió DevTools")
                time.sleep(0.2)
            puerto = archivo.read_text().split()[0]
            with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/json/list", timeout=10) as r:
                pagina = next(t for t in json.load(r) if t["type"] == "page")
            cdp = DevTools(pagina["webSocketDebuggerUrl"])
            try:
                cdp("Emulation.setDeviceMetricsOverride", width=VENTANA[0], height=VENTANA[1],
                    deviceScaleFactor=1, mobile=False)
                escuela = ancla()
                cdp("Page.navigate", url=f"{servidor.url}?escuela={escuela['slug']}#explorar")
                cdp.esperar("document.readyState === 'complete' && !!document.querySelector('.mapa-pedir button')",
                            que="El botón del mapa")
                cdp.evaluar(FIJAR)
                cdp.evaluar(ABRIR)
                cdp.evaluar(QUIETO)
                cdp.evaluar(CAMARA.format(lon=escuela["lon"], lat=escuela["lat"], zoom=ZOOM_EXTRA,
                                          pitch=INCLINACION, rumbo=RUMBO))
                caja = cdp.evaluar(LIMPIAR)
                imagen = cdp("Page.captureScreenshot", format="webp", quality=calidad,
                             clip={**caja, "scale": 1})["data"]
            finally:
                cdp.ws.close()
        finally:
            proceso.terminate()
            try:
                proceso.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proceso.kill()
    return base64.b64decode(imagen)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--navegador", help="ruta de Edge o de Chrome")
    parser.add_argument("--calidad", type=int, default=CALIDAD, help=f"calidad del WebP, de 0 a 100 (por defecto, {CALIDAD})")
    parser.add_argument("--con-ventana", action="store_true", help="con un navegador visible, que usa la GPU")
    parser.add_argument("--salida", type=Path, default=DESTINO, help="dónde escribir el WebP, para probar calidades")
    args = parser.parse_args(argv)
    try:
        navegador = buscar_navegador(args.navegador)
        datos = capturar(navegador, args.calidad, args.con_ventana)
    except (OSError, RuntimeError, TimeoutError, ConnectionError, StopIteration) as error:
        print(f"No se pudo capturar el mapa: {error}", file=sys.stderr)
        return 1
    if not datos.startswith(b"RIFF") or datos[8:12] != b"WEBP":
        print("El navegador no devolvió un WebP", file=sys.stderr)
        return 1
    destino = args.salida.resolve()
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(datos)
    nombre = destino.relative_to(RAIZ).as_posix() if destino.is_relative_to(RAIZ) else destino.name
    print(f"{nombre}: {ANCHO} × {ALTO} px, {len(datos) / 1000:.1f} KB, calidad {args.calidad}, con {navegador.name}")
    if len(datos) > MAX_BYTES:
        print(f"Pasa de {MAX_BYTES} bytes: baja --calidad", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

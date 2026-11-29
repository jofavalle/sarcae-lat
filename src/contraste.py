"""Contraste de los colores del sitio: la razón de WCAG 2.x entre los pares de tokens que usa.

Lee los colores de `web/estilo/tokens.css`, del bloque `[data-direccion="noche"]` congelado en
la #20, y calcula la razón de contraste de WCAG 2.x de cada par de PARES: el texto o el mando
delante, y su fondo detrás. Un fondo es una pila de capas, de abajo arriba, y las capas con
transparencia se mezclan sobre las de debajo como lo hace el navegador. Cada color mezclado se
redondea a 8 bits antes de medirlo, como el que se ve en pantalla, para que otra herramienta de
contraste dé la misma razón con los dos hex que se imprimen.

El umbral es 4,5:1 para el texto y 3:1 para el texto grande y los componentes (WCAG 2.2, 1.4.3
y 1.4.11). La razón se compara sin redondear: 4,48 no llega a 4,5.

Imprime una fila por par y sale con código 1 si alguno no llega. Uso, desde la raíz del
repositorio:

    python -m src.contraste

Solo usa la biblioteca estándar.
"""

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOKENS = ROOT / "web" / "estilo" / "tokens.css"
BLOQUE = '[data-direccion="noche"]'

UMBRAL = {"texto": 4.5, "texto grande": 3.0, "componente": 3.0}

# Los fondos del sitio, como pilas de capas de abajo arriba. El escenario de la primera pantalla
# lleva --halo sobre --fondo-escena (base.css, .escenario); la capa "halo" es la cota de su
# punto más claro (ver cota_halo). El panel y la barra de mandos son cristal (--superficie)
# sobre el escenario, y lo que flota sobre la escena, el cristal más opaco.
ESCENA = ("fondo-escena", "halo")
PANEL = ESCENA + ("superficie",)
FLOTANTE = ESCENA + ("superficie-fuerte",)
CONTROL = ESCENA + ("superficie-2",)

# Los pares que usa el sitio: (delante, fondo, tipo, dónde). Los mandos desactivados no están:
# WCAG no pide contraste a los componentes inactivos.
PARES = [
    # Texto, 4,5:1.
    ("texto", ("fondo",), "texto", "el texto de las secciones bajo el escenario"),
    ("texto-2", ("fondo",), "texto", "entradillas, notas, cabeceras de tabla y ejes de los gráficos"),
    ("accion", ("fondo",), "texto", "los enlaces y los rótulos de acción de las secciones"),
    ("texto", ESCENA, "texto", "el título, la hora y las lecturas de la primera pantalla"),
    ("texto-2", ESCENA, "texto", "la entrada, los rótulos y la escala de horas del escenario"),
    ("accion", ESCENA, "texto", "el rótulo «La escena» del lienzo vacío"),
    ("texto", PANEL, "texto", "la pregunta del panel del recorrido y los valores de la barra"),
    ("texto-2", PANEL, "texto", "el texto y el pie del panel, y los rótulos de la barra de mandos"),
    ("accion", PANEL, "texto", "el rótulo «Recorrido» y el enlace «Ver límites» del panel"),
    ("texto", FLOTANTE, "texto", "los rótulos sobre la escena: el de la maqueta genérica y el del ejemplo"),
    ("texto-2", FLOTANTE, "texto", "lo que dice el mapa mientras carga y los rumbos de la brújula"),
    ("texto", ("superficie-solida",), "texto", "los avisos, el enlace para saltar, las opciones de los selectores y los rótulos de la maqueta"),
    ("texto", CONTROL, "texto", "el texto de los selectores y el aviso del mapa sin WebGL2"),
    ("texto-2", CONTROL, "texto", "los segmentos no elegidos: registro, capa y vista"),
    ("fondo", ("texto",), "texto", "el segmento elegido"),
    ("accion-texto", ("accion",), "texto", "los botones de acción y el número de la parada activa"),
    ("texto", PANEL + ("accion-suave",), "texto", "la parada activa del recorrido"),
    ("texto-2", PANEL + ("superficie-2",), "texto", "las paradas no activas del recorrido"),
    ("texto", PANEL + ("superficie-2", "borde"), "texto", "el número de las paradas no activas"),
    ("accion", ("fondo", "accion-suave"), "texto", "el número de cada parada en el recorrido en texto"),
    ("texto-2", ESCENA + ("franja-clase",), "texto", "los rótulos de los turnos en la línea de la hora"),
    # Componentes y gráficos, 3:1.
    ("foco", ("fondo",), "componente", "el anillo de foco en las secciones"),
    ("foco", ESCENA, "componente", "el anillo de foco en la primera pantalla"),
    ("foco", PANEL, "componente", "el anillo de foco en el panel y en la barra de mandos"),
    ("foco", ("superficie-solida",), "componente", "el anillo de foco del enlace para saltar"),
    ("sol", ESCENA, "componente", "el tirador de la línea de la hora"),
    ("texto-2", ("fondo", "superficie-2"), "componente", "el borde de los campos de «Preguntar»: la pregunta y la fecha de nacimiento"),
    ("calor", ("fondo",), "componente", "las barras del gráfico de calor"),
    ("agua", ("fondo",), "componente", "las barras del gráfico de lluvia"),
    ("accion", ("fondo",), "componente", "la barra de la hora elegida en el escenario de lluvia"),
    ("texto", ("patio",), "componente", "las rutas hipotéticas sobre el patio de la maqueta genérica"),
    ("agua", ("suelo",), "componente", "las líneas del agua sobre el suelo de la maqueta genérica"),
]

COLOR = re.compile(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?\b|rgba?\([^)]*\)")


def leer_tokens(css: str) -> dict:
    """Las variables del bloque [data-direccion="noche"]: {nombre sin --: valor en texto}."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    inicio = css.find(BLOQUE)
    if inicio < 0:
        raise ValueError(f"tokens.css no tiene el bloque {BLOQUE}")
    abre = css.index("{", inicio)
    cierra = css.index("}", abre)
    cuerpo = css[abre + 1:cierra]
    return {n: " ".join(v.split()) for n, v in re.findall(r"--([a-z0-9-]+)\s*:\s*([^;]+);", cuerpo)}


def color(texto: str) -> tuple:
    """Un color de CSS, #rgb, #rrggbb o rgb(r g b / a), como (r, g, b, a): canales de 0 a 255
    y alfa de 0 a 1."""
    t = texto.strip()
    if t.startswith("#"):
        h = t[1:]
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        if not re.fullmatch(r"[0-9a-fA-F]{6}", h):
            raise ValueError(f"«{texto}» no es un color #rrggbb")
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 1.0)
    m = re.fullmatch(r"rgba?\(\s*([\d.]+)[\s,]+([\d.]+)[\s,]+([\d.]+)\s*(?:[/,]\s*([\d.]+%?))?\s*\)", t)
    if not m:
        raise ValueError(f"«{texto}» no es un color que este script sepa leer")
    r, g, b = (float(x) for x in m.group(1, 2, 3))
    alfa = m.group(4)
    a = 1.0 if alfa is None else float(alfa[:-1]) / 100 if alfa.endswith("%") else float(alfa)
    return (r, g, b, a)


def sobre(delante: tuple, detras: tuple) -> tuple:
    """`delante` mezclado sobre un fondo opaco `detras`, en sRGB, como lo pinta el navegador."""
    a = delante[3]
    return tuple(delante[i] * a + detras[i] * (1 - a) for i in range(3)) + (1.0,)


def cota_halo(detras: tuple, valor: str) -> tuple:
    """El punto más claro que puede tener el halo, pintado sobre `detras`.

    El halo son degradados radiales que van de un color a su versión transparente. En cualquier
    punto, cada canal queda entre el de debajo y el de sus paradas: la cota toma, canal a canal,
    el más claro entre el fondo y las paradas opacas, y encima las paradas translúcidas a su
    opacidad máxima. Ningún punto del halo es más claro, así que un texto claro que cumple sobre
    la cota cumple en todo el escenario.
    """
    paradas = [color(c) for c in COLOR.findall(valor)]
    opacas = [c for c in paradas if c[3] >= 1]
    base = tuple(max(c[i] for c in [detras] + opacas) for i in range(3)) + (1.0,)
    for c in paradas:
        if 0 < c[3] < 1:
            base = sobre(c, base)
    return base


def redondo(c: tuple) -> tuple:
    """El color en 8 bits, como el que se ve en pantalla."""
    return tuple(int(round(c[i])) for i in range(3)) + (c[3],)


def fondo(pila: tuple, tokens: dict) -> tuple:
    """El color opaco de una pila de capas, de abajo arriba. La de abajo tiene que ser opaca."""
    actual = None
    for capa in pila:
        if capa == "halo":
            actual = cota_halo(actual, tokens["halo"])
            continue
        c = color(tokens[capa])
        if actual is None:
            if c[3] < 1:
                raise ValueError(f"la capa de abajo, --{capa}, no es opaca")
            actual = c
        else:
            actual = sobre(c, actual)
    return redondo(actual)


def luminancia(c: tuple) -> float:
    """La luminancia relativa de WCAG 2.x de un color sRGB opaco."""
    def lineal(v):
        v = v / 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (lineal(c[i]) for i in range(3))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def razon(a, b) -> float:
    """La razón de contraste de WCAG 2.x entre dos colores opacos, en texto o en tupla."""
    a = color(a) if isinstance(a, str) else a
    b = color(b) if isinstance(b, str) else b
    la, lb = sorted((luminancia(a), luminancia(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def hexa(c: tuple) -> str:
    return "#" + "".join(f"{int(round(c[i])):02x}" for i in range(3))


def coma(x: float, decimales: int = 2) -> str:
    return f"{x:.{decimales}f}".replace(".", ",")


def evaluar(pares: list, tokens: dict) -> list:
    """Una fila por par: (delante, hex, detrás, hex, razón, tipo, cumple, dónde)."""
    filas = []
    for delante, pila, tipo, donde in pares:
        detras = fondo(pila, tokens)
        frente = color(tokens[delante])
        if frente[3] < 1:
            frente = sobre(frente, detras)
        frente = redondo(frente)
        r = razon(frente, detras)
        filas.append((f"--{delante}", hexa(frente), " + ".join(f"--{c}" if c != "halo" else "halo" for c in pila),
                      hexa(detras), r, tipo, r >= UMBRAL[tipo], donde))
    return filas


def tabla(filas: list) -> list:
    """Las líneas de la tabla: una por par, con los dos hex para comprobarla con otra herramienta."""
    ancho_d = max(len(f[0]) for f in filas)
    ancho_f = max(len(f[2]) for f in filas)
    lineas = []
    for d, hd, f, hf, r, tipo, ok, donde in filas:
        umbral = coma(UMBRAL[tipo], 1)
        lineas.append(f"{d:<{ancho_d}} {hd} sobre {f:<{ancho_f}} {hf}  {coma(r):>6}:1  "
                      f"{'cumple' if ok else 'no cumple':<9}  {tipo}, {umbral}:1 · {donde}")
    return lineas


def main(argv=None, pares=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--tokens", type=Path, default=TOKENS, help="el tokens.css que se lee")
    args = parser.parse_args(argv)
    try:
        tokens = leer_tokens(args.tokens.read_text(encoding="utf-8"))
        filas = evaluar(PARES if pares is None else pares, tokens)
    except (OSError, ValueError, KeyError) as error:
        parser.error(f"no se pueden medir los pares: {error}")
    for linea in tabla(filas):
        print(linea)
    fallan = [f for f in filas if not f[6]]
    if fallan:
        print(f"\nno cumplen {len(fallan)} de {len(filas)} pares")
        return 1
    print(f"\ncontraste en orden: los {len(filas)} pares cumplen")
    return 0


if __name__ == "__main__":
    # En Windows la consola no siempre escribe en UTF-8, y "sobre" y "·" saldrían mal.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())

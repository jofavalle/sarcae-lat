# Accesibilidad WCAG 2.2 AA y presupuesto de carga del sitio completo

Auditoría de la orden #77, del 28 de noviembre de 2026, sobre `main` en `a1a7834`, que ya trae
#65, #66, #68, #74 y #75. De la #73, en curso, entra lo que había en `main`: el módulo vacío del
asistente y el formulario de «Preguntar», desactivado.

## Cómo se probó

- **El sitio**, servido en local con `python -m http.server --directory web` y abierto en
  Google Chrome 158 sobre Windows 10, con las tres escuelas y el ejemplo.
- **El teclado**, con el tabulador, las flechas, Intro y Mayúsculas+Tab de verdad, sin ratón.
- **El reflujo y el zum**: la página, dentro de un `iframe` de 320 y de 640 px CSS de ancho
  útil, con todos los `<details>` abiertos y con el mapa 2D y 3D cargados. Se compara
  `scrollWidth` con el ancho y se buscan los elementos que se salen de su caja. 640 px CSS es lo
  que queda de una ventana de 1280 px con el zum al 200 %.
- **Los objetivos**: un script mide cada enlace, botón, campo, `summary` y `label` de un control
  visibles. A los menores de 24 × 24 px les aplica la excepción de espaciado de 2.5.8: un círculo
  de 24 px centrado en cada uno no toca ningún otro objetivo.
- **La ruta sin WebGL2**: dentro del `iframe`, `getContext("webgl2")` devuelve `null` antes de
  abrir el mapa.
- **El lector de pantalla**: Narrador de Windows 10, con voz en español. Una persona recorrió la
  primera pantalla, las paradas del recorrido y la alternativa en texto del mapa.
- **El contraste**: `python -m src.contraste`, que lee los colores de `web/estilo/tokens.css` y
  mezcla las capas translúcidas como el navegador.
- **Los presupuestos**: `python -m src.presupuesto` y `python -m src.contrato --todas`, con el zlib
  de Python 3.15.2, y la celda de MapLibre con GNU gzip 1.14.

## Resultado

| Criterio | Resultado | Motivo |
|---|---|---|
| Teclado: todo se maneja sin ratón (2.1.1) | cumple | La escuela, el registro, las paradas, Anterior y Siguiente, la hora, el día, la capa, la vista, el lienzo del mapa con sus mandos, el episodio de lluvia y los `<details>` responden al teclado. |
| Teclado: orden del foco (2.4.3) | cumple | Sigue el orden del documento, que es el de lectura: la columna de lectura, la escena, el panel del recorrido, los mandos y las secciones. No hay ningún `tabindex` positivo. |
| Teclado: foco visible (2.4.7) | cumple | Anillo de 2 px con `--foco` en todos los mandos; en los segmentos, sobre la píldora; en el lienzo del mapa, por dentro de su borde. |
| Teclado: sin trampas (2.1.2) | cumple | Del lienzo del mapa, que usa las flechas para moverse, se sale con el tabulador, y lo mismo de la línea de la hora y de los selectores. |
| Teclado: enlace para saltar al contenido (2.4.1) | cumple | Es lo primero que recibe el foco y se ve al recibirlo. Lleva a `<main>`, y el siguiente tabulador cae en el selector de escuela. |
| Elegir otra escuela no cambia de página sin avisar (3.2.2) | corregido en este PR | Con el foco en el selector, una flecha cambiaba de escuela y recargaba la página, y el foco se perdía. Ahora el selector solo elige, y el botón «Ver esta escuela» abre la escuela elegida (técnica G80). |
| Lector de pantalla en la primera pantalla, el recorrido y la alternativa del mapa | cumple | Lo escuchó aalexanderrz con Narrador, con voz en español, y todo se oyó bien. En la primera pantalla: el enlace para saltar, el selector de escuela y el botón «Ver esta escuela», el título y las tres lecturas del clima con su cifra y su periodo. En el recorrido: el anuncio «Parada N de 7: …» al cambiar de parada y la hora con las flechas. En el mapa 2D: «El mapa, en texto», con Dónde, Relieve, Edificios, Calor, Cobertura del suelo y Agua. Antes se había revisado el árbol de accesibilidad de Chrome: el título es un `h1`, cada sección tiene su región con nombre, la maqueta es una imagen con título y descripción, y el lienzo del mapa tiene nombre. |
| Contraste del texto (1.4.3) y de los componentes (1.4.11) | cumple | Los 31 pares de `src/contraste.py` cumplen. El más justo es `--texto-2` sobre un segmento sin elegir, con 4,80:1, medido sobre el punto más claro del halo. Los mandos desactivados no cuentan (WCAG no pide contraste a los inactivos). |
| Movimiento reducido | cumple | Revisado en el código, porque Chrome no deja emular la preferencia desde la sesión: los tokens dejan las transiciones en 0 ms, `base.css` anula toda animación, el agua de la maqueta se queda quieta, la reproducción del episodio se desactiva con un aviso, el mapa salta sin animar y MapLibre anula sus propias animaciones. Se comprueba en Windows desactivando los efectos de animación. |
| Nada se dice solo con color (1.4.1) | cumple | La leyenda del mapa nombra cada clase de calor con su rango y marca la escuela con un trazo discontinuo; las rutas se distinguen por el trazo y por su letra; la hora del episodio lleva contorno, negrita y «▸»; la parada activa, negrita y borde; los enlaces van subrayados; y cada gráfico tiene su tabla. |
| Reflujo a 320 px, sin desplazamiento horizontal (1.4.10) | corregido en este PR | La sección «Preguntar» y la tabla de fuentes ensanchaban la página a 343 y hasta 381 px: sus rejillas crecían con el ancho natural del campo de texto y con las rutas de archivo, que no tienen dónde partirse. Ahora miden 320 en las tres escuelas y en el ejemplo, también con el mapa 2D y 3D abierto. |
| Zum al 200 % (1.4.4) | cumple | A 640 px CSS no hay desplazamiento horizontal ni se corta texto, con el mapa cerrado y abierto. |
| Objetivos de 24 × 24 px (2.5.8) | cumple | 22 objetivos menores en escritorio y 13 a 320 px: todos cumplen por espaciado, o son enlaces dentro de una frase. Los botones del mapa miden 29 × 29, y el de sus fuentes, 24 × 24. |
| El foco no queda tapado (2.4.11) | cumple | No hay nada fijo ni pegajoso. Lo que flota sobre la escena (rótulos y brújula) está sobre la maqueta, que no recibe el foco; el rótulo del ejemplo tapa solo una esquina del anillo del lienzo del mapa. |
| Ruta sin WebGL2 | cumple | Sale el aviso de que falta WebGL2 o la aceleración por hardware, la alternativa en texto del mapa se abre sola y MapLibre no se descarga. |
| Presupuesto de la primera pantalla: 150 KB | corregido en este PR | `web/primera-pantalla.txt` medía `validacion.json` y `recorrido.json` del ejemplo en lugar de los de la ancla, y le faltaban `maqueta-stl.json` y `material.json`, que `app.js` carga al abrir. Con lo que carga de verdad: 142,1 KB de 150. |
| Partida «JavaScript propio» de la ADR-001: 25 KB | pendiente | Da 27,6 KB con `js/maqueta.js`, que pesa 9,7, y 17,9 KB sin él. La ADR mide la primera pantalla «sin el mapa ni la maqueta», pero la maqueta genérica de la #65 se carga en la primera pantalla. Decidir si cuenta, y cambiar la partida si hace falta, es cambiar la ADR, y esta orden solo toca su celda del worker. Las otras partidas cumplen: HTML y CSS, 20,1 de 25; tipografía, 76,5 de 80; datos, 17,9 de 20. |
| Presupuesto del mapa de cada escuela: 2000 KB | cumple | 256,4 KB la 88118, 187,2 Bogotá, 205,2 Maracaibo y 28,5 el ejemplo (`python -m src.contrato --todas`). |
| Celda del worker en la ADR-001 | corregido en este PR | 158,9 KB: GNU gzip 1.14 da 158 857 bytes (#33). |
| Total de la tabla de MapLibre en la ADR-001 | pendiente | Sigue en 470,6 KB, pero con la celda nueva la suma da 470,7 (470 666 bytes con GNU gzip 1.14). La orden no deja tocar la ADR fuera de la celda del worker. |
| Borde del campo de «Preguntar» (1.4.11) | pendiente, de la #73 | Hoy cumple, porque el campo está desactivado. Su borde, `--borde`, da 1,39:1 sobre su fondo, y cuando la #73 lo active no llegará a 3:1. `--texto-2` da 8,04:1 sobre el mismo fondo. |

## Lo que se corrigió

- `web/index.html` y `web/app.js`: el botón «Ver esta escuela», y el selector ya no abre la
  escuela al cambiar.
- `web/estilo/base.css`: `.seccion`, `.campo` y `.pregunta` tienen una columna `minmax(0, 1fr)`,
  que no crece más que la pantalla, y la fila del selector con su botón se parte si no cabe.
- `web/estilo/ficha.css`: en la tabla de fuentes, la primera columna parte las rutas y los
  sha256 donde haga falta.
- `web/primera-pantalla.txt`: los datos que carga de verdad la primera pantalla de la ancla.
- `docs/decisiones/ADR-001-front.md`: la celda del worker.

## Para repetirlo

```
python -m pytest -q tests/test_contraste.py
python -m src.contraste
python -m src.presupuesto web --lista web/primera-pantalla.txt --limite-kb 150
python -m src.contrato --todas
gzip -9 -c web/vendor/maplibre-gl-6.20.0/maplibre-gl-worker.mjs | wc -c
```

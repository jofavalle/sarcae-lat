// La maqueta genérica (órdenes #65 y #133): una escuela tipo en SVG isométrico, con el sol y las
// sombras del día y la hora elegidos en la latitud de la escuela seleccionada, y la tabla de
// la sombra del patio, y dos rutas de evacuación hipotéticas que se comparan sin recomendar
// ninguna. Es la escena del prototipo de web/direcciones/maqueta.js (PR #35),
// portada a este módulo. Nunca representa una escuela concreta (docs/PLAN.md, sección 7): los
// volúmenes son los de comun/maqueta-generica.json, con la forma de conjunto de una escuela de
// San Pablo Tacachico generalizada (#133), y de la escuela elegida solo se toma el sol.
//
// Punto de montaje: #maqueta, dentro de .lienzo, y #maqueta-notas, en la columna lateral de
// Explorar, para la leyenda y las tablas (orden #127). Activa los mandos del día y de la capa,
// que app.js ya enlaza al estado; la vista se queda como está, porque es del mapa (#66). Llena
// también la altura del sol y el patio a la sombra de la barra, y la frase del sol bajo los
// mandos (#sol-frase). Su CSS es estilo/maqueta.css.
//
// Las sombras se calculan aquí y no en Python: son geometría interactiva, no una cifra del
// clima (ADR-001). La posición del sol sale de ./sol.js.

import { posicionSol } from "./sol.js";

const RAD = Math.PI / 180;
const SVG = "http://www.w3.org/2000/svg";
const GROSOR_TECHO = 0.25;
// Con el sol a menos de 2° no se dibujan sombras: serían más largas que el terreno, y en las
// rutas no se cuentan metros al sol.
const SOL_MINIMO = 2;
const HORAS_TABLA = [7, 10, 12, 15];
const ROTULO = "Maqueta genérica: no es la escuela";
// La pregunta de la #23, literal.
const PREGUNTA_ALEROS = "¿Qué ventanas reciben sol directo por la tarde y qué sombra les dan los aleros o parteluces?";
// La pregunta de las rutas, y la frase fija de la orden #65, literal.
export const PREGUNTA_RUTAS = "¿Qué cambia en cada ruta a esta hora, o después de una lluvia fuerte, y qué preguntarían al revisar el plan de evacuación del centro?";
export const FRASE_RUTAS = "Las rutas son hipotéticas, sobre una escuela genérica. En una emergencia se sigue el plan del centro y lo que indique protección civil.";
// Paso con que se recorre una ruta para contar sus metros al sol.
const PASO_RUTA = 0.1;
// El punto del ejemplo (docs/contrato-datos.md), si la escuela elegida no trae el suyo.
const PUNTO_EJEMPLO = { lat: 13.7, lon: -89.2, huso: -6 };

const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
  "septiembre", "octubre", "noviembre", "diciembre"];
const DIAS_MES = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
const RUMBOS = ["el norte", "el noreste", "el este", "el sureste", "el sur", "el suroeste", "el oeste", "el noroeste"];

// Textos

export function fechaTexto(dia) {
  let d = dia;
  for (let m = 0; m < 12; m++) {
    if (d <= DIAS_MES[m]) return `${d} de ${MESES[m]}`;
    d -= DIAS_MES[m];
  }
  return "31 de diciembre";
}

function horaTexto(h) {
  const hh = Math.floor(h);
  const mm = Math.round((h - hh) * 60);
  return `${hh}:${String(mm).padStart(2, "0")}`;
}

const coma = (n) => String(n).replace(".", ",");
const rumbo = (acimut) => RUMBOS[Math.round(acimut / 45) % 8];

// Geometría, en metros: x hacia el este, y hacia el norte.

function rect(x0, y0, x1, y1, z) {
  return [[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]];
}

// Envolvente convexa (cadena monótona de Andrew).
function envolvente(pts) {
  const s = [...pts].sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  const cruz = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
  const inf = [];
  for (const q of s) {
    while (inf.length >= 2 && cruz(inf[inf.length - 2], inf[inf.length - 1], q) <= 0) inf.pop();
    inf.push(q);
  }
  const sup = [];
  for (const q of s.reverse()) {
    while (sup.length >= 2 && cruz(sup[sup.length - 2], sup[sup.length - 1], q) <= 0) sup.pop();
    sup.push(q);
  }
  return inf.slice(0, -1).concat(sup.slice(0, -1));
}

function dentroConvexo(poli, x, y) {
  let signo = 0;
  for (let i = 0; i < poli.length; i++) {
    const [ax, ay] = poli[i];
    const [bx, by] = poli[(i + 1) % poli.length];
    const c = (bx - ax) * (y - ay) - (by - ay) * (x - ax);
    if (c !== 0) {
      if (signo === 0) signo = Math.sign(c);
      else if (Math.sign(c) !== signo) return false;
    }
  }
  return true;
}

/**
 * Las sombras en el suelo, en metros: polígonos convexos para los volúmenes con su alero y
 * para las cubiertas, y círculos para las copas de los árboles. Con el sol en el cenit, cada
 * sombra es la planta del volumen con su alero. El acimut se mide desde el norte en el
 * sentido de las agujas del reloj, así que la sombra va hacia el lado contrario del sol.
 */
export function sombras(esquema, sol) {
  if (sol.altura <= SOL_MINIMO) return { poligonos: [], circulos: [] };
  const k = 1 / Math.tan(sol.altura * RAD);
  const dx = -Math.sin(sol.acimut * RAD) * k;
  const dy = -Math.cos(sol.acimut * RAD) * k;
  const poligonos = [];
  for (const v of esquema.volumenes) {
    const h = v.altura + GROSOR_TECHO;
    const a = v.alero;
    const base = rect(v.x0, v.y0, v.x1, v.y1, 0).map(([x, y]) => [x, y]);
    const techo = rect(v.x0 - a, v.y0 - a, v.x1 + a, v.y1 + a, 0).map(([x, y]) => [x + dx * h, y + dy * h]);
    poligonos.push(envolvente(base.concat(techo)));
  }
  for (const c of esquema.cubiertas) {
    const h = c.altura + GROSOR_TECHO;
    poligonos.push(rect(c.x0, c.y0, c.x1, c.y1, 0).map(([x, y]) => [x + dx * h, y + dy * h]));
  }
  const circulos = esquema.arboles.map((t) => ({
    x: t.x + dx * (t.altura - t.radio * 0.6),
    y: t.y + dy * (t.altura - t.radio * 0.6),
    r: t.radio,
  }));
  return { poligonos, circulos };
}

export function enSombra(s, x, y) {
  return s.poligonos.some((q) => dentroConvexo(q, x, y))
    || s.circulos.some((c) => (x - c.x) ** 2 + (y - c.y) ** 2 <= c.r ** 2);
}

/** La parte del patio a la sombra, de 0 a 1: una muestra cada medio metro. */
export function sombraEnPatio(esquema, s) {
  const patio = esquema.superficies.find((x) => x.id === "patio");
  let total = 0;
  let sombra = 0;
  for (let x = patio.x0 + 0.25; x < patio.x1; x += 0.5) {
    for (let y = patio.y0 + 0.25; y < patio.y1; y += 0.5) {
      total++;
      if (enSombra(s, x, y)) sombra++;
    }
  }
  return sombra / total;
}

// Las rutas

const segmentos = (ruta) => ruta.puntos.slice(1).map((b, i) => [ruta.puntos[i], b]);
const largoSegmento = ([a, b]) => Math.hypot(b[0] - a[0], b[1] - a[1]);

/** El largo de una ruta, en metros: la suma de sus segmentos. */
export function largoRuta(ruta) {
  return segmentos(ruta).reduce((t, seg) => t + largoSegmento(seg), 0);
}

/** Los metros de una ruta dentro de un rectángulo {x0, y0, x1, y1}, recortando cada segmento. */
export function metrosEnRect(ruta, r) {
  let total = 0;
  for (const [a, b] of segmentos(ruta)) {
    // Liang-Barsky: el tramo del segmento, de t0 a t1, que cae dentro del rectángulo.
    const dx = b[0] - a[0];
    const dy = b[1] - a[1];
    let t0 = 0;
    let t1 = 1;
    for (const [pp, q] of [[-dx, a[0] - r.x0], [dx, r.x1 - a[0]], [-dy, a[1] - r.y0], [dy, r.y1 - a[1]]]) {
      if (pp === 0) {
        if (q < 0) { t1 = -1; break; }
      } else {
        const t = q / pp;
        if (pp < 0) t0 = Math.max(t0, t);
        else t1 = Math.min(t1, t);
      }
    }
    if (t1 > t0) total += (t1 - t0) * Math.hypot(dx, dy);
  }
  return total;
}

/** Los metros de una ruta al sol: se recorre cada décimo de metro y se mira si cae a la sombra. */
export function metrosAlSol(ruta, s, sol) {
  if (sol.altura <= SOL_MINIMO) return 0;
  let total = 0;
  for (const [a, b] of segmentos(ruta)) {
    const largo = largoSegmento([a, b]);
    const n = Math.max(1, Math.round(largo / PASO_RUTA));
    for (let i = 0; i < n; i++) {
      const t = (i + 0.5) / n;
      if (!enSombra(s, a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)) total += largo / n;
    }
  }
  return total;
}

/** El sol en el lugar de la escuela, y el porcentaje del patio a la sombra, o null sin sol. */
function momento(esquema, punto, dia, hora) {
  const sol = posicionSol({ lat: punto.lat, lon: punto.lon, huso: punto.huso, dia, hora });
  const s = sombras(esquema, sol);
  const patio = sol.altura > SOL_MINIMO ? Math.round(sombraEnPatio(esquema, s) * 100) : null;
  return { sol, s, patio };
}

// El dibujo

// Proyección isométrica vista desde el suroeste: el noreste queda al fondo. p, puntos y el se
// exportan para ./escenarios.js, que dibuja las situaciones en la misma proyección.
const C30 = Math.cos(30 * RAD);
export function p(x, y, z = 0) {
  return [(x - y) * C30, -((x + y) * 0.5 + z)];
}
export function puntos(lista) {
  return lista.map(([x, y, z]) => p(x, y, z).map((v) => v.toFixed(2)).join(",")).join(" ");
}

export function el(nombre, attrs = {}, padre) {
  const n = document.createElementNS(SVG, nombre);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  if (padre) padre.appendChild(n);
  return n;
}

function html(nombre, attrs = {}, ...hijos) {
  const n = document.createElement(nombre);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "texto") n.textContent = v;
    else n.setAttribute(k, v);
  }
  n.append(...hijos);
  return n;
}

// Luz difusa de una cara según el sol: 0 de espaldas, 1 de frente.
function luz(normal, sol) {
  if (sol.altura <= 0) return 0.15;
  const ce = Math.cos(sol.altura * RAD);
  const s = [Math.sin(sol.acimut * RAD) * ce, Math.cos(sol.acimut * RAD) * ce, Math.sin(sol.altura * RAD)];
  const d = normal[0] * s[0] + normal[1] * s[1] + normal[2] * s[2];
  return 0.25 + 0.75 * Math.max(0, d);
}
function tono(claro, oscuro, f) {
  return `color-mix(in oklab, var(${claro}) ${Math.round(f * 100)}%, var(${oscuro}))`;
}

// Alto del zócalo y de la banda en sombra bajo el alero, en metros (orden #127).
const ZOCALO = 0.4;
const BAJO_ALERO = 0.6;

function caja(g, x0, y0, x1, y1, z0, z1, sol, rellenoSup, detalle = false) {
  // Caras visibles desde el suroeste: sur, oeste y la de arriba. Con detalle, los pabellones
  // llevan zócalo y la banda que deja en sombra el alero, sin puertas ni ventanas: la maqueta
  // enseña volúmenes (docs/PLAN.md, sección 7).
  const caras = [
    [(a, b) => [[x0, y0, a], [x1, y0, a], [x1, y0, b], [x0, y0, b]], [0, -1, 0]],
    [(a, b) => [[x0, y0, a], [x0, y1, a], [x0, y1, b], [x0, y0, b]], [-1, 0, 0]],
  ];
  for (const [cara, normal] of caras) {
    el("polygon", { points: puntos(cara(z0, z1)), style: `fill:${tono("--muro-claro", "--muro-oscuro", luz(normal, sol))}` }, g);
    if (detalle) {
      el("polygon", { points: puntos(cara(z0, z0 + ZOCALO)), class: "zocalo" }, g);
      el("polygon", { points: puntos(cara(z1 - BAJO_ALERO, z1)), class: "bajo-alero" }, g);
    }
  }
  if (rellenoSup) el("polygon", { points: puntos(rect(x0, y0, x1, y1, z1)), style: `fill:${rellenoSup}` }, g);
}

function losa(g, x0, y0, x1, y1, z, material, sol) {
  const z1 = z + GROSOR_TECHO;
  const claro = material === "losa" ? "--techo" : "--techo-lamina";
  const lado = tono(claro, "--techo-lado", 0.35 + 0.4 * luz([0, -1, 0], sol));
  el("polygon", { points: puntos([[x0, y0, z], [x1, y0, z], [x1, y0, z1], [x0, y0, z1]]), style: `fill:${lado}` }, g);
  el("polygon", { points: puntos([[x0, y0, z], [x0, y1, z], [x0, y1, z1], [x0, y0, z1]]), style: `fill:${lado}` }, g);
  el("polygon", {
    points: puntos(rect(x0, y0, x1, y1, z1)),
    style: `fill:${tono(claro, "--techo-lado", 0.45 + 0.55 * luz([0, 0, 1], sol))}`,
  }, g);
  if (material === "losa") {
    // El pretil: un borde que se levanta sobre la losa.
    el("polygon", { points: puntos(rect(x0 + 0.25, y0 + 0.25, x1 - 0.25, y1 - 0.25, z1)), class: "pretil" }, g);
    return;
  }
  // Las ondas de la lámina, cada medio metro, en el sentido de la pendiente.
  let d = "";
  for (let x = x0 + 0.25; x < x1; x += 0.5) {
    const [ax, ay] = p(x, y0, z1);
    const [bx, by] = p(x, y1, z1);
    d += `M${ax.toFixed(2)} ${ay.toFixed(2)}L${bx.toFixed(2)} ${by.toFixed(2)}`;
  }
  el("path", { d, class: "ondas" }, g);
}

// Un árbol: el tronco y una copa de tres esferas, con el brillo del lado del sol.
function arbol(g, t, sol) {
  const r = t.radio;
  const zc = t.altura - r * 0.6;
  const [tx, ty] = p(t.x, t.y, 0);
  const [cx, cy] = p(t.x, t.y, zc);
  el("line", { x1: tx.toFixed(2), y1: ty.toFixed(2), x2: cx.toFixed(2), y2: cy.toFixed(2), class: "tronco" }, g);
  for (const [dx, dy, dz, k] of [[-0.45, 0.2, -0.15, 0.72], [0.4, -0.1, -0.25, 0.7], [0, 0, 0.3, 0.82]]) {
    const [x, y] = p(t.x + dx * r, t.y + dy * r, zc + dz * r);
    el("circle", { cx: x.toFixed(2), cy: y.toFixed(2), r: (r * k).toFixed(2), class: "copa" }, g);
  }
  if (sol.altura > 0) {
    const [x, y] = p(t.x + Math.sin(sol.acimut * RAD) * r * 0.35, t.y + Math.cos(sol.acimut * RAD) * r * 0.35, zc + r * 0.4);
    el("circle", { cx: x.toFixed(2), cy: y.toFixed(2), r: (r * 0.45).toFixed(2), class: "copa-luz",
      style: `opacity:${(0.25 + 0.5 * Math.sin(sol.altura * RAD)).toFixed(2)}` }, g);
  }
}

// Un polígono de n lados que aproxima un círculo en el suelo.
const circuloSuelo = (cx, cy, r, n = 24) => Array.from({ length: n }, (_, i) =>
  [cx + r * Math.cos((2 * Math.PI * i) / n), cy + r * Math.sin((2 * Math.PI * i) / n), 0]);

/**
 * Dibuja la escena en el <svg> dado, sin tocar su <title> ni su <desc>. `escenario` es la
 * situación elegida (./escenarios.js), con tres ganchos opcionales: suelo(g), sobre el suelo y
 * debajo de las sombras; techo(g, volumen), sobre cada techo, en su orden de profundidad; y
 * encima(g), sobre la escena y debajo de los rótulos.
 */
function dibujar(svg, esquema, { sol, s, capa, escenario }) {
  for (const n of [...svg.children]) if (n.localName !== "title" && n.localName !== "desc") n.remove();
  const T = esquema.terreno;
  const esp = T.espesor;

  const defs = el("defs", {}, svg);
  const flecha = el("marker", { id: "mq-flecha-agua", viewBox: "0 0 10 10", refX: 6, refY: 5, markerWidth: 5, markerHeight: 5, orient: "auto-start-reverse" }, defs);
  el("path", { d: "M0,0 L10,5 L0,10 z", class: "flecha" }, flecha);
  const recorte = el("clipPath", { id: "mq-recorte-terreno" }, defs);
  el("polygon", { points: puntos(rect(T.x0, T.y0, T.x1, T.y1, 0)) }, recorte);
  // La textura del pasto, las sombras suaves y la luz de la hora.
  const pasto = el("pattern", { id: "mq-pasto", patternUnits: "userSpaceOnUse", width: 2.4, height: 1.6 }, defs);
  el("path", { d: "M.2 .7l.25-.45M1.1 1.4l.2-.4M1.8.6l.25-.45M.7 1.5l.15-.35M1.5 1.1l.18-.3", class: "pasto-trazo" }, pasto);
  const suave = el("filter", { id: "mq-suave", x: "-5%", y: "-5%", width: "110%", height: "110%" }, defs);
  el("feGaussianBlur", { stdDeviation: 0.3 }, suave);
  const cielo = el("radialGradient", { id: "mq-cielo" }, defs);
  const brillo = sol.altura > 0 ? 0.1 + 0.32 * (1 - Math.sin(sol.altura * RAD)) : 0;
  el("stop", { offset: 0, class: "cielo-luz", "stop-opacity": brillo.toFixed(2) }, cielo);
  el("stop", { offset: 1, class: "cielo-luz", "stop-opacity": 0 }, cielo);

  // La luz cálida del lado del sol, detrás de todo: fuerte con el sol bajo, casi nada al mediodía.
  if (brillo > 0) {
    const [lx, ly] = p(Math.sin(sol.acimut * RAD) * 60, Math.cos(sol.acimut * RAD) * 60, 10);
    el("circle", { cx: lx.toFixed(1), cy: ly.toFixed(1), r: 70, fill: "url(#mq-cielo)" }, svg);
  }

  // La base, con su espesor, el pasto, las aceras y las superficies del suelo.
  const base = el("g", { class: "base" }, svg);
  el("polygon", { points: puntos([[T.x0, T.y0, -esp], [T.x1, T.y0, -esp], [T.x1, T.y0, 0], [T.x0, T.y0, 0]]), style: "fill:var(--suelo-lado-2)" }, base);
  el("polygon", { points: puntos([[T.x0, T.y0, -esp], [T.x0, T.y1, -esp], [T.x0, T.y1, 0], [T.x0, T.y0, 0]]), style: "fill:var(--suelo-lado)" }, base);
  const terreno = puntos(rect(T.x0, T.y0, T.x1, T.y1, 0));
  el("polygon", { points: terreno, class: "pasto" }, base);
  el("polygon", { points: terreno, fill: "url(#mq-pasto)" }, base);
  for (const v of esquema.volumenes) {
    el("polygon", { points: puntos(rect(v.x0 - 1.2, v.y0 - 1.2, v.x1 + 1.2, v.y1 + 1.2, 0)), class: "acera" }, base);
  }
  for (const sup of esquema.superficies) {
    el("polygon", { points: puntos(rect(sup.x0, sup.y0, sup.x1, sup.y1, 0)), style: `fill:var(--${sup.rol})` }, base);
    if (sup.rol === "cancha") {
      const cx = (sup.x0 + sup.x1) / 2;
      const cy = (sup.y0 + sup.y1) / 2;
      el("polygon", { points: puntos(rect(sup.x0 + 1, sup.y0 + 1, sup.x1 - 1, sup.y1 - 1, 0)), class: "cancha-linea" }, base);
      el("polyline", { points: puntos([[cx, sup.y0 + 1, 0], [cx, sup.y1 - 1, 0]]), class: "cancha-linea" }, base);
      el("polygon", { points: puntos(circuloSuelo(cx, cy, 2)), class: "cancha-linea" }, base);
      for (const [a, b] of [[sup.x0 + 1, sup.x0 + 4.5], [sup.x1 - 4.5, sup.x1 - 1]]) {
        el("polygon", { points: puntos(rect(a, cy - 2.5, b, cy + 2.5, 0)), class: "cancha-linea" }, base);
      }
    }
    // Capa de calor: el suelo del patio y de la cancha se tiñe, y la sombra lo tapa donde
    // cae. Lo teñido es lo que recibe sol directo a esta hora; no es una temperatura. La
    // situación de calor lo cambia por las horas de sol acumuladas (./escenarios.js).
    if (capa === "calor" && sol.altura > SOL_MINIMO && !escenario?.suelo) {
      el("polygon", { points: puntos(rect(sup.x0, sup.y0, sup.x1, sup.y1, 0)), class: "suelo-al-sol" }, base);
    }
  }

  // La zona baja, con su contorno, para leer la columna de las rutas que pasa por ella.
  const zb = esquema.agua.zona_baja;
  if (zb) el("polygon", { points: puntos(rect(zb.x0, zb.y0, zb.x1, zb.y1, 0)), class: "zona-baja" }, base);
  if (escenario?.suelo) escenario.suelo(el("g", { class: "escenario-suelo" }, svg));

  // Las sombras, suaves y recortadas al terreno. En la capa de agua no se dibujan, como en el
  // prototipo.
  if (capa !== "agua") {
    const gs = el("g", { filter: "url(#mq-suave)" }, el("g", { class: "sombras", "clip-path": "url(#mq-recorte-terreno)" }, svg));
    for (const q of s.poligonos) el("polygon", { points: puntos(q.map(([x, y]) => [x, y, 0])) }, gs);
    for (const c of s.circulos) {
      const [px, py] = p(c.x, c.y, 0);
      el("ellipse", { cx: px.toFixed(2), cy: py.toFixed(2), rx: (c.r * 1.22).toFixed(2), ry: (c.r * 0.7).toFixed(2) }, gs);
    }
  } else {
    // Capa de agua: canaleta, recorridos y punto bajo, según la pendiente del esquema.
    const ga = el("g", { class: "agua" }, svg);
    el("polyline", { points: puntos(esquema.agua.canaleta.map(([x, y]) => [x, y, 0])), class: "canaleta" }, ga);
    for (const l of esquema.agua.lineas) {
      el("polyline", { points: puntos(l.map(([x, y]) => [x, y, 0])), class: "flujo", "marker-end": "url(#mq-flecha-agua)" }, ga);
    }
    const [bx, by] = p(...esquema.agua.punto_bajo, 0);
    el("ellipse", { cx: bx, cy: by, rx: 2.4, ry: 1.4, class: "punto-bajo" }, ga);
  }

  // Las rutas, en el suelo: los volúmenes las tapan donde pasan por detrás. Se distinguen por
  // el trazo y por su letra, no por el color, y ninguna lleva un estilo de recomendada.
  const gru = el("g", { class: "rutas" }, svg);
  for (const ruta of esquema.rutas ?? []) {
    el("polyline", { points: puntos(ruta.puntos.map(([x, y]) => [x, y, 0])), class: `ruta ruta-${ruta.id}` }, gru);
  }

  // El muro del fondo, al norte y al este: bajo, para no tapar la escena.
  const fondo = el("g", { class: "perimetro" }, svg);
  caja(fondo, T.x0, T.y1 - 0.25, T.x1, T.y1, 0, 1.4, sol, "var(--muro-oscuro)");
  caja(fondo, T.x1 - 0.25, T.y0, T.x1, T.y1 - 0.25, 0, 1.4, sol, "var(--muro-oscuro)");

  // Volúmenes, cubiertas y árboles, del fondo hacia delante.
  const objetos = [
    ...esquema.volumenes.map((v) => ({ tipo: "volumen", o: v, prof: (v.x0 + v.x1 + v.y0 + v.y1) / 2 })),
    ...esquema.cubiertas.map((c) => ({ tipo: "cubierta", o: c, prof: (c.x0 + c.x1 + c.y0 + c.y1) / 2 })),
    ...esquema.arboles.map((t) => ({ tipo: "arbol", o: t, prof: t.x + t.y })),
  ].sort((a, b) => b.prof - a.prof);
  const gv = el("g", { class: "volumenes" }, svg);
  for (const { tipo, o } of objetos) {
    const g = el("g", {}, gv);
    if (tipo === "volumen") {
      caja(g, o.x0, o.y0, o.x1, o.y1, 0, o.altura, sol, null, true);
      const a = o.alero;
      losa(g, o.x0 - a, o.y0 - a, o.x1 + a, o.y1 + a, o.altura, o.techo === "losa" ? "losa" : "lamina", sol);
      escenario?.techo?.(g, { ...o, x0: o.x0 - a, y0: o.y0 - a, x1: o.x1 + a, y1: o.y1 + a, z: o.altura + GROSOR_TECHO });
    } else if (tipo === "cubierta") {
      for (const [x, y] of [[o.x0, o.y0], [o.x1, o.y0], [o.x0, o.y1], [o.x1, o.y1]]) {
        caja(g, x - 0.15, y - 0.15, x + 0.15, y + 0.15, 0, o.altura, sol, "var(--muro-oscuro)");
      }
      losa(g, o.x0, o.y0, o.x1, o.y1, o.altura, "lamina", sol);
      escenario?.techo?.(g, { ...o, z: o.altura + GROSOR_TECHO });
    } else {
      arbol(g, o, sol);
    }
  }

  // La malla del frente, al sur y al oeste: postes y dos barras, que dejan ver la escena.
  const malla = el("g", { class: "malla" }, svg);
  const frente = [[[T.x1, T.y0], [T.x0, T.y0]], [[T.x0, T.y0], [T.x0, T.y1]]];
  for (const [[ax, ay], [bx, by]] of frente) {
    const largo = Math.hypot(bx - ax, by - ay);
    let d = "";
    for (let t = 0; t <= largo + 1e-9; t += 3) {
      const x = ax + ((bx - ax) * t) / largo;
      const y = ay + ((by - ay) * t) / largo;
      const [px, py] = p(x, y, 0);
      const [qx, qy] = p(x, y, 1.8);
      d += `M${px.toFixed(2)} ${py.toFixed(2)}L${qx.toFixed(2)} ${qy.toFixed(2)}`;
    }
    el("path", { d, class: "poste" }, malla);
    for (const z of [0.9, 1.8]) el("polyline", { points: puntos([[ax, ay, z], [bx, by, z]]), class: "barra" }, malla);
  }

  if (escenario?.encima) escenario.encima(el("g", { class: "escenario-encima" }, svg));

  // Los rótulos, encima de todo: la letra de cada ruta en su punto de encuentro y la zona baja
  // en su esquina, que contiene el punto bajo del agua.
  const gr = el("g", { class: "rotulos" }, svg);
  const rotular = (x, y, z, texto, cls = "") => {
    const [px, py] = p(x, y, z);
    const g = el("g", { class: `rotulo-svg ${cls}`, transform: `translate(${px.toFixed(2)} ${py.toFixed(2)})` }, gr);
    const ancho = texto.length * 1.02 + 2.4;
    el("rect", { x: -ancho / 2, y: -2.1, width: ancho, height: 3.2, rx: 0.2 }, g);
    el("text", { x: 0, y: 0.4, "text-anchor": "middle" }, g).textContent = texto;
  };
  for (const ruta of esquema.rutas ?? []) {
    const fin = ruta.puntos[ruta.puntos.length - 1];
    rotular(fin[0], fin[1], 2.2, ruta.id.toUpperCase(), "ruta-letra");
  }
  if (zb) rotular(zb.x0 + 1, zb.y1 - 1.5, 0.6, "zona baja");
  else if (capa === "agua") rotular(...esquema.agua.punto_bajo, 1.5, "punto bajo");

  svg.classList.toggle("sin-sol", sol.altura <= 0);
}

// La caja que abarca la maqueta entera, para el viewBox.
function encuadre(esquema, margen = 1) {
  const T = esquema.terreno;
  const alto = Math.max(...esquema.volumenes.map((v) => v.altura), ...esquema.cubiertas.map((c) => c.altura), ...esquema.arboles.map((a) => a.altura)) + 3;
  const esquinas = [
    p(T.x0, T.y0, -T.espesor), p(T.x1, T.y0, -T.espesor), p(T.x0, T.y1, -T.espesor),
    p(T.x1, T.y1, alto), p(T.x0, T.y1, alto), p(T.x1, T.y0, alto),
  ];
  const xs = esquinas.map((e) => e[0]);
  const ys = esquinas.map((e) => e[1]);
  const x = Math.min(...xs) - margen;
  const y = Math.min(...ys) - margen;
  return `${x.toFixed(1)} ${y.toFixed(1)} ${(Math.max(...xs) - x + margen).toFixed(1)} ${(Math.max(...ys) - y + margen).toFixed(1)}`;
}

// La brújula: el cielo visto desde arriba, tumbado en la misma proyección que la maqueta, con
// el sol a una distancia del centro que crece al bajar (en el borde, el horizonte).
const R_CIELO = 40;
function brujula() {
  const fig = html("figure", { class: "brujula", "aria-hidden": "true" });
  const svg = el("svg", { viewBox: "-56 -38 112 76" });
  const circulo = (r, cls) => el("ellipse", { rx: (r * C30 * Math.SQRT2).toFixed(2), ry: (r * 0.5 * Math.SQRT2).toFixed(2), class: cls }, svg);
  circulo(R_CIELO, "cielo");
  circulo(R_CIELO / 2, "anillo");
  for (const [x, y] of [[0, R_CIELO], [R_CIELO, 0]]) {
    const [ax, ay] = p(-x, -y);
    const [bx, by] = p(x, y);
    el("line", { x1: ax.toFixed(2), y1: ay.toFixed(2), x2: bx.toFixed(2), y2: by.toFixed(2), class: "eje" }, svg);
  }
  for (const [letra, x, y] of [["N", 0, 1], ["E", 1, 0], ["S", 0, -1], ["O", -1, 0]]) {
    const [tx, ty] = p(x * (R_CIELO + 8), y * (R_CIELO + 8));
    el("text", { x: tx.toFixed(2), y: (ty + 3).toFixed(2), class: `rumbo${letra === "N" ? " norte" : ""}` }, svg).textContent = letra;
  }
  const sol = el("circle", { r: 5, class: "sol" }, svg);
  fig.append(svg, html("figcaption", { texto: "Sol en el cielo" }));
  return {
    fig,
    pintar(s) {
      sol.style.display = s.altura > 0 ? "" : "none";
      const r = ((90 - Math.max(0, s.altura)) / 90) * R_CIELO;
      const [x, y] = p(r * Math.sin(s.acimut * RAD), r * Math.cos(s.acimut * RAD));
      sol.setAttribute("cx", x.toFixed(2));
      sol.setAttribute("cy", y.toFixed(2));
    },
  };
}

// El módulo

// La latitud, la longitud y el huso de la escuela elegida: de su escuela.json o de su fila en
// escuelas.json. Sin ninguno de los dos, el punto del ejemplo.
function puntoDeLaEscuela(ctx) {
  const fila = ctx.datos.escuelas?.escuelas?.find((e) => e.slug === ctx.estado.escuela);
  for (const f of [ctx.datos.escuela, fila]) {
    if (f && [f.lat, f.lon, f.huso_horas].every(Number.isFinite)) {
      return { lat: f.lat, lon: f.lon, huso: f.huso_horas, nombre: f.nombre ?? "la escuela elegida" };
    }
  }
  return { ...PUNTO_EJEMPLO, nombre: "la escuela de ejemplo" };
}

// Los huecos de la barra que llena este módulo: por su id, si index.html lo lleva, o por el
// rótulo de su celda.
function hueco(id, rotulo) {
  const porId = document.getElementById(id);
  if (porId) return porId;
  const celda = [...document.querySelectorAll(".barra .celda")]
    .find((c) => c.querySelector(".rotulo")?.textContent.trim() === rotulo);
  return celda?.querySelector(".valor") ?? null;
}

// Si el día de la URL no es uno de los del selector (el 21 de junio, por ejemplo), se añade
// como opción, en su sitio, para que el selector diga qué día se ve.
function asegurarDia(select, dia) {
  if ([...select.options].some((o) => Number(o.value) === dia)) return;
  const opcion = new Option(fechaTexto(dia), String(dia));
  const despues = [...select.options].find((o) => Number(o.value) > dia);
  select.add(opcion, despues ?? null);
  select.value = String(dia);
}

function sinMaqueta(montaje) {
  montaje.replaceChildren(html("div", { class: "lienzo-vacio" },
    html("p", { class: "rotulo-acento", texto: "La escena" }),
    html("p", { texto: "Todavía no hay maqueta genérica: falta comun/maqueta-generica.json." })));
}

export function iniciar(ctx) {
  const montaje = document.getElementById("maqueta");
  const esquema = ctx.datos.maquetaGenerica;
  if (!montaje) return;
  if (!esquema) {
    sinMaqueta(montaje);
    return;
  }
  const punto = puntoDeLaEscuela(ctx);

  // La escena: el rótulo, la brújula y el SVG con su <title> y su <desc>.
  const titulo = el("title", { id: "maqueta-titulo" });
  titulo.textContent = `${ROTULO}. Escuela tipo con el sol de ${punto.nombre}`;
  const desc = el("desc", { id: "maqueta-desc" });
  const svg = el("svg", {
    class: "maqueta-svg", role: "img", "aria-labelledby": "maqueta-titulo maqueta-desc",
    viewBox: encuadre(esquema), preserveAspectRatio: "xMidYMid meet",
  });
  svg.append(titulo, desc);
  const rosa = brujula();
  const leyenda = html("p", { class: "leyenda maqueta-leyenda" });
  const escena = html("div", { class: "maqueta-escena" },
    html("p", { class: "maqueta-rotulo", texto: ROTULO }), rosa.fig, svg);

  // La sombra del patio a cuatro horas del día elegido, y la pregunta de la #23.
  const tituloPatio = html("h2", { class: "maqueta-titulo", id: "patio-titulo" });
  const leyendaTabla = html("caption", { class: "visualmente-oculto" });
  const cuerpoTabla = html("tbody");
  const bloquePatio = html("section", { class: "maqueta-bloque", "aria-labelledby": "patio-titulo" },
    tituloPatio,
    html("table", { class: "tabla tabla-patio" }, leyendaTabla,
      html("thead", {}, html("tr", {},
        html("th", { scope: "col", texto: "Hora" }),
        html("th", { scope: "col", class: "num", texto: "Patio a la sombra" }))),
      cuerpoTabla),
    html("p", { class: "maqueta-pregunta" },
      html("span", { class: "rotulo", texto: "Para conversar" }), html("span", { texto: PREGUNTA_ALEROS })));

  // Las dos rutas hipotéticas, en una tabla, con su pregunta y la frase fija.
  const rutas = esquema.rutas ?? [];
  const cabeceraSol = html("th", { scope: "col", class: "num" });
  const cuerpoRutas = html("tbody");
  const bloqueRutas = html("section", { class: "maqueta-bloque", "aria-labelledby": "rutas-titulo" },
    html("h2", { class: "maqueta-titulo", id: "rutas-titulo", texto: "Dos rutas de evacuación hipotéticas" }),
    html("p", { class: "nota", texto: "Salen del mismo punto, el pie de la escalera del ala del fondo, llegan al patio techado y se comparan: ninguna es la recomendada." }),
    html("table", { class: "tabla tabla-rutas" },
      html("caption", { class: "visualmente-oculto", texto: "Las dos rutas hipotéticas de la maqueta genérica: largo, metros al sol a la hora elegida y metros por la zona baja" }),
      html("thead", {}, html("tr", {},
        html("th", { scope: "col", texto: "Ruta" }),
        html("th", { scope: "col", texto: "Hasta" }),
        html("th", { scope: "col", class: "num", texto: "Largo" }),
        cabeceraSol,
        html("th", { scope: "col", class: "num", texto: "Por la zona baja" }))),
      cuerpoRutas),
    html("p", { class: "maqueta-pregunta" },
      html("span", { class: "rotulo", texto: "Para conversar" }), html("span", { texto: PREGUNTA_RUTAS })),
    html("p", { class: "maqueta-frase", texto: FRASE_RUTAS }));

  // Las situaciones para conversar (orden #127): calor, lluvia y evacuación, sobre la escuela
  // tipo. Su lógica está en ./escenarios.js, que se carga la primera vez que se elige una.
  const elige = () => html("p", { class: "nota", texto: "Elige una situación para verla en la escuela tipo: el calor a lo largo de la jornada, un día de lluvia intensa o la evacuación por dos rutas hipotéticas." });
  const OPCIONES = [["", "Ninguna"], ["calor", "Calor en la jornada"], ["lluvia", "Lluvia intensa"], ["evacuacion", "Evacuación"]];
  const radiosEscenario = OPCIONES.map(([valor]) => html("input", { type: "radio", name: "escenario", value: valor }));
  const panelEscenario = html("div", { class: "escenario-panel" },
    elige());
  const bloqueEscenarios = html("section", { class: "maqueta-bloque escenarios", "aria-labelledby": "escenarios-titulo" },
    html("h2", { class: "maqueta-titulo", id: "escenarios-titulo", texto: "Situaciones para conversar" }),
    html("fieldset", { class: "con-leyenda" },
      html("legend", { class: "visualmente-oculto", texto: "Situación" }),
      html("div", { class: "segmentado" }, ...OPCIONES.map(([, texto], i) => html("label", {}, radiosEscenario[i], html("span", { texto }))))),
    panelEscenario);
  for (const r of radiosEscenario) {
    r.addEventListener("change", () => {
      const e = r.value || null;
      const parcial = { escenario: e };
      if (e === "calor") parcial.capa = "calor";
      if (e === "lluvia") Object.assign(parcial, { capa: "agua", episodio: ctx.estado.episodio ?? 0, horaEpisodio: ctx.estado.horaEpisodio ?? 0 });
      ctx.cambiar(parcial);
    });
  }
  let escenarios = null;
  let cargando = null;
  const cargarEscenarios = () => {
    cargando ??= import("./escenarios.js")
      .then((m) => { escenarios = m.crear({ ctx, esquema, punto }); return escenarios; })
      .catch((error) => { console.error(error); cargando = null; return null; });
    return cargando;
  };
  const ponerEscenario = (estado) => {
    for (const r of radiosEscenario) r.checked = r.value === (estado.escenario ?? "");
    if (!estado.escenario) {
      escenarios?.parar();
      panelEscenario.replaceChildren(elige());
      return;
    }
    cargarEscenarios().then((m) => {
      if (!m || ctx.estado.escenario !== estado.escenario) return;
      panelEscenario.replaceChildren(...m.panel(estado.escenario, () => pintar(ctx.estado)));
      m.pintarPanel(ctx.estado);
      pintar(ctx.estado);
    });
  };

  montaje.classList.add("con-escena");
  const texto = html("div", { class: "maqueta-texto" }, bloquePatio, ...(rutas.length ? [bloqueRutas] : []));
  // La leyenda y las tablas, en la columna lateral si existe; si no, debajo de la escena.
  const notas = document.getElementById("maqueta-notas");
  const cajaEscenarios = document.getElementById("escenarios");
  if (notas) {
    montaje.replaceChildren(escena);
    notas.replaceChildren(leyenda, texto);
    (cajaEscenarios ?? notas).prepend(bloqueEscenarios);
  } else {
    montaje.replaceChildren(escena, bloqueEscenarios, leyenda, texto);
  }

  // Los mandos que activa este módulo: el día y la capa.
  const fecha = document.getElementById("fecha");
  if (fecha) {
    asegurarDia(fecha, ctx.estado.dia);
    fecha.disabled = false;
  }
  const capa = document.querySelector('input[name="capa"]')?.closest("fieldset");
  if (capa) capa.disabled = false;
  const nota = document.getElementById("mandos-nota");
  if (nota) nota.textContent = "La hora, el día y la capa mueven la maqueta genérica. La vista se activa con el mapa.";

  const solValor = hueco("sol-valor", "Sol");
  const patioValor = hueco("patio-valor", "Patio a la sombra");
  const frase = document.getElementById("sol-frase");
  const alero = esquema.volumenes.find((v) => v.id === "pabellon-a")?.alero;

  const pintarTabla = (estado) => {
    const dia = fechaTexto(estado.dia);
    tituloPatio.textContent = `La sombra del patio, el ${dia}`;
    leyendaTabla.textContent = `Parte del patio de la maqueta genérica a la sombra el ${dia}, con el sol de ${punto.nombre}`;
    cuerpoTabla.replaceChildren(...HORAS_TABLA.map((h) => {
      const { patio } = momento(esquema, punto, estado.dia, h);
      return html("tr", {},
        html("th", { scope: "row", texto: horaTexto(h) }),
        html("td", { class: "num", texto: patio === null ? "sin sol directo" : `${patio} %` }));
    }));
  };

  const pintar = (estado) => {
    const { sol, s, patio } = momento(esquema, punto, estado.dia, estado.hora);
    const conSol = sol.altura > SOL_MINIMO;
    const dia = fechaTexto(estado.dia);
    const hora = horaTexto(estado.hora);
    const ganchos = estado.escenario && escenarios ? escenarios.ganchos(estado.escenario, estado, { sol, s }) : null;
    dibujar(svg, esquema, { sol, s, capa: estado.capa, escenario: ganchos });
    rosa.pintar(sol);
    escena.hidden = estado.vista !== "maqueta";
    if (notas) notas.hidden = escena.hidden;
    if (cajaEscenarios) cajaEscenarios.hidden = escena.hidden;

    const textoSol = sol.altura > 0
      ? `${Math.round(sol.altura)}°, hacia ${rumbo(sol.acimut)}`
      : "Bajo el horizonte";
    if (solValor) {
      solValor.textContent = textoSol;
      solValor.classList.remove("hueco");
    }
    if (patioValor) {
      patioValor.textContent = patio === null ? "Sin sol directo" : `${patio} %`;
      patioValor.classList.remove("hueco");
    }
    if (frase) {
      frase.textContent = sol.altura > 0
        ? `${dia}, en ${punto.nombre}: el sol está a ${Math.round(sol.altura)}° de altura, hacia ${rumbo(sol.acimut)}.`
        : `${dia}, en ${punto.nombre}: el sol está bajo el horizonte.`;
    }

    leyenda.textContent = {
      sombra: `Sombras con el sol de ${punto.nombre}, sobre una escuela tipo: los edificios no son los suyos. El alero de las alas mide ${coma(alero)} m.`,
      calor: "Tiñe el suelo del patio interior, de sus terrazas y del patio techado que recibe sol directo a esta hora. No es una temperatura: la de superficie, de Landsat, se ve en el mapa del entorno.",
      agua: "Por dónde tendería a correr el agua de lluvia en la escuela tipo, según lo que el equipo ha visto al llover: de los techos a las terrazas y al canal, que se sale en la zona baja junto a la losa y sale por la esquina suroeste. No es el relieve medido de la escuela.",
    }[estado.capa];

    const partes = [
      `Escuela tipo, no es ${punto.nombre}: una C de dos plantas abierta al norte, con un patio techado junto a la abertura, un patio interior en terrazas con árboles, un canal con una losa encima y una escalera en el centro del ala del fondo.`,
      `${dia}, ${hora}.`,
      sol.altura > 0 ? `El sol está a ${Math.round(sol.altura)}° de altura, hacia ${rumbo(sol.acimut)}.` : "El sol está bajo el horizonte.",
    ];
    if (conSol) partes.push(`El ${patio} % del patio queda a la sombra.`);
    if (estado.capa === "agua") partes.push("Capa de agua: el agua baja de los techos y de las terrazas al canal del patio interior, que pasa bajo el ala oeste y corre hacia el punto bajo, en la esquina suroeste.");
    if (ganchos?.texto) partes.push(ganchos.texto);

    // Las rutas: lo que se ve en la tabla, y lo mismo en la descripción de la escena.
    const zb = esquema.agua.zona_baja;
    cabeceraSol.textContent = `Al sol a las ${hora}`;
    cuerpoRutas.replaceChildren(...rutas.map((ruta) => {
      const largo = Math.round(largoRuta(ruta));
      const alSol = conSol ? `${Math.round(metrosAlSol(ruta, s, sol))} m` : "sin sol directo";
      const bajo = zb ? `${Math.round(metrosEnRect(ruta, zb))} m` : "—";
      partes.push(`${ruta.nombre}, hasta ${ruta.hasta}: ${largo} m; al sol, ${alSol}; por la zona baja, ${bajo}.`);
      return html("tr", {},
        html("th", { scope: "row", texto: ruta.nombre }),
        html("td", { texto: ruta.hasta }),
        html("td", { class: "num", texto: `${largo} m` }),
        html("td", { class: "num", texto: alSol }),
        html("td", { class: "num", texto: bajo }));
    }));
    desc.textContent = partes.join(" ");
  };

  // Cada situación usa su capa: si la persona elige otra, la situación se cierra. Se cierra
  // después de este aviso, para no cambiar el estado en medio de él.
  const CAPA_DE = { calor: "calor", lluvia: "agua" };
  ctx.alCambiar((estado, cambiadas) => {
    if (cambiadas.includes("capa") && CAPA_DE[estado.escenario] && estado.capa !== CAPA_DE[estado.escenario]) {
      queueMicrotask(() => ctx.cambiar({ escenario: null }));
    }
    if (cambiadas.includes("escenario")) ponerEscenario(estado);
    escenarios?.alCambiar(estado, cambiadas);
    if (cambiadas.includes("dia")) pintarTabla(estado);
    if (cambiadas.some((c) => ["dia", "hora", "capa", "vista", "escenario", "episodio", "horaEpisodio"].includes(c))) pintar(estado);
  });
  pintarTabla(ctx.estado);
  pintar(ctx.estado);
  ponerEscenario(ctx.estado);
}

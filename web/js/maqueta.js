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
export const GROSOR_TECHO = 0.25;
// Con el sol a menos de 2° no se dibujan sombras: serían más largas que el terreno, y en las
// rutas no se cuentan metros al sol.
export const SOL_MINIMO = 2;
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
// El día del año de una fecha "AAAA-MM-DD", con febrero de 28 días, como el selector del día.
export function diaDelAnio(iso) {
  const [, m, d] = iso.split("-").map(Number);
  return DIAS_MES.slice(0, m - 1).reduce((t, x) => t + x, 0) + Math.min(d, DIAS_MES[m - 1]);
}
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

// La cumbrera de un techo a dos aguas, con su alero: por el centro del eje largo.
function cumbrera(o, a) {
  if (o.x1 - o.x0 >= o.y1 - o.y0) {
    const y = (o.y0 + o.y1) / 2;
    return [[o.x0 - a, y], [o.x1 + a, y]];
  }
  const x = (o.x0 + o.x1) / 2;
  return [[x, o.y0 - a], [x, o.y1 + a]];
}

/**
 * Las sombras en el suelo, en metros: polígonos convexos para los volúmenes con su alero, para
 * las cubiertas y para las escaleras, y círculos para las copas de los árboles. Con el sol en el
 * cenit, cada sombra es la planta del volumen con su alero. Un techo a dos aguas proyecta su
 * borde desde la altura del borde y su cumbrera desde la de la cumbrera (#133). El acimut se
 * mide desde el norte en el sentido de las agujas del reloj, así que la sombra va hacia el lado
 * contrario del sol.
 */
export function sombras(esquema, sol) {
  if (sol.altura <= SOL_MINIMO) return { poligonos: [], circulos: [] };
  const k = 1 / Math.tan(sol.altura * RAD);
  const dx = -Math.sin(sol.acimut * RAD) * k;
  const dy = -Math.cos(sol.acimut * RAD) * k;
  const poligonos = [];
  const mover = (pts, h) => pts.map(([x, y]) => [x + dx * h, y + dy * h]);
  // El techo, plano o a dos aguas, de un volumen o de una cubierta, con su alero.
  const techo = (o, a) => {
    const dos = o.forma === "dos-aguas";
    const borde = (dos ? o.altura - (o.caida ?? 1) : o.altura) + GROSOR_TECHO;
    const planta = rect(o.x0 - a, o.y0 - a, o.x1 + a, o.y1 + a, 0).map(([x, y]) => [x, y]);
    return mover(planta, borde).concat(dos ? mover(cumbrera(o, a), o.altura + GROSOR_TECHO) : []);
  };
  for (const v of esquema.volumenes) {
    const base = rect(v.x0, v.y0, v.x1, v.y1, 0).map(([x, y]) => [x, y]);
    poligonos.push(envolvente(base.concat(techo(v, v.alero))));
  }
  for (const c of esquema.cubiertas) poligonos.push(envolvente(techo(c, 0)));
  // La escalera: su planta y su arista más alta, la del lado al que sube.
  for (const e of esquema.escaleras ?? []) {
    const base = rect(e.x0, e.y0, e.x1, e.y1, 0).map(([x, y]) => [x, y]);
    const arista = {
      sur: [[e.x0, e.y0], [e.x1, e.y0]], norte: [[e.x0, e.y1], [e.x1, e.y1]],
      oeste: [[e.x0, e.y0], [e.x0, e.y1]], este: [[e.x1, e.y0], [e.x1, e.y1]],
    }[e.sube_hacia ?? "sur"];
    poligonos.push(envolvente(base.concat(mover(arista, e.altura))));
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

// Proyección isométrica desde el noreste o desde el suroeste (#133): en los ejes de la vista,
// quien mira queda siempre al suroeste. Por defecto, desde el noreste, que mira dentro de la C
// por su abertura y deja ver la escalera, el canal con su losa y las dos rutas. Solo se usan
// esas dos de las cuatro diagonales: la lluvia de ./escenarios.js reparte sus gotas entre dos
// esquinas del terreno que solo abarcan la escena vista desde ellas. p, puntos y el se exportan
// para ./escenarios.js y ./maqueta-dibujo.js, que dibujan en la misma proyección.
const C30 = Math.cos(30 * RAD);
export const VISTAS = ["el suroeste", "el noroeste", "el noreste", "el sureste"];
let vista = 2;
export const vistaActual = () => vista;
export function ponerVista(k) {
  vista = ((k % 4) + 4) % 4;
}
/** Un punto del suelo, en metros, en los ejes de la vista: quien mira queda al suroeste. */
export function aVista(x, y) {
  return [[x, y], [-y, x], [-x, -y], [y, -x]][vista];
}
/** Si una cara con esa normal horizontal mira a quien ve la maqueta. */
export function deFrente(nx, ny) {
  const [vx, vy] = aVista(nx, ny);
  return vx + vy < -1e-9;
}
export function p(x, y, z = 0) {
  const [vx, vy] = aVista(x, y);
  return [(vx - vy) * C30, -((vx + vy) * 0.5 + z)];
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

// La caja que abarca la maqueta entera, para el viewBox.
function encuadre(esquema, margen = 1) {
  const T = esquema.terreno;
  const alto = Math.max(...esquema.volumenes.map((v) => v.altura), ...esquema.cubiertas.map((c) => c.altura), ...esquema.arboles.map((a) => a.altura)) + 3;
  // Las cuatro esquinas, abajo y arriba: sirve para cualquiera de las cuatro vistas.
  const esquinas = [[T.x0, T.y0], [T.x1, T.y0], [T.x0, T.y1], [T.x1, T.y1]]
    .flatMap(([x, y]) => [p(x, y, -T.espesor), p(x, y, alto)]);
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
  // Girar la vista media vuelta (#133): la escena y la brújula giran juntas.
  const girar = html("button", { type: "button", class: "boton maqueta-girar" });
  const rotularGiro = () => {
    girar.textContent = `Girar la vista (desde ${VISTAS[vista]})`;
  };
  rotularGiro();
  const escena = html("div", { class: "maqueta-escena" },
    html("p", { class: "maqueta-rotulo", texto: ROTULO }), rosa.fig, svg, girar);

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
  const elige = () => html("p", { class: "nota", texto: "Elige una situación para verla en la escuela tipo: el calor a lo largo de la jornada, los días de más calor, un día de lluvia intensa o la evacuación por dos rutas hipotéticas." });
  const OPCIONES = [["", "Ninguna"], ["calor", "Calor en la jornada"], ["extremo", "Días de más calor"], ["lluvia", "Lluvia intensa"], ["evacuacion", "Evacuación"]];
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
      // Días de más calor (#139): el primero de la lista, con su sol, desde las 7:00.
      const caluroso = ctx.datos.clima?.dias_calor?.lista?.[0];
      if (e === "extremo") Object.assign(parcial, { capa: "calor", diaCalor: 0, hora: 7 }, caluroso ? { dia: diaDelAnio(caluroso.fecha) } : {});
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

  // El dibujo de la escena está en ./maqueta-dibujo.js, que se carga la primera vez que se
  // enseña la maqueta: no entra en la primera pantalla (#133).
  let dibujo = null;
  let cargandoDibujo = null;
  const cargarDibujo = () => {
    cargandoDibujo ??= import("./maqueta-dibujo.js")
      .then((m) => { dibujo = m; return m; })
      .catch((error) => { console.error(error); cargandoDibujo = null; return null; });
    return cargandoDibujo;
  };

  const pintar = (estado) => {
    const { sol, s, patio } = momento(esquema, punto, estado.dia, estado.hora);
    const conSol = sol.altura > SOL_MINIMO;
    const dia = fechaTexto(estado.dia);
    const hora = horaTexto(estado.hora);
    const ganchos = estado.escenario && escenarios ? escenarios.ganchos(estado.escenario, estado, { sol, s }) : null;
    if (dibujo) dibujo.dibujar(svg, esquema, { sol, s, capa: estado.capa, escenario: ganchos });
    else if (estado.vista === "maqueta") cargarDibujo().then((m) => { if (m) pintar(ctx.estado); });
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
      calor: "Tiñe el suelo del patio central, de sus terrazas y del patio techado que recibe sol directo a esta hora. No es una temperatura: la de superficie, de Landsat, se ve en el mapa del entorno.",
      agua: "Por dónde tendería a correr el agua de lluvia en la escuela tipo, según lo que el equipo ha visto al llover: de los techos a las terrazas y al canal, que se sale en la zona baja junto a la losa y sale por la esquina suroeste. No es el relieve medido de la escuela.",
    }[estado.capa];

    const partes = [
      `Vista desde ${VISTAS[vista]}.`,
      `Escuela tipo, no es ${punto.nombre}: una C de dos plantas abierta al norte, con un patio techado junto a la abertura, un patio central en terrazas con árboles, un canal con una losa encima y una escalera en el centro del ala del fondo.`,
      `${dia}, ${hora}.`,
      sol.altura > 0 ? `El sol está a ${Math.round(sol.altura)}° de altura, hacia ${rumbo(sol.acimut)}.` : "El sol está bajo el horizonte.",
    ];
    if (conSol) partes.push(`El ${patio} % del patio queda a la sombra.`);
    if (estado.capa === "agua") partes.push("Capa de agua: el agua baja de los techos y de las terrazas al canal del patio central, que pasa bajo el ala oeste y corre hacia el punto bajo, en la esquina suroeste.");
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
  const CAPA_DE = { calor: "calor", extremo: "calor", lluvia: "agua" };
  ctx.alCambiar((estado, cambiadas) => {
    if (cambiadas.includes("capa") && CAPA_DE[estado.escenario] && estado.capa !== CAPA_DE[estado.escenario]) {
      queueMicrotask(() => ctx.cambiar({ escenario: null }));
    }
    if (cambiadas.includes("escenario")) ponerEscenario(estado);
    escenarios?.alCambiar(estado, cambiadas);
    if (cambiadas.includes("dia")) {
      if (fecha) asegurarDia(fecha, estado.dia);
      pintarTabla(estado);
    }
    if (cambiadas.some((c) => ["dia", "hora", "capa", "vista", "escenario", "episodio", "horaEpisodio", "diaCalor"].includes(c))) pintar(estado);
  });
  girar.addEventListener("click", () => {
    ponerVista(vista + 2);
    svg.setAttribute("viewBox", encuadre(esquema));
    rotularGiro();
    pintar(ctx.estado);
  });
  pintarTabla(ctx.estado);
  pintar(ctx.estado);
  ponerEscenario(ctx.estado);
}

// El dibujo de la maqueta genérica (orden #133): la escuela tipo como una maqueta de
// arquitecto, con techos de lámina a dos aguas, dos plantas con su pasillo, la escalera con sus
// peldaños, el canal hundido con su losa, los bordes de las terrazas y el muro cortado delante.
// Dibuja volúmenes y un ritmo de fachada genérico, nunca puertas, ventanas concretas ni accesos
// (docs/PLAN.md, sección 7).
//
// Lo carga ./maqueta.js con import() la primera vez que se enseña la maqueta, para que no
// entre en la primera pantalla (ADR-001). Dibuja en la proyección de ./maqueta.js, desde la
// vista elegida: aVista() pasa un punto a la vista, y deFrente() dice si una cara mira a quien
// la ve. Su CSS es estilo/maqueta.css.

import { GROSOR_TECHO, SOL_MINIMO, aVista, deFrente, el, p, puntos } from "./maqueta.js";

const RAD = Math.PI / 180;
// Alto del zócalo y de la banda en sombra bajo el alero, en metros (orden #127).
const ZOCALO = 0.4;
const BAJO_ALERO = 0.6;
// La planta baja: 3,5 m habitables (Manual Mi Nueva Escuela, A8 p. 14). Ahí va la losa del
// pasillo alto, con su baranda.
const ENTREPISO = 3.5;
const LOSA = 0.25;
const BARANDA = 1;
// Las columnas del pasillo van cada 3,8 m, la mitad de un aula de 7,6 m, sin marcar cuál es cuál.
const PASO_COLUMNA = 3.8;
const LADO_COLUMNA = 0.3;
// La banda de celosías de cada planta: antepecho de 1 m y 1,4 m de alto (Manual, A6). Es un
// ritmo continuo, no la posición de ninguna ventana.
const CELOSIAS = [[1, 2.4], [ENTREPISO + 1, ENTREPISO + 2.4]];
const HONDO_CANAL = 0.6;
const PELDANOS = 12;
const ALTO_MURO = 2;
const MURO_CORTADO = 0.6;
const GRUESO_MURO = 0.25;

const rect = (x0, y0, x1, y1, z) => [[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]];
const LADOS = ["s", "n", "o", "e"];
const NORMAL = { s: [0, -1], n: [0, 1], o: [-1, 0], e: [1, 0] };
const LADO_DE = { sur: "s", norte: "n", oeste: "o", este: "e" };
const visibles = () => LADOS.filter((l) => deFrente(...NORMAL[l]));

// La cara vertical del rectángulo r en el lado dado, de z0 a z1.
function cara(r, lado, z0, z1) {
  const { x0, y0, x1, y1 } = r;
  return {
    s: [[x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1]],
    n: [[x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]],
    o: [[x0, y0, z0], [x0, y1, z0], [x0, y1, z1], [x0, y0, z1]],
    e: [[x1, y0, z0], [x1, y1, z0], [x1, y1, z1], [x1, y0, z1]],
  }[lado];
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
const pared = (lado, sol) => tono("--muro-claro", "--muro-oscuro", luz([...NORMAL[lado], 0], sol));
const losaArriba = (sol) => tono("--concreto", "--techo-lado", 0.55 + 0.45 * luz([0, 0, 1], sol));

// Una caja: sus caras visibles y, si se pide, la de arriba.
function caja(g, r, z0, z1, sol, arriba = null) {
  for (const lado of visibles()) el("polygon", { points: puntos(cara(r, lado, z0, z1)), style: `fill:${pared(lado, sol)}` }, g);
  if (arriba) el("polygon", { points: puntos(rect(r.x0, r.y0, r.x1, r.y1, z1)), style: `fill:${arriba}` }, g);
}

// El eje largo de un rectángulo, por el que corre la cumbrera.
const ejeDe = (r) => (r.x1 - r.x0 >= r.y1 - r.y0 ? "x" : "y");
// Un punto dado a lo largo del eje (u) y a través (w).
const enEje = (eje, u, w, z) => (eje === "x" ? [u, w, z] : [w, u, z]);

/**
 * Un techo de lámina a dos aguas sobre r, que ya incluye el alero: la cumbrera a zr por el
 * centro del eje largo y el borde a zb. Primero el faldón de espaldas y luego el de frente.
 */
function dosAguas(g, r, zb, zr, sol, claro = "--techo-lamina") {
  const eje = ejeDe(r);
  const [u0, u1, w0, w1] = eje === "x" ? [r.x0, r.x1, r.y0, r.y1] : [r.y0, r.y1, r.x0, r.x1];
  const wm = (w0 + w1) / 2;
  const t = Math.atan2(zr - zb, wm - w0);
  // Los dos faldones: el del lado w0 mira hacia -w, y el del lado w1 hacia +w.
  const faldones = [[w0, -1], [w1, 1]].map(([w, s]) => {
    const h = eje === "x" ? [0, s] : [s, 0];
    return { w, h, normal: [h[0] * Math.sin(t), h[1] * Math.sin(t), Math.cos(t)] };
  }).sort((a, b) => deFrente(...a.h) - deFrente(...b.h));
  for (const f of faldones) {
    const borde = [enEje(eje, u0, f.w, zb), enEje(eje, u1, f.w, zb)];
    const cumbre = [enEje(eje, u1, wm, zr), enEje(eje, u0, wm, zr)];
    el("polygon", { points: puntos([...borde, ...cumbre]), style: `fill:${tono(claro, "--techo-lado", 0.45 + 0.55 * luz(f.normal, sol))}` }, g);
    // Las ondas de la lámina, cada medio metro, en el sentido de la pendiente.
    let d = "";
    for (let u = u0 + 0.25; u < u1; u += 0.5) {
      const [ax, ay] = p(...enEje(eje, u, f.w, zb));
      const [bx, by] = p(...enEje(eje, u, wm, zr));
      d += `M${ax.toFixed(2)} ${ay.toFixed(2)}L${bx.toFixed(2)} ${by.toFixed(2)}`;
    }
    el("path", { d, class: "ondas" }, g);
    // El canto del faldón de frente.
    if (deFrente(...f.h)) {
      el("polygon", { points: puntos([...borde, [...borde[1].slice(0, 2), zb - GROSOR_TECHO], [...borde[0].slice(0, 2), zb - GROSOR_TECHO]]), class: "canto" }, g);
    }
  }
  el("polyline", { points: puntos([enEje(eje, u0, wm, zr), enEje(eje, u1, wm, zr)]), class: "cumbrera" }, g);
}

// Un techo plano, de losa con pretil o de lámina, como en la maqueta de la #65.
function plano(g, r, z, material, sol) {
  const z1 = z + GROSOR_TECHO;
  const claro = material === "losa" ? "--techo" : "--techo-lamina";
  for (const lado of visibles()) {
    el("polygon", { points: puntos(cara(r, lado, z, z1)), style: `fill:${tono(claro, "--techo-lado", 0.35 + 0.4 * luz([...NORMAL[lado], 0], sol))}` }, g);
  }
  el("polygon", { points: puntos(rect(r.x0, r.y0, r.x1, r.y1, z1)), style: `fill:${tono(claro, "--techo-lado", 0.45 + 0.55 * luz([0, 0, 1], sol))}` }, g);
  if (material === "losa") el("polygon", { points: puntos(rect(r.x0 + 0.25, r.y0 + 0.25, r.x1 - 0.25, r.y1 - 0.25, z1)), class: "pretil" }, g);
}

// El borde de un techo a dos aguas: la cumbrera menos la caída.
export const bordeDe = (o) => (o.forma === "dos-aguas" ? o.altura - (o.caida ?? 1) : o.altura);

// Las columnas a lo largo de un lado del rectángulo r, de z0 a z1, del fondo hacia delante.
function columnas(g, r, lado, z1, sol, paso) {
  const eje = lado === "s" || lado === "n" ? "x" : "y";
  const [a, b] = eje === "x" ? [r.x0, r.x1] : [r.y0, r.y1];
  const fijo = { s: r.y0, n: r.y1 - LADO_COLUMNA, o: r.x0, e: r.x1 - LADO_COLUMNA }[lado];
  const n = Math.max(1, Math.round((b - a - LADO_COLUMNA) / paso));
  const lista = Array.from({ length: n + 1 }, (_, i) => a + ((b - a - LADO_COLUMNA) * i) / n);
  const prof = (u) => { const [vx, vy] = aVista(...enEje(eje, u, fijo, 0)); return vx + vy; };
  lista.sort((u, v) => prof(v) - prof(u));
  for (const u of lista) {
    const c = eje === "x" ? { x0: u, x1: u + LADO_COLUMNA, y0: fijo, y1: fijo + LADO_COLUMNA } : { y0: u, y1: u + LADO_COLUMNA, x0: fijo, x1: fijo + LADO_COLUMNA };
    caja(g, c, 0, z1, sol);
  }
}

// El pasillo: la losa del pasillo alto con su baranda, si hay dos plantas, y las columnas.
function pasillo(g, franja, lado, v, zb, sol) {
  if ((v.plantas ?? 1) >= 2) caja(g, franja, ENTREPISO, ENTREPISO + LOSA, sol, losaArriba(sol));
  columnas(g, franja, lado, zb, sol, PASO_COLUMNA);
  if ((v.plantas ?? 1) >= 2) {
    el("polygon", { points: puntos(cara(franja, lado, ENTREPISO + LOSA, ENTREPISO + LOSA + BARANDA)), class: "baranda" }, g);
  }
}

/** Un volumen: el cuerpo, el pasillo delante o detrás según la vista, y el techo. */
function volumen(g, v, sol, escenario) {
  const zb = bordeDe(v);
  const a = v.alero ?? 0;
  const cuerpo = { x0: v.x0, y0: v.y0, x1: v.x1, y1: v.y1 };
  const lp = v.pasillo && LADO_DE[v.pasillo.lado];
  let franja = null;
  if (lp) {
    const w = v.pasillo.ancho;
    franja = { ...cuerpo };
    if (lp === "n") { franja.y0 = v.y1 - w; cuerpo.y1 = v.y1 - w; }
    if (lp === "s") { franja.y1 = v.y0 + w; cuerpo.y0 = v.y0 + w; }
    if (lp === "e") { franja.x0 = v.x1 - w; cuerpo.x1 = v.x1 - w; }
    if (lp === "o") { franja.x1 = v.x0 + w; cuerpo.x0 = v.x0 + w; }
  }
  const pasilloDelante = lp && deFrente(...NORMAL[lp]);
  if (franja && !pasilloDelante) pasillo(g, franja, lp, v, zb, sol);

  const eje = ejeDe(v);
  for (const lado of visibles()) {
    el("polygon", { points: puntos(cara(cuerpo, lado, 0, zb)), style: `fill:${pared(lado, sol)}` }, g);
    el("polygon", { points: puntos(cara(cuerpo, lado, 0, ZOCALO)), class: "zocalo" }, g);
    const larga = (lado === "s" || lado === "n") === (eje === "x");
    if (larga) {
      for (const [z0, z1] of CELOSIAS.slice(0, v.plantas ?? 1)) {
        if (z1 < zb) el("polygon", { points: puntos(cara(cuerpo, lado, z0, z1)), class: "celosia" }, g);
      }
    }
    if ((v.plantas ?? 1) >= 2) el("polygon", { points: puntos(cara(cuerpo, lado, ENTREPISO, ENTREPISO + 0.15)), class: "entrepiso" }, g);
    if (a > 0) el("polygon", { points: puntos(cara(cuerpo, lado, zb - BAJO_ALERO, zb)), class: "bajo-alero" }, g);
    // El hastial: el triángulo de la pared bajo la cumbrera, en los extremos del eje largo.
    if (v.forma === "dos-aguas" && !larga) {
      const fijo = { s: v.y0, n: v.y1, o: v.x0, e: v.x1 }[lado];
      const [w0, w1] = eje === "x" ? [v.y0, v.y1] : [v.x0, v.x1];
      const pts = [enEje(eje, fijo, w0, zb), enEje(eje, fijo, w1, zb), enEje(eje, fijo, (w0 + w1) / 2, v.altura)];
      el("polygon", { points: puntos(pts), style: `fill:${pared(lado, sol)}` }, g);
    }
  }
  if (franja && pasilloDelante) pasillo(g, franja, lp, v, zb, sol);

  const r = { x0: v.x0 - a, y0: v.y0 - a, x1: v.x1 + a, y1: v.y1 + a };
  if (v.forma === "dos-aguas") {
    // La pendiente sigue hasta el borde del alero.
    const pend = (v.altura - zb) / ((eje === "x" ? v.y1 - v.y0 : v.x1 - v.x0) / 2);
    dosAguas(g, r, zb - a * pend, v.altura, sol);
    escenario?.techo?.(g, { ...v, ...r, z: (zb + v.altura) / 2 + 0.05 });
  } else {
    plano(g, r, v.altura, v.techo === "losa" ? "losa" : "lamina", sol);
    escenario?.techo?.(g, { ...v, ...r, z: v.altura + GROSOR_TECHO });
  }
}

/** Una cubierta sobre postes, como el techo del patio: postes en sus lados largos y el techo. */
function cubierta(g, c, sol, escenario) {
  const zb = bordeDe(c);
  const eje = ejeDe(c);
  const lados = eje === "x" ? ["s", "n"] : ["o", "e"];
  const r = { x0: c.x0, y0: c.y0, x1: c.x1, y1: c.y1 };
  // Los postes del lado de espaldas, el techo y luego los de delante, que lo sostienen a la vista.
  const [atras, delante] = deFrente(...NORMAL[lados[0]]) ? [lados[1], lados[0]] : lados;
  columnas(g, r, atras, zb, sol, 7);
  if (c.forma === "dos-aguas") dosAguas(g, r, zb, c.altura, sol);
  else plano(g, r, c.altura, "lamina", sol);
  columnas(g, r, delante, zb, sol, 7);
  escenario?.techo?.(g, { ...c, z: c.forma === "dos-aguas" ? (zb + c.altura) / 2 + 0.05 : c.altura + GROSOR_TECHO });
}

/** La escalera: un bloque por peldaño, del fondo hacia delante, y su pasamanos. */
function escalera(g, e, sol) {
  const sube = LADO_DE[e.sube_hacia ?? "sur"];
  const largo = sube === "s" || sube === "n" ? e.y1 - e.y0 : e.x1 - e.x0;
  const paso = largo / PELDANOS;
  const alto = e.altura / PELDANOS;
  const bloques = Array.from({ length: PELDANOS }, (_, i) => {
    // El peldaño i, contado desde el pie: más alto cuanto más cerca del lado al que sube.
    const r = { x0: e.x0, y0: e.y0, x1: e.x1, y1: e.y1 };
    if (sube === "s") { r.y1 = e.y1 - i * paso; r.y0 = r.y1 - paso; }
    if (sube === "n") { r.y0 = e.y0 + i * paso; r.y1 = r.y0 + paso; }
    if (sube === "o") { r.x1 = e.x1 - i * paso; r.x0 = r.x1 - paso; }
    if (sube === "e") { r.x0 = e.x0 + i * paso; r.x1 = r.x0 + paso; }
    const [vx, vy] = aVista((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2);
    return { r, z: (i + 1) * alto, prof: vx + vy };
  }).sort((a, b) => b.prof - a.prof);
  for (const b of bloques) caja(g, b.r, 0, b.z, sol, losaArriba(sol));
  // El pasamanos, a 0,9 m sobre los peldaños, en los dos costados.
  const pie = { s: [e.y1, "y"], n: [e.y0, "y"], o: [e.x1, "x"], e: [e.x0, "x"] }[sube];
  const tope = { s: e.y0, n: e.y1, o: e.x0, e: e.x1 }[sube];
  const costados = pie[1] === "y" ? [e.x0 + 0.1, e.x1 - 0.1] : [e.y0 + 0.1, e.y1 - 0.1];
  for (const c of costados) {
    const a = pie[1] === "y" ? [c, pie[0], alto + 0.9] : [pie[0], c, alto + 0.9];
    const b = pie[1] === "y" ? [c, tope, e.altura + 0.9] : [tope, c, e.altura + 0.9];
    el("polyline", { points: puntos([a, b]), class: "pasamanos" }, g);
  }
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

// Los tramos de un canal como rectángulos en el suelo, de su ancho.
function tramos(c) {
  const w = (c.ancho ?? 1) / 2;
  return c.puntos.slice(1).map((b, i) => {
    const a = c.puntos[i];
    return a[1] === b[1]
      ? { x0: Math.min(a[0], b[0]) - w, x1: Math.max(a[0], b[0]) + w, y0: a[1] - w, y1: a[1] + w }
      : { x0: a[0] - w, x1: a[0] + w, y0: Math.min(a[1], b[1]) - w, y1: Math.max(a[1], b[1]) + w };
  });
}

/** Los canales a cielo abierto, hundidos y recortados a su planta, con agua en la capa de agua. */
function canales(svg, defs, esquema, capa) {
  const lista = (esquema.agua.canales ?? []).filter((c) => !c.cubierto);
  if (!lista.length) return;
  const rs = lista.flatMap(tramos);
  const recorte = el("clipPath", { id: "mq-recorte-canal" }, defs);
  for (const r of rs) el("polygon", { points: puntos(rect(r.x0, r.y0, r.x1, r.y1, 0)) }, recorte);
  const g = el("g", { class: "canal", "clip-path": "url(#mq-recorte-canal)" }, svg);
  for (const r of rs) el("polygon", { points: puntos(rect(r.x0, r.y0, r.x1, r.y1, -HONDO_CANAL)), class: "canal-fondo" }, g);
  // Las paredes de dentro que miran a quien ve la maqueta: las del lado del fondo.
  for (const r of rs) {
    for (const lado of LADOS.filter((l) => deFrente(-NORMAL[l][0], -NORMAL[l][1]))) {
      el("polygon", { points: puntos(cara(r, lado, -HONDO_CANAL, 0)), class: "canal-pared" }, g);
    }
  }
  if (capa === "agua") for (const r of rs) el("polygon", { points: puntos(rect(r.x0, r.y0, r.x1, r.y1, -0.25)), class: "canal-agua" }, g);
}

// El orden de dibujo: un objeto va antes que otro si queda entero más al fondo en alguno de los
// dos ejes de la vista y el otro no queda entero más al fondo que él. Entre los que no se
// tocan, primero el más lejano.
function ordenar(objetos) {
  const lista = objetos.map((o) => {
    const [ax, ay] = aVista(o.r.x0, o.r.y0);
    const [bx, by] = aVista(o.r.x1, o.r.y1);
    return { o, x0: Math.min(ax, bx), x1: Math.max(ax, bx), y0: Math.min(ay, by), y1: Math.max(ay, by), c: ax + bx + ay + by };
  });
  const detras = (a, b) => a.x0 >= b.x1 - 1e-6 || a.y0 >= b.y1 - 1e-6;
  const quedan = new Set(lista);
  const orden = [];
  while (quedan.size) {
    const libres = [...quedan].filter((a) => ![...quedan].some((b) => b !== a && detras(b, a) && !detras(a, b)));
    const elegido = (libres.length ? libres : [...quedan]).reduce((m, a) => (a.c > m.c ? a : m));
    quedan.delete(elegido);
    orden.push(elegido.o);
  }
  return orden;
}

/**
 * Dibuja la escena en el <svg> dado, sin tocar su <title> ni su <desc>. `escenario` es la
 * situación elegida (./escenarios.js), con tres ganchos opcionales: suelo(g), sobre el suelo y
 * debajo de las sombras; techo(g, volumen), sobre cada techo, en su orden de profundidad; y
 * encima(g), sobre la escena y debajo de los rótulos.
 */
export function dibujar(svg, esquema, { sol, s, capa, escenario }) {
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

  // La base, con su canto, el pasto, las aceras y las superficies del suelo.
  const base = el("g", { class: "base" }, svg);
  for (const lado of visibles()) {
    el("polygon", { points: puntos(cara(T, lado, -esp, 0)), style: `fill:var(${lado === "s" || lado === "n" ? "--suelo-lado-2" : "--suelo-lado"})` }, base);
  }
  const terreno = puntos(rect(T.x0, T.y0, T.x1, T.y1, 0));
  el("polygon", { points: terreno, class: "pasto" }, base);
  el("polygon", { points: terreno, fill: "url(#mq-pasto)" }, base);
  for (const v of esquema.volumenes) {
    el("polygon", { points: puntos(rect(v.x0 - 1.2, v.y0 - 1.2, v.x1 + 1.2, v.y1 + 1.2, 0)), class: "acera" }, base);
  }
  for (const sup of esquema.superficies) {
    el("polygon", { points: puntos(rect(sup.x0, sup.y0, sup.x1, sup.y1, 0)), style: `fill:var(--${sup.rol})` }, base);
    // Capa de calor: el suelo se tiñe, y la sombra lo tapa donde cae. Lo teñido es lo que recibe
    // sol directo a esta hora; no es una temperatura. La situación de calor lo cambia por las
    // horas de sol acumuladas (./escenarios.js).
    if (capa === "calor" && sol.altura > SOL_MINIMO && !escenario?.suelo) {
      el("polygon", { points: puntos(rect(sup.x0, sup.y0, sup.x1, sup.y1, 0)), class: "suelo-al-sol" }, base);
    }
  }

  // Los canales y sus losas, y la zona baja, con su contorno, para leer la columna de las rutas
  // que pasa por ella.
  canales(svg, defs, esquema, capa);
  const losas = el("g", { class: "losas" }, svg);
  for (const q of esquema.agua.puentes ?? []) caja(losas, q, 0, 0.15, sol, losaArriba(sol));
  const zb = esquema.agua.zona_baja;
  if (zb) el("polygon", { points: puntos(rect(zb.x0, zb.y0, zb.x1, zb.y1, 0)), class: "zona-baja" }, svg);
  if (escenario?.suelo) escenario.suelo(el("g", { class: "escenario-suelo" }, svg));

  // Las sombras, suaves y recortadas al terreno. En la capa de agua no se dibujan.
  if (capa !== "agua") {
    const gs = el("g", { filter: "url(#mq-suave)" }, el("g", { class: "sombras", "clip-path": "url(#mq-recorte-terreno)" }, svg));
    for (const q of s.poligonos) el("polygon", { points: puntos(q.map(([x, y]) => [x, y, 0])) }, gs);
    for (const c of s.circulos) {
      const [px, py] = p(c.x, c.y, 0);
      el("ellipse", { cx: px.toFixed(2), cy: py.toFixed(2), rx: (c.r * 1.22).toFixed(2), ry: (c.r * 0.7).toFixed(2) }, gs);
    }
  } else {
    // Capa de agua: el canal, los recorridos y el punto bajo.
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

  // El muro de bloque: entero en los lados del fondo y cortado bajo en los de delante, como en
  // una maqueta de arquitecto, para que se vea el patio.
  const muros = {
    s: { x0: T.x0, y0: T.y0, x1: T.x1, y1: T.y0 + GRUESO_MURO },
    n: { x0: T.x0, y0: T.y1 - GRUESO_MURO, x1: T.x1, y1: T.y1 },
    o: { x0: T.x0, y0: T.y0, x1: T.x0 + GRUESO_MURO, y1: T.y1 },
    e: { x0: T.x1 - GRUESO_MURO, y0: T.y0, x1: T.x1, y1: T.y1 },
  };
  const fondo = el("g", { class: "perimetro" }, svg);
  for (const lado of LADOS.filter((l) => !deFrente(...NORMAL[l]))) caja(fondo, muros[lado], 0, ALTO_MURO, sol, "var(--muro-oscuro)");

  // Volúmenes, cubiertas, escaleras, bordes y árboles, del fondo hacia delante.
  const objetos = ordenar([
    ...esquema.volumenes.map((o) => ({ tipo: "volumen", o, r: o })),
    ...esquema.cubiertas.map((o) => ({ tipo: "cubierta", o, r: o })),
    ...(esquema.escaleras ?? []).map((o) => ({ tipo: "escalera", o, r: o })),
    ...(esquema.bordes ?? []).map((o) => ({ tipo: "borde", o, r: o })),
    ...esquema.arboles.map((o) => ({ tipo: "arbol", o, r: { x0: o.x - o.radio, y0: o.y - o.radio, x1: o.x + o.radio, y1: o.y + o.radio } })),
  ]);
  const gv = el("g", { class: "volumenes" }, svg);
  for (const { tipo, o } of objetos) {
    const g = el("g", {}, gv);
    if (tipo === "volumen") volumen(g, o, sol, escenario);
    else if (tipo === "cubierta") cubierta(g, o, sol, escenario);
    else if (tipo === "escalera") escalera(g, o, sol);
    else if (tipo === "borde") caja(g, o, 0, o.altura, sol, "var(--muro-oscuro)");
    else arbol(g, o, sol);
  }

  const delante = el("g", { class: "perimetro" }, svg);
  for (const lado of LADOS.filter((l) => deFrente(...NORMAL[l]))) caja(delante, muros[lado], 0, MURO_CORTADO, sol, "var(--muro-corte)");

  if (escenario?.encima) escenario.encima(el("g", { class: "escenario-encima" }, svg));

  // Los rótulos, encima de todo: la letra de cada ruta en su punto de encuentro y la zona baja
  // en su esquina.
  const gr = el("g", { class: "rotulos" }, svg);
  const rotular = (x, y, z, texto, cls = "") => {
    const [px, py] = p(x, y, z);
    const g = el("g", { class: `rotulo-svg ${cls}`, transform: `translate(${px.toFixed(2)} ${py.toFixed(2)}) scale(0.7)` }, gr);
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

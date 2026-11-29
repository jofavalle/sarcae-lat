// Las situaciones para conversar de la maqueta genérica (orden #127). Cada una sale de una de
// las preguntas preparadas para el asistente (datos/comun/demostracion.json, #73) y se ensaya
// sobre la escuela tipo, que no es ninguna escuela real:
//
// - calor: el patio central, el patio techado y los techos según las horas de sol directo
//   que llevan desde las 7:00, con la cifra de la ficha del mes elegido (pregunta calor-salud);
// - lluvia: un episodio real de ERA5, hora a hora, con la lluvia cayendo y el agua bajando a
//   la zona baja, sin simular caudal ni profundidad (pregunta lluvias-inundacion, texto de la
//   #68);
// - evacuacion: las dos rutas hipotéticas, recorridas a la vez, con los tramos al sol y los
//   que pasan por la zona baja después de una lluvia fuerte, sin recomendar ninguna (pregunta
//   evacuacion, frase de la #65);
// - extremo (#139): los días de clase más calurosos de ERA5, con el sol de ese día y la
//   temperatura del aire de cada hora, que es la de la zona y no la de las aulas.
//
// La lluvia da además el volumen que cae sobre los techos de la escuela tipo, y cada situación
// termina con una guía de antes, durante y después (datos/comun/guia-situaciones.json, #139).
//
// Lo carga ./maqueta.js con import() la primera vez que se elige una situación: no entra en
// la primera pantalla. Dibuja con los ganchos de dibujar() (suelo, techo y encima), en la
// misma proyección. No es un pronóstico ni una evaluación de riesgo: las situaciones son para
// conversar. Su CSS está en estilo/maqueta.css.

import { FRASE_RUTAS, PREGUNTA_RUTAS, diaDelAnio, el, enSombra, p, puntos, sombras } from "./maqueta.js";
import { posicionSol } from "./sol.js";

const SOL_MINIMO = 2;
const INICIO = 7;
const FIN = 17;
const PASO_H = 0.25;
const CELDA = 1.5;
// Con 10 horas de sol directo, el tono más fuerte.
const HORAS_MAXIMAS = 10;
const PASO_JORNADA_MS = 250;
const PASO_LLUVIA_MS = 900;
// Cuántas gotas por milímetro de la hora, y como mucho.
const GOTAS_POR_MM = 6;
const GOTAS_MAXIMAS = 140;
// Paso de una persona andando, y cuántas veces más rápido va la figura.
const PASO_M_S = 1.2;
const ACELERA = 4;

const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
  "septiembre", "octubre", "noviembre", "diciembre"];
const DIAS_MES = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];

const TEXTOS = {
  calor: {
    titulo: "Calor en la jornada",
    entrada: "El patio central, el patio techado y los techos se tiñen según las horas de sol directo que llevan desde las 7:00, en el día elegido y con el sol del lugar de la escuela. No es una temperatura.",
    pregunta: "¿Qué actividades conviene mover a las primeras horas del día en los meses de más calor?",
  },
  extremo: {
    titulo: "Días de más calor",
    entrada: "%fecha%, un día de clase, fue de los más calurosos de 1996 a 2025 en la zona, según ERA5. La maqueta pone el sol de ese día, y aquí se lee la temperatura del aire de cada hora. ERA5 describe la zona, no la escuela: no es la temperatura de las aulas.",
    pregunta: "En un día así, ¿dónde conviene hacer el recreo y las actividades, y qué se puede preparar antes?",
  },
  lluvia: {
    titulo: "Lluvia intensa",
    entrada: "Así llovió %fecha% en la zona, según ERA5, hora a hora. En la escuela tipo, el agua baja de los techos y de las terrazas al canal, que se sale en la zona baja junto a la losa: la maqueta no simula caudal ni profundidad.",
    pregunta: "¿Coinciden los lugares donde el agua tiende a juntarse con los que se encharcan en la escuela, y qué conviene revisar ahí?",
  },
  evacuacion: {
    titulo: "Evacuación por dos rutas",
    entrada: "Dos figuras salen a la vez del mismo punto y recorren las dos rutas hipotéticas. Se ve qué tramos van al sol a la hora elegida y cuáles pasan por la zona baja después de una lluvia fuerte.",
    pregunta: PREGUNTA_RUTAS,
  },
};

const coma = (n, d = 1) => n.toFixed(d).replace(".", ",");
const horaTexto = (h) => `${Math.floor(h)}:${String(Math.round((h % 1) * 60)).padStart(2, "0")}`;
const reducido = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
const rect = (x0, y0, x1, y1, z = 0) => [[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]];

function html(nombre, attrs = {}, ...hijos) {
  const n = document.createElement(nombre);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "texto") n.textContent = v;
    else n.setAttribute(k, v);
  }
  n.append(...hijos);
  return n;
}

function mesDelDia(dia) {
  let d = dia;
  for (let m = 0; m < 12; m++) {
    if (d <= DIAS_MES[m]) return m;
    d -= DIAS_MES[m];
  }
  return 11;
}

// Un generador de números fijo, para que las gotas no salten de sitio en cada dibujo.
function azar(semilla) {
  let s = semilla >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 2 ** 32;
  };
}

function fechaLarga(iso) {
  const [a, m, d] = iso.split("-").map(Number);
  return `el ${d} de ${MESES[m - 1]} de ${a}`;
}
const mayuscula = (t) => t.charAt(0).toUpperCase() + t.slice(1);

// Los tramos de un canal como rectángulos en el suelo, de su ancho (#133).
function tramosCanal(c) {
  const w = (c.ancho ?? 1) / 2;
  return c.puntos.slice(1).map((q, i) => {
    const a = c.puntos[i];
    return a[1] === q[1]
      ? { x0: Math.min(a[0], q[0]) - w, x1: Math.max(a[0], q[0]) + w, y0: a[1] - w, y1: a[1] + w }
      : { x0: a[0] - w, x1: a[0] + w, y0: Math.min(a[1], q[1]) - w, y1: Math.max(a[1], q[1]) + w };
  });
}

// El área en planta de los techos, con sus aleros y el patio techado, en m²: se cuenta en
// cuadros de 25 cm, para no sumar dos veces donde se tocan los aleros de dos alas.
function areaDeTechos(esquema) {
  const rs = [
    ...esquema.volumenes.map((v) => ({ x0: v.x0 - v.alero, y0: v.y0 - v.alero, x1: v.x1 + v.alero, y1: v.y1 + v.alero })),
    ...esquema.cubiertas,
  ];
  const T = esquema.terreno;
  const L = 0.25;
  let n = 0;
  for (let x = T.x0 + L / 2; x < T.x1; x += L) {
    for (let y = T.y0 + L / 2; y < T.y1; y += L) {
      if (rs.some((r) => x >= r.x0 && x < r.x1 && y >= r.y0 && y < r.y1)) n++;
    }
  }
  return n * L * L;
}

// La guía de antes, durante y después, que se pide la primera vez que hace falta.
let guia = null;
let pidiendoGuia = null;
const cargarGuia = () => {
  pidiendoGuia ??= fetch(new URL("../datos/comun/guia-situaciones.json", import.meta.url))
    .then((r) => (r.ok ? r.json() : null))
    .then((g) => { guia = g; return g; })
    .catch(() => null);
  return pidiendoGuia;
};
const MOMENTOS = [["antes", "Antes"], ["durante", "Durante"], ["despues", "Después"]];

/**
 * Las situaciones de la maqueta: crear() recibe el contexto de los módulos (ctx), el esquema de
 * la escuela tipo y el punto de la escuela elegida, y devuelve panel(), ganchos() y alCambiar().
 */
export function crear({ ctx, esquema, punto }) {
  const { clima } = ctx.datos;
  const zb = esquema.agua.zona_baja;
  let jornada = null;
  let reloj = null;
  let mojado = false;
  let lecturas = {};

  // -- Calor: las horas de sol directo de cada celda, calculadas una vez por día. --

  const celdas = esquema.superficies.flatMap((sup) => {
    const lista = [];
    for (let x = sup.x0; x < sup.x1 - 1e-9; x += CELDA) {
      for (let y = sup.y0; y < sup.y1 - 1e-9; y += CELDA) {
        lista.push({ sup: sup.id, x0: x, y0: y, x1: Math.min(sup.x1, x + CELDA), y1: Math.min(sup.y1, y + CELDA) });
      }
    }
    return lista;
  });
  let cache = { dia: null, pasos: [] };
  // Para cada cuarto de hora de la jornada, si hay sol directo y qué celdas lo reciben.
  function pasosDelDia(dia) {
    if (cache.dia === dia) return cache.pasos;
    const pasos = [];
    for (let h = INICIO; h < FIN - 1e-9; h += PASO_H) {
      const sol = posicionSol({ lat: punto.lat, lon: punto.lon, huso: punto.huso, dia, hora: h + PASO_H / 2 });
      if (sol.altura <= SOL_MINIMO) {
        pasos.push({ h, sol: false, celdas: null });
        continue;
      }
      const s = sombras(esquema, sol);
      pasos.push({ h, sol: true, celdas: celdas.map((c) => !enSombra(s, (c.x0 + c.x1) / 2, (c.y0 + c.y1) / 2)) });
    }
    cache = { dia, pasos };
    return pasos;
  }
  // Horas de sol directo hasta `hora`: de cada celda y de un techo, que no tiene nada encima.
  function horasDeSol(estado) {
    const pasos = pasosDelDia(estado.dia).filter((x) => x.h + PASO_H <= estado.hora + 1e-9);
    return {
      celdas: celdas.map((_, i) => pasos.reduce((t, x) => t + (x.sol && x.celdas[i] ? PASO_H : 0), 0)),
      techo: pasos.reduce((t, x) => t + (x.sol ? PASO_H : 0), 0),
    };
  }
  const tinte = (horas) => (horas <= 0 ? 0 : 0.12 + 0.68 * Math.min(1, horas / HORAS_MAXIMAS));

  function cifraDelMes(estado) {
    const meses = clima?.calor?.por_mes?.meses;
    if (!meses) return "Todavía no hay datos del calor de la zona para esta escuela.";
    const m = mesDelDia(estado.dia);
    const fila = meses.find((x) => x.mes === m + 1);
    const { periodo } = clima.calor.por_mes;
    const umbral = `${coma(clima.calor.umbral.valor, 0)} ${clima.calor.umbral.unidad}`;
    if (!fila) return "";
    return fila.horas > 0
      ? `En ${MESES[m]}, la zona pasó de ${umbral} unas ${coma(fila.horas)} horas en horario de clase, de promedio en ${periodo[0]}–${periodo[1]} (ERA5, celda de unos 28 km: la zona, no la escuela).`
      : `En ${MESES[m]}, la zona no pasó de ${umbral} en horario de clase, de promedio en ${periodo[0]}–${periodo[1]} (ERA5, celda de unos 28 km: la zona, no la escuela).`;
  }

  // -- Lluvia: el episodio y la hora del estado, como el escenario del recorrido (#68). --

  const episodios = clima?.episodios?.lista ?? [];
  const indice = (estado) => Math.min(episodios.length - 1, Math.max(0, estado.episodio ?? 0));
  const horaLluvia = (estado) => Math.min(23, Math.max(0, estado.horaEpisodio ?? 0));
  function lluviaDe(estado) {
    const e = episodios[indice(estado)];
    const h = horaLluvia(estado);
    return { e, h, mm: e.lluvia[h], acumulado: e.lluvia.slice(0, h + 1).reduce((a, b) => a + b, 0) };
  }

  // -- Días de más calor (#139): el día elegido y la temperatura de su hora en punto, que en
  // la lista es la posición de la hora menos uno. --

  const diasCalor = clima?.dias_calor?.lista ?? [];
  const indiceCalor = (estado) => Math.min(diasCalor.length - 1, Math.max(0, estado.diaCalor ?? 0));
  const temperaturaA = (d, hora) => d.temperatura[Math.min(23, Math.max(0, Math.floor(hora) - 1))];
  const conJornada = (escenario) => escenario === "calor" || escenario === "extremo";
  const area = areaDeTechos(esquema);

  // -- Los relojes: la jornada y la lluvia avanzan solos, y se paran al cambiar de situación. --

  function parar() {
    clearInterval(jornada);
    clearInterval(reloj);
    jornada = null;
    reloj = null;
    pintarBotones(ctx.estado);
  }
  function recorrerJornada() {
    if (jornada) return parar();
    if (ctx.estado.hora >= FIN) ctx.cambiar({ hora: INICIO });
    jornada = setInterval(() => {
      const h = ctx.estado.hora + PASO_H;
      if (h > FIN) return parar();
      ctx.cambiar({ hora: h });
    }, PASO_JORNADA_MS);
    pintarBotones(ctx.estado);
  }
  function reproducirLluvia() {
    if (reloj) return parar();
    if (horaLluvia(ctx.estado) >= 23) ctx.cambiar({ horaEpisodio: 0 });
    reloj = setInterval(() => {
      const h = horaLluvia(ctx.estado) + 1;
      if (h > 23) return parar();
      ctx.cambiar({ horaEpisodio: h });
    }, PASO_LLUVIA_MS);
    pintarBotones(ctx.estado);
  }

  function pintarBotones(estado) {
    const b = lecturas.boton;
    if (!b) return;
    const corriendo = conJornada(estado.escenario) ? jornada : reloj;
    b.textContent = corriendo ? "Pausa" : b.dataset.texto;
    b.disabled = reducido();
    b.title = reducido() ? "La reproducción automática está desactivada con el movimiento reducido." : "";
  }

  // -- El panel de cada situación, en la columna lateral. --

  function panel(escenario) {
    lecturas = {};
    const t = TEXTOS[escenario];
    const partes = [html("p", { class: "escenario-entrada", texto: t.entrada })];

    if (escenario === "calor") {
      const boton = html("button", { type: "button", class: "boton", "data-texto": "Recorrer la jornada", texto: "Recorrer la jornada" });
      boton.addEventListener("click", recorrerJornada);
      lecturas = { boton, lectura: html("p", { class: "rotulo", "aria-live": "polite" }), cifra: html("p", { class: "nota" }) };
      partes.push(
        html("div", { class: "escala-sol", "aria-hidden": "true" },
          html("span", { texto: "0 h" }), html("span", { class: "escala-barra" }), html("span", { texto: `${HORAS_MAXIMAS} h o más` })),
        html("p", { class: "nota", texto: "Horas de sol directo desde las 7:00." }),
        html("div", { class: "escenario-acciones" }, boton), lecturas.lectura, lecturas.cifra);
    } else if (escenario === "extremo") {
      if (!diasCalor.length) {
        partes.splice(0, 1, html("p", { class: "hueco", texto: "Todavía no hay días de más calor para esta escuela." }));
      } else {
        const selector = html("select", { id: "escenario-dia-calor" });
        diasCalor.forEach((d, i) => selector.add(new Option(`${fechaLarga(d.fecha).slice(3)}: ${coma(d.media)} °C de media en clase`, String(i))));
        selector.addEventListener("change", () => {
          const i = Number(selector.value);
          ctx.cambiar({ diaCalor: i, dia: diaDelAnio(diasCalor[i].fecha), hora: INICIO, capa: "calor" });
        });
        const boton = html("button", { type: "button", class: "boton", "data-texto": "Recorrer la jornada", texto: "Recorrer la jornada" });
        boton.addEventListener("click", recorrerJornada);
        lecturas = { boton, selector, entrada: partes[0], lectura: html("p", { class: "rotulo", "aria-live": "polite" }) };
        partes.push(
          html("div", { class: "campo" }, html("label", { class: "rotulo", for: "escenario-dia-calor", texto: "Día" }), selector),
          html("div", { class: "escala-sol", "aria-hidden": "true" },
            html("span", { texto: "0 h" }), html("span", { class: "escala-barra" }), html("span", { texto: `${HORAS_MAXIMAS} h o más` })),
          html("p", { class: "nota", texto: "Horas de sol directo desde las 7:00, con el sol de ese día." }),
          html("div", { class: "escenario-acciones" }, boton), lecturas.lectura,
          html("p", { class: "nota", texto: "Lo que el equipo ha visto en la escuela: lo más caliente es el patio techado al mediodía, la planta alta bajo la lámina y las terrazas sin sombra." }));
      }
    } else if (escenario === "lluvia") {
      if (!episodios.length) {
        partes.splice(0, 1, html("p", { class: "hueco", texto: "Todavía no hay episodios de lluvia para esta escuela." }));
      } else {
        const selector = html("select", { id: "escenario-episodio" });
        episodios.forEach((e, i) => selector.add(new Option(`${fechaLarga(e.fecha).slice(3)}: ${coma(e.lluvia_total)} ${clima.episodios.unidades.lluvia}`, String(i))));
        selector.addEventListener("change", () => ctx.cambiar({ episodio: Number(selector.value), horaEpisodio: 0, capa: "agua" }));
        const hora = html("input", { type: "range", id: "escenario-hora", min: 0, max: 23, step: 1 });
        hora.addEventListener("input", () => ctx.cambiar({ horaEpisodio: Number(hora.value) }));
        const boton = html("button", { type: "button", class: "boton", "data-texto": "Reproducir", texto: "Reproducir" });
        boton.addEventListener("click", reproducirLluvia);
        lecturas = { boton, selector, hora, entrada: partes[0], lectura: html("p", { class: "rotulo", "aria-live": "polite" }), volumen: html("p", { class: "nota" }) };
        partes.push(
          html("div", { class: "campo" }, html("label", { class: "rotulo", for: "escenario-episodio", texto: "Episodio" }), selector),
          html("div", { class: "campo" }, html("label", { class: "rotulo", for: "escenario-hora", texto: "Hora de la lluvia" }), hora),
          html("div", { class: "escenario-acciones" }, boton), lecturas.lectura, lecturas.volumen,
          html("p", { class: "nota", texto: "El volumen es el área de los techos en planta por los milímetros de la hora: no es un caudal ni una profundidad. Que el canal se llene y solo se cruce por la losa es lo que el equipo ha visto cuando llueve fuerte." }));
      }
    } else {
      const caja = html("input", { type: "checkbox", id: "escenario-mojado" });
      caja.checked = mojado;
      caja.addEventListener("change", () => {
        mojado = caja.checked;
        lecturas.redibujar?.();
      });
      lecturas = { caja };
      partes.push(
        html("label", { class: "escenario-opcion" }, caja, html("span", { texto: "Después de una lluvia fuerte" })),
        html("ul", { class: "escenario-claves" },
          html("li", {}, html("span", { class: "muestra-tramo tramo-sol", "aria-hidden": "true" }), "Tramo al sol a la hora elegida"),
          html("li", {}, html("span", { class: "muestra-tramo tramo-mojado", "aria-hidden": "true" }), "Tramo por la zona baja, después de la lluvia")),
        html("p", { class: "maqueta-frase", texto: FRASE_RUTAS }));
    }
    partes.push(html("p", { class: "maqueta-pregunta" },
      html("span", { class: "rotulo", texto: "Para conversar" }), html("span", { texto: t.pregunta })));
    // De qué situación es este panel: pintarPanel no pinta uno que ya no es el actual.
    lecturas.escenario = escenario;
    // La guía de antes, durante y después: la de calor vale para las dos situaciones de calor.
    lecturas.guia = { caja: html("section", { class: "escenario-guia", "aria-label": "Guía para preparar" }), situacion: conJornada(escenario) ? "calor" : escenario };
    partes.push(lecturas.guia.caja);
    cargarGuia().then((g) => { if (g && lecturas.guia) pintarGuia(ctx.estado); });
    return partes;
  }

  // La guía en el registro elegido: una frase por momento, y la frase fija del plan del centro.
  function pintarGuia(estado) {
    const { caja, situacion } = lecturas.guia;
    const textos = guia?.situaciones?.[situacion]?.[estado.registro] ?? guia?.situaciones?.[situacion]?.docente;
    if (!textos) return;
    caja.replaceChildren(
      html("h3", { class: "rotulo", texto: guia.titulo }),
      html("dl", { class: "escenario-momentos" }, ...MOMENTOS.flatMap(([k, rotulo]) => [
        html("dt", { texto: rotulo }), html("dd", { texto: textos[k].texto })])),
      html("p", { class: "maqueta-frase", texto: guia.cierre }));
  }

  // Las lecturas del panel, que cambian con el estado. Mientras se monta el panel de otra
  // situación, las lecturas son las del anterior y no se tocan: ponerEscenario() vuelve a llamar
  // a pintarPanel() cuando el nuevo está montado (PR #140).
  function pintarPanel(estado) {
    if (lecturas.escenario !== estado.escenario) return;
    if (estado.escenario === "calor" && lecturas.lectura) {
      const { celdas: hs } = horasDeSol(estado);
      const patio = hs.filter((_, i) => celdas[i].sup === "patio");
      lecturas.lectura.textContent = estado.hora <= INICIO
        ? "A las 7:00 empieza la jornada: todavía no se acumula sol."
        : `A las ${horaTexto(Math.min(estado.hora, FIN))}, el patio lleva de ${coma(Math.min(...patio))} a ${coma(Math.max(...patio))} horas de sol directo desde las 7:00.`;
      lecturas.cifra.textContent = cifraDelMes(estado);
    }
    if (estado.escenario === "lluvia" && lecturas.lectura) {
      const { e, h, mm, acumulado } = lluviaDe(estado);
      const u = clima.episodios.unidades.lluvia;
      lecturas.selector.value = String(indice(estado));
      lecturas.hora.value = String(h);
      lecturas.hora.setAttribute("aria-valuetext", `hasta las ${h + 1}:00`);
      lecturas.entrada.textContent = TEXTOS.lluvia.entrada.replace("%fecha%", fechaLarga(e.fecha));
      lecturas.lectura.textContent = `Hasta las ${h + 1}:00: ${coma(mm)} ${u} en esa hora; ${coma(acumulado)} ${u} desde las 0:00.`;
      lecturas.volumen.textContent = `Sobre los ${Math.round(area)} m² de techos de la escuela tipo, esa hora son unos ${coma(area * mm / 1000)} m³ de agua, y ${coma(area * acumulado / 1000)} m³ desde las 0:00, que bajan a las terrazas y al canal.`;
    }
    if (estado.escenario === "extremo" && lecturas.lectura) {
      const d = diasCalor[indiceCalor(estado)];
      const umbral = clima.dias_calor.umbral.valor;
      const t = temperaturaA(d, estado.hora);
      lecturas.selector.value = String(indiceCalor(estado));
      lecturas.entrada.textContent = TEXTOS.extremo.entrada.replace("%fecha%", mayuscula(fechaLarga(d.fecha)));
      const horas = d.horas_sobre === 0
        ? `no pasó de ${umbral} °C en ninguna de sus horas de clase`
        : `pasó de ${umbral} °C en ${d.horas_sobre} de sus 10 horas de clase`;
      lecturas.lectura.textContent = `A las ${Math.floor(estado.hora)}:00, la zona estaba a ${coma(t)} °C${t > umbral ? `, por encima de ${umbral} °C` : ""}. Ese día ${horas}.`;
    }
    if (lecturas.guia && guia) pintarGuia(estado);
    pintarBotones(estado);
  }

  // -- Lo que se dibuja en la maqueta. --

  function ganchos(escenario, estado, { sol, s }) {
    if (conJornada(escenario)) {
      const { celdas: hs, techo } = horasDeSol(estado);
      const d = escenario === "extremo" ? diasCalor[indiceCalor(estado)] : null;
      return {
        texto: d
          ? `Situación: días de más calor, ${fechaLarga(d.fecha)}; a las ${Math.floor(estado.hora)}:00, la zona estaba a ${coma(temperaturaA(d, estado.hora))} °C, y se tiñen las horas de sol directo desde las 7:00.`
          : `Situación: calor en la jornada; a las ${horaTexto(estado.hora)}, horas de sol directo desde las 7:00.`,
        suelo(g) {
          celdas.forEach((c, i) => {
            const o = tinte(hs[i]);
            if (o > 0) el("polygon", { points: puntos(rect(c.x0, c.y0, c.x1, c.y1)), class: "celda-sol", style: `fill-opacity:${o.toFixed(2)}` }, g);
          });
        },
        techo(g, v) {
          const o = tinte(techo);
          if (o > 0) el("polygon", { points: puntos(rect(v.x0, v.y0, v.x1, v.y1, v.z + 0.01)), class: "celda-sol", style: `fill-opacity:${(o * 0.85).toFixed(2)}` }, g);
        },
      };
    }

    if (escenario === "lluvia") {
      if (!episodios.length) return null;
      const { mm, acumulado } = lluviaDe(estado);
      const T = esquema.terreno;
      return {
        texto: `Situación: lluvia intensa; ${coma(mm)} mm en la hora, ${coma(acumulado)} mm desde las 0:00.`,
        suelo(g) {
          // El suelo mojado se oscurece, y la zona baja se marca más cuanto más ha llovido: es
          // dónde tiende a juntarse el agua, no una profundidad.
          el("polygon", { points: puntos(rect(T.x0, T.y0, T.x1, T.y1)), class: "mojado", style: `fill-opacity:${Math.min(0.35, acumulado / 150).toFixed(2)}` }, g);
          if (zb) el("polygon", { points: puntos(rect(zb.x0, zb.y0, zb.x1, zb.y1)), class: "charco", style: `fill-opacity:${Math.min(0.7, 0.1 + acumulado / 120).toFixed(2)}` }, g);
          // El canal, más lleno cuanto más llueve en la hora: lo que el equipo ha visto, no
          // una profundidad (#139).
          for (const c of esquema.agua.canales ?? []) {
            if (c.cubierto) continue;
            for (const r of tramosCanal(c)) {
              el("polygon", { points: puntos(rect(r.x0, r.y0, r.x1, r.y1)), class: "canal-lleno", style: `fill-opacity:${Math.min(0.85, 0.2 + mm / 8).toFixed(2)}` }, g);
            }
          }
        },
        encima(g) {
          const svg = g.ownerSVGElement;
          // Con más lluvia, el agua corre más rápido por las líneas de flujo.
          svg?.style.setProperty("--vel-agua", `${(1.6 / (1 + mm / 4)).toFixed(2)}s`);
          const n = Math.min(GOTAS_MAXIMAS, Math.round(mm * GOTAS_POR_MM));
          const r = azar(7);
          const [x0] = p(T.x0, T.y1);
          const [x1] = p(T.x1, T.y0);
          const [, ya] = p(T.x1, T.y1, 12);
          const [, yb] = p(T.x0, T.y0);
          for (let i = 0; i < n; i++) {
            const x = x0 + r() * (x1 - x0);
            const y = ya + r() * (yb - ya);
            el("line", { x1: x.toFixed(1), y1: y.toFixed(1), x2: (x - 0.5).toFixed(1), y2: (y + 2.2).toFixed(1),
              class: "gota", style: `animation-delay:-${(r() * 0.9).toFixed(2)}s` }, g);
          }
        },
      };
    }

    // Evacuación: los tramos de cada ruta y las figuras que la recorren.
    const conSol = sol.altura > SOL_MINIMO;
    const dentro = (x, y) => zb && x >= zb.x0 && x <= zb.x1 && y >= zb.y0 && y <= zb.y1;
    return {
      texto: `Situación: evacuación por dos rutas hipotéticas${mojado ? ", después de una lluvia fuerte" : ""}.`,
      suelo(g) {
        if (mojado && zb) el("polygon", { points: puntos(rect(zb.x0, zb.y0, zb.x1, zb.y1)), class: "charco", style: "fill-opacity:0.55" }, g);
      },
      encima(g) {
        for (const ruta of esquema.rutas ?? []) {
          // Cada medio metro, si ese tramo va al sol o por la zona baja mojada.
          const pts = ruta.puntos;
          for (let k = 1; k < pts.length; k++) {
            const [a, b] = [pts[k - 1], pts[k]];
            const n = Math.max(1, Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]) / 0.5));
            for (let i = 0; i < n; i++) {
              const t0 = i / n;
              const t1 = (i + 1) / n;
              const xm = a[0] + (b[0] - a[0]) * (t0 + t1) / 2;
              const ym = a[1] + (b[1] - a[1]) * (t0 + t1) / 2;
              const clase = mojado && dentro(xm, ym) ? "tramo-mojado" : conSol && !enSombra(s, xm, ym) ? "tramo-sol" : null;
              if (!clase) continue;
              el("polyline", { points: puntos([[a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0, 0], [a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1, 0]]), class: clase }, g);
            }
          }
          // La figura: va a paso de persona, acelerado, y vuelve a salir al llegar.
          const largo = pts.slice(1).reduce((t, q, i) => t + Math.hypot(q[0] - pts[i][0], q[1] - pts[i][1]), 0);
          const camino = pts.map(([x, y], i) => `${i ? "L" : "M"}${p(x, y, 0.9).map((v) => v.toFixed(2)).join(" ")}`).join("");
          const [sx, sy] = p(pts[0][0], pts[0][1], 0.9);
          const figura = el("circle", { r: 0.9, class: `caminante caminante-${ruta.id}`,
            cx: reducido() ? sx.toFixed(2) : 0, cy: reducido() ? sy.toFixed(2) : 0 }, g);
          if (!reducido()) {
            el("animateMotion", { path: camino, dur: `${(largo / PASO_M_S / ACELERA).toFixed(1)}s`, repeatCount: "indefinite" }, figura);
          }
        }
      },
    };
  }

  function alCambiar(estado, cambiadas) {
    // Fuera de la situación, o fuera de la maqueta, los relojes se paran.
    if (cambiadas.includes("escenario") || cambiadas.includes("vista")) {
      if ((jornada && !conJornada(estado.escenario)) || (reloj && estado.escenario !== "lluvia") || estado.vista !== "maqueta") parar();
    }
    pintarPanel(estado);
  }

  document.addEventListener("sarcae:pestana", (e) => { if (e.detail.id !== "explorar") parar(); });
  matchMedia("(prefers-reduced-motion: reduce)").addEventListener("change", () => {
    if (reducido()) parar();
    lecturas.redibujar?.();
  });

  return {
    panel(escenario, redibujar) {
      const partes = panel(escenario);
      lecturas.redibujar = redibujar;
      return partes;
    },
    pintarPanel,
    ganchos,
    alCambiar,
    parar,
  };
}

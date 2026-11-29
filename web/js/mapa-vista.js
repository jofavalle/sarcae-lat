// El mapa del entorno de la escuela, en 2D y en 3D, con MapLibre GL JS 6.20.0 (orden #66).
// Lo carga ./mapa.js con import() solo cuando se elige 2D o 3D, y este módulo carga a su vez
// MapLibre y las capas de la escuela (ADR-001): nada de esto entra en la primera pantalla.
//
// - 2D: el relieve sombreado, la capa del estado (cobertura, calor o agua) y la planta de los
//   edificios, desde arriba.
// - 3D: el terreno de NASADEM y los edificios en volumen, con la luz del sol de la hora elegida.
// Sin mapa base de terceros ni texto dentro del lienzo: la leyenda, la tabla del calor y la
// alternativa en texto van en HTML. Sin WebGL2 se ven un aviso y la alternativa en texto.
// Su CSS es estilo/mapa.css.

import { posicionSol } from "./sol.js";
import { PEDIDO } from "./mapa.js";
import {
  FALTA, GRUPOS, ROTULO_CALOR, atribucion, atribucionCobertura, coma, edificioDeLaEscuela, estilo,
  fuentesCobertura, limitesDelMapa, luz, mezclar, rampa, resumenCalor, visibles,
} from "./mapa-capas.js";

const VENDOR = new URL("../vendor/maplibre-gl-6.20.0/", import.meta.url);
const PESO = "unos 470 KB";
const INCLINACION_3D = 55;
// Cuánto deja inclinar el 3D: hasta 80°, casi a ras del suelo. Con 60°, el tope de MapLibre
// por defecto, la vista no bajaba lo bastante para mirar los volúmenes de lado.
const INCLINACION_MAX_3D = 80;
const RUMBO_3D = -25;
// Cuánto gira la vista cada pulsación de los botones de girar.
const PASO_GIRO = 45;
const COMO_GIRAR = "Para girar el mapa 3D, usa los botones de girar, arriba a la derecha, o arrastra con el botón derecho del ratón, o con Ctrl pulsado; arrastrar hacia arriba o hacia abajo lo inclina. En pantalla táctil, con dos dedos; con el teclado, con Mayús y las flechas.";
// Lo que enseña cada vista al abrirse: unos 450 m alrededor de la escuela.
const RADIO_M = 450;
const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
  "septiembre", "octubre", "noviembre", "diciembre"];

// Los textos de los controles de MapLibre, en español.
const LOCALE = {
  "AttributionControl.ToggleAttribution": "Mostrar u ocultar las fuentes",
  "Map.Title": "Mapa del entorno de la escuela. Lo que enseña está también en «El mapa, en texto».",
  "NavigationControl.ResetBearing": "Arrastrar para girar el mapa; pulsar para orientarlo al norte",
  "NavigationControl.ZoomIn": "Acercar",
  "NavigationControl.ZoomOut": "Alejar",
  "ScaleControl.Meters": "m",
  "ScaleControl.Kilometers": "km",
};

const reducido = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

function html(nombre, attrs = {}, ...hijos) {
  const n = document.createElement(nombre);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "texto") n.textContent = v;
    else if (v !== false && v !== null && v !== undefined) n.setAttribute(k, v === true ? "" : v);
  }
  n.append(...hijos.filter((h) => h !== null && h !== undefined));
  return n;
}

const fechaLarga = (iso) => {
  const [a, m, d] = iso.split("-").map(Number);
  return `${d} de ${MESES[m - 1]} de ${a}`;
};
const entero = (n) => Number(n).toLocaleString("es");
const horaTexto = (h) => `${Math.floor(h)}:${String(Math.round((h % 1) * 60)).padStart(2, "0")}`;

// Los datos

async function leer(url, tipo = "json") {
  try {
    const r = await fetch(url);
    if (!r.ok) return null;
    if (tipo === "json") return await r.json();
    const blob = await r.blob();
    return blob.type.startsWith("image/") ? blob : null;
  } catch {
    return null;
  }
}

const esColeccion = (d) => d?.type === "FeatureCollection" && Array.isArray(d.features) && d.features.length > 0;

async function cargarCapas(slug) {
  const base = new URL(`../datos/${slug}/`, import.meta.url);
  const [relieve, edificios, calorGeojson, capas, agua, cobertura] = await Promise.all([
    leer(new URL("relieve/relieve.json", base)),
    leer(new URL("edificios.geojson", base)),
    leer(new URL("calor.geojson", base)),
    leer(new URL("capas.json", base)),
    leer(new URL("agua.geojson", base)),
    leer(new URL("cobertura.png", base), "blob"),
  ]);
  const datos = {
    relieve: Array.isArray(relieve?.bounds) && Number.isInteger(relieve.minzoom) ? relieve : null,
    edificios: esColeccion(edificios) ? edificios : null,
    calorGeojson: esColeccion(calorGeojson) ? calorGeojson : null,
    capas: Array.isArray(capas?.cobertura?.esquinas) ? capas : null,
    agua: esColeccion(agua) ? agua : null,
  };
  const urls = {
    relieve: `${base.href}relieve/{z}/{x}/{y}.png`,
    cobertura: cobertura && datos.capas ? new URL("cobertura.png", base).href : null,
  };
  return { datos, urls, cobertura: urls.cobertura ? cobertura : null };
}

// Las clases de la cobertura que hay en la imagen, con su parte, de más a menos. capas.json
// lista todas las de la paleta de WorldCover, y la leyenda solo enseña las presentes.
async function clasesPresentes(blob, clases) {
  try {
    const imagen = await createImageBitmap(blob, { colorSpaceConversion: "none", premultiplyAlpha: "none" });
    const lienzo = Object.assign(document.createElement("canvas"), { width: imagen.width, height: imagen.height });
    const c2d = lienzo.getContext("2d", { willReadFrequently: true });
    c2d.drawImage(imagen, 0, 0);
    const px = c2d.getImageData(0, 0, imagen.width, imagen.height).data;
    const rgb = clases.map((c) => [1, 3, 5].map((i) => parseInt(c.color.slice(i, i + 2), 16)));
    const cuenta = new Array(clases.length).fill(0);
    for (let i = 0; i < px.length; i += 4) {
      let mejor = -1;
      let distancia = 24;
      rgb.forEach(([r, g, b], k) => {
        const d = Math.abs(px[i] - r) + Math.abs(px[i + 1] - g) + Math.abs(px[i + 2] - b);
        if (d < distancia) { distancia = d; mejor = k; }
      });
      if (mejor >= 0) cuenta[mejor]++;
    }
    const total = px.length / 4;
    return clases.map((c, k) => ({ ...c, parte: cuenta[k] / total }))
      .filter((c) => c.parte > 0).sort((a, b) => b.parte - a.parte);
  } catch (error) {
    console.warn("No se pudo leer la cobertura:", error);
    return clases.map((c) => ({ ...c, parte: null }));
  }
}

function colores() {
  const css = getComputedStyle(document.documentElement);
  const c = (v) => css.getPropertyValue(v).trim();
  return {
    fondo: c("--fondo-escena"),
    suelo: c("--suelo"),
    texto: c("--texto"),
    texto2: c("--texto-2"),
    agua: c("--agua"),
    calorToken: c("--calor"),
    // El neutro de la escala del calor: un gris oscuro, entre el muro oscuro y el fondo.
    neutro: mezclar(c("--muro-oscuro"), c("--fondo-escena"), 0.55),
    sombra: c("--sombra-mapa"),
    muro: c("--muro-claro"),
    muroSupuesto: c("--muro-oscuro"),
    accion: c("--accion"),
  };
}

function hayWebgl2() {
  try {
    const gl = document.createElement("canvas").getContext("webgl2");
    gl?.getExtension("WEBGL_lose_context")?.loseContext();
    return !!gl;
  } catch {
    return false;
  }
}

function cargarCss() {
  if (document.querySelector("link[data-maplibre]")) return;
  document.head.append(html("link", { rel: "stylesheet", href: new URL("maplibre-gl.css", VENDOR).href, "data-maplibre": true }));
}

// El punto de la escuela: el de su escuela.json o el de escuelas.json.
function puntoDe(ctx, limites) {
  const fila = ctx.datos.escuelas?.escuelas?.find((e) => e.slug === ctx.estado.escuela);
  for (const f of [ctx.datos.escuela, fila]) {
    if (f && Number.isFinite(f.lat) && Number.isFinite(f.lon)) return { lat: f.lat, lon: f.lon, nombre: f.nombre ?? "la escuela" };
  }
  if (!limites) return null;
  return { lon: (limites[0] + limites[2]) / 2, lat: (limites[1] + limites[3]) / 2, nombre: "la escuela" };
}

function cajaAlrededor(p, radio) {
  const dLat = radio / 110540;
  const dLon = radio / (111320 * Math.cos((p.lat * Math.PI) / 180));
  return [[p.lon - dLon, p.lat - dLat], [p.lon + dLon, p.lat + dLat]];
}

// La bandera de la escuela, en SVG: el asta en el color del texto y el paño en el de acento.
function banderaEscuela() {
  const caja = html("div", { class: "marca-escuela", "aria-hidden": "true" });
  caja.innerHTML = '<svg viewBox="0 0 24 42" width="24" height="42"><line class="asta" x1="5" y1="3" x2="5" y2="40"/><path class="pano" d="M6 4 21 9.5 6 15Z"/><circle class="pie" cx="5" cy="40" r="2"/></svg>';
  return caja;
}

// Los botones de girar, bajo los de MapLibre: cada pulsación gira la vista PASO_GIRO grados
// alrededor de su centro. Sin ellos, girar pedía el botón derecho o Ctrl, que no se adivinan,
// y en un panel táctil sin ratón no había manera. Solo se ven en 3D: en 2D el mapa no gira.
function controlGiro(mapa, color) {
  // Una flecha en arco de tres cuartos de vuelta, con la punta hacia arriba. El rumbo de
  // MapLibre crece cuando el mapa gira en contra del reloj en la pantalla.
  const SENTIDOS = {
    contrario: { texto: "en contra de las agujas del reloj", d: "M10 4.5A5.5 5.5 0 1 0 15.5 10M13.5 10.5 15.5 8.5 17.5 10.5" },
    reloj: { texto: "en el sentido de las agujas del reloj", d: "M10 4.5A5.5 5.5 0 1 1 4.5 10M2.5 10.5 4.5 8.5 6.5 10.5" },
  };
  const boton = (sentido, paso) => {
    const titulo = `Girar el mapa ${PASO_GIRO}° ${SENTIDOS[sentido].texto}`;
    const b = html("button", { type: "button", class: "mapa-girar", title: titulo, "aria-label": titulo });
    // La flecha, oscura sobre la caja blanca de MapLibre como sus iconos, en el color de
    // --fondo-escena, y sin CSS propio, para no pesar en la primera pantalla: la clase de los
    // iconos de MapLibre la estira a los 29 px del botón, y el viewBox de 29 la deja centrada.
    b.innerHTML = `<svg class="maplibregl-ctrl-icon" viewBox="-4.5 -4.5 29 29" fill="none" stroke="${color}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="${SENTIDOS[sentido].d}"/></svg>`;
    b.addEventListener("click", () => {
      const bearing = mapa.getBearing() + paso;
      if (reducido()) mapa.jumpTo({ bearing });
      else mapa.easeTo({ bearing, duration: 400 });
    });
    return b;
  };
  const caja = html("div", { class: "maplibregl-ctrl maplibregl-ctrl-group mapa-giro" },
    boton("contrario", PASO_GIRO), boton("reloj", -PASO_GIRO));
  return { caja, onAdd: () => caja, onRemove: () => caja.remove() };
}

// La leyenda y el texto

const muestra = (clase, color) => html("span", { class: `muestra ${clase}`, style: color ? `--muestra: ${color}` : null, "aria-hidden": "true" });
const clave = (m, texto) => html("li", {}, m, html("span", { texto }));

// El edificio de la escuela (#127): el que contiene su punto o el más cercano, que no es todo
// el predio.
const textoEscuela = (e) => (e.como === "contiene"
  ? "Edificio en el punto de la escuela (aproximado: no marca todo el predio)"
  : `Edificio grande más cercano al punto de la escuela, a ${entero(Math.round(e.distancia))} m (aproximado: no marca todo el predio)`);

function claveEdificios(datos, c) {
  if (!datos.edificios) return [html("li", { class: "falta", texto: FALTA.edificios })];
  const supuestos = datos.edificios.features.filter((f) => f.properties?.altura_supuesta).length;
  const lista = [clave(muestra("muestra-relleno", c.muro), supuestos ? "Edificio con altura estimada" : "Edificio")];
  if (supuestos) lista.push(clave(muestra("muestra-relleno", c.muroSupuesto), "Edificio sin dato de altura, dibujado con 3,0 m"));
  if (datos.enEscuela) lista.unshift(clave(muestra("muestra-relleno", c.accion), textoEscuela(datos.enEscuela)));
  lista.push(clave(muestra("muestra-aro", c.accion), "Aro y bandera de la escuela, en su punto"));
  return lista;
}

function tablaCalor(calor, landsat) {
  const hora = landsat?.hora_local ? `, hacia las ${landsat.hora_local} hora local` : "";
  const escuela = calor.escuela === null ? "la escuela no cae en ningún cuadro"
    : calor.escuela.t === null ? "sin dato: menos de 3 escenas" : `${coma(calor.escuela.t)} °C`;
  const fila = (nombre, valor) => html("tr", {}, html("th", { scope: "row", texto: nombre }), html("td", { class: "num", texto: valor }));
  return html("table", { class: "tabla tabla-calor" },
    html("caption", { class: "visualmente-oculto", texto: `${ROTULO_CALOR}: los cuadros de 100 m del entorno${hora}` }),
    html("thead", {}, html("tr", {}, html("th", { scope: "col", texto: "Cuadros de 100 m" }), html("th", { scope: "col", class: "num", texto: "Superficie" }))),
    html("tbody", {},
      fila("Mínimo", `${coma(calor.min)} °C`),
      fila("Mediana", `${coma(calor.mediana)} °C`),
      fila("Máximo", `${coma(calor.max)} °C`),
      fila("Cuadro de la escuela", escuela)));
}

function leyenda({ capa, vista, datos, calor, cobertura, c, estado }) {
  const titulo = html("h2", { class: "mapa-titulo" });
  const claves = html("ul", { class: "mapa-claves" });
  // En 3D, cómo se gira, justo debajo de las claves: arrastrar con el botón izquierdo solo
  // desplaza, y los demás gestos no se adivinan.
  const partes = [titulo, claves, vista === "3d" ? html("p", { class: "nota", texto: COMO_GIRAR }) : null].filter(Boolean);
  const limite = (texto) => texto && partes.push(html("p", { class: "mapa-limite", texto }));

  if (capa === "calor") {
    titulo.textContent = ROTULO_CALOR;
    if (!calor) {
      claves.append(html("li", { class: "falta", texto: FALTA.calor }));
    } else {
      calor.clases.forEach((k, i) => claves.append(clave(muestra("muestra-relleno", c.calor[i]),
        k.desde === k.hastaVisible ? `${coma(k.desde)} °C` : `de ${coma(k.desde)} a ${coma(k.hastaVisible)} °C`)));
      if (calor.sinDato) claves.append(clave(muestra("muestra-sin-dato"), `Sin dato: menos de 3 escenas (${entero(calor.sinDato)} cuadros)`));
      claves.append(clave(muestra("muestra-escuela"), "Cuadro de la escuela"));
      partes.push(tablaCalor(calor, datos.capas?.landsat));
      limite(datos.calorGeojson.metadatos?.limite);
    }
  } else if (capa === "agua") {
    titulo.textContent = "Por dónde tiende a correr el agua y dónde tiende a juntarse";
    if (!datos.agua) {
      claves.append(html("li", { class: "falta", texto: FALTA.agua }));
    } else {
      claves.append(clave(muestra("muestra-linea", c.agua), "Escorrentía: más gruesa donde se junta el agua de más terreno"),
        clave(muestra("muestra-punto", c.agua), "Punto bajo: donde el agua tiende a juntarse"));
      limite(datos.agua.metadatos?.limite);
    }
  } else {
    titulo.textContent = "Relieve y cobertura del suelo";
    if (!cobertura) claves.append(html("li", { class: "falta", texto: FALTA.cobertura }));
    else for (const k of cobertura) claves.append(clave(muestra("muestra-relleno", k.color), k.nombre));
    if (vista === "3d") {
      const sol = estado.sol;
      partes.push(html("p", { class: "nota", texto: sol.altura > 0
        ? `La luz sobre los volúmenes es la del sol a las ${horaTexto(estado.hora)}, a ${Math.round(sol.altura)}° de altura. Las sombras que proyectan se ven en la maqueta genérica.`
        : `A las ${horaTexto(estado.hora)} el sol está bajo el horizonte: los volúmenes se ven con una luz baja.` }));
    }
  }
  if (!datos.relieve) claves.append(html("li", { class: "falta", texto: FALTA.relieve }));
  claves.append(...claveEdificios(datos, c), clave(muestra("muestra-escuela-punto"), `Punto de ${datos.nombre}`));
  if (capa !== "calor" && capa !== "agua" && datos.edificios) limite(datos.edificios.metadatos?.limite);
  return partes;
}

function textoAlternativo({ datos, calor, cobertura, punto }) {
  const dl = html("dl", { class: "mapa-texto-lista" });
  const entrada = (dt, ...dd) => dl.append(html("div", {}, html("dt", { texto: dt }), ...dd.filter(Boolean).map((t) => html("dd", { texto: t }))));
  entrada("Dónde", `${punto.nombre}, en ${coma(punto.lat, 5)}; ${coma(punto.lon, 5)}. En el mapa, el círculo de borde claro.`);

  const r = datos.relieve;
  if (!r) entrada("Relieve", FALTA.relieve);
  else {
    const recorte = r.elevacion_recorte_m
      ? `El recorte${r.lado_km ? `, de ${coma(r.lado_km, r.lado_km % 1 ? 1 : 0)} km de lado,` : ""} va de ${entero(r.elevacion_recorte_m.min)} a ${entero(r.elevacion_recorte_m.max)} m.` : null;
    entrada("Relieve", `La escuela está a ${coma(r.altitud_escuela_m)} m de altitud.`, recorte, "El mapa no deja salir del recorte.");
  }

  const ed = datos.edificios;
  if (!ed) entrada("Edificios", FALTA.edificios);
  else {
    const alturas = ed.features.map((f) => f.properties?.altura).filter(Number.isFinite);
    const supuestos = ed.features.filter((f) => f.properties?.altura_supuesta).length;
    entrada("Edificios",
      `${entero(ed.features.length)} contornos de edificios${supuestos ? `, ${entero(supuestos)} de ellos sin dato de altura y dibujados con 3,0 m` : ""}.`,
      alturas.length ? `Las alturas van de ${coma(Math.min(...alturas))} a ${coma(Math.max(...alturas))} m.` : null,
      datos.enEscuela ? `En el color de acento: ${textoEscuela(datos.enEscuela).charAt(0).toLowerCase()}${textoEscuela(datos.enEscuela).slice(1)}. Lo rodea un aro, y una bandera señala el punto de la escuela.`
        : "Ningún edificio está en el punto de la escuela ni a menos de 30 m: el punto lo señalan un aro y una bandera.",
      ed.metadatos?.limite);
  }

  if (!calor) entrada("Calor", FALTA.calor);
  else {
    const ls = datos.capas?.landsat;
    const escuela = calor.escuela === null ? "La escuela no cae en ningún cuadro."
      : calor.escuela.t === null ? "El cuadro de la escuela no tiene dato: menos de 3 escenas."
        : `El cuadro de la escuela está a ${coma(calor.escuela.t)} °C.`;
    entrada("Calor", `${ROTULO_CALOR}.`,
      `${entero(calor.cuadros)} cuadros de 100 m${calor.sinDato ? `, ${entero(calor.sinDato)} sin dato` : ""}: de ${coma(calor.min)} a ${coma(calor.max)} °C, con una mediana de ${coma(calor.mediana)} °C. ${escuela}`,
      ls ? `Media de ${entero(ls.escenas)} escenas de Landsat, del ${fechaLarga(ls.periodo.desde)} al ${fechaLarga(ls.periodo.hasta)}, hacia las ${ls.hora_local} hora local.` : null,
      datos.calorGeojson.metadatos?.limite);
  }

  if (!cobertura) entrada("Cobertura del suelo", FALTA.cobertura);
  else {
    const partes = cobertura.map((k) => (k.parte === null ? k.nombre
      : `${k.nombre}, ${k.parte < 0.01 ? "menos del 1" : Math.round(k.parte * 100)} %`));
    entrada("Cobertura del suelo", `En el cuadrado de la imagen: ${partes.join("; ")}.`);
  }

  const a = datos.agua;
  if (!a) entrada("Agua", FALTA.agua);
  else {
    const lineas = a.features.filter((f) => f.properties?.tipo === "escorrentia").length;
    const bajos = a.features.filter((f) => f.properties?.tipo === "punto_bajo").length;
    entrada("Agua", `${entero(lineas)} tramos por donde tiende a correr el agua y ${entero(bajos)} puntos bajos donde tiende a juntarse.`, a.metadatos?.limite);
  }

  const fuentes = [
    ["Relieve", r?.fuentes], ["Edificios", ed?.metadatos?.fuentes], ["Calor", datos.calorGeojson?.metadatos?.fuentes],
    ["Cobertura", fuentesCobertura(datos.capas)], ["Agua", a?.metadatos?.fuentes],
  ].filter(([, fs]) => fs?.length).map(([nombre, fs]) => html("li", { texto: `${nombre}: ${atribucion(fs)}` }));

  return html("details", { class: "mapa-texto" },
    html("summary", { texto: "El mapa, en texto" }), dl,
    fuentes.length ? html("h3", { class: "mapa-subtitulo", texto: "Fuentes de las capas" }) : null,
    fuentes.length ? html("ul", { class: "mapa-fuentes" }, ...fuentes) : null);
}

// El módulo

/**
 * Monta el mapa en #mapa y devuelve su controlador, con actualizar(estado). Sin WebGL2, o si
 * MapLibre no puede arrancar, monta el aviso y la alternativa en texto.
 */
export async function montar(montaje, ctx) {
  const estado0 = ctx.estado;
  // Otra escuela vuelve a cargar la página (app.js), y el mapa nuevo esperaría a su botón
  // aunque la persona ya lo hubiera abierto. Como lo abrió, al salir se deja el indicador de
  // ./mapa.js, el mismo que pone la portada, y el mapa de la escuela nueva se abre solo. Si la
  // página vuelve desde la caché del navegador, no se recarga nada y el indicador se quita.
  addEventListener("pagehide", () => {
    try { sessionStorage.setItem(PEDIDO, "1"); } catch { /* el mapa esperará a su botón */ }
  });
  addEventListener("pageshow", (e) => {
    if (!e.persisted) return;
    try { sessionStorage.removeItem(PEDIDO); } catch { /* sin sessionStorage no hay indicador */ }
  });
  const lienzo = html("div", { class: "mapa-lienzo" });
  const aviso = html("p", { class: "mapa-estado", role: "status", texto: `Cargando el mapa: MapLibre, ${PESO}, y las capas de la escuela…` });
  const escena = html("div", { class: "mapa-escena" },
    estado0.escuela === "ejemplo" ? html("p", { class: "mapa-rotulo", texto: "Ejemplo: cifras ficticias" }) : null,
    lienzo, aviso);
  const caja = html("div", { class: "mapa-leyenda" });
  montaje.classList.add("con-mapa");
  // La leyenda y el texto, en la columna lateral de Explorar si existe (orden #127).
  const notas = document.getElementById("mapa-notas");
  if (notas) {
    montaje.replaceChildren(escena);
    notas.replaceChildren(caja);
  } else {
    montaje.replaceChildren(escena, caja);
  }

  const { datos, urls, cobertura: coberturaPng } = await cargarCapas(estado0.escuela);
  const limites = limitesDelMapa(datos);
  const punto = puntoDe(ctx, limites);
  datos.nombre = punto?.nombre ?? "la escuela";
  const c = colores();
  const calor = resumenCalor(datos.calorGeojson, punto);
  datos.enEscuela = punto ? edificioDeLaEscuela(datos.edificios, punto) : null;
  c.calor = calor ? rampa(c.neutro, c.calorToken, calor.clases.length) : [];
  const cobertura = coberturaPng ? await clasesPresentes(coberturaPng, datos.capas.clases ?? []) : null;
  const solDe = (e) => {
    const huso = ctx.datos.escuela?.huso_horas ?? ctx.datos.escuelas?.escuelas?.find((x) => x.slug === e.escuela)?.huso_horas ?? -6;
    return posicionSol({ lat: punto?.lat ?? 0, lon: punto?.lon ?? 0, huso, dia: e.dia, hora: e.hora });
  };

  const texto = punto ? textoAlternativo({ datos, calor, cobertura, punto }) : html("p", { texto: "Todavía no hay capas del mapa para esta escuela." });
  const pintarLeyenda = (e) => caja.replaceChildren(
    ...(punto ? leyenda({ capa: e.capa, vista: e.vista, datos, calor, cobertura, c, estado: { ...e, sol: solDe(e) } }) : []), texto);
  pintarLeyenda(estado0);

  const sinMapa = (mensaje) => {
    lienzo.remove();
    montaje.classList.add("sin-lienzo");
    aviso.className = "mapa-aviso";
    aviso.textContent = mensaje;
    texto.open = true;
    return { actualizar: (e) => pintarLeyenda(e) };
  };
  if (!punto || !limites) return sinMapa("Todavía no hay capas del mapa para esta escuela. La ficha y la maqueta genérica siguen disponibles.");
  if (!hayWebgl2()) {
    return sinMapa("Este navegador no puede dibujar el mapa: le falta WebGL2, o tiene desactivada la aceleración por hardware. Lo que enseña el mapa está en «El mapa, en texto», y la ficha y la maqueta genérica siguen disponibles.");
  }

  let maplibre;
  let mapa;
  try {
    cargarCss();
    maplibre = await import(new URL("maplibre-gl.mjs", VENDOR).href);
    const e = ctx.estado;
    mapa = new maplibre.Map({
      container: lienzo,
      style: estilo({ capas: datos, urls, colores: c, punto, calor, sol: solDe(e), capa: e.capa, vista: e.vista, enEscuela: datos.enEscuela }),
      bounds: cajaAlrededor(punto, RADIO_M),
      maxBounds: [[limites[0], limites[1]], [limites[2], limites[3]]],
      maxPitch: e.vista === "3d" ? INCLINACION_MAX_3D : 0,
      attributionControl: { compact: true, customAttribution: urls.cobertura ? atribucionCobertura(datos.capas) : undefined },
      locale: LOCALE,
    });
  } catch (error) {
    console.error(error);
    return sinMapa("El mapa no pudo arrancar en este navegador. Lo que enseña está en «El mapa, en texto», y la ficha y la maqueta genérica siguen disponibles.");
  }
  mapa.addControl(new maplibre.NavigationControl({ visualizePitch: true }), "top-right");
  const giro = controlGiro(mapa, c.fondo);
  mapa.addControl(giro, "top-right");
  // La bandera de la escuela (#127): un marcador HTML delgado, del mismo tamaño en pantalla a
  // cualquier zum, clavado en su punto y sobre el relieve en 3D. Sin texto: lo dice la leyenda.
  new maplibre.Marker({ element: banderaEscuela(), anchor: "bottom-left", offset: [-5, 1] })
    .setLngLat([punto.lon, punto.lat]).addTo(mapa);
  mapa.addControl(new maplibre.ScaleControl({ unit: "metric" }), "bottom-left");
  mapa.on("error", (ev) => console.warn("Mapa:", ev.error?.message ?? ev));
  // Si tarda, se dice; si no llega nunca, la alternativa en texto sigue al lado.
  const lento = setTimeout(() => {
    aviso.textContent = "El mapa está tardando en cargar. Lo que enseña está también en «El mapa, en texto».";
  }, 20000);
  await new Promise((ok) => mapa.once("load", ok));
  clearTimeout(lento);
  aviso.textContent = "";
  // Las atribuciones empiezan plegadas: con las citas completas taparían el mapa. Se abren con
  // su botón, y están también en «Fuentes de las capas», bajo el mapa.
  const creditos = lienzo.querySelector(".maplibregl-ctrl-attrib.maplibregl-compact-show");
  creditos?.classList.remove("maplibregl-compact-show");
  creditos?.removeAttribute("open");

  const hay = {
    relieve: !!datos.relieve, edificios: !!datos.edificios, calor: !!calor,
    cobertura: !!(datos.capas && urls.cobertura), agua: !!datos.agua,
  };
  let actual = { vista: null, capa: null, dia: null, hora: null };

  const encuadre = (vista) => {
    const cam = mapa.cameraForBounds(cajaAlrededor(punto, RADIO_M), { padding: 24 }) ?? { center: [punto.lon, punto.lat], zoom: 15 };
    return vista === "3d"
      ? { center: [punto.lon, punto.lat], zoom: cam.zoom + 0.4, bearing: RUMBO_3D, pitch: INCLINACION_3D }
      : { center: cam.center, zoom: cam.zoom, bearing: 0, pitch: 0 };
  };

  const ponerVista = (vista, animar) => {
    const en3d = vista === "3d";
    // En 2D el mapa no se inclina ni gira; en 3D, se inclina hasta INCLINACION_MAX_3D.
    mapa.setMaxPitch(en3d ? INCLINACION_MAX_3D : 0);
    if (hay.relieve) mapa.setTerrain(en3d ? { source: "terreno", exaggeration: 1 } : null);
    giro.caja.hidden = !en3d;
    for (const h of [mapa.dragRotate, mapa.touchPitch]) en3d ? h.enable() : h.disable();
    if (en3d) { mapa.touchZoomRotate.enableRotation(); mapa.keyboard.enableRotation(); }
    else { mapa.touchZoomRotate.disableRotation(); mapa.keyboard.disableRotation(); }
    const destino = encuadre(vista);
    if (animar && !reducido()) mapa.easeTo({ ...destino, duration: 700 });
    else mapa.jumpTo(destino);
  };

  const ponerCapas = (capa, vista) => {
    const v = visibles(capa, vista, hay);
    for (const [grupo, ids] of Object.entries(GRUPOS)) {
      for (const id of ids) if (mapa.getLayer(id)) mapa.setLayoutProperty(id, "visibility", v[grupo] ? "visible" : "none");
    }
  };

  const actualizar = (e) => {
    if (e.vista === "maqueta") return;
    mapa.resize();
    const cambiaVista = e.vista !== actual.vista;
    if (cambiaVista) ponerVista(e.vista, actual.vista !== null);
    if (cambiaVista || e.capa !== actual.capa) ponerCapas(e.capa, e.vista);
    if (e.dia !== actual.dia || e.hora !== actual.hora) mapa.setLight(luz(solDe(e)));
    pintarLeyenda(e);
    actual = { vista: e.vista, capa: e.capa, dia: e.dia, hora: e.hora };
  };
  actualizar(ctx.estado);
  // Para los controles de quien revisa, desde la consola del navegador: por ejemplo,
  // document.getElementById("mapa").mapa.jumpTo({ center: [lon, lat], zoom: 18, pitch: 60 }).
  montaje.mapa = mapa;
  return { actualizar, mapa };
}

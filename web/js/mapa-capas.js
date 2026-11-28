// Las piezas puras del mapa (orden #66): sin DOM ni MapLibre, para que se puedan probar fuera
// del navegador (tests/test_capas_ejemplo.py las importa con Node). Las usa ./mapa-vista.js,
// que se carga solo al abrir el mapa.
//
// Python calcula y la interfaz enseña (ADR-001): de las capas solo se resume lo que el mapa
// necesita para su leyenda y su texto, como el mínimo, la mediana y el máximo del calor, que
// calor.geojson no trae.

// El rótulo de la capa de calor, literal de la orden #66.
export const ROTULO_CALOR = "Temperatura de la superficie (techos y suelos) cuando pasa el satélite, no la del aire";
export const CLASES_CALOR = 5;

// Lo que dice el mapa de una capa que no está (docs/contrato-datos.md: «todavía no hay …
// para esta escuela»). Una capa de calor sin ningún cuadro con dato dice lo mismo (#66).
export const FALTA = {
  relieve: "Todavía no hay relieve para esta escuela.",
  edificios: "Todavía no hay edificios para esta escuela.",
  calor: "Todavía no hay temperatura de la superficie para esta escuela.",
  cobertura: "Todavía no hay cobertura del suelo para esta escuela.",
  agua: "Todavía no hay recorrido del agua para esta escuela.",
};

// La cita de NASADEM del README («Atribución»), que relieve.json no lleva escrita.
const CITAS = {
  NASADEM_HGT: "NASA JPL. NASADEM Merged DEM Global 1 arc second V001. 2020, distributed by NASA EOSDIS Land Processes Distributed Active Archive Center, https://doi.org/10.5067/MEaSUREs/NASADEM/NASADEM_HGT.001",
};

export const coma = (n, decimales = 1) =>
  Number(n).toFixed(decimales).replace(".", ",").replace("-", "−");

/** La mediana de una lista de números, con una décima, como los datos. */
export function mediana(valores) {
  const v = [...valores].sort((a, b) => a - b);
  if (!v.length) return null;
  const m = v.length >> 1;
  const x = v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2;
  return Math.round(x * 10) / 10;
}

// Geometría

function dentroDelAnillo(anillo, lon, lat) {
  let dentro = false;
  for (let i = 0, j = anillo.length - 1; i < anillo.length; j = i++) {
    const [xi, yi] = anillo[i];
    const [xj, yj] = anillo[j];
    if ((yi > lat) !== (yj > lat) && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) dentro = !dentro;
  }
  return dentro;
}

/** Si el punto cae dentro de un Polygon o un MultiPolygon, sin contar sus huecos. */
export function contiene(geometria, lon, lat) {
  const poligonos = geometria?.type === "Polygon" ? [geometria.coordinates]
    : geometria?.type === "MultiPolygon" ? geometria.coordinates : [];
  return poligonos.some(([exterior, ...huecos]) =>
    dentroDelAnillo(exterior, lon, lat) && !huecos.some((h) => dentroDelAnillo(h, lon, lat)));
}

/** La caja [oeste, sur, este, norte] de una lista de posiciones, o null. */
export function caja(posiciones) {
  if (!posiciones.length) return null;
  const lons = posiciones.map((p) => p[0]);
  const lats = posiciones.map((p) => p[1]);
  return [Math.min(...lons), Math.min(...lats), Math.max(...lons), Math.max(...lats)];
}

function posicionesDe(geojson) {
  const salida = [];
  const recorrer = (c) => {
    if (typeof c[0] === "number") salida.push(c);
    else c.forEach(recorrer);
  };
  for (const f of geojson?.features ?? []) if (f.geometry) recorrer(f.geometry.coordinates);
  return salida;
}

/**
 * Los límites del mapa: el recorte del relieve, que es lo que el mapa no deja pasar
 * (maxBounds). Sin relieve, la caja de las capas que haya.
 */
export function limitesDelMapa(capas) {
  if (Array.isArray(capas.relieve?.bounds) && capas.relieve.bounds.length === 4) return capas.relieve.bounds;
  const posiciones = [
    ...["edificios", "calorGeojson", "agua"].flatMap((k) => posicionesDe(capas[k])),
    ...(capas.capas?.cobertura?.esquinas ?? []),
  ];
  return caja(posiciones);
}

// El calor

/**
 * Lo que enseña la capa de calor, o null si no hay nada que enseñar: si falta el archivo o
 * si todos sus cuadros son sin_dato (#66). Lleva los cuadros con dato y sin él, el mínimo,
 * la mediana y el máximo, sus clases y el cuadro de la escuela.
 */
export function resumenCalor(geojson, punto) {
  const cuadros = geojson?.features ?? [];
  const conDato = cuadros.filter((f) => f.properties && !f.properties.sin_dato
    && Number.isFinite(f.properties.t_superficie_c));
  if (!conDato.length) return null;
  const valores = conDato.map((f) => f.properties.t_superficie_c);
  const min = Math.min(...valores);
  const max = Math.max(...valores);
  const escuela = punto ? cuadros.find((f) => contiene(f.geometry, punto.lon, punto.lat)) ?? null : null;
  return {
    cuadros: cuadros.length,
    conDato: conDato.length,
    sinDato: cuadros.length - conDato.length,
    min,
    mediana: mediana(valores),
    max,
    clases: clasesCalor(min, max),
    escuela: escuela ? {
      t: escuela.properties.sin_dato ? null : escuela.properties.t_superficie_c,
      nEscenas: escuela.properties.n_escenas,
    } : null,
  };
}

/**
 * Clases de igual ancho entre el mínimo y el máximo, con sus límites a una décima, como los
 * datos. Son `n` como mucho, y menos si el rango no da para clases de una décima: con 30,0 y
 * 30,3 °C salen tres. Los bordes no se repiten nunca, porque el `step` de MapLibre los pide
 * estrictamente crecientes y, si no, rechaza el estilo entero (#117). Cada clase va de `desde`
 * a `hasta` sin llegar, salvo la última, que llega: `hastaVisible` es la última décima que cae
 * en la clase.
 */
export function clasesCalor(min, max, n = CLASES_CALOR) {
  const pasos = Math.min(n, Math.round((max - min) * 10));
  if (!(pasos >= 1)) return [{ desde: min, hasta: max, hastaVisible: max }];
  const bordes = Array.from({ length: pasos + 1 }, (_, i) => (i === 0 ? min : i === pasos ? max
    : Math.round((min + ((max - min) * i) / pasos) * 10) / 10));
  // Con pasos de una décima o más el redondeo no junta dos bordes; si aun así coincidieran, se
  // queda uno.
  const unicos = bordes.filter((b, i) => i === 0 || b > bordes[i - 1]);
  return unicos.slice(0, -1).map((desde, i, lista) => {
    const hasta = unicos[i + 1];
    const ultima = i === lista.length - 1;
    return { desde, hasta, hastaVisible: ultima ? hasta : Math.max(desde, Math.round(hasta * 10 - 1) / 10) };
  });
}

// El color

const lineal = (c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const gamma = (c) => (c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055);

function aOklab(hex) {
  const [r, g, b] = [1, 3, 5].map((i) => lineal(parseInt(hex.slice(i, i + 2), 16) / 255));
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
    1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
    0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s];
}

function deOklab([L, A, B]) {
  const l = (L + 0.3963377774 * A + 0.2158037573 * B) ** 3;
  const m = (L - 0.1055613458 * A - 0.0638541728 * B) ** 3;
  const s = (L - 0.0894841775 * A - 1.291485548 * B) ** 3;
  const rgb = [4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s];
  return "#" + rgb.map((c) => Math.round(Math.min(1, Math.max(0, gamma(c))) * 255).toString(16).padStart(2, "0")).join("");
}

/** La mezcla de dos #rrggbb en OKLab, con `peso` del primero. MapLibre no entiende color-mix(). */
export function mezclar(a, b, peso) {
  const [x, y] = [aOklab(a), aOklab(b)];
  return deOklab(x.map((v, i) => v * peso + y[i] * (1 - peso)));
}

/** La escala secuencial de n pasos, del neutro al color del calor, sin rojo. */
export function rampa(neutro, calor, n) {
  if (n === 1) return [calor];
  return Array.from({ length: n }, (_, i) => mezclar(calor, neutro, i / (n - 1)));
}

// Las atribuciones

const escapar = (t) => String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

/** Las fuentes de la cobertura en capas.json, que lista también las de Landsat y Open Buildings. */
export const fuentesCobertura = (capas) => capas?.fuentes?.filter((f) => /worldcover|ejemplo/i.test(f.nombre)) ?? [];

/** El crédito de la cobertura, para el control de atribución (customAttribution). */
export const atribucionCobertura = (capas) => escapar(atribucion(fuentesCobertura(capas)));

/** El texto de atribución de una capa, desde sus fuentes: el de los datos o el del README. */
export function atribucion(fuentes) {
  const textos = (fuentes ?? []).map((f) => f.atribucion ?? CITAS[f.nombre] ?? f.nombre).filter(Boolean);
  return [...new Set(textos)].join(" · ");
}

// La luz de los volúmenes, del sol de la hora elegida, como en el prototipo.
export function luz(sol) {
  const polar = Math.min(88, Math.max(10, 90 - (sol?.altura ?? 45)));
  return { anchor: "map", position: [1.4, sol?.acimut ?? 210, polar], intensity: 0.45, color: "#ffffff" };
}

// El estilo

const ver = (si) => ({ visibility: si ? "visible" : "none" });

/** Qué grupos de capas se ven con cada capa del estado y cada vista. */
export function visibles(capa, vista, hay) {
  const en3d = vista === "3d";
  return {
    cobertura: hay.cobertura && capa === "sombra",
    sombreado: hay.relieve,
    calor: hay.calor && capa === "calor",
    agua: hay.agua && capa === "agua",
    planta: hay.edificios && !en3d,
    volumenes: hay.edificios && en3d,
  };
}

// Las capas de MapLibre de cada grupo.
export const GRUPOS = {
  cobertura: ["cobertura"],
  sombreado: ["sombreado"],
  calor: ["calor", "calor-sin-dato", "calor-escuela"],
  agua: ["escorrentia", "puntos-bajos"],
  planta: ["planta"],
  volumenes: ["volumenes"],
};

/**
 * El estilo de MapLibre: sin mapa base de terceros ni texto dentro del lienzo (ADR-001).
 * `capas` son los datos cargados, `urls` las de las teselas y la cobertura, `colores` los de
 * los tokens y `estado` la capa y la vista.
 */
export function estilo({ capas, urls, colores, punto, calor, sol, capa, vista }) {
  const hay = {
    relieve: !!capas.relieve,
    edificios: !!capas.edificios,
    calor: !!calor,
    cobertura: !!(capas.capas && urls.cobertura),
    agua: !!capas.agua,
  };
  const v = visibles(capa, vista, hay);
  const sources = {};
  const layers = [{ id: "fondo", type: "background", paint: { "background-color": colores.suelo ?? colores.fondo } }];

  if (hay.cobertura) {
    // Una fuente image no lleva attribution: su crédito va en el control (atribucionCobertura).
    sources.cobertura = { type: "image", url: urls.cobertura, coordinates: capas.capas.cobertura.esquinas };
    layers.push({ id: "cobertura", type: "raster", source: "cobertura", layout: ver(v.cobertura),
      paint: { "raster-opacity": 0.85, "raster-resampling": "nearest", "raster-fade-duration": 0 } });
  }
  if (hay.relieve) {
    const r = capas.relieve;
    const dem = { type: "raster-dem", tiles: [urls.relieve], tileSize: 256, encoding: "terrarium",
      bounds: r.bounds, minzoom: r.minzoom, maxzoom: r.maxzoom, attribution: escapar(atribucion(r.fuentes)) };
    // Una fuente para el terreno y otra para el sombreado, como recomienda MapLibre: las dos
    // leen las mismas teselas.
    sources.relieve = dem;
    sources.terreno = { ...dem };
    layers.push({ id: "sombreado", type: "hillshade", source: "relieve", layout: ver(v.sombreado),
      paint: { "hillshade-shadow-color": colores.sombra, "hillshade-highlight-color": "rgba(255, 255, 255, 0.3)",
        "hillshade-accent-color": colores.sombra, "hillshade-exaggeration": 0.7 } });
  }
  if (hay.calor) {
    const pasos = calor.clases.flatMap((c, i) => (i === 0 ? [colores.calor[0]] : [c.desde, colores.calor[i]]));
    sources.calor = { type: "geojson", data: capas.calorGeojson, attribution: escapar(atribucion(capas.calorGeojson.metadatos?.fuentes)) };
    sources.calorEscuela = { type: "geojson", data: { type: "FeatureCollection", features: capas.calorGeojson.features.filter((f) => contiene(f.geometry, punto.lon, punto.lat)) } };
    layers.push(
      { id: "calor", type: "fill", source: "calor", layout: ver(v.calor), filter: ["!=", ["get", "sin_dato"], true],
        paint: { "fill-color": pasos.length > 1 ? ["step", ["get", "t_superficie_c"], ...pasos] : colores.calor[0],
          "fill-opacity": 0.88, "fill-outline-color": colores.fondo } },
      { id: "calor-sin-dato", type: "line", source: "calor", layout: ver(v.calor), filter: ["==", ["get", "sin_dato"], true],
        paint: { "line-color": colores.texto2, "line-width": 1, "line-dasharray": [2, 2] } },
      { id: "calor-escuela", type: "line", source: "calorEscuela", layout: ver(v.calor),
        paint: { "line-color": colores.texto, "line-width": 2.5, "line-dasharray": [2, 1.5] } },
    );
  }
  if (hay.agua) {
    sources.agua = { type: "geojson", data: capas.agua, attribution: escapar(atribucion(capas.agua.metadatos?.fuentes)) };
    layers.push(
      { id: "escorrentia", type: "line", source: "agua", layout: { ...ver(v.agua), "line-cap": "round", "line-join": "round" },
        filter: ["==", ["get", "tipo"], "escorrentia"],
        paint: { "line-color": colores.agua,
          "line-width": ["interpolate", ["linear"], ["ln", ["max", 1, ["get", "acumulacion_celdas"]]], 3.9, 1.25, 9, 4.5] } },
      { id: "puntos-bajos", type: "circle", source: "agua", layout: ver(v.agua),
        filter: ["==", ["get", "tipo"], "punto_bajo"],
        paint: { "circle-color": colores.agua, "circle-opacity": 0.3, "circle-stroke-color": colores.agua,
          "circle-stroke-width": 1.5, "circle-pitch-alignment": "map",
          "circle-radius": ["interpolate", ["linear"], ["sqrt", ["get", "area_m2"]], 8, 3, 30, 5, 150, 9] } },
    );
  }
  if (hay.edificios) {
    sources.edificios = { type: "geojson", data: capas.edificios, attribution: escapar(atribucion(capas.edificios.metadatos?.fuentes)) };
    const color = ["case", ["==", ["get", "altura_supuesta"], true], colores.muroSupuesto, colores.muro];
    layers.push(
      { id: "planta", type: "fill", source: "edificios", layout: ver(v.planta),
        paint: { "fill-color": color, "fill-opacity": 0.9, "fill-outline-color": colores.fondo } },
      { id: "volumenes", type: "fill-extrusion", source: "edificios", layout: ver(v.volumenes),
        paint: { "fill-extrusion-color": color, "fill-extrusion-height": ["get", "altura"],
          "fill-extrusion-base": ["get", "base"], "fill-extrusion-opacity": 0.95 } },
    );
  }
  sources.escuela = { type: "geojson", data: { type: "Feature", properties: {}, geometry: { type: "Point", coordinates: [punto.lon, punto.lat] } } };
  layers.push({ id: "escuela", type: "circle", source: "escuela",
    paint: { "circle-radius": 7, "circle-color": colores.fondo, "circle-opacity": 0.35,
      "circle-stroke-color": colores.texto, "circle-stroke-width": 2.5, "circle-pitch-alignment": "map" } });

  return { version: 8, sources, layers, light: luz(sol) };
}

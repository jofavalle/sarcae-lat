// El recorrido guiado (orden #68): las paradas numeradas de recorrido.json, que mueven la
// capa, la hora y la vista, con su texto y su pregunta para conversar en el registro elegido;
// y el escenario de lluvia intensa, que recorre hora a hora uno de los tres episodios de
// clima.json. Todo está también en texto: las paradas, en la sección, y el episodio, en su
// tabla.
//
// Puntos de montaje: #recorrido-panel, el panel junto a la escena, y #recorrido, la sección
// con el recorrido en texto. Usa estado.parada, estado.episodio y estado.horaEpisodio: el
// cambio de parada pone capa y hora, y deja la vista en la que se está (PR #140); el episodio
// pone la capa en agua. Su CSS es estilo/recorrido.css.

const SVG = "http://www.w3.org/2000/svg";
const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
  "septiembre", "octubre", "noviembre", "diciembre"];
// El texto del escenario, fijado por la orden #68: un episodio pasado, no un pronóstico.
const TEXTO_ESCENARIO = "Así llovió el %fecha% en la zona, según ERA5. La capa muestra por dónde tiende a correr el agua según el relieve; no se simula caudal ni profundidad.";
const PASO_REPRODUCCION_MS = 900;

const coma = (n, decimales) => (decimales === undefined ? String(n) : n.toFixed(decimales)).replace(".", ",");
const d1 = (n) => coma(n, 1);

function el(nombre, attrs = {}, ...hijos) {
  const n = document.createElement(nombre);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "texto") n.textContent = v;
    else n.setAttribute(k, v);
  }
  n.append(...hijos);
  return n;
}

function svg(nombre, attrs = {}, padre) {
  const n = document.createElementNS(SVG, nombre);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, String(v));
  if (padre) padre.appendChild(n);
  return n;
}

const falta = (que) => el("p", { class: "hueco", texto: `Todavía no hay ${que} para esta escuela.` });

function fechaLarga(iso) {
  const [a, m, d] = iso.split("-").map(Number);
  return `${d} de ${MESES[m - 1]} de ${a}`;
}

// La vista de la parada solo se pide si el control de vista está activo (lo activa el mapa,
// orden #66): sin mapa, la parada mueve capa y hora y la maqueta la sigue.
function vistaDisponible() {
  return document.querySelector('input[name="vista"]')?.closest("fieldset")?.disabled === false;
}

// Una escala con pocas marcas redondas (1, 2 o 5 por una potencia de 10) desde 0.
function escala(maximo) {
  if (maximo <= 0) return { tope: 1, paso: 1 };
  const bruto = maximo / 4;
  const pot = 10 ** Math.floor(Math.log10(bruto));
  const paso = [1, 2, 5, 10].map((m) => m * pot).find((p) => p >= bruto);
  return { tope: Math.ceil(maximo / paso) * paso, paso };
}

export function iniciar(ctx) {
  const panel = document.getElementById("recorrido-panel");
  const seccion = document.getElementById("recorrido");
  if (!panel || !seccion) return;
  const { recorrido, clima } = ctx.datos;

  const cabezaSeccion = [...seccion.querySelectorAll(":scope > h2, :scope > .entradilla")];
  if (!recorrido) {
    panel.replaceChildren(falta("recorrido"));
    seccion.replaceChildren(...cabezaSeccion, falta("recorrido"));
    return;
  }
  const paradas = recorrido.paradas ?? [];
  if (!paradas.length) {
    panel.replaceChildren(falta("recorrido"));
    seccion.replaceChildren(...cabezaSeccion, falta("recorrido"));
    return;
  }
  const indiceParada = (estado) => Math.max(0, paradas.findIndex((p) => p.id === estado.parada));

  // -- El panel: paradas numeradas, texto y pregunta de la actual, y Anterior/Siguiente. --

  const cabeza = el("div", { class: "panel-cabeza" },
    el("p", { class: "rotulo-acento", texto: "Recorrido" }),
    el("span", { class: "insignia", texto: "Para conversar" }));
  // Anuncia la parada actual: "Parada 2 de 5: Techos y calor".
  const anuncio = el("p", { class: "rotulo panel-anuncio", "aria-live": "polite" });
  const titulo = el("h2", { id: "panel-titulo" });
  const texto = el("p", { class: "panel-texto" });
  const anterior = el("button", { type: "button", class: "boton", texto: "Anterior" });
  const siguiente = el("button", { type: "button", class: "boton", texto: "Siguiente" });
  const botones = paradas.map((p, i) => {
    const b = el("button", { type: "button", class: "parada" },
      el("span", { class: "numero", texto: String(i + 1) }), p.titulo);
    b.addEventListener("click", () => irAParada(i));
    return b;
  });
  const lista = el("div", { class: "paradas", role: "group", "aria-label": "Paradas del recorrido" }, ...botones);
  const pie = el("p", { class: "panel-pie" });
  pie.append("No es un pronóstico ni una evaluación oficial de riesgo. ",
    el("a", { href: "#limites", texto: "Ver límites" }));
  panel.replaceChildren(cabeza, lista, anuncio, titulo, texto,
    el("div", { class: "panel-acciones" }, anterior, siguiente), pie);

  // Cambiar de parada no cambia la escena: se queda en la maqueta, el mapa 2D o el 3D en que se
  // está, hasta que la persona la cambie (PR #140). Sin el mapa disponible, la maqueta.
  function irAParada(i) {
    const p = paradas[i];
    ctx.cambiar({
      parada: p.id,
      capa: p.maqueta.capa,
      hora: p.maqueta.hora,
      vista: vistaDisponible() ? ctx.estado.vista : "maqueta",
    });
  }
  anterior.addEventListener("click", () => irAParada(indiceParada(ctx.estado) - 1));
  siguiente.addEventListener("click", () => irAParada(Math.min(paradas.length - 1, indiceParada(ctx.estado) + 1)));

  function pintarPanel(estado) {
    const i = indiceParada(estado);
    const p = paradas[i];
    const reg = estado.registro;
    anuncio.textContent = `Parada ${i + 1} de ${paradas.length}: ${p.titulo}`;
    titulo.textContent = p.pregunta[reg];
    texto.textContent = p.texto[reg];
    botones.forEach((b, j) => b.setAttribute("aria-pressed", String(j === i)));
    anterior.disabled = i === 0;
    siguiente.disabled = i === paradas.length - 1;
  }

  // -- La sección: el recorrido entero en texto, en el registro elegido. --

  const listaTexto = el("ol", { class: "lista-paradas" });
  function pintarTexto(estado) {
    const reg = estado.registro;
    const r = recorrido.registros?.[reg];
    listaTexto.replaceChildren(...paradas.map((p, i) =>
      el("li", {},
        el("p", { class: "numero-grande", "aria-hidden": "true", texto: String(i + 1) }),
        el("h3", { texto: p.titulo }),
        el("p", { class: "texto", texto: p.texto[reg] }),
        el("p", { class: "pregunta-texto" },
          el("strong", { texto: "Para conversar" }),
          el("span", { texto: p.pregunta[reg] })))));
    intro.textContent = r?.entrada ?? "";
    tituloRegistro.textContent = r?.titulo ?? "";
  }
  const tituloRegistro = el("p", { class: "entradilla recorrido-titulo" });
  const intro = el("p", { class: "nota" });

  // -- El escenario de lluvia intensa: un episodio, hora a hora. --

  const bloqueLluvia = el("div", { class: "lluvia" });
  let lluvia = null;
  // El estado de la reproducción, fuera del bloque: el suscriptor de alCambiar la para si la
  // persona cambia de parada o de capa.
  let reproduciendo = false;
  const pararLluvia = () => { reproduciendo = false; };
  const episodios = clima?.episodios?.lista ?? [];
  if (episodios.length) {
    const selector = el("select", { id: "episodio" });
    episodios.forEach((e, i) => selector.add(new Option(
      `${fechaLarga(e.fecha)}: ${d1(e.lluvia_total)} ${clima.episodios.unidades.lluvia}`, String(i))));
    selector.addEventListener("change", () => {
      pararLluvia();
      ctx.cambiar({ episodio: Number(selector.value), capa: "agua", horaEpisodio: 0 });
    });

    const bAnt = el("button", { type: "button", class: "boton", texto: "Hora anterior de la lluvia" });
    const bSig = el("button", { type: "button", class: "boton", texto: "Hora siguiente de la lluvia" });
    const bPlay = el("button", { type: "button", class: "boton boton-accion", texto: "Reproducir" });
    const lectura = el("p", { class: "rotulo", "aria-live": "polite" });
    const lamina = el("div", { class: "lamina lluvia-lamina" });
    const figura = el("figure", { class: "grafico lluvia-grafico", id: "lluvia-grafico" },
      el("figcaption", { class: "rotulo" }), lamina);
    const cuerpo = el("tbody");
    const totalFila = el("tr", { class: "fila-total" },
      el("th", { scope: "row", texto: "Total del día" }), el("td", { class: "num" }));
    const tabla = el("table", { class: "tabla tabla-lluvia" },
      el("caption", { class: "visualmente-oculto" }),
      el("thead", {}, el("tr", {},
        el("th", { scope: "col", texto: "Hora que termina" }),
        el("th", { scope: "col", class: "num", texto: "Lluvia" }))),
      cuerpo, el("tfoot", {}, totalFila));
    const nota = el("p", { class: "nota lluvia-texto" });

    const indice = (estado) => Math.min(episodios.length - 1, Math.max(0, estado.episodio ?? 0));
    const hora = (estado) => Math.min(23, Math.max(0, estado.horaEpisodio ?? 0));
    const irAHora = (h) => ctx.cambiar({ episodio: indice(ctx.estado), capa: "agua", horaEpisodio: h });

    bAnt.addEventListener("click", () => { pararLluvia(); irAHora(Math.max(0, hora(ctx.estado) - 1)); });
    bSig.addEventListener("click", () => { pararLluvia(); irAHora(Math.min(23, hora(ctx.estado) + 1)); });
    bPlay.addEventListener("click", () => {
      reproduciendo = !reproduciendo;
      pintarLluvia(ctx.estado);
    });

    // La reproducción automática solo existe sin movimiento reducido, y nunca arranca sola.
    const movimiento = matchMedia("(prefers-reduced-motion: reduce)");
    movimiento.addEventListener("change", () => { if (movimiento.matches) pararLluvia(); pintarLluvia(ctx.estado); });
    setInterval(() => {
      if (!reproduciendo) return;
      const h = hora(ctx.estado);
      if (h >= 23) {
        pararLluvia();
        pintarLluvia(ctx.estado);
      } else {
        irAHora(h + 1);
      }
    }, PASO_REPRODUCCION_MS);

    // Las 24 barras del día, hechas a mano en SVG. La posición i es la hora local que termina
    // a las i+1, y su fila en la tabla dice lo mismo.
    function dibujarLluvia(estado) {
      const e = episodios[indice(estado)];
      const hActual = hora(estado);
      const ancho = Math.max(280, lamina.clientWidth || 640);
      const alto = 180;
      const m = { izq: 34, der: 8, arr: 20, aba: 22 };
      const banda = (ancho - m.izq - m.der) / 24;
      const { tope, paso } = escala(Math.max(...e.lluvia));
      const y = (v) => m.arr + (alto - m.arr - m.aba) * (1 - v / tope);

      const s = svg("svg", { class: "serie lluvia-serie", width: ancho, height: alto,
        viewBox: `0 0 ${ancho} ${alto}`, role: "img",
        "aria-labelledby": "lluvia-t lluvia-d" });
      svg("title", { id: "lluvia-t" }, s).textContent = `Lluvia por hora el ${e.fecha}`;
      svg("desc", { id: "lluvia-d" }, s).textContent =
        `Una barra por hora del día, en milímetros, hasta la hora que termina. El total del día es ${d1(e.lluvia_total)} ${clima.episodios.unidades.lluvia}. Todas las cifras están en la tabla de debajo.`;

      const ejes = svg("g", { class: "ejes", "aria-hidden": "true" }, s);
      for (let v = 0; v <= tope + 1e-9; v += paso) {
        svg("line", { x1: m.izq, x2: ancho - m.der, y1: y(v), y2: y(v), class: v === 0 ? "base" : "rejilla" }, ejes);
        svg("text", { x: m.izq - 6, y: y(v) + 4, "text-anchor": "end" }, ejes).textContent = coma(Math.round(v * 10) / 10);
      }
      for (const h of [0, 6, 12, 18, 23]) {
        svg("text", { x: m.izq + (h + 0.5) * banda, y: alto - 6, "text-anchor": "middle" }, ejes).textContent = `${h + 1}:00`;
      }
      const barras = svg("g", { class: "barras lluvia" }, s);
      e.lluvia.forEach((v, i) => {
        const r = svg("rect", {
          x: m.izq + i * banda + 0.5, y: y(v), width: Math.max(1, banda - 1),
          height: Math.max(0, y(0) - y(v)), class: i === hActual ? "actual" : "",
        }, barras);
        svg("title", {}, r).textContent = `Hasta las ${i + 1}:00: ${d1(v)} ${clima.episodios.unidades.lluvia}`;
      });
      lamina.replaceChildren(s);
    }

    function pintarLluvia(estado) {
      const i = indice(estado);
      const e = episodios[i];
      const h = hora(estado);
      selector.value = String(i);
      figura.querySelector("figcaption").textContent =
        `Lluvia por hora el ${fechaLarga(e.fecha)} (${d1(e.lluvia_total)} ${clima.episodios.unidades.lluvia} en el día)`;
      nota.textContent = TEXTO_ESCENARIO.replace("%fecha%", fechaLarga(e.fecha));
      lectura.textContent = `Hasta las ${h + 1}:00: ${d1(e.lluvia[h])} ${clima.episodios.unidades.lluvia} en esa hora.`;
      bAnt.disabled = h === 0;
      bSig.disabled = h === 23;
      bPlay.textContent = reproduciendo ? "Pausa" : "Reproducir";
      bPlay.disabled = movimiento.matches;
      bPlay.title = movimiento.matches
        ? "La reproducción automática está desactivada con el movimiento reducido."
        : "";
      dibujarLluvia(estado);
      const filas = e.lluvia.map((v, j) => el("tr", { class: j === h ? "actual" : "" },
        el("th", { scope: "row", texto: `${j + 1}:00` }),
        el("td", { class: "num", texto: `${d1(v)} ${clima.episodios.unidades.lluvia}` })));
      cuerpo.replaceChildren(...filas);
      totalFila.lastElementChild.textContent = `${d1(e.lluvia_total)} ${clima.episodios.unidades.lluvia}`;
      tabla.querySelector("caption").textContent =
        `Lluvia de cada hora del ${e.fecha}, en milímetros: la columna «Hora que termina» marca la hora local a la que termina cada lectura. ` +
        "Cada hora va redondeada a una décima: su suma puede diferir del total del día en décimas.";
    }
    lluvia = pintarLluvia;

    new ResizeObserver(() => pintarLluvia(ctx.estado)).observe(lamina);
    bloqueLluvia.replaceChildren(
      el("h3", { texto: "Un día de lluvia intensa, hora a hora" }),
      el("div", { class: "campo" },
        el("label", { class: "rotulo", for: "episodio", texto: "Episodio" }), selector),
      nota, figura,
      el("div", { class: "panel-acciones lluvia-controles" }, lectura, bAnt, bSig, bPlay),
      tabla);
  } else {
    bloqueLluvia.replaceChildren(el("h3", { texto: "Un día de lluvia intensa, hora a hora" }),
      falta("episodios de lluvia"));
  }

  seccion.replaceChildren(...cabezaSeccion, tituloRegistro, intro, listaTexto, bloqueLluvia);

  ctx.alCambiar((estado, cambiadas) => {
    if (cambiadas.some((c) => ["parada", "registro"].includes(c))) pintarPanel(estado);
    if (cambiadas.includes("registro")) pintarTexto(estado);
    if (lluvia) {
      // La reproducción pone la capa en agua a cada paso: si la persona cambia de parada o de
      // capa, se para para no pisar su elección.
      if (reproduciendo && (cambiadas.includes("parada") ||
          (cambiadas.includes("capa") && estado.capa !== "agua"))) {
        pararLluvia();
        lluvia(estado);
      } else if (cambiadas.some((c) => ["episodio", "horaEpisodio"].includes(c))) {
        lluvia(estado);
      }
    }
  });
  pintarPanel(ctx.estado);
  pintarTexto(ctx.estado);
  lluvia?.(ctx.estado);
}

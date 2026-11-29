// La portada (orden #127): el titular, la imagen del mapa 3D de la escuela ancla y, a la
// derecha, el globo de puntos de img/globo.svg, que genera `python -m src.globo` con
// una marca por escuela. Este módulo pone el globo en la página, para que lo pinten los tokens
// de color, y sitúa sobre cada marca el enlace de su escuela: su nombre, su municipio y su país.
//
// Pulsar una escuela abre su pestaña Explorar en 3D. Si es la escuela cargada, sin recargar;
// si es otra, con su URL, como el botón «Ver esta escuela», y con el indicador de ./mapa.js
// para que el mapa se abra sin esperar a su botón: la persona ya lo pidió. Los enlaces son
// enlaces de verdad: con el teclado, o para abrirlos en otra pestaña del navegador.
//
// Puntos de montaje: #portada-globo y su lista #globo-escuelas. Su CSS es estilo/portada.css.

import { PEDIDO } from "./mapa.js";

const GLOBO = new URL("../img/globo.svg", import.meta.url);

function el(nombre, attrs = {}, ...hijos) {
  const n = document.createElement(nombre);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "texto") n.textContent = v;
    else n.setAttribute(k, v);
  }
  n.append(...hijos);
  return n;
}

async function leerGlobo() {
  const r = await fetch(GLOBO);
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  const doc = new DOMParser().parseFromString(await r.text(), "image/svg+xml");
  if (doc.querySelector("parsererror")) throw new Error("el SVG no se puede leer");
  return document.importNode(doc.documentElement, true);
}

export async function iniciar(ctx) {
  const caja = document.getElementById("portada-globo");
  const lista = document.getElementById("globo-escuelas");
  if (!caja || !lista) return;

  const irA = (slug) => {
    if (slug === ctx.estado.escuela) {
      if (ctx.estado.vista === "maqueta") ctx.cambiar({ vista: "3d" });
      location.hash = "explorar";
      return;
    }
    try { sessionStorage.setItem(PEDIDO, "1"); } catch { /* el mapa esperará a su botón */ }
    // Otra escuela vuelve a cargar la página con el hash actual: se deja en Explorar.
    history.replaceState(history.state, "", "#explorar");
    ctx.cambiar({ escuela: slug, vista: "3d" });
  };

  // «Ver el mapa 3D»: su enlace lleva a Explorar, y la vista pasa a 3D si estaba en maqueta.
  document.getElementById("portada-explorar")?.addEventListener("click", () => {
    if (ctx.estado.vista === "maqueta") ctx.cambiar({ vista: "3d" });
  });

  const escuelas = ctx.datos.escuelas?.escuelas ?? [];
  const items = escuelas.map((e) => {
    const params = new URLSearchParams({ escuela: e.slug, registro: ctx.estado.registro });
    const a = el("a", { class: "globo-escuela", href: `?${params}#explorar` },
      el("span", { class: "globo-nombre", texto: e.nombre }),
      el("span", { class: "globo-lugar", texto: `${e.municipio}, ${e.pais}` }));
    a.addEventListener("click", (ev) => {
      if (ev.button !== 0 || ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) return;
      ev.preventDefault();
      irA(e.slug);
    });
    return el("li", { "data-slug": e.slug }, a);
  });
  lista.replaceChildren(...items);

  let svg;
  try {
    svg = await leerGlobo();
  } catch (error) {
    // Sin globo quedan los enlaces, en lista.
    console.warn("No se pudo leer el globo:", error);
    return;
  }
  const vb = svg.viewBox.baseVal;
  const marco = el("div", { class: "globo-marco" });
  marco.style.setProperty("--r", String(vb.width / vb.height));
  marco.append(svg, lista);
  caja.prepend(marco);
  caja.classList.add("con-globo");

  for (const li of items) {
    const marca = svg.querySelector(`.globo-marca[data-slug="${li.dataset.slug}"]`);
    if (!marca) continue;
    li.style.setProperty("--x", `${((marca.cx.baseVal.value - vb.x) / vb.width) * 100}%`);
    li.style.setProperty("--y", `${((marca.cy.baseVal.value - vb.y) / vb.height) * 100}%`);
    li.dataset.ancla = marca.dataset.ancla ?? "e";
    li.classList.add("en-globo");
    // Pasar por el rótulo enciende su país y su marca; pulsar el país o la marca, lo abre.
    const pais = svg.querySelector(`.globo-pais[data-iso="${marca.dataset.iso}"]`);
    const encender = (si) => {
      marca.classList.toggle("encendida", si);
      pais?.classList.toggle("encendido", si);
    };
    for (const [tipo, si] of [["pointerenter", true], ["pointerleave", false], ["focusin", true], ["focusout", false]]) {
      li.addEventListener(tipo, () => encender(si));
    }
    for (const n of [pais, marca]) {
      n?.addEventListener("click", () => irA(li.dataset.slug));
      n?.addEventListener("pointerenter", () => encender(true));
      n?.addEventListener("pointerleave", () => encender(false));
    }
  }
}

// Las pestañas (orden #127): la portada, Explorar y las secciones de la ficha, una a la vista.
// Cada pestaña es un elemento con data-pestana, y la que se ve la decide el hash de la URL: la
// pestaña que contiene el elemento con ese id. Así siguen valiendo los enlaces de siempre,
// como «Ver límites» (#limites) o el de saltar al contenido (#principal, que no es de ninguna
// pestaña y no cambia nada). Sin hash, o con uno que no existe, se ve la portada (#inicio).
//
// Se ocultan con la clase activa y la regla de base.css bajo @media screen, no con hidden: en
// papel se ven todas, y ficha.js ya usa hidden en #material. Cada cambio avisa con el evento
// sarcae:pestana, { id, porUsuario }, que escuchan el mapa y la pantalla completa.
//
// preparar() lo llama app.js antes de cargar los datos, para que la pestaña del enlace se vea
// cuanto antes; iniciar(ctx), después de los demás módulos, añade Anterior y Siguiente.

const INICIO = "inicio";
let actual = null;

const enlaces = () => [...document.querySelectorAll(".cabecera nav a[href^='#']")];

function destinoDe(hash) {
  let id = hash.replace(/^#/, "");
  try { id = decodeURIComponent(id); } catch { /* un hash mal escrito: la portada */ }
  return id ? document.getElementById(id) : null;
}

const pestanaDe = (hash) => destinoDe(hash)?.closest("[data-pestana]") ?? null;

// La sección pedida, si no es la pestaña ni su primera sección (#fuentes, dentro de «Límites y
// fuentes»): a esa se baja; a las demás, se sube al principio de la página.
const interior = (destino, pestana) =>
  (destino && destino !== pestana && pestana.querySelector("section") !== destino ? destino : null);

// Lo que ocupan la cabecera y la franja: Explorar cabe debajo sin desplazar la página.
function medir() {
  const alto = [".cabecera", ".franja-escuela"].reduce((t, s) => t + (document.querySelector(s)?.offsetHeight ?? 0), 0);
  document.documentElement.style.setProperty("--arriba", `${alto}px`);
}

export function mostrar(hash, porUsuario) {
  const destino = destinoDe(hash);
  let pestana = destino?.closest("[data-pestana]") ?? null;
  // Un destino que existe fuera de las pestañas (#principal): se deja la que hay.
  if (destino && !pestana && actual) return;
  if (!pestana || pestana.hidden) pestana = document.getElementById(INICIO);
  if (!pestana) return;

  for (const p of document.querySelectorAll("[data-pestana]")) p.classList.toggle("activa", p === pestana);
  document.documentElement.dataset.pestanaActiva = pestana.id;
  for (const a of enlaces()) {
    if (pestanaDe(a.hash) === pestana) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  actual = pestana;
  medir();

  if (porUsuario) {
    const seccion = interior(destino, pestana);
    if (seccion) seccion.scrollIntoView();
    else scrollTo(0, 0);
    // El foco, al título: el lector de pantalla anuncia la pestaña nueva.
    const titulo = (seccion ?? pestana).querySelector("h1, h2");
    if (titulo) {
      titulo.tabIndex = -1;
      titulo.focus({ preventScroll: true });
    }
  }
  document.dispatchEvent(new CustomEvent("sarcae:pestana", { detail: { id: pestana.id, porUsuario } }));
}

// Con un enlace directo a una pestaña, el navegador baja hasta su elemento al cargar, y vuelve
// a bajar mientras la página crece con los datos: la cabecera queda fuera de la vista. Se sube
// al cargar y otra vez cuando los módulos ya pintaron, salvo si el enlace era a una sección
// interior o la persona ya se movió por la página.
let movida = false;
function arriba() {
  const destino = destinoDe(location.hash);
  if (!movida && destino && actual && !interior(destino, actual)) scrollTo(0, 0);
}

export function preparar() {
  mostrar(location.hash, false);
  addEventListener("hashchange", () => mostrar(location.hash, true));
  for (const tipo of ["wheel", "touchmove", "keydown", "pointerdown"]) {
    addEventListener(tipo, () => { movida = true; }, { once: true, passive: true });
  }
  if (document.readyState === "complete") arriba();
  else addEventListener("load", arriba, { once: true });
  if ("ResizeObserver" in window) {
    const observador = new ResizeObserver(medir);
    for (const s of [".cabecera", ".franja-escuela"]) {
      const n = document.querySelector(s);
      if (n) observador.observe(n);
    }
  }
}

export function iniciar() {
  // Las pestañas que se ven, en el orden de la cabecera; sin material, su enlace se va.
  const orden = [];
  for (const a of enlaces()) {
    const p = pestanaDe(a.hash);
    a.closest("li").hidden = !p || p.hidden;
    if (p && !p.hidden && !orden.some((o) => o.p === p)) orden.push({ p, a });
  }
  // Anterior y Siguiente, al final de cada pestaña de texto. Explorar no lo lleva: ocupa la
  // pantalla, y sus vecinas están en la cabecera.
  orden.forEach(({ p }, i) => {
    if (p.id === "explorar") return;
    const nav = document.createElement("nav");
    nav.className = "pestana-pie";
    nav.setAttribute("aria-label", "Pasar de pestaña");
    const ir = (o, texto) => Object.assign(document.createElement("a"), { href: o.a.hash, className: "boton", textContent: texto });
    if (orden[i - 1]) nav.append(ir(orden[i - 1], `← ${orden[i - 1].a.textContent}`));
    if (orden[i + 1]) nav.append(ir(orden[i + 1], `${orden[i + 1].a.textContent} →`));
    p.append(nav);
  });
  // Si la pestaña del enlace quedó oculta (#material sin material), se vuelve a elegir.
  if (actual?.hidden) mostrar(location.hash, false);
  requestAnimationFrame(arriba);
}

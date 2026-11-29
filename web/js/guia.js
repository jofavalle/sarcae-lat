// La guía de la primera visita (orden #127): un <dialog> nativo de index.html con cuatro pasos,
// que se abre solo la primera vez que alguien entra y después con los botones «Cómo se usa»
// (data-abrir-guia), en la cabecera y en el pie. Que ya se vio se guarda en localStorage; sin
// él (navegación privada estricta), la guía se abre en cada visita, y se cierra con Saltar o
// con Esc. El <dialog> modal guarda el foco dentro y lo devuelve al cerrarse. No se imprime
// (imprimir.css). Su CSS es estilo/portada.css.
//
// Un paso con data-objetivo señala lo que explica (orden #134): la caja se pone a su lado, con
// una flecha, y .guia-senal lo recorta del velo. Si no se ve ninguno de sus selectores, o no
// cabe la caja a ningún lado, la guía se queda centrada, como el primer paso.

const VISTA = "sarcae-guia-vista";
const MARGEN = 12; // de la caja al borde de la pantalla
const SEPARA = 14; // de la caja a lo que señala, sitio para la flecha
const HOLGURA = 6; // del recorte alrededor de lo que señala

const visible = (el) => {
  const r = el?.getBoundingClientRect();
  return r && r.width > 0 && r.height > 0 && r.bottom > 0 && r.right > 0 && r.top < innerHeight && r.left < innerWidth;
};
const entre = (v, min, max) => Math.min(Math.max(v, min), Math.max(min, max));

// Coloca la caja junto a lo que señala el paso: debajo, encima, a la izquierda o a la derecha,
// en el primer lado donde quepa entera.
function situar(dialogo, paso, senal) {
  const objetivos = (paso.dataset.objetivo || "").split(",").map((s) => s.trim()).filter(Boolean);
  let el = objetivos.map((s) => document.querySelector(s)).find((e) => e?.getClientRects().length);
  if (el && !visible(el)) el.scrollIntoView({ block: "nearest" });
  if (!visible(el)) el = null;
  dialogo.classList.toggle("situada", Boolean(el));
  dialogo.style.left = dialogo.style.top = "";
  dialogo.removeAttribute("data-lado");
  if (!el) return;

  // Lo que señala, recortado a la pantalla: un globo más alto que ella se señala hasta su borde.
  const b = el.getBoundingClientRect();
  const left = Math.max(b.left, HOLGURA), top = Math.max(b.top, HOLGURA);
  const right = Math.min(b.right, innerWidth - HOLGURA), bottom = Math.min(b.bottom, innerHeight - HOLGURA);
  const r = { left, top, right, bottom, width: right - left, height: bottom - top };
  Object.assign(senal.style, {
    left: `${r.left - HOLGURA}px`, top: `${r.top - HOLGURA}px`,
    width: `${r.width + 2 * HOLGURA}px`, height: `${r.height + 2 * HOLGURA}px`,
  });
  const d = dialogo.getBoundingClientRect();
  const fuera = HOLGURA + SEPARA;
  const lado = [
    ["abajo", innerHeight - r.bottom - fuera >= d.height + MARGEN],
    ["arriba", r.top - fuera >= d.height + MARGEN],
    ["izquierda", r.left - fuera >= d.width + MARGEN],
    ["derecha", innerWidth - r.right - fuera >= d.width + MARGEN],
  ].find(([, cabe]) => cabe)?.[0];
  if (!lado) {
    // Sin sitio al lado: centrada, con lo que señala recortado igual.
    dialogo.style.left = `${(innerWidth - d.width) / 2}px`;
    dialogo.style.top = `${(innerHeight - d.height) / 2}px`;
    return;
  }
  let x, y, flecha;
  if (lado === "abajo" || lado === "arriba") {
    x = entre(r.left + r.width / 2 - d.width / 2, MARGEN, innerWidth - d.width - MARGEN);
    y = lado === "abajo" ? r.bottom + fuera : r.top - fuera - d.height;
    flecha = entre(r.left + r.width / 2 - x, 24, d.width - 24);
  } else {
    y = entre(r.top + r.height / 2 - d.height / 2, MARGEN, innerHeight - d.height - MARGEN);
    x = lado === "izquierda" ? r.left - fuera - d.width : r.right + fuera;
    flecha = entre(r.top + r.height / 2 - y, 24, d.height - 24);
  }
  dialogo.dataset.lado = lado;
  dialogo.style.left = `${x}px`;
  dialogo.style.top = `${y}px`;
  dialogo.style.setProperty("--flecha", `${flecha}px`);
}

export function iniciar() {
  const dialogo = document.getElementById("guia");
  if (!dialogo?.showModal) return;
  const pasos = [...dialogo.querySelectorAll("[data-paso]")];
  const cuenta = document.getElementById("guia-cuenta");
  const anterior = dialogo.querySelector('[data-guia="anterior"]');
  const siguiente = dialogo.querySelector('[data-guia="siguiente"]');
  const senal = dialogo.querySelector(".guia-senal");
  let i = 0;

  const pintar = () => {
    pasos.forEach((p, j) => { p.hidden = j !== i; });
    cuenta.textContent = `Paso ${i + 1} de ${pasos.length}`;
    anterior.disabled = i === 0;
    siguiente.textContent = i === pasos.length - 1 ? "Empezar" : "Siguiente";
    if (dialogo.open) situar(dialogo, pasos[i], senal);
  };
  const abrir = () => {
    i = 0;
    if (!dialogo.open) dialogo.showModal();
    pintar();
  };
  const resituar = () => { if (dialogo.open) situar(dialogo, pasos[i], senal); };
  addEventListener("resize", resituar);
  addEventListener("scroll", resituar, { capture: true, passive: true });

  anterior.addEventListener("click", () => {
    i = Math.max(0, i - 1);
    pintar();
    // Al primer paso, Anterior se desactiva: el foco pasa a Siguiente.
    if (anterior.disabled) siguiente.focus();
  });
  siguiente.addEventListener("click", () => {
    if (i < pasos.length - 1) {
      i += 1;
      pintar();
    } else {
      dialogo.close();
    }
  });
  dialogo.addEventListener("close", () => {
    try { localStorage.setItem(VISTA, "1"); } catch { /* sin almacenamiento */ }
  });
  for (const b of document.querySelectorAll("[data-abrir-guia]")) b.addEventListener("click", abrir);

  let vista = false;
  try { vista = localStorage.getItem(VISTA) === "1"; } catch { /* se enseña */ }
  if (!vista) abrir();
}

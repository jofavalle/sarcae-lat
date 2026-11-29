// La guía de la primera visita (orden #127): un <dialog> nativo de index.html con cuatro pasos,
// que se abre solo la primera vez que alguien entra y después con los botones «Cómo se usa»
// (data-abrir-guia), en la cabecera y en el pie. Que ya se vio se guarda en localStorage; sin
// él (navegación privada estricta), la guía se abre en cada visita, y se cierra con Saltar o
// con Esc. El <dialog> modal guarda el foco dentro y lo devuelve al cerrarse. No se imprime
// (imprimir.css). Su CSS es estilo/portada.css.

const VISTA = "sarcae-guia-vista";

export function iniciar() {
  const dialogo = document.getElementById("guia");
  if (!dialogo?.showModal) return;
  const pasos = [...dialogo.querySelectorAll("[data-paso]")];
  const cuenta = document.getElementById("guia-cuenta");
  const anterior = dialogo.querySelector('[data-guia="anterior"]');
  const siguiente = dialogo.querySelector('[data-guia="siguiente"]');
  let i = 0;

  const pintar = () => {
    pasos.forEach((p, j) => { p.hidden = j !== i; });
    cuenta.textContent = `Paso ${i + 1} de ${pasos.length}`;
    anterior.disabled = i === 0;
    siguiente.textContent = i === pasos.length - 1 ? "Empezar" : "Siguiente";
  };
  const abrir = () => {
    i = 0;
    pintar();
    if (!dialogo.open) dialogo.showModal();
  };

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

// El mapa del entorno de la escuela, en 2D y en 3D (orden #66). Este archivo es lo único del
// mapa que entra en la primera pantalla: activa el mando de la vista, avisa de lo que pesa y,
// al elegir 2D o 3D, carga con import() ./mapa-vista.js, que trae MapLibre GL JS y las capas
// de la escuela (ADR-001). Las piezas puras del estilo están en ./mapa-capas.js.
//
// Punto de montaje: #mapa, dentro de .lienzo, oculto mientras estado.vista es "maqueta", y
// #mapa-notas, en la columna lateral de Explorar, para la leyenda y el texto (orden #127). Las
// capas y la vista siguen al estado (ctx): la capa elige qué se ve encima del relieve, y la
// hora y el día, la luz de los volúmenes en 3D. Su CSS es estilo/mapa.css.
//
// MapLibre se carga solo cuando se pide (ADR-001, cambio de la #127): al elegir 2D o 3D, al
// entrar en Explorar desde la página (el evento sarcae:pestana de ./pestanas.js) o al llegar
// desde una escuela de la portada, que deja el indicador PEDIDO en sessionStorage. Con un
// enlace directo, el mapa espera a su botón, que dice lo que pesa.

const PESO = "unos 470 KB";
export const PEDIDO = "sarcae-abrir-mapa";

export function iniciar(ctx) {
  const montaje = document.getElementById("mapa");
  if (!montaje) return;
  const notas = document.getElementById("mapa-notas");
  const vista = document.querySelector('input[name="vista"]')?.closest("fieldset");
  if (vista) vista.disabled = false;
  const nota = document.getElementById("mandos-nota");
  if (nota) nota.textContent = `La hora, el día y la capa mueven la maqueta genérica y el mapa. El mapa 2D y el 3D descargan la primera vez MapLibre, ${PESO}, y las capas de la escuela.`;

  // El mapa no se monta en una pestaña oculta: MapLibre mediría un lienzo de 0 × 0.
  const enExplorar = () => document.getElementById("explorar")?.classList.contains("activa") ?? true;
  const ver = (estado) => {
    montaje.hidden = estado.vista === "maqueta";
    if (notas) notas.hidden = montaje.hidden;
  };

  let modulo = null;
  const abrir = () => {
    if (!enExplorar()) return null;
    modulo ??= import("./mapa-vista.js")
      .then((m) => m.montar(montaje, ctx))
      .catch((error) => {
        console.error(error);
        modulo = null;
        const p = document.createElement("p");
        p.className = "mapa-aviso";
        p.textContent = "No se pudo cargar el mapa. Se puede volver a intentar eligiendo otra vez 2D o 3D; la ficha y la maqueta genérica siguen disponibles.";
        montaje.replaceChildren(p);
        return null;
      });
    return modulo.then((v) => v?.actualizar(ctx.estado));
  };

  ctx.alCambiar((estado, cambiadas) => {
    ver(estado);
    if (!montaje.hidden && (modulo || cambiadas.includes("vista"))) abrir();
  });
  document.addEventListener("sarcae:pestana", (e) => {
    if (e.detail.id === "explorar" && (e.detail.porUsuario || modulo) && ctx.estado.vista !== "maqueta") abrir();
  });

  let pedido = false;
  try {
    pedido = sessionStorage.getItem(PEDIDO) === "1";
    sessionStorage.removeItem(PEDIDO);
  } catch {
    // Sin sessionStorage, el mapa espera a su botón.
  }

  ver(ctx.estado);
  if (ctx.estado.vista === "maqueta") return;
  if (pedido && enExplorar()) {
    abrir();
    return;
  }
  // Si la página se abre ya en 2D o en 3D, desde un enlace, el mapa espera a que se pida: así
  // se avisa de la descarga antes de hacerla.
  const boton = document.createElement("button");
  boton.type = "button";
  boton.className = "boton boton-accion";
  boton.textContent = `Abrir el mapa (MapLibre, ${PESO})`;
  boton.addEventListener("click", abrir);
  const caja = document.createElement("div");
  caja.className = "mapa-pedir";
  caja.append(boton);
  montaje.replaceChildren(caja);
}

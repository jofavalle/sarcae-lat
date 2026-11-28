// El mapa del entorno de la escuela, en 2D y en 3D (orden #66). Este archivo es lo único del
// mapa que entra en la primera pantalla: activa el mando de la vista, avisa de lo que pesa y,
// al elegir 2D o 3D, carga con import() ./mapa-vista.js, que trae MapLibre GL JS y las capas
// de la escuela (ADR-001). Las piezas puras del estilo están en ./mapa-capas.js.
//
// Punto de montaje: #mapa, dentro de .lienzo, oculto mientras estado.vista es "maqueta". Las
// capas y la vista siguen al estado (ctx): la capa elige qué se ve encima del relieve, y la
// hora y el día, la luz de los volúmenes en 3D. Su CSS es estilo/mapa.css.

const PESO = "unos 470 KB";

export function iniciar(ctx) {
  const montaje = document.getElementById("mapa");
  if (!montaje) return;
  const vista = document.querySelector('input[name="vista"]')?.closest("fieldset");
  if (vista) vista.disabled = false;
  const nota = document.getElementById("mandos-nota");
  if (nota) nota.textContent = `La hora, el día y la capa mueven la maqueta genérica y el mapa. El mapa 2D y el 3D descargan la primera vez MapLibre, ${PESO}, y las capas de la escuela.`;

  let modulo = null;
  const abrir = () => {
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
    montaje.hidden = estado.vista === "maqueta";
    if (!montaje.hidden && (modulo || cambiadas.includes("vista"))) abrir();
  });

  // Si la página se abre ya en 2D o en 3D, desde un enlace, el mapa espera a que se pida: así
  // se avisa de la descarga antes de hacerla.
  if (ctx.estado.vista !== "maqueta") {
    const boton = document.createElement("button");
    boton.type = "button";
    boton.className = "boton boton-accion";
    boton.textContent = `Abrir el mapa (MapLibre, ${PESO})`;
    boton.addEventListener("click", abrir, { once: true });
    const caja = document.createElement("div");
    caja.className = "mapa-pedir";
    caja.append(boton);
    montaje.replaceChildren(caja);
    montaje.hidden = false;
  }
}

// El asistente (orden #73): pregunta a la Function de api/asistente y, si la IA no
// responde, enseña las respuestas de reserva que escribió el equipo, que viven en
// datos/comun/reserva.json y están siempre visibles como preguntas frecuentes.
//
// Punto de montaje: #preguntar, la sección con el formulario. Su CSS es
// estilo/asistente.css.

const FRASE_RESERVA =
  "El asistente con IA no está disponible en este sitio; estas respuestas las escribió el equipo";
const ESPERA_MS = 10_000;

function el(nombre, attrs = {}, ...hijos) {
  const n = document.createElement(nombre);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "texto") n.textContent = v;
    else n.setAttribute(k, v);
  }
  n.append(...hijos);
  return n;
}

const url = (ruta) => new URL(`../${ruta}`, import.meta.url).href;

export function iniciar(ctx) {
  const seccion = document.getElementById("preguntar");
  const formulario = seccion?.querySelector("form.pregunta");
  const entrada = document.getElementById("texto-pregunta");
  const boton = formulario?.querySelector("button[type=submit]");
  const estado = document.getElementById("preguntar-estado");
  if (!seccion || !formulario || !entrada || !boton || !estado) return;

  const frecuentes = el("div", { class: "frecuentes" });
  const respuesta = el("p", { class: "respuesta", "aria-live": "polite" });
  formulario.before(frecuentes);
  formulario.after(respuesta);

  // La verificación de edad es declarativa en esta maqueta (decisión #72, opción c): el LLM
  // responde solo a docente y dirección, que confirman ser mayores de edad con la casilla.
  // En un despliegue real iría una verificación institucional. Estudiantes ve solo la
  // reserva: su texto libre no se envía.
  const adulto = el("input", { type: "checkbox", id: "asistente-adulto" });
  const filaAdulto = el("label", { class: "adulto-fila" }, adulto,
    el("span", { texto: "Confirmo que soy docente o personal de dirección y tengo más de 18 años." }));
  const notaAdulto = el("p", { class: "nota", texto:
    "La confirmación de edad es declarativa en esta maqueta; en un despliegue real iría una verificación institucional." });
  const notaEstudiante = el("p", { class: "nota", texto:
    "Con este registro se responde con las preguntas frecuentes de arriba, que escribió el equipo." });
  formulario.append(filaAdulto, notaAdulto, notaEstudiante);

  const pintarPorRegistro = () => {
    const estudiante = ctx.estado.registro === "estudiante";
    filaAdulto.hidden = estudiante;
    notaAdulto.hidden = estudiante;
    notaEstudiante.hidden = !estudiante;
    entrada.disabled = estudiante;
    boton.disabled = estudiante || (adulto.hidden ? false : !adulto.checked);
  };
  adulto.addEventListener("change", pintarPorRegistro);

  let reserva = null;
  let pedida = null;
  const cargarReserva = async () => {
    pedida ??= fetch(url("datos/comun/reserva.json"))
      .then((r) => (r.ok ? r.json() : null))
      .catch(() => null);
    reserva = await pedida;
    return reserva;
  };

  const pintarFrecuentes = () => {
    const lista = reserva?.registros?.[ctx.estado.registro] ?? [];
    frecuentes.replaceChildren(
      el("h3", { class: "frecuentes-titulo", texto: "Preguntas frecuentes" }),
      ...lista.map(({ pregunta, respuesta: texto }) =>
        el("details", { class: "frecuente" },
          el("summary", { texto: pregunta }),
          el("p", { texto })),
      ),
    );
  };

  // Con la reserva enseñada por fallo se repite la frase de aviso.
  const mostrarReserva = () => {
    estado.textContent = FRASE_RESERVA;
    estado.classList.remove("hueco");
    pintarFrecuentes();
    frecuentes.scrollIntoView({ block: "nearest" });
  };

  cargarReserva().then(pintarFrecuentes);
  estado.textContent = "El asistente responde desde la ficha de la escuela; si la IA no está disponible, se usan las preguntas frecuentes de arriba.";
  pintarPorRegistro();

  ctx.alCambiar((_, cambiadas) => {
    if (cambiadas.includes("registro")) {
      pintarFrecuentes();
      pintarPorRegistro();
    }
  });

  formulario.addEventListener("submit", async (e) => {
    e.preventDefault();
    const pregunta = entrada.value.trim();
    if (!pregunta) return;

    boton.disabled = true;
    respuesta.textContent = "";
    const control = new AbortController();
    const cronometro = setTimeout(() => control.abort(), ESPERA_MS);
    try {
      const r = await fetch(url("api/asistente"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          pregunta,
          registro: ctx.estado.registro,
          escuela: ctx.estado.escuela,
        }),
        signal: control.signal,
      });
      if (!r.ok) {
        mostrarReserva();
        return;
      }
      const datos = await r.json();
      if (typeof datos?.respuesta !== "string" || !datos.respuesta.trim()) {
        mostrarReserva();
        return;
      }
      estado.textContent = "";
      respuesta.textContent = datos.respuesta;
    } catch {
      mostrarReserva();
    } finally {
      clearTimeout(cronometro);
      boton.disabled = false;
    }
  });
}

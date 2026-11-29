// El asistente (orden #73): pregunta a la Function de api/asistente y, si la IA no
// responde, enseña las respuestas de reserva que escribió el equipo, que viven en
// datos/comun/reserva.json y están siempre visibles como preguntas frecuentes. Para docente
// y dirección enseña además la demostración: tres preguntas de prevención con la respuesta
// ya escrita, en datos/comun/demostracion.json.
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

  // La consulta va arriba, centrada; la respuesta, justo debajo de la barra, y las preguntas
  // frecuentes, al final de la sección, después de la demostración.
  estado.setAttribute("aria-live", "polite");
  const frecuentes = el("div", { class: "frecuentes" });
  const respuesta = el("p", { class: "respuesta", "aria-live": "polite" });
  const demo = document.getElementById("preguntar-demostracion");
  (demo ?? estado).after(frecuentes);
  formulario.after(respuesta);

  // La verificación de edad es declarativa en esta maqueta (decisión #72, opción c): el LLM
  // responde solo a docente y dirección, que declaran su fecha de nacimiento. En un
  // despliegue real iría una verificación institucional. Estudiantes ve solo la reserva:
  // su texto libre no se envía.
  // La fecha va encima de la barra, porque «Preguntar» no se habilita sin ella, y mientras
  // falte, avisoFecha lo dice junto al botón.
  const nacimiento = el("input", { type: "date", id: "asistente-nacimiento" });
  const filaAdulto = el("label", { class: "adulto-fila" },
    el("span", {},
      el("strong", { texto: "Antes de preguntar," }),
      " indica tu fecha de nacimiento (el registro docente y de dirección es para mayores de edad):"),
    nacimiento);
  const notaAdulto = el("p", { class: "nota nota-adulto", texto:
    "La fecha es declarativa en esta maqueta; en un despliegue real iría una verificación institucional." });
  const avisoFecha = el("p", { class: "nota aviso-fecha", id: "asistente-aviso-fecha", "aria-live": "polite" });
  const notaEstudiante = el("p", { class: "nota", texto:
    "Con este registro se responde con las preguntas frecuentes de más abajo, que escribió el equipo." });
  formulario.prepend(filaAdulto, notaAdulto);
  formulario.querySelector(".pregunta-fila")?.after(avisoFecha);
  formulario.append(notaEstudiante);
  boton.setAttribute("aria-describedby", avisoFecha.id);

  // valueAsDate da la medianoche UTC del día elegido, así que esa fecha se lee en UTC; el día
  // de hoy, en cambio, es el de quien consulta: en UTC, en El Salvador desde las 18:00
  // contaría como mayor de edad quien cumple 18 al día siguiente.
  const mayorDeEdad = () => {
    const f = nacimiento.valueAsDate;
    if (!f) return false;
    const hoy = new Date();
    let edad = hoy.getFullYear() - f.getUTCFullYear();
    if (hoy.getMonth() < f.getUTCMonth() ||
        (hoy.getMonth() === f.getUTCMonth() && hoy.getDate() < f.getUTCDate())) {
      edad -= 1;
    }
    return edad >= 18;
  };

  // La demostración: tres preguntas de prevención con la respuesta ya escrita, solo para
  // docente y dirección (#72). No llaman al modelo. Las preguntas están en el HTML, y
  // datos/comun/demostracion.json se pide al pulsar la primera, para no cargar la primera
  // pantalla. Al cambiar de escuela se recarga la página, así que la escuela no cambia aquí.
  const ORIGEN_DEMO = {
    equipo: "Respuesta de demostración, escrita por el equipo a partir de la ficha de la escuela.",
    modelo: "Respuesta de demostración, grabada del modelo.",
  };
  let pedidaDemo = null;
  demo?.addEventListener("click", async (e) => {
    const b = e.target.closest("button[data-demo]");
    if (!b) return;
    pedidaDemo ??= fetch(url("datos/comun/demostracion.json"))
      .then((r) => (r.ok ? r.json() : null))
      .catch(() => null);
    const datos = await pedidaDemo;
    if (!datos) pedidaDemo = null;
    const p = datos?.prompts?.find((x) => x.id === b.dataset.demo);
    const r = p?.respuestas?.[ctx.estado.escuela];
    entrada.value = p?.pregunta ?? b.textContent;
    if (!r) {
      mostrarReserva();
      return;
    }
    estado.textContent = ORIGEN_DEMO[r.origen] ?? ORIGEN_DEMO.equipo;
    estado.classList.remove("hueco");
    respuesta.textContent = r.texto;
    // La respuesta sale arriba, bajo la barra con la pregunta: se sube hasta ella.
    formulario.scrollIntoView({ block: "start" });
  });

  const pintarPorRegistro = () => {
    const estudiante = ctx.estado.registro === "estudiante";
    if (demo) demo.hidden = estudiante;
    filaAdulto.hidden = estudiante;
    notaAdulto.hidden = estudiante;
    notaEstudiante.hidden = !estudiante;
    entrada.disabled = estudiante;
    boton.disabled = estudiante || (filaAdulto.hidden ? false : !mayorDeEdad());
    const pideFecha = !estudiante && !mayorDeEdad();
    filaAdulto.classList.toggle("pendiente", pideFecha);
    avisoFecha.hidden = !pideFecha;
    avisoFecha.textContent = !pideFecha ? ""
      : nacimiento.value ? "«Preguntar» se habilita solo con una fecha de nacimiento de una persona mayor de edad."
      : "Para habilitar «Preguntar», indica primero tu fecha de nacimiento, arriba.";
  };
  nacimiento.addEventListener("input", pintarPorRegistro);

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
  estado.textContent = "El asistente responde desde la ficha de la escuela; si la IA no está disponible, se usan las preguntas frecuentes de más abajo.";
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
      // Las preguntas cruciales y las emergencias tienen respuesta fija, que no viene del modelo.
      estado.textContent = datos.origen === "equipo" ? "Esta respuesta la escribió el equipo." : "";
      respuesta.textContent = datos.respuesta;
    } catch {
      mostrarReserva();
    } finally {
      clearTimeout(cronometro);
      pintarPorRegistro();
    }
  });
}

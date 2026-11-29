// La pantalla completa de Explorar (orden #127): el botón #pantalla-completa, en la barra junto
// a la vista, pone a pantalla completa la pestaña entera, con la escena (la maqueta, el mapa 2D
// o el 3D), el recorrido y los mandos, para que todo siga a mano. Donde el navegador no tiene
// la API (el iPhone), la pestaña se vuelve una capa fija que tapa la página, y se sale con Esc
// o con el mismo botón. Al cambiar de pestaña, se sale.
//
// MapLibre se ajusta solo al nuevo tamaño (mira su contenedor con ResizeObserver), y la maqueta
// llena el lienzo con su proporción. El CSS está en estilo/base.css.

export function iniciar() {
  const boton = document.getElementById("pantalla-completa");
  const zona = document.getElementById("explorar");
  if (!boton || !zona) return;
  const pedir = zona.requestFullscreen ?? zona.webkitRequestFullscreen;
  const salirApi = document.exitFullscreen ?? document.webkitExitFullscreen;
  const enApi = () => (document.fullscreenElement ?? document.webkitFullscreenElement) === zona;
  const enCapa = () => zona.classList.contains("pantalla-completa");

  const pintar = () => {
    boton.textContent = enApi() || enCapa() ? "Salir de pantalla completa" : "Pantalla completa";
    document.documentElement.classList.toggle("sin-desplazar", enCapa());
  };
  const capa = (si) => {
    zona.classList.toggle("pantalla-completa", si);
    pintar();
  };
  const salir = () => {
    if (enCapa()) capa(false);
    else if (enApi()) salirApi?.call(document);
  };

  boton.addEventListener("click", () => {
    if (enApi() || enCapa()) return salir();
    if (!pedir) return capa(true);
    // webkitRequestFullscreen no devuelve una promesa; requestFullscreen puede rechazarse.
    Promise.resolve(pedir.call(zona)).catch((error) => {
      console.warn("La pantalla completa no se pudo abrir; se usa la capa fija:", error?.message ?? error);
      capa(true);
    });
  });
  document.addEventListener("fullscreenchange", pintar);
  document.addEventListener("webkitfullscreenchange", pintar);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && enCapa()) capa(false);
  });
  document.addEventListener("sarcae:pestana", (e) => {
    if (e.detail.id !== "explorar") salir();
  });
}

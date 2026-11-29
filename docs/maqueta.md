# La maqueta de SARCAE-LAT

Material del equipo Itzpapálotl bajo [CC BY 4.0](../LICENSE-CC-BY-4.0.txt).

## Qué es

En **Explorar**, la vista **Maqueta** muestra una escuela tipo en C, de dos plantas y abierta al norte, con un patio techado y un patio central en terrazas atravesado por un canal. Su forma de conjunto se inspira en la de una escuela de San Pablo Tacachico. El dibujo generaliza esa forma y el sol y las sombras se calculan para la ubicación de la escuela seleccionada.

La vista **3D** del mapa y el archivo **STL** de cada sede representan el relieve del entorno y los edificios como volúmenes exteriores. Por la seguridad de quienes estudian y trabajan en las escuelas, las dos maquetas omiten planos, distribución interior, puertas y accesos de las sedes concretas.

## Cómo usarla en clase en 25 minutos

**3 minutos · Abrir la escuela.** En la [demo de SARCAE-LAT](https://sarcae-lat.pages.dev/), elige la **88118** en la portada y selecciona el registro **Docente**. En **Explorar**, ubica el panel **Recorrido** junto a la escena.

**14 minutos · Recorrer las siete paradas.** Empieza en la primera y pulsa **Siguiente**. Dedica dos minutos por parada a mirar la escena y conversar sobre la pregunta del panel. La pestaña **Recorrido** reúne los mismos textos.

1. **Dónde está la escuela.** Ubica la sede en su entorno.
2. **El calor en horario de clase.** Compara las horas de clase por encima de 27 °C entre los dos periodos.
3. **La sombra del patio y los aleros.** Busca qué zonas quedan a la sombra a la hora indicada.
4. **La superficie caliente vista desde el satélite.** Compara superficies en el mapa y piensa cómo observarlas en la escuela.
5. **La lluvia intensa.** Lee el umbral de lluvia diaria y compara cuántos días al año lo superan en los dos periodos.
6. **Por dónde tiende a correr el agua.** Compara las líneas y los puntos bajos del mapa con lo que se observa cuando llueve.
7. **Qué revisar o preparar.** Elige algo que el grupo quiera observar y con quién lo conversaría.

**8 minutos · Probar las tres situaciones.** En **Explorar**, selecciona la vista **Maqueta** y elige una opción en **Situaciones para conversar**.

| Situación | Qué hacer | Pregunta para conversar |
|---|---|---|
| Calor en la jornada | Mueve **Hora del sol** de la mañana a la tarde. Observa cómo cambia el acumulado de horas de sol directo desde las 7:00 en el patio y los techos. | ¿Qué actividades conviene mover a las primeras horas del día en los meses de más calor? |
| Lluvia intensa | Elige el episodio del 15 de octubre de 2011 (117,6 mm en el día, según ERA5 para la zona de la 88118) y mueve **Hora de la lluvia**. Compara la lectura horaria y el acumulado con el dibujo del agua que baja al canal de la escuela tipo. | ¿Coinciden los lugares donde el agua tiende a juntarse con los que se encharcan en la escuela, y qué conviene revisar ahí? |
| Evacuación por dos rutas (opción **Evacuación**) | Compara los tramos al sol y activa **Después de una lluvia fuerte**. Desde el pie de la escalera hasta el patio techado, la ruta A rodea el canal por el ala oeste (34 m) y la B cruza por la losa (15 m, 5 m en la zona baja). Ambas rutas son hipotéticas y pertenecen a la escuela tipo. | ¿Qué cambia en cada ruta a esta hora, o después de una lluvia fuerte, y qué preguntarían al revisar el plan de evacuación del centro? |

Pide al grupo que cierre con una observación y una pregunta que quiera llevar a su escuela.

## De qué datos sale

| Fuente | Licencia que usa el proyecto | Qué aporta |
|---|---|---|
| NASADEM HGT v001 | CC0 1.0 | Elevaciones para el relieve del mapa y del STL, y para calcular la escorrentía del mapa. |
| Google Open Buildings v3 | CC BY 4.0 | Contornos exteriores de los edificios del mapa y del STL. Dos contornos generalizados sirven de referencia al dibujo de la escuela tipo. |
| Google Open Buildings 2.5D Temporal | CC BY 4.0 | Alturas estimadas por satélite para los volúmenes. |
| Landsat 8 y 9, Collection 2, Level-2 | Dominio público | Temperatura de superficie en la capa de calor del mapa. |
| ESA WorldCover | CC BY 4.0 | Cobertura del suelo en el mapa. |
| ERA5, serie horaria por punto | CC BY 4.0 | Episodios históricos de lluvia que se pueden recorrer hora a hora. |

El relieve y los volúmenes son la geometría del STL. El script `src/agua.py` (código propio bajo MIT) deriva líneas de escorrentía y puntos bajos a partir de la pendiente de NASADEM. El canal, la zona baja y las rutas de la escuela tipo son parte del dibujo didáctico. Consulta la [tabla de fuentes y licencias del README](../README.md#fuentes-y-licencias) y la [licencia del código](../LICENSE).

## Cómo se genera

Ejecuta desde la raíz del repositorio con las dependencias de `requirements.txt` instaladas en el entorno virtual. Los comandos usan los recortes versionados de `recortes/` y el dibujo del equipo. La regeneración funciona sin cuentas.

1. **Relieve del mapa.** Genera las teselas de cada sede desde su recorte de NASADEM. Los rangos comprueban las alturas, en metros. Cada carpeta indicada con `--salida` debe estar vacía o ser nueva.

   ```sh
   python -m src.relieve --escuela sv-88118 --desde-recorte --precision-m 0.25 --altura-esperada 150-600 --salida data/processed/maqueta-relieve/sv-88118
   python -m src.relieve --escuela co-nicolas-esguerra --desde-recorte --precision-m 0.25 --altura-esperada 2500-2700 --salida data/processed/maqueta-relieve/co-nicolas-esguerra
   python -m src.relieve --escuela ve-rafael-maria-baralt --desde-recorte --precision-m 0.25 --altura-esperada 0-100 --salida data/processed/maqueta-relieve/ve-rafael-maria-baralt
   ```

2. **Capas del mapa.** Genera los edificios, el calor de superficie y la cobertura con el primer comando. El segundo genera la capa de agua a partir del recorte de elevaciones.

   ```sh
   python -m src.capas --todas
   python -m src.agua --todas
   ```

3. **STL de las tres sedes.** Combina el recorte de elevaciones con los edificios que produjo el paso anterior.

   ```sh
   python -m src.stl --todas
   python -m src.stl --todas --comprobar
   ```

4. **Escuela tipo en pantalla.** Genera la geometría, la zona baja y las rutas a partir de `docs/maqueta/escuela-tipo.json` y las definiciones del script. La salida es `web/datos/comun/maqueta-generica.json`.

   ```sh
   python -m src.maqueta_generica
   ```

5. **Episodios históricos.** Para regenerar los que usa el selector de lluvia, calcula los indicadores con los recortes de ERA5 y la altitud de cada sede que consta en su relieve versionado.

   ```sh
   python -m src.indicadores --escuela sv-88118
   python -m src.indicadores --escuela co-nicolas-esguerra
   python -m src.indicadores --escuela ve-rafael-maria-baralt
   ```

El [contrato de datos](contrato-datos.md#la-maqueta-en-stl) describe el STL y sus metadatos.

## Cómo descargar y ver el STL

En la ficha de la sede, abre **Material** y pulsa **Maqueta para imprimir en 3D** para descargar el STL. Ábrelo en un visor 3D, interpreta las unidades como milímetros y compara el ancho, el fondo y la altura total con la tabla. La entrega y la validación de esta maqueta son virtuales.

| Escuela | Lado | Escala | Dimensiones (mm) | Tamaño (bytes) | Exageración vertical | Edificios | Fuente de las cifras |
|---|---:|---|---|---:|---:|---:|---|
| 88118 | 200 mm | 1:5000 | 200 × 200 × 17,5 | 1 678 284 | ×2 | 843 | `web/datos/sv-88118/maqueta-stl.json` |
| Nicolás Esguerra | 200 mm | 1:5000 | 200 × 200 × 29,1 | 1 274 884 | ×2 | 276 | `web/datos/co-nicolas-esguerra/maqueta-stl.json` |
| Rafael María Baralt | 200 mm | 1:5000 | 200 × 200 × 19,0 | 1 273 684 | ×2 | 262 | `web/datos/ve-rafael-maria-baralt/maqueta-stl.json` |

## Límites

Consulta los [límites de la herramienta](material/limites.md) para distinguir la escala zonal de ERA5, la temperatura de superficie de Landsat y las alturas estimadas de los edificios. La capa de agua del mapa usa un relieve de unos 30 m de resolución. Sus líneas y puntos bajos sirven para preguntar qué observar en el terreno. En la escuela tipo, la lluvia animada y el agua junto al canal ilustran el recorrido del agua sin calcular caudal ni profundidad.

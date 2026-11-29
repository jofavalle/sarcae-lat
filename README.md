# SARCAE-LAT

Sistema de aprendizaje sobre riesgos de calor y agua en escuelas latinoamericanas. Reto 10 de
CoAfina 2026, equipo Itzpapálotl.

Es una herramienta para revisar, preparar y conversar. Para cada escuela cuenta qué pasa (el clima
de la zona con ERA5 desde 1940), dónde (el mapa del entorno) y qué preparar (el plan de la parada 7
del recorrido, #131), con una maqueta para conversar y un asistente que responde sobre su ficha.

- **Demo:** https://sarcae-lat.pages.dev/, en Cloudflare Pages, con el asistente.
- **Reserva:** https://jofavalle.github.io/sarcae-lat/, en GitHub Pages. Es la misma página, sin
  el asistente, que necesita la Function de Cloudflare.
- **Video:** el enlace llega con la orden del video (#81).

## Cómo cumple el reto

El reto pide «ficha de un centro o comunidad, análisis reproducible con datos reales de ERA5,
mapa y material educativo claro, más una maqueta digital interactiva documentada y explicación
de sus límites», y lo evalúa por los datos reales, el mensaje claro, la maqueta, la novedad y el
uso de la IA (`docs/PLAN.md`, sección 1).

| Entregable o criterio | Dónde se ve en la demo | Qué lo prueba en el repositorio |
|---|---|---|
| La ficha | La portada, al elegir una de las tres escuelas; el panel «Qué revisar o preparar, y de qué conversar» de **Explorar**, y **Clima** | `web/datos/<escuela>/`, con el formato de `docs/contrato-datos.md`, que comprueba `python -m src.contrato --todas` |
| El análisis reproducible con ERA5 | **Clima**: la serie desde 1940 y los tres indicadores, cada uno con sus dos periodos | Los recortes de `recortes/<escuela>/era5/`, `src/indicadores.py`, el entorno fijado en `requirements.txt` y `python -m src.generar --todas --comprobar` ([Cómo reproducirlo](#cómo-reproducirlo)) |
| El mapa | **Explorar**, en **Mapa 2D** y en **3D**: el calor de la superficie, por dónde tiende a correr el agua, la cobertura del suelo y los edificios | `src/capas.py` y `src/agua.py`. En la 88118, un anegamiento documentado queda a 22,6 m de una línea de escorrentía de la capa (`docs/pruebas/agua-sv-88118.md`) |
| El material educativo | Los tres registros (Estudiante, Docente y Dirección), **Recorrido**, **Glosario** y los PDF de **Material** | `docs/material/`: el recorrido de cada escuela, los límites, el glosario y el [plan de preparación](docs/material/plan-preparacion.md). Los 9 PDF de `web/material/` los imprime `src/imprimir.py` |
| La maqueta interactiva, documentada | **Explorar**, en **Maqueta**: la escuela tipo con el sol, la sombra y tres situaciones para conversar. El **3D** del entorno, y el STL de cada escuela en **Material** | La [guía de la maqueta](docs/maqueta.md): qué es, de qué datos sale, cómo usarla en clase y cómo imprimirla. La generan `src/maqueta_generica.py` y `src/stl.py` |
| Los límites | **Límites y fuentes**, y la nota de cada panel | [Límites](#límites), aquí abajo, y `docs/material/limites.md`, en los tres registros. La comparación con estaciones va en `web/datos/<escuela>/validacion.json` |
| Los datos reales | **Límites y fuentes**, con la versión y la licencia de cada fuente | Cada recorte lleva su fuente, su versión, su licencia, su fecha de descarga y el SHA-256 de cada archivo. Los comprueba `python -m src.recortes --comprobar --todas`. ERA5 es real en las tres escuelas (#102 y #108). Lo único ficticio es el ejemplo del contrato, marcado con `"ejemplo": true` |
| El mensaje claro | La portada y la guía de la primera visita | La prueba de los cinco segundos del PR #98: «sirve para revisar el clima de la escuela». La sesión con un docente de la #76 (`docs/pruebas/docente-20261128.md`): «es para ver qué podemos hacer en la escuela cuando hace mucho calor o cuando llueve fuerte». La auditoría WCAG 2.2 AA, en `docs/pruebas/accesibilidad-20261128.md` |
| La novedad | El selector de escuela y el de registro, y el STL de **Material** | Un solo motor para tres países: `src/generar.py` pasa los mismos generadores, con datos globales, por las tres escuelas de `web/datos/escuelas.json`. Los tres registros están en `docs/material/recorrido/`, y el STL es una maqueta física (`web/datos/<escuela>/maqueta.stl`) |
| El uso de la IA | **Preguntar**: el asistente responde sobre la ficha de la escuela | [Uso de la IA](#uso-de-la-ia): qué hizo la IA en cada PR y qué decidió el equipo (`docs/uso-ia.md`). El asistente está en `functions/api/asistente.js` y en la [ADR-002](docs/decisiones/ADR-002-proveedor-asistente.md) |

## El asistente

En **Preguntar**, el asistente responde en español a las preguntas sobre la escuela elegida, en
el registro de quien pregunta. Lo responde Mistral Small 3.1 24B Instruct, en Workers AI de
Cloudflare, con la ficha de la escuela: su clima, sus indicadores, su recorrido, sus límites y
sus fuentes (`functions/api/asistente.js`). Está activo en la demo y, como la demo, es de uso
demostrativo, tal como lo declaran el sitio y la [ADR-002](docs/decisiones/ADR-002-proveedor-asistente.md).

- **Docente y Dirección** escriben su pregunta en la caja de texto. Son registros para mayores de
  edad, que se declaran con la fecha de nacimiento. Tienen además tres preguntas de prevención en
  botones (el calor en la jornada, la lluvia intensa y la evacuación), con la respuesta escrita
  por el equipo a partir de la ficha. **Estudiante** ve las preguntas frecuentes que escribió el
  equipo.
- **Algunas preguntas tienen respuesta fija**, escrita por el equipo, y no llegan al modelo:
  - una emergencia en curso, que remite al número local de emergencias y a protección civil;
  - los pronósticos, la evaluación de riesgo, las decisiones de evacuar o suspender clases, la
    salud, los datos de personas y el interior de la escuela;
  - la preparación ante las lluvias y el calor, que responde con las preguntas para conversar de
    la ficha.
- **El cupo** es de 60 consultas al día para todo el sitio. Si se acaba, o si el modelo no
  responde, la sección enseña las preguntas frecuentes.
- **La pregunta se envía a Cloudflare** para responderla, así que no se escriben nombres ni datos
  personales.

## Cómo reproducirlo

Hace falta git y Python 3.13 o 3.14. No hace falta ninguna cuenta: los datos salen de los
recortes versionados en `recortes/`.

En bash (Linux o macOS):

```bash
git clone https://github.com/jofavalle/sarcae-lat.git
cd sarcae-lat
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest -q
.venv/bin/python -m src.generar --todas --comprobar
python3 .github/higiene.py
```

En PowerShell 7 (Windows):

```powershell
git clone https://github.com/jofavalle/sarcae-lat.git
cd sarcae-lat
py -m venv .venv && .venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m src.generar --todas --comprobar
py .github/higiene.py
```

Si `py` no existe, como con el Python de la Microsoft Store, se usa `python` en su lugar.

Lo que sale:

- **Las pruebas**, todas en verde. Cuatro se omiten si no está Node, porque importan el módulo
  JavaScript del mapa.
- **`src.generar`** regenera `web/datos/` desde los recortes. Llama, en orden, al relieve, los
  indicadores, las capas, el agua, el recorrido, la validación en la ficha, el STL, el material,
  la maqueta genérica y el ejemplo. Lo hace en una copia temporal, sin `data/`, y compara cada
  archivo con el versionado:
  - los JSON, sin su bloque `generado`, que lleva la hora y el commit;
  - los STL, byte a byte;
  - los PNG, por su cabecera y sus píxeles, porque la compresión depende del zlib de cada Python
    (#80).

  Cada generador sale con `igual a lo versionado`, y al final, `datos en orden`. Sin
  `--comprobar`, escribe en `web/datos/` los archivos que cambian.
- **La higiene** termina con `higiene en orden: N archivos versionados`.

Dos comprobaciones más, también sin cuenta:

- `python -m src.recortes --comprobar --todas`: cada recorte coincide con su manifiesto.
- `python -m src.contrato --todas`: `web/datos/` cumple el contrato de datos.

Para ver el sitio sin conexión: `python -m http.server --directory web 8000`, y abrir
http://localhost:8000. Sin la Function de Cloudflare, **Preguntar** enseña las preguntas
frecuentes.

## Cómo volver a bajar los datos brutos

Esto sí pide una cuenta por fuente. Lo que se baja va a `data/raw/`, que no se versiona y no se
edita: si una carpeta ya existe, los scripts no la tocan. De ahí salen los recortes de
`recortes/`, y después `python -m src.generar --todas` rehace `web/datos/`.

- **ERA5, del Climate Data Store.** Hace falta una cuenta del CDS, aceptar la licencia de
  `reanalysis-era5-single-levels-timeseries` y de `reanalysis-era5-single-levels`, y la clave en
  `~/.cdsapirc`. La cola es por cuenta, y las peticiones van de una en una.

  ```
  python -m src.era5 --lat 13.97567 --lon -89.34056 --nombre sv-88118
  python -m src.era5 --lat 4.63279 --lon -74.122 --nombre co-nicolas-esguerra
  python -m src.era5 --lat 10.67002 --lon -71.62749 --nombre ve-rafael-maria-baralt
  python -m src.era5 --comprobar data/raw/era5/sv-88118 --sede sv
  python -m src.era5_recorte --escuela sv-88118
  ```

  La comprobación y el recorte se repiten en Bogotá (`--sede co`) y en Maracaibo (`--sede ve`).
- **NASADEM, de NASA Earthdata.** Hace falta una cuenta de Earthdata en `~/.netrc`. El segundo
  comando vuelve a escribir `recortes/<escuela>/nasadem/` con su manifiesto, y las teselas en una
  carpeta vacía.

  ```
  python -m src.relieve --descargar --escuela sv-88118
  python -m src.relieve --escuela sv-88118 --salida data/processed/relieve/sv-88118
  ```

- **Landsat, WorldCover y Open Buildings, con Google Earth Engine.** Hace falta una cuenta de
  Earth Engine.
  1. Se pega `gee/recortes.js` en el editor de Earth Engine, con `SEDE` en el slug de la escuela.
  2. Se lanzan sus cinco tareas, que exportan a la carpeta de Drive `sarcae-lat-orden-62`.
  3. De Drive, los archivos se copian a mano a `recortes/<slug>/`, uno por carpeta y con los
     nombres de su manifiesto:
     - `cuadros.geojson` y `escenas.csv`, a `landsat/`;
     - `celdas.csv` y `esquinas.json`, a `worldcover/`. `esquinas.json` es la lista de las cuatro
       esquinas en WGS84 que lee `src/capas.py`;
     - `edificios.geojson`, a `open-buildings/`.
  4. Cada manifiesto se reescribe con el comando que guarda en `generado.comando`, cambiando la
     fecha de descarga.
- **CHIRPS v3.0, con Google Earth Engine.** Se pega `gee/chirps.js` en el editor y se lanzan sus
  tres tareas, que exportan a `sarcae-lat-orden-79`. Los tres CSV se bajan a una carpeta nueva de
  `data/raw/chirps/`:

  ```
  python -m src.chirps_recorte --origen data/raw/chirps/20261128 --fecha-descarga 2026-11-28
  ```

- **Las estaciones** solo sirven para validar ERA5, y sus series no se versionan (#39 y #46).
  - GHCNh, de NCEI, no pide cuenta: `python -m src.ghcnh`.
  - Santa Ana/El Palmar pide la cuenta del CDS: `python -m src.insitu`.

  La métrica la calculan `src.validacion` y `src.validacion_diaria`, y se guarda en
  `experiments/`.

## Método

**ERA5 es la base.** Es un reanálisis: combina un modelo del tiempo con observaciones, entre ellas
las de las estaciones. En la celda de cada escuela, de unos 28 km, se calculan tres indicadores
(#22):

- **Calor:** las horas de clase al año con el aire por encima de 27 °C, de lunes a viernes, de
  07:00 a 17:00 hora local. El aire se corrige por la altura de la escuela con NASADEM
  (`T_local = T_ERA5 − Γ·(z_escuela − z_celda)`, con Γ = 6,5 K/km).
- **Lluvia extrema:** el percentil 99 de la lluvia diaria de 1961 a 1990, y los días de cada año
  que lo superan.
- **Cambio:** los promedios de 1961–1990 frente a los de 1996–2025, y la serie anual desde 1940.

El detalle del entorno sale de datos más finos: Landsat para el calor de la superficie, NASADEM
para la altura y el agua, ESA WorldCover para la cobertura y Google Open Buildings para los
edificios.

**Las estaciones son un control adicional.** ERA5 se compara con las estaciones cercanas: Santa
Ana/El Palmar en la 88118, El Dorado en Bogotá y La Chinita en Maracaibo. El resultado se publica
como límite, en la ficha, y no es una condición para usar ERA5. Así lo dijo el retador (#19):
«Puedes hacer esa comparación pero no es esencial para el objetivo».

**La lluvia la calcula el modelo**, sin pluviómetros en la región. Frente a CHIRPS v3.0, la media
anual de ERA5 de 1981 a 2025 se aparta un −64 % en la 88118, un +12 % en Bogotá y un +119 % en
Maracaibo (`experiments/20261128-lluvia-chirps/`). Por eso se comparan días y no milímetros: cada
fuente cuenta los días que superan su propio percentil 99.

**Límite: en la 88118, el aumento de los días de lluvia muy fuerte sale de ERA5, y CHIRPS no lo
muestra.** Son las medias de días al año sobre el percentil 99 de 1991–2020 de cada fuente
(`dias_sobre_p99` del mismo `metrics.json`):

| Escuela | ERA5, 1981–1995 → 1996–2025 | CHIRPS, 1981–1995 → 1996–2025 |
|---|---|---|
| La 88118 | 2,2 → 4,1 | 3,7 → 3,7 |
| Bogotá | 3,4 → 4,1 | 3,1 → 4,2 |
| Maracaibo | 3,3 → 3,8 | 3,7 → 3,9 |

En Bogotá y Maracaibo las dos fuentes se mueven juntas, y en la 88118 no. CHIRPS no desmiente el
aumento: el primer tramo tiene solo 15 años, y el dato diario de CHIRPS es una péntada repartida
entre sus días (los `limites` del mismo `metrics.json`).

## Límites

Lo que la herramienta no hace y lo que sus datos no pueden decir:

- **No es un pronóstico ni una evaluación oficial de riesgo**: muestra cómo ha sido el clima del lugar desde 1940 y dónde se acumulan el calor y el agua; sus preguntas para conversar no califican a la escuela.
- **ERA5 describe la zona, no la escuela**: es un reanálisis que da un solo valor por celda de unos 28 km de lado; el detalle del entorno sale del modelo de elevación y de Landsat.
- **La temperatura de superficie no es la del aire**: Landsat mide el calor de techos y suelos a la hora en que pasa el satélite, en cuadros de 100 m; compara zonas del entorno y no separa el techo del patio de una escuela.
- **Las alturas de los edificios son estimaciones**: se calculan a partir de imágenes de satélite, con un error medio de 1,5 m, mayor en algunos edificios; bastan para ver la forma del conjunto, no para medir un edificio.
- **Los criterios de diseño son salvadoreños**: los de ventilación, sombra y agua de lluvia vienen del Manual de Diseño Mi Nueva Escuela; en Colombia y Venezuela se usan criterios generales mientras no se encuentren sus equivalentes.
- **La maqueta muestra volúmenes, no el interior**: relieve y edificios con su contorno, altura y techo, más el patio y el drenaje; nunca la distribución interior, las puertas ni los accesos de una escuela, por la seguridad de quienes la ocupan.
- **El asistente es de uso demostrativo y puede equivocarse**: responde con un modelo de lenguaje que solo usa la ficha de la escuela, y las preguntas de prevención, las emergencias y las preguntas delicadas reciben un texto escrito por el equipo ([El asistente](#el-asistente)). Los errores conocidos del modelo están en la [ADR-002](docs/decisiones/ADR-002-proveedor-asistente.md).

El detalle de cada límite, en los tres registros, está en [docs/material/limites.md](docs/material/limites.md), y los términos técnicos, en [docs/material/glosario.md](docs/material/glosario.md).

## Fuentes y licencias

Cada licencia se leyó en el sitio de quien produce el dato. La columna «Recorte» sale de los
`manifiesto.json` de `recortes/`, que guardan la versión, la licencia y la fecha de descarga.

| Fuente | Productor | Licencia | Enlace | Consulta | Recorte | Para qué |
|---|---|---|---|---|---|---|
| ERA5, niveles de superficie (`reanalysis-era5-single-levels`) | ECMWF, para el Servicio de Cambio Climático de Copernicus (C3S) | CC BY 4.0 | https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels | 2026-11-27 | `recortes/<escuela>/era5/celda.json`, el geopotencial; descarga del 2026-11-28 | Altura de la celda |
| ERA5, serie horaria por punto (`reanalysis-era5-single-levels-timeseries`) | ECMWF, para el C3S | CC BY 4.0 | https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels-timeseries | 2026-11-27 | `recortes/<escuela>/era5/serie.parquet`, de 1940 al 2026-01-01; descarga del 2026-11-28 | Clima de la zona desde 1940 |
| ERA5-Land (`reanalysis-era5-land`) | ECMWF, para el C3S | CC BY 4.0 | https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land | 2026-11-27 | Sin recorte: no entra en los datos de esta entrega | Refinamiento de ERA5 a 0,1°, desde 1950, como capa opcional |
| NASADEM (NASADEM_HGT, versión 001) | NASA JPL, distribuido por el LP DAAC | CC0 (política de datos de NASA: https://www.earthdata.nasa.gov/engage/open-data-services-software-policies/data-use-guidance) | https://www.earthdata.nasa.gov/data/catalog/lpcloud-nasadem-hgt-001 | 2026-11-27 | `recortes/<escuela>/nasadem/elevacion.csv`; descarga del 2026-11-28 | Corrección por altura, relieve, flujo del agua y STL |
| Landsat 8 y 9, Collection 2, Tier 1, Level-2 (L2SP), temperatura de superficie | USGS, centro EROS | dominio público, sin restricciones de uso | https://www.usgs.gov/landsat-missions/landsat-collection-2-level-2-science-products | 2026-11-27 | `recortes/<escuela>/landsat/`, escenas de 2024 y 2025; exportación del 2026-11-28 | Dónde se calienta más la superficie |
| ESA WorldCover v200 (2021) | ESA y el consorcio WorldCover | CC BY 4.0 | https://esa-worldcover.org/en/data-access | 2026-11-27 | `recortes/<escuela>/worldcover/`; exportación del 2026-11-28 | Cobertura del suelo |
| Google Open Buildings v3 | Google Research | CC BY 4.0 u ODbL, a elección; se usa con CC BY 4.0 | https://sites.research.google/gr/open-buildings/ | 2026-11-27 | `recortes/<escuela>/open-buildings/edificios.geojson`; exportación del 2026-11-28 | Contornos de los edificios |
| Google Open Buildings 2.5D Temporal v1 | Google Research | CC BY 4.0 u ODbL, a elección; se usa con CC BY 4.0 | https://sites.research.google/gr/open-buildings/temporal/ | 2026-11-27 | En el mismo `edificios.geojson`: la altura media de 2023 de cada contorno | Alturas de los edificios |
| CHIRPS v3.0, diaria final | Climate Hazards Center, UCSB | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | https://www.chc.ucsb.edu/data/chirps3 | 2026-11-27 | `recortes/<escuela>/chirps/`: `UCSB-CHC/CHIRPS/V3/DAILY_RNL` de 1981 a 2025 y `UCSB-CHC/CHIRPS/V3/DAILY_SAT` de 1998 a 2025, exportados de Earth Engine (`gee/chirps.js`, #79) el 2026-11-28 | Lluvia terrestre a 0,05°, para comparar con ERA5 |
| GHCNh v1, El Dorado (Bogotá, Colombia, `COI0000SKBO`) y La Chinita (Maracaibo, Venezuela, `VEI0000SVMC`) | NOAA NCEI | CC0 según la ficha del conjunto, pero el inventario sub-diario v3.0.0 de C3S y NCEI marca las dos estaciones como `non_commercial`: las series no se versionan y solo se publica la métrica (#46) | [Ficha de NCEI](https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso?id=gov.noaa.ncdc%3AC01688) · [Lista de estaciones](https://www.ncei.noaa.gov/oa/global-historical-climatology-network/hourly/doc/ghcnh-station-list.txt) | 2026-11-27 | No se versiona: la métrica está en `experiments/20261128-validacion-replicas/` | Contraste de ERA5 contra estaciones de las réplicas |
| Observaciones in situ de superficie terrestre v3.0.0 (`insitu-observations-surface-land`), Santa Ana/El Palmar (El Salvador, `ESI0000MSSA`) | C3S y NOAA NCEI; los datos de la estación son reportes de aeropuerto de la OACI (fuente 223) | CC BY 4.0 el conjunto, con su política de datos v3.0. El inventario sub-diario v3.0.0 marca la estación como `non_commercial`: la serie no se versiona y solo se publica la métrica (#39) | https://cds.climate.copernicus.eu/datasets/insitu-observations-surface-land | 2026-11-27 | No se versiona: la métrica está en `experiments/20261128-validacion-ancla/` | Contraste horario de ERA5 en la escuela ancla, en el horario escolar |
| Manual de Diseño Mi Nueva Escuela (2022) | MINEDUCYT, El Salvador | sin licencia declarada: solo se usan sus medidas y criterios, citando la página, y no se copian sus figuras | https://www.mined.gob.sv/licitacion/2023/46-2023-SDO/anexo2/MANUAL%20DE%20DISE%C3%91O-MI%20NUEVA%20ESCUELA.pdf | 2026-11-27 | No es un recorte: la ficha de referencia es `docs/refs/manual-mi-nueva-escuela.md` | Medidas de aulas y criterios de ventilación, sombra y aguas lluvias |
| Natural Earth 1:110m Cultural Vectors, Admin 0 – Countries, v5.1.2 (`ne_110m_admin_0_countries.geojson`, SHA-256 `6866c877…977f`) | Natural Earth, con el apoyo de NACIS | dominio público ([condiciones de uso](https://www.naturalearthdata.com/about/terms-of-use/)) | https://github.com/nvkelso/natural-earth-vector/tree/v5.1.2 | 2026-11-28 | No es un recorte: se dibuja en `web/img/globo.svg` | El globo de puntos de la portada (`python -m src.globo`, #127) |

No se usa el Copernicus DEM GLO-30. La licencia de su instancia pública, COP-DEM-GLO-30-F
("Full, Free & Open", p. 22 del PDF), permite reproducir, distribuir y adaptar gratis (art. 4 y
5), pero es una licencia propia y no CC0, CC BY ni dominio público. Su art. 6 exige un aviso que
termina en "all rights reserved" y una cláusula de exención de responsabilidad, y obliga a los
usuarios posteriores. Página y licencia:
https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM
y https://dataspace.copernicus.eu/sites/default/files/media/files/2025-06/copernicus_contributing_mission_data_access_v2_cop_dem_licenses.pdf,
consultadas el 2026-11-27.

### Atribución

Textos consultados el 2026-11-27. El control de atribución del mapa muestra el crédito de cada
capa. En los recortes con CC BY 4.0 se indica también la licencia y qué se modificó.

- **La imagen del mapa 3D de la portada** (`web/img/portada-3d.webp`, #127). La genera
  `python -m src.captura` con el mapa 3D del sitio sobre la escuela ancla, así que contiene
  datos de NASADEM, ESA WorldCover (CC BY 4.0) y Google Open Buildings (CC BY 4.0), recortados
  y dibujados en volumen. Su pie, en la portada, cita las tres fuentes.

- **Mistral Small 3.1 24B Instruct 2503**. Modelo de Mistral AI bajo Apache 2.0, usado por el
  asistente en Workers AI, con la ficha de cada escuela. [Ficha del modelo](https://huggingface.co/mistralai/Mistral-Small-3.1-24B-Instruct-2503)
  · [ADR-002](docs/decisiones/ADR-002-proveedor-asistente.md).

- **ERA5 y ERA5-Land (C3S)**. Para datos publicados tal cual, «Generated using Copernicus Climate
  Change Service information [Year]». Para datos adaptados, «Contains modified Copernicus Climate
  Change Service information [Year]». [Textos de C3S](https://cds.climate.copernicus.eu/licences/licence-to-use-copernicus-products).
  En ambos casos se añade «Neither the European Commission nor ECMWF is responsible for any use
  that may be made of the Copernicus information or data it contains.» También se cita la entrada
  del CDS. [Guía de atribución](https://confluence.ecmwf.int/pages/viewpage.action?pageId=197704114) ·
  [ERA5, niveles de superficie](https://doi.org/10.24381/cds.adbb2d47) ·
  [ERA5, serie por punto](https://doi.org/10.24381/1cf1ad76) ·
  [ERA5-Land](https://doi.org/10.24381/cds.e2161bac).
- **NASADEM**. «NASA JPL. NASADEM Merged DEM Global 1 arc second V001. 2020, distributed by NASA
  EOSDIS Land Processes Distributed Active Archive Center, https://doi.org/10.5067/MEaSUREs/NASADEM/NASADEM_HGT.001».
  [Cita sugerida por NASA Earthdata](https://forum.earthdata.nasa.gov/viewtopic.php?t=5421).
- **Landsat 8 y 9**. «Landsat Collection 2 Level-2 image courtesy of the U.S. Geological Survey.»
  [Crédito del USGS](https://www.usgs.gov/landsat-missions/landsat-collection-2-level-2-science-products) ·
  [Cita de los datos Landsat 8-9](https://doi.org/10.5066/P9OGBGM6).
- **ESA WorldCover**. «© ESA WorldCover project [year] / Contains modified Copernicus Sentinel data
  ([year]) processed by ESA WorldCover consortium». Se sustituye `[year]` por 2020 o 2021 según la
  versión de la capa. [Texto de ESA](https://esa-worldcover.org/en/data-access) ·
  [Datos de 2020](https://doi.org/10.5281/zenodo.5571936) ·
  [Datos de 2021](https://doi.org/10.5281/zenodo.7254221).
- **Google Open Buildings v3**. Crédito a Google Research con CC BY 4.0. Google sugiere citar
  «W. Sirko, S. Kashubin, M. Ritter, A. Annkah, Y.S.E. Bouchareb, Y. Dauphin, D. Keysers,
  M. Neumann, M. Cisse, J.A. Quinn. Continental-scale building detection from high resolution
  satellite imagery. arXiv:2107.12283, 2021.» [Cita de Google Research](https://sites.research.google/gr/open-buildings/).
- **Google Open Buildings 2.5D Temporal**. Crédito a Google Research con CC BY 4.0. Google
  sugiere citar «W. Sirko, E.A. Brempong, J.T.C. Marcos, A. Annkah, A. Korme, M.A. Hassen,
  K. Sapkota, T. Shekel, A. Diack, S. Nevo, J. Hickey, J.A. Quinn. High-Resolution Building and
  Road Detection from Sentinel-2. arXiv:2310.11622, 2023.»
  [Cita de Google Research](https://sites.research.google/gr/open-buildings/temporal/).
- **CHIRPS v3.0**. «Climate Hazards Center Infrared Precipitation with Stations version 3
  (CHIRPS3) Data Repository: https://doi.org/10.15780/G2JQ0P (2025). Data was accessed on
  2026-11-28.» El subconjunto es el píxel de 0,05° que contiene cada escuela, de
  `UCSB-CHC/CHIRPS/V3/DAILY_RNL` (1981–2025) y `UCSB-CHC/CHIRPS/V3/DAILY_SAT` (1998–2025).
  [Cita del Climate Hazards Center](https://www.chc.ucsb.edu/data/chirps3).
- **NOAA GHCNh**. «Menne, Matthew J.; Noone, Simon; Casey, Nancy W.; Dunn, Robert H.; McNeill,
  Shelley; Kantor, Diana; Thorne, Peter W.; Orcutt, Karen; Cunningham, Sam; Risavi, Nicholas.
  2023. Global Historical Climatology Network-Hourly (GHCNh). Hourly by-year PSV files of
  stations COI0000SKBO (Bogotá/El Dorado) and VEI0000SVMC (Maracaibo/La Chinita), 2024–2026.
  NOAA National Centers for Environmental Information. https://doi.org/10.25921/jp3d-3v19.
  Accessed 2026-11-28.»
  [Cita de NCEI](https://www.ncei.noaa.gov/metadata/geoportal/rest/metadata/item/gov.noaa.ncdc%3AC01688/html).

Para sus observaciones horarias internacionales históricas, NCEI advierte «These data and
products may have conditions placed on their international commercial use.» NCEI remite a la
Resolución 40 de la OMM, sustituida en 2021 por la Resolución 1. La ficha CC0 de GHCNh declara
la renuncia de NOAA a sus posibles derechos. El inventario de estaciones sub-diarias v3.0.0
de C3S y NCEI, consultado el 2026-11-27, marca El Dorado y La Chinita como `non_commercial`.
Por eso sus series no se versionan: se bajan a `data/raw/`, y en el repositorio entran el
script que las baja y la métrica (#46). [Aviso histórico de NCEI](https://www.ncei.noaa.gov/nespls/olstore.prodspecific?prodnum=4851) ·
[Ficha de GHCNh](https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso?id=gov.noaa.ncdc%3AC01688) ·
[Política de la OMM](https://wmo.int/wmo-unified-data-policy).

- **Observaciones in situ de superficie terrestre (C3S y NCEI), v3.0.0**. Como en ERA5, «Contains
  modified Copernicus Climate Change Service information [Year]», con la exención de
  responsabilidad de C3S y la entrada del CDS, https://doi.org/10.24381/cds.cf5f3bac. Para la
  estación Santa Ana/El Palmar, la fuente 223 pide «International Civil Aviation Organisation
  USAF : National Climatic Data Center/NESDIS/NOAA/U.S. Department of Commerce. 1982.AWS TD13
  Global Surface Observations, daily 1901-1973. Research Data Archive at the National Center
  for Atmospheric Research, Computational and Information Systems Laboratory.
  https://rda.ucar.edu/datasets/ds467.0/. Accesseddd mmm yyyy.», con la fecha de acceso.
  [Archivo de fuentes v3.0.0](https://confluence.ecmwf.int/download/attachments/656869601/sources_v3.0.0.psv?version=1&modificationDate=1776783749760&api=v2) ·
  [Inventario sub-diario v3.0.0](https://confluence.ecmwf.int/download/attachments/656869601/Sub_daily_inventory_v3.0.0.psv?version=1&modificationDate=1776783749830&api=v2) ·
  [Política de datos v3.0](https://object-store.os-api.cci2.ecmwf.int:443/cci2-prod-catalogue/licences/global-land-observations-data-policy/global-land-observations-data-policyv3_cf677c7ab8cdb21b137de1946b62f7fdd4c65c950d1ca19e82383da7a404ea3e.pdf).

### Código de terceros

- **MapLibre GL JS 6.20.0** (BSD-3-Clause). «Copyright (c) 2023, MapLibre contributors».
  [Versión en npm](https://www.npmjs.com/package/maplibre-gl/v/6.20.0) ·
  [Archivos y procedencia](web/vendor/maplibre-gl-6.20.0/ORIGEN.md).
- El [LICENSE.txt distribuido con MapLibre](web/vendor/maplibre-gl-6.20.0/LICENSE.txt) conserva
  los avisos de **mapbox-gl-js v1.13 y anteriores** (BSD-3-Clause, «Copyright (c) 2020, Mapbox»),
  **glfx.js** (MIT, «Copyright (C) 2011 by Evan Wallace») y **d3-color** (BSD-3-Clause,
  «Copyright 2010-2016 Mike Bostock»). El paquete incluye dependencias con licencias ISC, MIT,
  BSD-2-Clause, BSD-3-Clause y Apache-2.0. [Dependencias del paquete](https://registry.npmjs.org/maplibre-gl/6.20.0).
- **Octicons 19.43.0** (MIT). «Copyright (c) 2026 GitHub Inc.». El ícono `mark-github-16`, junto al
  enlace al repositorio en el pie del sitio. El logo de GitHub es una marca de GitHub, Inc.
  [Versión en npm](https://www.npmjs.com/package/@primer/octicons/v/19.43.0) ·
  [Archivos y procedencia](web/vendor/octicons-19.43.0/ORIGEN.md).
- **Las dependencias de Python** de `requirements.txt` se instalan con pip y no se versionan:
  numpy y pandas (BSD-3-Clause), pyarrow y cdsapi (Apache-2.0), y netCDF4 y pytest (MIT).

### Tipografía

| Fuente | Productor | Licencia | Enlace | Consulta | Para qué |
|---|---|---|---|---|---|
| IBM Plex Sans e IBM Plex Mono, en los paquetes `@fontsource/ibm-plex-sans` e `@fontsource/ibm-plex-mono` 5.3.0 | IBM Corp.; reempaquetadas por Fontsource | SIL OFL 1.1 (`web/fonts/OFL-ibm-plex-sans.txt` y `web/fonts/OFL-ibm-plex-mono.txt`) | https://github.com/IBM/plex | 2026-11-28 | Texto, cifras y rótulos del front (`web/fonts/ORIGEN.md`) |

## Uso de la IA

El equipo usó asistentes de programación (Claude Code, Codex y Devin CLI) para escribir código,
borradores y revisiones. Las decisiones del proyecto las tomó el equipo: las escuelas, los
indicadores, las fuentes y lo que se publica. Cada PR declara qué se pidió, con qué herramienta y
modelo, y qué se corrigió. [docs/uso-ia.md](docs/uso-ia.md) lo reúne, con un resumen y una fila
por PR.

## Licencia

- **El código propio** (los scripts, las pruebas y el código del sitio) va con la licencia MIT:
  [LICENSE](LICENSE).
- **La documentación, el material educativo y los modelos propios** (`docs/`, este README y las
  maquetas que genere el proyecto) van con CC BY 4.0:
  [texto legal](LICENSE-CC-BY-4.0.txt) ·
  [traducción oficial al español](https://creativecommons.org/licenses/by/4.0/legalcode.es).
- **Los datos y el código de terceros conservan su licencia**: la de cada fuente, en
  [Fuentes y licencias](#fuentes-y-licencias), la de MapLibre, en
  [web/vendor/maplibre-gl-6.20.0/LICENSE.txt](web/vendor/maplibre-gl-6.20.0/LICENSE.txt), y la de
  Octicons, en [web/vendor/octicons-19.43.0/LICENSE](web/vendor/octicons-19.43.0/LICENSE).

Para citar el material:

> equipo Itzpapálotl (2026). *SARCAE-LAT: sistema de aprendizaje sobre riesgos de calor y agua
> en escuelas latinoamericanas*. CC BY 4.0. https://github.com/jofavalle/sarcae-lat

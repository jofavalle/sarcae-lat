# Uso de la IA en SARCAE-LAT

Material del equipo Itzpapálotl bajo [CC BY 4.0](../LICENSE-CC-BY-4.0.txt). Reúne la sección
«Uso de IA» de cada PR fusionado, sacada de
`gh pr list --state merged --json number,title,body` el 2026-11-29. Las filas llegan hasta el PR
#142. El PR de la orden #80, que escribe este archivo, declara su uso en su descripción.

El criterio del reto pide que la IA sirva de apoyo y que «el equipo explica qué decidió por su
cuenta» (`docs/PLAN.md`, sección 1). Este resumen lo cuenta, y la tabla lo detalla PR por PR.

## Resumen

### Qué hizo la IA

- **Código.** Los generadores de `src/`, sus pruebas, el sitio de `web/`, la Function del
  asistente y los scripts de Earth Engine de `gee/`.
- **Borradores.** Las órdenes, las ADR, el contrato de datos, el recorrido y el material en los
  tres registros, la bitácora y las descripciones de los PR.
- **Revisiones.** Las de `/revisar-pr` y las de cada sesión antes del commit, que encontraron
  fallos propios y afirmaciones sin comprobar.
- **Herramientas.** Claude Code, con Claude Opus 5.5, en 61 de los 76 PR; Codex, con GPT-6 o con
  Astra 6.2, en 6; Devin CLI, con su modelo Adaptive o con Claude Opus 5.5, en 8; y Devin CLI
  seguido de Claude Code en uno, el #123.

### Qué decidió el equipo por su cuenta

- **Las decisiones #15 a #23**:
  - la escuela ancla en El Salvador (#15), y las de Colombia y Venezuela con sus criterios (#16);
  - las preguntas al canal del reto sobre ERA5-Land, los pesos y el jurado (#17);
  - el proveedor del modelo del asistente (#18);
  - las estaciones para validar ERA5 (#19);
  - la dirección visual del sitio (#20);
  - dónde se versionan los recortes (#21);
  - los indicadores de calor y de lluvia, con sus umbrales, su horario y sus husos (#22);
  - la zona de diseño y los aleros que no están en el manual (#23).
- **#46:** validar ERA5 en las réplicas sin versionar las series de GHCNh, y publicar solo la
  métrica.
- **#39:** contrastar la ancla con Santa Ana/El Palmar, porque la serie de Nueva Concepción no
  llegaba a tiempo y no declaraba licencia.
- **#72:** si el asistente se publica para el público escolar, y con qué condiciones.
- **Lo del retador, en la #19:** la comparación con estaciones «no es esencial para el
  objetivo». Por eso la validación queda como un límite declarado y no se le dedica más trabajo.
- **En los PR**, además:
  - la forma de la escuela tipo y su estilo (#138);
  - el logo (#137);
  - el presupuesto de la portada (#129);
  - las respuestas fijas del asistente y su declaración (#123);
  - cómo medir los techos del STL (#120);
  - la fuente de las coordenadas de Venezuela (#89).

### Qué se corrigió

- **Fallos de código que encontraron las pruebas o la revisión:** el orden de las columnas de
  ERA5 (#14), dos validadores del estado (#98), una depresión mal fabricada (#104), un `sort` mal
  escrito (#138) y constantes devueltas sin copiar (#111).
- **Afirmaciones sin comprobar:**
  - la licencia del Copernicus DEM, que primero se citó de la instancia restringida (#8);
  - que el MPPE pedía iniciar sesión y que el SIGES no declaraba licencia (#89);
  - que el README ya citaba las dependencias (#7).
- **Datos y unidades:** el margen del búfer UTM y los centros de WorldCover (#93), y el redondeo
  del píxel de CHIRPS (#126).
- **Lo que choca con los límites del proyecto:**
  - la palabra «interior» (#117 y #138);
  - fechas ficticias que coincidían con tormentas reales (#88);
  - lo que dice el asistente ante una emergencia: primero, solo remitir a emergencias (#25), y
    después, un texto fijo del equipo, que no pasa por el modelo (#123).
- **Propuestas que no se aceptaron:**
  - cuantizar el relieve en la #11 (#45), que llegó después con otra orden;
  - cambiar a Gemini (#123);
  - una maqueta con el nombre de la escuela (#138);
  - repetir una descarga del CDS ya pedida (#94);
  - siete tareas de Earth Engine en lugar de tres (#126);
  - ocho propuestas de logo (#137).

## Por PR

| PR | Orden | Herramienta y modelo | Qué se pidió | Qué se corrigió |
|---|---|---|---|---|
| #1 | | Claude Code, Opus 5.5, xhigh | El brief y las convenciones, con lo decidido en la sesión | El brief nombraba una escuela candidata sin confirmar; una trampa daba por comprobado el aviso `main por PR` |
| #2 | | Claude Code, Opus 5.5, xhigh | La ficha del Manual Mi Nueva Escuela, con tres subagentes para leer los anexos | Un informe daba como contradictorias dos clasificaciones por altitud que son distintas; lo leído en parte se marcó como tal |
| #3 | | Claude Code, Opus 5.5, xhigh | La bitácora del 27 | El marcador del `CLAUDE.md`, citado literal, contaba como un pendiente más |
| #7 | #5 | Claude Code, Opus 5.5, high | La ADR-001 del front | Una frase daba por hecho que el README citaba las dependencias. Los límites de carga los propuso el modelo y los aceptó la persona |
| #8 | #6 | Claude Code, Opus 5.5 | Comprobar las licencias en sus fuentes y elegir el modelo de elevación | Se citó la licencia de la instancia restringida del Copernicus DEM, y lo detectó el revisor; el PDF se dio por ilegible y no lo era |
| #14 | #4 | Claude Code, Opus 5.5, xhigh | La descarga y la comprobación de la serie de ERA5 | El lector devolvía las columnas en orden alfabético; la prueba de punta a punta no imitaba el zip del CDS |
| #24 | | Claude Code, Opus 5.5, xhigh | La bitácora del cierre del 27 | Nada: se comprobó el estado de las órdenes en GitHub |
| #25 | #12 | Claude Code, Opus 5.5 | Las preguntas de prueba del asistente | Un «profe,» sin sentido; en el desmayo por calor, el equipo decidió que el asistente solo remita a emergencias |
| #26 | #13 | Claude Code, Opus 5.5 | Los límites en tres registros y el glosario | Entradas del glosario partidas en varias líneas; la definición de ERA5 pasaba del tope de palabras |
| #29 | #10 | Claude Code, Opus 5.5, high | MapLibre en el sitio y `src/presupuesto.py` | La «í» en la consola de Windows y el orden de la tabla. Cómo tratar el desajuste de gzip lo decidió la persona |
| #34 | #21 | Claude Code, Opus 5.5 | Aplicar la opción (a) de la #21 | Nada; no se abrió la issue que propuso para la higiene |
| #35 | | Claude Code, Opus 5.5, high | El prototipo de la primera pantalla en las dos direcciones de la #20 | Las referencias, las direcciones y el estilo los decidió la persona en dos rondas; siete fallos de la maqueta, el mapa y el móvil |
| #36 | #15 a #23 | Claude Code, Opus 5.5, high | Llevar al plan lo decidido en las issues de decisión, acordado con Codex y con el equipo | Nada descartado; señaló que la #17, la #18 y la #19 no cumplían su regla de cierre |
| #41 | #40 | Claude Code, Opus 5.5, high | Los tokens, el CSS base y el esqueleto de la página | Nada: se comprobaron los tokens, los textos y los límites |
| #42 | #37 | Claude Code, Opus 5.5, low | ERA5 hasta el 2026-01-01, con la lluvia anual de años completos | `dt.dayofyear`, obsoleto, por `day_of_year` |
| #43 | #33 | Claude Code, Opus 5.5 | La ADR-001 con la tabla de GNU gzip | El docstring de `src/presupuesto.py`, que se leía mal |
| #44 | #9 | Codex, GPT-6 | Fijar CHIRPS v3.0 y documentar las atribuciones | Quedó pendiente la compatibilidad de las series de GHCNh, que resolvió la #46 |
| #45 | #11 | Claude Code, Opus 5.5, high | Las teselas de relieve desde NASADEM | Un valor esperado puesto de memoria en una prueba. No se aplicó la cuantización que propuso |
| #47 | | Claude Code, Opus 5.5, high | Llevar la validación de las réplicas a una orden nueva, la #46 | Nada: las citas se cotejaron con sus páginas |
| #48 | #27 | Claude Code, Opus 5.5 | La sección de límites del README | Nada: cada viñeta se comparó con el párrafo de docentes |
| #49 | #30 | Claude Code, Opus 5.5, high | Landsat en cuadros de 100 m, en los límites y en el glosario | Nada; para caber en el tope, el párrafo de docentes perdió dos frases |
| #50 | #32 | Codex, Astra 6.2, high | Aplicar la redacción aprobada sobre las licencias de terceros | Nada |
| #51 | #31 | Claude Code, Opus 5.5 | Ajustar las filas 1 y 23 de las preguntas de prueba | Nada |
| #52 | #28 | Claude Code, Opus 5.5, low | Las licencias del repositorio | Nada; la primera vez la orden no estaba lista, y se paró |
| #53 | #38 | Codex, GPT-6 | Probar Mistral Small 3.1 en Pages y escribir la ADR-002 | Se añadió un cupo atómico y la inferencia quedó en la vista previa; las respuestas fallidas se conservan |
| #55 | #39 y #46 | Claude Code, Opus 5.5, high | El comentario de decisión de la #39 y la orden #54 | Nada |
| #83 | #57 a #82 | Claude Code, Opus 5.5, max | Revisar el estado y escribir las órdenes que faltaban | Una frase sobre prioridades incluía órdenes que no la declaran |
| #85 | #56 | Claude Code, Opus 5.5, high | La validación de las réplicas | El control a mano tomó mal las columnas y se rehízo; un import sin uso y una concordancia |
| #86 | #54 | Claude Code, Opus 5.5, high | Un PR parcial de la #54, para no frenar otras órdenes | Nada: el código era de una persona del equipo y no se tocó |
| #87 | #59 | Codex, GPT-6, high | Los manifiestos de los recortes y el material común | Nada declarado: se comprobaron un SHA-256 y el rechazo de ODbL |
| #88 | #58 | Claude Code, Opus 5.5, low | El contrato de datos, su validador y el ejemplo | Dos erratas, un `hasta: null` marcado como error y fechas ficticias que coincidían con tormentas reales |
| #89 | #57 | Claude Code, Opus 5.5, high | Las coordenadas de las tres escuelas | Tres fallos del script y dos afirmaciones sin comprobar. La fuente de Venezuela la eligió la persona |
| #90 | #60 | Claude Code, Opus 5.5 | El relieve a 0,25 m, con su recorte | Un mensaje esperado erróneo; la escuela de prueba estaba sobre un nodo y no probaba la interpolación |
| #91 | #61 | Claude Code, Opus 5.5, low | Los indicadores de la 88118 con datos provisionales | «uno de 2 series» y `dt.dayofweek`, obsoleto. Publicar con datos ficticios lo decidió la persona, y se retiraron en el #114 |
| #92 | #61 | Claude Code, Opus 5.5, low | La bitácora de lo pendiente de la #61 | Nada |
| #93 | #62 | Codex, GPT-6, xhigh | La extracción de Earth Engine, el conversor y las pruebas | Las unidades del margen del búfer UTM y los índices de WorldCover. Las tareas las ejecutó el equipo |
| #94 | #61 | Claude Code, Opus 5.5 | Los indicadores con la altura del relieve | Nada; no se aceptó repetir una descarga ya pedida al CDS |
| #95 | #61 | Claude Code, Opus 5.5 | La bitácora del #94 | Nada |
| #97 | | Claude Code, Opus 5.5 | La regla de los datos provisionales en `CLAUDE.md` | Nada |
| #98 | #64 | Claude Code, Opus 5.5, high | La ficha de cada escuela y el contrato de módulos | Dos validadores, un aviso de `ResizeObserver`, los decimales y dos desbordes en el móvil |
| #99 | | Claude Code, Opus 5.5, high | La bitácora del 28 | Nada |
| #100 | #61 | Claude Code, Opus 5.5 | Revisar las solicitudes del CDS y actualizar la regla | Lanzó la serie sin traer `main` y no vio la regla del #97; lo dijo |
| #101 | #67 | Claude Code, Opus 5.5, high | El recorrido de la 88118 | La comprobación de cifras marcaba el «5» de «ERA5» |
| #103 | | Claude Code, Opus 5.5 | Repartir las descargas entre una orden nueva, la #102, y una cuenta del equipo, y publicar las series que ya habían llegado | Nada |
| #104 | #63 | Claude Code, Opus 5.5, low | La escorrentía y los puntos bajos | Una depresión de prueba mal fabricada, un informe demasiado largo y los índices `np.int64` |
| #105 | #96 | Devin CLI, Adaptive | El umbral de nubes por sede | Se restauró un `edificios.geojson` reescrito solo en su bloque `generado`. La corrida de Earth Engine la hizo una persona |
| #106 | #67 | Claude Code, Opus 5.5 | Regenerar el recorrido con la serie real | Propuso un orden de fusión que ya no aplicaba; lo detectó y regeneró |
| #107 | #102 | Devin CLI, Adaptive | ERA5 completo en las réplicas | Nada en el código; instaló pyarrow, que faltaba en el entorno |
| #109 | #70 | Claude Code, Opus 5.5, high | Los recorridos de Bogotá y Maracaibo | Corrió las pruebas con el Python del sistema y las dio por fuera del criterio; se le pidió revisarlas |
| #110 | #108 | Devin CLI, Adaptive | El recorte de ERA5 de la 88118 | Nada |
| #111 | #65 | Claude Code, Opus 5.5 | La maqueta genérica | Rutas sobre los techos, un frente tapado, rótulos pisados y constantes sin copiar. El generador lo propuso el modelo y se aceptó |
| #112 | #61 | Claude Code, Opus 5.5, xhigh | Sustituir los datos provisionales por los reales sin romper rutas | Nada |
| #113 | #54 | Claude Code, Opus 5.5, xhigh | La validación de la ancla con la altura real | Nada; la copia a `data/raw/` la hizo una persona |
| #114 | | Claude Code, Opus 5.5, xhigh | Retirar los datos ficticios | El primer commit se llevó un borrado que ya estaba en el índice. La persona decidió conservar el ejemplo del contrato |
| #115 | #69 | Devin CLI, Adaptive | Los rangos de ERA5 por sede | Nada |
| #116 | #71 | Devin CLI, Adaptive | La validación en la ficha | Nada |
| #117 | #66 | Claude Code, Opus 5.5, xhigh | El mapa en 2D y 3D y las capas del ejemplo | La atribución de una fuente, las clases del calor, el contraste, los finales de línea y la palabra «interior» |
| #118 | #68 | Devin CLI, Adaptive | El recorrido guiado y el escenario de lluvia | Una variable sin uso, las paradas vacías, la reproducción al cambiar de episodio y el botón |
| #119 | #74 | Claude Code, Opus 5.5, xhigh | La ficha en papel y los 9 PDF | El glosario a dos columnas desbordaba, y la ruta relativa de `--print-to-pdf` fallaba en Windows |
| #120 | #75 | Devin CLI, Opus 5.5, xhigh | El STL de cada escuela | Una prueba con un valor mal esperado y los finales de línea. Cómo medir el techo lo eligió la persona |
| #121 | #76 | Devin CLI, Opus 5.5, xhigh | Buscar y medir un anegamiento documentado | Dos filas que decían más que sus fuentes, y las tildes en la consola |
| #122 | #78 | Claude Code, Opus 5.5, low | La reserva en GitHub Pages | Nada |
| #123 | #73 | Devin CLI, Adaptive; después Claude Code, Opus 5.5, xhigh | Conectar el asistente a la ficha real, con reserva | Falsos positivos del detector de emergencias y una fila de la reserva; las preguntas cruciales pasaron a respuesta fija. No cambiar a Gemini lo decidió el equipo |
| #124 | #77 | Claude Code, Opus 5.5 | La accesibilidad WCAG 2.2 AA y el presupuesto | Palabras partidas a 320 px, un botón desbordado y un par de contraste repetido. El lector de pantalla lo probó una persona |
| #125 | #77 | Claude Code, Opus 5.5 | La bitácora de lo pendiente | Nada |
| #126 | #79 | Claude Code, Opus 5.5, xhigh | La lluvia de ERA5 frente a CHIRPS | Siete tareas de Earth Engine rehechas en tres; el redondeo del píxel y de las coordenadas; una prueba |
| #128 | #73 | Claude Code, Opus 5.5, xhigh | La bitácora del asistente en producción | Nada |
| #129 | #127 | Claude Code, Opus 5.5, xhigh | La portada, las pestañas, la guía y la maqueta con situaciones | La marca de la escuela, la señal en 3D, la impresión y la captura. Subir el presupuesto lo decidió la persona |
| #130 | #76 | Claude Code, Opus 5.5, xhigh | El guion y el documento de la sesión con un docente | El borrador decía que no se grabó; el deslizador mueve la luz, no la sombra |
| #135 | #131 | Claude Code, Opus 5.5 | El plan de preparación y lo que más pesa en cada escuela | Un recorte del glosario que no ahorraba líneas, los aleros sin porqué y una cita rota de `reserva.json` |
| #136 | #79 | Claude Code, Opus 5.5 | La bitácora de CHIRPS | Una frase que dejó de ser cierta con la #131 |
| #137 | #134 | Claude Code, Opus 5.5 | La portada, el nombre, el logo y la guía | Ocho propuestas de logo descartadas, el lema y el recorte de la guía |
| #138 | #133 | Claude Code, Opus 5.5, xhigh | La maqueta con la forma de la escuela de Tacachico | Un `sort` mal escrito, la palabra «interior» y los rótulos. La forma y el estilo los decidió el equipo |
| #140 | #139 | Claude Code, Opus 5.5, xhigh | Los días de más calor, el volumen de la lluvia y la guía | El nombre «oleada», y cinco frases de la guía que no nombraban un lugar |
| #141 | #132 | Codex, GPT-6 | La guía de la maqueta | Los comandos de relieve, para que escriban en carpetas vacías |
| #142 | | Claude Code, Opus 5.5, xhigh | La barra de Preguntar arriba y centrada, la fecha primero, el botón desactivado legible y el ícono de GitHub | El campo de la fecha se encogía en escritorio, y sobraba una clase en el pie. Se descartó el push directo a `main` |

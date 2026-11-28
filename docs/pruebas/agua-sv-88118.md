# Prueba del agua en la 88118: un caso documentado frente a la capa

- **Fecha de la prueba:** 2026-11-28, hora de El Salvador.
- **Capa:** `web/datos/sv-88118/agua.geojson`, generada con `python -m src.agua --todas` en el
  commit `84b8099` (orden #63).
- **Resultado:** coincide. El lugar documentado queda a 22,6 m de una línea de escorrentía.

## Qué se comprueba

El brief (`docs/PLAN.md`, sección 6, punto 5) pide comprobar el caso del agua de dos maneras.
Esta es la primera: si la capa de agua de la 88118 marca un recorrido o un punto bajo donde hay
un anegamiento o una inundación documentados cerca de la escuela. La segunda, la sesión con un
docente, va en otro documento de esta carpeta.

Las reglas son las de la orden #76:

- **Cerca de la escuela** quiere decir dentro del recorte de la capa: de 13,956944 a 13,994444
  de latitud y de −89,359722 a −89,321389 de longitud, unos 4 × 4 km alrededor de la escuela.
- **Coincide** si el lugar queda a menos de 100 m de una línea de escorrentía o de un punto
  bajo, y **no coincide** si queda más lejos. Si no hay ningún caso con fecha y lugar dentro del
  recorte, el resultado es **no se encontró un caso documentado**.

## Búsqueda

El 28 de noviembre de 2026 se buscaron noticias e informes de Protección Civil y del MARN sobre
anegamientos, inundaciones, crecidas y desbordamientos en San Pablo Tacachico. Se usaron
búsquedas web como «San Pablo Tacachico inundación», «Tacachico anegamiento Protección Civil»,
«Tacachico río Suquiapa desbordamiento casco urbano» y «Tacachico lluvias junio 2024». No
apareció ningún informe de Protección Civil ni del MARN con un lugar dentro del recorte.
Apareció un caso que cumple las reglas, el de la sección siguiente. Estos otros se descartaron:

| Caso | Fuente | Por qué no se usa |
|---|---|---|
| Una vivienda se inundó al caer un muro con las lluvias de la noche del 11 de junio de 2023 | TCS, «5 personas fueron evacuadas de su vivienda por las fuertes lluvias», 12 de junio de 2023, <https://www.tcsahora.com/5-personas-fueron-evacuadas-de-su-vivienda-por-las-fuertes-lluvias/> | Solo da el municipio: el lugar no se puede ubicar |
| La correntada del río Suquiapa destruyó un puente colgante y dejó incomunicados varios cantones, entre ellos Las Pavas, San Isidro y Campaña | El Salvador Times, «VIDEOS: 60 familias quedan incomunicadas por puente destruido y les envían alimentos por cuerdas», 6 de junio de 2020, <https://www.elsalvadortimes.com/sucesos/videos-improvisan-cuerdas-sistema-hacer-llegar-alimentos-familias-afectadas-colapso-puente-colgante-libertad/20200605111958071308.html> | No dice dónde está el puente: puede ser el del caso usado o puede ser otro |
| Inundaciones en la ribera del Suquiapa, al poniente de la colonia Las Delicias, del cantón Mogotes; y del Lempa y del río Sucio, al norte y al oriente del municipio. El desastre de mayores afectaciones del historial fue la depresión tropical 12E, de octubre de 2011 | Alcaldía de San Pablo Tacachico, *Plan Estratégico Participativo San Pablo Tacachico (2021-2025)*, «Síntesis de historial de desastres naturales», <https://transparencia.gob.sv/descarga_archivo.php?id=NTg1MzI4> | La del Suquiapa no tiene fecha, y OpenStreetMap ubica el cantón Mogotes al oeste, fuera del recorte, sin la colonia. Las del Lempa y del río Sucio quedan fuera del recorte |

Todas las fuentes se consultaron el 28 de noviembre de 2026.

## Fuente

- **Noticia:** «El puente de San Pablo Tacachico fue destruido por el río Suquiapa antes de ser
  inaugurado», de Menly Cortez.
- **Medio:** elsalvador.com, de El Diario de Hoy. Publicada el 5 de junio de 2020.
- **URL:** <https://historico.elsalvador.com/historico/721199/la-libertad-puentes-san-pablo-tacachico-colapsado.html>
- **Consultada:** el 28 de noviembre de 2026.

Lo que dice, sin copiar su texto ni sus fotos:

- **Qué pasó:** una crecida del río Suquiapa dañó gravemente el puente hamaca que une los caseríos
  Malpaneca y Los Naranjos, en San Pablo Tacachico, una semana después de terminada su
  reparación. Una familia que vive junto al río cuenta que en 1998 la crecida de la tormenta
  Mitch llegó hasta su casa.
- **Cuándo:** la crecida la provocó la tormenta tropical Amanda, y la noticia se publicó el 5 de
  junio de 2020.
- **Dónde:** en el puente hamaca sobre el Suquiapa, entre Malpaneca y Los Naranjos. Según los
  vecinos, es el camino más seguro hacia el casco urbano.

Es la crecida de un río en un lugar concreto, no un encharcamiento de calles.

## Lugar y cómo se ubicó

El punto es **13.978853, −89.346458**.

- **De dónde sale.** La noticia no da coordenadas. El punto es el de la ficha del puente hamaca
  Malpaneca–Los Naranjos sobre el río Suquiapa en el inventario de puentes colgantes
  Bridgemeister (ficha 7441, <http://www.bridgemeister.com/bridge.php?bid=7441>, consultada el 28
  de noviembre de 2026). La ficha recoge el mismo daño de la tormenta Amanda en junio de 2020.
- **Control.** OpenStreetMap dibuja un puente peatonal sobre el río en ese lugar (la vía
  382409498), con su centro a 6,2 m del punto. OpenStreetMap solo se consultó, y aquí no se
  guarda nada suyo.
- **Incertidumbre.** Lo documentado es el puente entero, de unos 35 m de vano según Bridgemeister.
  El punto puede apartarse unos 20 m del tramo de río afectado.
- **Dentro del recorte.** El punto queda dentro, a 728 m de la escuela.

## Medida

```
$ python -m src.agua --distancia 13.978853 -89.346458 --escuela sv-88118
sv-88118, desde 13.978853, -89.346458:
  línea de escorrentía más cercana: 22.6 m (2625 celdas en su extremo aguas abajo)
  punto bajo más cercano: 41.6 m (relleno 1.00 m, 1852 m²)
```

Desde el centro del puente que dibuja OpenStreetMap, la línea queda a 18,6 m y el punto bajo a
35,4 m.

## Resultado

**Coincide.** El puente queda a 22,6 m de una línea de escorrentía y a 41,6 m de un punto bajo,
los dos a menos de 100 m. Donde la noticia documenta la crecida del Suquiapa, la capa marca una
línea por la que tiende a correr el agua según el relieve.

## Lo que esta prueba no dice

- **La capa es densa.** Tiene 203 líneas y 220 puntos bajos en unos 16 km². Con este umbral,
  también coincidirían más de la mitad de los puntos del recorte: de una malla de 81 × 81 puntos
  sobre él, el 61,3 % queda a menos de 100 m de una línea o de un punto bajo, y el 52,4 % a
  menos de 100 m de una línea. Se reproduce con:

  ```
  python -c "
  import sys, json, numpy as np
  from src.agua import RAIZ_DATOS, distancias
  sys.stdout.reconfigure(encoding='utf-8')
  capa = json.loads((RAIZ_DATOS / 'sv-88118' / 'agua.geojson').read_text(encoding='utf-8'))
  puntos = [(la, lo) for la in np.linspace(13.956944, 13.994444, 81) for lo in np.linspace(-89.359722, -89.321389, 81)]
  d = [distancias(capa, la, lo) for la, lo in puntos]
  algo = sum(min(x['escorrentia'][0], x['punto_bajo'][0]) < 100 for x in d)
  linea = sum(x['escorrentia'][0] < 100 for x in d)
  print(f'{len(d)} puntos; a menos de 100 m de una línea o de un punto bajo: {algo} ({100 * algo / len(d):.1f} %); de una línea: {linea} ({100 * linea / len(d):.1f} %)')
  "
  ```

  ```
  6561 puntos; a menos de 100 m de una línea o de un punto bajo: 4021 (61.3 %); de una línea: 3438 (52.4 %)
  ```
- **Es un solo caso**, no una muestra.
- **La acumulación solo cuenta el recorte.** Las 2625 celdas, unas 243 ha, son las del recorte
  que desaguan a esa línea. El Suquiapa llega de fuera del recorte, así que la cifra no mide la
  cuenca del río.
- **El relieve tiene cuadros de 30 m.** No ve el puente, el cauce menor, los muros ni las
  canaletas. La capa muestra por dónde tiende a correr el agua según el relieve. No simula
  caudal, profundidad ni hasta dónde llega una crecida.
- **No es un pronóstico ni una evaluación oficial de riesgo.** Que coincida un caso de 2020 no
  dice nada de lo que pasará con otra lluvia.

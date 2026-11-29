// Orden #79. CHIRPS v3.0 diario en el punto de cada escuela, para compararlo con ERA5.
//
// Ejecución, una sola vez:
// 1. En code.earthengine.google.com, script nuevo: pegar este archivo entero y pulsar Run.
// 2. En la consola tienen que salir 16436 imágenes de DAILY_RNL y 10227 de DAILY_SAT. Si
//    sale otra cifra o un error, no lanzar nada y copiar la consola en la issue #79.
// 3. En la pestaña Tasks aparecen tres tareas: chirps_diaria, chirps_diaria-sat y
//    chirps_pixeles. Pulsar RUN en cada una y aceptar el diálogo sin cambiar nada: la
//    carpeta de Drive es sarcae-lat-orden-79 y el formato, CSV.
// 4. No volver a pulsar Run ni relanzar una tarea lenta: cada ejecución vuelve a gastar
//    cuota. Si una tarea falla, copiar su error en la issue #79.
//
// Coste: solo las tres tareas calculan. Cada una lee cada imagen diaria una sola vez y saca
// el píxel de las tres escuelas en la misma pasada. La consola solo cuenta imágenes, y el
// mapa solo dibuja tres puntos. Earth Engine no ordena nada: lo ordena src/chirps_recorte.py.
//
// Colecciones del catálogo de Earth Engine, consultado el 2026-11-28:
// - UCSB-CHC/CHIRPS/V3/DAILY_RNL: la péntada de CHIRPS v3.0 repartida entre sus días con
//   la lluvia diaria de ERA5. Desde 1981.
// - UCSB-CHC/CHIRPS/V3/DAILY_SAT: la misma péntada repartida con IMERG Late V07. El
//   Climate Hazards Center la publica desde 1998 (daily/final/readme.txt), y se pide
//   desde ahí aunque la ficha del catálogo diga 1981.
// Cada imagen es un día UTC: según el readme, el valor del día D reparte la lluvia de
// cerca de las 00:00 UTC de D a las 00:00 UTC de D+1.

var ESCUELAS = {
  'sv-88118': {lon: -89.34056, lat: 13.97567},
  'co-nicolas-esguerra': {lon: -74.12200, lat: 4.63279},
  've-rafael-maria-baralt': {lon: -71.62749, lat: 10.67002}
};
var VARIANTES = {
  'chirps_diaria': {id: 'UCSB-CHC/CHIRPS/V3/DAILY_RNL', desde: '1981-01-01', dias: 16436},
  'chirps_diaria-sat': {id: 'UCSB-CHC/CHIRPS/V3/DAILY_SAT', desde: '1998-01-01', dias: 10227}
};
var HASTA_EXCLUSIVO = '2026-01-01';
var DRIVE = 'sarcae-lat-orden-79';

var puntos = ee.FeatureCollection(Object.keys(ESCUELAS).map(function (slug) {
  return ee.Feature(ee.Geometry.Point([ESCUELAS[slug].lon, ESCUELAS[slug].lat]),
                    {escuela: slug});
}));

function imagenes(variante) {
  return ee.ImageCollection(variante.id).select('precipitation')
    .filterDate(variante.desde, HASTA_EXCLUSIVO);
}

// Sin crs ni scale, reduceRegions trabaja en la proyección nativa de la imagen: en cada
// punto da el valor del píxel de 0,05° que lo contiene. Un píxel enmascarado deja mm
// vacío, y src.chirps_recorte lo rechaza.
function serie(variante) {
  return imagenes(variante).map(function (imagen) {
    var fecha = imagen.date().format('yyyy-MM-dd', 'UTC');
    return imagen.reduceRegions({
      collection: puntos,
      reducer: ee.Reducer.first().setOutputs(['mm'])
    }).map(function (punto) {
      return punto.set('fecha', fecha);
    });
  }).flatten();
}

// El centro del píxel de CHIRPS que contiene cada escuela, en la misma proyección.
var proyeccion = imagenes(VARIANTES['chirps_diaria']).first().projection();
var pixeles = ee.Image.pixelLonLat().rename(['lon', 'lat']).reproject(proyeccion)
  .reduceRegions({collection: puntos, reducer: ee.Reducer.first()});

function exportar(coleccion, nombre, campos) {
  Export.table.toDrive({
    collection: coleccion,
    description: nombre,
    folder: DRIVE,
    fileNamePrefix: nombre,
    fileFormat: 'CSV',
    selectors: campos
  });
}

Object.keys(VARIANTES).forEach(function (nombre) {
  var variante = VARIANTES[nombre];
  print(variante.id + ': imágenes (se esperan ' + variante.dias + ')',
        imagenes(variante).size());
  exportar(serie(variante), nombre, ['escuela', 'fecha', 'mm']);
});
exportar(pixeles, 'chirps_pixeles', ['escuela', 'lat', 'lon']);

Map.addLayer(puntos, {color: 'ff0000'}, 'escuelas');
Map.centerObject(puntos, 4);

"""Las capas del mapa del ejemplo (orden #66).

Pasan el contrato de datos, `relieve.json` coincide con sus teselas y lo versionado está al día
con `src/capas_ejemplo.py`. Y la regla del calor sin ningún dato, en el módulo del mapa: con un
`calor.geojson` fabricado, todo `sin_dato`, el mapa trata la capa como si faltara. Esa prueba
importa `web/js/mapa-capas.js` con Node, y se salta si Node no está instalado.
"""

import copy
import json
import shutil
import subprocess

import numpy as np
import pytest

from src import capas_ejemplo, contrato
from src.relieve import TILE, lonlat_to_tile, pixel_centers, read_png, terrarium_decode, tiles_for

RAIZ = capas_ejemplo.RAIZ
EJEMPLO = RAIZ / capas_ejemplo.DESTINO
CAPAS = ("relieve/", "edificios.geojson", "calor.geojson", "cobertura.png", "capas.json",
         "agua.geojson")
NODE = shutil.which("node")


def leer(nombre, carpeta=EJEMPLO):
    return json.loads((carpeta / nombre).read_text(encoding="utf-8"))


def test_las_capas_del_ejemplo_pasan_el_contrato(capsys):
    assert contrato.main([str(EJEMPLO)]) == 0
    salida = capsys.readouterr().out
    filas = {linea.split()[0]: linea for linea in salida.splitlines() if linea.startswith("ejemplo/")}
    for nombre in CAPAS:
        assert "en orden" in filas[f"ejemplo/{nombre}"], filas[f"ejemplo/{nombre}"]
    assert "ejemplo, mapa:" in salida and "de 2000 KB (dentro del límite)" in salida
    # Todas llevan "ejemplo": true y el aviso de que sus cifras son ficticias.
    for nombre in ("relieve/relieve.json", "capas.json"):
        assert leer(nombre)["ejemplo"] is True
    for nombre in ("edificios.geojson", "calor.geojson", "agua.geojson"):
        assert leer(nombre)["metadatos"]["ejemplo"] is True
        assert "ficticias" in leer(nombre)["metadatos"]["aviso"]


def test_relieve_json_coincide_con_las_teselas():
    r = leer("relieve/relieve.json")
    carpeta = EJEMPLO / "relieve"
    en_disco = sorted(p.relative_to(carpeta).as_posix() for p in carpeta.rglob("*.png"))
    assert en_disco == r["teselas"]

    # Son las que cubren bounds en cada zum de minzoom a maxzoom, ni una más ni una menos.
    oeste, sur, este, norte = r["bounds"]
    caja = {"oeste": oeste, "sur": sur, "este": este, "norte": norte}
    esperadas = sorted(f"{z}/{x}/{y}.png" for z in range(r["minzoom"], r["maxzoom"] + 1)
                       for x, y in tiles_for(caja, z))
    assert en_disco == esperadas

    # Cada altura es un múltiplo de precision_m, y dentro de bounds está en elevacion_recorte_m.
    bajo, alto = r["elevacion_recorte_m"]["min"], r["elevacion_recorte_m"]["max"]
    for nombre in en_disco:
        z, x, y = (int(p) for p in nombre[:-4].split("/"))
        alturas = terrarium_decode(read_png(carpeta / nombre))
        pasos = alturas / r["precision_m"]
        assert np.all(np.abs(pasos - np.round(pasos)) < 1e-9), nombre
        lon, lat = pixel_centers(z, x, y)
        dentro = (lon >= oeste) & (lon <= este) & (lat >= sur) & (lat <= norte)
        assert dentro.any(), f"{nombre} no toca bounds"
        assert bajo <= alturas[dentro].min() and alturas[dentro].max() <= alto, nombre

    # En el punto, la tesela del zum mayor da la altitud de relieve.json, que es la de escuela.json.
    z = r["maxzoom"]
    px, py = lonlat_to_tile(r["punto"]["lon"], r["punto"]["lat"], z)
    x, y = int(px), int(py)
    alturas = terrarium_decode(read_png(carpeta / str(z) / str(x) / f"{y}.png"))
    en_el_punto = float(alturas[int((py - y) * TILE), int((px - x) * TILE)])
    assert abs(en_el_punto - r["altitud_escuela_m"]) <= 0.5
    assert r["altitud_escuela_m"] == leer("escuela.json")["altitud"]["valor"]


def test_lo_versionado_esta_al_dia_con_el_script():
    procedencia = leer("capas.json")["generado"]
    jsons, mosaico, rgb = capas_ejemplo.documentos(RAIZ, procedencia)
    for nombre, datos in jsons.items():
        assert leer(nombre) == datos, nombre
    for nombre, matriz in mosaico.items():
        assert np.array_equal(read_png(EJEMPLO / "relieve" / nombre), matriz), nombre
    assert np.array_equal(read_png(EJEMPLO / "cobertura.png"), rgb)


def test_el_esquema_se_coloca_en_el_punto_del_ejemplo():
    calor = leer("calor.geojson")
    esquema = leer(capas_ejemplo.ESQUEMA, RAIZ)
    valores = [t for fila in esquema["entorno_calor"]["valores"] for t in fila]
    assert [f["properties"]["t_superficie_c"] for f in calor["features"]] == valores
    # El cuadro central es el de la escuela, y tiene la temperatura de calor_landsat.
    escuela = [f for f in calor["features"]
               if _contiene(f["geometry"]["coordinates"][0], capas_ejemplo.LON, capas_ejemplo.LAT)]
    assert [f["properties"]["t_superficie_c"] for f in escuela] == [esquema["calor_landsat"]["t_superficie"]]
    edificios = leer("edificios.geojson")
    assert [f["properties"]["altura"] for f in edificios["features"]] == \
        [v["altura"] for v in esquema["volumenes"]]
    assert leer("capas.json")["edificios"] == {"con_altura": len(esquema["volumenes"]), "sin_altura": 0}


def _contiene(anillo, lon, lat):
    lons = [p[0] for p in anillo]
    lats = [p[1] for p in anillo]
    return min(lons) < lon < max(lons) and min(lats) < lat < max(lats)


def test_el_script_no_mezcla_teselas_de_otra_ejecucion(tmp_path, monkeypatch):
    (tmp_path / capas_ejemplo.ESQUEMA).parent.mkdir(parents=True)
    shutil.copy(RAIZ / capas_ejemplo.ESQUEMA, tmp_path / capas_ejemplo.ESQUEMA)
    monkeypatch.setattr(capas_ejemplo, "RAIZ", tmp_path)
    assert capas_ejemplo.main([]) == 0
    sobrante = tmp_path / capas_ejemplo.DESTINO / "relieve" / "16" / "0" / "0.png"
    sobrante.parent.mkdir(parents=True)
    sobrante.write_bytes(b"")
    with pytest.raises(SystemExit, match="se quitan a mano"):
        capas_ejemplo.main([])


@pytest.mark.skipif(NODE is None, reason="hace falta Node para importar el módulo del mapa")
def test_un_calor_sin_ningun_dato_se_trata_como_si_faltara(tmp_path):
    lleno = leer("calor.geojson")
    vacio = copy.deepcopy(lleno)
    for f in vacio["features"]:
        f["properties"].update(t_superficie_c=None, n_escenas=2, sin_dato=True)
    # Sigue siendo un calor.geojson del contrato: el archivo está, pero no trae ningún valor.
    errores = contrato.Errores()
    contrato.validar_calor(errores, vacio, "ejemplo", True, {})
    assert errores.lista == []
    (tmp_path / "vacio.geojson").write_text(json.dumps(vacio), encoding="utf-8")
    (tmp_path / "lleno.geojson").write_text(json.dumps(lleno), encoding="utf-8")

    modulo = (RAIZ / "web" / "js" / "mapa-capas.js").as_uri()
    programa = f"""
        import {{ readFileSync }} from "node:fs";
        import {{ FALTA, estilo, resumenCalor, visibles }} from "{modulo}";
        const leer = (ruta) => JSON.parse(readFileSync(ruta, "utf8"));
        const punto = {{ lat: {capas_ejemplo.LAT}, lon: {capas_ejemplo.LON} }};
        const capasDe = (calor) => estilo({{
          capas: {{ calorGeojson: calor }}, urls: {{}}, punto, sol: null, capa: "calor", vista: "2d",
          calor: resumenCalor(calor, punto),
          colores: {{ fondo: "#000000", calor: ["#111111", "#222222", "#333333", "#444444", "#555555"] }},
        }}).layers.map((l) => l.id);
        console.log(JSON.stringify({{
          vacio: resumenCalor(leer(process.argv[1]), punto),
          nulo: resumenCalor(null, punto),
          lleno: resumenCalor(leer(process.argv[2]), punto),
          capasVacio: capasDe(leer(process.argv[1])),
          capasLleno: capasDe(leer(process.argv[2])),
          seVeVacio: visibles("calor", "2d", {{ calor: false }}).calor,
          falta: FALTA.calor,
        }}));
    """
    salida = subprocess.run([NODE, "--input-type=module", "-e", programa,
                             str(tmp_path / "vacio.geojson"), str(tmp_path / "lleno.geojson")],
                            capture_output=True, text=True, encoding="utf-8", check=True)
    r = json.loads(salida.stdout)

    # Sin ningún cuadro con dato, la capa es como si faltara: ni se dibuja ni tiene tabla, y el
    # mapa lo dice con el texto de una capa que falta.
    assert r["vacio"] is None and r["nulo"] is None and r["seVeVacio"] is False
    assert not {"calor", "calor-sin-dato", "calor-escuela"} & set(r["capasVacio"])
    assert r["falta"] == "Todavía no hay temperatura de la superficie para esta escuela."

    # Con datos, la tabla trae el mínimo, la mediana, el máximo y el cuadro de la escuela, los
    # mismos de calor.geojson.
    valores = sorted(f["properties"]["t_superficie_c"] for f in lleno["features"])
    assert r["lleno"]["min"] == valores[0] and r["lleno"]["max"] == valores[-1]
    assert r["lleno"]["mediana"] == valores[len(valores) // 2]
    assert r["lleno"]["escuela"]["t"] == leer(capas_ejemplo.ESQUEMA, RAIZ)["calor_landsat"]["t_superficie"]
    assert {"calor", "calor-sin-dato", "calor-escuela"} <= set(r["capasLleno"])


@pytest.mark.skipif(NODE is None, reason="hace falta Node para importar el módulo del mapa")
def test_las_clases_del_calor_no_repiten_borde_con_un_rango_pequeno(tmp_path):
    # El caso de la revisión del #117: dos cuadros con dato, 30,0 y 30,3 °C, y el resto
    # sin_dato. Con cinco clases redondeadas a una décima, dos bordes salían iguales, y MapLibre
    # rechazaba el estilo entero.
    calor = leer("calor.geojson")
    for i, f in enumerate(calor["features"]):
        f["properties"].update(t_superficie_c=[30.0, 30.3][i] if i < 2 else None,
                               n_escenas=12 if i < 2 else 2, sin_dato=i >= 2)
    errores = contrato.Errores()
    contrato.validar_calor(errores, calor, "ejemplo", True, {})
    assert errores.lista == []
    (tmp_path / "calor.geojson").write_text(json.dumps(calor), encoding="utf-8")

    modulo = (RAIZ / "web" / "js" / "mapa-capas.js").as_uri()
    programa = f"""
        import {{ readFileSync }} from "node:fs";
        import {{ clasesCalor, estilo, resumenCalor }} from "{modulo}";
        const calor = JSON.parse(readFileSync(process.argv[1], "utf8"));
        const punto = {{ lat: {capas_ejemplo.LAT}, lon: {capas_ejemplo.LON} }};
        const resumen = resumenCalor(calor, punto);
        const capa = estilo({{
          capas: {{ calorGeojson: calor }}, urls: {{}}, punto, sol: null, capa: "calor", vista: "2d",
          calor: resumen,
          colores: {{ fondo: "#000000", calor: ["#111111", "#222222", "#333333", "#444444", "#555555"] }},
        }}).layers.find((l) => l.id === "calor");
        // Todos los rangos de 0,0 a 30,0 °C, en décimas, desde tres mínimos.
        const barrido = [27.5, 30.0, 33.7].flatMap((min) => Array.from({{ length: 301 }}, (_, d) => {{
          const max = Math.round((min + d / 10) * 10) / 10;
          return {{ min, max, d, clases: clasesCalor(min, max) }};
        }}));
        console.log(JSON.stringify({{ clases: resumen.clases, color: capa.paint["fill-color"], barrido }}));
    """
    salida = subprocess.run([NODE, "--input-type=module", "-e", programa, str(tmp_path / "calor.geojson")],
                            capture_output=True, text=True, encoding="utf-8", check=True)
    r = json.loads(salida.stdout)

    # Tres clases de una décima, y los escalones del step, estrictamente crecientes.
    assert [(c["desde"], c["hastaVisible"]) for c in r["clases"]] == [(30.0, 30.0), (30.1, 30.1), (30.2, 30.3)]
    assert r["color"][0] == "step"
    escalones = r["color"][3::2]
    assert escalones == [30.1, 30.2]
    assert all(a < b for a, b in zip(escalones, escalones[1:]))

    # En cualquier rango: cinco clases como mucho, del mínimo al máximo, sin repetir borde.
    for caso in r["barrido"]:
        clases = caso["clases"]
        desdes = [c["desde"] for c in clases]
        assert len(clases) == max(1, min(5, caso["d"])), caso
        assert desdes[0] == caso["min"] and clases[-1]["hasta"] == caso["max"], caso
        assert all(a < b for a, b in zip(desdes, desdes[1:])), caso
        assert all(c["desde"] <= c["hastaVisible"] <= c["hasta"] for c in clases), caso

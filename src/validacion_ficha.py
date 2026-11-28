"""La métrica de validación de ERA5 en la ficha de cada escuela, como límite declarado.

Lee el `metrics.json` más reciente de `experiments/*-validacion-ancla/` (la #54) y de
`experiments/*-validacion-replicas/` (la #56), por la fecha del nombre de la carpeta, y
escribe `web/datos/<slug>/validacion.json` con el contrato de datos
(`docs/contrato-datos.md`, sección `<slug>/validacion.json`). La serie de la estación no
está en el repositorio: solo se publica la métrica (#46 y #39).

Uso, desde la raíz del repositorio:

    python -m src.validacion_ficha --todas
    python -m src.validacion_ficha --escuela sv-88118 --comprobar

`--comprobar` regenera y compara con lo versionado, sin el bloque `generado`. Si la #39
respondiera que los datos de una estación no se pueden usar, su escuela entra en
`RETIRADAS` con el motivo, y su `validacion.json` queda con `estado: "retirada"`, sin
cifras.
"""

import argparse
import json
import shlex
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATOS = ROOT / "web" / "datos"
EXPERIMENTOS = ROOT / "experiments"

CONTRATO = 1

# Escuelas cuya validación se retira, con el motivo (la #39, si dice que esos datos no se
# usan). Vacía: el 28 de noviembre se decidió publicar solo la métrica.
RETIRADAS = {}

# Las estaciones de cada experimento: las de la ancla son del CDS; las de las réplicas, de
# GHCNh. `experimento` es el nombre de la carpeta bajo experiments/, sin la fecha.
ESTACIONES_FUENTE = {
    "validacion-ancla": "insitu-observations-surface-land, Climate Data Store (C3S)",
    "validacion-replicas": "GHCNh, NOAA NCEI",
}
FUENTES = {
    "validacion-ancla": [
        {"nombre": "Observaciones sub-diarias de superficie (C3S)",
         "version": "insitu-observations-surface-land v3.0.0",
         "licencia": "CC-BY-4.0",
         "url": "https://cds.climate.copernicus.eu/datasets/insitu-observations-surface-land"},
        {"nombre": "ERA5, serie horaria por punto (ECMWF, para el C3S)",
         "version": "reanalysis-era5-single-levels-timeseries", "licencia": "CC-BY-4.0",
         "url": "https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels-timeseries"},
    ],
    "validacion-replicas": [
        {"nombre": "Global Historical Climatology Network-Hourly (NOAA NCEI)",
         "version": "GHCNh v1", "licencia": "CC0-1.0",
         "url": "https://www.ncei.noaa.gov/products/global-historical-climatology-network-hourly"},
        {"nombre": "ERA5, serie horaria por punto (ECMWF, para el C3S)",
         "version": "reanalysis-era5-single-levels-timeseries", "licencia": "CC-BY-4.0",
         "url": "https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels-timeseries"},
    ],
}

QUE_SE_VALIDA = {
    "validacion-ancla": "la temperatura del aire hora a hora, de 07:00 a 17:00 hora "
                        "local todos los días de la semana, sin las máximas ni las "
                        "mínimas diarias",
    "validacion-replicas": "la media, la máxima y la mínima diarias de la temperatura "
                           "del aire",
}
NOMBRES_VARIABLE = {"horaria": "Temperatura horaria de 07:00 a 17:00",
                    "media": "Media diaria", "maxima": "Máxima diaria",
                    "minima": "Mínima diaria"}
VARIABLES_REPLICAS = ("media", "maxima", "minima")

NOTA_LICENCIA = ("La serie de la estación no está en el repositorio: solo se publica "
                 "la métrica (#46 y #39).")
TEXTO = {
    "estudiante": "Comparamos ERA5 con una estación que mide la temperatura en la zona. "
                  "La diferencia dice cuánto se aparta ERA5 del aire que mide la "
                  "estación. No es una nota para la escuela.",
    "docente": "ERA5 se comparó con una estación de la zona. El sesgo y el error "
               "cuadrático medio son una limitación que se declara, no una calificación "
               "de la escuela.",
    "direccion": "La comparación con la estación muestra cuánto se aparta ERA5 del aire "
                 "medido en la zona. Es una limitación que se declara, no una "
                 "calificación, y la estación no está en la escuela.",
}


def _r1(x: float) -> float:
    return round(float(x), 1) + 0.0  # sin −0.0


def _leer_json(ruta: Path) -> dict:
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def experimento_reciente(experiments: Path, tipo: str) -> Path:
    """La carpeta `experiments/<AAAAMMDD>-<tipo>` más reciente, por la fecha del nombre."""
    candidatas = sorted(p for p in experiments.glob(f"*-{tipo}") if p.is_dir())
    if not candidatas:
        raise SystemExit(f"no hay experiments/*-{tipo}")
    return candidatas[-1]


def _metricas(bloque: dict) -> dict:
    """Sesgo y ECM de `bloque` (con sus claves `sesgo_k` y `error_cuadratico_medio_k`),
    redondeados a una décima."""
    return {
        "sesgo": _r1(bloque["sesgo_k"]),
        "error_cuadratico_medio": _r1(bloque["error_cuadratico_medio_k"]),
    }


def _periodo(por_anio: dict) -> dict:
    anios = sorted(int(a) for a in por_anio)
    return {"desde": f"{anios[0]}-01-01", "hasta": f"{anios[-1]}-12-31"}


def documento_validacion(slug: str, ficha: dict, tipo: str, metrics: dict,
                         carpeta: Path, distancia_km: float) -> dict:
    """El cuerpo de `validacion.json` de `slug`, sin la cabecera.

    `tipo` es `validacion-ancla` o `validacion-replicas`, y `metrics` el metrics.json del
    experimento. `ficha` es la entrada de la escuela en `escuelas.json`.
    """
    if slug in RETIRADAS:
        return {"escuela": slug, "estado": "retirada", "motivo": RETIRADAS[slug],
                "texto": dict(TEXTO)}

    if tipo == "validacion-ancla":
        estacion, total = metrics["estacion"], metrics["total"]
        por_anio = metrics["por_anio"]
        variables = [{
            "id": "horaria",
            "nombre": NOMBRES_VARIABLE["horaria"],
            "emparejados": {"valor": int(total["horas"]), "unidad": "horas"},
            "sin_correccion": _metricas(total["sin_correccion"]),
            "con_correccion": _metricas(total["con_correccion"]),
        }]
        nombre, altitud = estacion["nombre"], estacion["z_estacion_m"]
    else:
        estacion = metrics["estaciones"][ficha["estacion"]["id"]]
        total = estacion["total"]
        por_anio = estacion["por_anio"]
        variables = [{
            "id": variable,
            "nombre": NOMBRES_VARIABLE[variable],
            "emparejados": {"valor": int(total["dias"]), "unidad": "días"},
            "sin_correccion": _metricas(total[variable]["sin_correccion"]),
            "con_correccion": _metricas(total[variable]["con_correccion"]),
        } for variable in VARIABLES_REPLICAS]
        nombre, altitud = estacion["nombre"], estacion["z_estacion_m"]

    return {
        "escuela": slug,
        "estado": "publicada",
        "motivo": None,
        "estacion": {
            "nombre": nombre.title() if nombre.isupper() else nombre,
            "fuente": ESTACIONES_FUENTE[tipo],
            "distancia": {"valor": _r1(distancia_km), "unidad": "km"},
            "altitud": {"valor": _r1(altitud), "unidad": "m"},
        },
        "periodo": _periodo(por_anio),
        "que_se_valida": QUE_SE_VALIDA[tipo],
        "unidad": "K",
        "variables": variables,
        "nota_licencia": NOTA_LICENCIA,
        "experimento": {"ruta": f"experiments/{carpeta.name}",
                        "commit": metrics.get("commit", "desconocido")},
        "texto": dict(TEXTO),
    }


def con_cabecera(cuerpo: dict, generado: dict, fuentes: list) -> dict:
    doc = {"contrato": CONTRATO, "generado": generado, "fuentes": fuentes}
    doc.update(cuerpo)
    return doc


def entradas(experiments: Path = EXPERIMENTOS) -> dict:
    """`{tipo: (carpeta, metrics)}` de los dos experimentos más recientes."""
    salida = {}
    for tipo in ("validacion-ancla", "validacion-replicas"):
        carpeta = experimento_reciente(experiments, tipo)
        salida[tipo] = (carpeta, _leer_json(carpeta / "metrics.json"))
    return salida


def tipo_de(ficha: dict) -> str:
    return "validacion-ancla" if ficha.get("ancla") else "validacion-replicas"


def resumen(slug: str, doc: dict) -> list:
    """Las líneas que imprime cada escuela: estación, distancia y las cifras."""
    if doc["estado"] == "retirada":
        return [f"{slug}: retirada ({doc['motivo']})"]
    est = doc["estacion"]
    lineas = [f"{slug}: {est['nombre']} ({est['fuente']}), a "
              f"{est['distancia']['valor']} km y {est['altitud']['valor']} m, "
              f"{doc['periodo']['desde']} a {doc['periodo']['hasta']}"]
    for v in doc["variables"]:
        sin, con = v["sin_correccion"], v["con_correccion"]
        lineas.append(
            f"  {v['id']}: {v['emparejados']['valor']} {v['emparejados']['unidad']}; "
            f"sesgo {sin['sesgo']:+.1f} K y ECM {sin['error_cuadratico_medio']:.1f} K "
            f"sin corrección; sesgo {con['sesgo']:+.1f} K y ECM "
            f"{con['error_cuadratico_medio']:.1f} K con corrección")
    return lineas


def _sin_generado(doc: dict) -> dict:
    return {k: v for k, v in doc.items() if k != "generado"}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--todas", action="store_true",
                       help="todas las escuelas de escuelas.json")
    grupo.add_argument("--escuela", help="un slug de escuelas.json")
    parser.add_argument("--comprobar", action="store_true",
                        help="recalcula y compara con lo versionado, sin escribir")
    args = parser.parse_args(argv)

    from src.recortes import generado, guardar_json

    escuelas = _leer_json(DATOS / "escuelas.json")["escuelas"]
    fichas = escuelas if args.todas else \
        [next((e for e in escuelas if e["slug"] == args.escuela), None)]
    if fichas == [None]:
        parser.error(f"{args.escuela} no está en web/datos/escuelas.json")
    experimentos = entradas()
    comando = "python -m src.validacion_ficha " + \
        ("--todas" if args.todas else f"--escuela {args.escuela}")
    gen = generado(shlex.join(comando.split()))

    documentos = {}
    for ficha in fichas:
        slug = ficha["slug"]
        tipo = tipo_de(ficha)
        carpeta, metrics = experimentos[tipo]
        cuerpo = documento_validacion(slug, ficha, tipo, metrics, carpeta,
                                      ficha["estacion"]["distancia_km"])
        doc = con_cabecera(cuerpo, gen, FUENTES[tipo])
        documentos[slug] = doc
        for linea in resumen(slug, cuerpo):
            print(linea)

    if not args.comprobar:
        for slug, doc in documentos.items():
            destino = DATOS / slug
            destino.mkdir(parents=True, exist_ok=True)
            guardar_json(destino / "validacion.json", doc)
            print(f"escrito: web/datos/{slug}/validacion.json")
        return 0

    fallos = []
    for slug, nuevo in documentos.items():
        ruta = DATOS / slug / "validacion.json"
        if not ruta.exists():
            fallos.append(f"{slug}/validacion.json: no existe")
            continue
        versionado = _sin_generado(_leer_json(ruta))
        recalculado = json.loads(json.dumps(_sin_generado(nuevo), ensure_ascii=False))
        if versionado != recalculado:
            distintos = sorted(k for k in set(versionado) | set(recalculado)
                               if versionado.get(k) != recalculado.get(k))
            fallos.append(f"{slug}/validacion.json: distinto en {', '.join(distintos)}")
    for fallo in fallos:
        print(f"[FALLA] {fallo}")
    print("validación en orden: lo versionado coincide con el recálculo" if not fallos
          else f"validación con {len(fallos)} diferencias")
    return 0 if not fallos else 1


if __name__ == "__main__":
    sys.exit(main())

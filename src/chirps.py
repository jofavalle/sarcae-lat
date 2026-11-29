"""Lluvia de ERA5 frente a CHIRPS v3.0 en el punto de cada escuela, de 1981 a 2025 (#79).

Lee de cada escuela el recorte de ERA5 (`recortes/<escuela>/era5/serie.parquet`) y el de
CHIRPS (`recortes/<escuela>/chirps/`, de `src/chirps_recorte.py`), y calcula:

- los totales anuales de 1981 a 2025 en las dos fuentes, y el sesgo medio anual, ERA5 menos
  CHIRPS;
- la correlación de las series diarias: con `DAILY_RNL` de 1981 a 2025, y con `DAILY_SAT`
  de 1998 a 2025;
- el p99 de la lluvia diaria de 1991–2020 en cada fuente, con los días secos, y los días de
  cada año que superan el de su fuente.

**El día.** CHIRPS etiqueta cada valor con un día UTC: el del día D reparte la lluvia de
cerca de las 00:00 UTC de D a las 00:00 UTC de D+1 (readme diario del Climate Hazards Center).
ERA5 se agrega igual: el día UTC D suma las horas que terminan en (D 00:00, D+1 00:00] UTC.
Es `lluvia_diaria` de `src/indicadores.py` con huso 0. La ficha, en cambio, usa días locales.

**Las dos variantes.** `DAILY_RNL` y `DAILY_SAT` reparten la misma péntada de CHIRPS entre sus
días: la primera con la lluvia diaria de ERA5 y la segunda con IMERG Late V07, que empieza en
1998. Sus totales anuales coinciden (se comprueba). `DAILY_RNL` cubre todo el periodo y da los
totales, el p99 y los días sobre él. Su correlación diaria con ERA5 sale alta por construcción,
y por eso la correlación que no depende de ERA5 es la de `DAILY_SAT`.

Escribe en `--salida` el `config.yaml` y el `metrics.json` del experimento. La diferencia
entre las fuentes es una limitación que se declara, no una calificación de ninguna de las dos.

Uso, desde la raíz del repositorio:

    python -m src.chirps --salida experiments/AAAAMMDD-lluvia-chirps
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from src.chirps_recorte import DIA, URL_LICENCIA, VARIANTES, cita, filas_diarias
from src.indicadores import ERA5, dias_sobre, en_periodo, lluvia_diaria, p99
from src.recortes import inventario
from src.validacion import _commit, _yaml

ROOT = Path(__file__).resolve().parents[1]
RECORTES = ROOT / "recortes"
ESCUELAS = ("sv-88118", "co-nicolas-esguerra", "ve-rafael-maria-baralt")

PERIODO = (1981, 2025)
PERIODO_SAT = (1998, 2025)
BASE_P99 = (1991, 2020)
DIAS_BASE_P99 = 10958          # 30 años, con 8 bisiestos
RNL, SAT = "DAILY_RNL", "DAILY_SAT"
ARCHIVO = {RNL: "diaria.csv", SAT: "diaria-sat.csv"}
DIA_ERA5 = ("día UTC: el día D suma las horas que terminan en (D 00:00, D+1 00:00] UTC, "
            "porque la fila T de tp es la lluvia de la hora que termina en T "
            "(src/indicadores.py, lluvia_diaria con huso 0); solo días con sus 24 horas")
LIMITES = [
    "la diferencia entre ERA5 y CHIRPS es una limitación que se declara, no una calificación "
    "de ninguna de las dos fuentes",
    "ERA5 es el punto de rejilla de 0,25° más cercano a la escuela y CHIRPS el píxel de 0,05° "
    "que la contiene: no describen la misma superficie",
    "CHIRPS diario es una péntada repartida entre sus días: sus extremos diarios no son "
    "extremos independientes medidos en estaciones (readme diario de CHIRPS v3.0)",
    "DAILY_RNL reparte la péntada con ERA5: su acuerdo diario con ERA5 sale por construcción y "
    "no es una validación independiente (readme diario de CHIRPS v3.0)",
    "el día de CHIRPS es una etiqueta UTC del reparto; las estaciones que entran en la péntada "
    "tienen ventanas de observación distintas, y no siempre conocidas",
    "no es un pronóstico ni una evaluación oficial de riesgo",
]


# Núcleo: series y números, sin leer ni escribir.

def era5_diaria_utc(serie: pd.DataFrame) -> pd.Series:
    """Lluvia de ERA5 por día UTC, en mm, con la convención de CHIRPS."""
    return lluvia_diaria(serie, 0)


def dias_del_periodo(periodo: tuple) -> pd.DatetimeIndex:
    return pd.date_range(f"{periodo[0]}-01-01", f"{periodo[1]}-12-31", freq="D")


def tramo_completo(diaria: pd.Series, periodo: tuple, fuente: str) -> pd.Series:
    """La serie del periodo, si tiene cada día una sola vez; si no, ValueError."""
    tramo = en_periodo(diaria, periodo).sort_index()
    esperados = dias_del_periodo(periodo)
    if not tramo.index.equals(esperados):
        raise ValueError(f"{fuente}: {len(tramo)} días en {periodo[0]}–{periodo[1]}, y se "
                         f"esperan los {len(esperados)}, sin huecos ni repetidos")
    return tramo


def totales_anuales(diaria: pd.Series, periodo: tuple, fuente: str) -> pd.Series:
    """Lluvia de cada año del periodo, en mm. Exige el año entero."""
    tramo = tramo_completo(diaria, periodo, fuente)
    return tramo.groupby(tramo.index.year).sum()


def sesgo_anual(era5_anual: pd.Series, chirps_anual: pd.Series) -> dict:
    """Media de (ERA5 − CHIRPS) por año, en mm, y esa media sobre la de CHIRPS."""
    if not era5_anual.index.equals(chirps_anual.index):
        raise ValueError("los totales anuales no cubren los mismos años")
    diferencia = era5_anual - chirps_anual
    media_chirps = float(chirps_anual.mean())
    return {"media_era5": float(era5_anual.mean()), "media_chirps": media_chirps,
            "sesgo": float(diferencia.mean()),
            "sesgo_relativo": float(diferencia.mean()) / media_chirps if media_chirps else None}


def correlacion(a: pd.Series, b: pd.Series, periodo: tuple) -> tuple:
    """Correlación de Pearson de dos series diarias completas del periodo, y sus días."""
    a = tramo_completo(a, periodo, "ERA5")
    b = tramo_completo(b, periodo, "CHIRPS")
    return float(np.corrcoef(a.to_numpy(), b.to_numpy())[0, 1]), int(len(a))


def umbral_p99(diaria: pd.Series) -> tuple:
    """El p99 de 1991–2020 con los días secos, y cuántos días del periodo lo igualan."""
    umbral = p99(diaria, BASE_P99, DIAS_BASE_P99)
    return umbral, int((en_periodo(diaria, BASE_P99) == umbral).sum())


def comparar(era5: pd.Series, rnl: pd.Series, sat: pd.Series) -> dict:
    """Todas las cifras de una escuela, sin redondear. Las tres series son diarias, en mm."""
    anual_era5 = totales_anuales(era5, PERIODO, "ERA5")
    anual_rnl = totales_anuales(rnl, PERIODO, RNL)
    anual_sat = totales_anuales(sat, PERIODO_SAT, SAT)
    p99_era5, empates_era5 = umbral_p99(era5)
    p99_rnl, empates_rnl = umbral_p99(rnl)
    r_rnl, dias_rnl = correlacion(era5, rnl, PERIODO)
    r_sat, dias_sat = correlacion(era5, sat, PERIODO_SAT)
    return {
        "anual_era5": anual_era5,
        "anual_chirps": anual_rnl,
        "sesgo": sesgo_anual(anual_era5, anual_rnl),
        "correlacion": {RNL: (r_rnl, dias_rnl), SAT: (r_sat, dias_sat)},
        "p99": {"era5": p99_era5, "chirps": p99_rnl},
        "empates_p99": {"era5": empates_era5, "chirps": empates_rnl},
        "dias_era5": dias_sobre(era5, p99_era5, PERIODO),
        "dias_chirps": dias_sobre(rnl, p99_rnl, PERIODO),
        "control_sat_rnl": float((anual_sat - anual_rnl.loc[PERIODO_SAT[0]:]).abs().max()),
    }


def media(serie_anual: pd.Series, periodo: tuple) -> float:
    return float(serie_anual.loc[periodo[0]:periodo[1]].mean())


# Lectura

def leer_chirps(ruta: Path, desde: str) -> pd.Series:
    """Un CSV del recorte de CHIRPS como serie diaria en mm, después de comprobarlo."""
    filas = filas_diarias(ruta, desde)
    indice = pd.DatetimeIndex([fecha for fecha, _ in filas])
    return pd.Series([float(mm) for _, mm in filas], index=indice, name="mm")


def _relativa(ruta: Path) -> str:
    """La ruta desde la raíz del repositorio; fuera de él, tal cual (solo para la salida)."""
    try:
        return Path(ruta).resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return Path(ruta).as_posix()


def _leer_json(ruta: Path) -> dict:
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def leer_escuela(slug: str, recortes: Path = RECORTES) -> dict:
    era5_dir, chirps_dir = recortes / slug / "era5", recortes / slug / "chirps"
    for carpeta, orden in ((era5_dir, "#61 y #69"), (chirps_dir, "#79, src/chirps_recorte.py")):
        if not (carpeta / "manifiesto.json").exists():
            raise SystemExit(f"falta el recorte recortes/{slug}/{carpeta.name} ({orden})")
    serie = pd.read_parquet(era5_dir / "serie.parquet")
    return {
        "slug": slug,
        "era5": era5_diaria_utc(serie),
        "rnl": leer_chirps(chirps_dir / ARCHIVO[RNL], VARIANTES[ARCHIVO[RNL]]["desde"]),
        "sat": leer_chirps(chirps_dir / ARCHIVO[SAT], VARIANTES[ARCHIVO[SAT]]["desde"]),
        "celda": _leer_json(era5_dir / "celda.json"),
        "pixel": _leer_json(chirps_dir / "pixel.json"),
        "manifiesto_chirps": _leer_json(chirps_dir / "manifiesto.json"),
        "insumos": {f"recortes/{slug}/{c.name}/{a['nombre']}": a["sha256"]
                    for c in (era5_dir, chirps_dir) for a in inventario(c)},
    }


# Salidas

def redondear(valor, cifras: int = 4):
    """Redondea los decimales de diccionarios y listas anidados; NaN pasa a None."""
    if isinstance(valor, dict):
        return {k: redondear(v, cifras) for k, v in valor.items()}
    if isinstance(valor, list):
        return [redondear(v, cifras) for v in valor]
    if isinstance(valor, float):
        return None if np.isnan(valor) else round(valor, cifras) + 0.0  # sin −0.0
    return valor


def bloque_escuela(ent: dict, cifras: dict) -> dict:
    anual_e, anual_c = cifras["anual_era5"], cifras["anual_chirps"]
    dias_e, dias_c = cifras["dias_era5"], cifras["dias_chirps"]
    s = cifras["sesgo"]
    r = cifras["correlacion"]
    # Las ubicaciones pasan tal cual; solo las cifras se redondean.
    ubicacion = {
        "punto": ent["pixel"]["punto_pedido"],
        "era5": {"punto_rejilla": ent["celda"]["punto_rejilla"], "resolucion_grados": 0.25},
        "chirps": {"pixel_centro": ent["pixel"]["pixel_centro"],
                   "resolucion_grados": ent["pixel"]["resolucion"],
                   "fecha_acceso": ent["manifiesto_chirps"]["fecha_descarga"]},
    }
    return ubicacion | redondear({
        "total_anual_mm": {
            "media_1981_2025": {"era5": s["media_era5"], "chirps": s["media_chirps"]},
            "serie": [{"anio": int(a), "era5": float(anual_e[a]), "chirps": float(anual_c[a])}
                      for a in anual_e.index],
        },
        "sesgo_anual_mm": s["sesgo"],
        "sesgo_anual_relativo": s["sesgo_relativo"],
        "correlacion_diaria": {
            RNL: {"r": r[RNL][0], "dias": r[RNL][1], "periodo": list(PERIODO),
                  "nota": "reparte la péntada con ERA5: el acuerdo diario sale por construcción"},
            SAT: {"r": r[SAT][0], "dias": r[SAT][1], "periodo": list(PERIODO_SAT),
                  "nota": "reparte la péntada con IMERG Late V07, sin ERA5"},
        },
        "p99_mm": {"periodo": list(BASE_P99), "dias_base": DIAS_BASE_P99,
                   "era5": cifras["p99"]["era5"], "chirps": cifras["p99"]["chirps"],
                   "empates": cifras["empates_p99"]},
        "dias_sobre_p99": {
            "media_1991_2020": {"era5": media(dias_e, BASE_P99),
                                "chirps": media(dias_c, BASE_P99)},
            "media_1981_2025": {"era5": media(dias_e, PERIODO),
                                "chirps": media(dias_c, PERIODO)},
            "serie": [{"anio": int(a), "era5": int(dias_e[a]), "chirps": int(dias_c[a])}
                      for a in dias_e.index],
        },
        "control_sat_rnl": {"periodo": list(PERIODO_SAT),
                            "max_diferencia_anual_mm": cifras["control_sat_rnl"]},
        "insumos_sha256": ent["insumos"],
    })


def config() -> dict:
    return {
        "experimento": "lluvia diaria de ERA5 frente a CHIRPS v3.0 en el punto de cada "
                       "escuela, de 1981 a 2025, como límite (#79)",
        "escuelas": list(ESCUELAS),
        "fuentes": {
            "era5": f"{ERA5['version']}: tp horaria del punto de rejilla más cercano a la "
                    "escuela (recortes/<escuela>/era5/serie.parquet)",
            "chirps_rnl": "Google Earth Engine, UCSB-CHC/CHIRPS/V3/DAILY_RNL: la péntada de "
                          "CHIRPS v3.0 repartida con la lluvia diaria de ERA5, desde 1981 "
                          "(recortes/<escuela>/chirps/diaria.csv)",
            "chirps_sat": "Google Earth Engine, UCSB-CHC/CHIRPS/V3/DAILY_SAT: la misma "
                          "péntada repartida con IMERG Late V07, desde 1998 "
                          "(recortes/<escuela>/chirps/diaria-sat.csv)",
            "extraccion": "gee/chirps.js: el píxel de 0,05° que contiene la escuela; "
                          "src/chirps_recorte.py pasa los CSV al recorte sin tocar los valores",
            "documentacion_chirps": "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/daily/"
                                    "final/readme.txt",
        },
        "periodo": {
            "totales_y_sesgo": list(PERIODO),
            "correlacion_rnl": list(PERIODO),
            "correlacion_sat": list(PERIODO_SAT),
            "base_p99": list(BASE_P99),
            "dias_base_p99": DIAS_BASE_P99,
            "dias_sobre_p99": list(PERIODO),
        },
        "dia": {
            "chirps": DIA,
            "era5": DIA_ERA5,
            "nota": "ERA5 se agrega en días UTC solo para compararlo con CHIRPS; la ficha "
                    "usa días locales",
        },
        "variantes": {
            "principal": "DAILY_RNL: cubre 1981–2025 y da los totales, el sesgo, el p99 y los "
                         "días sobre él",
            "independiente": "DAILY_SAT: empieza en 1998 y da la correlación diaria que no "
                             "depende de ERA5",
            "control": "las dos reparten la misma péntada, así que sus totales anuales tienen "
                       "que coincidir de 1998 a 2025",
        },
        "definiciones": {
            "sesgo": "media de 1981–2025 de (total anual de ERA5 menos total anual de "
                     "CHIRPS), en mm",
            "sesgo_relativo": "el sesgo dividido por la media anual de CHIRPS",
            "correlacion": "Pearson de las dos series diarias, con todos los días del periodo",
            "p99": "percentil 99 lineal de la lluvia diaria de 1991–2020, con los días secos "
                   "(numpy, method=linear); cada fuente con el suyo",
            "dias_sobre_p99": "días con lluvia mayor que el p99 de su fuente, estricto",
        },
        "semilla": None,
        "nota_semilla": "no hay semilla: el cálculo no tiene aleatoriedad",
    }


def metricas(bloques: dict, fechas_acceso: list) -> dict:
    fechas = ", ".join(sorted(set(fechas_acceso)))
    return {
        "descripcion": ("Lluvia de ERA5 frente a CHIRPS v3.0 en el punto de cada escuela, en "
                        "días UTC. La diferencia entre las fuentes es una limitación que se "
                        "declara, no una calificación de ninguna de las dos."),
        "fuentes": {
            "era5": {"nombre": ERA5["nombre"], "version": ERA5["version"],
                     "licencia": ERA5["licencia"], "url": ERA5["url"]},
            "chirps": {"nombre": "CHIRPS v3.0, Climate Hazards Center (UCSB)",
                       "colecciones": ["UCSB-CHC/CHIRPS/V3/DAILY_RNL",
                                       "UCSB-CHC/CHIRPS/V3/DAILY_SAT"],
                       "licencia": "CC-BY-4.0", "url_licencia": URL_LICENCIA,
                       "url": "https://www.chc.ucsb.edu/data/chirps3",
                       "fecha_acceso": fechas, "cita": cita(fechas)},
        },
        "escuelas": bloques,
        "limites": list(LIMITES),
        "commit": _commit(),
        "corrida_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def informe(slug: str, b: dict) -> list:
    t, c, p, d = (b["total_anual_mm"]["media_1981_2025"], b["correlacion_diaria"],
                  b["p99_mm"], b["dias_sobre_p99"])
    return [
        f"== {slug}: píxel de CHIRPS {b['chirps']['pixel_centro']['lat']}, "
        f"{b['chirps']['pixel_centro']['lon']}; punto de rejilla de ERA5 "
        f"{b['era5']['punto_rejilla']['lat']}, {b['era5']['punto_rejilla']['lon']}",
        f"lluvia anual media de 1981–2025: ERA5 {t['era5']:.1f} mm y CHIRPS {t['chirps']:.1f} mm",
        f"sesgo (ERA5 menos CHIRPS): {b['sesgo_anual_mm']:+.1f} mm al año "
        f"({100 * b['sesgo_anual_relativo']:+.1f} % de CHIRPS)",
        f"correlación diaria: {c[SAT]['r']:.3f} con {SAT} (1998–2025, {c[SAT]['dias']} días) y "
        f"{c[RNL]['r']:.3f} con {RNL} (1981–2025, {c[RNL]['dias']} días, reparto con ERA5)",
        f"p99 de 1991–2020, con los días secos: ERA5 {p['era5']:.1f} mm y CHIRPS "
        f"{p['chirps']:.1f} mm",
        f"días al año sobre su p99: ERA5 {d['media_1991_2020']['era5']:.2f} y CHIRPS "
        f"{d['media_1991_2020']['chirps']:.2f} en 1991–2020; {d['media_1981_2025']['era5']:.2f} "
        f"y {d['media_1981_2025']['chirps']:.2f} en 1981–2025",
        f"control: los totales anuales de {SAT} y {RNL} difieren como mucho "
        f"{b['control_sat_rnl']['max_diferencia_anual_mm']:.4f} mm de 1998 a 2025",
    ]


def escribir_experimento(salida: Path, cfg: dict, metrics: dict) -> None:
    salida.mkdir(parents=True, exist_ok=True)
    with open(salida / "config.yaml", "w", encoding="utf-8", newline="\n") as f:
        f.write(_yaml(cfg) + "\n")
    with open(salida / "metrics.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(metrics, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--salida", type=Path, required=True, metavar="CARPETA",
                        help="carpeta del experimento: experiments/AAAAMMDD-lluvia-chirps")
    parser.add_argument("--escuela", action="append", choices=ESCUELAS,
                        help="slug; se repite. Por defecto, las tres")
    parser.add_argument("--recortes", type=Path, default=RECORTES, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    bloques, fechas = {}, []
    for slug in args.escuela or ESCUELAS:
        ent = leer_escuela(slug, args.recortes)
        bloques[slug] = bloque_escuela(ent, comparar(ent["era5"], ent["rnl"], ent["sat"]))
        fechas.append(ent["manifiesto_chirps"]["fecha_descarga"])
    escribir_experimento(args.salida, config(), metricas(bloques, fechas))
    for slug, bloque in bloques.items():
        for linea in informe(slug, bloque):
            print(linea)
    print(f"escrito: {_relativa(args.salida / 'config.yaml')}, "
          f"{_relativa(args.salida / 'metrics.json')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

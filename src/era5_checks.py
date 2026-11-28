"""Núcleo puro de la comprobación de una serie horaria de ERA5 en un punto.

Ninguna función de este módulo lee, escribe ni imprime: reciben una tabla y unos números y
devuelven números, de modo que las pruebas las ejercitan con datos fabricados.

La tabla tiene las columnas `time` (hora UTC, con zona), `t2m` y `d2m` (temperatura y punto
de rocío a 2 m, en K) y `tp` (lluvia acumulada en la hora, en m), que son las unidades en que
ERA5 llega del Climate Data Store.

Los rangos de los controles van por sede, en `RANGOS`. Son anchos a propósito: no miden
la calidad de ERA5, sino que detectan los errores de manejo que dan un número plausible,
como unas horas en hora local, una lluvia en milímetros o grados Celsius tomados por
kelvin.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

# Gravedad estándar con la que ECMWF define el geopotencial: altura = z / G0.
G0 = 9.80665  # m/s2

# Rangos de los controles por sede: la hora UTC del máximo del ciclo diario, la lluvia
# anual en m y la temperatura media en K. El máximo cae entre el mediodía y la primera
# tarde local; una serie guardada en hora local lo pondría entre las 11 y las 15 en `sv`
# y entre las 12 y las 16 en `co` y `ve`. La ventana UTC de `ve` no puede pasar de cuatro
# horas: con cinco, una serie en hora local con el máximo a las 16 quedaría dentro.
# `sv`: El Salvador (UTC-6), con del orden de 1,5 a 2 m de lluvia al año y una media de
# 17 a 32 °C. `co`: Bogotá (UTC-5), según las normales del IDEAM para El Dorado: media
# de unos 14 °C y alrededor de 1 m de lluvia al año. `ve`: Maracaibo (UTC-4), según las
# normales del INAMEH y la OMM para La Chinita: media de unos 28 °C y unos 0,5 m al año.
RANGOS = {
    "sv": {"peak_hour_utc": (17, 21), "annual_rain_m": (1.0, 3.5),
           "mean_t2m_k": (290.0, 305.0)},
    "co": {"peak_hour_utc": (17, 21), "annual_rain_m": (0.5, 3.0),
           "mean_t2m_k": (280.0, 293.0)},
    "ve": {"peak_hour_utc": (17, 20), "annual_rain_m": (0.2, 2.0),
           "mean_t2m_k": (295.0, 305.0)},
}
# El geopotencial y la serie tienen que ser el mismo punto de la rejilla de 0,25°.
GRID_TOL_DEG = 1e-6


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    detail: str


def expected_hours(start: str, end: str) -> pd.DatetimeIndex:
    """Horas UTC de `start` a las 00:00 a `end` a las 23:00, las dos incluidas."""
    first = pd.Timestamp(start, tz="UTC")
    last = pd.Timestamp(end, tz="UTC") + pd.Timedelta(hours=23)
    return pd.date_range(first, last, freq="h")


def summarize(series: pd.DataFrame) -> dict:
    """Resumen de la serie: filas, extremos, medias y hora del máximo del ciclo diario.

    La lluvia anual es la media, sobre los años completos del periodo, de la suma de cada
    año. Un año es completo si la serie lo cubre del 1 de enero a las 00:00 al 31 de
    diciembre a las 23:00 UTC; los huecos de dentro los cuenta el control de horas. Un año
    parcial no entra: el 1 de enero de 2026, que se descarga para completar el último día
    local de 2025, sumaría la lluvia de un solo día y hundiría la media. El ciclo diario es
    la media de `t2m` por hora UTC del día.
    """
    time = series["time"]
    t2m = series["t2m"].astype("float64")
    tp = series["tp"].astype("float64")
    daily_cycle = t2m.groupby(time.dt.hour).mean()
    by_year = time.groupby(time.dt.year)
    first, last = by_year.min(), by_year.max()
    complete = ((first.dt.day_of_year == 1) & (first.dt.hour == 0)
                & (last.dt.month == 12) & (last.dt.day == 31) & (last.dt.hour == 23))
    annual_rain = tp.groupby(time.dt.year).sum()[complete]
    return {
        "rows": int(len(series)),
        "first": time.min(),
        "last": time.max(),
        "mean_t2m_k": float(t2m.mean()),
        "mean_d2m_k": float(series["d2m"].astype("float64").mean()),
        "annual_rain_m": float(annual_rain.mean()),
        "peak_hour_utc": int(daily_cycle.idxmax()),
    }


def _inside(value: float, bounds: tuple) -> bool:
    low, high = bounds
    return bool(low <= value <= high)


def run_checks(series: pd.DataFrame, start: str, end: str,
               series_point: tuple, geo_point: tuple,
               rangos: dict = RANGOS["sv"]) -> list:
    """Controles de la serie de `start` a `end`. Devuelve una lista de `Check`.

    `series_point` es el punto de rejilla (lat, lon) que devolvió la serie, y `geo_point`,
    el del geopotencial con el que se calcula la altura de la celda. `rangos` es una de
    las entradas de `RANGOS`, con la sede de la serie; por defecto, la de El Salvador.
    """
    expected = expected_hours(start, end)
    times = pd.DatetimeIndex(series["time"])
    repeated = int(times.duplicated().sum())
    missing = int(len(expected.difference(times)))
    outside = int(len(times.difference(expected)))
    summary = summarize(series)

    hours_ok = (len(times) == len(expected) and repeated == 0
                and missing == 0 and outside == 0)
    peak = summary["peak_hour_utc"]
    peak_range = rangos["peak_hour_utc"]
    rain_range = rangos["annual_rain_m"]
    t2m_range = rangos["mean_t2m_k"]
    rain = summary["annual_rain_m"]
    t2m = summary["mean_t2m_k"]
    d2m = summary["mean_d2m_k"]
    dlat = abs(float(series_point[0]) - float(geo_point[0]))
    dlon = abs(float(series_point[1]) - float(geo_point[1]))

    return [
        Check("horas", hours_ok,
              f"{len(times)} filas de {len(expected)} esperadas; {repeated} repetidas, "
              f"{missing} huecos y {outside} fuera del periodo"),
        Check("ciclo diario", _inside(peak, peak_range),
              f"máximo medio a las {peak} UTC; se espera entre las "
              f"{peak_range[0]} y las {peak_range[1]}"),
        Check("lluvia", _inside(rain, rain_range),
              f"{rain:.3f} m al año; se espera entre {rain_range[0]} y {rain_range[1]} m"),
        Check("temperatura", _inside(t2m, t2m_range),
              f"media de {t2m:.2f} K; se espera entre {t2m_range[0]:.0f} y "
              f"{t2m_range[1]:.0f} K"),
        Check("punto de rocío", bool(d2m < t2m),
              f"media de {d2m:.2f} K, por debajo de la temperatura ({t2m:.2f} K)"
              if d2m < t2m else
              f"media de {d2m:.2f} K, por encima de la temperatura ({t2m:.2f} K): "
              "¿columnas cambiadas?"),
        Check("rejilla", bool(max(dlat, dlon) < GRID_TOL_DEG),
              f"serie en {series_point[0]:.4f}, {series_point[1]:.4f}; geopotencial en "
              f"{geo_point[0]:.4f}, {geo_point[1]:.4f}"),
    ]


def nearest_index(values: np.ndarray, target: float) -> int:
    """Índice del valor más cercano a `target`."""
    return int(np.argmin(np.abs(np.asarray(values, dtype="float64") - target)))


def wrap_longitude(lon: np.ndarray) -> np.ndarray:
    """Longitudes en [-180, 180), venga la rejilla en [0, 360) o no."""
    lon = np.asarray(lon, dtype="float64")
    return (lon + 180.0) % 360.0 - 180.0

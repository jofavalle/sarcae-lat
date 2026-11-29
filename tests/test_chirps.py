"""Pruebas de la comparación de la lluvia de ERA5 con CHIRPS v3.0, con series fabricadas y sin red.

Las series se fabrican en cada prueba: una hora de ERA5 que termina a medianoche UTC, un año
con un día de menos, una péntada repartida que no suma lo mismo. Los CSV de Earth Engine
también se fabrican, con el formato de `gee/chirps.js`: dos escuelas mezcladas y los días sin
ordenar.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import src.chirps as ch
import src.chirps_recorte as cr
from src.recortes import RUTA_ABSOLUTA, URL_WEB, comprobar

SLUG = "sv-88118"
ESCUELA = {"slug": SLUG, "lat": 13.97567, "lon": -89.34056}
PIXEL = (13.975, -89.325)
OTRA = {"slug": "co-nicolas-esguerra", "lat": 4.63279, "lon": -74.122}
PIXEL_OTRA = (4.625, -74.125)


def diaria(desde: str, hasta: str, valores) -> pd.Series:
    indice = pd.date_range(desde, hasta, freq="D")
    if callable(valores):
        valores = valores(indice)
    elif np.isscalar(valores):
        valores = np.full(len(indice), float(valores))
    return pd.Series(np.asarray(valores, dtype="float64"), index=indice, name="mm")


def patron(indice: pd.DatetimeIndex) -> np.ndarray:
    """Lluvia fabricada: 12 mm cada siete días y 1 mm los demás días pares."""
    dia = indice.day_of_year.to_numpy()
    return np.where(dia % 7 == 0, 12.0, np.where(dia % 2 == 0, 1.0, 0.0))


def horas_era5(diaria_mm: pd.Series) -> pd.DataFrame:
    """La serie horaria de ERA5 cuyo día UTC suma `diaria_mm`: tp repartida en 24 horas.

    La hora del día D que termina en T va de D 01:00 a D+1 00:00 UTC.
    """
    inicio = diaria_mm.index[0] + pd.Timedelta(hours=1)
    time = pd.date_range(inicio, periods=24 * len(diaria_mm), freq="h", tz="UTC")
    tp = np.repeat(diaria_mm.to_numpy() / 24.0 / 1000.0, 24)
    return pd.DataFrame({"time": time, "t2m": 300.0, "tp": tp})


# El día UTC

def test_la_hora_que_termina_a_medianoche_utc_cuenta_en_el_dia_que_acaba():
    time = pd.date_range("2024-03-10 00:00", "2024-03-11 23:00", freq="h", tz="UTC")
    tp = np.zeros(len(time))
    tp[time == pd.Timestamp("2024-03-11 00:00", tz="UTC")] = 0.005   # 5 mm
    tp[time == pd.Timestamp("2024-03-11 01:00", tz="UTC")] = 0.002   # 2 mm
    serie = pd.DataFrame({"time": time, "t2m": 300.0, "tp": tp})
    dias = ch.era5_diaria_utc(serie)
    # El 10 tiene sus 24 horas (01:00 del 10 a 00:00 del 11); el 11 no termina en la serie.
    assert dias.index.tolist() == [pd.Timestamp("2024-03-10")]
    assert dias.loc["2024-03-10"] == pytest.approx(5.0)
    # Con el día local de El Salvador, las dos horas caerían el 10 (18:00 y 19:00 locales).
    from src.indicadores import lluvia_diaria
    assert lluvia_diaria(serie, -6).loc["2024-03-10"] == pytest.approx(7.0)


def test_la_serie_horaria_fabricada_da_su_dia_utc():
    mm = diaria("2024-02-27", "2024-03-02", [1.0, 2.0, 3.0, 4.0, 5.0])
    assert ch.era5_diaria_utc(horas_era5(mm)).tolist() == pytest.approx(mm.tolist())


# Totales y sesgo

def test_totales_anuales_con_bisiestos_y_sesgo_de_era5_menos_chirps():
    era5 = diaria("1981-01-01", "2025-12-31", 1.0)
    chirps = diaria("1981-01-01", "2025-12-31", 3.0)
    anual_e = ch.totales_anuales(era5, ch.PERIODO, "ERA5")
    anual_c = ch.totales_anuales(chirps, ch.PERIODO, "CHIRPS")
    assert anual_e.loc[1984] == 366 and anual_e.loc[1985] == 365
    assert anual_c.loc[2024] == 3 * 366
    sesgo = ch.sesgo_anual(anual_e, anual_c)
    dias_medios = 16436 / 45
    assert sesgo["sesgo"] == pytest.approx(-2 * dias_medios)
    assert sesgo["sesgo"] < 0                       # ERA5 seco frente a CHIRPS da negativo
    assert sesgo["sesgo_relativo"] == pytest.approx(-2 / 3)
    assert sesgo["media_chirps"] == pytest.approx(3 * dias_medios)


@pytest.mark.parametrize("romper", ["hueco", "repetido", "corto"])
def test_un_anio_incompleto_no_da_total(romper):
    serie = diaria("1981-01-01", "2025-12-31", 1.0)
    if romper == "hueco":
        serie = serie.drop(pd.Timestamp("2003-07-14"))
    elif romper == "repetido":
        serie = pd.concat([serie, serie.loc["2003-07-14":"2003-07-14"]])
    else:
        serie = serie.loc[:"2025-12-30"]
    with pytest.raises(ValueError, match="sin huecos ni repetidos"):
        ch.totales_anuales(serie, ch.PERIODO, "CHIRPS")


# Correlación

def test_correlacion_con_la_misma_forma_y_con_la_contraria():
    era5 = diaria("1998-01-01", "2025-12-31", patron)
    r, dias = ch.correlacion(era5, 2 * era5 + 1, ch.PERIODO_SAT)
    assert r == pytest.approx(1.0) and dias == 10227
    r, _ = ch.correlacion(era5, -era5, ch.PERIODO_SAT)
    assert r == pytest.approx(-1.0)


def test_la_correlacion_exige_los_dias_de_las_dos_series():
    era5 = diaria("1998-01-01", "2025-12-31", patron)
    with pytest.raises(ValueError, match="CHIRPS"):
        ch.correlacion(era5, era5.drop(pd.Timestamp("2010-01-01")), ch.PERIODO_SAT)


# p99 de 1991–2020

def test_p99_con_los_dias_secos_y_dias_sobre_el():
    # 10958 días; 110 de 10 mm al final de cada uno de sus años, el resto secos. La posición
    # 0,99·10957 = 10847,43 cae entre el último día seco y el primero de 10 mm: 4,3 mm.
    serie = diaria("1991-01-01", "2020-12-31", 0.0)
    lluviosos = []
    for i, anio in enumerate(range(1991, 2021)):
        n = 4 if i < 20 else 3                          # 20·4 + 10·3 = 110
        lluviosos += list(pd.date_range(end=f"{anio}-12-31", periods=n, freq="D"))
    serie.loc[lluviosos] = 10.0
    umbral, empates = ch.umbral_p99(serie)
    assert umbral == pytest.approx(4.3)
    assert empates == 0
    dias = ch.dias_sobre(serie, umbral, (1991, 2020))
    assert dias.loc[1991] == 4 and dias.loc[2020] == 3
    assert ch.media(dias, ch.BASE_P99) == pytest.approx(110 / 30)
    # Sin los días secos el umbral sería otro: por eso cuentan.
    assert np.percentile(serie[serie > 0], 99) == pytest.approx(10.0)


def test_el_p99_exige_los_10958_dias_de_1991_2020():
    serie = diaria("1991-01-01", "2020-12-31", patron)
    with pytest.raises(ValueError, match="10958"):
        ch.umbral_p99(serie.drop(pd.Timestamp("1999-05-05")))


def test_dias_sobre_el_p99_es_estricto():
    serie = diaria("1991-01-01", "2020-12-31", 2.0)
    umbral, empates = ch.umbral_p99(serie)
    assert umbral == 2.0 and empates == 10958
    assert ch.dias_sobre(serie, umbral, (1991, 2020)).sum() == 0


# Todo junto

def test_comparar_y_el_control_entre_las_dos_variantes():
    era5 = diaria("1981-01-01", "2025-12-31", patron)
    rnl = 2.0 * era5
    sat = rnl.loc["1998-01-01":].copy()
    # SAT reparte la misma péntada de otra forma: pasa la lluvia de un día al anterior.
    assert sat.loc["2001-03-07"] == 2.0
    sat.loc["2001-03-06"] += sat.loc["2001-03-07"]
    sat.loc["2001-03-07"] = 0.0
    cifras = ch.comparar(era5, rnl, sat)
    assert cifras["sesgo"]["sesgo_relativo"] == pytest.approx(-0.5)
    assert cifras["correlacion"][ch.RNL][0] == pytest.approx(1.0)
    assert cifras["correlacion"][ch.SAT][0] < 1.0
    assert cifras["correlacion"][ch.SAT][1] == 10227
    assert cifras["p99"]["chirps"] == pytest.approx(2 * cifras["p99"]["era5"])
    assert cifras["dias_era5"].equals(cifras["dias_chirps"])
    assert cifras["control_sat_rnl"] == pytest.approx(0.0, abs=1e-9)
    # Si SAT no suma la misma péntada, el control lo enseña.
    sat.loc["2010-08-01"] += 7.5
    assert ch.comparar(era5, rnl, sat)["control_sat_rnl"] >= 7.5


def test_redondear_entra_en_listas_y_quita_nan():
    assert ch.redondear({"a": [1.234567, {"b": float("nan")}], "c": 2, "d": -0.00001}) == \
        {"a": [1.2346, {"b": None}], "c": 2, "d": 0.0}


# El recorte desde la exportación de Earth Engine

def csv_gee(ruta, series: dict, fin_linea: str = "\n", vacio=None, repetida=None) -> None:
    """Un CSV como el de Export.table.toDrive con selectors escuela, fecha y mm.

    Earth Engine no ordena: las escuelas van mezcladas y los días, revueltos.
    """
    filas = []
    for slug, serie in series.items():
        for fecha, mm in serie.items():
            dia = fecha.strftime("%Y-%m-%d")
            texto = "" if (slug, dia) == vacio else repr(float(np.float32(mm)))
            filas.append((slug, dia, texto))
            if (slug, dia) == repetida:
                filas.append((slug, dia, texto))
    filas.sort(key=lambda fila: (fila[1][::-1], fila[0]))
    lineas = ["escuela,fecha,mm"] + [",".join(fila) for fila in filas]
    ruta.write_bytes((fin_linea.join(lineas) + fin_linea).encode("utf-8"))


def exportacion(carpeta, rnl: pd.Series, sat: pd.Series, pixel=PIXEL, sin=None,
                **kwargs) -> Path:
    """Los tres CSV de gee/chirps.js para dos escuelas; la segunda con la mitad de lluvia."""
    carpeta.mkdir(parents=True, exist_ok=True)
    escuelas = {SLUG: 1.0, OTRA["slug"]: 0.5}
    if sin:
        escuelas.pop(sin)
    csv_gee(carpeta / "chirps_diaria.csv", {s: f * rnl for s, f in escuelas.items()}, **kwargs)
    csv_gee(carpeta / "chirps_diaria-sat.csv", {s: f * sat for s, f in escuelas.items()})
    pd.DataFrame({"escuela": [SLUG, OTRA["slug"]], "lat": [pixel[0], PIXEL_OTRA[0]],
                  "lon": [pixel[1], PIXEL_OTRA[1]]}).to_csv(carpeta / "chirps_pixeles.csv",
                                                           index=False)
    return carpeta


def variantes():
    rnl = diaria("1981-01-01", "2025-12-31", patron) * 1.37
    rnl.loc["2011-10-15"] = 0.00012
    return rnl, rnl.loc["1998-01-01":].copy()


def texto_recorte(serie: pd.Series) -> bytes:
    """El diaria.csv que se espera: en orden de fecha, con el texto de Earth Engine."""
    cuerpo = "".join(f"{f:%Y-%m-%d},{float(np.float32(v))!r}\n" for f, v in serie.items())
    return ("fecha,mm\n" + cuerpo).encode("utf-8")


def test_el_recorte_ordena_las_filas_sin_tocar_el_texto_y_pasa_a_lf(tmp_path):
    rnl, sat = variantes()
    origen = exportacion(tmp_path / "raw", rnl, sat, fin_linea="\r\n")
    datos = cr.leer_exportacion(origen)
    destino = tmp_path / "recortes" / SLUG / "chirps"
    pixel = cr.recortar(ESCUELA, datos, destino, "2026-11-28")
    cr.recortar(OTRA, datos, tmp_path / "recortes" / OTRA["slug"] / "chirps", "2026-11-28")

    recorte = (destino / "diaria.csv").read_bytes()
    assert b"\r" not in recorte
    assert recorte == texto_recorte(rnl)
    assert (destino / "diaria-sat.csv").read_bytes() == texto_recorte(sat)
    assert b"2011-10-15,0.00011999999696854502\n" in recorte
    otra = tmp_path / "recortes" / OTRA["slug"] / "chirps" / "diaria.csv"
    assert otra.read_bytes() == texto_recorte(0.5 * rnl)
    assert pixel["pixel_centro"] == {"lat": PIXEL[0], "lon": PIXEL[1]}
    assert pixel["archivos"]["diaria.csv"]["dias"] == 16436
    assert pixel["archivos"]["diaria-sat.csv"]["dias"] == 10227
    comprobar(destino)
    manifiesto = json.loads((destino / "manifiesto.json").read_text(encoding="utf-8"))
    assert manifiesto["licencia"]["spdx"] == "CC-BY-4.0"
    assert "Data was accessed on 2026-11-28." in manifiesto["atribucion"]
    assert {a["nombre"] for a in manifiesto["archivos"]} == {
        "diaria.csv", "diaria-sat.csv", "pixel.json"}


@pytest.mark.parametrize("caso, mensaje", [
    ("vacio", "píxel enmascarado"),
    ("hueco", "faltan 1"),
    ("repetida", "1 repetidas"),
    ("pixel", "no contiene"),
    ("sin_escuela", "no trae filas"),
])
def test_el_recorte_rechaza_lo_que_no_cuadra(tmp_path, caso, mensaje):
    rnl, sat = variantes()
    if caso == "hueco":
        rnl = rnl.drop(pd.Timestamp("1990-02-02"))
    origen = exportacion(tmp_path / "raw", rnl, sat,
                         pixel=(13.925, -89.325) if caso == "pixel" else PIXEL,
                         sin=SLUG if caso == "sin_escuela" else None,
                         vacio=(SLUG, "2000-01-01") if caso == "vacio" else None,
                         repetida=(SLUG, "2000-01-01") if caso == "repetida" else None)
    with pytest.raises(ValueError, match=mensaje):
        cr.recortar(ESCUELA, cr.leer_exportacion(origen),
                    tmp_path / "recortes" / SLUG / "chirps", "2026-11-28")


def test_el_csv_del_recorte_tiene_que_estar_en_orden(tmp_path):
    rnl, _ = variantes()
    ruta = tmp_path / "diaria.csv"
    lineas = texto_recorte(rnl).decode("utf-8").splitlines()
    lineas[1], lineas[2] = lineas[2], lineas[1]
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="en orden"):
        cr.filas_diarias(ruta, "1981-01-01")


def test_el_experimento_de_punta_a_punta(tmp_path):
    rnl, sat = variantes()
    origen = exportacion(tmp_path / "raw", rnl, sat)
    recortes = tmp_path / "recortes"
    cr.recortar(ESCUELA, cr.leer_exportacion(origen), recortes / SLUG / "chirps", "2026-11-28")
    era5_dir = recortes / SLUG / "era5"
    era5_dir.mkdir(parents=True)
    horas_era5(diaria("1981-01-01", "2025-12-31", patron)).to_parquet(
        era5_dir / "serie.parquet", index=False)
    (era5_dir / "celda.json").write_text(json.dumps(
        {"punto_rejilla": {"lat": 14.0, "lon": -89.25}}), encoding="utf-8")
    (era5_dir / "manifiesto.json").write_text("{}", encoding="utf-8")

    salida = tmp_path / "experimento"
    assert ch.main(["--salida", str(salida), "--escuela", SLUG,
                    "--recortes", str(recortes)]) == 0
    metrics = json.loads((salida / "metrics.json").read_text(encoding="utf-8"))
    bloque = metrics["escuelas"][SLUG]

    # El control de quien revisa: un año sumado aparte desde diaria.csv.
    tabla = pd.read_csv(recortes / SLUG / "chirps" / "diaria.csv", parse_dates=["fecha"])
    total_2011 = tabla.loc[tabla["fecha"].dt.year == 2011, "mm"].sum()
    fila = next(f for f in bloque["total_anual_mm"]["serie"] if f["anio"] == 2011)
    assert fila["chirps"] == pytest.approx(total_2011, abs=1e-4)

    assert bloque["sesgo_anual_mm"] < 0
    assert bloque["correlacion_diaria"]["DAILY_RNL"]["r"] > 0.99
    assert bloque["control_sat_rnl"]["max_diferencia_anual_mm"] < 1e-3
    assert metrics["fuentes"]["chirps"]["cita"].endswith("Data was accessed on 2026-11-28.")
    assert metrics["corrida_utc"] and metrics["commit"]
    texto = (salida / "metrics.json").read_text(encoding="utf-8")
    assert not RUTA_ABSOLUTA.search(URL_WEB.sub("URL", texto))
    config = (salida / "config.yaml").read_text(encoding="utf-8")
    assert "semilla: null" in config and "UTC" in config

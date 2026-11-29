"""Pruebas del contraste de los colores del sitio, sin red.

La fórmula se prueba con dos razones conocidas de WCAG 2.x, y cada control en los dos lados: si
el script no falla con un par que no llega al umbral, no está comprobando nada.
"""

import pytest

import src.contraste as contraste

CSS = """
:root { --t-cuerpo: 1rem; }
/* Un comentario con [data-direccion="noche"] no confunde al lector. */
[data-direccion="noche"] {
  --fondo: #000000;
  --tinta: #ffffff;
  --gris: #777777;
  --velo: rgb(255 255 255 / 0.5);
  --halo: radial-gradient(ellipse at 50% 50%, #202020 0%, rgb(32 32 32 / 0) 70%),
          radial-gradient(ellipse at 70% 20%, rgb(255 0 0 / 0.10) 0%, rgb(255 0 0 / 0) 70%);
}
"""


def test_negro_sobre_blanco_da_21():
    assert contraste.razon("#000000", "#ffffff") == pytest.approx(21.0)
    assert contraste.coma(contraste.razon("#000000", "#ffffff")) == "21,00"


def test_777777_sobre_blanco_da_4_48_y_no_llega_a_4_5():
    r = contraste.razon("#777777", "#ffffff")
    assert round(r, 2) == 4.48
    assert r < contraste.UMBRAL["texto"]
    assert r >= contraste.UMBRAL["componente"]


def test_la_razon_no_depende_del_orden():
    assert contraste.razon("#ffffff", "#777777") == contraste.razon("#777777", "#ffffff")


@pytest.mark.parametrize("texto, esperado", [
    ("#abc", (170, 187, 204, 1.0)),
    ("#AABBCC", (170, 187, 204, 1.0)),
    ("rgb(16 23 33 / 0.72)", (16, 23, 33, 0.72)),
    ("rgb(255 164 92 / 16%)", (255, 164, 92, 0.16)),
    ("rgb(1, 2, 3)", (1, 2, 3, 1.0)),
])
def test_lee_los_colores_de_css(texto, esperado):
    assert contraste.color(texto) == pytest.approx(esperado)


@pytest.mark.parametrize("texto", ["#12", "#gggggg", "hsl(0 0% 0%)", "transparent"])
def test_rechaza_lo_que_no_es_un_color(texto):
    with pytest.raises(ValueError):
        contraste.color(texto)


def test_lee_solo_el_bloque_noche_y_sin_comentarios():
    tokens = contraste.leer_tokens(CSS)
    assert tokens["fondo"] == "#000000"
    assert "t-cuerpo" not in tokens
    assert tokens["halo"].startswith("radial-gradient(ellipse at 50% 50%, #202020")


def test_mezcla_una_capa_translucida_y_redondea_a_8_bits():
    tokens = contraste.leer_tokens(CSS)
    # Blanco al 50 % sobre negro: 127,5 en cada canal, que en pantalla es 128.
    assert contraste.fondo(("fondo", "velo"), tokens) == (128, 128, 128, 1.0)


def test_la_capa_de_abajo_tiene_que_ser_opaca():
    tokens = contraste.leer_tokens(CSS)
    with pytest.raises(ValueError):
        contraste.fondo(("velo",), tokens)


def test_la_cota_del_halo_es_su_punto_mas_claro():
    tokens = contraste.leer_tokens(CSS)
    # La parada opaca (#202020) y, encima, la roja al 10 %: 0,1 × 255 + 0,9 × 32 = 54,3.
    assert contraste.fondo(("fondo", "halo"), tokens) == (54, 29, 29, 1.0)


def test_cumple_y_no_cumple_en_los_dos_lados_del_umbral():
    tokens = contraste.leer_tokens(CSS)
    pares = [
        ("tinta", ("fondo",), "texto", "21:1"),
        ("gris", ("tinta",), "texto", "4,48:1 no llega a 4,5"),
        ("gris", ("tinta",), "componente", "4,48:1 pasa de 3"),
    ]
    filas = contraste.evaluar(pares, tokens)
    assert [f[6] for f in filas] == [True, False, True]
    assert [f[1] for f in filas] == ["#ffffff", "#777777", "#777777"]
    assert [f[3] for f in filas] == ["#000000", "#ffffff", "#ffffff"]


def test_main_sale_con_1_si_un_par_no_cumple(tmp_path, capsys):
    css = tmp_path / "tokens.css"
    css.write_text(CSS, encoding="utf-8")
    assert contraste.main(["--tokens", str(css)], pares=[("tinta", ("fondo",), "texto", "")]) == 0
    assert "contraste en orden" in capsys.readouterr().out
    assert contraste.main(["--tokens", str(css)], pares=[("gris", ("tinta",), "texto", "")]) == 1
    salida = capsys.readouterr().out
    assert "no cumple" in salida and "4,48:1" in salida


def test_un_token_que_no_existe_es_un_error(tmp_path):
    css = tmp_path / "tokens.css"
    css.write_text(CSS, encoding="utf-8")
    with pytest.raises(SystemExit):
        contraste.main(["--tokens", str(css)], pares=[("no-existe", ("fondo",), "texto", "")])


# Los pares reales, con el tokens.css del sitio.

def test_los_pares_del_sitio_existen_y_cumplen():
    tokens = contraste.leer_tokens(contraste.TOKENS.read_text(encoding="utf-8"))
    filas = contraste.evaluar(contraste.PARES, tokens)
    assert len(filas) == len(contraste.PARES)
    assert [f for f in filas if not f[6]] == []

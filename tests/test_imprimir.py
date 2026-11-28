"""El material para imprimir sin navegador: el conteo de páginas, los KB, lo que se rechaza de
un PDF, la comprobación de material.json y el servidor de web/."""

import json
import urllib.error
import urllib.request

import pytest

from src import imprimir as im


def pdf(paginas=2, relleno=0, extra=b""):
    """Un PDF mínimo, con su nodo /Pages y `paginas` objetos /Page."""
    cuerpo = b"%PDF-1.4\n" + f"1 0 obj << /Type /Pages /Count {paginas} >> endobj\n".encode()
    cuerpo += b"".join(b"<< /Type /Page /Parent 1 0 R >>\n" for _ in range(paginas))
    return cuerpo + extra + b" " * relleno


def test_paginas_cuenta_page_y_no_pages():
    assert im.paginas(pdf(3)) == 3
    assert im.paginas(b"%PDF-1.7\n<</Type/Pages/Count 0>>") == 0


def test_kb_redondea_la_mitad_hacia_arriba():
    assert im.kb(1050) == 1.1
    assert im.kb(1049) == 1.0
    assert im.kb(500_049) == 500.0


def test_medir_rechaza_lo_que_no_cumple(tmp_path):
    ruta = tmp_path / "a.pdf"
    ruta.write_bytes(pdf(4))
    assert im.medir(ruta)[2] == []
    casos = {
        "no empieza por %PDF": b"<html>" + pdf(1),
        "5 páginas": pdf(5),
        "KB, y el máximo es 500": pdf(1, relleno=500_100),
        "file:": pdf(1, extra=b"/URI (file:///C:/x)"),
        "127.0.0.1": pdf(1, extra=b"/URI (http://127.0.0.1:5000/)"),
    }
    for texto, datos in casos.items():
        ruta.write_bytes(datos)
        problemas = im.medir(ruta)[2]
        assert any(texto in p for p in problemas), (texto, problemas)
    assert im.medir(tmp_path / "no-esta.pdf")[2] == ["falta"]


@pytest.fixture
def material(tmp_path, monkeypatch):
    """Una escuela con sus tres PDF y un material.json que los describe."""
    escuelas = tmp_path / "escuelas.json"
    escuelas.write_text(json.dumps({"escuelas": [{"slug": "sv-prueba"}]}), encoding="utf-8")
    carpeta = tmp_path / "material"
    carpeta.mkdir()
    monkeypatch.setattr(im, "ESCUELAS", escuelas)
    monkeypatch.setattr(im, "MATERIAL", carpeta)
    pdfs = []
    for registro in im.REGISTROS:
        archivo = im.archivo_pdf("sv-prueba", registro)
        (carpeta / archivo).write_bytes(pdf(3))
        n, peso, _ = im.medir(carpeta / archivo)
        pdfs.append({"escuela": "sv-prueba", "registro": registro, "archivo": archivo,
                     "paginas": n, "kb": peso})
    ruta = carpeta / "material.json"
    ruta.write_text(json.dumps(im.documento(pdfs), ensure_ascii=False), encoding="utf-8")
    return ruta


def test_comprobar_acepta_lo_coherente(material, capsys):
    assert im.comprobar() == 0
    assert "3 PDF en orden" in capsys.readouterr().out


def test_comprobar_rechaza_un_pdf_que_no_esta_o_no_cuadra(material, capsys):
    datos = json.loads(material.read_text(encoding="utf-8"))
    datos["pdfs"][0]["paginas"] = 4
    del datos["pdfs"][1]
    material.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    assert im.comprobar() == 1
    salida = capsys.readouterr().out
    assert "material.json dice 4 páginas" in salida
    assert "no está en material.json" in salida


def test_el_servidor_da_los_modulos_y_no_el_material(tmp_path, monkeypatch):
    (tmp_path / "app.js").write_text("export {};", encoding="utf-8")
    (tmp_path / "material").mkdir()
    (tmp_path / "material" / "material.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(im, "WEB", tmp_path)
    with im.Servidor() as servidor:
        assert servidor.url.startswith("http://127.0.0.1:")
        with urllib.request.urlopen(servidor.url + "app.js") as r:
            assert r.headers["Content-Type"].startswith("text/javascript")
        with pytest.raises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(servidor.url + "material/material.json")
        assert error.value.code == 404

"""Regressão: valida as fórmulas contra o comportamento real do PyMuPDF.

Desenha pontos conhecidos na página (com a rotação temporariamente zerada) e
confere, na imagem renderizada, que cada ponto aparece na posição exibida
esperada. Cobre as quatro rotações, com e sem CropBox recortada.
"""

from __future__ import annotations

import pymupdf
import pytest

from pdf.coordenadas import display_para_crua

ALVOS = [(30, 30), (120, 30), (30, 120)]


@pytest.mark.parametrize("rotacao", [0, 90, 180, 270])
@pytest.mark.parametrize("recorte", [None, (50, 100, 550, 700)])
def test_pontos_conhecidos_aparecem_no_lugar_certo(tmp_path, rotacao, recorte) -> None:
    documento = pymupdf.open()
    pagina = documento.new_page(width=600, height=800)
    if recorte:
        pagina.set_cropbox(pymupdf.Rect(*recorte))
    if rotacao:
        pagina.set_rotation(rotacao)
    exibida = pagina.rect
    crua = pagina.cropbox

    rotacao_original = pagina.rotation
    pagina.set_rotation(0)
    for dx, dy in ALVOS:
        if dx >= exibida.width or dy >= exibida.height:
            continue
        u, v = display_para_crua(dx, dy, rotacao, crua.width, crua.height)
        pagina.draw_rect(
            pymupdf.Rect(u - 6, v - 6, u + 6, v + 6), color=None, fill=(1, 0, 0)
        )
    pagina.set_rotation(rotacao_original)

    caminho = tmp_path / "mapa.pdf"
    documento.save(caminho)
    documento.close()

    conferido = pymupdf.open(caminho)
    pix = conferido[0].get_pixmap(dpi=72)
    assert (pix.width, pix.height) == (int(exibida.width), int(exibida.height))
    for dx, dy in ALVOS:
        if dx >= exibida.width or dy >= exibida.height:
            continue
        encontrou = False
        for oy in range(-2, 3):
            for ox in range(-2, 3):
                x, y = int(dx) + ox, int(dy) + oy
                if 0 <= x < pix.width and 0 <= y < pix.height:
                    r, g, b = pix.pixel(x, y)
                    if r > 200 and g < 90 and b < 90:
                        encontrou = True
        assert encontrou, (
            f"ponto exibido ({dx},{dy}) não apareceu com rotação {rotacao} "
            f"e recorte {recorte}"
        )

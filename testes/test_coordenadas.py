"""Testes da conversão de coordenadas usado na exportação."""

from __future__ import annotations

import pytest

from pdf.coordenadas import (
    crua_para_display,
    dimensao_exibida,
    dimensao_nao_rotacionada,
    display_para_crua,
    normalizar_rotacao,
    retangulo_display_para_crua,
)


@pytest.mark.parametrize("rotacao", [0, 90, 180, 270])
def test_ida_e_volta(rotacao: int) -> None:
    largura, altura = 300.0, 400.0
    for x, y in [(0, 0), (10, 20), (299, 399), (150, 200)]:
        u, v = display_para_crua(x, y, rotacao, largura, altura)
        x2, y2 = crua_para_display(u, v, rotacao, largura, altura)
        assert x2 == pytest.approx(x, abs=1e-9)
        assert y2 == pytest.approx(y, abs=1e-9)


@pytest.mark.parametrize("rotacao", [0, 90, 180, 270])
def test_cantos_permanecem_na_pagina(rotacao: int) -> None:
    """Qualquer ponto da página exibida deve cair dentro da página crua."""
    largura_exibida, altura_exibida = dimensao_exibida(rotacao, 300.0, 400.0)
    largura, altura = 300.0, 400.0
    for x, y in [
        (0, 0),
        (largura_exibida, 0),
        (0, altura_exibida),
        (largura_exibida, altura_exibida),
        (largura_exibida / 2, altura_exibida / 2),
    ]:
        u, v = display_para_crua(x, y, rotacao, largura, altura)
        assert -1e-9 <= u <= largura + 1e-9
        assert -1e-9 <= v <= altura + 1e-9


def test_dimensoes_trocam_nas_rotacoes_de_90() -> None:
    assert dimensao_nao_rotacionada(0, 300, 400) == (300, 400)
    assert dimensao_nao_rotacionada(90, 400, 300) == (300, 400)
    assert dimensao_nao_rotacionada(270, 400, 300) == (300, 400)
    assert dimensao_exibida(90, 300, 400) == (400, 300)
    assert dimensao_exibida(180, 300, 400) == (300, 400)


def test_normalizar_rotacao() -> None:
    assert normalizar_rotacao(450) == 90
    assert normalizar_rotacao(-90) == 270
    assert normalizar_rotacao(-360) == 0


def test_retangulo_converte_os_cantos() -> None:
    """Rotação de 90 graus: página exibida 300x400, crua 400x300."""
    exibida = retangulo_display_para_crua(10, 20, 110, 60, 90, 400, 300)
    cantos = [
        display_para_crua(10, 20, 90, 400, 300),
        display_para_crua(110, 20, 90, 400, 300),
        display_para_crua(10, 60, 90, 400, 300),
        display_para_crua(110, 60, 90, 400, 300),
    ]
    xs = [c[0] for c in cantos]
    ys = [c[1] for c in cantos]
    assert exibida == pytest.approx((min(xs), min(ys), max(xs), max(ys)))
    # o retângulo convertido é consistente com os pontos convertidos
    assert exibida[0] <= exibida[2] and exibida[1] <= exibida[3]


def test_rotacao_invalida_falha() -> None:
    with pytest.raises(ValueError):
        display_para_crua(1, 2, 45, 10, 10)

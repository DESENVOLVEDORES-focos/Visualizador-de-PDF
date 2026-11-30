"""Conversão de coordenadas entre a página exibida e a página "crua" do PDF.

A página exibida ("display") é a página do PDF com a rotação aplicada
(``/Rotate``), com origem no canto superior esquerdo. As anotações são
guardadas sempre nesse espaço, pois é nele que o usuário desenha.

A biblioteca PyMuPDF desenha em coordenadas da página **sem rotação** e
relativas à ``CropBox``. As funções deste módulo fazem a conversão nos dois
sentidos, com testes automatizados cobrindo as quatro rotações.
"""

from __future__ import annotations

ROTACOES_VALIDAS = (0, 90, 180, 270)


def normalizar_rotacao(rotacao: int) -> int:
    return int(rotacao) % 360


def dimensao_nao_rotacionada(rotacao: int, largura: float, altura: float) -> tuple[float, float]:
    """Dimensões em coordenadas cruas a partir da dimensão exibida."""
    rotacao = normalizar_rotacao(rotacao)
    if rotacao in (90, 270):
        return altura, largura
    return largura, altura


def dimensao_exibida(rotacao: int, largura_crua: float, altura_crua: float) -> tuple[float, float]:
    """Dimensões exibidas (com rotação aplicada) a partir das dimensões cruas."""
    rotacao = normalizar_rotacao(rotacao)
    if rotacao in (90, 270):
        return altura_crua, largura_crua
    return largura_crua, altura_crua


def display_para_crua(
    x: float, y: float, rotacao: int, largura_crua: float, altura_crua: float
) -> tuple[float, float]:
    """Converte um ponto da página exibida para a página sem rotação."""
    rotacao = normalizar_rotacao(rotacao)
    if rotacao == 0:
        return x, y
    if rotacao == 90:
        return y, altura_crua - x
    if rotacao == 180:
        return largura_crua - x, altura_crua - y
    if rotacao == 270:
        return largura_crua - y, x
    raise ValueError(f"rotação não suportada: {rotacao}")


def crua_para_display(
    x: float, y: float, rotacao: int, largura_crua: float, altura_crua: float
) -> tuple[float, float]:
    """Converte um ponto da página sem rotação para a página exibida."""
    rotacao = normalizar_rotacao(rotacao)
    if rotacao == 0:
        return x, y
    if rotacao == 90:
        return altura_crua - y, x
    if rotacao == 180:
        return largura_crua - x, altura_crua - y
    if rotacao == 270:
        return y, largura_crua - x
    raise ValueError(f"rotação não suportada: {rotacao}")


def retangulo_display_para_crua(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    rotacao: int,
    largura_crua: float,
    altura_crua: float,
) -> tuple[float, float, float, float]:
    """Converte um retângulo (caixa) entre os dois espaços, normalizando os cantos."""
    cantos = [
        display_para_crua(x0, y0, rotacao, largura_crua, altura_crua),
        display_para_crua(x1, y0, rotacao, largura_crua, altura_crua),
        display_para_crua(x0, y1, rotacao, largura_crua, altura_crua),
        display_para_crua(x1, y1, rotacao, largura_crua, altura_crua),
    ]
    xs = [c[0] for c in cantos]
    ys = [c[1] for c in cantos]
    return min(xs), min(ys), max(xs), max(ys)

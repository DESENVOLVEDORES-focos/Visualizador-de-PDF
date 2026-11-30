"""Desenho das anotações com QPainter (usado pela tela do PDF e pela exportação)."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QTransform

from anotacoes.modelos import TipoAnotacao, Traco




#: Distância máxima (em pontos da página) entre dois pontos consecutivos ao
#: desenhar. Vãos maiores são preenchidos em linha reta antes de suavizar.
PASSO_DESENHO = 2.0


def _densificar(pontos, passo: float = PASSO_DESENHO):
    """Preenche vãos grandes entre pontos consecutivos, em linha reta.

    Por que isso resolve a irregularidade: a suavização só consegue cortar
    cantos uma fração do segmento vizinho. Com segmentos longos (movimento
    rápido), qualquer suavização "inventa" caminho. Com segmentos curtos, o
    corte fica abaixo de meio ponto e o traço vira fluido sem se afastar do
    que foi desenhado. Os pontos originais nunca se movem — só entram novos
    entre eles.
    """
    if len(pontos) < 2 or passo <= 0.0:
        return list(pontos)
    saida = [pontos[0]]
    for i in range(1, len(pontos)):
        ax, ay = pontos[i - 1]
        bx, by = pontos[i]
        vao = ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5
        if vao > passo:
            partes = int(vao / passo) + 1
            for k in range(1, partes):
                t = k / partes
                saida.append((ax + (bx - ax) * t, ay + (by - ay) * t))
        saida.append((bx, by))
    return saida


def caminho_caneta(traco: Traco) -> QPainterPath:
    """Traça o caminho da caneta a partir dos pontos do traço.

    A ordem importa: primeiro :func:`_densificar` quebra os segmentos longos
    em passos curtos, e só então a suavização de Chaikin corta os cantos. Como
    o erro do Chaikin é uma fração do segmento (1/4 por nível), com os
    segmentos já curtos a curva fica a menos de um décimo de ponto do
    movimento real — suave de verdade e sem "inventar" forma nenhuma.

    As extremidades do traço não se movem: o desenho começa e termina no ponto
    exato em que o mouse começou e terminou.
    """
    pontos = traco.pares()
    caminho = QPainterPath()
    if not pontos:
        return caminho
    primeiro = QRectF(pontos[0][0], pontos[0][1], 0.001, 0.001)
    caminho.moveTo(primeiro.topLeft())
    if len(pontos) == 1:
        caminho.lineTo(primeiro.topLeft())
        return caminho

    amostras = _densificar(pontos)
    for _ in range(2):
        suave = [amostras[0]]
        for i in range(len(amostras) - 1):
            ax, ay = amostras[i]
            bx, by = amostras[i + 1]
            suave.append((0.75 * ax + 0.25 * bx, 0.75 * ay + 0.25 * by))
            suave.append((0.25 * ax + 0.75 * bx, 0.25 * ay + 0.75 * by))
        suave.append(amostras[-1])
        amostras = suave

    for x, y in amostras[1:]:
        caminho.lineTo(x, y)
    return caminho


def desenhar_traco(pintor: QPainter, traco: Traco, transformacao: QTransform) -> None:
    """Desenha um traço no espaço da página, aplicando ``transformacao``."""
    if traco.vazio:
        return
    if traco.tipo is TipoAnotacao.MARCA_TEXTO:
        if len(traco.pontos) >= 4:
            x0, y0 = traco.pontos[0], traco.pontos[1]
            x1, y1 = traco.pontos[2], traco.pontos[3]
            pintor.save()
            pintor.setWorldTransform(transformacao, True)
            preenchimento = QColor(traco.cor)
            preenchimento.setAlphaF(traco.opacidade)
            pintor.setPen(Qt.PenStyle.NoPen)
            pintor.setBrush(preenchimento)
            pintor.drawRect(QRectF(min(x0, x1) - 1.5, min(y0, y1), abs(x1 - x0) + 3.0, abs(y1 - y0)))
            pintor.restore()
        return
    if traco.tipo is TipoAnotacao.BORRACHA:
        # A borracha não é desenhada: ela remove anotações.
        return

    cor = QColor(traco.cor)
    if traco.opacidade < 1.0:
        cor.setAlphaF(traco.opacidade)
    caneta = QPen(cor)
    caneta.setWidthF(max(0.1, traco.largura))
    caneta.setCapStyle(Qt.PenCapStyle.RoundCap)
    caneta.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    pintor.save()
    pintor.setWorldTransform(transformacao, True)
    pintor.setPen(caneta)
    pintor.setBrush(Qt.BrushStyle.NoBrush)
    desenhar = caminho_caneta(traco)
    if len(traco.pontos) == 2:
        # Clique simples: um ponto redondo.
        pintor.setBrush(cor)
        pintor.drawEllipse(
            QRectF(
                traco.pontos[0] - traco.largura / 2.0,
                traco.pontos[1] - traco.largura / 2.0,
                traco.largura,
                traco.largura,
            )
        )
    else:
        pintor.drawPath(desenhar)
    pintor.restore()


def desenhar_tracos(pintor: QPainter, tracos, transformacao: QTransform) -> None:
    for traco in tracos:
        desenhar_traco(pintor, traco, transformacao)

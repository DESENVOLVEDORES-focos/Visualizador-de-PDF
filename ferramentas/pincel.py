"""Desenho das anotações com QPainter (usado pela tela do PDF e pela exportação)."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QTransform

from anotacoes.modelos import TipoAnotacao, Traco




def caminho_caneta(traco: Traco) -> QPainterPath:
    pontos = traco.pares()
    caminho = QPainterPath()
    if not pontos:
        return caminho
    primeiro = QRectF(pontos[0][0], pontos[0][1], 0.001, 0.001)
    caminho.moveTo(primeiro.topLeft())
    if len(pontos) == 1:
        caminho.lineTo(primeiro.topLeft())
        return caminho
    for i in range(1, len(pontos)):
        ax, ay = pontos[i - 1]
        bx, by = pontos[i]
        caminho.quadTo(ax, ay, (ax + bx) / 2.0, (ay + by) / 2.0)
    caminho.lineTo(pontos[-1][0], pontos[-1][1])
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

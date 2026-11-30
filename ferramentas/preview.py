"""Pré-visualização ao vivo do traço que está sendo desenhado."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF

from anotacoes.modelos import TipoAnotacao, Traco
from ferramentas.pincel import caminho_caneta


def desenhar_preview(
    pintor: QPainter,
    traco: Traco | None,
    rotulo: str | None = None,
) -> None:
    """Desenha o traço em construção (já em coordenadas da página)."""
    if traco is None or traco.vazio:
        return
    if traco.tipo is TipoAnotacao.MARCA_TEXTO:
        if len(traco.pontos) < 4:
            return
        x0, y0 = traco.pontos[0], traco.pontos[1]
        x1, y1 = traco.pontos[2], traco.pontos[3]
        preenchimento = QColor(traco.cor)
        preenchimento.setAlphaF(traco.opacidade)
        pintor.setPen(Qt.PenStyle.NoPen)
        pintor.setBrush(preenchimento)
        pintor.drawRect(
            QRectF(min(x0, x1) - 1.5, min(y0, y1), abs(x1 - x0) + 3.0, abs(y1 - y0))
        )
        return
    if traco.tipo is TipoAnotacao.BORRACHA:
        return
    cor = QColor(traco.cor)
    cor.setAlphaF(0.85)
    caneta = QPen(cor)
    caneta.setWidthF(traco.largura)
    caneta.setCapStyle(Qt.PenCapStyle.RoundCap)
    caneta.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    pintor.setPen(caneta)
    pintor.setBrush(Qt.BrushStyle.NoBrush)
    pontos = QPolygonF([QPointF(x, y) for (x, y) in traco.pares()])
    if len(pontos) == 1:
        pintor.setBrush(cor)
        pintor.drawEllipse(
            QRectF(
                pontos[0].x() - traco.largura / 2.0,
                pontos[0].y() - traco.largura / 2.0,
                traco.largura,
                traco.largura,
            )
        )
    else:
        # Usa o mesmo caminho do traço definitivo: o que aparece enquanto o
        # mouse desenha é exatamente o que fica na página ao soltar.
        pintor.drawPath(caminho_caneta(traco))


def pincel_borracha(pintor: QPainter, traco: Traco) -> None:
    """Contorno da área da borracha enquanto o usuário arrasta."""
    pontos = traco.pares()
    if len(pontos) < 2:
        return
    caneta = QPen(QColor(70, 110, 200, 170))
    caneta.setWidthF(traco.largura)
    caneta.setCapStyle(Qt.PenCapStyle.RoundCap)
    caneta.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    pintor.setPen(caneta)
    pintor.setBrush(Qt.BrushStyle.NoBrush)
    pintor.drawPolyline(QPolygonF([QPointF(x, y) for (x, y) in pontos]))

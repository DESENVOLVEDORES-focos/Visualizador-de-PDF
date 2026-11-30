"""Cursores desenhados em tempo de execução (pincel com tamanho real)."""

from __future__ import annotations

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QCursor, QPainter, QPen, QPixmap

from janela import temas


def cursor_ferramenta(identificador: str, espessura_px: float, dpr: float = 1.0) -> QCursor:
    """Cursor circular que mostra o diâmetro real do pincel/borracha.

    O raio é limitado para não cobrir o conteúdo; o ponto de mira fica no
    centro exato onde a anotação será criada.
    """
    dpr = max(1.0, float(dpr))
    diametro = min(96.0, max(9.0, float(espessura_px)))
    lado = int(max(30, diametro + 14) * dpr)
    pixmap = QPixmap(lado, lado)
    pixmap.fill(Qt.GlobalColor.transparent)
    pintor = QPainter(pixmap)
    pintor.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    centro = lado / 2.0
    raio = min(diametro * dpr / 2.0, centro - 4 * dpr)
    tema = temas.tema()

    if identificador == "borracha":
        pintor.setBrush(QColor(235, 240, 250, 46))
        pintor.setPen(QPen(QColor(15, 20, 30, 150), 1.2 * dpr))
        pintor.drawEllipse(QPointF(centro, centro), raio, raio)
        pintor.setPen(QPen(QColor(255, 255, 255, 235), 1.6 * dpr))
        pintor.setBrush(Qt.BrushStyle.NoBrush)
        pintor.drawEllipse(QPointF(centro, centro), raio, raio)
        cor_mira = QColor(255, 255, 255, 220)
    else:
        # Halo claro + contorno de acento deixam o pincel visível em qualquer fundo.
        pintor.setBrush(Qt.BrushStyle.NoBrush)
        pintor.setPen(QPen(QColor(255, 255, 255, 210), 3.2 * dpr))
        pintor.drawEllipse(QPointF(centro, centro), raio, raio)
        cor_contorno = QColor(tema.acento)
        if identificador == "marca_texto":
            cor_contorno = QColor("#c9a227")
        pintor.setPen(QPen(cor_contorno, 1.5 * dpr))
        pintor.drawEllipse(QPointF(centro, centro), raio, raio)
        cor_mira = QColor(tema.acento)

    # mira central discreta
    pintor.setPen(QPen(cor_mira, 1.0 * dpr))
    pintor.drawLine(QPointF(centro - 3 * dpr, centro), QPointF(centro + 3 * dpr, centro))
    pintor.drawLine(QPointF(centro, centro - 3 * dpr), QPointF(centro, centro + 3 * dpr))
    pintor.end()
    pixmap.setDevicePixelRatio(dpr)
    return QCursor(pixmap, int(centro), int(centro))

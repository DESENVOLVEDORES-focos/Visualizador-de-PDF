"""Ícones vetoriais (SVG) desenhados em tempo de execução.

Não há arquivos de imagem no projeto: cada ícone é um pequeno SVG escrito
aqui e renderizado com QSvgRenderer na cor e no tamanho pedidos, o que
mantém o aplicativo nítido em telas de alta densidade e consistente entre
tema claro e escuro.
"""

from __future__ import annotations

from typing import Dict, Tuple

from PySide6.QtCore import QByteArray, QRectF, QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

_LARGURA_TRAÇO = 1.8

# Cada ícone é descrito por elementos desenhados em uma grade 24x24.
_CAMINHOS: Dict[str, str] = {
    "abrir": (
        '<path d="M6 14l1.5-2.9A2 2 0 0 1 9.24 10H20a2 2 0 0 1 1.94 2.5l-1.54 6a2 2 0 0 1-1.95 1.5H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h3.9a2 2 0 0 1 1.69.9l.81 1.2a2 2 0 0 0 1.67.9H18a2 2 0 0 1 2 2v2"/>'
    ),
    "exportar": (
        '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>'
        '<path d="M7 10l5 5 5-5"/><path d="M12 15V3"/>'
    ),
    "desfazer": (
        '<path d="M9 14L4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/>'
    ),
    "refazer": (
        '<path d="m15 14 5-5-5-5"/><path d="M20 9H9.5a5.5 5.5 0 0 0 0 11H13"/>'
    ),
    "caneta": (
        '<path d="M12 19l7-7 3 3-7 7-3-3z"/>'
        '<path d="M18 13l-1.5-7.5L2 2l3.5 14.5L13 18l5-5z"/>'
        '<path d="M2 2l7.6 7.6"/><circle cx="11" cy="11" r="2"/>'
    ),
    "borracha": (
        '<path d="m7 21-4.3-4.3a2.3 2.3 0 0 1 0-3.3l9.6-9.6a2.3 2.3 0 0 1 3.3 0l5.6 5.6a2.3 2.3 0 0 1 0 3.3L13 21"/>'
        '<path d="M22 21H7"/><path d="m5 11 9 9"/>'
    ),
    "marca_texto": (
        '<path d="m9 11-6 6v3h9l3-3"/>'
        '<path d="m22 12-4.6 4.6a2 2 0 0 1-2.8 0l-5.2-5.2a2 2 0 0 1 0-2.8L14 4"/>'
    ),
    "mao": (
        '<path d="M18 11V6a2 2 0 0 0-4 0v5"/>'
        '<path d="M14 10V4a2 2 0 0 0-4 0v2"/>'
        '<path d="M10 10.5V6a2 2 0 0 0-4 0v8"/>'
        '<path d="M18 8a2 2 0 1 1 4 0v6a8 8 0 0 1-8 8h-2c-2.8 0-4.5-.86-5.99-2.34l-3.6-3.6a2 2 0 0 1 2.83-2.82L7 15"/>'
    ),
    "zoom_mais": (
        '<circle cx="11" cy="11" r="7"/><path d="m20 20-4.2-4.2"/>'
        '<path d="M11 8v6"/><path d="M8 11h6"/>'
    ),
    "zoom_menos": (
        '<circle cx="11" cy="11" r="7"/><path d="m20 20-4.2-4.2"/><path d="M8 11h6"/>'
    ),
    "ajustar": (
        '<path d="M8 3H5a2 2 0 0 0-2 2v3"/><path d="M21 8V5a2 2 0 0 0-2-2h-3"/>'
        '<path d="M3 16v3a2 2 0 0 0 2 2h3"/><path d="M16 21h3a2 2 0 0 0 2-2v-3"/>'
    ),
    "esquerda": '<path d="m15 18-6-6 6-6"/>',
    "direita": '<path d="m9 18 6-6-6-6"/>',
    "primeira": '<path d="m11 17-5-5 5-5"/><path d="m18 17-5-5 5-5"/>',
    "ultima": '<path d="m13 17 5-5-5-5"/><path d="m6 17 5-5-5-5"/>',
    "tema": (
        '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/>'
    ),
    "teclado": (
        '<rect x="2" y="5" width="20" height="14" rx="3"/>'
        '<path d="M6 9h.01M10 9h.01M14 9h.01M18 9h.01M6 12.5h.01M10 12.5h.01M14 12.5h.01M18 12.5h.01M8 16h8"/>'
    ),
    "documento": (
        '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/>'
        '<path d="M14 2v4a2 2 0 0 0 2 2h4"/>'
        '<path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/>'
    ),
    "pasta": (
        '<path d="M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/>'
    ),
    "lixeira": (
        '<path d="M3 6h18"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/>'
        '<path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>'
        '<path d="M10 11v6"/><path d="M14 11v6"/>'
    ),
    "info": (
        '<circle cx="12" cy="12" r="9"/><path d="M12 16v-4"/><path d="M12 8h.01"/>'
    ),
    "paleta": (
        '<path d="M12 22a10 10 0 1 1 10-10c0 1.7-1.3 3-3 3h-1.8a3.2 3.2 0 0 0-2.4 5.3c.8.9.1 1.7-2.8 1.7Z"/>'
        '<path d="M7.5 10.5h.01"/><path d="M12 7.5h.01"/><path d="M16.5 10.5h.01"/>'
    ),
    "salvar": (
        '<path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2Z"/>'
        '<path d="M17 21v-8H7v8"/><path d="M7 3v5h8"/>'
    ),
    "check": '<path d="M20 6 9 17l-5-5"/>',
    "mais": '<circle cx="5" cy="12" r="1.4" fill="currentColor"/><circle cx="12" cy="12" r="1.4" fill="currentColor"/><circle cx="19" cy="12" r="1.4" fill="currentColor"/>',
    "aviso": (
        '<path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z"/>'
        '<path d="M12 9v4"/><path d="M12 17h.01"/>'
    ),
}


class Icones:
    """Fábrica e cache de ícones."""

    _cache: Dict[Tuple[str, int, str, int], QIcon] = {}
    _cache_pixmap: Dict[Tuple[str, int, str, int], QPixmap] = {}

    @staticmethod
    def _svg(nome: str, cor: str, espessura: float = _LARGURA_TRAÇO) -> bytes:
        conteudo = _CAMINHOS.get(nome, _CAMINHOS["info"])
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
            f'fill="none" stroke="{cor}" stroke-width="{espessura}" '
            f'stroke-linecap="round" stroke-linejoin="round">{conteudo}</svg>'
        ).encode("utf-8")

    @classmethod
    def pixmap(
        cls,
        nome: str,
        tamanho: int = 20,
        cor: str = "#ffffff",
        dpr: float = 1.0,
    ) -> QPixmap:
        chave = (nome, tamanho, cor, int(dpr * 100))
        em_cache = cls._cache_pixmap.get(chave)
        if em_cache is not None:
            return em_cache
        renderizador = QSvgRenderer(QByteArray(cls._svg(nome, cor)))
        lado = int(round(tamanho * dpr))
        pixmap = QPixmap(lado, lado)
        pixmap.fill(Qt.GlobalColor.transparent)
        pintor = QPainter(pixmap)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        renderizador.render(pintor, QRectF(0, 0, lado, lado))
        pintor.end()
        pixmap.setDevicePixelRatio(dpr)
        cls._cache_pixmap[chave] = pixmap
        return pixmap

    @classmethod
    def icone(cls, nome: str, tamanho: int = 20, cor: str = "#ffffff") -> QIcon:
        chave = (nome, tamanho, cor, 0)
        em_cache = cls._cache.get(chave)
        if em_cache is not None:
            return em_cache
        icone = QIcon()
        for fator in (1.0, 1.5, 2.0, 3.0):
            icone.addPixmap(cls.pixmap(nome, tamanho, cor, fator))
        cls._cache[chave] = icone
        return icone

    @classmethod
    @classmethod
    def apagar_cache(cls) -> None:
        cls._cache.clear()
        cls._cache_pixmap.clear()


def tamanho_icone(tamanho: int = 20) -> QSize:
    return QSize(tamanho, tamanho)

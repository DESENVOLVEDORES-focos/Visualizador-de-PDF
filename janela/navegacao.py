"""Barra inferior: navegação entre páginas e status/zoom."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIntValidator
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSizePolicy,
    QToolButton,
    QWidget,
)

from janela import temas
from recursos.icones import Icones


class CampoPagina(QLineEdit):
    """Campo numérico para ir direto a uma página."""

    pagina_digitada = Signal(int)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedSize(48, 28)
        self.setMaxLength(5)
        self.setValidator(QIntValidator(1, 99999, self))
        self.setToolTip("Digite o número da página e pressione Enter")
        self.returnPressed.connect(self._enviar)
        self.editingFinished.connect(self._enviar)

    def _enviar(self) -> None:
        texto = self.text().strip()
        if not texto:
            return
        try:
            numero = int(texto)
        except ValueError:
            return
        self.pagina_digitada.emit(numero)

    def focusInEvent(self, evento) -> None:  # noqa: N802
        super().focusInEvent(evento)
        self.selectAll()

    def keyPressEvent(self, evento) -> None:  # noqa: N802
        if evento.key() in (Qt.Key.Key_Up, Qt.Key.Key_PageUp):
            self.pagina_digitada.emit(self._numero() - 1)
            evento.accept()
            return
        if evento.key() in (Qt.Key.Key_Down, Qt.Key.Key_PageDown):
            self.pagina_digitada.emit(self._numero() + 1)
            evento.accept()
            return
        super().keyPressEvent(evento)

    def _numero(self) -> int:
        try:
            return int(self.text() or "1")
        except ValueError:
            return 1


class MarcadorPagina(QLabel):
    """Rótulo 'Página 3 de 12'."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("rotuloGrupo")
        self.setText("Página — de —")


class RotuloStatus(QLabel):
    """Rótulo que encurta o texto com reticências quando falta espaço."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._texto_completo = ""
        self._atualizando = False

    def definir_texto(self, texto: str) -> None:
        self._texto_completo = texto
        self.setToolTip(texto)
        self._recompor()

    def resizeEvent(self, evento) -> None:  # noqa: N802
        super().resizeEvent(evento)
        self._recompor()

    def _recompor(self) -> None:
        if self._atualizando:
            return
        self._atualizando = True
        try:
            metricas = self.fontMetrics()
            largura = max(40, self.width() - 4)
            texto = metricas.elidedText(
                self._texto_completo, Qt.TextElideMode.ElideRight, largura
            )
            super().setText(texto)
        finally:
            self._atualizando = False

    def setText(self, texto: str) -> None:  # noqa: N802
        self.definir_texto(texto)


class BarraNavegacao(QFrame):
    """Barra inferior com navegação, zoom e mensagens de estado."""

    pagina_anterior = Signal()
    proxima_pagina = Signal()
    primeira_pagina = Signal()
    ultima_pagina = Signal()
    ir_para_pagina = Signal(int)
    zoom_menos = Signal()
    zoom_mais = Signal()
    ajustar_largura = Signal()
    zoom_escolhido = Signal(int)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("barraNavegacao")
        self.setFixedHeight(46)
        self._total = 0
        self._atual = 0
        self._bloqueado = False

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 6, 12, 6)
        layout.setSpacing(6)

        # -- status -------------------------------------------------------
        self.rotulo_status = RotuloStatus(self)
        self.rotulo_status.setObjectName("detalheDocumento")
        self.rotulo_status.definir_texto("Pronto para abrir um PDF")
        self.rotulo_status.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        self.rotulo_status.setMinimumWidth(100)
        layout.addWidget(self.rotulo_status, 1)

        # -- navegação ----------------------------------------------------
        self.botao_primeira = self._botao("primeira", "Primeira página (Home)")
        self.botao_anterior = self._botao("esquerda", "Página anterior (Page Up)")
        self.botao_proxima = self._botao("direita", "Próxima página (Page Down)")
        self.botao_ultima = self._botao("ultima", "Última página (End)")
        self.botao_primeira.clicked.connect(self.primeira_pagina.emit)
        self.botao_anterior.clicked.connect(self.pagina_anterior.emit)
        self.botao_proxima.clicked.connect(self.proxima_pagina.emit)
        self.botao_ultima.clicked.connect(self.ultima_pagina.emit)

        self._campo = CampoPagina(self)
        self._campo.pagina_digitada.connect(self._ir_para)
        self._rotulo_de = QLabel("de", self)
        self._rotulo_de.setObjectName("detalheDocumento")
        self._rotulo_de.setContentsMargins(2, 0, 2, 0)
        self.rotulo_total = QLabel("—", self)
        self.rotulo_total.setObjectName("detalheDocumento")
        self.rotulo_total.setMinimumWidth(22)

        navegacao = QWidget(self)
        nav_layout = QHBoxLayout(navegacao)
        nav_layout.setContentsMargins(0, 0, 0, 0)
        nav_layout.setSpacing(2)
        for botao in (
            self.botao_primeira,
            self.botao_anterior,
            self._campo,
            self._rotulo_de,
            self.rotulo_total,
            self.botao_proxima,
            self.botao_ultima,
        ):
            nav_layout.addWidget(botao)
        layout.addWidget(navegacao)
        layout.addWidget(self._separador())

        # -- zoom ---------------------------------------------------------
        self.botao_zoom_menos = self._botao("zoom_menos", "Diminuir zoom (Ctrl + -)")
        self.botao_zoom_mais = self._botao("zoom_mais", "Aumentar zoom (Ctrl + +)")
        self.botao_ajustar = self._botao("ajustar", "Ajustar à largura (Ctrl + 0)")
        self.botao_zoom_menos.clicked.connect(self.zoom_menos.emit)
        self.botao_zoom_mais.clicked.connect(self.zoom_mais.emit)
        self.botao_ajustar.clicked.connect(self.ajustar_largura.emit)
        self.rotulo_zoom = QLabel("100%", self)
        self.rotulo_zoom.setObjectName("rotuloGrupo")
        self.rotulo_zoom.setFixedWidth(44)
        self.rotulo_zoom.setAlignment(Qt.AlignmentFlag.AlignCenter)
        zoom_widget = QWidget(self)
        zoom_layout = QHBoxLayout(zoom_widget)
        zoom_layout.setContentsMargins(0, 0, 0, 0)
        zoom_layout.setSpacing(2)
        for item in (
            self.botao_zoom_menos,
            self.rotulo_zoom,
            self.botao_zoom_mais,
            self.botao_ajustar,
        ):
            zoom_layout.addWidget(item)
        layout.addWidget(zoom_widget)

        self.atualizar_tema()
        self.definir_habilitado(False)

    # ------------------------------------------------------------------

    def _ir_para(self, numero: int) -> None:
        if self._bloqueado:
            return
        if self._total <= 0:
            return
        numero = max(1, min(self._total, int(numero)))
        if numero != self._atual:
            self.ir_para_pagina.emit(numero)

    def _botao(self, icone: str, dica: str) -> QToolButton:
        botao = QToolButton(self)
        botao.setFixedSize(30, 30)
        botao.setIconSize(QSize(18, 18))
        botao.setCursor(Qt.CursorShape.PointingHandCursor)
        botao.setToolTip(dica)
        botao.setAutoRepeat(False)
        botao._icone_nome = icone  # type: ignore[attr-defined]
        return botao

    def _separador(self) -> QFrame:
        linha = QFrame(self)
        linha.setObjectName("separador")
        linha.setFrameShape(QFrame.Shape.VLine)
        return linha

    # ------------------------------------------------------------------

    def definir_total(self, total: int) -> None:
        self._total = max(0, int(total))
        self.rotulo_total.setText(str(self._total) if self._total else "—")
        if self._total:
            self._campo.setPlaceholderText("1")
        else:
            self._campo.clear()
        self.definir_habilitado(self._total > 0)

    def definir_pagina(self, atual: int) -> None:
        self._atual = int(atual) + 1
        self._bloqueado = True
        try:
            if not self._campo.hasFocus():
                self._campo.setText(str(self._atual) if self._total else "")
        finally:
            self._bloqueado = False
        self.botao_primeira.setEnabled(self._total > 0 and self._atual > 1)
        self.botao_anterior.setEnabled(self._total > 0 and self._atual > 1)
        self.botao_proxima.setEnabled(self._total > 0 and self._atual < self._total)
        self.botao_ultima.setEnabled(self._total > 0 and self._atual < self._total)

    def definir_zoom(self, percentual: int) -> None:
        self.rotulo_zoom.setText(f"{percentual}%")

    def definir_status(self, texto: str) -> None:
        self.rotulo_status.definir_texto(texto)

    def definir_habilitado(self, habilitado: bool) -> None:
        for botao in (
            self.botao_primeira,
            self.botao_anterior,
            self.botao_proxima,
            self.botao_ultima,
            self.botao_zoom_menos,
            self.botao_zoom_mais,
            self.botao_ajustar,
        ):
            botao.setEnabled(habilitado)
        if not habilitado:
            self.rotulo_zoom.setText("100%")

    def atualizar_tema(self) -> None:
        cores = temas.tema()
        botoes = (
            (self.botao_primeira, "primeira"),
            (self.botao_anterior, "esquerda"),
            (self.botao_proxima, "direita"),
            (self.botao_ultima, "ultima"),
            (self.botao_zoom_menos, "zoom_menos"),
            (self.botao_zoom_mais, "zoom_mais"),
            (self.botao_ajustar, "ajustar"),
        )
        for botao, nome in botoes:
            botao.setIcon(Icones.icone(nome, 18, cores.texto))

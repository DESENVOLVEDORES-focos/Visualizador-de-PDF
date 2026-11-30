"""Barra de ferramentas: caneta, borracha, marca-texto, cores e espessuras."""

from __future__ import annotations

from typing import Dict, List, Optional

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QToolButton,
    QWidget,
)

from ferramentas.estado import (
    CORES_CANETA,
    CORES_MARCA_TEXTO,
    ESPESSURAS_BORRACHA,
    ESPESSURAS_CANETA,
    ESPESSURAS_MARCA_TEXTO,
    FERRAMENTAS,
    EstadoFerramentas,
)
from janela import temas
from recursos.icones import Icones


class AmostraCor(QToolButton):
    """Botão redondo com uma cor da paleta."""

    escolhida = Signal(str)

    def __init__(self, cor: str, nome: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.cor = cor
        self.nome = nome
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setFixedSize(26, 26)
        self.setToolTip(nome)
        self.clicked.connect(lambda: self.escolhida.emit(self.cor))

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(26, 26)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(26, 26)

    def paintEvent(self, evento) -> None:  # noqa: N802
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        cores = temas.tema()
        centro = self.rect().center()
        raio = 8.5
        if self.isChecked():
            pintor.setPen(QPen(QColor(cores.acento), 2.2))
            pintor.setBrush(Qt.BrushStyle.NoBrush)
            pintor.drawEllipse(QPointF(centro), raio + 3.2, raio + 3.2)
            pintor.setPen(QPen(QColor(cores.barra), 1.4))
            pintor.drawEllipse(QPointF(centro), raio + 1.4, raio + 1.4)
        elif self.underMouse():
            pintor.setPen(Qt.PenStyle.NoPen)
            pintor.setBrush(QColor(cores.painel_claro))
            pintor.drawEllipse(QPointF(centro), raio + 3.2, raio + 3.2)
        cor_q = QColor(self.cor)
        pintor.setBrush(cor_q)
        contorno = QColor(0, 0, 0, 70) if cor_q.lightness() > 170 else QColor(255, 255, 255, 45)
        pintor.setPen(QPen(contorno, 1.0))
        pintor.drawEllipse(QPointF(centro), raio, raio)
        pintor.end()

    def enterEvent(self, evento) -> None:  # noqa: N802
        super().enterEvent(evento)
        self.update()

    def leaveEvent(self, evento) -> None:  # noqa: N802
        super().leaveEvent(evento)
        self.update()


class AmostraEspessura(QToolButton):
    """Botão que mostra um traço da espessura correspondente."""

    escolhida = Signal(float)

    def __init__(self, nome: str, valor: float, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.nome = nome
        self.valor = valor
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setFixedSize(32, 26)
        self.setToolTip(f"{nome}")
        self.clicked.connect(lambda: self.escolhida.emit(self.valor))

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(32, 26)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(32, 26)

    def definir_cor(self, cor: str) -> None:
        self._cor = cor
        self.update()

    def paintEvent(self, evento) -> None:  # noqa: N802
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        cores = temas.tema()
        if self.isChecked():
            pintor.setPen(Qt.PenStyle.NoPen)
            pintor.setBrush(temas.com_alpha(cores.acento, 0.18))
            pintor.drawRoundedRect(QRectF(self.rect()).adjusted(0, 0, -1, -1), 7, 7)
            pintor.setPen(QPen(QColor(cores.acento), 1.0))
            pintor.setBrush(Qt.BrushStyle.NoBrush)
            pintor.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -1.5, -1.5), 7, 7)
        elif self.underMouse():
            pintor.setPen(Qt.PenStyle.NoPen)
            pintor.setBrush(QColor(cores.painel_claro))
            pintor.drawRoundedRect(QRectF(self.rect()).adjusted(0, 0, -1, -1), 7, 7)
        largura = max(1.4, min(8.0, self.valor * 0.55))
        cor = getattr(self, "_cor", cores.texto)
        caneta = QPen(QColor(cor), largura)
        caneta.setCapStyle(Qt.PenCapStyle.RoundCap)
        pintor.setPen(caneta)
        y = self.height() / 2.0
        pintor.drawLine(QPointF(7, y), QPointF(self.width() - 7, y))
        pintor.end()

    def enterEvent(self, evento) -> None:  # noqa: N802
        super().enterEvent(evento)
        self.update()

    def leaveEvent(self, evento) -> None:  # noqa: N802
        super().leaveEvent(evento)
        self.update()


class BarraFerramentas(QFrame):
    """Barra com as ferramentas de anotação."""

    ferramenta_escolhida = Signal(str)
    zoom_mais = Signal()
    zoom_menos = Signal()
    ajustar_largura = Signal()

    def __init__(self, estado: EstadoFerramentas, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("barraFerramentas")
        self.setFixedHeight(46)
        self._estado = estado
        self._amostras_cor: Dict[str, List[AmostraCor]] = {"caneta": [], "marca_texto": []}
        self._amostras_espessura: Dict[str, List[AmostraEspessura]] = {}
        self._atualizando = False

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 4, 12, 4)
        layout.setSpacing(6)

        # -- ferramentas ---------------------------------------------------
        self._grupo_ferramentas = QButtonGroup(self)
        self._grupo_ferramentas.setExclusive(True)
        self._botoes_ferramenta: Dict[str, QToolButton] = {}
        for definicao in FERRAMENTAS:
            botao = QToolButton(self)
            botao.setCheckable(True)
            botao.setCursor(Qt.CursorShape.PointingHandCursor)
            botao.setFixedSize(38, 36)
            botao.setIconSize(QSize(20, 20))
            botao.setToolTip(definicao.dica)
            botao.setProperty("ferramenta", True)
            botao.clicked.connect(
                lambda _=False, f=definicao.identificador: self._escolher_ferramenta(f)
            )
            self._grupo_ferramentas.addButton(botao)
            self._botoes_ferramenta[definicao.identificador] = botao
            layout.addWidget(botao)
        layout.addWidget(self._separador())

        # -- cores ---------------------------------------------------------
        self.rotulo_cores = QLabel("COR", self)
        self.rotulo_cores.setObjectName("rotuloGrupo")
        self.rotulo_cores.setFixedHeight(22)
        layout.addWidget(self.rotulo_cores)
        container_cores = QWidget(self)
        cores_layout = QHBoxLayout(container_cores)
        cores_layout.setContentsMargins(0, 0, 0, 0)
        cores_layout.setSpacing(3)
        cores_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        for nome, cor in CORES_CANETA:
            amostra = AmostraCor(cor, nome, container_cores)
            amostra.escolhida.connect(self._cor_escolhida)
            self._amostras_cor["caneta"].append(amostra)
            cores_layout.addWidget(amostra)
        for nome, cor in CORES_MARCA_TEXTO:
            amostra = AmostraCor(cor, nome, container_cores)
            amostra.escolhida.connect(self._cor_escolhida)
            self._amostras_cor["marca_texto"].append(amostra)
            cores_layout.addWidget(amostra)
        container_cores.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        container_cores.setFixedWidth(26 * 7 + 3 * 6 + 4)
        container_cores.setAttribute(Qt.WidgetAttribute.WA_AlwaysShowToolTips, True)
        self._container_cores = container_cores
        layout.addWidget(container_cores)
        layout.addWidget(self._separador())

        # -- espessuras ----------------------------------------------------
        self.rotulo_espessura = QLabel("ESPESSURA", self)
        self.rotulo_espessura.setObjectName("rotuloGrupo")
        self.rotulo_espessura.setFixedHeight(22)
        layout.addWidget(self.rotulo_espessura)
        container_espessuras = QWidget(self)
        espessuras_layout = QHBoxLayout(container_espessuras)
        espessuras_layout.setContentsMargins(0, 0, 0, 0)
        espessuras_layout.setSpacing(2)
        espessuras_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        grupos = {
            "caneta": ESPESSURAS_CANETA,
            "marca_texto": ESPESSURAS_MARCA_TEXTO,
            "borracha": ESPESSURAS_BORRACHA,
        }
        for ferramenta, opcoes in grupos.items():
            lista: List[AmostraEspessura] = []
            for nome, valor in opcoes:
                amostra = AmostraEspessura(nome, valor, container_espessuras)
                amostra.escolhida.connect(
                    lambda v, f=ferramenta: self._espessura_escolhida(f, v)
                )
                lista.append(amostra)
                espessuras_layout.addWidget(amostra)
            self._amostras_espessura[ferramenta] = lista
        container_espessuras.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        container_espessuras.setFixedWidth(32 * 4 + 2 * 3 + 4)
        self._container_espessuras = container_espessuras
        layout.addWidget(container_espessuras)
        layout.addStretch(1)
        layout.addWidget(self._separador())

        # -- zoom ----------------------------------------------------------
        self.botao_zoom_menos = self._criar_botao_zoom("zoom_menos", "Diminuir zoom (Ctrl + -)")
        self.botao_zoom_mais = self._criar_botao_zoom("zoom_mais", "Aumentar zoom (Ctrl + +)")
        self.botao_ajustar = self._criar_botao_zoom(
            "ajustar", "Ajustar largura da janela (Ctrl + 0)"
        )
        self.botao_zoom_menos.clicked.connect(self.zoom_menos.emit)
        self.botao_zoom_mais.clicked.connect(self.zoom_mais.emit)
        self.botao_ajustar.clicked.connect(self.ajustar_largura.emit)
        layout.addWidget(self.botao_zoom_menos)
        self.rotulo_zoom = QLabel("100%", self)
        self.rotulo_zoom.setObjectName("rotuloGrupo")
        self.rotulo_zoom.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.rotulo_zoom.setFixedSize(46, 24)
        self.rotulo_zoom.setToolTip("Nível de zoom atual")
        layout.addWidget(self.rotulo_zoom)
        layout.addWidget(self.botao_zoom_mais)
        layout.addWidget(self.botao_ajustar)

        self._conectar_estado()
        self.atualizar_tema()
        self.sincronizar()

    # ------------------------------------------------------------------

    def _separador(self) -> QFrame:
        linha = QFrame(self)
        linha.setObjectName("separador")
        linha.setFrameShape(QFrame.Shape.VLine)
        return linha

    def _criar_botao_zoom(self, icone: str, dica: str) -> QToolButton:
        botao = QToolButton(self)
        botao.setFixedSize(32, 32)
        botao.setIconSize(QSize(18, 18))
        botao.setCursor(Qt.CursorShape.PointingHandCursor)
        botao.setToolTip(dica)
        return botao

    def _conectar_estado(self) -> None:
        self._estado.ao_mudar(self.sincronizar)

    def _escolher_ferramenta(self, identificador: str) -> None:
        if self._atualizando:
            return
        self._estado.definir_ferramenta(identificador)
        self.ferramenta_escolhida.emit(identificador)

    def _cor_escolhida(self, cor: str) -> None:
        if self._atualizando:
            return
        ferramenta = self._estado.ferramenta
        if ferramenta == "borracha":
            return
        alvo = "marca_texto" if ferramenta == "marca_texto" else "caneta"
        self._estado.definir_cor(alvo, cor)

    def _espessura_escolhida(self, ferramenta: str, valor: float) -> None:
        if self._atualizando:
            return
        self._estado.definir_espessura(ferramenta, valor)

    # ------------------------------------------------------------------

    def sincronizar(self) -> None:
        """Reflete o estado das ferramentas nos Controles."""
        self._atualizando = True
        try:
            ferramenta = self._estado.ferramenta
            botao = self._botoes_ferramenta.get(ferramenta)
            if botao is not None:
                botao.setChecked(True)

            alvo_cor = "marca_texto" if ferramenta == "marca_texto" else "caneta"
            self._container_cores.setVisible(True)
            for grupo, amostras in self._amostras_cor.items():
                visiveis = grupo == alvo_cor
                for amostra in amostras:
                    amostra.setVisible(visiveis)
                    amostra.setChecked(visiveis and amostra.cor == self._estado.cores.get(grupo))
            self.rotulo_cores.setVisible(True)
            self.rotulo_cores.setText(
                "COR DO DESTAQUE" if ferramenta == "marca_texto" else "COR DA CANETA"
            )

            chave_cor = "borracha" if ferramenta == "borracha" else alvo_cor
            self._container_espessuras.setVisible(True)
            for grupo, amostras in self._amostras_espessura.items():
                visiveis = grupo == chave_cor
                for amostra in amostras:
                    amostra.setVisible(visiveis)
                    amostra.setChecked(
                        visiveis
                        and abs(amostra.valor - self._estado.espessuras.get(grupo, 0)) < 1e-6
                    )
                    if grupo in ("caneta", "marca_texto"):
                        amostra.definir_cor(self._estado.cores.get(grupo, "#111827"))
            rotulo = {
                "borracha": "TAMANHO DA BORRACHA",
                "marca_texto": "ALTURA DO DESTAQUE",
            }.get(ferramenta, "ESPESSURA DA CANETA")
            self.rotulo_espessura.setText(rotulo)
            self.rotulo_espessura.setVisible(True)
            for container in (self._container_cores, self._container_espessuras):
                container.layout().invalidate()
                container.layout().activate()
                container.updateGeometry()
            self.layout().invalidate()
            self.layout().activate()
            self._atualizar_icones_ferramentas()
        finally:
            self._atualizando = False

    def _atualizar_icones_ferramentas(self) -> None:
        cores = temas.tema()
        for definicao in FERRAMENTAS:
            botao = self._botoes_ferramenta[definicao.identificador]
            cor = cores.acento if botao.isChecked() else cores.texto
            botao.setIcon(Icones.icone(definicao.icone, 20, cor))

    def definir_zoom(self, percentual: int) -> None:
        self.rotulo_zoom.setText(f"{percentual}%")

    def atualizar_tema(self) -> None:
        cores = temas.tema()
        self.botao_zoom_menos.setIcon(Icones.icone("zoom_menos", 18, cores.texto))
        self.botao_zoom_mais.setIcon(Icones.icone("zoom_mais", 18, cores.texto))
        self.botao_ajustar.setIcon(Icones.icone("ajustar", 18, cores.texto))
        self._atualizar_icones_ferramentas()
        for amostras in self._amostras_espessura.values():
            for amostra in amostras:
                amostra.update()
        for amostras in self._amostras_cor.values():
            for amostra in amostras:
                amostra.update()

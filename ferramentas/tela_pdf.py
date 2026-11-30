"""Tela do PDF: rolagem contínua, zoom e captura das anotações.

Coordenadas:
- O widget interno (``TelaPaginas``) usa pixels de tela.
- Cada página tem um retângulo nesse widget; o deslocamento ``(rect.x, rect.y)``
  e a escala ``zoom`` convertem pixels <-> pontos da página exibida.
- As anotações são guardadas em pontos da página exibida; por isso continuam
  alinhadas em qualquer nível de zoom.
"""

from __future__ import annotations

import math
from typing import List, Optional, Tuple

from PySide6.QtCore import QEvent, QPoint, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QPalette,
    QCursor,
    QFont,
    QKeyEvent,
    QPainter,
    QPen,
    QRadialGradient,
    QTransform,
    QWheelEvent,
)
from PySide6.QtWidgets import QApplication, QScrollArea, QWidget

from anotacoes.historico_acoes import HistoricoAcoes, Operacao
from anotacoes.modelos import DocumentoAnotado, PaginaAnotada, TipoAnotacao, Traco
from ferramentas import borracha, pincel, preview, traco_caneta
from ferramentas.cursor import cursor_ferramenta
from ferramentas.estado import EstadoFerramentas
from janela import temas
from pdf.renderizador import Renderizador


#: Abaixo disso (em pontos da página) o movimento do mouse é tremor, não traço.
#: 0,75 pt ≈ 1,5 px de tela com zoom 2 — pequeno o bastante para não perder
#: detalhe e grande o bastante para cortar o ruído.
_DISTANCIA_MINIMA_CANETA = 0.75

#: Vão a partir do qual a captura interpola pontos (movimento rápido).
_SALTO_CANETA = 6.0


def _limitar(valor: float, limite: float) -> float:
    if limite <= 0:
        return 0.0
    return max(0.0, min(valor, limite))


class TelaPdf(QScrollArea):
    """Área central: páginas empilhadas verticalmente e ferramentas de anotação."""

    pagina_atual_mudou = Signal(int)
    zoom_mudou = Signal(float)
    documento_alterado = Signal()

    ZOOM_MIN = 0.10
    ZOOM_MAX = 6.00
    MARGEM_LATERAL = 30
    ESPACO_ENTRE_PAGINAS = 20

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._leitor = None
        self._documento: Optional[DocumentoAnotado] = None
        self._historico = HistoricoAcoes()
        self._estado = EstadoFerramentas()
        self._renderizador: Optional[Renderizador] = None

        self._zoom = 1.0
        self._ajuste_largura = True
        self._posicoes: List[Tuple[float, float, float, float]] = []
        self._largura_conteudo = 0.0

        # estado da interação
        self._traco_atual: Optional[Traco] = None
        self._indice_traco = -1
        self._desenhando = False
        self._ultimo_ponto = QPointF()
        # Borracha: um arrasto inteiro (pressionar, mover, soltar) vira UM
        # comando de histórico, para o Ctrl+Z desfazer a passada de uma vez.
        self._borracha_original: dict[str, Traco] = {}
        self._borracha_origem: dict[str, Traco] = {}
        self._borracha_mexeu = False
        self._pan_origem: Optional[QPoint] = None
        self._pan_scroll = (0, 0)
        self._espaco_pressionado = False
        self._cursor_cache: Optional[QCursor] = None

        self.setObjectName("areaPdf")
        self._tela = TelaPaginas(self)
        self._tela.setObjectName("telaPdf")
        self.setWidget(self._tela)
        self.setWidgetResizable(False)
        # O conteúdo é sempre tão largo quanto a viewport (garantido em
        # _recalcular_layout), então a centralização não introduz "sobra" e a
        # conversão de coordenadas continua exata.
        self.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        self.setFrameShape(QScrollArea.Shape.NoFrame)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_InputMethodEnabled, False)
        self._tela.grabGesture(Qt.GestureType.PinchGesture)
        self.viewport().setMouseTracking(True)
        self._tela.setMouseTracking(True)

        self._tela.pintar.connect(self._pintar)
        self._tela.ponteiro_pressionado.connect(self._ao_pressionar)
        self._tela.ponteiro_movido.connect(self._ao_mover)
        self._tela.ponteiro_solto.connect(self._ao_soltar)
        self._tela.roda_mouse.connect(self._ao_roda)
        self._tela.ponteiro_saiu.connect(self._ao_sair)
        self._tela.gesto_pinca.connect(self._ao_pinca)
        self._tela.gesto_terminado.connect(self._fim_pinca)

        self.verticalScrollBar().valueChanged.connect(self._ao_rolar)
        self._timer_pagina = QTimer(self)
        self._timer_pagina.setSingleShot(True)
        self._timer_pagina.setInterval(140)
        self._timer_pagina.timeout.connect(self._atualizar_pagina_atual)

    # ------------------------------------------------------------------ API

    def definir_ferramentas(self, estado: EstadoFerramentas) -> None:
        self._estado = estado
        self._estado.ao_mudar(self._atualizar_cursor)

    def definir_historico(self, historico: HistoricoAcoes) -> None:
        self._historico = historico

    def definir_renderizador(self, renderizador: Renderizador) -> None:
        self._renderizador = renderizador
        renderizador.imagem_pronta.connect(self._ao_imagem_pronta)

    @property
    def leitor(self):
        return self._leitor

    @property
    def documento(self) -> Optional[DocumentoAnotado]:
        return self._documento

    @property
    def zoom(self) -> float:
        return self._zoom

    @property
    def pagina_atual(self) -> int:
        if not self._leitor or not self._posicoes:
            return 0
        centro = self.verticalScrollBar().value() + self.viewport().height() / 2.0
        for indice, (y0, y1, _, _) in enumerate(self._posicoes):
            if y0 <= centro <= y1:
                return indice
        menor, melhor = float("inf"), 0
        for indice, (y0, y1, _, _) in enumerate(self._posicoes):
            distancia = min(abs(centro - y0), abs(centro - y1))
            if distancia < menor:
                menor, melhor = distancia, indice
        return melhor

    # ------------------------------------------------------------ documento

    def abrir_documento(self, leitor, documento: DocumentoAnotado, rolagem: float = 0.0) -> None:
        self._leitor = leitor
        self._documento = documento
        self._traco_atual = None
        self._desenhando = False
        self._historico.limpar()
        self._zoom = 1.0
        self._ajuste_largura = True
        self._zoom = self._zoom_ajuste()
        self._recalcular_layout()
        if self._renderizador is not None:
            self._renderizador.definir_documento(leitor.caminho if leitor else None)
        if rolagem > 0.0:
            self.verticalScrollBar().setValue(int(rolagem * (self._tela.height() - self.viewport().height())))
        else:
            self.verticalScrollBar().setValue(0)
        self._atualizar_cursor()
        self._solicitar_visiveis()
        self._atualizar_pagina_atual()
        self._tela.update()

    def fechar_documento(self) -> None:
        self._leitor = None
        self._documento = None
        self._posicoes = []
        self._tela.setFixedSize(QSize(10, 10))
        if self._renderizador is not None:
            self._renderizador.definir_documento(None)
        self._tela.update()

    def fracao_rolagem(self) -> float:
        total = self._tela.height() - self.viewport().height()
        if total <= 0:
            return 0.0
        return max(0.0, min(1.0, self.verticalScrollBar().value() / total))

    # ---------------------------------------------------------------- zoom

    def zoom_percentual(self) -> int:
        return int(round(self._zoom * 100))

    def definir_zoom(self, zoom: float) -> None:
        """Aplica um novo nível de zoom mantendo fixo o centro da viewport.

        O ponto fixo é sempre o centro (previsível em qualquer gesto: botões,
        atalhos, rodinha ou pinça) e as anotações nunca são reprojetadas — o
        zoom é apenas uma transformação de desenho.
        """
        if not self._leitor:
            return
        novo = min(self.ZOOM_MAX, float(zoom))
        if abs(novo - self._zoom) < 1e-6:
            return
        ancora = self._ancora_atual()
        self._zoom = novo
        self._ajuste_largura = abs(novo - self._zoom_ajuste()) < 0.004
        self._recalcular_layout()
        topo = self._restaurar_ancora(ancora)
        # As barras de rolagem podem aparecer/sumir no próximo ciclo de layout
        # (mudando a viewport e a altura rolável): reaplica o topo depois disso.
        self._reagendar_restauracao(topo)

        if self._renderizador is not None:
            self._renderizador.cancelar()
        self._solicitar_visiveis()
        self._tela.update()
        self.zoom_mudou.emit(self._zoom)

    def ampliar(self, fator: float = 1.15) -> None:
        self.definir_zoom(self._zoom * fator)

    def reduzir(self, fator: float = 1.15) -> None:
        self.definir_zoom(self._zoom / fator)

    def ajustar_largura(self) -> None:
        if not self._leitor:
            return
        self._ajuste_largura = True
        self._zoom = self._zoom_ajuste()
        self._recalcular_layout()
        self.verticalScrollBar().setValue(0)
        if self._renderizador is not None:
            self._renderizador.cancelar()
        self._solicitar_visiveis()
        self._tela.update()
        self.zoom_mudou.emit(self._zoom)

    def _zoom_ajuste(self) -> float:
        if not self._leitor or not self._leitor.total_paginas:
            return 1.0
        largura_max = max(p.largura for p in self._leitor.paginas)
        if largura_max <= 0:
            return 1.0
        disponivel = max(140, self.viewport().width() - 2 * self.MARGEM_LATERAL - 8)
        return max(self.ZOOM_MIN, min(self.ZOOM_MAX, disponivel / largura_max))

    def atualizar_tema(self) -> None:
        """Aplica o fundo do tema na área de rolagem."""
        self._aplicar_fundo()
        self._tela.update()

    def _aplicar_fundo(self) -> None:
        # Sem isso o QScrollArea mostra o cinza padrão do Fusion no tema escuro:
        # o widget interno é pintado, mas a sobra ao redor e as barras de
        # rolagem pegam o fundo do palette.
        tema = temas.tema()
        cor = QColor(tema.canvas)
        for alvo in (self, self.viewport(), self._tela):
            alvo.setAutoFillBackground(True)
            paleta = alvo.palette()
            paleta.setColor(QPalette.ColorRole.Window, cor)
            paleta.setColor(QPalette.ColorRole.Base, cor)
            alvo.setPalette(paleta)
        self.setStyleSheet(
            "QScrollArea#areaPdf, QScrollArea#areaPdf > QWidget > QWidget"
            f" {{ background: {cor.name()}; }}"
        )

    def _centro_viewport(self) -> QPoint:
        return QPoint(self.viewport().width() // 2, self.viewport().height() // 2)

    def _ancora_atual(self):
        """Posição (em pontos) do ponto exibido no centro da viewport.

        Na horizontal, as páginas são sempre centralizadas, então a âncora é
        exata em qualquer zoom. Na vertical ela também é exata; quando o
        documento inteiro cabe na janela (sem nada para rolar), ele é apenas
        exibido.
        """
        centro = self._centro_viewport()
        absoluto = QPointF(self._tela.mapFrom(self.viewport(), centro))
        return (
            (absoluto.x() - self.MARGEM_LATERAL) / self._zoom,
            (absoluto.y() - self.ESPACO_ENTRE_PAGINAS) / self._zoom,
        )

    def _restaurar_ancora(self, ancora):
        """Volta a exibir o ponto da âncora no centro da viewport.

        Retorna o topo absoluto calculado (usado para reaplicar a rolagem
        depois que o Qt ajustar as barras de rolagem).
        """
        if ancora is None:
            return None
        x_conteudo, y_conteudo = ancora
        centro = self._centro_viewport()
        alvo_y = max(
            0.0,
            self.ESPACO_ENTRE_PAGINAS + y_conteudo * self._zoom - centro.y(),
        )
        self.verticalScrollBar().setValue(int(round(alvo_y)))
        alvo_x = max(0.0, self.MARGEM_LATERAL + x_conteudo * self._zoom - centro.x())
        self.horizontalScrollBar().setValue(int(round(alvo_x)))
        return alvo_y

    def _reagendar_restauracao(self, topo: float = 0.0) -> None:
        """Mantém o topo do conteúdo no lugar após o Qt refazer as barras.

        Ao mudar o zoom, a barra de rolagem horizontal pode desaparecer e a
        viewport fica alguns pixels mais alta. Preservando a distância do topo
        na viewport, o conteúdo não "escorrega" nesses poucos pixels.
        """
        alvo_y = int(round(max(0.0, topo or 0.0)))

        def aplicar():
            if self._leitor is None:
                return
            self.verticalScrollBar().setValue(alvo_y)

        QTimer.singleShot(0, aplicar)
        QTimer.singleShot(40, aplicar)

    def _recalcular_layout(self) -> None:
        if not self._leitor or not self._leitor.total_paginas:
            return
        self._posicoes = []
        y = float(self.ESPACO_ENTRE_PAGINAS)
        largura_maxima = 0.0
        for pagina in self._leitor.paginas:
            w = max(24.0, pagina.largura * self._zoom)
            h = max(24.0, pagina.altura * self._zoom)
            largura_maxima = max(largura_maxima, w)
            self._posicoes.append((y, y + h, w, h))
            y += h + self.ESPACO_ENTRE_PAGINAS
        # A página mais larga define o conteúdo; páginas mais estreitas são
        # centralizadas dentro dele. Assim a posição horizontal de cada página
        # depende apenas do zoom (nunca do surgimento/ocultação da barra de
        # rolagem), o que mantém a âncora do zoom exata.
        self._largura_conteudo = largura_maxima
        altura = max(y, float(self.viewport().height()))
        largura_widget = self._largura_conteudo + 2 * self.MARGEM_LATERAL
        self._tela.setFixedSize(int(round(largura_widget)), int(round(altura)))
        self._tela.update()

    def _retangulo_pagina_widget(self, indice: int) -> QRectF:
        if indice < 0 or indice >= len(self._posicoes):
            return QRectF()
        y0, y1, w, h = self._posicoes[indice]
        x0 = self.MARGEM_LATERAL + (self._largura_conteudo - w) / 2.0
        return QRectF(x0, y0, w, h)

    def _regiao_pagina(self, indice: int) -> QRectF:
        rect = self._retangulo_pagina_widget(indice)
        if rect.isNull():
            return QRectF()
        return rect.adjusted(-16, -10, 16, 22)

    def _pagina_em(self, ponto: QPointF) -> Tuple[int, QPointF]:
        """Retorna (índice, ponto em coordenadas da página) ou (-1, (0,0))."""
        for indice in range(len(self._posicoes)):
            rect = self._retangulo_pagina_widget(indice)
            if rect.contains(ponto):
                return indice, QPointF(
                    (ponto.x() - rect.x()) / self._zoom,
                    (ponto.y() - rect.y()) / self._zoom,
                )
        return -1, QPointF()

    def _pagina_limite(self, indice: int, ponto: QPointF) -> QPointF:
        rect = self._retangulo_pagina_widget(indice)
        return QPointF(
            _limitar((ponto.x() - rect.x()) / self._zoom, rect.width() / self._zoom),
            _limitar((ponto.y() - rect.y()) / self._zoom, rect.height() / self._zoom),
        )

    def resizeEvent(self, evento) -> None:  # noqa: N802
        super().resizeEvent(evento)
        if self._leitor:
            ancora = self._ancora_atual()
            antes = self._zoom
            if self._ajuste_largura:
                self._zoom = self._zoom_ajuste()
            self._recalcular_layout()
            topo = self._restaurar_ancora(ancora)
            self._reagendar_restauracao(topo)
            if abs(antes - self._zoom) > 1e-6:
                # O "ajustar à largura" acompanha o tamanho da janela; a
                # interface precisa do novo percentual.
                self.zoom_mudou.emit(self._zoom)
            self._solicitar_visiveis()
            self._tela.update()

    def showEvent(self, evento) -> None:  # noqa: N802
        super().showEvent(evento)
        if self._leitor:
            self._solicitar_visiveis()

    # --------------------------------------------------------- renderização

    def _escala_render(self) -> float:
        try:
            dpr = float(self._tela.devicePixelRatioF())
        except Exception:  # pragma: no cover
            dpr = 1.0
        return max(0.05, round(self._zoom * max(1.0, dpr), 3))

    def _paginas_visiveis(self) -> List[int]:
        if not self._posicoes:
            return []
        topo = self.verticalScrollBar().value()
        fundo = topo + self.viewport().height()
        indices = [
            indice
            for indice, (y0, y1, _, _) in enumerate(self._posicoes)
            if y1 >= topo - 120 and y0 <= fundo + 120
        ]
        if not indices:
            indices = [self.pagina_atual]
        return indices

    def _solicitar_visiveis(self) -> None:
        if self._renderizador is None or not self._leitor:
            return
        escala = self._escala_render()
        atual = self.pagina_atual
        pedidos: List[Tuple[int, float, int]] = []
        for indice in self._paginas_visiveis():
            prioridade = 0 if indice == atual else 1 + abs(indice - atual)
            pedidos.append((indice, escala, prioridade))
        proxima = atual + 1
        if proxima < self._leitor.total_paginas and all(p[0] != proxima for p in pedidos):
            pedidos.append((proxima, escala, 20))
        if atual > 0 and all(p[0] != atual - 1 for p in pedidos):
            pedidos.append((atual - 1, escala, 22))
        self._renderizador.requisitar_prioridades(pedidos)

    def _ao_imagem_pronta(self, pagina: int, escala: float, _imagem) -> None:
        if abs(escala - self._escala_render()) <= 0.02:
            rect = self._regiao_pagina(pagina)
            if not rect.isNull():
                self._tela.update(rect.toRect())

    # ------------------------------------------------------------- pintura

    def _pintar(self, evento, pintor) -> None:
        tema = temas.tema()
        regiao = QRectF(evento.rect()) if evento is not None else QRectF(self._tela.rect())
        if not self._leitor or not self._posicoes:
            self._pintar_vazio(pintor, tema)
            return
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pintor.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        pintor.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        # Pinta o fundo de TODO o widget: as atualizações parciais usam
        # update(QRect), e sem isso a área não redesenhada guardaria pixels
        # antigos (anotações "fantasmas" ao rolar ou apagar).
        pintor.fillRect(QRectF(self._tela.rect()), QColor(tema.canvas))

        atual = self.pagina_atual
        escala = self._escala_render()
        for indice in range(len(self._posicoes)):
            rect = self._retangulo_pagina_widget(indice)
            if not self._regiao_pagina(indice).intersects(regiao):
                continue
            self._pintar_sombra(pintor, rect, tema)
            pintor.fillRect(rect, QColor(tema.pagina))
            imagem = None
            escala_imagem = 1.0
            if self._renderizador is not None:
                resultado = self._renderizador.melhor_imagem(indice, escala)
                if resultado is not None:
                    imagem, escala_imagem = resultado
            if imagem is not None and not imagem.isNull():
                pintor.drawImage(rect, imagem)
            else:
                self._pintar_carregando(pintor, rect, tema)
            self._pintar_anotacoes(pintor, indice, rect)
            self._pintar_borda(pintor, rect, indice == atual, tema)
            if imagem is not None and escala_imagem < escala * 0.7:
                # imagem provisória: mostra que ainda estamos refinando
                self._pintar_refinando(pintor, rect, tema)
        self._pintar_preview(pintor)

    def _pintar_sombra(self, pintor: QPainter, rect: QRectF, tema) -> None:
        base = QColor(tema.sombra)
        for i in range(9, 0, -1):
            cor = QColor(base)
            cor.setAlpha(int(base.alpha() * (1.0 - i / 10.0) * 0.5))
            pintor.setPen(QPen(cor, 2.0))
            pintor.setBrush(Qt.BrushStyle.NoBrush)
            pintor.drawRoundedRect(
                rect.adjusted(-i, -i + 4, i, i + 6), 3, 3
            )

    def _pintar_borda(self, pintor: QPainter, rect: QRectF, atual: bool, tema) -> None:
        pintor.setBrush(Qt.BrushStyle.NoBrush)
        if atual:
            pintor.setPen(QPen(QColor(tema.acento), 1.6))
        else:
            pintor.setPen(QPen(QColor(tema.borda), 1.0))
        pintor.drawRect(rect)

    def _pintar_carregando(self, pintor: QPainter, rect: QRectF, tema) -> None:
        pintor.setPen(QColor(tema.texto_suave))
        fonte = QFont()
        fonte.setPointSizeF(10.5)
        pintor.setFont(fonte)
        pintor.drawText(rect, Qt.AlignmentFlag.AlignCenter, "Carregando página…")

    def _pintar_refinando(self, pintor: QPainter, rect: QRectF, tema) -> None:
        pintor.setPen(Qt.PenStyle.NoPen)
        pintor.setBrush(QColor(tema.acento))
        raio = 2.2
        x = rect.right() - 12
        y = rect.top() + 12
        for i in range(3):
            cor = QColor(tema.acento if i == 2 else tema.borda)
            pintor.setBrush(cor)
            pintor.drawEllipse(QPointF(x + i * 6, y), raio, raio)

    def _pintar_anotacoes(self, pintor: QPainter, indice: int, rect: QRectF) -> None:
        if self._documento is None:
            return
        pagina = self._documento.paginas.get(indice)
        if pagina is None or pagina.vazia:
            return
        transformacao = QTransform(
            self._zoom, 0.0, 0.0, self._zoom, rect.x(), rect.y()
        )
        pintor.save()
        pintor.setClipRect(rect)
        pincel.desenhar_tracos(pintor, pagina.tracos, transformacao)
        pintor.restore()

    def _pintar_preview(self, pintor: QPainter) -> None:
        if not self._desenhando or self._traco_atual is None or self._indice_traco < 0:
            return
        rect = self._retangulo_pagina_widget(self._indice_traco)
        transformacao = QTransform(
            self._zoom, 0.0, 0.0, self._zoom, rect.x(), rect.y()
        )
        pintor.save()
        pintor.setClipRect(rect)
        pintor.setWorldTransform(transformacao, True)
        preview.desenhar_preview(pintor, self._traco_atual)
        pintor.restore()

    def _pintar_vazio(self, pintor: QPainter, tema) -> None:
        centro = self._tela.rect().center()
        gradiente = QRadialGradient(
            QPointF(centro), max(self._tela.width(), self._tela.height()) * 0.75
        )
        gradiente.setColorAt(0.0, QColor(tema.painel))
        gradiente.setColorAt(1.0, QColor(tema.canvas))
        pintor.fillRect(self._tela.rect(), gradiente)
        pintor.setPen(QColor(tema.texto_suave))
        fonte = QFont()
        fonte.setPointSizeF(11.5)
        pintor.setFont(fonte)
        pintor.drawText(
            self._tela.rect(),
            Qt.AlignmentFlag.AlignCenter,
            "Abra um PDF para começar\n\n"
            "Ctrl + O para escolher um arquivo · ou arraste-o para a janela",
        )

    # -------------------------------------------------------------- entrada

    def _ao_pressionar(self, posicao: QPointF, botao: Qt.MouseButton) -> None:
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        if self._leitor is None:
            return
        ferramenta = self._estado.definicao()
        if (
            botao == Qt.MouseButton.MiddleButton
            or botao == Qt.MouseButton.RightButton
            or self._espaco_pressionado
            or not ferramenta.desenha
        ):
            self._pan_origem = QPoint(int(posicao.x()), int(posicao.y()))
            self._pan_scroll = (
                self.horizontalScrollBar().value(),
                self.verticalScrollBar().value(),
            )
            self._tela.setCursor(Qt.CursorShape.ClosedHandCursor)
            return
        if botao != Qt.MouseButton.LeftButton:
            return
        indice, ponto = self._pagina_em(posicao)
        if indice < 0:
            return
        self._desenhando = True
        self._indice_traco = indice
        self._ultimo_ponto = ponto
        if ferramenta.identificador == "borracha":
            self._traco_atual = Traco.borracha(self._estado.espessura_atual())
            self._traco_atual.adicionar_ponto(ponto.x(), ponto.y())
            self._borracha_original = {}
            self._borracha_origem = {}
            self._borracha_mexeu = False
            self._apagar_em(indice, ponto, ponto)
        elif ferramenta.identificador == "marca_texto":
            self._traco_atual = Traco.marca_texto(
                self._estado.cor_atual(), self._estado.espessura_atual()
            )
            self._traco_atual.pontos = [ponto.x(), ponto.y(), ponto.x(), ponto.y()]
        else:
            self._traco_atual = Traco.caneta(
                self._estado.cor_atual(),
                self._estado.espessura_atual(),
                (ponto.x(), ponto.y()),
            )
        self._tela.update(self._regiao_pagina(indice).toRect())

    def _ao_mover(self, posicao: QPointF) -> None:
        if self._pan_origem is not None:
            delta = QPoint(int(posicao.x()), int(posicao.y())) - self._pan_origem
            self.horizontalScrollBar().setValue(self._pan_scroll[0] - delta.x())
            self.verticalScrollBar().setValue(self._pan_scroll[1] - delta.y())
            return
        if not self._desenhando or self._traco_atual is None or self._indice_traco < 0:
            return
        indice = self._indice_traco
        ponto = self._pagina_limite(indice, posicao)
        if self._traco_atual.tipo is TipoAnotacao.MARCA_TEXTO:
            self._traco_atual.pontos[2] = ponto.x()
            self._traco_atual.pontos[3] = ponto.y()
            self._tela.update(self._regiao_pagina(indice).toRect())
            return
        if self._traco_atual.tipo is TipoAnotacao.BORRACHA:
            if math.hypot(ponto.x() - self._ultimo_ponto.x(), ponto.y() - self._ultimo_ponto.y()) >= 1.0:
                self._traco_atual.adicionar_ponto(ponto.x(), ponto.y())
                self._apagar_em(indice, self._ultimo_ponto, ponto)
                self._ultimo_ponto = ponto
                self._tela.update(self._regiao_pagina(indice).toRect())
            return
        # Caneta: só registra quando o ponteiro andou de verdade. O limiar é
        # em pontos da página (independe do zoom): abaixo disso é tremor do
        # mouse e guardar esse ponto deixaria o traço serrilhado.
        if (
            math.hypot(
                ponto.x() - self._ultimo_ponto.x(), ponto.y() - self._ultimo_ponto.y()
            )
            >= _DISTANCIA_MINIMA_CANETA
        ):
            self._adicionar_ponto_caneta(ponto)
            self._ultimo_ponto = ponto
            self._tela.update(self._regiao_pagina(indice).toRect())

    def _adicionar_ponto_caneta(self, ponto: QPointF) -> None:
        """Acrescenta um ponto ao traço da caneta, preenchendo vãos grandes.

        Se entre dois eventos o mouse andou muito (movimento rápido ou evento
        perdido), entram pontos intermediários em linha reta. Sem isso o traço
        salta e a curva final perde a forma nos trechos rápidos.
        """
        traco = self._traco_atual
        if traco is None:
            return
        anterior = self._ultimo_ponto
        vao = math.hypot(ponto.x() - anterior.x(), ponto.y() - anterior.y())
        if vao > _SALTO_CANETA:
            partes = int(vao / pincel.PASSO_DESENHO) + 1
            for k in range(1, partes):
                t = k / partes
                traco.adicionar_ponto(
                    anterior.x() + (ponto.x() - anterior.x()) * t,
                    anterior.y() + (ponto.y() - anterior.y()) * t,
                )
        traco.adicionar_ponto(ponto.x(), ponto.y())

    def _ao_soltar(self, _posicao: QPointF) -> None:
        if self._pan_origem is not None:
            self._pan_origem = None
            self._tela.setCursor(self._cursor_padrao())
            return
        if not self._desenhando:
            return
        self._desenhando = False
        traco = self._traco_atual
        self._traco_atual = None
        indice = self._indice_traco
        if traco is None or self._documento is None or indice < 0:
            return
        if traco.tipo is TipoAnotacao.BORRACHA:
            self._finalizar_borracha(indice)
            self._tela.update(self._regiao_pagina(indice).toRect())
            return
        if traco.tipo is TipoAnotacao.MARCA_TEXTO:
            largura = abs(traco.pontos[2] - traco.pontos[0])
            altura = abs(traco.pontos[3] - traco.pontos[1])
            if largura < 2.0 or altura < 1.5:
                self._tela.update(self._regiao_pagina(indice).toRect())
                return
        elif len(traco.pontos) == 2:
            traco.adicionar_ultimo_ponto()
        else:
            # Limpeza final do traço da caneta: remove o tremor capturado e os
            # pontos redundantes. Feito UMA vez, aqui — durante o desenho as
            # coordenadas são exatamente as do mouse, o que mantém o traço
            # colado no ponteiro e o Ctrl+Z com o comportamento de sempre.
            self._suavizar_traco_caneta(traco)
        pagina = self._documento.pagina(indice)
        self._garantir_dimensoes(pagina, indice)
        pagina.adicionar(traco)
        self._historico.registrar_traco(indice, traco)
        self.documento_alterado.emit()
        self._tela.update(self._regiao_pagina(indice).toRect())

    def _suavizar_traco_caneta(self, traco: Traco) -> None:
        """Aplica a limpeza final só na caneta (marca-texto/borracha intactos)."""
        if traco.tipo is not TipoAnotacao.CANETA or traco.retangulo:
            return
        pontos = traco.pares()
        if len(pontos) < 3:
            return
        suave = traco_caneta.suavizar(pontos)
        if len(suave) < 2 or suave == pontos:
            return
        traco.pontos = [coordenada for par in suave for coordenada in par]

    def _garantir_dimensoes(self, pagina: PaginaAnotada, indice: int) -> None:
        if pagina.largura <= 0 or pagina.altura <= 0:
            info = self._leitor.pagina(indice)
            pagina.largura = info.largura
            pagina.altura = info.altura

    def _apagar_em(self, indice: int, inicio: QPointF, fim: QPointF) -> int:
        """Passa a borracha: apaga só os trechos que ela tocou.

        O traço atingido é recortado (ver :func:`ferramentas.borracha.fracionar`)
        e as partes que sobram entram no lugar dele. Durante o arrasto nada vai
        para o histórico: ``_finalizar_borracha`` fecha a passada inteira como
        um único comando, para o Ctrl+Z desfazer tudo de uma vez.
        """
        if self._documento is None:
            return 0
        pagina = self._documento.pagina(indice)
        raio = self._estado.espessura_atual() / 2.0
        trocas = 0
        for traco in list(pagina.tracos):
            resultado = borracha.fracionar(
                traco, inicio.x(), inicio.y(), fim.x(), fim.y(), raio
            )
            if not resultado.atingido:
                continue
            if resultado.intacto:
                # Encostou de raspão: nada muda, nada vai para o histórico.
                continue
            restantes = borracha.juntar_partes(resultado.restantes)
            # Qual traço do começo do arrasto este pedaço está substituindo?
            origem = self._borracha_origem.get(traco.id, traco)
            if origem.id not in self._borracha_original:
                self._borracha_original[origem.id] = origem
            pagina.remover(traco)
            for parte in restantes:
                pagina.adicionar(parte)
                # A parte herda a linhagem: se a borracha voltar nela no mesmo
                # arrasto, continua sendo o mesmo traço original no Ctrl+Z.
                self._borracha_origem[parte.id] = origem
            trocas += 1

        if trocas:
            self._borracha_mexeu = True
            self.documento_alterado.emit()
        return trocas

    def _finalizar_borracha(self, indice: int) -> None:
        """Fecha a passada da borracha como um único comando de histórico."""
        originais = list(self._borracha_original.values())
        mexeu = self._borracha_mexeu
        self._borracha_original = {}
        self._borracha_origem = {}
        self._borracha_mexeu = False
        if not mexeu or not originais:
            return
        pagina = self._documento.pagina(indice) if self._documento else None
        if pagina is None:
            return
        # As partes são os traços que estão na página agora e que descendem de
        # algum dos originais desta passada.
        ids_originais = {t.id for t in originais}
        partes = [
            t for t in pagina.tracos
            if t.id not in ids_originais
        ]
        if len(originais) == 1:
            self._historico.registrar_substituicao(
                originais[0], partes, indice, [indice] * len(partes)
            )
        else:
            self._historico.registrar_substituicao_lote(
                originais, partes, indice, [indice] * len(partes)
            )

    def _ao_roda(self, evento: QWheelEvent) -> None:
        modificadores = evento.modifiers()
        if modificadores & (
            Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.MetaModifier
        ):
            if evento.angleDelta().y() != 0:
                fator = 1.16 if evento.angleDelta().y() > 0 else 1 / 1.16
                self.definir_zoom(self._zoom * fator)
            evento.accept()
            return
        if modificadores & Qt.KeyboardModifier.ShiftModifier:
            barra = self.horizontalScrollBar()
            delta = evento.angleDelta().y() or evento.angleDelta().x()
            barra.setValue(barra.value() - delta)
            evento.accept()
            return
        QApplication.sendEvent(self.verticalScrollBar(), evento)

    def _ao_pinca(self, fator: float) -> None:
        if fator <= 0:
            return
        if getattr(self, "_fator_pinca", None) is None:
            self._fator_pinca = 1.0
        relativo = fator / self._fator_pinca
        self._fator_pinca = fator
        if abs(relativo - 1.0) > 0.002:
            self.definir_zoom(self._zoom * relativo)

    def _fim_pinca(self) -> None:
        self._fator_pinca = None

    def _ao_sair(self) -> None:
        if self._pan_origem is not None:
            self._pan_origem = None
            self._tela.setCursor(self._cursor_padrao())

    def _ao_rolar(self, _valor: int) -> None:
        self._solicitar_visiveis()
        self._timer_pagina.start()

    def _atualizar_pagina_atual(self) -> None:
        if self._leitor:
            self.pagina_atual_mudou.emit(self.pagina_atual)

    # ---------------------------------------------------------------- cursor

    def _cursor_padrao(self) -> QCursor:
        identificador = self._estado.ferramenta if self._estado else "caneta"
        if identificador == "mao":
            return QCursor(Qt.CursorShape.OpenHandCursor)
        if identificador == "borracha":
            return cursor_ferramenta(
                "borracha", self._estado.espessura_atual() * self._zoom, self._dpr()
            )
        return cursor_ferramenta(
            identificador, self._estado.espessura_atual() * self._zoom, self._dpr()
        )

    def _dpr(self) -> float:
        try:
            return max(1.0, float(self._tela.devicePixelRatioF()))
        except Exception:  # pragma: no cover
            return 1.0

    def _atualizar_cursor(self) -> None:
        cursor = self._cursor_padrao()
        if self._pan_origem is not None:
            cursor = QCursor(Qt.CursorShape.ClosedHandCursor)
        self._cursor_cache = cursor
        self._tela.setCursor(cursor)
        self.viewport().setCursor(cursor)

    # ------------------------------------------------------------ navegação

    def ir_para_pagina(self, indice: int) -> None:
        if not self._leitor or not self._posicoes:
            return
        indice = max(0, min(self._leitor.total_paginas - 1, int(indice)))
        self.verticalScrollBar().setValue(
            int(max(0.0, self._posicoes[indice][0] - self.ESPACO_ENTRE_PAGINAS))
        )
        self._solicitar_visiveis()
        self._atualizar_pagina_atual()

    def pagina_anterior(self) -> None:
        self.ir_para_pagina(self.pagina_atual - 1)

    def proxima_pagina(self) -> None:
        self.ir_para_pagina(self.pagina_atual + 1)

    def primeira_pagina(self) -> None:
        self.ir_para_pagina(0)

    def ultima_pagina(self) -> None:
        if self._leitor:
            self.ir_para_pagina(self._leitor.total_paginas - 1)

    # ------------------------------------------------------ desfazer/refazer

    def desfazer(self) -> bool:
        comando = self._historico.desfazer()
        if comando is None or self._documento is None:
            return False
        pagina = self._documento.pagina(comando.pagina)
        if comando.operacao is Operacao.ADICIONAR:
            pagina.remover(comando.traco)
        elif comando.operacao is Operacao.SUBSTITUIR:
            # Tira as partes recortadas e devolve o traço original inteiro.
            identificadores = {p.id for p in comando.substitutos}
            pagina.tracos[:] = [
                t for t in pagina.tracos if t.id not in identificadores
            ]
            for original in [comando.traco] + list(comando.outros):
                if not any(t.id == original.id for t in pagina.tracos):
                    pagina.tracos.append(original)
        else:
            if not any(t.id == comando.traco.id for t in pagina.tracos):
                pagina.tracos.append(comando.traco)
        self.documento_alterado.emit()
        self._atualizar_regiao(comando.pagina)
        return True

    def refazer(self) -> bool:
        comando = self._historico.refazer()
        if comando is None or self._documento is None:
            return False
        pagina = self._documento.pagina(comando.pagina)
        if comando.operacao is Operacao.ADICIONAR:
            if not any(t.id == comando.traco.id for t in pagina.tracos):
                pagina.tracos.append(comando.traco)
        elif comando.operacao is Operacao.SUBSTITUIR:
            # Refaz o recorte: os originais saem e as partes voltam.
            for original in [comando.traco] + list(comando.outros):
                pagina.remover(original)
            presentes = {t.id for t in pagina.tracos}
            for parte in comando.substitutos:
                if parte.id not in presentes:
                    pagina.tracos.append(parte)
                    presentes.add(parte.id)
        else:
            pagina.remover(comando.traco)
        self.documento_alterado.emit()
        self._atualizar_regiao(comando.pagina)
        return True

    def _atualizar_regiao(self, indice: int) -> None:
        rect = self._regiao_pagina(indice)
        if rect.isNull():
            self._tela.update()
        else:
            self._tela.update(rect.toRect())

    # -------------------------------------------------------------- teclado

    def keyPressEvent(self, evento: QKeyEvent) -> None:  # noqa: N802
        if evento.key() == Qt.Key.Key_Space and not evento.isAutoRepeat():
            self._espaco_pressionado = True
            if self._leitor:
                self._tela.setCursor(Qt.CursorShape.OpenHandCursor)
            evento.accept()
            return
        super().keyPressEvent(evento)

    def keyReleaseEvent(self, evento: QKeyEvent) -> None:  # noqa: N802
        if evento.key() == Qt.Key.Key_Space and not evento.isAutoRepeat():
            self._espaco_pressionado = False
            self._tela.setCursor(self._cursor_padrao())
            evento.accept()
            return
        super().keyReleaseEvent(evento)


class TelaPaginas(QWidget):
    """Widget interno da área de rolagem; repassa eventos para a TelaPdf."""

    pintar = Signal(object, object)
    ponteiro_pressionado = Signal(QPointF, object)
    ponteiro_movido = Signal(QPointF)
    ponteiro_solto = Signal(QPointF)
    roda_mouse = Signal(object)
    ponteiro_saiu = Signal()
    duplo_clique = Signal(QPointF)
    gesto_pinca = Signal(float)
    gesto_terminado = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.CrossCursor)

    def paintEvent(self, evento) -> None:  # noqa: N802
        # Quem pinta é a TelaPdf (donos dos dados), mas o QPainter precisa ser o
        # criado pelo Qt para este evento. Criar outro QPainter sobre o mesmo
        # widget dentro de paintEvent quebra a composição de janelas aninhadas.
        pintor = QPainter(self)
        try:
            self.pintar.emit(evento, pintor)
        finally:
            pintor.end()

    def mousePressEvent(self, evento) -> None:  # noqa: N802
        self.ponteiro_pressionado.emit(QPointF(evento.position()), evento.button())

    def mouseMoveEvent(self, evento) -> None:  # noqa: N802
        self.ponteiro_movido.emit(QPointF(evento.position()))

    def mouseReleaseEvent(self, evento) -> None:  # noqa: N802
        self.ponteiro_solto.emit(QPointF(evento.position()))

    def wheelEvent(self, evento) -> None:  # noqa: N802
        self.roda_mouse.emit(evento)

    def leaveEvent(self, evento) -> None:  # noqa: N802
        self.ponteiro_saiu.emit()
        super().leaveEvent(evento)

    def mouseDoubleClickEvent(self, evento) -> None:  # noqa: N802
        self.duplo_clique.emit(QPointF(evento.position()))

    def event(self, evento):
        if evento.type() == QEvent.Type.Gesture:
            return self._tratar_gesto(evento)
        if evento.type() == QEvent.Type.NativeGesture:
            return True
        return super().event(evento)

    def _tratar_gesto(self, evento) -> bool:
        gesto = evento.gesture(Qt.GestureType.PinchGesture)
        if gesto is not None:
            if gesto.state() == Qt.GestureState.GestureFinished:
                self.gesto_terminado.emit()
            else:
                self.gesto_pinca.emit(float(gesto.scaleFactor()))
            evento.accept(gesto)
            return True
        evento.ignore()
        return False

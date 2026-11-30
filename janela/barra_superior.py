"""Barra superior: abrir, documento atual, desfazer/refazer, exportar e tema."""

from __future__ import annotations

import html
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QSizePolicy,
    QToolButton,
    QWidget,
)

from janela import temas
from recursos.icones import Icones


class BarraSuperior(QFrame):
    """Barra de ações principais da janela."""

    abrir_solicitado = Signal()
    exportar_solicitado = Signal()
    desfazer_solicitado = Signal()
    refazer_solicitado = Signal()
    recente_escolhido = Signal(str)
    abrir_pasta_solicitado = Signal()
    tema_alternado = Signal()
    atalhos_solicitado = Signal()
    sobre_solicitado = Signal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("barraSuperior")
        self.setFixedHeight(58)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 14, 8)
        layout.setSpacing(8)

        # -- identidade ---------------------------------------------------
        marca = QWidget(self)
        marca_layout = QHBoxLayout(marca)
        marca_layout.setContentsMargins(0, 0, 0, 0)
        marca_layout.setSpacing(8)
        logo = QLabel(marca)
        logo.setPixmap(Icones.pixmap("documento", 22, temas.tema().acento, 2.0))
        titulo = QLabel("Visualizador de PDF", marca)
        titulo.setObjectName("tituloApp")
        marca_layout.addWidget(logo)
        marca_layout.addWidget(titulo)
        layout.addWidget(marca)
        layout.addWidget(self._separador())

        # -- abrir --------------------------------------------------------
        grupo_abrir = QWidget(self)
        grupo_abrir.setObjectName("grupoAbrir")
        grupo_layout = QHBoxLayout(grupo_abrir)
        grupo_layout.setContentsMargins(0, 0, 0, 0)
        grupo_layout.setSpacing(0)

        self.botao_abrir = QToolButton(grupo_abrir)
        self.botao_abrir.setObjectName("botaoAbrir")
        self.botao_abrir.setText("Abrir PDF")
        self.botao_abrir.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.botao_abrir.setCursor(Qt.CursorShape.PointingHandCursor)
        self.botao_abrir.clicked.connect(self.abrir_solicitado.emit)
        self.botao_abrir.setToolTip("Abrir um PDF do computador (Ctrl + O)")

        self.botao_recentes = QToolButton(grupo_abrir)
        self.botao_recentes.setObjectName("botaoRecentes")
        self.botao_recentes.setText("▾")
        self.botao_recentes.setCursor(Qt.CursorShape.PointingHandCursor)
        self.botao_recentes.setToolTip("Documentos recentes")
        self.botao_recentes.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.botao_recentes.setFixedWidth(22)
        self.menu_recentes = QMenu(self.botao_recentes)
        self.botao_recentes.setMenu(self.menu_recentes)

        grupo_layout.addWidget(self.botao_abrir)
        grupo_layout.addWidget(self.botao_recentes)
        layout.addWidget(grupo_abrir)
        layout.addWidget(self._separador())

        # -- documento ----------------------------------------------------
        info = QWidget(self)
        info_layout = QHBoxLayout(info)
        info_layout.setContentsMargins(0, 0, 0, 0)
        info_layout.setSpacing(8)
        icone_doc = QLabel(info)
        icone_doc.setPixmap(Icones.pixmap("pasta", 20, temas.tema().texto_suave, 2.0))
        icone_doc.setFixedSize(22, 22)
        textos = QWidget(info)
        textos_layout = QHBoxLayout(textos)
        textos_layout.setContentsMargins(0, 0, 0, 0)
        textos_layout.setSpacing(0)
        # Um único rótulo com nome (negrito) + detalhes garante que os textos
        # fiquem alinhados pela base, sem recortes de altura.
        self.rotulo_nome = QLabel("Nenhum documento aberto", textos)
        self.rotulo_nome.setObjectName("documentoTitulo")
        self.rotulo_nome.setTextFormat(Qt.TextFormat.RichText)
        self.rotulo_nome.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        self.rotulo_nome.setSizePolicy(
            QSizePolicy.Policy.MinimumExpanding, QSizePolicy.Policy.Preferred
        )
        self._detalhe_texto = ""
        textos_layout.addWidget(self.rotulo_nome, 1)
        info_layout.addWidget(icone_doc, 0, Qt.AlignmentFlag.AlignVCenter)
        info_layout.addWidget(textos, 1)
        self._icone_doc = icone_doc
        info.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        layout.addWidget(info, 1)

        # -- estado de salvamento -----------------------------------------
        self.rotulo_salvo = QLabel(self)
        self.rotulo_salvo.setObjectName("estadoSalvamento")
        self.rotulo_salvo.setFixedHeight(22)
        self.rotulo_salvo.setMinimumWidth(178)
        self.rotulo_salvo.setProperty("estado", "salvo")
        self.rotulo_salvo.setText("•  Salvo automaticamente")
        layout.addWidget(self.rotulo_salvo)
        layout.addWidget(self._separador())

        # -- histórico ----------------------------------------------------
        self.botao_desfazer = self._criar_botao("desfazer", "Desfazer (Ctrl + Z)")
        self.botao_refazer = self._criar_botao("refazer", "Refazer (Ctrl + Y)")
        self.botao_desfazer.clicked.connect(self.desfazer_solicitado.emit)
        self.botao_refazer.clicked.connect(self.refazer_solicitado.emit)
        layout.addWidget(self.botao_desfazer)
        layout.addWidget(self.botao_refazer)

        # -- exportar -----------------------------------------------------
        self.botao_exportar = QToolButton(self)
        self.botao_exportar.setObjectName("botaoExportar")
        self.botao_exportar.setText("Exportar")
        self.botao_exportar.setIconSize(QSize(18, 18))
        self.botao_exportar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.botao_exportar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.botao_exportar.setToolTip("Exportar uma cópia do PDF com suas anotações")
        self.botao_exportar.clicked.connect(self.exportar_solicitado.emit)
        layout.addWidget(self.botao_exportar)

        # -- menu "mais" --------------------------------------------------
        self.botao_menu = QToolButton(self)
        self.botao_menu.setIconSize(QSize(18, 18))
        self.botao_menu.setFixedSize(32, 32)
        self.botao_menu.setCursor(Qt.CursorShape.PointingHandCursor)
        self.botao_menu.setToolTip("Mais opções")
        self.botao_menu.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.botao_menu.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        menu = QMenu(self.botao_menu)
        self.acao_tema = QAction("Alternar tema claro/escuro", self)
        self.acao_atalhos = QAction("Atalhos de teclado", self)
        self.acao_pasta = QAction("Abrir pasta de anotações", self)
        self.acao_sobre = QAction("Sobre o aplicativo", self)
        self.acao_tema.triggered.connect(self.tema_alternado.emit)
        self.acao_atalhos.triggered.connect(self.atalhos_solicitado.emit)
        self.acao_pasta.triggered.connect(self.abrir_pasta_solicitado.emit)
        self.acao_sobre.triggered.connect(self.sobre_solicitado.emit)
        menu.addAction(self.acao_tema)
        menu.addAction(self.acao_atalhos)
        menu.addSeparator()
        menu.addAction(self.acao_pasta)
        menu.addAction(self.acao_sobre)
        self.botao_menu.setMenu(menu)
        layout.addWidget(self.botao_menu)

        self.atualizar_tema()

    # ------------------------------------------------------------------

    def _separador(self) -> QFrame:
        linha = QFrame(self)
        linha.setObjectName("separador")
        linha.setFrameShape(QFrame.Shape.VLine)
        return linha

    def _criar_botao(self, icone: str, dica: str) -> QToolButton:
        botao = QToolButton(self)
        botao.setIconSize(QSize(19, 19))
        botao.setFixedSize(34, 34)
        botao.setCursor(Qt.CursorShape.PointingHandCursor)
        botao.setToolTip(dica)
        botao.setIcon(Icones.icone(icone, 19, temas.tema().texto))
        return botao

    # ------------------------------------------------------------------

    def atualizar_tema(self) -> None:
        cores = temas.tema()
        self.botao_abrir.setIcon(Icones.icone("abrir", 18, "#ffffff"))
        self.botao_exportar.setIcon(Icones.icone("exportar", 18, "#ffffff"))
        self.botao_desfazer.setIcon(Icones.icone("desfazer", 19, cores.texto))
        self.botao_refazer.setIcon(Icones.icone("refazer", 19, cores.texto))
        self.botao_menu.setIcon(Icones.icone("mais", 18, cores.texto))
        self.botao_menu.setText("")
        self._icone_doc.setPixmap(Icones.pixmap("pasta", 20, cores.texto_suave, 2.0))
        self._compor_titulo(
            getattr(self, "_nome_atual", "Nenhum documento aberto"),
            getattr(self, "_detalhe_texto", ""),
        )
        self.botao_recentes.setStyleSheet(
            f"QToolButton#botaoRecentes {{ background: {cores.acento};"
            f" border: 1px solid {cores.acento_forte}; border-left: none;"
            " border-top-right-radius: 8px; border-bottom-right-radius: 8px;"
            " border-top-left-radius: 0px; border-bottom-left-radius: 0px;"
            " color: #ffffff; padding: 0px; }"
            f"QToolButton#botaoRecentes:hover {{ background: {cores.acento_forte}; }}"
            f"QToolButton#botaoRecentes::menu-indicator {{ image: none; width: 0px; }}"
        )
        pass

    def _compor_titulo(self, nome: str, detalhe: str) -> None:
        cores = temas.tema()
        nome_seguro = html.escape(nome)
        if detalhe:
            self.rotulo_nome.setText(
                f'<span style="font-size:14px; font-weight:600; color:{cores.texto};">'
                f"{nome_seguro}</span>"
                f'<span style="font-size:12px; color:{cores.texto_suave};">'
                f"&nbsp;&nbsp;{html.escape(detalhe)}</span>"
            )
        else:
            self.rotulo_nome.setText(
                f'<span style="font-size:14px; font-weight:600; color:{cores.texto};">'
                f"{nome_seguro}</span>"
            )
        self.rotulo_nome.setToolTip(nome)

    def definir_documento(self, nome: str, detalhe: str = "") -> None:
        self._detalhe_texto = detalhe
        self._nome_atual = nome or "Nenhum documento aberto"
        self._compor_titulo(self._nome_atual, detalhe)
        self._atualizar_estado_botoes()

    def definir_detalhe(self, texto: str) -> None:
        self._detalhe_texto = texto
        self._compor_titulo(getattr(self, "_nome_atual", "Nenhum documento aberto"), texto)

    def definir_estado_historico(self, pode_desfazer: bool, pode_refazer: bool) -> None:
        self.botao_desfazer.setEnabled(pode_desfazer)
        self.botao_refazer.setEnabled(pode_refazer)

    def definir_estado_salvamento(self, texto: str, estado: str = "salvo") -> None:
        self.rotulo_salvo.setText(texto)
        self.rotulo_salvo.setProperty("estado", estado)
        estilo = self.rotulo_salvo.style()
        estilo.unpolish(self.rotulo_salvo)
        estilo.polish(self.rotulo_salvo)

    def definir_recentes(self, caminhos) -> None:
        menu = self.menu_recentes
        menu.clear()
        if not caminhos:
            acao = QAction("Nenhum documento recente", menu)
            acao.setEnabled(False)
            menu.addAction(acao)
            self.botao_recentes.setEnabled(False)
            return
        self.botao_recentes.setEnabled(True)
        for caminho in caminhos:
            nome = Path(caminho).name
            acao = QAction(nome, menu)
            acao.setToolTip(caminho)
            acao.triggered.connect(
                lambda _=False, c=caminho: self.recente_escolhido.emit(c)
            )
            menu.addAction(acao)

    def _atualizar_estado_botoes(self) -> None:
        tem_documento = getattr(self, "_nome_atual", "") not in ("", "Nenhum documento aberto")
        self.botao_exportar.setEnabled(tem_documento)

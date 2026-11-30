"""Temas visuais (claro e escuro) do aplicativo.

O QSS é gerado a partir de um modelo com tokens (``$nome``), o que mantém as
duas variantes consistentes sem duplicar texto.
"""

from __future__ import annotations

from dataclasses import dataclass
from string import Template

from PySide6.QtGui import QColor


@dataclass(frozen=True)
class CoresTema:
    nome: str
    janela: str
    barra: str
    painel: str
    painel_claro: str
    borda: str
    texto: str
    texto_suave: str
    acento: str
    acento_forte: str
    acento_suave: str
    canvas: str
    pagina: str
    sombra: str
    perigo: str
    sucesso: str


TEMA_ESCURO = CoresTema(
    nome="escuro",
    janela="#151920",
    barra="#1a1f28",
    painel="#202631",
    painel_claro="#29303c",
    borda="#333b48",
    texto="#e9eef7",
    texto_suave="#98a5b8",
    acento="#4d8dff",
    acento_forte="#3377f0",
    acento_suave="#2E4D8DFF",  # #AARRGGBB: acento a 18%,
    canvas="#10141a",
    pagina="#ffffff",
    sombra="#6E000000",  # #AARRGGBB: preto a 43%,
    perigo="#ff6b6b",
    sucesso="#48d597",
)

TEMA_CLARO = CoresTema(
    nome="claro",
    janela="#edf0f5",
    barra="#ffffff",
    painel="#f6f8fb",
    painel_claro="#e9edf4",
    borda="#d7dee9",
    texto="#1b2430",
    texto_suave="#5d6b80",
    acento="#2f6feb",
    acento_forte="#1f5ce0",
    acento_suave="#1F2F6FEB",  # #AARRGGBB: acento a 12%,
    canvas="#dde2ea",
    pagina="#ffffff",
    sombra="#37172133",  # #AARRGGBB: azul-escuro a 21%,
    perigo="#d93a3a",
    sucesso="#12935f",
)


TEMA_ATUAL: dict[str, CoresTema] = {"tema": TEMA_ESCURO}


def tema() -> CoresTema:
    return TEMA_ATUAL["tema"]


def definir_tema(nome: str) -> CoresTema:
    TEMA_ATUAL["tema"] = TEMA_CLARO if nome == "claro" else TEMA_ESCURO
    return TEMA_ATUAL["tema"]


_MODELO_QSS = Template(
    """
*{
    font-family: "Segoe UI Variable Text", "Segoe UI", "Inter", "Noto Sans", "DejaVu Sans", sans-serif;
    font-size: 13px;
    color: $texto;
}
QMainWindow, QWidget#raiz, QWidget#conteudoCentral {
    background: $janela;
}
QToolTip {
    background: $painel_claro;
    color: $texto;
    border: 1px solid $borda;
    border-radius: 6px;
    padding: 5px 8px;
}
QMenuBar {
    background: transparent;
    padding: 2px 6px;
    border: none;
}
QMenuBar::item {
    background: transparent;
    padding: 5px 9px;
    border-radius: 6px;
}
QMenuBar::item:selected { background: $painel_claro; }
QMenu {
    background: $painel;
    border: 1px solid $borda;
    border-radius: 10px;
    padding: 6px;
}
QMenu::item {
    padding: 7px 22px 7px 12px;
    border-radius: 6px;
}
QMenu::item:selected { background: $acento_suave; color: $texto; }
QMenu::item:disabled { color: $texto_suave; }
QMenu::separator {
    height: 1px;
    background: $borda;
    margin: 5px 8px;
}
QMenu::icon { padding-left: 8px; }

QFrame#barraSuperior, QFrame#barraFerramentas, QFrame#barraNavegacao {
    background: $barra;
    border: none;
}
QFrame#barraSuperior { border-bottom: 1px solid $borda; }
QFrame#barraFerramentas { border-bottom: 1px solid $borda; }
QFrame#barraNavegacao { border-top: 1px solid $borda; }

QFrame#separador {
    background: $borda;
    max-width: 1px;
    min-width: 1px;
    margin: 9px 4px;
}

QLabel { background: transparent; }
QLabel#tituloApp {
    font-size: 13px;
    font-weight: 600;
    color: $texto;
    padding-left: 2px;
}
QLabel#documentoTitulo { padding-left: 2px; }
QLabel#nomeDocumento {
    font-size: 14px;
    font-weight: 600;
}
QLabel#detalheDocumento {
    font-size: 12px;
    color: $texto_suave;
}
QLabel#rotuloGrupo {
    font-size: 11px;
    font-weight: 600;
    color: $texto_suave;
    letter-spacing: 0.4px;
}
QLabel#estadoSalvamento {
    font-size: 12px;
    color: $texto_suave;
    padding-right: 4px;
}
QLabel#estadoSalvamento[estado="salvo"] { color: $sucesso; }
QLabel#estadoSalvamento[estado="salvando"] { color: $acento; }
QLabel#estadoSalvamento[estado="erro"] { color: $perigo; }

QToolButton {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 5px;
    color: $texto;
}
QToolButton:hover { background: $painel_claro; }
QToolButton:pressed { background: $painel; }
QToolButton:checked {
    background: $acento_suave;
    border: 1px solid $acento;
}
QToolButton:disabled { color: $texto_suave; }
QToolButton[ferramenta="true"] {
    padding: 6px;
}
QToolButton#botaoExportar {
    background: $acento;
    border: 1px solid $acento_forte;
    border-radius: 8px;
    padding: 7px 14px;
    font-weight: 600;
    color: #ffffff;
}
QToolButton#botaoExportar:hover { background: $acento_forte; }
QToolButton#botaoExportar:disabled {
    background: $painel_claro;
    border-color: $borda;
    color: $texto_suave;
}
QToolButton#botaoAbrir {
    background: $acento;
    border: 1px solid $acento_forte;
    border-top-right-radius: 0px;
    border-bottom-right-radius: 0px;
    padding: 7px 12px;
    font-weight: 600;
    color: #ffffff;
}
QToolButton#botaoAbrir:hover { background: $acento_forte; }
QToolButton#botaoAbrir:disabled {
    background: $painel_claro;
    border-color: $borda;
    color: $texto_suave;
}
QToolButton#botaoTexto {
    background: transparent;
    border: 1px solid $borda;
    padding: 6px 10px;
    font-weight: 600;
}
QToolButton#botaoTexto:hover { background: $painel_claro; }
QToolButton#botaoTexto:checked { border-color: $acento; color: $acento; }
QToolButton::menu-indicator { image: none; }

QPushButton {
    background: $painel_claro;
    border: 1px solid $borda;
    border-radius: 8px;
    padding: 7px 16px;
    font-weight: 600;
}
QPushButton:hover { background: $painel; }
QPushButton:default {
    background: $acento;
    border-color: $acento_forte;
    color: #ffffff;
}
QPushButton:default:hover { background: $acento_forte; }

QLabel#valorDetalhe { color: $texto_suave; }
QLabel#textoAjuda { color: $texto_suave; font-size: 12px; }
QComboBox {
    background: $painel;
    border: 1px solid $borda;
    border-radius: 8px;
    padding: 4px 8px 4px 6px;
    min-height: 24px;
}
QComboBox:hover { border-color: $acento; }
QComboBox::drop-down { border: none; width: 18px; }
QComboBox::down-arrow { image: none; }
QComboBox QAbstractItemView {
    background: $painel;
    border: 1px solid $borda;
    border-radius: 8px;
    padding: 4px;
    selection-background-color: $acento_suave;
    selection-color: $texto;
    outline: none;
}
QSpinBox {
    background: $painel;
    border: 1px solid $borda;
    border-radius: 8px;
    padding: 4px 6px;
    min-height: 24px;
    selection-background-color: $acento;
}
QSpinBox:hover { border-color: $acento; }
QSpinBox::up-button, QSpinBox::down-button { width: 16px; border: none; background: transparent; }
QSpinBox::up-arrow {
    width: 0px; height: 0px;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-bottom: 5px solid $texto_suave;
}
QSpinBox::down-arrow {
    width: 0px; height: 0px;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid $texto_suave;
}

QLineEdit {
    background: $painel;
    border: 1px solid $borda;
    border-radius: 7px;
    padding: 2px 6px;
    selection-background-color: $acento;
    selection-color: #ffffff;
}
QLineEdit:focus { border-color: $acento; }
QLineEdit#campoPagina { font-weight: 600; }
QDialog { background: $janela; }
QLabel#rotuloDe { color: $texto_suave; }
QProgressDialog { background: $janela; }
QProgressBar {
    background: $painel;
    border: 1px solid $borda;
    border-radius: 7px;
    text-align: center;
    min-height: 16px;
}
QProgressBar::chunk { background: $acento; border-radius: 6px; }
QSlider::groove:horizontal {
    height: 4px;
    background: $borda;
    border-radius: 2px;
}
QSlider::sub-page:horizontal {
    background: $acento;
    border-radius: 2px;
}
QSlider::handle:horizontal {
    background: $texto;
    width: 14px;
    height: 14px;
    margin: -6px 0;
    border-radius: 7px;
}
QSlider::handle:horizontal:hover { background: $acento; }

QScrollBar:vertical {
    background: transparent;
    width: 13px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: $borda;
    min-height: 36px;
    border-radius: 5px;
}
QScrollBar::handle:vertical:hover { background: $texto_suave; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QScrollBar:horizontal {
    background: transparent;
    height: 13px;
    margin: 2px;
}
QScrollBar::handle:horizontal {
    background: $borda;
    min-width: 36px;
    border-radius: 5px;
}
QScrollBar::handle:horizontal:hover { background: $texto_suave; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0px; }
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background: transparent; }

QFrame#cartao {
    background: $painel;
    border: 1px solid $borda;
    border-radius: 14px;
}
QLabel#tituloDialogo { font-size: 18px; font-weight: 600; }
QLabel#textoDialogo { color: $texto_suave; font-size: 13px; }
QListWidget {
    background: $painel;
    border: 1px solid $borda;
    border-radius: 10px;
    padding: 6px;
    outline: none;
}
QListWidget::item {
    padding: 9px 10px;
    border-radius: 8px;
}
QListWidget::item:selected { background: $acento_suave; color: $texto; }
QListWidget::item:hover { background: $painel_claro; }
QCheckBox { spacing: 8px; }
QCheckBox::indicator {
    width: 16px; height: 16px;
    border-radius: 5px;
    border: 1px solid $borda;
    background: $painel;
}
QCheckBox::indicator:checked {
    background: $acento;
    border-color: $acento_forte;
}
"""
)


def com_alpha(cor_hex: str, alpha: float) -> QColor:
    """Cor a partir de '#RRGGBB' com transparência (0..1) usando QColor."""
    cor = QColor(cor_hex)
    cor.setAlphaF(max(0.0, min(1.0, alpha)))
    return cor


def folha_de_estilo(cores: CoresTema) -> str:
    return _MODELO_QSS.substitute(
        janela=cores.janela,
        barra=cores.barra,
        painel=cores.painel,
        painel_claro=cores.painel_claro,
        borda=cores.borda,
        texto=cores.texto,
        texto_suave=cores.texto_suave,
        acento=cores.acento,
        acento_forte=cores.acento_forte,
        acento_suave=cores.acento_suave,
        canvas=cores.canvas,
        pagina=cores.pagina,
        sombra=cores.sombra,
        perigo=cores.perigo,
        sucesso=cores.sucesso,
    )

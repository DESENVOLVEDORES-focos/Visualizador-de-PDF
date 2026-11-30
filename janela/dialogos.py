"""Diálogos do aplicativo (atalhos, sobre, exportação e confirmações)."""

from __future__ import annotations

from typing import List, Optional, Tuple

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from recursos.constantes import DESCRICAO, NOME_APP, VERSAO
from recursos.icones import Icones
from janela import temas


def _titulo(texto: str) -> QLabel:
    rotulo = QLabel(texto)
    rotulo.setObjectName("tituloDialogo")
    return rotulo


def _texto(texto: str) -> QLabel:
    rotulo = QLabel(texto)
    rotulo.setObjectName("textoDialogo")
    rotulo.setWordWrap(True)
    return rotulo


class DialogoAtalhos(QDialog):
    """Tabela de atalhos de teclado."""

    ATALHOS: List[Tuple[str, str]] = [
        ("Ctrl + O", "Abrir um PDF"),
        ("Ctrl + S", "Salvar anotações agora"),
        ("Ctrl + Z", "Desfazer"),
        ("Ctrl + Y  /  Ctrl + Shift + Z", "Refazer"),
        ("Ctrl + E", "Exportar PDF respondido"),
        ("P", "Caneta"),
        ("M", "Marca-texto"),
        ("B", "Borracha"),
        ("H", "Mover a página (mão)"),
        ("Ctrl + +  /  Ctrl + −", "Aumentar / diminuir zoom"),
        ("Ctrl + 0", "Ajustar à largura"),
        ("Ctrl + Shift + T", "Alternar tema claro / escuro"),
        ("Ctrl + Rodinha do mouse", "Zoom mantendo o centro da página"),
        ("Page Down  /  Page Up", "Próxima / página anterior"),
        ("Home  /  End", "Primeira / última página"),
        ("Espaço (segurar)", "Arrastar a página temporariamente"),
        ("Esc", "Sair do campo de página"),
    ]

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Atalhos de teclado")
        self.setMinimumWidth(460)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(12)
        layout.addWidget(_titulo("Atalhos de teclado"))
        layout.addWidget(
            _texto("Acelere o uso das ferramentas com o teclado. O foco de digitação "
                   "fica no campo de página; pressione Esc para devolvê-lo ao documento.")
        )
        caixa = QFrame(self)
        caixa.setObjectName("cartao")
        grade = QGridLayout(caixa)
        grade.setContentsMargins(16, 12, 16, 12)
        grade.setHorizontalSpacing(18)
        grade.setVerticalSpacing(6)
        fonte = QFont()
        fonte.setFamilies(["Consolas", "Cascadia Mono", "DejaVu Sans Mono", "monospace"])
        for linha, (atalho, descricao) in enumerate(self.ATALHOS):
            chave = QLabel(atalho, caixa)
            chave.setFont(fonte)
            chave.setStyleSheet(
                f"background: {temas.tema().painel_claro}; border-radius: 5px;"
                f" padding: 2px 7px; color: {temas.tema().texto};"
            )
            grade.addWidget(chave, linha, 0, Qt.AlignmentFlag.AlignLeft)
            grade.addWidget(QLabel(descricao, caixa), linha, 1)
        grade.setColumnStretch(2, 1)
        layout.addWidget(caixa)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, parent=self)
        botoes.button(QDialogButtonBox.StandardButton.Close).setText("Fechar")
        botoes.rejected.connect(self.reject)
        layout.addWidget(botoes)


class DialogoSobre(QDialog):
    """Informações sobre o aplicativo."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Sobre o {NOME_APP}")
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 24, 26, 18)
        layout.setSpacing(10)
        logo = QLabel(self)
        logo.setPixmap(Icones.pixmap("documento", 40, temas.tema().acento, 2.0))
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(logo)
        titulo = _titulo(NOME_APP)
        titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(titulo)
        versao = _texto(f"Versão {VERSAO}")
        versao.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(versao)
        layout.addSpacing(4)
        descricao = _texto(
            DESCRICAO + "\n\n"
            "Com a caneta você pode fazer cálculos, circular alternativas e escrever "
            "anotações; o marca-texto destaca trechos importantes e a borracha apaga "
            "apenas o que você escreveu.\n\n"
            "Tudo é salvo automaticamente em uma pasta de dados do seu usuário. "
            "O PDF original nunca é alterado — para levar suas respostas com você, "
            "use “Exportar”."
        )
        descricao.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(descricao)
        layout.addSpacing(6)
        tecnologia = _texto("Desenvolvido com Python, PySide6 (Qt 6) e PyMuPDF.")
        tecnologia.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(tecnologia)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, parent=self)
        botoes.button(QDialogButtonBox.StandardButton.Close).setText("Fechar")
        botoes.rejected.connect(self.reject)
        layout.addWidget(botoes)


class DialogoExportacao(QDialog):
    """Confirmação com opções antes de exportar o PDF respondido."""

    exportar_confirmado = Signal(str, bool)

    def __init__(
        self,
        caminho_original: str,
        destino_sugerido: str,
        total_anotacoes: int,
        pagina_protegida: bool = False,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Exportar PDF respondido")
        self.setMinimumWidth(520)
        self._destino = destino_sugerido
        self._pagina_protegida = pagina_protegida

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 18)
        layout.setSpacing(12)
        layout.addWidget(_titulo("Exportar PDF respondido"))
        layout.addWidget(
            _texto(
                "Uma cópia do PDF será criada com todas as suas anotações incorporadas. "
                "O arquivo original permanece intacto."
            )
        )

        cartao = QFrame(self)
        cartao.setObjectName("cartao")
        cartao_layout = QVBoxLayout(cartao)
        cartao_layout.setContentsMargins(16, 14, 16, 14)
        cartao_layout.setSpacing(8)

        grade = QGridLayout()
        grade.setVerticalSpacing(7)
        grade.setHorizontalSpacing(14)
        rotulo_origem = QLabel("Original")
        rotulo_origem.setObjectName("rotuloGrupo")
        valor_origem = QLabel(caminho_original)
        valor_origem.setWordWrap(True)
        valor_origem.setStyleSheet(f"color: {temas.tema().texto_suave};")
        rotulo_destino = QLabel("Salvar como")
        rotulo_destino.setObjectName("rotuloGrupo")
        self._valor_destino = QLabel(destino_sugerido)
        self._valor_destino.setWordWrap(True)
        rotulo_anotacoes = QLabel("Anotações")
        rotulo_anotacoes.setObjectName("rotuloGrupo")
        valor_anotacoes = QLabel(
            f"{total_anotacoes} traço(s) em {max(1, 1)} documento"
            if total_anotacoes
            else "Nenhuma anotação neste documento"
        )
        grade.addWidget(rotulo_origem, 0, 0, Qt.AlignmentFlag.AlignTop)
        grade.addWidget(valor_origem, 0, 1)
        grade.addWidget(rotulo_destino, 1, 0, Qt.AlignmentFlag.AlignTop)
        grade.addWidget(self._valor_destino, 1, 1)
        grade.addWidget(rotulo_anotacoes, 2, 0, Qt.AlignmentFlag.AlignTop)
        grade.addWidget(valor_anotacoes, 2, 1)
        grade.setColumnStretch(1, 1)
        cartao_layout.addLayout(grade)

        linha = QHBoxLayout()
        self.botao_escolher = QPushButton("Alterar local…")
        self.botao_escolher.clicked.connect(self._escolher_local)
        linha.addWidget(self.botao_escolher)
        linha.addStretch(1)
        cartao_layout.addLayout(linha)
        layout.addWidget(cartao)

        if pagina_protegida:
            aviso = _texto(
                "Atenção: este PDF está protegido por senha e não poderá ser exportado."
            )
            aviso.setStyleSheet(f"color: {temas.tema().perigo};")
            layout.addWidget(aviso)

        linha_botoes = QHBoxLayout()
        linha_botoes.addStretch(1)
        cancelar = QPushButton("Cancelar")
        cancelar.clicked.connect(self.reject)
        exportar = QPushButton("Exportar PDF")
        exportar.setDefault(True)
        exportar.setEnabled(not pagina_protegida)
        exportar.clicked.connect(self._confirmar)
        linha_botoes.addWidget(cancelar)
        linha_botoes.addWidget(exportar)
        layout.addLayout(linha_botoes)

    def _escolher_local(self) -> None:
        from PySide6.QtWidgets import QFileDialog

        arquivo, _ = QFileDialog.getSaveFileName(
            self,
            "Salvar PDF respondido como",
            self._destino,
            "Documentos PDF (*.pdf)",
        )
        if arquivo:
            if not arquivo.lower().endswith(".pdf"):
                arquivo += ".pdf"
            self._destino = arquivo
            self._valor_destino.setText(arquivo)

    def _confirmar(self) -> None:
        self.exportar_confirmado.emit(self._destino, True)
        self.accept()


class DialogoConfirmacao(QDialog):
    """Confirmação simples (usada ao abrir outro documento sem salvar)."""

    def __init__(
        self,
        titulo: str,
        mensagem: str,
        texto_confirmar: str = "Confirmar",
        texto_cancelar: str = "Cancelar",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(titulo)
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 18)
        layout.setSpacing(12)
        layout.addWidget(_titulo(titulo))
        layout.addWidget(_texto(mensagem))
        layout.addStretch(1)
        linha = QHBoxLayout()
        linha.addStretch(1)
        cancelar = QPushButton(texto_cancelar)
        cancelar.clicked.connect(self.reject)
        confirmar = QPushButton(texto_confirmar)
        confirmar.setDefault(True)
        confirmar.clicked.connect(self.accept)
        linha.addWidget(cancelar)
        linha.addWidget(confirmar)
        layout.addLayout(linha)

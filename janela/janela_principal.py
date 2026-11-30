"""Janela principal: conecta as barras, a tela do PDF e o armazenamento."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (
    QCloseEvent,
    QDesktopServices,
    QDragEnterEvent,
    QDragLeaveEvent,
    QDropEvent,
    QIcon,
    QKeySequence,
    QShortcut,
)
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QMainWindow,
    QMessageBox,
    QProgressDialog,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from anotacoes.armazenamento import ArmazenamentoAnotacoes, diretorio_anotacoes
from anotacoes.historico_acoes import HistoricoAcoes
from anotacoes.modelos import DocumentoAnotado
from ferramentas.estado import EstadoFerramentas
from ferramentas.tela_pdf import TelaPdf
from janela import temas
from janela.barra_ferramentas import BarraFerramentas
from janela.barra_superior import BarraSuperior
from janela.dialogos import DialogoAtalhos, DialogoExportacao, DialogoSobre
from janela.navegacao import BarraNavegacao
from pdf.exportador import ExportacaoAssincrona, nome_sugerido_exportacao
from pdf.leitor_pdf import ErroPdf, LeitorPdf
from pdf.renderizador import Renderizador
from recursos.icones import Icones

TITULO_BASE = "Visualizador de PDF"


class JanelaPrincipal(QMainWindow):
    """Casca do aplicativo: barras + tela + persistência."""

    arquivos_recebidos = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(TITULO_BASE)
        self.setMinimumSize(1120, 700)
        self.resize(1380, 900)
        self.setAcceptDrops(True)

        self.leitor = LeitorPdf()
        self.armazenamento = ArmazenamentoAnotacoes()
        self.estado_ferramentas = EstadoFerramentas()
        self.historico = HistoricoAcoes()
        self.documento: Optional[DocumentoAnotado] = None
        self._caminho_atual: Optional[str] = None
        self._exportando = False

        self._construir_interface()
        self._construir_atalhos()

        self.renderizador = Renderizador(self)
        self.tela.definir_renderizador(self.renderizador)
        self.renderizador.iniciar()

        self.historico.ao_mudar = self._atualizar_estado_historico

        self._timer_salvar = QTimer(self)
        self._timer_salvar.setSingleShot(True)
        self._timer_salvar.setInterval(700)
        self._timer_salvar.timeout.connect(self.salvar_anotacoes)
        self._timer_periodico = QTimer(self)
        self._timer_periodico.setInterval(20000)
        self._timer_periodico.timeout.connect(self._salvamento_periodico)
        self._timer_periodico.start()

        self.tela.documento_alterado.connect(self._agendar_salvamento)
        self.tela.zoom_mudou.connect(self._ao_zoom_mudou)
        self.tela.pagina_atual_mudou.connect(self._ao_pagina_mudou)

        self._atualizar_recentes()
        self._atualizar_estado_historico()
        self._aplicar_tema()
        self.barra_navegacao.definir_status(
            "Pronto para abrir um PDF  ·  Ctrl+O ou arraste um arquivo"
        )
        self.barra_superior.definir_estado_salvamento("•  Anotações salvas", "salvo")

    # ------------------------------------------------------------------
    # construção
    # ------------------------------------------------------------------

    def _construir_interface(self) -> None:
        raiz = QWidget(self)
        raiz.setObjectName("raiz")
        layout = QVBoxLayout(raiz)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.barra_superior = BarraSuperior(raiz)
        layout.addWidget(self.barra_superior)

        self.barra_ferramentas = BarraFerramentas(self.estado_ferramentas, raiz)
        layout.addWidget(self.barra_ferramentas)

        self.tela = TelaPdf(raiz)
        self.tela.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout.addWidget(self.tela, 1)

        self.barra_navegacao = BarraNavegacao(raiz)
        layout.addWidget(self.barra_navegacao)
        self.setCentralWidget(raiz)

        # ligações
        self.barra_superior.abrir_solicitado.connect(self.abrir_pdf)
        self.barra_superior.exportar_solicitado.connect(self.exportar_pdf)
        self.barra_superior.desfazer_solicitado.connect(self.desfazer)
        self.barra_superior.refazer_solicitado.connect(self.refazer)
        self.barra_superior.recente_escolhido.connect(self.abrir_caminho)
        self.barra_superior.abrir_pasta_solicitado.connect(self.abrir_pasta_anotacoes)
        self.barra_superior.tema_alternado.connect(self.alternar_tema)
        self.barra_superior.atalhos_solicitado.connect(self.mostrar_atalhos)
        self.barra_superior.sobre_solicitado.connect(self.mostrar_sobre)

        self.barra_ferramentas.ferramenta_escolhida.connect(self._ao_ferramenta_escolhida)
        self.barra_ferramentas.zoom_mais.connect(lambda: self.tela.ampliar())
        self.barra_ferramentas.zoom_menos.connect(lambda: self.tela.reduzir())
        self.barra_ferramentas.ajustar_largura.connect(self.tela.ajustar_largura)

        self.barra_navegacao.pagina_anterior.connect(self.tela.pagina_anterior)
        self.barra_navegacao.proxima_pagina.connect(self.tela.proxima_pagina)
        self.barra_navegacao.primeira_pagina.connect(self.tela.primeira_pagina)
        self.barra_navegacao.ultima_pagina.connect(self.tela.ultima_pagina)
        self.barra_navegacao.ir_para_pagina.connect(self._ir_para_pagina)
        self.barra_navegacao.zoom_mais.connect(lambda: self.tela.ampliar())
        self.barra_navegacao.zoom_menos.connect(lambda: self.tela.reduzir())
        self.barra_navegacao.ajustar_largura.connect(self.tela.ajustar_largura)

        self.tela.definir_ferramentas(self.estado_ferramentas)
        self.tela.definir_historico(self.historico)

    def _construir_atalhos(self) -> None:
        def atalho(sequencia: str, funcao):
            atalho_qt = QShortcut(QKeySequence(sequencia), self)
            atalho_qt.setContext(Qt.ShortcutContext.WindowShortcut)
            atalho_qt.activated.connect(funcao)
            return atalho_qt

        atalho("Ctrl+O", self.abrir_pdf)
        atalho("Ctrl+S", self.salvar_anotacoes)
        atalho("Ctrl+Shift+S", self.exportar_pdf)
        atalho("Ctrl+E", self.exportar_pdf)
        atalho("Ctrl+Z", self.desfazer)
        atalho("Ctrl+Y", self.refazer)
        atalho("Ctrl+Shift+Z", self.refazer)
        atalho("Ctrl++", lambda: self.tela.ampliar())
        atalho("Ctrl+=", lambda: self.tela.ampliar())
        atalho("Ctrl+-", lambda: self.tela.reduzir())
        atalho("Ctrl+0", self.tela.ajustar_largura)
        atalho("Ctrl+Shift+T", self.alternar_tema)
        atalho("PgDown", self._proxima_pagina_seguro)
        atalho("PgUp", self._anterior_pagina_seguro)
        atalho("Home", self._primeira_pagina_seguro)
        atalho("End", self._ultima_pagina_seguro)
        atalho("F1", self.mostrar_atalhos)
        self._atalhos_ferramentas = {
            "P": atalho("P", lambda: self._escolher_ferramenta("caneta")),
            "M": atalho("M", lambda: self._escolher_ferramenta("marca_texto")),
            "B": atalho("B", lambda: self._escolher_ferramenta("borracha")),
            "H": atalho("H", lambda: self._escolher_ferramenta("mao")),
        }

    # ------------------------------------------------------------------
    # tema
    # ------------------------------------------------------------------

    def _aplicar_tema(self) -> None:
        QApplication.instance().setStyleSheet(temas.folha_de_estilo(temas.tema()))
        Icones.apagar_cache()
        self.barra_superior.atualizar_tema()
        self.barra_ferramentas.atualizar_tema()
        self.barra_navegacao.atualizar_tema()
        self.tela.atualizar_tema()
        self.setWindowIcon(self._icone_janela())
        self.tela._atualizar_cursor()
        self.tela.update()

    def _icone_janela(self) -> QIcon:
        cores = temas.tema()
        return Icones.icone("documento", 64, cores.acento)

    def alternar_tema(self) -> None:
        novo = "claro" if temas.tema().nome == "escuro" else "escuro"
        temas.definir_tema(novo)
        self._aplicar_tema()
        self.barra_navegacao.definir_status(
            f"Tema {'claro' if novo == 'claro' else 'escuro'} aplicado"
        )

    # ------------------------------------------------------------------
    # documentos
    # ------------------------------------------------------------------

    def abrir_pdf(self) -> None:
        if not self._confirmar_troca_documento():
            return
        caminho, _ = QFileDialog.getOpenFileName(
            self,
            "Abrir PDF",
            self._pasta_inicial(),
            "Documentos PDF (*.pdf);;Todos os arquivos (*.*)",
        )
        if caminho:
            self.abrir_caminho(caminho)

    def abrir_caminho(self, caminho: str) -> None:
        if not self._confirmar_troca_documento():
            return
        caminho = os.path.abspath(caminho)
        if self._caminho_atual and os.path.normcase(self._caminho_atual) == os.path.normcase(caminho):
            self.barra_navegacao.definir_status("Este documento já está aberto.")
            return
        try:
            self.leitor.abrir(caminho)
        except ErroPdf as erro:
            QMessageBox.warning(self, "Não foi possível abrir o PDF", str(erro))
            return
        except Exception as erro:  # pragma: no cover - defensivo
            QMessageBox.critical(
                self,
                "Erro inesperado",
                f"Não foi possível abrir o documento.\n\nDetalhes: {erro}",
            )
            return

        self._caminho_atual = caminho
        self.documento = self.armazenamento.carregar(caminho)
        self.armazenamento.registrar_recente(caminho)
        self._atualizar_recentes()

        rolagem = self.documento.rolagem.get(0, 0.0) if self.documento else 0.0
        self.tela.abrir_documento(self.leitor, self.documento, rolagem)
        self.historico.limpar()
        self.barra_navegacao.definir_total(self.leitor.total_paginas)
        self.barra_navegacao.definir_pagina(0)
        self.barra_navegacao.definir_zoom(self.tela.zoom_percentual())
        self.barra_ferramentas.definir_zoom(self.tela.zoom_percentual())
        nome = os.path.basename(caminho)
        detalhe = (
            f"{self.leitor.total_paginas} página(s)  ·  "
            f"{self.documento.total_tracos()} anotação(ões)"
        )
        self.barra_superior.definir_documento(nome, detalhe)
        self.setWindowTitle(f"{nome} — {TITULO_BASE}")
        if self.documento and not self.documento.vazio:
            self.barra_navegacao.definir_status(
                f"{self.documento.total_tracos()} anotação(ões) restaurada(s). Continue de onde parou."
            )
            self.barra_superior.definir_estado_salvamento("•  Anotações restauradas", "salvo")
        else:
            self.barra_navegacao.definir_status(
                "Documento aberto. Caneta (P) · Marca-texto (M) · Borracha (B) · Mover (H)"
            )
            self.barra_superior.definir_estado_salvamento("•  Salvo automaticamente", "salvo")
        self._atualizar_estado_historico()
        self.barra_superior.botao_exportar.setEnabled(True)

    def _pasta_inicial(self) -> str:
        if self._caminho_atual:
            return os.path.dirname(self._caminho_atual)
        recentes = self.armazenamento.recentes(1)
        if recentes:
            return os.path.dirname(recentes[0])
        return str(Path.home())

    def _confirmar_troca_documento(self) -> bool:
        if self._caminho_atual is None:
            return True
        self.salvar_anotacoes(silencioso=True)
        return True

    def _ao_pagina_mudou(self, indice: int) -> None:
        self.barra_navegacao.definir_pagina(indice)

    def _ir_para_pagina(self, numero: int) -> None:
        if not self.leitor.aberto:
            return
        indice = max(0, min(self.leitor.total_paginas - 1, numero - 1))
        self.tela.ir_para_pagina(indice)
        self.barra_navegacao.definir_pagina(indice)

    def _proxima_pagina_seguro(self) -> None:
        if not self._campo_tem_foco():
            self.tela.proxima_pagina()

    def _anterior_pagina_seguro(self) -> None:
        if not self._campo_tem_foco():
            self.tela.pagina_anterior()

    def _primeira_pagina_seguro(self) -> None:
        if not self._campo_tem_foco():
            self.tela.primeira_pagina()

    def _ultima_pagina_seguro(self) -> None:
        if not self._campo_tem_foco():
            self.tela.ultima_pagina()

    def _campo_tem_foco(self) -> bool:
        foco = QApplication.focusWidget()
        return bool(foco is not None and foco.metaObject().className() in ("QLineEdit", "QSpinBox"))

    # ------------------------------------------------------------------
    # ferramentas
    # ------------------------------------------------------------------

    def _escolher_ferramenta(self, identificador: str) -> None:
        if not self._campo_tem_foco():
            self.estado_ferramentas.definir_ferramenta(identificador)

    def _ao_ferramenta_escolhida(self, identificador: str) -> None:
        self.tela._atualizar_cursor()
        definicao = self.estado_ferramentas.definicao()
        self.barra_navegacao.definir_status(definicao.dica)

    def _ao_zoom_mudou(self, zoom: float) -> None:
        percentual = int(round(zoom * 100))
        self.barra_ferramentas.definir_zoom(percentual)
        self.barra_navegacao.definir_zoom(percentual)

    # ------------------------------------------------------------------
    # histórico
    # ------------------------------------------------------------------

    def _atualizar_estado_historico(self) -> None:
        self.barra_superior.definir_estado_historico(
            self.historico.pode_desfazer, self.historico.pode_refazer
        )

    def desfazer(self) -> None:
        if self._campo_tem_foco():
            return
        if self.tela.desfazer():
            self._agendar_salvamento()
            self.barra_navegacao.definir_status("Ação desfeita")
        else:
            self.barra_navegacao.definir_status("Nada para desfazer")

    def refazer(self) -> None:
        if self._campo_tem_foco():
            return
        if self.tela.refazer():
            self._agendar_salvamento()
            self.barra_navegacao.definir_status("Ação refeita")
        else:
            self.barra_navegacao.definir_status("Nada para refazer")

    # ------------------------------------------------------------------
    # salvamento
    # ------------------------------------------------------------------

    def _agendar_salvamento(self) -> None:
        self.barra_superior.definir_estado_salvamento("•  Salvando…", "salvando")
        self._timer_salvar.start()
        if self.documento is not None and self.leitor.aberto:
            self.barra_superior.definir_detalhe(
                f"{self.leitor.total_paginas} página(s)  ·  "
                f"{self.documento.total_tracos()} anotação(ões)"
            )

    def _salvamento_periodico(self) -> None:
        if self._timer_salvar.isActive():
            self.salvar_anotacoes(silencioso=True)

    def salvar_anotacoes(self, silencioso: bool = False) -> None:
        self._timer_salvar.stop()
        if self.documento is None or not self._caminho_atual:
            return
        self.documento.caminho = self._caminho_atual
        self.documento.rolagem[0] = self.tela.fracao_rolagem()
        try:
            self.armazenamento.salvar(self.documento)
        except OSError as erro:
            self.barra_superior.definir_estado_salvamento("•  Falha ao salvar", "erro")
            if not silencioso:
                QMessageBox.warning(
                    self,
                    "Não foi possível salvar",
                    "Suas anotações não puderam ser gravadas no disco.\n\n"
                    f"Detalhes: {erro}",
                )
            return
        self.barra_superior.definir_estado_salvamento("•  Anotações salvas", "salvo")

    # ------------------------------------------------------------------
    # exportação
    # ------------------------------------------------------------------

    def exportar_pdf(self) -> None:
        if self._exportando:
            return
        if self.documento is None or not self._caminho_atual or not self.leitor.aberto:
            QMessageBox.information(
                self, "Nenhum documento", "Abra um PDF antes de exportar."
            )
            return
        if self.documento.vazio:
            resposta = QMessageBox.question(
                self,
                "Sem anotações",
                "Este documento ainda não possui anotações.\n"
                "Deseja exportar uma cópia sem alterações mesmo assim?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if resposta != QMessageBox.StandardButton.Yes:
                return
        self.salvar_anotacoes(silencioso=True)
        protegido = bool(getattr(self.leitor, "_documento", None) and self.leitor._documento.needs_pass)
        destino = nome_sugerido_exportacao(self._caminho_atual)
        dialogo = DialogoExportacao(
            self._caminho_atual,
            destino,
            self.documento.total_tracos(),
            pagina_protegida=protegido,
            parent=self,
        )
        dialogo.exportar_confirmado.connect(
            lambda caminho, _=True: self._executar_exportacao(caminho)
        )
        dialogo.exec()

    def _executar_exportacao(self, destino: str) -> None:
        """Exporta em segundo plano; a interface continua responsiva."""
        if self.documento is None or not self._caminho_atual:
            return
        self._exportando = True
        self.salvar_anotacoes(silencioso=True)
        self._progresso = QProgressDialog(
            "Gerando o PDF com suas anotações…",
            None,
            0,
            max(1, self.leitor.total_paginas),
            self,
        )
        self._progresso.setWindowTitle("Exportando PDF")
        self._progresso.setWindowModality(Qt.WindowModality.WindowModal)
        self._progresso.setMinimumDuration(0)
        self._progresso.setCancelButton(None)
        self._progresso.setValue(0)
        self._progresso.show()
        self._tarefa_exportacao = ExportacaoAssincrona(
            self._caminho_atual, self.documento, destino
        )
        self._tarefa_exportacao.progresso.connect(self._ao_progresso_exportacao)
        self._tarefa_exportacao.concluida.connect(self._ao_exportacao_concluida)
        self._tarefa_exportacao.erro.connect(self._ao_exportacao_erro)
        self._tarefa_exportacao.start()

    def _ao_progresso_exportacao(self, feito: int, _total: int) -> None:
        progresso = getattr(self, "_progresso", None)
        if progresso is not None:
            progresso.setValue(feito)

    def _fechar_progresso(self) -> None:
        progresso = getattr(self, "_progresso", None)
        if progresso is not None:
            progresso.close()
            self._progresso = None
        self._exportando = False

    def _ao_exportacao_erro(self, mensagem: str) -> None:
        self._fechar_progresso()
        QMessageBox.warning(self, "Não foi possível exportar", mensagem)

    def _ao_exportacao_concluida(self, total: int, destino: str) -> None:
        self._fechar_progresso()
        self.barra_navegacao.definir_status(
            f"PDF exportado com {total} anotação(ões): {os.path.basename(destino)}"
        )
        caixa = QMessageBox(self)
        caixa.setWindowTitle("PDF exportado")
        caixa.setIcon(QMessageBox.Icon.Information)
        caixa.setText("O PDF respondido foi criado com sucesso.")
        caixa.setInformativeText(destino)
        botao_abrir = caixa.addButton("Abrir pasta", QMessageBox.ButtonRole.AcceptRole)
        caixa.addButton("Fechar", QMessageBox.ButtonRole.RejectRole)
        caixa.exec()
        if caixa.clickedButton() is botao_abrir:
            self._revelar_arquivo(destino)

    def _revelar_arquivo(self, caminho: str) -> None:
        pasta = os.path.dirname(caminho)
        try:
            if sys.platform.startswith("win"):
                subprocess.run(["explorer", "/select,", os.path.normpath(caminho)], check=False)
            elif sys.platform == "darwin":
                subprocess.run(["open", "-R", caminho], check=False)
            else:
                QDesktopServices.openUrl(QUrl.fromLocalFile(pasta))
        except Exception:  # pragma: no cover - ambiente sem gerenciador de arquivos
            QDesktopServices.openUrl(QUrl.fromLocalFile(pasta))

    def abrir_pasta_anotacoes(self) -> None:
        pasta = diretorio_anotacoes()
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(pasta)))
        self.barra_navegacao.definir_status(f"Anotações guardadas em: {pasta}")

    # ------------------------------------------------------------------
    # diálogos
    # ------------------------------------------------------------------

    def mostrar_atalhos(self) -> None:
        DialogoAtalhos(self).exec()

    def mostrar_sobre(self) -> None:
        DialogoSobre(self).exec()

    def _atualizar_recentes(self) -> None:
        self.barra_superior.definir_recentes(self.armazenamento.recentes())

    # ------------------------------------------------------------------
    # arrastar e soltar
    # ------------------------------------------------------------------

    def dragEnterEvent(self, evento: QDragEnterEvent) -> None:  # noqa: N802
        if evento.mimeData().hasUrls():
            for url in evento.mimeData().urls():
                if url.isLocalFile() and url.toLocalFile().lower().endswith(".pdf"):
                    evento.acceptProposedAction()
                    return
        evento.ignore()

    def dragMoveEvent(self, evento) -> None:  # noqa: N802
        if evento.mimeData().hasUrls():
            evento.acceptProposedAction()

    def dragLeaveEvent(self, evento: QDragLeaveEvent) -> None:  # noqa: N802
        evento.accept()

    def dropEvent(self, evento: QDropEvent) -> None:  # noqa: N802
        for url in evento.mimeData().urls():
            if url.isLocalFile() and url.toLocalFile().lower().endswith(".pdf"):
                evento.acceptProposedAction()
                self.abrir_caminho(url.toLocalFile())
                return
        evento.ignore()

    # ------------------------------------------------------------------
    # fechamento
    # ------------------------------------------------------------------

    def closeEvent(self, evento: QCloseEvent) -> None:  # noqa: N802
        self.salvar_anotacoes(silencioso=True)
        tarefa = getattr(self, "_tarefa_exportacao", None)
        if tarefa is not None and tarefa.tarefa.isRunning():
            tarefa.tarefa.wait(5000)
        try:
            self.renderizador.encerrar()
        except Exception:  # pragma: no cover
            pass
        self.leitor.fechar()
        evento.accept()

"""Ponto de entrada do Visualizador de PDF.

Uso:
    python main.py            # abre a interface
    python main.py prova.pdf  # abre já com um documento
"""

from __future__ import annotations

import os
import sys


def _configurar_ambiente() -> None:
    """Ajustes de ambiente antes de criar o QApplication."""
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
    if sys.platform.startswith("win"):
        # Ícone correto na barra de tarefas do Windows.
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "VisualizadorDePDF.App"
            )
        except Exception:
            pass


def main(argv: list[str] | None = None) -> int:
    _configurar_ambiente()
    argv = list(sys.argv if argv is None else argv)

    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont, QGuiApplication
    from PySide6.QtWidgets import QApplication

    from janela import temas
    from janela.janela_principal import JanelaPrincipal
    from recursos.constantes import NOME_APP, NOME_ORGANIZACAO, VERSAO

    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(argv)
    app.setApplicationName(NOME_APP)
    app.setApplicationDisplayName(NOME_APP)
    app.setApplicationVersion(VERSAO)
    app.setOrganizationName(NOME_ORGANIZACAO)
    app.setStyle("Fusion")

    # Primeira família disponível na máquina (Windows: Segoe UI; Linux: Noto/DejaVu).
    disponiveis = set(QApplication.font().families())
    fonte = QFont()
    for familia in ("Segoe UI Variable Text", "Segoe UI", "Inter", "Noto Sans", "DejaVu Sans"):
        if familia in disponiveis:
            fonte.setFamily(familia)
            break
    fonte.setPointSizeF(9.5)
    app.setFont(fonte)
    app.setStyleSheet(temas.folha_de_estilo(temas.tema()))

    janela = JanelaPrincipal()
    janela.show()

    # Abre um PDF passado por linha de comando (ou associado no Windows).
    caminhos = [a for a in argv[1:] if a.lower().endswith(".pdf") and os.path.isfile(a)]
    if caminhos:
        from PySide6.QtCore import QTimer

        QTimer.singleShot(120, lambda: janela.abrir_caminho(caminhos[0]))

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

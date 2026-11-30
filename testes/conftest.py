"""Configuração dos testes: Qt sem tela e dados em pasta temporária."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

# A suíte roda sem servidor gráfico (offscreen) e com dados descartáveis.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_PASTA_DADOS = tempfile.mkdtemp(prefix="visualizador-pdf-testes-")
os.environ["VISUALIZADOR_PDF_DADOS"] = _PASTA_DADOS


@pytest.fixture(scope="session")
def app():
    import gc

    from PySide6.QtWidgets import QApplication

    aplicacao = QApplication.instance() or QApplication([])
    aplicacao.setStyle("Fusion")
    yield aplicacao
    # Ordem de encerramento: esvazia o Qt, coleta o lixo *com* a aplicação
    # ainda viva e só então a libera. Fazer isso durante a finalização do
    # interpretador confunde o coletor do PySide6/PyMuPDF.
    for _ in range(5):
        aplicacao.processEvents()
    gc.collect()
    aplicacao.shutdown()


@pytest.fixture()
def pasta_dados(tmp_path, monkeypatch):
    monkeypatch.setenv("VISUALIZADOR_PDF_DADOS", str(tmp_path))
    return tmp_path


@pytest.fixture()
def pdf_simples(tmp_path):
    """PDF de 3 páginas com uma pergunta por página."""
    import pymupdf

    caminho = tmp_path / "prova.pdf"
    documento = pymupdf.open()
    for indice in range(3):
        pagina = documento.new_page(width=595, height=842)
        pagina.insert_text((60, 80), f"Questão {indice + 1}", fontsize=14)
        pagina.insert_text((60, 110), "a) 1   b) 2   c) 3   d) 4", fontsize=11)
    documento.save(caminho)
    documento.close()
    return str(caminho)


@pytest.fixture()
def pdf_rotacionado(tmp_path):
    """PDF com páginas em todas as rotações e com CropBox diferente."""
    import pymupdf

    caminho = tmp_path / "rotacionado.pdf"
    documento = pymupdf.open()
    especificacoes = [
        (400, 600, 0, None),
        (400, 600, 90, None),
        (400, 600, 180, None),
        (400, 600, 270, None),
        (600, 800, 0, (50, 100, 550, 700)),
        (600, 800, 90, (50, 100, 550, 700)),
        (600, 800, 180, (50, 100, 550, 700)),
        (600, 800, 270, (50, 100, 550, 700)),
    ]
    for largura, altura, rotacao, recorte in especificacoes:
        pagina = documento.new_page(width=largura, height=altura)
        if recorte:
            pagina.set_cropbox(pymupdf.Rect(*recorte))
        if rotacao:
            pagina.set_rotation(rotacao)
        pagina.insert_text((50, 70), f"Conteúdo rot={rotacao}", fontsize=12)
    documento.save(caminho)
    documento.close()
    return str(caminho)

"""Testes da exportação: conteúdo original preservado e anotações alinhadas."""

from __future__ import annotations

import os

import pymupdf
import pytest

from anotacoes.modelos import DocumentoAnotado, Traco
from pdf.exportador import (
    ErroExportacao,
    _cor_rgb,
    exportar_pdf,
    nome_sugerido_exportacao,
)


def _pixel(pix, x: float, y: float, raio: int = 4):
    """Pior caso de cor em uma janela ao redor do ponto."""
    cores = []
    for dy in range(-raio, raio + 1):
        for dx in range(-raio, raio + 1):
            px, py = int(x) + dx, int(y) + dy
            if 0 <= px < pix.width and 0 <= py < pix.height:
                cores.append(pix.pixel(px, py))
    return cores


def _tem_cor(pix, x, y, teste, raio=4) -> bool:
    return any(teste(c) for c in _pixel(pix, x, y, raio))


def _vermelho(c) -> bool:
    return c[0] > 170 and c[1] < 110 and c[2] < 130


def test_cor_rgb() -> None:
    assert _cor_rgb("#ff0000") == pytest.approx((1.0, 0.0, 0.0))
    assert _cor_rgb("#00ff00") == pytest.approx((0.0, 1.0, 0.0))
    assert _cor_rgb("#0000ff") == pytest.approx((0.0, 0.0, 1.0))
    assert _cor_rgb("inválido") == (0.0, 0.0, 0.0)
    assert _cor_rgb("#f00") == pytest.approx((1.0, 0.0, 0.0))


def test_nao_sobrescreve_original(pdf_simples) -> None:
    documento = DocumentoAnotado(caminho=pdf_simples)
    with pytest.raises(ErroExportacao):
        exportar_pdf(pdf_simples, documento, pdf_simples)


def test_exporta_sem_anotacoes(tmp_path, pdf_simples) -> None:
    destino = str(tmp_path / "copia.pdf")
    total = exportar_pdf(pdf_simples, DocumentoAnotado(), destino)
    assert total == 0
    assert os.path.isfile(destino)
    original = pymupdf.open(pdf_simples)
    copia = pymupdf.open(destino)
    assert copia.page_count == original.page_count
    assert original[0].get_text() == copia[0].get_text()


@pytest.mark.parametrize("indice", range(8))
def test_anotacao_alinhada_em_todas_as_rotacoes(tmp_path, pdf_rotacionado, indice) -> None:
    """O ponto desenhado na tela deve aparecer no mesmo lugar no PDF exportado."""
    original = pymupdf.open(pdf_rotacionado)
    pagina = original[indice]
    exibida = pagina.rect  # espaço exibido, com rotação aplicada

    alvo = (40.0, 40.0)
    documento = DocumentoAnotado(caminho=pdf_rotacionado)
    pagina_anotada = documento.pagina(indice)
    pagina_anotada.largura, pagina_anotada.altura = exibida.width, exibida.height
    traco = Traco.caneta("#ff0000", 6.0, (alvo[0] - 10, alvo[1]))
    traco.adicionar_ponto(alvo[0] + 10, alvo[1])
    pagina_anotada.adicionar(traco)

    # marca-texto no canto oposto
    destino_alvo = (exibida.width - 40.0, exibida.height - 40.0)
    destaque = Traco.marca_texto("#ffe066", 20)
    destaque.pontos = [destino_alvo[0] - 25, destino_alvo[1] - 10,
                       destino_alvo[0] + 25, destino_alvo[1] + 10]
    pagina_anotada.adicionar(destaque)

    destino = str(tmp_path / "saida.pdf")
    exportar_pdf(pdf_rotacionado, documento, destino)
    exportado = pymupdf.open(destino)
    pagina_exp = exportado[indice]
    assert (pagina_exp.rect.width, pagina_exp.rect.height) == pytest.approx(
        (exibida.width, exibida.height)
    )
    # Cópia independente: um Pixmap que referencia páginas recém-fechadas
    # mantém o documento aberto até o coletor de lixo — o que atrasa o
    # encerramento do PyMuPDF para depois da finalização do interpretador.
    pix = pymupdf.Pixmap(pagina_exp.get_pixmap(dpi=72))
    assert _tem_cor(pix, *alvo, _vermelho), f"traço fora de lugar na página {indice}"
    assert not _tem_cor(pix, alvo[0] + 60, alvo[1], _vermelho), "traço duplicado?"

    def amarelo(c) -> bool:
        return c[0] > 235 and c[1] > 205 and c[2] < 225

    assert _tem_cor(pix, *destino_alvo, amarelo), f"destaque fora de lugar na página {indice}"


def test_original_preservado_apos_exportar(tmp_path, pdf_simples) -> None:
    antes = open(pdf_simples, "rb").read()
    documento = DocumentoAnotado(caminho=pdf_simples)
    pagina = documento.pagina(0)
    pagina.largura, pagina.altura = 595, 842
    pagina.adicionar(Traco.caneta("#000000", 2, (10, 10)))
    exportar_pdf(pdf_simples, documento, str(tmp_path / "copia.pdf"))
    depois = open(pdf_simples, "rb").read()
    assert antes == depois


def test_conteudo_original_continua_vetorial(tmp_path, pdf_simples) -> None:
    documento = DocumentoAnotado(caminho=pdf_simples)
    pagina = documento.pagina(0)
    pagina.largura, pagina.altura = 595, 842
    traco = Traco.caneta("#2563eb", 3, (100, 100))
    traco.adicionar_ponto(200, 200)
    pagina.adicionar(traco)
    destino = str(tmp_path / "vetorial.pdf")
    exportar_pdf(pdf_simples, documento, destino)
    exportado = pymupdf.open(destino)
    # Texto continua selecionável e há desenhos vetoriais (nada rasterizado)
    assert "Questão" in exportado[0].get_text()
    assert len(exportado[0].get_drawings()) >= 1
    assert exportado[0].get_images() == []


def test_nome_sugerido(pdf_simples) -> None:
    nome = nome_sugerido_exportacao(pdf_simples)
    assert nome.endswith("prova - respondida.pdf")


def test_erro_arquivo_inexistente(tmp_path) -> None:
    with pytest.raises(ErroExportacao):
        exportar_pdf(str(tmp_path / "nao_existe.pdf"), DocumentoAnotado(), str(tmp_path / "x.pdf"))

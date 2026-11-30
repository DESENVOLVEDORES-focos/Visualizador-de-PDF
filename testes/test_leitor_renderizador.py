"""Testes do leitor de PDF e do cache de renderização."""

from __future__ import annotations

import time

import pytest

from pdf.leitor_pdf import ErroPdf, LeitorPdf


def test_abrir_e_listar_paginas(pdf_simples) -> None:
    leitor = LeitorPdf()
    leitor.abrir(pdf_simples)
    assert leitor.aberto
    assert leitor.total_paginas == 3
    info = leitor.pagina(0)
    assert info.largura == pytest.approx(595)
    assert info.altura == pytest.approx(842)
    assert info.rotacao == 0
    leitor.fechar()
    assert not leitor.aberto


def test_rotacoes_sao_aplicadas_na_leitura(pdf_rotacionado) -> None:
    leitor = LeitorPdf()
    leitor.abrir(pdf_rotacionado)
    assert leitor.pagina(1).rotacao == 90
    assert leitor.pagina(1).largura == pytest.approx(600)
    assert leitor.pagina(1).altura == pytest.approx(400)
    # Página recortada: a dimensão exibida usa a CropBox
    assert leitor.pagina(4).largura == pytest.approx(500)
    assert leitor.pagina(4).altura == pytest.approx(600)


def test_arquivo_inexistente() -> None:
    with pytest.raises(ErroPdf):
        LeitorPdf().abrir("/caminho/que/nao/existe.pdf")


def test_extensao_invalida(tmp_path) -> None:
    arquivo = tmp_path / "texto.txt"
    arquivo.write_text("não é um pdf")
    with pytest.raises(ErroPdf):
        LeitorPdf().abrir(str(arquivo))


def test_arquivo_corrompido(tmp_path) -> None:
    arquivo = tmp_path / "quebrado.pdf"
    arquivo.write_bytes(b"%PDF-1.4 lixo sem estrutura")
    with pytest.raises(ErroPdf):
        LeitorPdf().abrir(str(arquivo))


def test_pdf_protegido_por_senha(tmp_path) -> None:
    import pymupdf

    caminho = tmp_path / "protegido.pdf"
    documento = pymupdf.open()
    documento.new_page()
    documento.save(
        caminho,
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        owner_pw="dono",
        user_pw="1234",
    )
    documento.close()
    with pytest.raises(ErroPdf):
        LeitorPdf().abrir(str(caminho))
    with pytest.raises(ErroPdf):
        LeitorPdf().abrir(str(caminho), senha="errada")
    leitor = LeitorPdf()
    leitor.abrir(str(caminho), senha="1234")
    assert leitor.total_paginas == 1


def test_renderizador_em_segundo_plano(app, pdf_simples) -> None:
    from pdf.renderizador import Renderizador

    renderizador = Renderizador()
    renderizador.definir_documento(pdf_simples)
    renderizador.iniciar()
    recebidas = []
    renderizador.imagem_pronta.connect(
        lambda pagina, escala, imagem: recebidas.append((pagina, escala, imagem))
    )
    renderizador.solicitar(0, 1.0)
    limite = time.time() + 10
    while not recebidas and time.time() < limite:
        app.processEvents()
        time.sleep(0.01)
    assert recebidas, "a página não foi renderizada"
    pagina, escala, imagem = recebidas[0]
    assert pagina == 0 and escala == pytest.approx(1.0)
    assert imagem.width() == 595 and imagem.height() == 842
    # cache e melhor_imagem funcionam
    assert renderizador.cache(0, 1.0) is not None
    assert renderizador.melhor_imagem(0, 1.4) is not None
    renderizador.encerrar()

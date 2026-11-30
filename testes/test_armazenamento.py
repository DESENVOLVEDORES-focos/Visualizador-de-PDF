"""Testes de persistência das anotações."""

from __future__ import annotations

import json

from anotacoes.armazenamento import (
    ArmazenamentoAnotacoes,
    chave_documento,
    gravar_json_atomico,
)
from anotacoes.modelos import DocumentoAnotado, Traco


def test_chave_documento_e_estavel_e_unica(tmp_path) -> None:
    caminho = str(tmp_path / "prova.pdf")
    assert chave_documento(caminho) == chave_documento(caminho)
    assert chave_documento(caminho) != chave_documento(str(tmp_path / "outra.pdf"))


def test_salvar_e_carregar(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("VISUALIZADOR_PDF_DADOS", str(tmp_path))
    armazenamento = ArmazenamentoAnotacoes()
    documento = DocumentoAnotado(caminho=str(tmp_path / "prova.pdf"))
    pagina = documento.pagina(1)
    pagina.largura, pagina.altura = 595, 842
    pagina.adicionar(Traco.caneta("#e11d48", 2.5, (10, 10)))
    pagina.adicionar(Traco.marca_texto("#ffe066", 16))
    documento.rolagem[0] = 0.42
    armazenamento.salvar(documento)

    carregado = armazenamento.carregar(documento.caminho)
    assert carregado.total_tracos() == 2
    assert carregado.paginas[1].largura == 595
    assert carregado.paginas[1].tracos[0].cor == "#e11d48"
    assert carregado.rolagem[0] == 0.42


def test_documento_vazio_nao_cria_arquivo(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("VISUALIZADOR_PDF_DADOS", str(tmp_path))
    armazenamento = ArmazenamentoAnotacoes()
    documento = DocumentoAnotado(caminho=str(tmp_path / "vazio.pdf"))
    arquivo = armazenamento.salvar(documento)
    assert not arquivo.exists()


def test_arquivo_corrompido_e_ignorado(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("VISUALIZADOR_PDF_DADOS", str(tmp_path))
    armazenamento = ArmazenamentoAnotacoes()
    caminho = str(tmp_path / "com erro.pdf")
    arquivo = armazenamento.arquivo(caminho)
    arquivo.write_text("{ isso não é json", encoding="utf-8")
    documento = armazenamento.carregar(caminho)
    assert documento.total_tracos() == 0
    assert arquivo.with_suffix(".corrompido.json").exists()


def test_gravacao_atomica(tmp_path) -> None:
    arquivo = tmp_path / "teste.json"
    gravar_json_atomico(arquivo, {"a": 1})
    assert json.loads(arquivo.read_text(encoding="utf-8")) == {"a": 1}
    assert not list(tmp_path.glob("*.tmp"))


def test_recentes_ignora_arquivos_inexistentes(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("VISUALIZADOR_PDF_DADOS", str(tmp_path))
    armazenamento = ArmazenamentoAnotacoes()
    existente = tmp_path / "existe.pdf"
    existente.write_text("x")
    armazenamento.registrar_recente(str(existente))
    armazenamento.registrar_recente(str(tmp_path / "sumiu.pdf"))
    recentes = armazenamento.recentes()
    assert recentes == [str(existente)]

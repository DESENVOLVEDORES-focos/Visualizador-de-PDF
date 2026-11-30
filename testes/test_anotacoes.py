"""Testes dos modelos de anotações, histórico e borracha."""

from __future__ import annotations

import pytest

from anotacoes.historico_acoes import HistoricoAcoes, Operacao
from anotacoes.modelos import DocumentoAnotado, TipoAnotacao, Traco
from ferramentas.borracha import tracos_atingidos


def test_traco_caneta_serializa_e_volta() -> None:
    traco = Traco.caneta("#ff0000", 3.5, (10, 20))
    traco.adicionar_ponto(30, 40)
    dados = traco.para_dict()
    volta = Traco.de_dict(dados)
    assert volta.tipo is TipoAnotacao.CANETA
    assert volta.cor == "#ff0000"
    assert volta.largura == pytest.approx(3.5)
    assert volta.pontos == [10, 20, 30, 40]
    assert volta.id == traco.id


def test_marca_texto_tem_transparencia() -> None:
    traco = Traco.marca_texto("#ffe066", 10)
    assert traco.tipo is TipoAnotacao.MARCA_TEXTO
    assert traco.retangulo is True
    assert traco.opacidade < 1.0
    traco.pontos = [10, 10, 100, 30]
    assert traco.limites() == (10, 10, 100, 30)


def test_limites_e_colisao_da_caneta() -> None:
    traco = Traco.caneta("#000000", 2.0, (0, 0))
    traco.adicionar_ponto(10, 0)
    x0, y0, x1, y1 = traco.limites()
    assert x0 == pytest.approx(-1) and x1 == pytest.approx(11)
    assert traco.contem(5, 0)
    assert not traco.contem(5, 50)
    assert not traco.contem(60, 0)


def test_documento_serializa_paginas_e_rolagem() -> None:
    documento = DocumentoAnotado(caminho="/tmp/a.pdf")
    pagina = documento.pagina(2)
    pagina.largura, pagina.altura = 595, 842
    pagina.adicionar(Traco.caneta("#111827", 2.5, (1, 2)))
    documento.rolagem[0] = 0.25
    volta = DocumentoAnotado.de_dict(documento.para_dict())
    assert volta.paginas[2].largura == pytest.approx(595)
    assert len(volta.paginas[2].tracos) == 1
    assert volta.rolagem[0] == pytest.approx(0.25)
    assert volta.total_tracos() == 1


def test_historico_desfazer_refazer() -> None:
    historico = HistoricoAcoes()
    traco = Traco.caneta("#000", 2, (0, 0))
    historico.registrar_traco(0, traco)
    assert historico.pode_desfazer and not historico.pode_refazer
    comando = historico.desfazer()
    assert comando is not None and comando.operacao is Operacao.ADICIONAR
    assert not historico.pode_desfazer and historico.pode_refazer
    refeito = historico.refazer()
    assert refeito is not None and refeito.traco is traco
    assert historico.pode_desfazer


def test_historico_novo_comando_limpa_refazer() -> None:
    historico = HistoricoAcoes()
    historico.registrar_traco(0, Traco.caneta("#000", 1, (0, 0)))
    historico.desfazer()
    historico.registrar_traco(1, Traco.caneta("#000", 1, (0, 0)))
    assert not historico.pode_refazer
    assert len(historico._refazer) == 0


def test_historico_respeita_limite() -> None:
    historico = HistoricoAcoes(limite=5)
    for _ in range(20):
        historico.registrar_traco(0, Traco.caneta("#000", 1, (0, 0)))
    assert len(historico._desfazer) == 5


def test_borracha_atinge_apenas_tracos_proximos() -> None:
    linha = Traco.caneta("#000", 2, (0, 0))
    linha.adicionar_ponto(100, 0)
    distante = Traco.caneta("#000", 2, (0, 200))
    distante.adicionar_ponto(100, 200)
    destaque = Traco.marca_texto("#ffe066", 12)
    destaque.pontos = [0, 300, 50, 320]
    atingidos = tracos_atingidos([linha, distante, destaque], 50, 0, 60, 0, 8)
    assert atingidos == [linha]
    atingidos2 = tracos_atingidos([linha, distante, destaque], 20, 310, 30, 312, 8)
    assert atingidos2 == [destaque]


def test_borracha_devolve_ordem_inversa() -> None:
    a = Traco.caneta("#000", 2, (0, 0))
    a.adicionar_ponto(50, 0)
    b = Traco.caneta("#000", 2, (0, 0))
    b.adicionar_ponto(50, 0)
    atingidos = tracos_atingidos([a, b], 25, 0, 25, 0, 10)
    assert atingidos == [b, a]

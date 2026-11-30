"""Testes da borracha parcial: recorte de traços e preservação das partes."""

from __future__ import annotations

from anotacoes.historico_acoes import HistoricoAcoes, Operacao
from anotacoes.modelos import PaginaAnotada, TipoAnotacao, Traco
from ferramentas.borracha import fracionar, juntar_partes, tracos_atingidos


def _linha(inicio=(0.0, 0.0), fim=(100.0, 0.0), largura: float = 2.0) -> Traco:
    traco = Traco.caneta("#111827", largura, inicio)
    traco.adicionar_ponto(*fim)
    return traco


def _comprimento(traco: Traco) -> float:
    pontos = traco.pares()
    return sum(
        ((pontos[i][0] - pontos[i - 1][0]) ** 2 + (pontos[i][1] - pontos[i - 1][1]) ** 2) ** 0.5
        for i in range(1, len(pontos))
    )


# ---------------------------------------------------------------------------
# Recorte de traço de caneta
# ---------------------------------------------------------------------------


def test_borracha_no_meio_aparta_a_linha_em_duas() -> None:
    linha = _linha()
    resultado = fracionar(linha, 50, 0, 50, 0, raio=8)
    assert resultado.atingido and not resultado.intacto
    assert len(resultado.restantes) == 2
    esquerda, direita = resultado.restantes
    # Cada metade ficou com o pedaço de fora, não com a linha inteira.
    assert esquerda.pares()[0] == (0.0, 0.0)
    assert 38.0 <= esquerda.pares()[-1][0] <= 45.0
    assert 55.0 <= direita.pares()[0][0] <= 62.0
    assert direita.pares()[-1] == (100.0, 0.0)
    # Perdeu só a faixa tocada (mais a folga da largura do traço).
    sobrou = _comprimento(esquerda) + _comprimento(direita)
    assert sobrou < 100.0
    assert sobrou > 70.0


def test_traco_original_nao_e_alterado() -> None:
    linha = _linha()
    antes = list(linha.pontos)
    fracionar(linha, 50, 0, 50, 0, raio=8)
    assert linha.pontos == antes


def test_borracha_na_ponta_apaga_so_a_ponta() -> None:
    linha = _linha()
    resultado = fracionar(linha, 0, 0, 10, 0, raio=8)
    assert len(resultado.restantes) == 1
    resto = resultado.restantes[0]
    assert resto.pares()[-1] == (100.0, 0.0)
    assert 15.0 <= resto.pares()[0][0] <= 22.0


def test_borracha_longe_nao_mexe_no_traco() -> None:
    linha = _linha()
    resultado = fracionar(linha, 50, 100, 60, 100, raio=8)
    assert not resultado.atingido
    assert resultado.intacto
    assert resultado.restantes[0] is linha


def test_borracha_cobrindo_tudo_apaga_o_traco() -> None:
    linha = _linha()
    resultado = fracionar(linha, -10, 0, 110, 0, raio=10)
    assert resultado.atingido
    assert resultado.restantes == []


def test_parte_recortada_mantem_estilo() -> None:
    linha = Traco.caneta("#e11d48", 4.5, (0.0, 0.0))
    linha.adicionar_ponto(100.0, 0.0)
    resultado = fracionar(linha, 50, 0, 50, 0, raio=8)
    for parte in resultado.restantes:
        assert parte.tipo is TipoAnotacao.CANETA
        assert parte.cor == "#e11d48"
        assert parte.largura == 4.5
        assert parte.opacidade == 1.0
        assert parte.id != linha.id


def test_dois_cortes_geram_tres_partes() -> None:
    linha = _linha()
    primeira = fracionar(linha, 30, 0, 30, 0, raio=6)
    partes = []
    for parte in primeira.restantes:
        partes.extend(fracionar(parte, 70, 0, 70, 0, raio=6).restantes)
    assert len(partes) == 3
    # Em ordem ao longo da linha, sem sobreposição grande entre vizinhas.
    ordenadas = sorted(partes, key=lambda t: t.pares()[0][0])
    for a, b in zip(ordenadas, ordenadas[1:]):
        assert a.pares()[-1][0] <= b.pares()[0][0] + 1e-6


def test_juntar_partes_nao_incha_o_tracado() -> None:
    """Passar a borracha duas vezes no mesmo ponto não multiplica pedaços."""
    linha = _linha()
    partes = fracionar(linha, 50, 0, 50, 0, raio=8).restantes
    depois = []
    for parte in partes:
        depois.extend(fracionar(parte, 50, 0, 50, 0, raio=8).restantes)
    assert len(depois) == 2
    assert len(juntar_partes(depois)) == 2


def test_juntar_partes_nao_unifica_tracos_distantes() -> None:
    a = _linha((0.0, 0.0), (30.0, 0.0))
    b = _linha((70.0, 0.0), (100.0, 0.0))
    assert len(juntar_partes([a, b])) == 2


def test_juntar_partes_costura_frestas_microscopicas() -> None:
    """Fragmentos com pontas quase encostadas viram um traço só.

    Isso evita que sucessivas passadas da borracha (ou um movimento curto no
    meio de uma linha) deixem dezenas de cacos de 1-2 pontos no JSON.
    """
    a = _linha((0.0, 0.0), (50.0, 0.0))
    b = _linha((50.5, 0.0), (100.0, 0.0))  # fresta de 0,5 pt entre as pontas
    unidas = juntar_partes([a, b])
    assert len(unidas) == 1
    pontos = unidas[0].pares()
    assert pontos[0] == (0.0, 0.0)
    assert pontos[-1] == (100.0, 0.0)


def test_juntar_partes_nao_recostura_o_buraco_da_borracha() -> None:
    """Costurar as metades de um corte desfaria o apagamento — não pode."""
    linha = _linha()
    partes = fracionar(linha, 50, 0, 50, 0, raio=8).restantes
    assert len(partes) == 2
    assert len(juntar_partes(partes)) == 2  # o vão continua aberto


def test_juntar_partes_respeita_cor_e_espessura() -> None:
    a = _linha((0.0, 0.0), (50.0, 0.0))
    b = _linha((50.0, 0.0), (100.0, 0.0))
    b.cor = "#e11d48"  # cor diferente: não são o mesmo traço
    assert len(juntar_partes([a, b])) == 2


def test_marca_texto_recortado_vira_dois_destaques() -> None:
    destaque = Traco.marca_texto("#ffc400", 16)
    destaque.pontos = [10, 10, 110, 30]
    resultado = fracionar(destaque, 60, 20, 60, 20, raio=6)
    assert resultado.atingido
    assert len(resultado.restantes) == 2
    for parte in resultado.restantes:
        assert parte.retangulo
        assert parte.tipo is TipoAnotacao.MARCA_TEXTO
        assert parte.cor == "#ffc400"
        assert abs(parte.pontos[2] - parte.pontos[0]) > 10  # ainda é um retângulo


# ---------------------------------------------------------------------------
# Colisão (comportamento antigo, mantido para quem remove o traço inteiro)
# ---------------------------------------------------------------------------


def test_tracos_atingidos_lista_apenas_os_tocados() -> None:
    linha = _linha()
    distante = _linha((0.0, 200.0), (100.0, 200.0))
    resultado = tracos_atingidos([linha, distante], 50, 0, 60, 0, 8)
    assert resultado == [linha]


# ---------------------------------------------------------------------------
# Histórico
# ---------------------------------------------------------------------------


def test_desfazer_devolve_o_traco_inteiro() -> None:
    linha = _linha()
    pagina = PaginaAnotada()
    pagina.adicionar(linha)
    historico = HistoricoAcoes()

    resultado = fracionar(linha, 50, 0, 50, 0, raio=8)
    pagina.remover(linha)
    for parte in resultado.restantes:
        pagina.adicionar(parte)
    historico.registrar_substituicao(linha, resultado.restantes, 0, [0, 0])
    assert len(pagina.tracos) == 2

    comando = historico.desfazer()
    assert comando is not None and comando.operacao is Operacao.SUBSTITUIR
    # Ctrl+Z: tira as partes e devolve a linha original.
    identificadores = {p.id for p in comando.substitutos}
    pagina.tracos[:] = [t for t in pagina.tracos if t.id not in identificadores]
    pagina.tracos.append(comando.traco)
    assert pagina.tracos == [linha]
    assert len(pagina.tracos[0].pontos) == 4


def test_refazer_reaplica_o_recorte() -> None:
    linha = _linha()
    resultado = fracionar(linha, 50, 0, 50, 0, raio=8)
    pagina = PaginaAnotada()
    pagina.adicionar(linha)
    historico = HistoricoAcoes()
    historico.registrar_substituicao(linha, resultado.restantes, 0, [0, 0])

    comando = historico.desfazer()
    historico.refazer()
    # Refazer: o original sai e as partes voltam.
    assert comando is not None
    pagina.remover(comando.traco)
    for parte in comando.substitutos:
        pagina.adicionar(parte)
    assert len(pagina.tracos) == 2


def test_partes_sobrevivem_ao_json() -> None:
    """As partes recortadas são salvas e voltam iguais ao reabrir."""
    linha = _linha()
    partes = fracionar(linha, 50, 0, 50, 0, raio=8).restantes
    pagina = PaginaAnotada(largura=595, altura=842)
    for parte in partes:
        pagina.adicionar(parte)

    volta = PaginaAnotada.de_dict(pagina.para_dict())
    assert len(volta.tracos) == len(partes)
    for original, recarregada in zip(partes, volta.tracos):
        assert recarregada.tipo is original.tipo
        assert recarregada.cor == original.cor
        assert recarregada.largura == original.largura
        assert recarregada.opacidade == original.opacidade
        assert recarregada.pontos == [round(v, 2) for v in original.pontos]

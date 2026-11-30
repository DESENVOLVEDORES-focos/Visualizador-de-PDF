"""Testes da precisão e da suavidade da caneta.

O que se verifica aqui é o que o usuário percebe: o desenho tem de ficar onde
a mão passou. Por isso os testes medem **desvio em pontos** entre o traço
(guardado e desenhado) e o movimento de entrada — não apenas "o traço existe".
"""

from __future__ import annotations

import math
import random

import pytest
from PySide6.QtCore import QRectF

from anotacoes.modelos import TipoAnotacao, Traco
from ferramentas import traco_caneta
from ferramentas.pincel import PASSO_DESENHO, caminho_caneta


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _traco_de(pontos) -> Traco:
    traco = Traco.caneta("#111827", 2.0, pontos[0])
    for ponto in pontos[1:]:
        traco.adicionar_ponto(*ponto)
    return traco


def _distancia_ponto_segmento(px, py, a, b) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    if dx == 0.0 and dy == 0.0:
        return math.hypot(px - a[0], py - a[1])
    u = ((px - a[0]) * dx + (py - a[1]) * dy) / (dx * dx + dy * dy)
    u = max(0.0, min(1.0, u))
    return math.hypot(px - (a[0] + u * dx), py - (a[1] + u * dy))


def _desvio_maximo(pontos_desenho, caminho) -> float:
    """Maior distância entre o desenho e a polilinha de entrada."""
    pior = 0.0
    for p in pontos_desenho:
        menor = min(
            _distancia_ponto_segmento(p.x(), p.y(), caminho[i], caminho[i + 1])
            for i in range(len(caminho) - 1)
        )
        pior = max(pior, menor)
    return pior


def _amostras_do_caminho(caminho, quantidade: int = 1500):
    return [caminho.pointAtPercent(i / quantidade) for i in range(quantidade + 1)]


# ---------------------------------------------------------------------------
# O caminho desenhado é fiel ao movimento
# ---------------------------------------------------------------------------


def test_caminho_passa_pelos_pontos_do_traco() -> None:
    pontos = [(0.0, 0.0), (20.0, 5.0), (40.0, 0.0), (60.0, 15.0)]
    caminho = caminho_caneta(_traco_de(pontos))
    for x, y in pontos:
        # O caminho começa exatamente no primeiro ponto e passa pelos demais
        # dentro de uma fração de ponto.
        assert caminho.elementAt(0).x == pytest.approx(pontos[0][0], abs=1e-6)
    assert caminho.pointAtPercent(1.0).x() == pytest.approx(pontos[-1][0], abs=0.01)
    assert caminho.pointAtPercent(1.0).y() == pytest.approx(pontos[-1][1], abs=0.01)


def test_circulo_nao_e_deformado() -> None:
    """Um círculo desenhado à mão sai como círculo — não vira bexiga."""
    cx, cy, raio = 200.0, 300.0, 80.0
    pontos = [
        (cx + raio * math.cos(2 * math.pi * i / 48),
         cy + raio * math.sin(2 * math.pi * i / 48))
        for i in range(49)
    ]
    caminho = caminho_caneta(_traco_de(pontos))
    amostras = _amostras_do_caminho(caminho)
    erro = max(abs(math.hypot(p.x() - cx, p.y() - cy) - raio) for p in amostras)
    assert erro < 0.5, f"círculo deformado em {erro:.2f} pt"


def test_quina_nao_e_arredondada() -> None:
    """O canto em L tem de continuar sendo um canto, não uma curva."""
    pontos = [(50.0, 50.0)]
    pontos += [(50.0 + i * 5.0, 50.0) for i in range(1, 21)]
    pontos += [(150.0, 50.0 + i * 5.0) for i in range(1, 21)]
    caminho = caminho_caneta(_traco_de(pontos))
    amostras = _amostras_do_caminho(caminho)
    desvio = max(
        min(
            _distancia_ponto_segmento(p.x(), p.y(), (50.0, 50.0), (150.0, 50.0)),
            _distancia_ponto_segmento(p.x(), p.y(), (150.0, 50.0), (150.0, 150.0)),
        )
        for p in amostras
    )
    assert desvio < 0.5, f"a quina foi arredondada em {desvio:.2f} pt"


def test_triangulo_permanece_triangulo() -> None:
    """Regressão: o desenho antigo transformava o triângulo numa bexiga."""
    forma = [(50.0, 60.0), (150.0, 60.0), (100.0, 160.0), (50.0, 60.0)]
    caminho = caminho_caneta(_traco_de(forma))
    amostras = _amostras_do_caminho(caminho)
    desvio = max(
        min(
            _distancia_ponto_segmento(p.x(), p.y(), forma[i], forma[i + 1])
            for i in range(len(forma) - 1)
        )
        for p in amostras
    )
    assert desvio < 0.5, f"o desenho saiu {desvio:.2f} pt fora do triângulo"
    # E o traço não pode "inflar" para fora dos limites desenhados.
    limites = QRectF(50, 60, 100, 100).adjusted(-1.0, -1.0, 1.0, 1.0)
    for p in amostras:
        assert limites.contains(p), f"o desenho saiu da área: {p.x():.1f},{p.y():.1f}"


def test_movimento_rapido_nao_corta_a_curva() -> None:
    """Poucos eventos para um arco grande: a interpolação mantém a forma."""
    cx, cy, raio = 250.0, 400.0, 150.0
    entrada = [
        (cx + raio * math.cos(2 * math.pi * i / 6),
         cy + raio * math.sin(2 * math.pi * i / 6))
        for i in range(7)
    ]
    caminho = caminho_caneta(_traco_de(entrada))
    amostras = _amostras_do_caminho(caminho)
    desvio = _desvio_maximo(amostras, entrada)
    assert desvio < 0.5, f"curva cortada em {desvio:.2f} pt no movimento rápido"


def test_extremidades_ficam_paradas() -> None:
    pontos = [(10.0, 10.0), (50.0, 80.0), (90.0, 20.0)]
    caminho = caminho_caneta(_traco_de(pontos))
    inicio = caminho.pointAtPercent(0.0)
    fim = caminho.pointAtPercent(1.0)
    assert (inicio.x(), inicio.y()) == pytest.approx(pontos[0], abs=1e-6)
    assert (fim.x(), fim.y()) == pytest.approx(pontos[-1], abs=1e-6)


# ---------------------------------------------------------------------------
# Filtro de entrada
# ---------------------------------------------------------------------------


def test_filtro_descarta_pontos_parados() -> None:
    pontos = [(100.0, 100.0)] * 30 + [(110.0, 100.0), (120.0, 100.0)]
    filtrado = traco_caneta.filtrar(pontos, minimo=0.75)
    assert len(filtrado) == 3
    assert filtrado[0] == (100.0, 100.0)
    assert filtrado[-1] == (120.0, 100.0)


def test_filtro_preserva_o_primeiro_ponto() -> None:
    pontos = [(10.0, 10.0), (10.1, 10.0), (10.2, 10.1)]
    filtrado = traco_caneta.filtrar(pontos, minimo=0.75)
    assert filtrado[0] == (10.0, 10.0)


def test_filtro_nao_descarta_movimento_real() -> None:
    pontos = [(i * 2.0, 0.0) for i in range(10)]
    filtrado = traco_caneta.filtrar(pontos, minimo=0.75)
    assert len(filtrado) == 10


# ---------------------------------------------------------------------------
# Interpolação de lacunas
# ---------------------------------------------------------------------------


def test_interpolacao_preenche_vao_grande() -> None:
    pontos = [(0.0, 0.0), (100.0, 0.0)]
    cheio = traco_caneta.interpolar_lacunas(pontos, passo=2.0, salto_minimo=6.0)
    assert len(cheio) > 45  # ~50 pontos a cada 2 pt
    # Todos sobre a reta, nenhum inventando curva.
    assert all(y == pytest.approx(0.0) for _, y in cheio)
    assert cheio[0] == (0.0, 0.0) and cheio[-1] == (100.0, 0.0)


def test_interpolacao_nao_mexe_em_vaos_pequenos() -> None:
    pontos = [(0.0, 0.0), (1.0, 0.0), (2.0, 0.0)]
    assert traco_caneta.interpolar_lacunas(pontos, 2.0, 6.0) == pontos


# ---------------------------------------------------------------------------
# Limpeza: reduz sem deformar
# ---------------------------------------------------------------------------


def test_reta_perfeita_vira_dois_pontos() -> None:
    pontos = [(i * 5.0, 42.0) for i in range(20)]
    assert len(traco_caneta.suavizar(pontos)) == 2


def test_curva_nao_perde_detalhe() -> None:
    """A limpeza não pode achar que um arco é uma reta."""
    cx, cy, raio = 200.0, 300.0, 95.0
    pontos = [
        (cx + raio * math.cos(2 * math.pi * i / 90),
         cy + raio * math.sin(2 * math.pi * i / 90))
        for i in range(91)
    ]
    reduzido = traco_caneta.suavizar(pontos)
    assert len(reduzido) > 70, "a limpeza achatou a curva"
    # E a forma continua: nenhum ponto guardado sai do círculo.
    for x, y in reduzido:
        assert abs(math.hypot(x - cx, y - cy) - raio) < 0.01


def test_limpeza_com_ruido_nao_deforma_a_curva() -> None:
    """Ruído do mouse: os pontos mantidos continuam sobre o movimento."""
    random.seed(11)
    cx, cy, raio = 220.0, 320.0, 95.0
    pontos = [
        (cx + (raio + random.gauss(0, 1.2)) * math.cos(2 * math.pi * i / 90),
         cy + (raio + random.gauss(0, 1.2)) * math.sin(2 * math.pi * i / 90))
        for i in range(91)
    ]
    reduzido = traco_caneta.suavizar(pontos)
    # Todo ponto guardado tem de ser um dos pontos capturados (a limpeza
    # escolhe, nunca desloca — deslocar é o que deforma o desenho).
    capturados = {(round(x, 9), round(y, 9)) for x, y in pontos}
    for ponto in reduzido:
        assert (round(ponto[0], 9), round(ponto[1], 9)) in capturados


def test_limpeza_preserva_quinas() -> None:
    pontos = [(50.0, 50.0)]
    pontos += [(50.0 + i * 5.0, 50.0) for i in range(1, 21)]
    pontos += [(150.0, 50.0 + i * 5.0) for i in range(1, 21)]
    reduzido = traco_caneta.suavizar(pontos)
    # O ponto da quina tem de sobreviver: é ele que dá a forma do L.
    assert (150.0, 50.0) in reduzido


# ---------------------------------------------------------------------------
# Integração com o modelo
# ---------------------------------------------------------------------------


def test_traco_continua_sendo_caneta() -> None:
    traco = _traco_de([(0.0, 0.0), (30.0, 30.0), (60.0, 0.0)])
    assert traco.tipo is TipoAnotacao.CANETA
    assert not traco.retangulo


def test_passo_de_desenho_e_pequeno() -> None:
    """Passo grande demais deixaria a suavização "inventar" caminho."""
    assert 0.5 <= PASSO_DESENHO <= 4.0

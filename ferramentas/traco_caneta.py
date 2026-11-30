"""Geometria e suavização dos traços da caneta.

Este módulo é puro (sem Qt) e concentra as decisões de forma do traço:

- :func:`filtrar` descarta o tremor do mouse (jitter) sem perder o desenho.
- :func:`interpolar_lacunas` preenche os vãos de um movimento rápido.
- :func:`suavizar` ameniza as quinas que o ruído do mouse cria.

A regra que guia tudo: **o traço desenhado tem de passar pelos pontos que o
usuário moveu**. Nada aqui "corrige" a forma (não transforma um círculo torto
em círculo perfeito, não arredonda cantos) — só remove o que é ruído técnico
da captura.
"""

from __future__ import annotations

import math
from typing import List, Sequence, Tuple

Ponto = Tuple[float, float]


def _distancia(a: Ponto, b: Ponto) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _distancia_ponto_segmento(
    px: float, py: float, x1: float, y1: float, x2: float, y2: float
) -> float:
    dx, dy = x2 - x1, y2 - y1
    if dx == 0.0 and dy == 0.0:
        return math.hypot(px - x1, py - y1)
    t = ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


# ---------------------------------------------------------------------------
# Filtro de entrada
# ---------------------------------------------------------------------------


def filtrar(
    pontos: Sequence[Ponto],
    minimo: float = 0.0,
    inicio: int = 0,
) -> List[Ponto]:
    """Descarta pontos quase repetidos.

    O mouse manda eventos em que a posição mal mudou (tremor, ou a mão parada
    sobre o papel). Guardar todos esses micro-deslocamentos é o que faz o traço
    parecer "serrilhado". ``minimo`` é a distância (em pontos da página) abaixo
    da qual o ponto é ignorado.

    ``inicio`` preserva os primeiros pontos sem filtragem — usado para manter a
    âncora do traço quando só a parte nova é reavaliada.
    """
    if minimo <= 0.0 or len(pontos) < 2:
        return list(pontos)
    saida = [pontos[i] for i in range(min(inicio, len(pontos)))]
    for ponto in pontos[inicio:]:
        if not saida or _distancia(saida[-1], ponto) >= minimo:
            saida.append(ponto)
    return saida


# ---------------------------------------------------------------------------
# Limpeza do traço já capturado
# ---------------------------------------------------------------------------


def _reduzir(pontos: Sequence[Ponto], limite: float = 0.2) -> List[Ponto]:
    """Remove pontos que a reta dos vizinhos já representa.

    O critério é o desvio do ponto em relação à corda entre o anterior e o
    próximo. Abaixo de ``limite`` (fração de ponto), tirar o ponto não muda o
    desenho; acima, ele carrega a forma da curva e fica.

    Isso encolhe o arquivo de linhas retas (viram dois pontos) sem afinar
    círculos e curvas, onde cada ponto contribui para o traçado.
    """
    if len(pontos) < 3:
        return list(pontos)
    saida = [pontos[0]]
    for i in range(1, len(pontos) - 1):
        ax, ay = saida[-1]
        bx, by = pontos[i]
        cx, cy = pontos[i + 1]
        if _distancia_ponto_segmento(bx, by, ax, ay, cx, cy) > limite:
            saida.append((bx, by))
    saida.append(pontos[-1])
    return saida


def suavizar(pontos: Sequence[Ponto]) -> List[Ponto]:
    """Prepara o traço da caneta para ser guardado.

    Importante, e é uma decisão de projeto: aqui **não** se aplica nenhum
    filtro de média sobre as posições. Testes mostraram que filtros desse tipo
    (média local, deslocamento médio, Chaikin sobre os pontos) puxam o traço
    para dentro de toda curva — um círculo perfeito perdia forma e as quinas
    desenhadas de propósito eram arredondadas. Ou seja: pioravam exatamente o
    que o usuário percebe como imprecisão.

    O que resta fazer, sem risco, é tirar os pontos redundantes (os que estão
    sobre a reta dos vizinhos). O resto da suavidade vem de onde se desenha,
    não do que se guarda: ``ferramentas.pincel.caminho_caneta`` interpola entre
    os pontos na hora de pintar. Assim as coordenadas continuam sendo as do
    movimento real, o zoom não altera nada e a exportação usa os mesmos dados.
    """
    if len(pontos) < 3:
        return list(pontos)
    return _reduzir(pontos)


# ---------------------------------------------------------------------------
# Interpolação de lacunas
# ---------------------------------------------------------------------------


def interpolar_lacunas(
    pontos: Sequence[Ponto],
    passo: float,
    salto_minimo: float,
) -> List[Ponto]:
    """Adiciona pontos no meio de dois eventos muito distantes.

    Quando o mouse "pula" (movimento rápido, evento perdido), o Qt pode não
    entregar nenhum ponto intermediário. O traço então liga os dois extremos em
    linha reta — o que, num movimento circular, cria uma corda visível. Aqui os
    pontos intermediários entram **sobre essa mesma reta** (sem inventar curva),
    apenas para que a interpolação de desenho tenha material para trabalhar e a
    espessura não fique com quinas.

    ``passo`` é o espaçamento desejado (em pontos da página) e ``salto_minimo``
    o vão a partir do qual vale a pena detalhar.
    """
    if len(pontos) < 2 or passo <= 0.0:
        return list(pontos)
    saida = [pontos[0]]
    for i in range(1, len(pontos)):
        anterior = pontos[i - 1]
        atual = pontos[i]
        vao = _distancia(anterior, atual)
        if vao <= salto_minimo:
            saida.append(atual)
            continue
        partes = int(math.ceil(vao / passo))
        for k in range(1, partes):
            t = k / partes
            saida.append(
                (
                    anterior[0] + (atual[0] - anterior[0]) * t,
                    anterior[1] + (atual[1] - anterior[1]) * t,
                )
            )
        saida.append(atual)
    return saida

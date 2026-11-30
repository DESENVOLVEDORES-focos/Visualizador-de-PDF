"""Borracha: apaga APENAS as anotações do usuário, nunca o PDF.

Duas operações, ambas em coordenadas de página exibida:

- :func:`fracionar` — recorta um traço, devolvendo as partes que sobram
  depois que a borracha passa por cima. É o que permite apagar só um
  trecho de uma linha sem perder o resto.
- :func:`tracos_atingidos` — lista os traços tocados por um movimento
  (usado pelos testes e por quem quiser o comportamento antigo).

A geometria é pura (sem Qt) para poder ser testada isoladamente.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, List, Optional, Sequence, Tuple

from anotacoes.modelos import Traco

#: Fração de sobreposição entre partes vizinhas, para o corte não abrir uma
#: falha visível na junção (em múltiplos do raio da borracha).
_SOBREPOSICAO = 0.10

#: Abaixo disso (em pontos) um pedaço é descartado.
_MINIMO = 0.4


def distancia_ponto_segmento(
    px: float, py: float, x1: float, y1: float, x2: float, y2: float
) -> float:
    dx, dy = x2 - x1, y2 - y1
    if dx == 0.0 and dy == 0.0:
        return math.hypot(px - x1, py - y1)
    t = ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


# ---------------------------------------------------------------------------
# Colisão
# ---------------------------------------------------------------------------


def _atinge_traco(
    traco: Traco, x0: float, y0: float, x1: float, y1: float, raio: float
) -> bool:
    """Verifica se o movimento (x0,y0)-(x1,y1) da borracha toca o traço."""
    if traco.vazio:
        return False
    margem = raio + traco.largura / 2.0

    if traco.retangulo:
        rx0, ry0 = traco.pontos[0], traco.pontos[1]
        rx1, ry1 = traco.pontos[2], traco.pontos[3]
        rx0, rx1 = min(rx0, rx1) - margem, max(rx0, rx1) + margem
        ry0, ry1 = min(ry0, ry1) - margem, max(ry0, ry1) + margem
        passos = max(2, int(math.hypot(x1 - x0, y1 - y0) / 2.0) + 2)
        for i in range(passos + 1):
            t = i / passos
            px = x0 + (x1 - x0) * t
            py = y0 + (y1 - y0) * t
            if rx0 <= px <= rx1 and ry0 <= py <= ry1:
                return True
        return False

    pontos = traco.pares()
    if len(pontos) == 1:
        return math.hypot(x1 - pontos[0][0], y1 - pontos[0][1]) <= margem
    passos = max(2, int(math.hypot(x1 - x0, y1 - y0) / max(1.0, raio / 2.0)) + 2)
    xs = [p[0] for p in pontos]
    ys = [p[1] for p in pontos]
    bx0, bx1 = min(xs) - margem, max(xs) + margem
    by0, by1 = min(ys) - margem, max(ys) + margem
    for i in range(passos + 1):
        t = i / passos
        px = x0 + (x1 - x0) * t
        py = y0 + (y1 - y0) * t
        if px < bx0 or px > bx1 or py < by0 or py > by1:
            continue
        for i2 in range(len(pontos) - 1):
            ax, ay = pontos[i2]
            bx, by = pontos[i2 + 1]
            if distancia_ponto_segmento(px, py, ax, ay, bx, by) <= margem:
                return True
    return False


def tracos_atingidos(
    tracos: Iterable[Traco], x0: float, y0: float, x1: float, y1: float, raio: float
) -> List[Traco]:
    """Retorna os traços apagados por um movimento da borracha.

    A ordem é invertida para que o histórico restaure na ordem correta.
    """
    encontrados = [t for t in tracos if _atinge_traco(t, x0, y0, x1, y1, raio)]
    encontrados.reverse()
    return encontrados


# ---------------------------------------------------------------------------
# Fracionamento (recorte parcial)
# ---------------------------------------------------------------------------


@dataclass
class Fragmentacao:
    """Resultado de passar a borracha por cima de um traço."""

    #: Partes que continuam na página (vazia quando o traço sumiu inteiro).
    restantes: List[Traco]
    #: ``True`` quando a borracha encostou no traço.
    atingido: bool
    #: ``True`` quando sobrou exatamente o traço original, sem alteração.
    intacto: bool = False


def _comprimento(pontos: Sequence[Tuple[float, float]]) -> float:
    total = 0.0
    for i in range(1, len(pontos)):
        total += math.hypot(
            pontos[i][0] - pontos[i - 1][0], pontos[i][1] - pontos[i - 1][1]
        )
    return total


def _ponto_em(
    pontos: Sequence[Tuple[float, float]], distancia: float
) -> Tuple[float, float]:
    """Ponto da polilinha que está a ``distancia`` do início."""
    resto = max(0.0, distancia)
    for i in range(1, len(pontos)):
        ax, ay = pontos[i - 1]
        bx, by = pontos[i]
        trecho = math.hypot(bx - ax, by - ay)
        if trecho <= 0.0:
            continue
        if resto <= trecho:
            t = resto / trecho
            return ax + (bx - ax) * t, ay + (by - ay) * t
        resto -= trecho
    return pontos[-1]


def _amostrar(
    pontos: Sequence[Tuple[float, float]], espacamento: float
) -> List[Tuple[float, float]]:
    """Repontua a polilinha com espaçamento fixo.

    A borracha vira uma sequência de círculos ao longo do caminho; amostrar o
    traço em passos pequenos deixa o recorte sutil sem depender do tamanho do
    segmento que veio do PDF.
    """
    if len(pontos) < 2:
        return list(pontos)
    total = _comprimento(pontos)
    if total <= 0.0:
        return [pontos[0]]
    passos = max(1, int(math.ceil(total / max(0.25, espacamento))))
    amostras = [pontos[0]]
    for i in range(1, passos):
        amostras.append(_ponto_em(pontos, total * i / passos))
    amostras.append(pontos[-1])
    return amostras


def _extrair(
    pontos: Sequence[Tuple[float, float]], inicio: float, fim: float
) -> List[Tuple[float, float]]:
    """Extrai o pedaço da polilinha entre as distâncias ``inicio`` e ``fim``."""
    inicio = max(0.0, inicio)
    fim = max(inicio, fim)
    trecho: List[Tuple[float, float]] = []
    acumulado = 0.0
    for i in range(len(pontos) - 1):
        ax, ay = pontos[i]
        bx, by = pontos[i + 1]
        comprimento = math.hypot(bx - ax, by - ay)
        if comprimento <= 0.0:
            continue
        ini_seg = acumulado
        fim_seg = acumulado + comprimento
        acumulado = fim_seg
        if fim_seg < inicio:
            continue
        if ini_seg > fim:
            break
        t0 = 0.0 if inicio <= ini_seg else (inicio - ini_seg) / comprimento
        t1 = 1.0 if fim >= fim_seg else (fim - ini_seg) / comprimento
        if t1 <= t0:
            continue
        p0 = (ax + (bx - ax) * t0, ay + (by - ay) * t0)
        p1 = (ax + (bx - ax) * t1, ay + (by - ay) * t1)
        if not trecho:
            trecho.append(p0)
        elif math.hypot(p0[0] - trecho[-1][0], p0[1] - trecho[-1][1]) > 1e-9:
            trecho.append(p0)
        trecho.append(p1)
    if not trecho:
        return []
    if len(trecho) >= 2 and math.hypot(
        trecho[-1][0] - trecho[-2][0], trecho[-1][1] - trecho[-2][1]
    ) <= 1e-9:
        trecho.pop()
    return trecho if len(trecho) >= 2 else []


def _intervalos_cobertos(
    amostras: Sequence[Tuple[float, float]],
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    raio: float,
    passo: float,
) -> List[Tuple[float, float]]:
    """Intervalos (em distância acumulada) do traço cobertos pela borracha.

    Percorre o caminho do cursor amostrando um círculo por passo e marca os
    trechos do traço que ficam dentro do alcance.
    """
    total = _comprimento(amostras)
    if total <= 0.0:
        return []

    acumuladas = [0.0]
    for i in range(1, len(amostras)):
        acumuladas.append(
            acumuladas[-1]
            + math.hypot(
                amostras[i][0] - amostras[i - 1][0],
                amostras[i][1] - amostras[i - 1][1],
            )
        )

    deslocamento = math.hypot(x1 - x0, y1 - y0)
    n = max(1, int(math.ceil(deslocamento / max(0.5, passo))))
    centros = [
        (x0 + (x1 - x0) * (i / n), y0 + (y1 - y0) * (i / n)) for i in range(n + 1)
    ]

    # ``raio`` aqui já chega como o alcance total da borracha (disco + metade
    # da largura do traço), então os intervalos não precisam de dilatação
    # extra: quem chama passa ``raio + largura / 2``.
    intervalos: List[Tuple[float, float]] = []
    for cx, cy in centros:
        inicio = None
        fim = 0
        for i, (ax, ay) in enumerate(amostras):
            if math.hypot(ax - cx, ay - cy) <= raio:
                if inicio is None:
                    inicio = i
                fim = i
            elif inicio is not None:
                intervalos.append((acumuladas[inicio], acumuladas[fim]))
                inicio = None
        if inicio is not None:
            intervalos.append((acumuladas[inicio], acumuladas[fim]))

    if not intervalos:
        return []
    intervalos.sort()
    fundidos: List[Tuple[float, float]] = [intervalos[0]]
    for ini, fim in intervalos[1:]:
        if ini <= fundidos[-1][1] + 1e-6:
            fundidos[-1] = (fundidos[-1][0], max(fundidos[-1][1], fim))
        else:
            fundidos.append((ini, fim))
    return fundidos


def _novo_como(original: Traco, pontos: Sequence[Tuple[float, float]]) -> Traco:
    """Cria um traço igual ao original, mas com outro conjunto de pontos.

    O ``id`` é novo de propósito: o histórico guarda o traço original para o
    desfazer, então as partes recortadas precisam ser objetos distintos.
    """
    novo = Traco(
        tipo=original.tipo,
        cor=original.cor,
        largura=original.largura,
        opacidade=original.opacidade,
        retangulo=original.retangulo,
        continuacao=True,
    )
    for x, y in pontos:
        novo.adicionar_ponto(x, y)
    return novo


def _recortar_fora(
    traco: Traco,
    amostras: Sequence[Tuple[float, float]],
    cobertos: Sequence[Tuple[float, float]],
    raio: float,
) -> List[Traco]:
    """Monta as partes que sobram, mantendo uma leve sobreposição no corte."""
    total = _comprimento(amostras)
    sobre = raio * _SOBREPOSICAO
    restantes: List[Traco] = []
    cursor = 0.0
    for ini, fim in cobertos:
        inicio = max(0.0, ini - sobre)
        fim_corte = min(total, fim + sobre)
        if inicio - cursor > _MINIMO:
            trecho = _extrair(amostras, cursor, inicio)
            if len(trecho) >= 2:
                restantes.append(_novo_como(traco, trecho))
        cursor = max(cursor, fim_corte)
    if total - cursor > _MINIMO:
        trecho = _extrair(amostras, cursor, total)
        if len(trecho) >= 2:
            restantes.append(_novo_como(traco, trecho))
    return restantes


def _intervalos_da_borracha(
    x0: float, y0: float, x1: float, y1: float, raio: float, passo: float
) -> List[Tuple[float, float]]:
    """Só as posições do caminho da borracha, amostradas."""
    deslocamento = math.hypot(x1 - x0, y1 - y0)
    n = max(1, int(math.ceil(deslocamento / max(0.5, passo))))
    return [(x0 + (x1 - x0) * (i / n), y0 + (y1 - y0) * (i / n)) for i in range(n + 1)]


def _fracionar_retangulo(
    traco: Traco,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    raio: float,
    margem: float,
) -> Fragmentacao:
    """Divide um marca-texto em antes/depois da faixa coberta pela borracha."""
    px0, py0, px1, py1 = (traco.pontos[0], traco.pontos[1],
                          traco.pontos[2], traco.pontos[3])
    rx0, rx1 = min(px0, px1), max(px0, px1)
    ry0, ry1 = min(py0, py1), max(py0, py1)

    # Eixo maior manda no corte: destaque deitado corta na horizontal.
    horizontal = (rx1 - rx0) >= (ry1 - ry0)
    if horizontal:
        faixa_ini, faixa_fim = rx0, rx1
        alvo_ini, alvo_fim = ry0, ry1
        posicoes = [
            cx for (cx, cy) in _intervalos_da_borracha(x0, y0, x1, y1, raio, 1.0)
            if (alvo_ini - margem) <= cy <= (alvo_fim + margem)
        ]
    else:
        faixa_ini, faixa_fim = ry0, ry1
        alvo_ini, alvo_fim = rx0, rx1
        posicoes = [
            cy for (cx, cy) in _intervalos_da_borracha(x0, y0, x1, y1, raio, 1.0)
            if (alvo_ini - margem) <= cx <= (alvo_fim + margem)
        ]
    if not posicoes:
        return Fragmentacao(restantes=[traco], atingido=True, intacto=True)

    corte_ini = min(posicoes) - margem
    corte_fim = max(posicoes) + margem
    if corte_fim <= faixa_ini or corte_ini >= faixa_fim:
        return Fragmentacao(restantes=[traco], atingido=True, intacto=True)

    # Uma leve sobreposição evita que o "antes" e o "depois" fiquem com uma
    # fresta branca na divisa quando o usuário arrasta rápido.
    sobre = raio * _SOBREPOSICAO
    restantes: List[Traco] = []
    if corte_ini - faixa_ini > _MINIMO:
        restantes.append(
            _retangulo(traco, faixa_ini, max(faixa_ini, corte_ini + sobre),
                       alvo_ini, alvo_fim, horizontal)
        )
    if faixa_fim - corte_fim > _MINIMO:
        restantes.append(
            _retangulo(traco, min(faixa_fim, corte_fim - sobre), faixa_fim,
                       alvo_ini, alvo_fim, horizontal)
        )
    return Fragmentacao(restantes=restantes, atingido=True)


def _retangulo(
    original: Traco,
    inicio: float,
    fim: float,
    alvo_ini: float,
    alvo_fim: float,
    horizontal: bool,
) -> Traco:
    """Recria o destaque com a faixa [inicio, fim] no eixo maior."""
    if horizontal:
        cantos = [inicio, alvo_ini, fim, alvo_fim]
    else:
        cantos = [alvo_ini, inicio, alvo_fim, fim]
    novo = Traco(
        tipo=original.tipo,
        cor=original.cor,
        largura=original.largura,
        opacidade=original.opacidade,
        retangulo=True,
        continuacao=True,
    )
    novo.pontos = [float(v) for v in cantos]
    return novo


def fracionar(
    traco: Traco,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    raio: float,
) -> Fragmentacao:
    """Recorta ``traco`` onde a borracha passou.

    O traço original nunca é modificado: as partes que sobram são traços
    novos (mesmo tipo, cor, largura e opacidade), prontos para substituí-lo na
    página e no JSON.
    """
    if not _atinge_traco(traco, x0, y0, x1, y1, raio):
        return Fragmentacao(restantes=[traco], atingido=False, intacto=True)

    margem = raio + traco.largura / 2.0
    passo = max(0.5, min(2.0, raio / 2.0))

    # Marca-texto: o destaque é um retângulo definido por dois cantos opostos
    # (início e fim do arrasto). Não dá para representar um furo no meio, então
    # o corte é feito no eixo maior: a borracha separa a faixa em antes/depois,
    # que é exatamente o que se espera de um marca-texto riscado ao meio.
    if traco.retangulo:
        return _fracionar_retangulo(traco, x0, y0, x1, y1, raio, margem)
    else:
        pontos = traco.pares()
        if len(pontos) < 2:
            # Clique simples (um ponto): ou some inteiro, ou não foi atingido.
            return Fragmentacao(restantes=[], atingido=True)
        amostras = _amostrar(pontos, passo)

    cobertos = _intervalos_cobertos(amostras, x0, y0, x1, y1, margem, passo)
    if not cobertos:
        # Encostou, mas só raspou a beirada: mantém como está.
        return Fragmentacao(restantes=[traco], atingido=True, intacto=True)

    # O recorte é feito sobre os pontos ORIGINAIS: a amostragem serviu só para
    # achar os intervalos (as amostras ficam exatamente sobre a polilinha, logo
    # a distância acumulada é a mesma). Assim o JSON não incha com pontos
    # extras e o traço mantém a forma que o usuário desenhou.
    restantes = _recortar_fora(traco, pontos, cobertos, raio)
    return Fragmentacao(restantes=restantes, atingido=True)


# ---------------------------------------------------------------------------
# Junção dos cacos
# ---------------------------------------------------------------------------

#: Pontas mais próximas que isso (em pontos) são consideradas contínuas.
_JUNCAO = 1.2


def _ponta(traco: Traco, final: bool) -> Tuple[float, float]:
    pontos = traco.pares()
    return pontos[-1] if final else pontos[0]


def _distancia_pontas(a: Traco, b: Traco, inverter_a: bool, inverter_b: bool) -> float:
    """Distância entre as pontas que ficariam encostadas ao juntar."""
    p = _ponta(a, not inverter_a)   # se inverte a, a ponta final é a inicial
    q = _ponta(b, inverter_b)       # se inverte b, a ponta inicial é a final
    return math.hypot(p[0] - q[0], p[1] - q[1])


def _unir(a: Traco, b: Traco, inverter_a: bool, inverter_b: bool) -> Traco:
    pontos_a = list(reversed(a.pares())) if inverter_a else a.pares()
    pontos_b = list(reversed(b.pares())) if inverter_b else b.pares()
    pontos = pontos_a + pontos_b
    novo = Traco(
        tipo=a.tipo,
        cor=a.cor,
        largura=a.largura,
        opacidade=a.opacidade,
        retangulo=a.retangulo,
        continuacao=a.continuacao,
    )
    for x, y in pontos:
        novo.adicionar_ponto(x, y)
    return novo


def juntar_partes(tracos: Iterable[Traco], tolerancia: float = _JUNCAO) -> List[Traco]:
    """Junta as partes de um mesmo traço que ficaram separadas por um corte.

    Sem isso, cada passada da borracha partiria a linha em pedaços cada vez
    menores (o desenho é o mesmo, mas o JSON incharia e o Ctrl+Z ficaria
    confuso). Partes com pontas a menos de ``tolerancia`` são remontadas.
    """
    lista = [t for t in tracos]
    mudou = True
    while mudou and len(lista) > 1:
        mudou = False
        for i in range(len(lista)):
            if mudou:
                break
            for j in range(i + 1, len(lista)):
                a, b = lista[i], lista[j]
                if a.tipo is not b.tipo or a.retangulo or b.retangulo:
                    continue
                if abs(a.largura - b.largura) > 1e-6 or a.cor != b.cor:
                    continue
                melhor: Optional[Tuple[float, bool, bool]] = None
                for inv_a in (False, True):
                    for inv_b in (False, True):
                        d = _distancia_pontas(a, b, inv_a, inv_b)
                        if d <= tolerancia and (melhor is None or d < melhor[0]):
                            melhor = (d, inv_a, inv_b)
                if melhor is None:
                    continue
                unido = _unir(a, b, melhor[1], melhor[2])
                lista = [t for k, t in enumerate(lista) if k != i and k != j] + [unido]
                mudou = True
                break
    return lista

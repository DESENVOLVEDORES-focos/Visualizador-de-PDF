"""Borracha: apaga APENAS as anotações do usuário, nunca o PDF.

Estratégia: as anotações que estiverem sob o cursor são removidas de
verdade (e registradas no histórico, portanto podem ser restauradas com
Ctrl+Z). Como o fundo é a página do PDF, nada do conteúdo original é
alterado.
"""

from __future__ import annotations

import math
from typing import Iterable, List

from anotacoes.modelos import Traco


def distancia_ponto_segmento(
    px: float, py: float, x1: float, y1: float, x2: float, y2: float
) -> float:
    dx, dy = x2 - x1, y2 - y1
    if dx == 0.0 and dy == 0.0:
        return math.hypot(px - x1, py - y1)
    t = ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def _atinge_traco(traco: Traco, x0: float, y0: float, x1: float, y1: float, raio: float) -> bool:
    """Verifica se o segmento (x0,y0)-(x1,y1) do cursor toca o traço."""
    if traco.vazio:
        return False
    margem = raio + traco.largura / 2.0

    if traco.retangulo:
        rx0, ry0 = traco.pontos[0], traco.pontos[1]
        rx1, ry1 = traco.pontos[2], traco.pontos[3]
        rx0, rx1 = min(rx0, rx1) - margem, max(rx0, rx1) + margem
        ry0, ry1 = min(ry0, ry1) - margem, max(ry0, ry1) + margem
        # Amostra o caminho do cursor dentro da caixa expandida.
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
    # Varredura: amostra o traço do cursor e verifica os segmentos do traço.
    passos = max(2, int(math.hypot(x1 - x0, y1 - y0) / max(1.0, raio / 2.0)) + 2)
    # Atalho: caixa envolvente do traço.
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

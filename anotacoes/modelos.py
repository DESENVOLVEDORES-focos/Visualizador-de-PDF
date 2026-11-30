"""Modelos de dados das anotações.

Este pacote não depende de Qt: trabalha apenas com coordenadas de "página
exibida" (display), ou seja, a página do PDF já com a rotação aplicada, com
origem no canto superior esquerdo, medida em pontos PDF (1 pt = 1/72 in).

Um traço é armazenado como uma lista achatada ``[x0, y0, x1, y1, ...]`` para
economizar espaço em disco e serializar rapidamente.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, Iterable, List, Sequence

# ---------------------------------------------------------------------------
# Tipos de anotação
# ---------------------------------------------------------------------------


class TipoAnotacao(str, Enum):
    CANETA = "caneta"
    MARCA_TEXTO = "marca_texto"
    BORRACHA = "borracha"

    def __str__(self) -> str:  # pragma: no cover - conveniência
        return self.value


#: Espessura (em pontos) de cada linha da borracha.
PASSO_BORRACHA = 3.0

#: Opacidade do marca-texto.
#:
#: Precisa ser alta o bastante para o destaque saltar aos olhos e baixa o
#: suficiente para o texto do PDF continuar legível por baixo. 0,55 é o ponto
#: em que as cores quentes da paleta ficam visíveis sobre página branca sem
#: esconder o enunciado. Traços já salvos guardam a própria opacidade no JSON;
#: este valor vale para as marcações novas e é usado ao desenhar quando o
#: arquivo não traz o campo.
OPACIDADE_MARCA_TEXTO = 0.55


@dataclass
class Traco:
    """Um traço desenhado pelo usuário em uma página do documento."""

    tipo: TipoAnotacao
    cor: str
    largura: float
    pontos: List[float] = field(default_factory=list)
    opacidade: float = 1.0
    # Caminho fechado (retângulo) -- usado pelo marca-texto.
    retangulo: bool = False
    # Traço da borracha cobrindo também a metade anterior do intervalo.
    continuacao: bool = False
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    criado_em: float = field(default_factory=time.time)

    # -- construtores -------------------------------------------------------

    @classmethod
    def caneta(
        cls,
        cor: str,
        largura: float,
        primeiro_ponto: Sequence[float] = (),
    ) -> "Traco":
        return cls(
            tipo=TipoAnotacao.CANETA,
            cor=cor,
            largura=float(largura),
            opacidade=1.0,
            pontos=[float(v) for v in primeiro_ponto],
        )

    @classmethod
    def marca_texto(cls, cor: str, largura: float) -> "Traco":
        # Mínimo de 2 linhas de caneta para o destaque nunca virar um fio.
        return cls(
            tipo=TipoAnotacao.MARCA_TEXTO,
            cor=cor,
            largura=max(float(largura), 6.0),
            opacidade=OPACIDADE_MARCA_TEXTO,
            retangulo=True,
        )

    @classmethod
    def borracha(cls, largura: float, primeiro_ponto: Sequence[float] = ()) -> "Traco":
        return cls(
            tipo=TipoAnotacao.BORRACHA,
            cor="#ffffff",
            largura=max(float(largura), 2.0),
            opacidade=1.0,
            pontos=[float(v) for v in primeiro_ponto],
        )

    # -- geometria ----------------------------------------------------------

    def adicionar_ponto(self, x: float, y: float) -> None:
        self.pontos.extend((float(x), float(y)))

    def adicionar_ultimo_ponto(self) -> None:
        """Duplica o último ponto (usado no clique sem arrastar)."""
        if self.pontos:
            self.pontos.extend(self.pontos[-2:])

    @property
    def vazio(self) -> bool:
        return len(self.pontos) < 2

    def pares(self) -> List[tuple[float, float]]:
        p = self.pontos
        return [(p[i], p[i + 1]) for i in range(0, len(p) - 1, 2)]

    def _segmentos(self) -> Iterable[tuple[float, float, float, float]]:
        p = self.pontos
        for i in range(0, len(p) - 3, 2):
            yield p[i], p[i + 1], p[i + 2], p[i + 3]

    def limites(self) -> tuple[float, float, float, float] | None:
        """Retorna ``(x0, y0, x1, y1)`` da área ocupada pelo traço."""
        if self.vazio:
            return None
        if self.retangulo:
            xs = self.pontos[0::2]
            ys = self.pontos[1::2]
            return min(xs), min(ys), max(xs), max(ys)
        meia = self.largura / 2.0
        xs = self.pontos[0::2]
        ys = self.pontos[1::2]
        return (
            min(xs) - meia,
            min(ys) - meia,
            max(xs) + meia,
            max(ys) + meia,
        )

    def contem(self, x: float, y: float) -> bool:
        """Teste de colisão ponto <-> traço (com folga generosa)."""
        if self.vazio:
            return False
        if self.retangulo:
            x0, y0, x1, y1 = self.limites()  # type: ignore[misc]
            folga = 2.0
            return (
                x0 - folga <= x <= x1 + folga and y0 - folga <= y <= y1 + folga
            )
        folga = self.largura / 2.0 + 3.0
        for x1_, y1_, x2_, y2_ in self._segmentos():
            if _distancia_ponto_segmento(x, y, x1_, y1_, x2_, y2_) <= folga:
                return True
        # Traço com um único ponto (clique simples)
        if len(self.pontos) == 2:
            return _distancia(x, y, self.pontos[0], self.pontos[1]) <= folga
        return False

    # -- serialização -------------------------------------------------------

    def para_dict(self) -> Dict[str, Any]:
        return {
            "t": self.tipo.value,
            "c": self.cor,
            "l": round(self.largura, 2),
            "p": [round(v, 2) for v in self.pontos],
            "o": self.opacidade,
            **({"r": 1} if self.retangulo else {}),
            **({"k": 1} if self.continuacao else {}),
            "id": self.id,
            "ts": round(self.criado_em, 3),
        }

    @classmethod
    def de_dict(cls, dados: Dict[str, Any]) -> "Traco":
        tipo = TipoAnotacao(dados.get("t", TipoAnotacao.CANETA.value))
        return cls(
            tipo=tipo,
            cor=str(dados.get("c", "#000000")),
            largura=float(dados.get("l", 2.0)),
            pontos=[float(v) for v in dados.get("p", [])],
            opacidade=float(dados.get("o", 1.0)),
            retangulo=bool(dados.get("r", False)),
            continuacao=bool(dados.get("k", False)),
            id=str(dados.get("id", uuid.uuid4().hex)),
            criado_em=float(dados.get("ts", time.time())),
        )


def _distancia(x1: float, y1: float, x2: float, y2: float) -> float:
    return ((x1 - x2) ** 2 + (y1 - y2) ** 2) ** 0.5


def _distancia_ponto_segmento(
    px: float, py: float, x1: float, y1: float, x2: float, y2: float
) -> float:
    dx = x2 - x1
    dy = y2 - y1
    if dx == 0.0 and dy == 0.0:
        return _distancia(px, py, x1, y1)
    t = ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    return _distancia(px, py, x1 + t * dx, y1 + t * dy)


@dataclass
class PaginaAnotada:
    """Conjunto de traços de uma página."""

    largura: float = 0.0
    altura: float = 0.0
    tracos: List[Traco] = field(default_factory=list)

    @property
    def vazia(self) -> bool:
        return not self.tracos

    def adicionar(self, traco: Traco) -> None:
        self.tracos.append(traco)

    def remover(self, traco: Traco) -> bool:
        try:
            self.tracos.remove(traco)
            return True
        except ValueError:  # pragma: no cover - proteção
            return False

    def para_dict(self) -> Dict[str, Any]:
        return {
            "l": round(self.largura, 2),
            "a": round(self.altura, 2),
            "tracos": [t.para_dict() for t in self.tracos],
        }

    @classmethod
    def de_dict(cls, dados: Dict[str, Any]) -> "PaginaAnotada":
        return cls(
            largura=float(dados.get("l", 0.0)),
            altura=float(dados.get("a", 0.0)),
            tracos=[Traco.de_dict(d) for d in dados.get("tracos", [])],
        )


@dataclass
class DocumentoAnotado:
    """Todas as anotações de um PDF, indexadas por número de página (0-based)."""

    caminho: str = ""
    paginas: Dict[int, PaginaAnotada] = field(default_factory=dict)
    criado_em: float = field(default_factory=time.time)
    modificado_em: float = field(default_factory=time.time)
    versao: int = 1
    #: Posição (0..1) de rolagem vertical dentro da página, ao sair do documento.
    rolagem: Dict[int, float] = field(default_factory=dict)

    def pagina(self, numero: int) -> PaginaAnotada:
        pagina = self.paginas.get(numero)
        if pagina is None:
            pagina = PaginaAnotada()
            self.paginas[numero] = pagina
        return pagina

    def total_tracos(self) -> int:
        return sum(len(p.tracos) for p in self.paginas.values())

    @property
    def vazio(self) -> bool:
        return self.total_tracos() == 0

    def para_dict(self) -> Dict[str, Any]:
        return {
            "versao": self.versao,
            "caminho": self.caminho,
            "criado_em": round(self.criado_em, 3),
            "modificado_em": round(self.modificado_em, 3),
            "rolagem": {str(k): round(v, 4) for k, v in self.rolagem.items()},
            "paginas": {str(k): v.para_dict() for k, v in sorted(self.paginas.items())},
        }

    @classmethod
    def de_dict(cls, dados: Dict[str, Any]) -> "DocumentoAnotado":
        paginas = {
            int(k): PaginaAnotada.de_dict(v)
            for k, v in (dados.get("paginas") or {}).items()
        }
        rolagem = {
            int(k): float(v) for k, v in (dados.get("rolagem") or {}).items()
        }
        return cls(
            caminho=str(dados.get("caminho", "")),
            paginas=paginas,
            criado_em=float(dados.get("criado_em", time.time())),
            modificado_em=float(dados.get("modificado_em", time.time())),
            versao=int(dados.get("versao", 1)),
            rolagem=rolagem,
        )

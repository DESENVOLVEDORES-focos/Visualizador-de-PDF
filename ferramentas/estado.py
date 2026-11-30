"""Definição das ferramentas de anotação e estado compartilhado delas."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List

from anotacoes.modelos import TipoAnotacao


@dataclass(frozen=True)
class DefinicaoFerramenta:
    identificador: str
    nome: str
    icone: str
    atalho: str
    dica: str
    desenha: bool = True
    tipo: TipoAnotacao | None = None


FERRAMENTAS: List[DefinicaoFerramenta] = [
    DefinicaoFerramenta(
        "mao",
        "Mover",
        "mao",
        "H",
        "Arraste a página para navegar (atalho: H)",
        desenha=False,
    ),
    DefinicaoFerramenta(
        "caneta",
        "Caneta",
        "caneta",
        "P",
        "Escreva e desenhe livremente sobre a prova (atalho: P)",
        tipo=TipoAnotacao.CANETA,
    ),
    DefinicaoFerramenta(
        "marca_texto",
        "Marca-texto",
        "marca_texto",
        "M",
        "Arraste para destacar trechos do enunciado (atalho: M)",
        tipo=TipoAnotacao.MARCA_TEXTO,
    ),
    DefinicaoFerramenta(
        "borracha",
        "Borracha",
        "borracha",
        "B",
        "Arraste sobre suas anotações para apagá-las (atalho: B)",
        tipo=TipoAnotacao.BORRACHA,
    ),
]

FERRAMENTA_POR_ID: Dict[str, DefinicaoFerramenta] = {f.identificador: f for f in FERRAMENTAS}

#: Paleta compartilhada entre caneta e marca-texto.
CORES_CANETA = [
    ("Prata", "#8d99ab"),
    ("Preto", "#111827"),
    ("Vermelho", "#e11d48"),
    ("Azul", "#2563eb"),
    ("Verde", "#16a34a"),
    ("Laranja", "#ea580c"),
    ("Roxo", "#7c3aed"),
]

#: Paleta do marca-texto: cores mais saturadas que a versão pastel anterior.
#: Como o destaque é desenhado translúcido (``OPACIDADE_MARCA_TEXTO``), o tom
#: de origem precisa ser forte para o resultado final ficar visível — tanto na
#: página branca quanto sobre o texto.
CORES_MARCA_TEXTO = [
    ("Amarelo", "#ffc400"),
    ("Verde", "#4ade80"),
    ("Ciano", "#22d3ee"),
    ("Rosa", "#fb7185"),
    ("Laranja", "#ff9f1c"),
    ("Roxo", "#a78bfa"),
]

ESPESSURAS_CANETA = [
    ("Fina", 1.5),
    ("Média", 2.5),
    ("Grossa", 4.5),
    ("Extra grossa", 7.0),
]

ESPESSURAS_BORRACHA = [
    ("Pequena", 10.0),
    ("Média", 18.0),
    ("Grande", 32.0),
    ("Extra grande", 56.0),
]

ESPESSURAS_MARCA_TEXTO = [
    ("Fina", 10.0),
    ("Média", 16.0),
    ("Grossa", 24.0),
]


@dataclass
class EstadoFerramentas:
    """Estado atual das ferramentas, compartilhado com a tela do PDF."""

    ferramenta: str = "caneta"
    cores: Dict[str, str] = field(
        default_factory=lambda: {
            "caneta": "#111827",
            "marca_texto": "#ffe066",
        }
    )
    espessuras: Dict[str, float] = field(
        default_factory=lambda: {
            "caneta": 2.5,
            "marca_texto": 16.0,
            "borracha": 18.0,
        }
    )
    _ouvintes: List[Callable[[], None]] = field(default_factory=list)

    def alterar(self) -> None:
        for ouvinte in list(self._ouvintes):
            try:
                ouvinte()
            except Exception:  # pragma: no cover - proteção
                pass

    def ao_mudar(self, callback: Callable[[], None]) -> None:
        self._ouvintes.append(callback)

    # -- consultas ----------------------------------------------------------

    def definicao(self) -> DefinicaoFerramenta:
        return FERRAMENTA_POR_ID.get(self.ferramenta, FERRAMENTAS[0])

    @property
    def desenha(self) -> bool:
        return self.definicao().desenha

    def cor_atual(self) -> str:
        return self.cores.get(self.ferramenta, "#111827")

    def espessura_atual(self) -> float:
        return self.espessuras.get(self.ferramenta, 2.5)

    def definir_ferramenta(self, identificador: str) -> None:
        if identificador in FERRAMENTA_POR_ID and identificador != self.ferramenta:
            self.ferramenta = identificador
            self.alterar()

    def definir_cor(self, ferramenta: str, cor: str) -> None:
        if self.cores.get(ferramenta) != cor:
            self.cores[ferramenta] = cor
            self.alterar()

    def definir_espessura(self, ferramenta: str, valor: float) -> None:
        if self.espessuras.get(ferramenta) != valor:
            self.espessuras[ferramenta] = float(valor)
            self.alterar()

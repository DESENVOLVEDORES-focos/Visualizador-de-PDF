"""Histórico de ações (desfazer / refazer) — independente de Qt."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional

from .modelos import Traco


class Operacao(str, Enum):
    ADICIONAR = "adicionar"
    REMOVER = "remover"
    #: Troca um traço por partes (borracha parcial): ``traco`` sai de cena e
    #: ``substitutos`` entram no lugar dele espalhados por ``paginas``.
    SUBSTITUIR = "substituir"


@dataclass
class Comando:
    """Uma alteração de anotação que pode ser desfeita.

    Para ``SUBSTITUIR``, ``paginas`` guarda a página de cada substituto (o
    índice ``i`` de ``paginas`` corresponde ao substituto ``i``). Nos demais
    casos só ``pagina`` é usada.
    """

    operacao: Operacao
    pagina: int
    traco: Traco
    substitutos: List[Traco] = field(default_factory=list)
    paginas: List[int] = field(default_factory=list)
    #: Traços removidos junto com ``traco`` (uma passada da borracha que
    #: atingiu várias linhas é desfeita de uma vez só).
    outros: List[Traco] = field(default_factory=list)


class HistoricoAcoes:
    """Pilhas de desfazer/refazer com limite de memória configurável."""

    def __init__(self, limite: int = 400) -> None:
        self._desfazer: List[Comando] = []
        self._refazer: List[Comando] = []
        self._limite = max(1, int(limite))
        self.ao_mudar = None  # callback opcional: Callable[[], None]

    # -- estado -------------------------------------------------------------

    @property
    def pode_desfazer(self) -> bool:
        return bool(self._desfazer)

    @property
    def pode_refazer(self) -> bool:
        return bool(self._refazer)

    def limpar(self) -> None:
        self._desfazer.clear()
        self._refazer.clear()
        self._notificar()

    def _notificar(self) -> None:
        if callable(self.ao_mudar):
            self.ao_mudar()

    # -- registro -----------------------------------------------------------

    def registrar(self, comando: Comando) -> None:
        self._desfazer.append(comando)
        self._refazer.clear()
        if len(self._desfazer) > self._limite:
            # Descarta os comandos mais antigos para conter o uso de memória.
            del self._desfazer[: len(self._desfazer) - self._limite]
        self._notificar()

    def registrar_traco(self, pagina: int, traco: Traco) -> None:
        self.registrar(Comando(Operacao.ADICIONAR, pagina, traco))

    def registrar_remocao(self, pagina: int, traco: Traco) -> None:
        self.registrar(Comando(Operacao.REMOVER, pagina, traco))

    def registrar_substituicao(
        self,
        traco: Traco,
        substitutos: List[Traco],
        pagina: int,
        paginas: Optional[List[int]] = None,
    ) -> None:
        """Registra a troca de ``traco`` pelas partes que sobraram.

        As partes vivem na página ``pagina``; ``paginas`` só é necessário
        quando alguma parte caiu em outra página (traço que atravessa a
        divisa) e deve ter o mesmo tamanho de ``substitutos``.
        """
        lista = list(paginas) if paginas is not None else [pagina] * len(substitutos)
        if len(lista) != len(substitutos):
            lista = [pagina] * len(substitutos)
        self.registrar(
            Comando(
                Operacao.SUBSTITUIR,
                pagina,
                traco,
                substitutos=list(substitutos),
                paginas=lista,
            )
        )

    def registrar_substituicao_lote(
        self,
        originais: List[Traco],
        substitutos: List[Traco],
        pagina: int,
        paginas: Optional[List[int]] = None,
    ) -> None:
        """Registra uma passada da borracha que atingiu vários traços.

        ``originais`` são os traços como estavam antes (o primeiro vira
        ``traco`` e os demais vão para ``outros``); ``substitutos`` são todas
        as partes que sobraram.
        """
        if not originais:
            return
        lista = list(paginas) if paginas is not None else [pagina] * len(substitutos)
        if len(lista) != len(substitutos):
            lista = [pagina] * len(substitutos)
        self.registrar(
            Comando(
                Operacao.SUBSTITUIR,
                pagina,
                originais[0],
                substitutos=list(substitutos),
                paginas=lista,
                outros=list(originais[1:]),
            )
        )

    # -- navegação ----------------------------------------------------------

    def desfazer(self) -> Optional[Comando]:
        if not self._desfazer:
            return None
        comando = self._desfazer.pop()
        self._refazer.append(comando)
        self._notificar()
        return comando

    def refazer(self) -> Optional[Comando]:
        if not self._refazer:
            return None
        comando = self._refazer.pop()
        self._desfazer.append(comando)
        self._notificar()
        return comando

    def __len__(self) -> int:  # pragma: no cover - conveniência
        return len(self._desfazer)

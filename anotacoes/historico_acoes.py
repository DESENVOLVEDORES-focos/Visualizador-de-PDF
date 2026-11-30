"""Histórico de ações (desfazer / refazer) — independente de Qt."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import List, Optional

from .modelos import Traco


class Operacao(str, Enum):
    ADICIONAR = "adicionar"
    REMOVER = "remover"


@dataclass
class Comando:
    """Uma alteração de anotação que pode ser desfeita."""

    operacao: Operacao
    pagina: int
    traco: Traco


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

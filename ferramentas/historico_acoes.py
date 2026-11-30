"""Reexportação do histórico de ações.

O histórico é implementado em :mod:`anotacoes.historico_acoes` (código puro,
sem Qt e testável isoladamente). Este módulo existe para que quem procure o
histórico na pasta de ferramentas o encontre no lugar esperado.
"""

from anotacoes.historico_acoes import Comando, HistoricoAcoes, Operacao

__all__ = ["Comando", "HistoricoAcoes", "Operacao"]

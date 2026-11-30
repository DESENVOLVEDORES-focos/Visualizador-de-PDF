"""Renderização de páginas em segundo plano, com cache em memória.

A renderização acontece fora da thread da interface, então a janela nunca
"congela" ao abrir documentos grandes ou ao aplicar zoom. As páginas são
renderizadas em resolução nativa (levando em conta telas de alta densidade)
para que o texto continue nítido em qualquer nível de zoom.
"""

from __future__ import annotations

import sys
import threading
import time
from collections import OrderedDict
from typing import Dict, List, Optional, Tuple

import pymupdf
from PySide6.QtCore import QMutex, QThread, QWaitCondition, Signal
from PySide6.QtGui import QImage

Chave = Tuple[int, float]


class _Trabalho:
    __slots__ = ("pagina", "escala", "prioridade", "ordem")

    def __init__(self, pagina: int, escala: float, prioridade: int, ordem: int) -> None:
        self.pagina = pagina
        self.escala = escala
        self.prioridade = prioridade
        self.ordem = ordem

    @property
    def chave(self) -> Chave:
        return (self.pagina, self.escala)


class Renderizador(QThread):
    """Thread de renderização de páginas.

    Sinais:
        imagem_pronta (pagina, escala, QImage)
        falha (pagina, mensagem)
    """

    imagem_pronta = Signal(int, float, object)
    falha = Signal(int, str)

    #: Tempo (s) sem trabalho antes de liberar o documento interno.
    TEMPO_OCIOSO = 12.0

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._mutex = QMutex()
        self._condicao = QWaitCondition()
        self._trabalhos: List[_Trabalho] = []
        self._parar = False
        self._caminho: Optional[str] = None
        self._documento: Optional[pymupdf.Document] = None
        self._contador = 0
        self._pendentes: Dict[Chave, bool] = {}
        self._ultimo_movimento = time.monotonic()
        self._mutex_memoria = threading.Lock()
        self._cache: "OrderedDict[Chave, QImage]" = OrderedDict()
        self._bytes_cache = 0
        self._bytes_maximos = 320 * 1024 * 1024  # ~320 MB de bitmaps

    # ------------------------------------------------------------------ API

    def iniciar(self) -> None:
        if not self.isRunning():
            self.start()

    def definir_documento(self, caminho: Optional[str]) -> None:
        """Troca o documento (seguro: a thread troca quando estiver livre)."""
        self._mutex.lock()
        self._caminho = caminho
        self._trabalhos.clear()
        self._pendentes.clear()
        self._condicao.wakeAll()
        self._mutex.unlock()
        self.limpar_cache()

    def solicitar(self, pagina: int, escala: float, prioridade: int = 5) -> Optional[QImage]:
        """Pede uma página. Retorna a imagem se já estiver no cache."""
        escala = round(float(escala), 4)
        chave = (int(pagina), escala)
        with self._mutex_memoria:
            imagem = self._cache.get(chave)
            if imagem is not None:
                self._cache.move_to_end(chave)
                return imagem
        self._mutex.lock()
        if not any(t.pagina == chave[0] and t.escala == chave[1] for t in self._trabalhos):
            self._contador += 1
            self._trabalhos.append(
                _Trabalho(chave[0], chave[1], int(prioridade), self._contador)
            )
            self._trabalhos.sort(key=lambda t: (t.prioridade, t.ordem))
        self._ultimo_movimento = time.monotonic()
        self._condicao.wakeAll()
        self._mutex.unlock()
        return None

    def requisitar_prioridades(self, pedidos: List[Tuple[int, float, int]]) -> None:
        """Substitui a fila por um conjunto de pedidos, do mais urgente ao menos."""
        novos: List[_Trabalho] = []
        for _, (pagina, escala, prioridade) in enumerate(pedidos):
            self._contador += 1
            novos.append(
                _Trabalho(int(pagina), round(float(escala), 4), int(prioridade), self._contador)
            )
        self._mutex.lock()
        self._trabalhos = sorted(novos, key=lambda t: (t.prioridade, t.ordem))
        self._ultimo_movimento = time.monotonic()
        self._condicao.wakeAll()
        self._mutex.unlock()

    def cancelar(self) -> None:
        """Esvazia a fila (usado em mudanças bruscas de zoom)."""
        self._mutex.lock()
        self._trabalhos.clear()
        self._mutex.unlock()

    def cache(self, pagina: int, escala: float) -> Optional[QImage]:
        chave = (int(pagina), round(float(escala), 4))
        with self._mutex_memoria:
            imagem = self._cache.get(chave)
            if imagem is not None:
                self._cache.move_to_end(chave)
                return imagem
        return None

    def melhor_imagem(self, pagina: int, escala: float) -> Optional[Tuple[QImage, float]]:
        """Melhor imagem disponível para a página: exata ou a mais próxima.

        Prefere a escala exata; se não houver, usa a maior escala em cache
        abaixo da pedida (para ampliar um pouco sem borrar). Se só existir
        uma imagem acima da pedida, ela também serve (reduzir mantém nítido).
        """
        escala = round(float(escala), 4)
        exata = self.cache(pagina, escala)
        if exata is not None:
            return exata, escala
        with self._mutex_memoria:
            candidatas = [c for c in self._cache if c[0] == pagina]
            if not candidatas:
                return None
            abaixo = [c for c in candidatas if c[1] <= escala]
            if abaixo:
                chave = max(abaixo, key=lambda c: c[1])
            else:
                chave = min(candidatas, key=lambda c: c[1])
            imagem = self._cache.get(chave)
            if imagem is not None:
                self._cache.move_to_end(chave)
                return imagem, chave[1]
        return None

    def limpar_cache(self) -> None:
        with self._mutex_memoria:
            self._cache.clear()
            self._bytes_cache = 0

    def encerrar(self) -> None:
        self._mutex.lock()
        self._parar = True
        self._condicao.wakeAll()
        self._mutex.unlock()
        if self.isRunning():
            self.wait(3000)

    # -- cache --------------------------------------------------------------

    def _guardar_no_cache(self, chave: Chave, imagem: QImage) -> None:
        with self._mutex_memoria:
            antiga = self._cache.pop(chave, None)
            if antiga is not None:
                self._bytes_cache -= antiga.sizeInBytes()
            self._cache[chave] = imagem
            self._bytes_cache += imagem.sizeInBytes()
            while self._bytes_cache > self._bytes_maximos and len(self._cache) > 1:
                _, descartada = self._cache.popitem(last=False)
                self._bytes_cache -= descartada.sizeInBytes()

    # -- thread -------------------------------------------------------------

    def _abrir_documento_interno(self) -> bool:
        if self._documento is not None and not self._documento.is_closed:
            return True
        if not self._caminho:
            return False
        try:
            self._documento = pymupdf.open(self._caminho)
            return True
        except Exception as erro:  # pragma: no cover - erro de disco
            print(f"[renderizador] falha ao reabrir documento: {erro}", file=sys.stderr)
            self._documento = None
            return False

    def _fechar_documento_interno(self) -> None:
        if self._documento is not None:
            try:
                self._documento.close()
            except Exception:  # pragma: no cover
                pass
            self._documento = None

    def run(self) -> None:  # noqa: C901 - laço principal
        while True:
            self._mutex.lock()
            trabalho: Optional[_Trabalho] = None
            if self._parar:
                self._mutex.unlock()
                break
            if not self._trabalhos:
                ocioso = time.monotonic() - self._ultimo_movimento > self.TEMPO_OCIOSO
                self._mutex.unlock()
                if ocioso:
                    # Libera a memória do documento após um período parado.
                    self._fechar_documento_interno()
                    if self._caminho is None:
                        self.limpar_cache()
                self._mutex.lock()
                if not self._trabalhos and not self._parar:
                    self._condicao.wait(self._mutex, 1000)
                self._mutex.unlock()
                continue
            trabalho = self._trabalhos.pop(0)
            caminho = self._caminho
            self._mutex.unlock()

            if trabalho is None or caminho is None:
                continue
            chave = trabalho.chave
            if self.cache(*chave) is not None:
                continue
            imagem = self._renderizar(chave[0], chave[1])
            if imagem is not None:
                self._guardar_no_cache(chave, imagem)
                self.imagem_pronta.emit(chave[0], chave[1], imagem)
            else:
                self.falha.emit(chave[0], "Não foi possível renderizar a página.")

    def _renderizar(self, pagina: int, escala: float) -> Optional[QImage]:
        if not self._abrir_documento_interno():
            return None
        assert self._documento is not None
        try:
            matriz = pymupdf.Matrix(escala, escala)
            pix = self._documento[pagina].get_pixmap(
                matrix=matriz, alpha=False, annots=True
            )
        except Exception as erro:  # pragma: no cover - página problemática
            print(f"[renderizador] erro na página {pagina}: {erro}", file=sys.stderr)
            return None
        # Copia os bytes para uma QImage independente do buffer do PyMuPDF.
        dados = bytes(pix.samples)
        imagem = QImage(
            dados, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888
        ).copy()
        del pix
        return imagem

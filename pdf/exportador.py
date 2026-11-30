"""Exportação de uma cópia do PDF com as anotações incorporadas.

Estratégia (validada por testes com as quatro rotações e com páginas
recortadas por CropBox):

1. Cada anotação é guardada no espaço "exibido" (página já rotacionada).
2. Para desenhar com a API de desenho do PyMuPDF, que trabalha no espaço
   **sem rotação** e relativo à CropBox, a rotação da página é zerada
   temporariamente e as coordenadas são convertidas por ``display_para_crua``.
3. Os desenhos são vetoriais (linhas, polilinhas e retângulos), sem rasterizar
   o documento — o texto original continua nítido e selecionável.
4. O PDF original nunca é sobrescrito: o arquivo é aberto, alterado em
   memória e salvo em um caminho novo.
"""

from __future__ import annotations

import os
from typing import Callable, Optional

import pymupdf

from anotacoes.modelos import DocumentoAnotado, TipoAnotacao, Traco

from .coordenadas import display_para_crua, retangulo_display_para_crua


class ErroExportacao(Exception):
    """Falha amigável durante a exportação."""


def _cor_rgb(cor: str) -> tuple[float, float, float]:
    """Converte '#RRGGBB' (ou '#RGB') em uma tupla de floats 0..1."""
    texto = (cor or "#000000").strip().lstrip("#")
    if len(texto) == 3:
        texto = "".join(c * 2 for c in texto)
    if len(texto) < 6:
        texto = "000000"
    try:
        r = int(texto[0:2], 16) / 255.0
        g = int(texto[2:4], 16) / 255.0
        b = int(texto[4:6], 16) / 255.0
    except ValueError:
        r = g = b = 0.0
    return r, g, b


def _desenhar_traco(page: pymupdf.Page, traco: Traco, rotacao: int, largura: float, altura: float) -> None:
    """Desenha um traço já convertido para o espaço sem rotação."""
    pontos = traco.pares()
    if not pontos:
        return
    cor = _cor_rgb(traco.cor)
    opacidade = max(0.0, min(1.0, float(traco.opacidade)))
    largura_traco = max(0.1, float(traco.largura))

    if traco.retangulo:
        x0, y0 = pontos[0]
        x1, y1 = pontos[-1]
        rx0, ry0, rx1, ry1 = retangulo_display_para_crua(
            min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1),
            rotacao, largura, altura,
        )
        if rx1 - rx0 < 0.3 or ry1 - ry0 < 0.3:
            return
        page.draw_rect(
            pymupdf.Rect(rx0, ry0, rx1, ry1),
            color=None,
            fill=cor,
            fill_opacity=opacidade,
            overlay=True,
        )
        return

    cru = [
        display_para_crua(x, y, rotacao, largura, altura)
        for (x, y) in pontos
    ]
    if len(cru) == 1:
        x, y = cru[0]
        meia = largura_traco / 2.0
        page.draw_line(
            pymupdf.Point(x - meia, y),
            pymupdf.Point(x + meia, y),
            color=cor,
            width=largura_traco,
            lineCap=1,
            stroke_opacity=opacidade,
            overlay=True,
        )
        return
    page.draw_polyline(
        [pymupdf.Point(x, y) for (x, y) in cru],
        color=cor,
        width=largura_traco,
        lineCap=1,
        lineJoin=1,
        stroke_opacity=opacidade,
        overlay=True,
    )


def _aplicar_anotacoes(page: pymupdf.Page, pagina_anotada) -> int:
    if pagina_anotada is None or pagina_anotada.vazia:
        return 0
    rotacao = int(page.rotation) % 360
    # Desenha no espaço cru: zera a rotação, desenha e restaura no final.
    page.set_rotation(0)
    try:
        cru = page.cropbox
        largura, altura = cru.width, cru.height
        total = 0
        for traco in pagina_anotada.tracos:
            if traco.tipo is TipoAnotacao.BORRACHA:
                # A borracha é aplicada sobre as anotações no momento do
                # desenho (vira pintura branca), então não é exportada.
                continue
            _desenhar_traco(page, traco, rotacao, largura, altura)
            total += 1
        return total
    finally:
        page.set_rotation(rotacao)


def exportar_pdf(
    caminho_original: str,
    anotacoes: DocumentoAnotado,
    caminho_destino: str,
    progresso: Optional[Callable[[int, int], None]] = None,
) -> int:
    """Cria ``caminho_destino`` com o conteúdo original + anotações.

    Retorna a quantidade de traços aplicados. Levanta :class:`ErroExportacao`
    em caso de problema.
    """
    original = os.path.abspath(caminho_original)
    destino = os.path.abspath(caminho_destino)
    if os.path.normcase(original) == os.path.normcase(destino):
        raise ErroExportacao(
            "Escolha um nome diferente: o arquivo original nunca é sobrescrito."
        )
    if not os.path.isfile(original):
        raise ErroExportacao("O PDF original não foi encontrado.")

    try:
        documento = pymupdf.open(original)
    except Exception as erro:
        raise ErroExportacao("Não foi possível abrir o PDF original.") from erro

    aplicados = 0
    try:
        if documento.needs_pass:
            raise ErroExportacao("Este PDF está protegido por senha e não pode ser exportado.")
        total = documento.page_count
        for indice in range(total):
            pagina_anotada = anotacoes.paginas.get(indice)
            if pagina_anotada is not None and not pagina_anotada.vazia:
                aplicados += _aplicar_anotacoes(documento[indice], pagina_anotada)
            if progresso is not None:
                progresso(indice + 1, total)

        pasta = os.path.dirname(destino)
        if pasta:
            os.makedirs(pasta, exist_ok=True)
        temporario = destino + ".tmp"
        documento.save(
            temporario,
            garbage=3,
            deflate=True,
            clean=True,
        )
        documento.close()
        os.replace(temporario, destino)
    except ErroExportacao:
        documento.close()
        raise
    except Exception as erro:
        try:
            documento.close()
        except Exception:
            pass
        for sufixo in (".tmp",):
            try:
                os.unlink(destino + sufixo)
            except OSError:
                pass
        raise ErroExportacao(f"Falha ao gerar o PDF exportado: {erro}") from erro
    return aplicados


class ExportacaoAssincrona:
    """Executa a exportação em segundo plano para não travar a interface.

    Uso:
        tarefa = ExportacaoAssincrona(pdf, anotacoes, destino)
        tarefa.concluida.connect(...)
        tarefa.erro.connect(...)
        tarefa.progresso.connect(...)
        tarefa.start()

    Os sinais carregam tipos simples (int/str) para poder trafegar entre
    threads com segurança.
    """

    def __init__(self, caminho_original: str, anotacoes: DocumentoAnotado, destino: str) -> None:
        from PySide6.QtCore import QThread, Signal

        class _Tarefa(QThread):
            concluida = Signal(int, str)
            erro = Signal(str)
            progresso = Signal(int, int)

            def __init__(self, original: str, documento: DocumentoAnotado, saida: str):
                super().__init__()
                self._original = original
                self._documento = documento
                self._saida = saida

            def run(self) -> None:  # noqa: D401
                try:
                    total = exportar_pdf(
                        self._original,
                        self._documento,
                        self._saida,
                        progresso=lambda feito, total_paginas: self.progresso.emit(
                            feito, total_paginas
                        ),
                    )
                except ErroExportacao as erro:
                    self.erro.emit(str(erro))
                except Exception as erro:  # pragma: no cover - defensivo
                    self.erro.emit(f"Erro inesperado durante a exportação: {erro}")
                else:
                    self.concluida.emit(total, self._saida)

        self.tarefa = _Tarefa(caminho_original, anotacoes, destino)
        self.concluida = self.tarefa.concluida
        self.erro = self.tarefa.erro
        self.progresso = self.tarefa.progresso

    def start(self) -> None:
        self.tarefa.start()


def nome_sugerido_exportacao(caminho_original: str) -> str:
    """Sugere 'prova - respondida.pdf' ao lado do original."""
    pasta, nome = os.path.split(os.path.abspath(caminho_original))
    base, _ = os.path.splitext(nome)
    return os.path.join(pasta, f"{base} - respondida.pdf")

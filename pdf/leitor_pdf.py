"""Abertura e leitura de documentos PDF com PyMuPDF."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import List, Optional

import pymupdf


class ErroPdf(Exception):
    """Erro amigável ao abrir/ler um PDF."""


@dataclass(frozen=True)
class InfoPagina:
    """Informações de uma página no espaço exibido (já rotacionada)."""

    indice: int
    largura: float
    altura: float
    rotacao: int
    largura_crua: float
    altura_crua: float


class LeitorPdf:
    """Encapsula o documento aberto e expõe apenas o necessário à interface."""

    def __init__(self) -> None:
        self._documento: Optional[pymupdf.Document] = None
        self.caminho: Optional[str] = None
        self._paginas: List[InfoPagina] = []

    # -- propriedades -------------------------------------------------------

    @property
    def aberto(self) -> bool:
        return self._documento is not None and not self._documento.is_closed

    @property
    def total_paginas(self) -> int:
        return len(self._paginas)

    @property
    def paginas(self) -> List[InfoPagina]:
        return list(self._paginas)

    @property
    @property
    def titulo(self) -> str:
        if not self.aberto or self._documento is None:
            return ""
        try:
            meta = self._documento.metadata or {}
        except Exception:  # pragma: no cover - metadados corrompidos
            return ""
        titulo = (meta.get("title") or "").strip()
        return titulo

    def pagina(self, indice: int) -> InfoPagina:
        return self._paginas[indice]

    # -- abrir/fechar -------------------------------------------------------

    def abrir(self, caminho: str, senha: Optional[str] = None) -> None:
        caminho = os.path.abspath(os.path.expanduser(caminho))
        if not os.path.isfile(caminho):
            raise ErroPdf("O arquivo selecionado não foi encontrado.")
        if not caminho.lower().endswith(".pdf"):
            raise ErroPdf("Selecione um arquivo com extensão .pdf.")

        try:
            documento = pymupdf.open(caminho)
        except Exception as erro:  # PyMuPDF levanta tipos variados
            raise ErroPdf(
                "Não foi possível abrir este PDF. O arquivo pode estar "
                "corrompido ou protegido ou não ser um PDF válido."
            ) from erro

        if documento.needs_pass:
            if not senha:
                documento.close()
                raise ErroPdf("Este PDF está protegido por senha.")
            if not documento.authenticate(senha):
                documento.close()
                raise ErroPdf("Senha incorreta para este PDF.")

        if documento.page_count <= 0:
            documento.close()
            raise ErroPdf("Este PDF não possui páginas.")

        self.fechar()
        self._documento = documento
        self.caminho = caminho
        self._paginas = [self._ler_info(i) for i in range(documento.page_count)]

    def _ler_info(self, indice: int) -> InfoPagina:
        assert self._documento is not None
        pagina = self._documento[indice]
        # Após aplicada a rotação, page.rect já está no espaço exibido.
        exibida = pagina.rect
        crua = pagina.cropbox
        return InfoPagina(
            indice=indice,
            largura=float(exibida.width),
            altura=float(exibida.height),
            rotacao=int(pagina.rotation) % 360,
            largura_crua=float(crua.width),
            altura_crua=float(crua.height),
        )

    def fechar(self) -> None:
        documento, self._documento = self._documento, None
        self.caminho = None
        self._paginas = []
        if documento is not None:
            try:
                documento.close()
            except Exception:  # pragma: no cover - fechamento defensivo
                pass

    def __del__(self) -> None:  # pragma: no cover - limpeza
        try:
            self.fechar()
        except Exception:
            pass

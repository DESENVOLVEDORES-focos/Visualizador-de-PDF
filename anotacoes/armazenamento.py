"""Persistência das anotações e da lista de documentos recentes.

As anotações ficam FORA do PDF original, em um arquivo JSON por documento,
na pasta de dados do usuário:

    Windows: %LOCALAPPDATA%/Visualizador de PDF/dados/anotacoes/<chave>.json
    Linux:   ~/.local/share/Visualizador de PDF/dados/anotacoes/<chave>.json

O PDF nunca é modificado nesta etapa — a exportação é sempre uma cópia.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from recursos.constantes import VARIAVEL_AMBIENTE_DADOS

from .modelos import DocumentoAnotado

# ---------------------------------------------------------------------------
# Pastas
# ---------------------------------------------------------------------------


def diretorio_dados() -> Path:
    """Retorna (e cria) a pasta de dados do aplicativo."""
    personalizado = os.environ.get(VARIAVEL_AMBIENTE_DADOS)
    if personalizado:
        base = Path(personalizado).expanduser()
    elif sys.platform.startswith("win"):
        base = Path(
            os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
        ) / "Visualizador de PDF" / "dados"
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "Visualizador de PDF" / "dados"
    else:
        base = Path(
            os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share"
        ) / "Visualizador de PDF" / "dados"
    base.mkdir(parents=True, exist_ok=True)
    return base


def diretorio_anotacoes() -> Path:
    pasta = diretorio_dados() / "anotacoes"
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


def chave_documento(caminho: str) -> str:
    """Gera uma chave estável para um PDF a partir do caminho normalizado."""
    normalizado = os.path.normcase(os.path.abspath(os.path.expanduser(caminho)))
    digest = hashlib.sha1(normalizado.encode("utf-8")).hexdigest()
    return digest[:24]


def _arquivo_anotacoes(caminho: str) -> Path:
    return diretorio_anotacoes() / f"{chave_documento(caminho)}.json"


def _arquivo_recentes() -> Path:
    return diretorio_dados() / "recentes.json"


# ---------------------------------------------------------------------------
# Escrita atômica
# ---------------------------------------------------------------------------


def gravar_json_atomico(arquivo: Path, dados: Dict[str, Any]) -> None:
    """Grava um JSON de forma segura (arquivo temporário + substituição)."""
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    texto = json.dumps(dados, ensure_ascii=False, separators=(",", ":"))
    fd, temporario = tempfile.mkstemp(
        prefix=arquivo.name + ".", suffix=".tmp", dir=str(arquivo.parent)
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(texto)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(temporario, arquivo)
    except BaseException:
        try:
            os.unlink(temporario)
        except OSError:
            pass
        raise


# ---------------------------------------------------------------------------
# Armazenamento de anotações
# ---------------------------------------------------------------------------


class ArmazenamentoAnotacoes:
    """Carrega, salva e lista os documentos anotados."""

    def __init__(self, pasta: Optional[str] = None) -> None:
        self.pasta = Path(pasta) if pasta else diretorio_anotacoes()
        self.pasta.mkdir(parents=True, exist_ok=True)

    # -- caminhos -----------------------------------------------------------

    def arquivo(self, caminho_pdf: str) -> Path:
        if self.pasta == diretorio_anotacoes():
            return _arquivo_anotacoes(caminho_pdf)
        return self.pasta / f"{chave_documento(caminho_pdf)}.json"

    # -- leitura ------------------------------------------------------------

    def carregar(self, caminho_pdf: str) -> DocumentoAnotado:
        """Carrega as anotações de um PDF (retorna documento vazio se não houver)."""
        arquivo = self.arquivo(caminho_pdf)
        if not arquivo.exists():
            return DocumentoAnotado(caminho=caminho_pdf)
        try:
            dados = json.loads(arquivo.read_text(encoding="utf-8"))
            documento = DocumentoAnotado.de_dict(dados)
            documento.caminho = caminho_pdf
            return documento
        except (OSError, ValueError, TypeError, KeyError) as erro:
            # Arquivo corrompido: preserva uma cópia para diagnóstico e segue.
            try:
                arquivo.replace(arquivo.with_suffix(".corrompido.json"))
            except OSError:
                pass
            print(f"[anotações] não foi possível ler {arquivo}: {erro}", file=sys.stderr)
            return DocumentoAnotado(caminho=caminho_pdf)

    # -- escrita ------------------------------------------------------------

    def salvar(self, documento: DocumentoAnotado) -> Path:
        documento.modificado_em = time.time()
        arquivo = self.arquivo(documento.caminho)
        if documento.vazio and not documento.rolagem:
            # Nada para guardar: remove o arquivo antigo para não acumular lixo.
            try:
                arquivo.unlink(missing_ok=True)
            except OSError:
                pass
            return arquivo
        gravar_json_atomico(arquivo, documento.para_dict())
        return arquivo

    def existe(self, caminho_pdf: str) -> bool:
        return self.arquivo(caminho_pdf).exists()

    # -- recentes -----------------------------------------------------------

    def recentes(self, limite: int = 8) -> List[str]:
        try:
            dados = json.loads(_arquivo_recentes().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        caminhos = [str(c) for c in dados.get("caminhos", []) if isinstance(c, str)]
        return [c for c in caminhos if os.path.isfile(c)][:limite]

    def registrar_recente(self, caminho: str, limite: int = 8) -> None:
        caminhos = [c for c in self.recentes(limite * 2) if c != caminho]
        caminhos.insert(0, caminho)
        try:
            gravar_json_atomico(
                _arquivo_recentes(), {"caminhos": caminhos[:limite]}
            )
        except OSError as erro:  # pragma: no cover - disco indisponível
            print(f"[anotações] não foi possível salvar recentes: {erro}", file=sys.stderr)


"""Escrita atômica de JSON, texto e bytes: arquivo temporário no mesmo diretório + os.replace, sem aceitar resultado vazio."""

import json
import os
import time
import uuid
from typing import Any

_REPLACE_ATTEMPTS = 10
_REPLACE_WAIT_SEC = 0.05


class EmptyWriteError(ValueError):
    """Conteúdo vazio recusado: o arquivo existente foi mantido."""


def _replace(tmp_path: str, path: str) -> None:
    # No Windows o replace falha enquanto outro processo está com o destino aberto para leitura
    for attempt in range(_REPLACE_ATTEMPTS):
        try:
            os.replace(tmp_path, path)
            return
        except PermissionError:
            if attempt == _REPLACE_ATTEMPTS - 1:
                raise
            time.sleep(_REPLACE_WAIT_SEC)


def atomic_write_bytes(path: str, content: bytes) -> str:
    """Grava bytes por inteiro ou não grava nada. Recusa conteúdo vazio."""
    if not content:
        raise EmptyWriteError(f"Conteúdo vazio recusado para {os.path.basename(path)}.")
    directory = os.path.dirname(path) or "."
    os.makedirs(directory, exist_ok=True)
    tmp_path = os.path.join(directory, f".{os.path.basename(path)}.{uuid.uuid4().hex}.tmp")
    try:
        with open(tmp_path, "wb") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        _replace(tmp_path, path)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
    return path


def atomic_write_text(path: str, content: str) -> str:
    """Grava texto UTF-8 por inteiro ou não grava nada. Recusa conteúdo em branco."""
    if not content or not content.strip():
        raise EmptyWriteError(f"Conteúdo vazio recusado para {os.path.basename(path)}.")
    return atomic_write_bytes(path, content.replace("\n", os.linesep).encode("utf-8"))


def atomic_write_json(path: str, payload: Any, indent: int = 2) -> str:
    """Serializa antes de tocar no disco e grava de forma atômica. Recusa dict/lista vazios e None."""
    if not payload:
        raise EmptyWriteError(f"JSON vazio recusado para {os.path.basename(path)}.")
    return atomic_write_text(path, json.dumps(payload, ensure_ascii=False, indent=indent))

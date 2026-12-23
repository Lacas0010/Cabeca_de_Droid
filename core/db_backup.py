"""Backup do SQLite: cópia consistente com WAL, retenção e gancho opcional de cópia externa."""

import contextlib
import logging
import os
import re
import shlex
import shutil
import sqlite3
import subprocess
import threading
from datetime import datetime
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

KIND_DAILY = "daily"
KIND_PRE_RESET = "pre-reset"
KIND_PRE_MIGRATION = "pre-migration"

KEEP_DAILY = 7
KEEP_WEEKLY = 4
KEEP_SAFETY = 5
HOOK_TIMEOUT_SEC = 600

_STAMP_FORMAT = "%Y%m%d-%H%M%S-%f"
_BACKUP_LOCK = threading.Lock()


class BackupError(RuntimeError):
    """A cópia de segurança não pôde ser criada ou validada."""


def get_backup_dir(db_path: str) -> str:
    """Pasta dos backups: CABECA_BACKUP_DIR ou `backups/` ao lado do banco."""
    override = os.environ.get("CABECA_BACKUP_DIR", "").strip()
    return os.path.abspath(override or os.path.join(os.path.dirname(os.path.abspath(db_path)), "backups"))


def _backup_pattern(db_path: str) -> "re.Pattern[str]":
    stem = re.escape(os.path.splitext(os.path.basename(db_path))[0])
    kinds = "|".join((KIND_DAILY, KIND_PRE_RESET, KIND_PRE_MIGRATION))
    return re.compile(rf"^{stem}\.({kinds})\.(\d{{8}}-\d{{6}}-\d{{6}})\.db$")


def list_backups(db_path: str) -> List[Dict[str, object]]:
    """Lista os backups deste banco, do mais novo para o mais antigo."""
    backup_dir = get_backup_dir(db_path)
    if not os.path.isdir(backup_dir):
        return []
    pattern = _backup_pattern(db_path)
    found = []
    for name in os.listdir(backup_dir):
        match = pattern.match(name)
        if match:
            found.append(
                {
                    "path": os.path.join(backup_dir, name),
                    "kind": match.group(1),
                    "created_at": datetime.strptime(match.group(2), _STAMP_FORMAT),
                }
            )
    return sorted(found, key=lambda b: b["created_at"], reverse=True)


def has_user_tables(db_path: str) -> bool:
    """True quando o arquivo existe e já tem alguma tabela (banco novo não precisa de backup)."""
    if not os.path.isfile(db_path) or os.path.getsize(db_path) == 0:
        return False
    with contextlib.closing(sqlite3.connect(db_path, timeout=30.0)) as conn:
        row = conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'").fetchone()
    return bool(row and row[0])


def create_backup(db_path: str, kind: str = KIND_DAILY, now: Optional[datetime] = None) -> Optional[str]:
    """
    Copia o banco com sqlite3.Connection.backup(), valida e aplica a retenção.
    Retorna o caminho criado, None se não há o que copiar, ou levanta BackupError.
    """
    with _BACKUP_LOCK:
        tmp_path = None
        try:
            if not has_user_tables(db_path):
                return None
            backup_dir = get_backup_dir(db_path)
            os.makedirs(backup_dir, exist_ok=True)
            stem = os.path.splitext(os.path.basename(db_path))[0]
            stamp = (now or datetime.now()).strftime(_STAMP_FORMAT)
            target = os.path.join(backup_dir, f"{stem}.{kind}.{stamp}.db")
            tmp_path = f"{target}.tmp"

            with (
                contextlib.closing(sqlite3.connect(db_path, timeout=30.0)) as src,
                contextlib.closing(sqlite3.connect(tmp_path)) as dst,
            ):
                src.backup(dst)
                # Arquivo único: sem -wal/-shm para acompanhar a cópia
                dst.execute("PRAGMA journal_mode=DELETE")
                check = dst.execute("PRAGMA quick_check").fetchone()
                if not check or check[0] != "ok":
                    raise BackupError(f"quick_check do backup falhou: {check[0] if check else 'sem resposta'}")
            os.replace(tmp_path, target)
        except BackupError:
            _remove_quietly(tmp_path)
            raise
        except (OSError, sqlite3.Error) as exc:
            _remove_quietly(tmp_path)
            raise BackupError(f"Falha ao criar backup do banco: {exc}") from exc

        prune_backups(db_path)
    if kind == KIND_DAILY:
        run_external_copy(target)
    else:
        # Reset e migração rodam com o usuário esperando: a cópia externa segue em segundo plano
        threading.Thread(target=run_external_copy, args=(target,), daemon=True).start()
    return target


def _remove_quietly(path: Optional[str]) -> None:
    if path and os.path.exists(path):
        with contextlib.suppress(OSError):
            os.remove(path)


def select_expired(backups: List[Dict[str, object]]) -> List[Dict[str, object]]:
    """
    Separa o que sai na retenção: 7 dias + 4 semanas anteriores para os diários (o mais novo de cada
    período) e os 5 mais recentes de cada tipo de segurança (pré-reset, pré-migração).
    """
    keep = set()
    days: List[object] = []
    weeks: List[object] = []
    safety: Dict[str, int] = {}
    for item in sorted(backups, key=lambda b: b["created_at"], reverse=True):
        created, kind = item["created_at"], str(item["kind"])
        if kind != KIND_DAILY:
            safety[kind] = safety.get(kind, 0) + 1
            if safety[kind] <= KEEP_SAFETY:
                keep.add(item["path"])
            continue
        day, week = created.date(), created.isocalendar()[:2]
        if day in days:
            continue
        if len(days) < KEEP_DAILY:
            days.append(day)
            keep.add(item["path"])
        elif week not in weeks and len(weeks) < KEEP_WEEKLY:
            weeks.append(week)
            keep.add(item["path"])
    return [b for b in backups if b["path"] not in keep]


def prune_backups(db_path: str) -> int:
    """Remove apenas arquivos no padrão de nome deste módulo. Retorna quantos saíram."""
    removed = 0
    for item in select_expired(list_backups(db_path)):
        try:
            os.remove(str(item["path"]))
            removed += 1
        except OSError as exc:
            logger.warning("[BACKUP] Não foi possível remover backup vencido: %s", exc)
    return removed


def run_external_copy(backup_path: str) -> bool:
    """
    Cópia para fora da máquina, opcional e sem derrubar o backup local se falhar:
    - CABECA_BACKUP_EXTERNAL_DIR: pasta montada (rclone mount, NAS, OneDrive).
    - CABECA_BACKUP_HOOK: comando que recebe o caminho do backup como último argumento.
    """
    ok = True
    external_dir = os.environ.get("CABECA_BACKUP_EXTERNAL_DIR", "").strip()
    if external_dir:
        try:
            os.makedirs(external_dir, exist_ok=True)
            target = os.path.join(external_dir, os.path.basename(backup_path))
            shutil.copy2(backup_path, f"{target}.tmp")
            os.replace(f"{target}.tmp", target)
        except OSError as exc:
            ok = False
            logger.warning("[BACKUP] Cópia externa falhou: %s", exc)

    hook = os.environ.get("CABECA_BACKUP_HOOK", "").strip()
    if hook:
        try:
            args = [part.strip('"') for part in shlex.split(hook, posix=os.name != "nt")]
            result = subprocess.run(
                [*args, backup_path],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=HOOK_TIMEOUT_SEC,
                check=False,
            )
            if result.returncode != 0:
                ok = False
                logger.warning("[BACKUP] Hook externo terminou com código %s", result.returncode)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            ok = False
            logger.warning("[BACKUP] Hook externo falhou: %s", type(exc).__name__)
    return ok

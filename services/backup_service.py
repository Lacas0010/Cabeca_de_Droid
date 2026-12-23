"""Agendamento do backup diário do SQLite."""

import threading
import time
from datetime import datetime
from typing import Optional

import database
from core import db_backup

CHECK_INTERVAL_SEC = 1800


def run_daily_backup_if_due(now: Optional[datetime] = None) -> Optional[str]:
    """Cria o backup do dia se ainda não existir. Retorna o caminho criado ou None."""
    current = now or datetime.now()
    db_path = database.DATABASE_NAME
    for item in db_backup.list_backups(db_path):
        if item["kind"] == db_backup.KIND_DAILY and item["created_at"].date() == current.date():
            return None
    created = db_backup.create_backup(db_path, db_backup.KIND_DAILY, now=current)
    if created:
        # Só poda com a cópia do dia já validada
        removed = database.prune_account_snapshots(current)
        if removed:
            print(f"[BACKUP] Retenção de snapshots: {removed} removidos (diário por 30 dias, depois semanal).")
    return created


def start_backup_scheduler() -> None:
    """Verifica a cada 30 minutos se o backup do dia já existe (cobre reinício em qualquer horário)."""

    def backup_loop() -> None:
        time.sleep(20)
        while True:
            try:
                if run_daily_backup_if_due():
                    print("[BACKUP] Backup diário do banco concluído.")
            except Exception as exc:
                print(f"[BACKUP] Falha no backup diário: {exc}")
            time.sleep(CHECK_INTERVAL_SEC)

    threading.Thread(target=backup_loop, name="db-backup", daemon=True).start()

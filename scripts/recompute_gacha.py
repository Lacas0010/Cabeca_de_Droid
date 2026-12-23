"""Recalcula pity, 50/50 e categorias do histórico de gacha com as regras e o catálogo atuais.

Uso: python scripts/recompute_gacha.py [caminho_do_banco]

Faz uma cópia de segurança antes de gravar e aborta se a cópia falhar. Pare o servidor antes de rodar.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import database  # noqa: E402
from core import db_backup  # noqa: E402
from services.gacha_tracker_service import recompute_gacha_history  # noqa: E402


def main(argv: list[str]) -> int:
    if argv:
        database.DATABASE_NAME = argv[0]
    if not os.path.exists(database.DATABASE_NAME):
        print(f"Banco não encontrado: {database.DATABASE_NAME}")
        return 1
    try:
        backup = db_backup.create_backup(database.DATABASE_NAME, db_backup.KIND_PRE_MIGRATION)
    except db_backup.BackupError as exc:
        print(f"Cópia de segurança falhou, nada foi alterado: {exc}")
        return 1
    print(f"Cópia de segurança: {backup}")
    for game in ("genshin", "hsr", "zzz"):
        for account in database.list_gacha_uids(game):
            print(f"{game}: {recompute_gacha_history(game, account['uid'])} tiros recalculados")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

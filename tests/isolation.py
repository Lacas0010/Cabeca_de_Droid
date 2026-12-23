"""Isola a suíte do ambiente real: banco, cofre e manifestos vão para um diretório temporário.

`unittest discover tests` não importa `tests/__init__.py`, por isso a ativação também parte de
`test_000_isolation_suite.py` (primeiro módulo da descoberta) e dos testes que usam o banco.
"""

import atexit
import os
import shutil
import sqlite3
import sys
import tempfile
import urllib.parse

ENV_KEY = "CABECA_DE_DROID_DATA_DIR"
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
REAL_DB = os.path.join(ROOT_DIR, "hoyo_app.db")


class RealDatabaseAccessError(BaseException):
    """BaseException de propósito: nenhum `except Exception` da aplicação pode engolir a trava."""


def _norm(path: str) -> str:
    return os.path.normcase(os.path.realpath(os.path.abspath(path)))


def is_real_database(target) -> bool:
    """Reconhece o banco do projeto por caminho absoluto, relativo, bytes ou URI `file:`."""
    try:
        raw = os.fsdecode(target)
    except TypeError:
        return False
    if raw.lower().startswith("file:"):
        raw = urllib.parse.unquote(raw[5:].split("?", 1)[0])
        if raw.startswith("///"):
            raw = raw[3:] if os.name == "nt" else raw[2:]
    if not raw or raw == ":memory:":
        return False
    return _norm(raw) == _norm(REAL_DB)


def _guard_sqlite() -> None:
    if getattr(sqlite3.connect, "_real_db_guard", False):
        return
    original = sqlite3.connect

    def guarded_connect(database, *args, **kwargs):
        if is_real_database(database):
            raise RealDatabaseAccessError(f"Teste tentou abrir o banco real: {REAL_DB}")
        return original(database, *args, **kwargs)

    guarded_connect._real_db_guard = True
    sqlite3.connect = guarded_connect


def activate() -> str:
    """Cria o diretório isolado uma vez por processo e confirma que `database` aponta para ele."""
    current = os.environ.get(ENV_KEY, "").strip()
    if not current or _norm(current) == _norm(ROOT_DIR):
        loaded = sys.modules.get("database")
        if loaded is not None:
            raise RealDatabaseAccessError("`database` foi importado antes do isolamento da suíte.")
        current = tempfile.mkdtemp(prefix="cabeca_tests_")
        atexit.register(shutil.rmtree, current, ignore_errors=True)
        shutil.copytree(os.path.join(ROOT_DIR, "static_data"), os.path.join(current, "static_data"))
        os.environ[ENV_KEY] = current
    _guard_sqlite()

    import database

    if is_real_database(database.DATABASE_NAME):
        raise RealDatabaseAccessError(f"Banco da suíte resolveu para o banco real: {database.DATABASE_NAME}")
    return current

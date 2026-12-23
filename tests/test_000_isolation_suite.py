"""Primeiro módulo da descoberta: ativa o isolamento antes de qualquer import de `database`."""

import hashlib
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

import tests  # noqa: E402,F401
import database  # noqa: E402
from tests import isolation  # noqa: E402


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


class TestSuiteIsolation(unittest.TestCase):
    def test_database_points_to_temporary_directory(self):
        self.assertFalse(isolation.is_real_database(database.DATABASE_NAME))
        self.assertNotEqual(os.path.normcase(database.BASE_DIR), os.path.normcase(ROOT))
        self.assertTrue(os.path.isdir(os.path.join(database.BASE_DIR, "static_data")))

    def test_guard_blocks_every_spelling_of_the_real_path(self):
        uri = "file:" + isolation.REAL_DB.replace("\\", "/") + "?mode=ro"
        for target in (isolation.REAL_DB, isolation.REAL_DB.encode(), os.path.relpath(isolation.REAL_DB), uri):
            with self.subTest(target=target), self.assertRaises(isolation.RealDatabaseAccessError):
                sqlite3.connect(target, uri=str(target).startswith("file:"))

    def test_guard_allows_temporary_and_memory_databases(self):
        sqlite3.connect(":memory:").close()
        with tempfile.TemporaryDirectory() as tmp:
            sqlite3.connect(os.path.join(tmp, "hoyo_app.db")).close()

    def test_all_invocation_modes_are_isolated(self):
        """Descoberta por pasta (não importa tests/__init__.py) e módulo do pacote."""
        env = {k: v for k, v in os.environ.items() if k != isolation.ENV_KEY}
        for args in (
            ["-m", "unittest", "discover", "-s", "tests", "-p", "test_pagination_suite.py"],
            ["-m", "unittest", "tests.test_pagination_suite"],
        ):
            with self.subTest(args=args):
                # O app aberto também grava no banco; uma rodada com hash igual basta para absolver os testes
                for _attempt in range(3):
                    before = _sha256(isolation.REAL_DB) if os.path.exists(isolation.REAL_DB) else None
                    proc = subprocess.run([sys.executable, *args], cwd=ROOT, env=env, capture_output=True, text=True)
                    self.assertEqual(proc.returncode, 0, proc.stderr[-2000:])
                    after = _sha256(isolation.REAL_DB) if os.path.exists(isolation.REAL_DB) else None
                    if before == after:
                        break
                self.assertEqual(before, after)

    def test_every_suite_that_reaches_the_database_activates_isolation(self):
        """Quem importa a aplicação precisa ativar o isolamento mesmo rodando sozinho."""
        app_modules = ("import database", "import server", "from server", "from services", "build_calculator")
        missing = []
        for name in sorted(os.listdir(os.path.dirname(__file__))):
            if not (name.startswith("test_") and name.endswith(".py")):
                continue
            with open(os.path.join(os.path.dirname(__file__), name), encoding="utf-8") as f:
                source = f.read()
            if any(mod in source for mod in app_modules) and "import tests" not in source:
                missing.append(name)
        self.assertEqual(missing, [])


class TestOrphanActiveUid(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        original = database.DATABASE_NAME
        self.addCleanup(setattr, database, "DATABASE_NAME", original)
        database.DATABASE_NAME = os.path.join(tmp.name, "t.db")
        database.init_db()
        with database.get_connection() as conn:
            conn.execute("INSERT INTO game_accounts (uid, game_id, nickname, level) VALUES ('111', 'hsr', 'Real', 70)")
            conn.execute("INSERT INTO characters (uid, game_id, name, level) VALUES ('111', 'hsr', 'Kafka', 80)")

    def test_active_uid_without_account_or_data_falls_back(self):
        database.set_active_account("hsr", "999")
        self.assertEqual(database.get_active_uid("hsr"), "111")
        self.assertEqual(database.get_active_accounts_map()["hsr"], "111")
        self.assertIsNone(database.get_selected_uid("hsr"))
        self.assertEqual([c["name"] for c in database.get_roster_data("hsr")], ["Kafka"])

    def test_registered_account_without_roster_is_respected(self):
        with database.get_connection() as conn:
            conn.execute("INSERT INTO game_accounts (uid, game_id, nickname, level) VALUES ('222', 'hsr', 'Alt', 1)")
        database.set_active_account("hsr", "222")
        self.assertEqual(database.get_active_uid("hsr"), "222")

    def test_uid_is_kept_when_there_is_nothing_to_fall_back_to(self):
        database.set_active_account("zzz", "333")
        self.assertEqual(database.get_active_uid("zzz"), "333")


if __name__ == "__main__":
    unittest.main()

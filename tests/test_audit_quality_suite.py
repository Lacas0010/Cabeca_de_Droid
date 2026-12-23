"""P2-7 (saída segura em HTML), P2-10 (migrações numeradas) e P3-1/P3-2 (CI e testes sem dados locais)."""

import glob
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import tests  # isola o banco real
import database

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
MODULES = os.path.join(ROOT, "static", "js", "modules")


def _read(*parts: str) -> str:
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as handle:
        return handle.read()


class TestNumberedMigrations(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = os.path.join(self._tmp.name, "roster.db")
        stub = patch.object(database, "DATABASE_NAME", self.path)
        stub.start()
        self.addCleanup(stub.stop)
        self.addCleanup(database._DB_SCHEMA_READY_PATHS.discard, os.path.abspath(self.path))

    def _query(self, sql):
        conn = sqlite3.connect(self.path)
        try:
            return conn.execute(sql).fetchall()
        finally:
            conn.close()

    def _version(self):
        return self._query("PRAGMA user_version")[0][0]

    def test_numbers_are_unique_and_ascending(self):
        numbers = [m[0] for m in database.MIGRATIONS]
        self.assertEqual(numbers, sorted(set(numbers)))
        self.assertEqual(database.CURRENT_DB_VERSION, numbers[-1])

    def test_only_pending_migrations_run(self):
        database.init_db()
        calls = []
        nxt = database.CURRENT_DB_VERSION + 1
        extra = database.MIGRATIONS + [(nxt, "nova", lambda cur: calls.append(1))]
        base = [(n, label, self._must_not_run) for n, label, _ in database.MIGRATIONS]
        with patch.object(database, "MIGRATIONS", base + extra[-1:]):
            database.init_db()
            database.init_db()
        self.assertEqual(calls, [1])
        self.assertEqual(self._version(), nxt)

    @staticmethod
    def _must_not_run(cursor):
        raise AssertionError("migração já aplicada rodou de novo")

    def test_failure_undoes_only_the_broken_migration(self):
        database.init_db()
        first = database.CURRENT_DB_VERSION + 1

        def good(cursor):
            cursor.execute("CREATE TABLE passo_ok (id INTEGER)")

        def broken(cursor):
            cursor.execute("CREATE TABLE passo_ruim (id INTEGER)")
            cursor.execute("INSERT INTO passo_ok VALUES (1)")
            raise sqlite3.OperationalError("disco cheio")

        steps = database.MIGRATIONS + [(first, "ok", good), (first + 1, "ruim", broken)]
        with patch.object(database, "MIGRATIONS", steps), self.assertLogs(database.logger, "ERROR"):
            with self.assertRaises(sqlite3.OperationalError):
                database.init_db()

        self.assertEqual(self._version(), first)
        tables = {row[0] for row in self._query("SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertIn("passo_ok", tables)
        self.assertNotIn("passo_ruim", tables)
        self.assertEqual(self._query("SELECT COUNT(*) FROM passo_ok")[0][0], 0)

    def test_every_connection_uses_synchronous_normal(self):
        database.init_db()
        for _ in range(2):
            with database.get_connection() as conn:
                self.assertEqual(conn.execute("PRAGMA synchronous").fetchone()[0], 1)
                self.assertEqual(conn.execute("PRAGMA journal_mode").fetchone()[0], "wal")


class TestSafeHtmlOutput(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = {}
        for path in glob.glob(os.path.join(MODULES, "*.js")):
            with open(path, encoding="utf-8") as handle:
                cls.sources[os.path.basename(path)] = handle.read()

    def test_single_escape_helper_loaded_first(self):
        owners = [name for name, src in self.sources.items() if re.search(r"function (_?esc|_?esc(ape)?\w*Html|_\w+Esc)\((?!\))", src)]
        self.assertEqual(owners, ["html_safe.js"])
        first_import = re.search(r'import "\./modules/([\w]+\.js)', _read("static", "js", "app.js")).group(1)
        self.assertEqual(first_import, "html_safe.js")
        for char, entity in (("&", "&amp;"), ("<", "&lt;"), (">", "&gt;"), ('"', "&quot;"), ("'", "&#39;")):
            self.assertIn(entity, self.sources["html_safe.js"], char)

    def test_markdown_only_through_the_sanitizer(self):
        callers = [name for name, src in self.sources.items() if "marked.parse" in src]
        self.assertEqual(callers, ["html_safe.js"])
        self.assertIn("DOMPurify.sanitize(marked.parse(", self.sources["html_safe.js"])
        self.assertIn("/static/vendor/dompurify/purify.min.js", _read("static", "index.html"))
        self.assertIn("DOMPurify 3.", _read("static", "vendor", "dompurify", "purify.min.js")[:200])

    def test_inline_handlers_never_quote_external_names(self):
        bad = re.compile(r"on\w+=\"[^\"]*'\$\{[^}]*(?:name|Name|uid)\b[^}]*\}'")
        for name, src in self.sources.items():
            self.assertIsNone(bad.search(src), name)

    def test_known_text_fields_are_escaped_inside_markup(self):
        fields = "name|character_name|weapon_name|message|title|description|reason|detail|nickname|rank_str|relic_name"
        raw = re.compile(r">[^<>`$]*\$\{\w+(?:\.\w+)*\.(?:" + fields + r")\}")
        for name, src in self.sources.items():
            for number, line in enumerate(src.splitlines(), 1):
                if re.search(r"=>|showToast|textContent|innerText|\.title =", line) and "<" not in line.split("`")[-1]:
                    continue
                self.assertIsNone(raw.search(line), f"{name}:{number}: {line.strip()[:120]}")


class TestCiAndOfflineSuite(unittest.TestCase):
    def test_workflow_runs_ruff_and_unittest_on_push_and_pr(self):
        workflow = _read(".github", "workflows", "ci.yml")
        for expected in ("push:", "pull_request:", "ruff check .", "python -m unittest discover tests"):
            self.assertIn(expected, workflow)

    def test_importing_the_server_opens_no_download_thread(self):
        code = (
            "import threading; seen=[]; start=threading.Thread.start\n"
            "threading.Thread.start=lambda self: seen.append(getattr(self._target,'__name__','')) or start(self)\n"
            "import server\n"
            "assert not [n for n in seen if n and n.startswith('download_')], seen\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, CABECA_DE_DROID_DATA_DIR=tmp, PYTHONUTF8="1")
            result = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, timeout=90)
        self.assertEqual(result.returncode, 0, result.stderr[-800:])


if __name__ == "__main__":
    unittest.main()

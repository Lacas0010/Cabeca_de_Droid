"""Backup do SQLite: cópia com WAL, retenção, reset, migração e gancho externo."""

import os
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import tests  # isola o banco real
import database
from core import db_backup
from services import backup_service
from services.image_proxy_service import reset_all_local_data


class TestDbBackupSuite(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.db = str(self.root / "app.db")
        env = {k: v for k, v in os.environ.items() if not k.startswith("CABECA_BACKUP_")}
        for patcher in (patch.object(database, "DATABASE_NAME", self.db), patch.dict(os.environ, env, clear=True)):
            patcher.start()
            self.addCleanup(patcher.stop)
        database.invalidate_security_settings_cache()
        self.addCleanup(database.invalidate_security_settings_cache)

    def _kinds(self) -> list:
        return [b["kind"] for b in db_backup.list_backups(self.db)]

    def test_backup_includes_rows_still_in_wal(self) -> None:
        with closing(sqlite3.connect(self.db)) as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA wal_autocheckpoint=0")
            conn.execute("CREATE TABLE t (v TEXT)")
            conn.execute("INSERT INTO t VALUES ('no wal')")
            conn.commit()
            self.assertGreater(os.path.getsize(f"{self.db}-wal"), 0)
            target = db_backup.create_backup(self.db)
        with closing(sqlite3.connect(target)) as copy:
            self.assertEqual(copy.execute("SELECT v FROM t").fetchall(), [("no wal",)])
        self.assertEqual([p.name for p in Path(target).parent.iterdir()], [os.path.basename(target)])

    def test_missing_or_empty_database_creates_nothing(self) -> None:
        self.assertIsNone(db_backup.create_backup(self.db))
        Path(self.db).touch()
        self.assertIsNone(db_backup.create_backup(self.db))
        self.assertFalse(os.path.exists(db_backup.get_backup_dir(self.db)))

    def test_retention_keeps_7_days_plus_4_weeks(self) -> None:
        start = datetime(2026, 12, 23, 4, 0)
        items = [
            {"path": f"{d}-{h}", "kind": "daily", "created_at": start - timedelta(days=d, hours=h)}
            for d in range(90)
            for h in (0, 1)
        ]
        expired = {b["path"] for b in db_backup.select_expired(items)}
        kept = [b for b in items if b["path"] not in expired]
        self.assertEqual(len(kept), 11)
        self.assertEqual([b["path"] for b in kept[:7]], [f"{d}-0" for d in range(7)])
        self.assertEqual(len({b["created_at"].isocalendar()[:2] for b in kept[7:]}), 4)

    def test_retention_never_drops_recent_safety_copies(self) -> None:
        base = datetime(2026, 12, 23)
        items = [{"path": str(i), "kind": "pre-reset", "created_at": base - timedelta(days=i)} for i in range(8)]
        self.assertEqual({b["path"] for b in db_backup.select_expired(items)}, {"5", "6", "7"})

    def test_prune_ignores_unrelated_files(self) -> None:
        database.init_db()
        folder = Path(db_backup.get_backup_dir(self.db))
        folder.mkdir()
        (folder / "copia_manual.db").write_bytes(b"x")
        for day in range(1, 25):
            db_backup.create_backup(self.db, now=datetime(2026, 11, day))
        self.assertTrue((folder / "copia_manual.db").exists())
        self.assertLessEqual(len(self._kinds()), 11)

    def test_daily_backup_runs_once_per_day(self) -> None:
        database.init_db()
        morning = datetime(2026, 12, 23, 4, 0)
        self.assertIsNotNone(backup_service.run_daily_backup_if_due(morning))
        self.assertIsNone(backup_service.run_daily_backup_if_due(morning + timedelta(hours=10)))
        self.assertIsNotNone(backup_service.run_daily_backup_if_due(morning + timedelta(days=1)))

    def test_reset_keeps_pulls_in_backup(self) -> None:
        database.save_gacha_pulls("hsr", "1", [{"name": "Flechas", "rarity": 3, "time": "2026-01-01 00:00:00"}])
        database.reset_database()
        self.assertEqual(database.get_gacha_pulls("hsr", uid="1"), [])
        self.assertEqual(self._kinds(), ["pre-reset"])
        with closing(sqlite3.connect(db_backup.list_backups(self.db)[0]["path"])) as copy:
            self.assertEqual(copy.execute("SELECT COUNT(*) FROM gacha_pulls_history").fetchone()[0], 1)

    def test_reset_aborts_when_backup_fails(self) -> None:
        database.save_gacha_pulls("hsr", "1", [{"name": "Flechas", "rarity": 3, "time": "2026-01-01 00:00:00"}])
        guides = self.root / "hsr"
        guides.mkdir()
        with patch("core.db_backup.os.makedirs", side_effect=OSError("disco cheio")):
            with self.assertRaises(db_backup.BackupError):
                reset_all_local_data(lambda name: str(self.root / name), database)
        self.assertEqual(len(database.get_gacha_pulls("hsr", uid="1")), 1)
        self.assertTrue(guides.exists())

    def test_migration_backs_up_old_schema_only(self) -> None:
        database.init_db()
        self.assertEqual(self._kinds(), [])
        with closing(sqlite3.connect(self.db)) as conn:
            conn.execute("PRAGMA user_version = 4")
        database.init_db()
        self.assertEqual(self._kinds(), ["pre-migration"])
        with closing(sqlite3.connect(db_backup.list_backups(self.db)[0]["path"])) as copy:
            self.assertEqual(copy.execute("PRAGMA user_version").fetchone()[0], 4)
        database.init_db()
        self.assertEqual(self._kinds(), ["pre-migration"])

    def test_external_copy_and_failing_hook_do_not_break_backup(self) -> None:
        database.init_db()
        external = self.root / "fora"
        env = {"CABECA_BACKUP_EXTERNAL_DIR": str(external), "CABECA_BACKUP_HOOK": "rclone copy"}
        with (
            patch.dict(os.environ, env),
            patch("core.db_backup.subprocess.run", return_value=MagicMock(returncode=1)) as run,
        ):
            target = db_backup.create_backup(self.db)
        self.assertTrue((external / os.path.basename(target)).is_file())
        self.assertEqual(run.call_args.args[0], ["rclone", "copy", target])
        with patch.dict(os.environ, {"CABECA_BACKUP_HOOK": "comando-que-nao-existe-xyz"}):
            self.assertFalse(db_backup.run_external_copy(target))


if __name__ == "__main__":
    unittest.main()

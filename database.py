import contextlib
import hashlib
import os
import sqlite3
import json
import logging
import re
import threading
from datetime import date, datetime, timedelta
import math
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
from extractor import clean_relic_name
from core import db_backup
from core.paths import get_data_dir, get_resource_path

logger = logging.getLogger(__name__)

BASE_DIR = get_data_dir()
DATABASE_NAME = os.path.join(BASE_DIR, "hoyo_app.db")
_INIT_LOCK = threading.RLock()
_INIT_STATE = threading.local()
_TRANSACTION_STATE = threading.local()
_DB_SCHEMA_READY_PATHS: set[str] = set()

_SECURITY_CACHE_LOCK = threading.Lock()
_SECURITY_SETTINGS_CACHE: Optional[Tuple[str, Dict[str, Any]]] = None


def invalidate_security_settings_cache() -> None:
    """Invalida o cache em memória das configurações de segurança."""
    global _SECURITY_SETTINGS_CACHE
    with _SECURITY_CACHE_LOCK:
        _SECURITY_SETTINGS_CACHE = None


def _safe_json_loads(raw_value: Any, default: Any, field_name: str = "json") -> Any:
    """Decodifica JSON do SQLite de forma segura, registrando falha estrutural sem quebrar consultas."""
    if not raw_value:
        return default() if callable(default) else default
    try:
        return json.loads(raw_value)
    except (json.JSONDecodeError, TypeError, ValueError) as exc:
        logger.warning("[DB] Falha ao decodificar %s: %s", field_name, exc)
        return default() if callable(default) else default


def _open_raw_connection() -> sqlite3.Connection:
    db_dir = os.path.dirname(os.path.abspath(DATABASE_NAME))
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    conn = sqlite3.connect(DATABASE_NAME, timeout=30.0)
    conn.row_factory = sqlite3.Row
    # Vale por conexão; com WAL, uma queda de energia não corrompe o banco
    conn.execute("PRAGMA synchronous=NORMAL")
    return conn


def _ensure_db_initialized() -> None:
    if getattr(_INIT_STATE, "in_init", False):
        return
    db_key = os.path.abspath(DATABASE_NAME)
    if db_key in _DB_SCHEMA_READY_PATHS and os.path.exists(db_key):
        return
    with _INIT_LOCK:
        if db_key in _DB_SCHEMA_READY_PATHS and os.path.exists(db_key):
            return
        init_db()


@contextlib.contextmanager
def get_connection(ensure_init: bool = True):
    """Retorna um context manager de conexão SQLite com commit/rollback automático e fechamento explícito."""
    shared = getattr(_TRANSACTION_STATE, "conn", None)
    if shared is not None:
        # Dentro de transaction(): reaproveita a conexão e só desfaz o próprio trecho em caso de erro
        shared.execute("SAVEPOINT nested_block")
        try:
            yield shared
        except BaseException:
            shared.execute("ROLLBACK TO nested_block")
            shared.execute("RELEASE nested_block")
            raise
        shared.execute("RELEASE nested_block")
        return
    if ensure_init:
        _ensure_db_initialized()
    conn = _open_raw_connection()
    with contextlib.closing(conn):
        with conn:
            yield conn


@contextlib.contextmanager
def transaction():
    """Agrupa todas as gravações feitas por esta thread em uma única transação: ou entra tudo, ou nada.

    Use só em trechos síncronos; um `await` no meio deixaria outras corrotinas da thread na mesma transação.
    """
    if getattr(_TRANSACTION_STATE, "conn", None) is not None:
        with get_connection() as conn:
            yield conn
        return
    _ensure_db_initialized()
    conn = _open_raw_connection()
    with contextlib.closing(conn):
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            _TRANSACTION_STATE.conn = conn
            try:
                yield conn
            finally:
                _TRANSACTION_STATE.conn = None


def parse_stats_from_raw_md(raw_md: str) -> Dict[str, str]:
    """Extrai o dicionário de status finais a partir do texto markdown do personagem."""
    if not raw_md:
        return {}

    match = re.search(
        r"\*\*(?:Status Finais|Status|Atributos Finais):\*\*\s*(.*?)(?=\n\n|\n  |\Z)", raw_md, re.DOTALL | re.I
    )
    if not match:
        return {}
    res = {}
    for part in match.group(1).replace("\n", " ").split(","):
        if ":" in part:
            k, v = part.split(":", 1)
            k_clean, v_clean = k.strip(), v.strip()
            if k_clean and v_clean:
                res[k_clean] = v_clean
    return res


def parse_sets_from_raw_md(raw_md: str) -> List[str]:
    """Extrai os conjuntos de relíquias/artefatos/discos ativos a partir do texto markdown do personagem.
    Regra oficial HoYoverse: bônus de conjunto só ativa com 2 ou 4 peças. Peças avulsas (1 peça) são descartadas."""
    if not raw_md:
        return []
    match = re.search(
        r"- \*\*(?:Relíquias|Artefatos|Discos):\*\*\s*(.*?)(?=\n- |\n\n|\Z)", raw_md, re.DOTALL | re.I
    )
    if not match:
        return []
    line_content = match.group(1).strip()
    if not line_content or "nenhum" in line_content.lower() or "sem " in line_content.lower():
        return []

    sets = []
    parts = re.split(r"\s*\+\s*|\n", line_content)
    for part in parts:
        part = part.strip()
        if not part:
            continue
        m = re.match(r"^(.*?)\s*\((\d+)\s*peças?\)", part, re.I)
        if m:
            s_name = clean_relic_name(m.group(1).strip())
            count = int(m.group(2))
            if count >= 2:
                sets.append(f"{count}p {s_name}")
        else:
            m2 = re.match(r"^(\d+)p\s+(.*)", part, re.I)
            if m2:
                count = int(m2.group(1))
                if count >= 2:
                    sets.append(f"{count}p {clean_relic_name(m2.group(2).strip())}")
    return sets


_WEAPON_RARITIES_CACHE: Optional[Dict[str, Dict[str, List[str]]]] = None
_WEAPON_RARITIES_INDEX: Optional[Dict[str, Dict[str, Any]]] = None
_WEAPON_RARITIES_INDEX_SOURCE_ID: Optional[int] = None
_NON_WORD_RE = re.compile(r"[^\w\s]")


def _build_weapon_rarities_index(raw_cache: Dict[str, Dict[str, List[str]]]) -> Dict[str, Dict[str, Any]]:
    index: Dict[str, Dict[str, Any]] = {}
    for g_key, game_dict in (raw_cache or {}).items():
        if not isinstance(game_dict, dict):
            continue
        exact_map: Dict[str, int] = {}
        stripped_map: Dict[str, int] = {}
        substrings: List[Tuple[str, int]] = []
        for rarity_str, names in game_dict.items():
            try:
                r_int = int(rarity_str)
            except (ValueError, TypeError):
                continue
            for n in names or ():
                n_clean = str(n).lower().strip()
                if not n_clean:
                    continue
                exact_map.setdefault(n_clean, r_int)
                n_stripped = _NON_WORD_RE.sub("", n_clean)
                if n_stripped:
                    stripped_map.setdefault(n_stripped, r_int)
                if len(n_clean) >= 4:
                    substrings.append((n_clean, r_int))
        index[g_key.lower().strip()] = {
            "exact": exact_map,
            "stripped": stripped_map,
            "substrings": substrings,
        }
    return index


def get_weapon_rarity(game_id: str, weapon_name: str) -> int:
    """Retorna a raridade oficial (1-5 estrelas) da arma/cone/W-Engine a partir do manifesto em static_data."""
    global _WEAPON_RARITIES_CACHE, _WEAPON_RARITIES_INDEX, _WEAPON_RARITIES_INDEX_SOURCE_ID
    if not weapon_name:
        return 4
    if _WEAPON_RARITIES_CACHE is None:
        try:
            rarity_path = get_resource_path(os.path.join("static_data", "weapon_rarities.json"))
            if os.path.exists(rarity_path):
                with open(rarity_path, "r", encoding="utf-8") as f:
                    _WEAPON_RARITIES_CACHE = json.load(f)
            else:
                _WEAPON_RARITIES_CACHE = {}
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("[DB] Falha ao carregar weapon_rarities.json: %s", exc)
            _WEAPON_RARITIES_CACHE = {}

    if _WEAPON_RARITIES_INDEX is None or _WEAPON_RARITIES_INDEX_SOURCE_ID != id(_WEAPON_RARITIES_CACHE):
        _WEAPON_RARITIES_INDEX = _build_weapon_rarities_index(_WEAPON_RARITIES_CACHE)
        _WEAPON_RARITIES_INDEX_SOURCE_ID = id(_WEAPON_RARITIES_CACHE)

    g_clean = (game_id or "").lower().strip()
    game_idx = _WEAPON_RARITIES_INDEX.get(g_clean)
    if not game_idx:
        return 4

    name_clean = weapon_name.lower().strip()
    hit = game_idx["exact"].get(name_clean)
    if hit is not None:
        return hit

    name_stripped = _NON_WORD_RE.sub("", name_clean)
    hit = game_idx["stripped"].get(name_stripped)
    if hit is not None:
        return hit

    for n_clean, r_int in game_idx["substrings"]:
        if n_clean in name_clean:
            return r_int

    return 4


def backfill_roster_rarities_and_sets() -> None:
    """Preenche retroativamente raridade de armas, conjuntos e peças no banco de dados SQLite."""
    global _WEAPON_RARITIES_CACHE, _WEAPON_RARITIES_INDEX, _WEAPON_RARITIES_INDEX_SOURCE_ID
    _WEAPON_RARITIES_CACHE = None
    _WEAPON_RARITIES_INDEX = None
    _WEAPON_RARITIES_INDEX_SOURCE_ID = None
    try:
        with get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT uid, game_id, name, weapon_name, weapon_rarity, raw_md, sets_json FROM characters")
            chars = cur.fetchall()
            updates = []
            for c in chars:
                w_rarity = c["weapon_rarity"]
                w_name = c["weapon_name"]
                changed = False
                new_w_rarity = w_rarity
                if w_name:
                    calc_w_rarity = get_weapon_rarity(c["game_id"], w_name)
                    if calc_w_rarity != w_rarity:
                        new_w_rarity = calc_w_rarity
                        changed = True

                s_json = c["sets_json"]
                new_sets_json = s_json
                if not s_json and c["raw_md"]:
                    parsed_sets = parse_sets_from_raw_md(c["raw_md"])
                    if parsed_sets:
                        new_sets_json = json.dumps(parsed_sets, ensure_ascii=False)
                        changed = True

                if changed:
                    updates.append((new_w_rarity, new_sets_json, c["game_id"], c["uid"], c["name"]))

            if updates:
                cur.executemany(
                    "UPDATE characters SET weapon_rarity = ?, sets_json = ? WHERE game_id = ? AND uid = ? AND name = ?",
                    updates,
                )

            cur.execute("UPDATE character_relics SET rarity = 5 WHERE rarity IS NULL OR rarity <= 0")
    except Exception as err:
        print(f"[AVISO] Falha no backfill de raridades de armas/peças e conjuntos: {err}")


def parse_skills_from_raw_md(raw_md: str) -> List[Dict[str, Any]]:
    """Extrai a lista de habilidades/rastros a partir do texto markdown do personagem como fallback."""
    if not raw_md:
        return []

    match = re.search(
        r"\*\*(?:Rastros / Habilidades|Talentos / Habilidades|Habilidades / Talentos|Habilidades|Talentos):\*\*\s*(.*?)(?=\n|\Z)",
        raw_md,
        re.I,
    )
    if not match:
        return []
    res = []
    parts = match.group(1).split("|")
    for part in parts:
        part_str = part.strip()
        if ":" in part_str:
            name, val_part = part_str.split(":", 1)
            name_clean = name.strip()
            val_clean = val_part.strip()
            lvl_match = re.search(r"Nv\.\s*(\d+)(?:/(\d+))?", val_clean, re.I)
            if lvl_match:
                lvl = int(lvl_match.group(1))
                max_lvl = int(lvl_match.group(2)) if lvl_match.group(2) else 10
                res.append({"name": name_clean, "level": lvl, "max_level": max_lvl})
            elif "desbloqueado" in val_clean.lower():
                res.append({"name": name_clean, "level": 1, "max_level": 1})
    return res


def backfill_snapshot_stats() -> None:
    """Preenche retroativamente os status dos personagens em snapshots históricos existentes."""
    try:
        with get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT uid, name, raw_md, stats_json FROM characters")
            char_map = {}
            for r in cur.fetchall():
                r_keys = r.keys()
                st = _safe_json_loads(r["stats_json"], dict, "characters.stats_json") if "stats_json" in r_keys else {}
                if not isinstance(st, dict):
                    st = {}
                if not st and r["raw_md"]:
                    st = parse_stats_from_raw_md(r["raw_md"])
                if st:
                    c_name = r["name"].lower().strip()
                    c_uid = r["uid"]
                    char_map[(c_uid, c_name)] = st
                    char_map[c_name] = st

            cur.execute("SELECT id, snapshot_json FROM account_snapshots")
            snaps = cur.fetchall()
            updates = []
            for s in snaps:
                snap_id = s["id"]
                s_json_str = s["snapshot_json"]
                if not s_json_str:
                    continue
                s_json = _safe_json_loads(s_json_str, None, "account_snapshots.snapshot_json")
                if not isinstance(s_json, dict):
                    continue

                all_c = s_json.get("all_characters") or []
                top_c = s_json.get("top_built_characters") or []
                changed = False

                for c_list in [all_c, top_c]:
                    for c in c_list:
                        if not c.get("stats"):
                            c_name = (c.get("name") or "").lower().strip()
                            c_uid = c.get("uid")
                            st = char_map.get((c_uid, c_name)) or char_map.get(c_name)
                            if st:
                                c["stats"] = st
                                changed = True

                if changed:
                    updates.append((json.dumps(s_json, ensure_ascii=False), snap_id))

            if updates:
                cur.executemany(
                    "UPDATE account_snapshots SET snapshot_json = ? WHERE id = ?",
                    updates,
                )
    except Exception as err:
        print(f"[AVISO] Falha na migração automática de stats em snapshots: {err}")


def _ensure_table_columns(cursor: sqlite3.Cursor, table_name: str, columns: List[Tuple[str, str]]) -> None:
    cursor.execute(f"PRAGMA table_info({table_name})")
    existing = {row[1] for row in cursor.fetchall()}
    for col_name, col_type in columns:
        if col_name not in existing:
            cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_type}")


def _backfill_gacha_seq(cursor: sqlite3.Cursor) -> None:
    """Preenche `seq` dos tiros antigos: número do ID ou, para IDs em hash, a ordem de inserção."""
    from calculators.gacha_rules import official_sequence

    rows = cursor.execute("SELECT rowid, id FROM gacha_pulls_history WHERE seq IS NULL").fetchall()
    updates = []
    for rowid, pull_id in rows:
        official = official_sequence(pull_id)
        updates.append((rowid if official is None else official, rowid))
    cursor.executemany("UPDATE gacha_pulls_history SET seq = ? WHERE rowid = ?", updates)


def _backup_before_migration() -> None:
    """Copia um banco existente em versão antiga antes de migrar; falha na cópia interrompe a migração."""
    if not db_backup.has_user_tables(DATABASE_NAME):
        return
    with contextlib.closing(_open_raw_connection()) as conn:
        version = int(conn.execute("PRAGMA user_version").fetchone()[0])
    if version < CURRENT_DB_VERSION:
        db_backup.create_backup(DATABASE_NAME, db_backup.KIND_PRE_MIGRATION)


def _migrate_base_schema(cursor: sqlite3.Cursor) -> None:
    """Estrutura completa até a ordem oficial dos tiros. Cobre banco novo e qualquer versão antiga."""
    # 1. Tabela de Contas
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS game_accounts (
        uid TEXT PRIMARY KEY,
        game_id TEXT NOT NULL,
        nickname TEXT,
        level INTEGER,
        active_days INTEGER,
        updated_at TEXT
    )
    """)

    # 1.1 Tabela de Contas Ativas (Multi-UID Switcher)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS active_accounts (
        game_id TEXT PRIMARY KEY,
        active_uid TEXT NOT NULL,
        updated_at TEXT
    )
    """)

    # 2. Tabela de Personagens
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS characters (
        uid TEXT,
        game_id TEXT NOT NULL,
        name TEXT NOT NULL,
        level INTEGER,
        rarity INTEGER,
        rank_str TEXT,
        element TEXT,
        icon TEXT,
        gacha_art TEXT,
        weapon_name TEXT,
        weapon_level INTEGER,
        weapon_rank INTEGER,
        weapon_icon TEXT,
        raw_md TEXT,
        char_id TEXT,
        PRIMARY KEY (uid, name)
    )
    """)

    _ensure_table_columns(
        cursor,
        "characters",
        [
            ("gacha_art", "TEXT"),
            ("char_id", "TEXT"),
            ("skills_json", "TEXT"),
            ("stats_json", "TEXT"),
            ("ranks_json", "TEXT"),
            ("weapon_rarity", "INTEGER"),
            ("sets_json", "TEXT"),
            ("ex_ranks_json", "TEXT"),
            ("weapon_info_json", "TEXT"),
            ("sets_detail_json", "TEXT"),
        ],
    )

    # 3. Tabela de Relíquias / Artefatos / Discos
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS character_relics (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        uid TEXT,
        character_name TEXT,
        name TEXT,
        slot TEXT,
        main_stat TEXT,
        sub_stats TEXT,
        sub_stats_procs TEXT,
        icon TEXT,
        rarity INTEGER DEFAULT 5,
        set_name TEXT,
        FOREIGN KEY(uid, character_name) REFERENCES characters(uid, name) ON DELETE CASCADE
    )
    """)

    _ensure_table_columns(
        cursor,
        "character_relics",
        [
            ("rarity", "INTEGER DEFAULT 5"),
            ("set_name", "TEXT"),
            ("sub_stats_procs", "TEXT"),
        ],
    )

    # 4. Tabela de Cache de Notas Diárias (Resina / Energia)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS daily_notes_cache (
        uid TEXT,
        game_id TEXT NOT NULL,
        nickname TEXT,
        current_energy INTEGER,
        max_energy INTEGER,
        recovery_time TEXT,
        extra_info TEXT,
        updated_at TEXT,
        PRIMARY KEY (uid, game_id)
    )
    """)

    # 5. Tabela de Logs do Auto-Check-in Diário
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS daily_checkin_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT NOT NULL,
        game_id TEXT NOT NULL,
        uid TEXT,
        status TEXT,
        message TEXT,
        timestamp TEXT
    )
    """)

    # 6. Tabela de Snapshots da Conta para Timeline de Evolução
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS account_snapshots (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        uid TEXT NOT NULL,
        game_id TEXT NOT NULL,
        character_count INTEGER,
        five_star_count INTEGER,
        average_build_score REAL,
        snapshot_json TEXT,
        created_at TEXT NOT NULL
    )
    """)

    # 7. Tabela de Registros de Endgame
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS endgame_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        uid TEXT NOT NULL,
        game_id TEXT NOT NULL,
        modes_json TEXT,
        raw_md TEXT,
        updated_at TEXT NOT NULL,
        UNIQUE(uid, game_id)
    )
    """)

    # 7.1 Histórico Permanente de Ciclos de Endgame (sem sobrescrita entre temporadas)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS endgame_cycle_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        game_id TEXT NOT NULL,
        uid TEXT NOT NULL,
        mode_id TEXT NOT NULL,
        schedule_id TEXT NOT NULL,
        season_name TEXT,
        start_time TEXT,
        end_time TEXT,
        stars INTEGER,
        max_stars INTEGER,
        total_cycles INTEGER,
        total_score INTEGER,
        total_av INTEGER,
        clear_time_sec INTEGER,
        battles INTEGER,
        wins INTEGER,
        sides_json TEXT,
        synced_at TEXT NOT NULL,
        UNIQUE(game_id, uid, mode_id, schedule_id)
    )
    """)

    _ensure_table_columns(
        cursor,
        "endgame_cycle_history",
        [
            ("season_name", "TEXT"),
            ("start_time", "TEXT"),
            ("end_time", "TEXT"),
            ("stars", "INTEGER"),
            ("max_stars", "INTEGER"),
            ("total_cycles", "INTEGER"),
            ("total_score", "INTEGER"),
            ("total_av", "INTEGER"),
            ("clear_time_sec", "INTEGER"),
            ("battles", "INTEGER"),
            ("wins", "INTEGER"),
            ("sides_json", "TEXT"),
            ("synced_at", "TEXT"),
        ],
    )

    # 8. Tabela de Configurações de Segurança e PIN Local
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS security_settings (
        id INTEGER PRIMARY KEY,
        pin_enabled INTEGER DEFAULT 0,
        pin_hash TEXT,
        pin_salt TEXT,
        allow_lan_access INTEGER DEFAULT 0,
        updated_at TEXT
    )
    """)

    # 9. Tabela de Histórico de Resgate de Códigos Promocionais
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS promo_code_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        game_id TEXT NOT NULL,
        uid TEXT NOT NULL,
        code TEXT NOT NULL,
        status TEXT NOT NULL,
        message TEXT,
        redeemed_at TEXT NOT NULL,
        UNIQUE(game_id, uid, code)
    )
    """)

    # 10. Tabela de Manifestos de Dados Estáticos e Datamines
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS static_data_manifests (
        game_id TEXT PRIMARY KEY,
        version TEXT,
        item_count INTEGER,
        last_synced TEXT NOT NULL,
        status TEXT NOT NULL,
        source TEXT
    )
    """)

    # 11. Tabela de Tarefas Concluídas da Ordem de Serviço de Farm Diário
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS daily_farm_tasks_completed (
        date TEXT NOT NULL,
        game_id TEXT NOT NULL,
        task_id TEXT NOT NULL,
        completed_at TEXT NOT NULL,
        PRIMARY KEY (date, game_id, task_id)
    )
    """)

    # 12. Tabela de Metas de Banners & Gacha Forecast
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS gacha_forecast_goals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        game_id TEXT NOT NULL,
        character_name TEXT NOT NULL,
        target_rank_str TEXT NOT NULL,
        current_pulls INTEGER NOT NULL,
        current_pity INTEGER NOT NULL,
        is_guaranteed INTEGER NOT NULL,
        target_days INTEGER NOT NULL,
        has_daily_pass INTEGER NOT NULL,
        success_rate REAL NOT NULL,
        projected_pulls INTEGER NOT NULL,
        notes TEXT,
        created_at TEXT NOT NULL,
        target_date TEXT
    )
    """)

    _ensure_table_columns(
        cursor,
        "gacha_forecast_goals",
        [
            ("target_date", "TEXT"),
            ("banner_phase", "INTEGER DEFAULT 1"),
        ],
    )

    # Garante linha única de configuração de segurança
    cursor.execute(
        "INSERT OR IGNORE INTO security_settings (id, pin_enabled, allow_lan_access, updated_at) VALUES (1, 0, 0, ?)",
        (datetime.now().isoformat(),),
    )

    # 14. Tabela de Histórico Real de Tiros / Puxadas (Warp / Wish / Signal Tracker Oficial)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS gacha_pulls_history (
        id TEXT PRIMARY KEY,
        uid TEXT NOT NULL,
        game_id TEXT NOT NULL,
        gacha_type TEXT NOT NULL,
        banner_category TEXT NOT NULL,
        item_id TEXT,
        item_name TEXT NOT NULL,
        item_type TEXT,
        rarity INTEGER NOT NULL,
        time TEXT NOT NULL,
        pity_count INTEGER,
        pull_index INTEGER,
        outcome TEXT DEFAULT 'none',
        is_up INTEGER DEFAULT 0,
        pity_4star INTEGER DEFAULT 1,
        capturing_radiance INTEGER DEFAULT 0,
        name_norm TEXT DEFAULT '',
        seq INTEGER,
        created_at TEXT NOT NULL
    )
    """)

    _ensure_table_columns(
        cursor,
        "gacha_pulls_history",
        [
            ("pull_index", "INTEGER"),
            ("outcome", "TEXT DEFAULT 'none'"),
            ("is_up", "INTEGER DEFAULT 0"),
            ("pity_4star", "INTEGER DEFAULT 1"),
            ("capturing_radiance", "INTEGER DEFAULT 0"),
            ("name_norm", "TEXT DEFAULT ''"),
            ("seq", "INTEGER"),
        ],
    )
    _backfill_gacha_seq(cursor)

    # Criação de índices para acelerar consultas frequentes
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_characters_game_uid ON characters(game_id, uid)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_relics_uid_char ON character_relics(uid, character_name)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_checkin_date ON daily_checkin_logs(date)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_snapshots_uid ON account_snapshots(game_id, uid)")
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_snapshots_uid_created ON account_snapshots(game_id, uid, created_at DESC, id DESC)"
    )
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_endgame_game_uid ON endgame_records(game_id, uid)")
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_endgame_history_lookup ON endgame_cycle_history(game_id, uid, mode_id, start_time DESC, synced_at DESC)"
    )
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_promo_history_lookup ON promo_code_history(game_id, uid, code)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_static_data_game ON static_data_manifests(game_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_farm_tasks_lookup ON daily_farm_tasks_completed(date, game_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_gacha_goals_game ON gacha_forecast_goals(game_id)")
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_gacha_pulls_lookup ON gacha_pulls_history(uid, game_id, banner_category, time)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_gacha_pulls_game_uid_time ON gacha_pulls_history(game_id, uid, time DESC, id DESC)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_gacha_pulls_banner_sort ON gacha_pulls_history(game_id, uid, banner_category, time DESC, id DESC)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_gacha_pulls_rarity ON gacha_pulls_history(game_id, uid, rarity)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_gacha_pulls_name_norm ON gacha_pulls_history(game_id, uid, name_norm)"
    )

    try:
        update_all_saved_goals_schedule()
    except (sqlite3.Error, ValueError, TypeError) as exc:
        logger.warning("[DB] Falha ao atualizar cronograma das metas de gacha no boot: %s", exc)
    fix_skills_json_max_levels()
    backfill_snapshot_stats()
    backfill_roster_rarities_and_sets()
    backfill_endgame_cycle_history()


def _migrate_sync_runs(cursor: sqlite3.Cursor) -> None:
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS sync_runs (
        game_id TEXT PRIMARY KEY,
        result TEXT NOT NULL,
        message TEXT NOT NULL DEFAULT '',
        finished_at TEXT NOT NULL,
        last_success_at TEXT,
        alert_pending INTEGER NOT NULL DEFAULT 0
    )
    """)


def _migrate_game_scoped_keys(cursor: sqlite3.Cursor) -> None:
    """Chaves com game_id: o mesmo UID em dois jogos deixa de se sobrescrever."""
    specs = {
        "game_accounts": """
            uid TEXT NOT NULL,
            game_id TEXT NOT NULL,
            nickname TEXT,
            level INTEGER,
            active_days INTEGER,
            updated_at TEXT,
            PRIMARY KEY (game_id, uid)
        """,
        "characters": """
            uid TEXT NOT NULL,
            game_id TEXT NOT NULL,
            name TEXT NOT NULL,
            level INTEGER,
            rarity INTEGER,
            rank_str TEXT,
            element TEXT,
            icon TEXT,
            gacha_art TEXT,
            weapon_name TEXT,
            weapon_level INTEGER,
            weapon_rank INTEGER,
            weapon_icon TEXT,
            raw_md TEXT,
            char_id TEXT,
            skills_json TEXT,
            stats_json TEXT,
            ranks_json TEXT,
            weapon_rarity INTEGER,
            sets_json TEXT,
            ex_ranks_json TEXT,
            weapon_info_json TEXT,
            sets_detail_json TEXT,
            PRIMARY KEY (game_id, uid, name)
        """,
        "character_relics": """
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            uid TEXT NOT NULL,
            game_id TEXT NOT NULL,
            character_name TEXT NOT NULL,
            name TEXT,
            slot TEXT,
            main_stat TEXT,
            sub_stats TEXT,
            icon TEXT,
            rarity INTEGER DEFAULT 5,
            set_name TEXT,
            sub_stats_procs TEXT,
            FOREIGN KEY(game_id, uid, character_name) REFERENCES characters(game_id, uid, name) ON DELETE CASCADE
        """,
    }
    old_columns = {}
    for table in specs:
        old_columns[table] = [row[1] for row in cursor.execute(f"PRAGMA table_info({table})")]
        cursor.execute(f"ALTER TABLE {table} RENAME TO {table}_old")
    for table, columns in specs.items():
        cursor.execute(f"CREATE TABLE {table} ({columns})")

    for table in ("game_accounts", "characters"):
        new_columns = {row[1] for row in cursor.execute(f"PRAGMA table_info({table})")}
        shared = ", ".join(c for c in old_columns[table] if c in new_columns)
        cursor.execute(f"INSERT INTO {table} ({shared}) SELECT {shared} FROM {table}_old WHERE uid IS NOT NULL")

    # A chave antiga (uid, name) era única, então cada peça tem no máximo um personagem dono
    fields = ", ".join(c for c in old_columns["character_relics"] if c != "game_id")
    source = ", ".join(f"r.{c.strip()}" for c in fields.split(","))
    cursor.execute(
        f"""
        INSERT INTO character_relics ({fields}, game_id)
        SELECT {source}, c.game_id
        FROM character_relics_old r
        JOIN characters_old c ON c.uid = r.uid AND c.name = r.character_name
        """
    )
    moved = cursor.rowcount
    total = cursor.execute("SELECT COUNT(*) FROM character_relics_old").fetchone()[0]
    if moved < total:
        logger.warning("[DB] %s peças sem personagem dono ficaram fora da nova tabela.", total - moved)

    for table in ("character_relics", "characters", "game_accounts"):
        cursor.execute(f"DROP TABLE {table}_old")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_relics_game_uid_char ON character_relics(game_id, uid, character_name)")


_GAME_IDS = ("genshin", "hsr", "zzz")
_RE_FALLBACK_SCHEDULE_ID = re.compile(r"^(?:s\d+|h_[0-9a-f]{12}|\d{4}-\d{2}-\d{2}.*)$")


def _migrate_endgame_history(cursor: sqlite3.Cursor) -> None:
    """Desfaz uid/game_id trocados pela v1.4 e une as linhas repetidas do mesmo ciclo."""
    marks = ", ".join("?" for _ in _GAME_IDS)
    swapped = f"uid IN ({marks}) AND game_id NOT IN ({marks})"
    for table in ("endgame_records", "endgame_cycle_history"):
        cursor.execute(f"UPDATE OR IGNORE {table} SET uid = game_id, game_id = uid WHERE {swapped}", _GAME_IDS * 2)
        # O que sobrou já tem uma linha correta com a mesma chave
        cursor.execute(f"DELETE FROM {table} WHERE {swapped}", _GAME_IDS * 2)

    groups: Dict[Tuple[str, ...], List[Tuple[bool, str, int]]] = {}
    for row in cursor.execute(
        """
        SELECT id, game_id, uid, mode_id, schedule_id, start_time, end_time, synced_at
        FROM endgame_cycle_history WHERE start_time IS NOT NULL AND end_time IS NOT NULL
        """
    ).fetchall():
        row_id, game_id, uid, mode_id, schedule_id, start, end, synced_at = tuple(row)
        is_official = not _RE_FALLBACK_SCHEDULE_ID.match(schedule_id)
        groups.setdefault((game_id, uid, mode_id, start[:10], end[:10]), []).append((is_official, synced_at, row_id))
    for rows in groups.values():
        for _, _, row_id in sorted(rows)[:-1]:
            cursor.execute("DELETE FROM endgame_cycle_history WHERE id = ?", (row_id,))

    # Linha antiga sem datas, gravada durante um ciclo que já tem linha datada
    cursor.execute(
        """
        DELETE FROM endgame_cycle_history
        WHERE start_time IS NULL AND EXISTS (
            SELECT 1 FROM endgame_cycle_history d
            WHERE d.game_id = endgame_cycle_history.game_id AND d.uid = endgame_cycle_history.uid
              AND d.mode_id = endgame_cycle_history.mode_id
              AND endgame_cycle_history.synced_at >= d.start_time AND endgame_cycle_history.synced_at < d.end_time
        )
        """
    )


def _migrate_base_stats(cursor: sqlite3.Cursor) -> None:
    """Parte base dos status (personagem + arma), usada pelo Sandbox para aplicar bônus percentuais."""
    _ensure_table_columns(cursor, "characters", [("base_stats_json", "TEXT")])


def _migrate_zzz_skill_caps(cursor: sqlite3.Cursor) -> None:
    """Tetos trocados entre a Passiva Principal e a Assistência, e ícones que apontavam para arquivos inexistentes."""
    rows = cursor.execute(
        "SELECT uid, name, skills_json FROM characters WHERE game_id = 'zzz' AND COALESCE(skills_json, '') != ''"
    ).fetchall()
    for uid, name, raw in rows:
        skills = _safe_json_loads(raw, None, "characters.skills_json")
        if not isinstance(skills, list):
            continue
        for position, skill in enumerate(skills):
            if not isinstance(skill, dict):
                continue
            skill["max_level"] = _zzz_skill_cap(skill, position)
            if str(skill.get("icon") or "").startswith("/assets/skills/zzz/"):
                skill["icon"] = ""
        cursor.execute(
            "UPDATE characters SET skills_json = ? WHERE uid = ? AND game_id = 'zzz' AND name = ?",
            (json.dumps(skills, ensure_ascii=False), uid, name),
        )


# Cada item roda uma única vez, na ordem, em transação própria. Mudança de schema entra como item novo no fim;
# os anteriores não são editados, porque já rodaram nos bancos existentes.
MIGRATIONS: List[Tuple[int, str, Callable[[sqlite3.Cursor], None]]] = [
    (6, "estrutura base", _migrate_base_schema),
    (7, "registro de syncs", _migrate_sync_runs),
    (8, "chaves com game_id", _migrate_game_scoped_keys),
    (9, "histórico de endgame sem repetição", _migrate_endgame_history),
    (10, "status base dos personagens", _migrate_base_stats),
    (11, "tetos das habilidades do ZZZ", _migrate_zzz_skill_caps),
]
CURRENT_DB_VERSION = MIGRATIONS[-1][0]


def _run_migrations() -> bool:
    """Aplica as migrações pendentes. Se uma falhar, as anteriores ficam e a versão para nela."""
    with contextlib.closing(_open_raw_connection()) as conn:
        try:
            conn.execute("PRAGMA journal_mode=WAL")
        except sqlite3.Error as exc:
            logger.debug("[DB] PRAGMA WAL indisponível: %s", exc)
        version = int(conn.execute("PRAGMA user_version").fetchone()[0])

    pending = [m for m in MIGRATIONS if m[0] > version]
    for number, label, migrate in pending:
        try:
            with transaction() as conn:
                migrate(conn.cursor())
                conn.execute(f"PRAGMA user_version = {number}")
        except Exception:
            logger.error("[DB] Migração %s (%s) falhou e foi desfeita.", number, label)
            raise
    return bool(pending)


def init_db() -> None:
    """Cria ou atualiza o banco pelas migrações numeradas (PRAGMA user_version)."""
    db_key = os.path.abspath(DATABASE_NAME)
    with _INIT_LOCK:
        prev_in_init = getattr(_INIT_STATE, "in_init", False)
        _INIT_STATE.in_init = True
        try:
            _backup_before_migration()
            migrated = _run_migrations()
            _DB_SCHEMA_READY_PATHS.add(db_key)
            if migrated:
                invalidate_security_settings_cache()
                print("[INFO] Banco de dados SQLite inicializado com sucesso.")
        finally:
            _INIT_STATE.in_init = prev_in_init


def _zzz_skill_cap(skill: Dict[str, Any], position: int) -> int:
    """Passiva Principal (tipo 5, a quinta da ficha) vai até 7; as outras habilidades, até 12."""
    kind = str(skill.get("type") or "")
    return 7 if kind == "5" or (not kind and position == 4) else 12


def fix_skills_json_max_levels():
    """Garante que os níveis máximos das habilidades/rastros estejam corretos no banco de dados."""
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT uid, name, game_id, skills_json FROM characters WHERE skills_json IS NOT NULL AND skills_json != ''"
            )
            rows = cursor.fetchall()
            updates = []
            for r in rows:
                s_json = r["skills_json"]
                if not s_json:
                    continue
                skills = _safe_json_loads(s_json, None, "characters.skills_json")
                if not isinstance(skills, list):
                    continue
                changed = False
                g_clean = (r["game_id"] or "hsr").lower().strip()
                for idx, sk in enumerate(skills):
                    if not isinstance(sk, dict):
                        continue
                    if g_clean == "hsr":
                        target_max = 6 if idx == 0 else (10 if idx < 4 else 1)
                    elif g_clean == "genshin":
                        target_max = 10 if idx < 3 else 1
                    else:
                        target_max = _zzz_skill_cap(sk, idx)

                    if sk.get("max_level") != target_max:
                        sk["max_level"] = target_max
                        changed = True

                if changed:
                    updates.append((json.dumps(skills, ensure_ascii=False), r["uid"], r["name"], r["game_id"]))

            if updates:
                cursor.executemany(
                    "UPDATE characters SET skills_json = ? WHERE uid = ? AND name = ? AND game_id = ?",
                    updates,
                )
    except Exception as e:
        print(f"[Aviso] Erro ao atualizar max_level das habilidades: {e}")


def save_account_snapshot(
    uid: str, game_id: str, roster_data: List[Dict[str, Any]], force: bool = False
) -> Optional[int]:
    """Calcula métricas agregadas ricas da conta e salva um snapshot completo com todos os personagens."""
    if not roster_data:
        return None

    uid = str(uid or "000000000").strip() or "000000000"

    from build_calculator import score_relic, normalize_char_name
    from calculators.grading import RV_FORMULA_VERSION, score_to_grade

    game_id_clean = (game_id or "hsr").lower().strip()
    max_lvl = 90 if game_id_clean == "genshin" else (80 if game_id_clean == "hsr" else 60)

    char_count = len(roster_data)
    five_star_count = sum(
        1 for c in roster_data if str(c.get("rarity", "")).startswith("5") or c.get("rarity") in [5, "5"]
    )
    four_star_count = char_count - five_star_count
    max_lvl_count = sum(1 for c in roster_data if c.get("level", 0) >= max_lvl)

    scores = []
    all_chars_data = []
    endgame_ready_count = 0
    total_relics = 0

    for c in roster_data:
        char_name = c.get("name", "")
        norm = normalize_char_name(char_name)
        lvl = c.get("level", 1)
        rarity = c.get("rarity", 4)
        rank_str = c.get("rank_str", "") or (
            f"C{c.get('constellation', 0)}" if "constellation" in c else f"E{c.get('rank', 0)}"
        )
        relics = c.get("relics", [])
        total_relics += len(relics)

        max_slots = 5 if game_id_clean == "genshin" else 6
        relic_scores = []
        for r in relics:
            slot = r.get("slot", "")
            main_stat = r.get("main") or r.get("main_stat") or ""
            sub_stats = r.get("sub") or r.get("sub_stats") or ""
            if isinstance(sub_stats, list):
                sub_stats_str = ", ".join(
                    [f"{s.get('name', '')}: {s.get('val', '')}" if isinstance(s, dict) else str(s) for s in sub_stats]
                )
            else:
                sub_stats_str = str(sub_stats)
            g, sc = score_relic(game_id_clean, str(c.get("id") or char_name), slot, main_stat, sub_stats_str)
            relic_scores.append(sc)

        char_score = round(sum(relic_scores) / max_slots, 1) if relic_scores else 0.0
        if char_score > 0:
            scores.append(char_score)

        grade = score_to_grade(char_score)

        if lvl >= max_lvl - 10 and char_score >= 50.0:
            endgame_ready_count += 1

        weapon_data = c.get("weapon") or {}
        if not weapon_data and c.get("weapon_name"):
            weapon_data = {
                "name": c.get("weapon_name", ""),
                "level": c.get("weapon_level", 1),
                "rank": c.get("weapon_rank", 1),
                "icon": c.get("weapon_icon", ""),
            }

        all_chars_data.append(
            {
                "id": str(c.get("id", "")),
                "name": char_name,
                "norm": norm,
                "level": lvl,
                "rarity": rarity,
                "rank_str": rank_str,
                "element": c.get("element", ""),
                "icon": c.get("icon", ""),
                "gacha_art": c.get("gacha_art", ""),
                "weapon": weapon_data,
                "weapon_name": weapon_data.get("name", ""),
                "weapon_level": weapon_data.get("level", 1),
                "relics": relics,
                "skills": c.get("skills", []),
                "ex_ranks": c.get("ex_ranks", []),
                "stats": c.get("stats", {}),
                "score": char_score,
                "grade": grade,
                "relics_count": len(relics),
            }
        )

    avg_score = round(sum(scores) / len(scores), 1) if scores else 0.0
    endgame_readiness_pct = min(100.0, round((endgame_ready_count / 8.0) * 100, 1))
    top_built = sorted(all_chars_data, key=lambda x: x["score"], reverse=True)[:5]

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    summary_json = json.dumps(
        {
            "rv_formula_version": RV_FORMULA_VERSION,
            "total_chars": char_count,
            "five_stars": five_star_count,
            "four_stars": four_star_count,
            "max_level_count": max_lvl_count,
            "avg_score": avg_score,
            "endgame_readiness_pct": endgame_readiness_pct,
            "endgame_ready_count": endgame_ready_count,
            "total_relics_analyzed": total_relics,
            "top_built_characters": top_built,
            "all_characters": all_chars_data,
        }
    )

    with get_connection() as conn:
        cursor = conn.cursor()

        # Verifica se já existe um snapshot gravado para este UID e jogo
        cursor.execute(
            """
            SELECT id, snapshot_json, character_count, five_star_count, average_build_score 
            FROM account_snapshots 
            WHERE game_id = ? AND uid = ? 
            ORDER BY id DESC LIMIT 1
        """,
            (game_id_clean, uid),
        )
        latest_row = cursor.fetchone()

        if latest_row and not force:
            latest_json_str = latest_row["snapshot_json"]
            try:
                latest_data = json.loads(latest_json_str or "{}")
                latest_chars = latest_data.get("all_characters") or []

                same_counts = (
                    latest_row["character_count"] == char_count
                    and latest_row["five_star_count"] == five_star_count
                    and abs(latest_row["average_build_score"] - avg_score) < 0.01
                )

                if same_counts and len(latest_chars) == len(all_chars_data):
                    latest_map = {(c.get("norm") or c.get("name", "").lower().strip()): c for c in latest_chars}
                    has_changes = False

                    for cur_c in all_chars_data:
                        norm = cur_c.get("norm") or cur_c.get("name", "").lower().strip()
                        prev_c = latest_map.get(norm)
                        if not prev_c:
                            has_changes = True
                            break

                        if (
                            cur_c.get("level") != prev_c.get("level")
                            or cur_c.get("rank_str") != prev_c.get("rank_str")
                            or cur_c.get("score") != prev_c.get("score")
                            or json.dumps(cur_c.get("weapon"), sort_keys=True)
                            != json.dumps(prev_c.get("weapon"), sort_keys=True)
                            or json.dumps(cur_c.get("relics"), sort_keys=True)
                            != json.dumps(prev_c.get("relics"), sort_keys=True)
                            or json.dumps(cur_c.get("skills"), sort_keys=True)
                            != json.dumps(prev_c.get("skills"), sort_keys=True)
                            or json.dumps(cur_c.get("ex_ranks") or [], sort_keys=True)
                            != json.dumps(prev_c.get("ex_ranks") or [], sort_keys=True)
                        ):
                            has_changes = True
                            break

                    if not has_changes:
                        print(
                            f"[INFO] Roster de {game_id_clean.upper()} (UID {uid}) não sofreu nenhuma alteração. Nulo o salvamento de snapshot duplicado."
                        )
                        return int(latest_row["id"])
            except Exception as check_err:
                print(f"[AVISO] Falha ao comparar com o último snapshot: {check_err}")

        cursor.execute(
            """
        INSERT INTO account_snapshots (uid, game_id, character_count, five_star_count, average_build_score, snapshot_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
            (uid, game_id_clean, char_count, five_star_count, avg_score, summary_json, now_str),
        )
        return int(cursor.lastrowid) if cursor.lastrowid is not None else None


def _without_cosmetics(value: Any) -> Any:
    """Tira o que muda sem a build mudar: URLs de ícone, descrições e procs (calculados; ausentes em snapshots antigos)."""
    if isinstance(value, dict):
        return {k: _without_cosmetics(v) for k, v in value.items() if k not in ("icon", "desc", "gacha_art", "sub_procs")}
    if isinstance(value, list):
        return [_without_cosmetics(v) for v in value]
    return value


def compare_two_snapshots(game_id: str, snap_id_a: int, snap_id_b: int) -> Dict[str, Any]:
    """Compara minuciosamente dois snapshots quaisquer pelo ID para exibir diffs de personagens, atributos, armas e relíquias."""
    from calculators.grading import formula_version_of

    game_clean = (game_id or "").lower().strip()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, uid, game_id, character_count, five_star_count, average_build_score, snapshot_json, created_at
            FROM account_snapshots WHERE id IN (?, ?) AND game_id = ?
            """,
            (snap_id_a, snap_id_b, game_clean),
        )
        rows = {r["id"]: dict(r) for r in cursor.fetchall()}

        if snap_id_a not in rows or snap_id_b not in rows:
            return {}

        snap_a = rows[snap_id_a]
        snap_b = rows[snap_id_b]

        # Garantir que A é o snapshot mais antigo e B é o mais recente
        if snap_a["created_at"] > snap_b["created_at"] or (
            snap_a["created_at"] == snap_b["created_at"] and snap_a["id"] > snap_b["id"]
        ):
            snap_a, snap_b = snap_b, snap_a

        details_a = _safe_json_loads(snap_a.get("snapshot_json"), dict, "account_snapshots.snapshot_json")
        if not isinstance(details_a, dict):
            details_a = {}
        details_b = _safe_json_loads(snap_b.get("snapshot_json"), dict, "account_snapshots.snapshot_json")
        if not isinstance(details_b, dict):
            details_b = {}

        chars_a = details_a.get("all_characters") or details_a.get("top_built_characters") or []
        chars_b = details_b.get("all_characters") or details_b.get("top_built_characters") or []

        map_a = {(c.get("norm") or c.get("name", "").lower().strip()): c for c in chars_a}
        map_b = {(c.get("norm") or c.get("name", "").lower().strip()): c for c in chars_b}

        delta_chars = snap_b.get("character_count", 0) - snap_a.get("character_count", 0)
        delta_5star = snap_b.get("five_star_count", 0) - snap_a.get("five_star_count", 0)
        delta_avg_score = round(snap_b.get("average_build_score", 0.0) - snap_a.get("average_build_score", 0.0), 1)

        version_a, version_b = formula_version_of(details_a), formula_version_of(details_b)
        formula_changed = version_a != version_b

        readiness_a = details_a.get("endgame_readiness_pct", 0.0)
        readiness_b = details_b.get("endgame_readiness_pct", 0.0)
        delta_readiness = round(readiness_b - readiness_a, 1)

        cursor.execute("SELECT name, raw_md, stats_json FROM characters")
        char_db_map = {}
        for r in cursor.fetchall():
            r_keys = r.keys()
            st = _safe_json_loads(r["stats_json"], dict, "characters.stats_json") if "stats_json" in r_keys else {}
            if not isinstance(st, dict):
                st = {}
            if not st and r["raw_md"]:
                st = parse_stats_from_raw_md(r["raw_md"])
            if st:
                char_db_map[r["name"].lower().strip()] = st

        all_norms = list(dict.fromkeys(list(map_b.keys()) + list(map_a.keys())))
        char_diffs = []

        for norm in all_norms:
            ca = map_a.get(norm)
            cb = map_b.get(norm)

            if not ca and cb:
                if not cb.get("stats"):
                    cb["stats"] = char_db_map.get((cb.get("name") or "").lower().strip(), {})
                char_diffs.append(
                    {
                        "name": cb.get("name"),
                        "norm": norm,
                        "icon": cb.get("icon"),
                        "rarity": cb.get("rarity", 4),
                        "element": cb.get("element", ""),
                        "is_new": True,
                        "is_modified": True,
                        "base": None,
                        "target": cb,
                        "diffs": {
                            "level_diff": cb.get("level", 1),
                            "score_diff": cb.get("score", 0.0),
                            "rank_changed": False,
                            "weapon_changed": False,
                        },
                    }
                )
            elif ca and not cb:
                if not ca.get("stats"):
                    ca["stats"] = char_db_map.get((ca.get("name") or "").lower().strip(), {})
                char_diffs.append(
                    {
                        "name": ca.get("name"),
                        "norm": norm,
                        "icon": ca.get("icon"),
                        "rarity": ca.get("rarity", 4),
                        "element": ca.get("element", ""),
                        "is_new": False,
                        "is_removed": True,
                        "base": ca,
                        "target": None,
                        "diffs": {},
                    }
                )
            else:
                lvl_diff = cb.get("level", 0) - ca.get("level", 0)
                score_diff = round(cb.get("score", 0.0) - ca.get("score", 0.0), 1)
                rank_changed = ca.get("rank_str") != cb.get("rank_str")

                w_a = ca.get("weapon") or {"name": ca.get("weapon_name", ""), "level": ca.get("weapon_level", 1)}
                w_b = cb.get("weapon") or {"name": cb.get("weapon_name", ""), "level": cb.get("weapon_level", 1)}
                weapon_changed = w_a.get("name") != w_b.get("name")
                weapon_upgraded = w_a.get("level") != w_b.get("level") or w_a.get("rank") != w_b.get("rank")

                relics_a = ca.get("relics", [])
                relics_b = cb.get("relics", [])
                relics_changed = _without_cosmetics(relics_a) != _without_cosmetics(relics_b)

                skills_a = ca.get("skills", [])
                skills_b = cb.get("skills", [])
                skills_changed = _without_cosmetics(skills_a) != _without_cosmetics(skills_b)

                stats_a = (
                    ca.get("stats")
                    or parse_stats_from_raw_md(ca.get("raw_md", ""))
                    or char_db_map.get((ca.get("name") or "").lower().strip(), {})
                )
                stats_b = (
                    cb.get("stats")
                    or parse_stats_from_raw_md(cb.get("raw_md", ""))
                    or char_db_map.get((cb.get("name") or "").lower().strip(), {})
                )
                ca["stats"] = stats_a
                cb["stats"] = stats_b
                # Só os valores: o rótulo de um atributo já foi corrigido entre versões ("Impactoo" → "Impacto")
                stats_changed = sorted(map(str, stats_a.values())) != sorted(map(str, stats_b.values()))

                is_modified = (
                    lvl_diff != 0
                    or (score_diff != 0.0 and not formula_changed)
                    or rank_changed
                    or weapon_changed
                    or weapon_upgraded
                    or relics_changed
                    or skills_changed
                    or stats_changed
                )

                char_diffs.append(
                    {
                        "name": cb.get("name") or ca.get("name"),
                        "norm": norm,
                        "icon": cb.get("icon") or ca.get("icon"),
                        "rarity": cb.get("rarity") or ca.get("rarity", 4),
                        "element": cb.get("element") or ca.get("element", ""),
                        "is_new": False,
                        "is_modified": is_modified,
                        "base": ca,
                        "target": cb,
                        "diffs": {
                            "level_diff": lvl_diff,
                            "score_diff": score_diff,
                            "rank_changed": rank_changed,
                            "weapon_changed": weapon_changed,
                            "weapon_upgraded": weapon_upgraded,
                            "relics_changed": relics_changed,
                            "skills_changed": skills_changed,
                            "stats_changed": stats_changed,
                        },
                    }
                )

        return {
            "game_id": game_id,
            "snap_a": {
                "id": snap_a["id"],
                "created_at": snap_a["created_at"],
                "character_count": snap_a["character_count"],
                "five_star_count": snap_a["five_star_count"],
                "average_build_score": snap_a["average_build_score"],
                "endgame_readiness_pct": readiness_a,
                "rv_formula_version": version_a,
            },
            "snap_b": {
                "id": snap_b["id"],
                "created_at": snap_b["created_at"],
                "character_count": snap_b["character_count"],
                "five_star_count": snap_b["five_star_count"],
                "average_build_score": snap_b["average_build_score"],
                "endgame_readiness_pct": readiness_b,
                "rv_formula_version": version_b,
            },
            "rv_formula_changed": formula_changed,
            "summary_diff": {
                "delta_chars": delta_chars,
                "delta_5star": delta_5star,
                "delta_avg_score": delta_avg_score,
                "delta_readiness": delta_readiness,
            },
            "char_diffs": char_diffs,
        }


SNAPSHOT_KEEP_ALL_DAYS = 2
SNAPSHOT_KEEP_DAILY_DAYS = 30
SNAPSHOT_LIST_FIELDS = ("id", "name", "icon", "level", "rarity", "rank_str", "score", "grade")
_VACUUM_MIN_FREE_BYTES = 10 * 1024 * 1024


def select_expired_snapshots(rows: List[Tuple[int, str]], today: date) -> List[int]:
    """Recebe (id, created_at) de uma conta e devolve os ids que saem na retenção.

    Fica tudo dos 2 últimos dias, o último de cada dia por 30 dias, o último de cada semana antes disso
    e sempre o primeiro snapshot da conta. Datas ilegíveis nunca são apagadas.
    """
    ordered = sorted(rows, key=lambda r: (r[1], r[0]), reverse=True)
    seen, expired = set(), []
    for snap_id, created_at in ordered[:-1]:
        try:
            day = date.fromisoformat(str(created_at)[:10])
        except ValueError:
            continue
        age = (today - day).days
        if age < SNAPSHOT_KEEP_ALL_DAYS:
            continue
        period = day if age < SNAPSHOT_KEEP_DAILY_DAYS else day.isocalendar()[:2]
        if period in seen:
            expired.append(snap_id)
        seen.add(period)
    return expired


def prune_account_snapshots(now: Optional[datetime] = None) -> int:
    """Aplica a retenção por conta e devolve o espaço ao disco quando sobra muito. Retorna quantos saíram."""
    today = (now or datetime.now()).date()
    with get_connection() as conn:
        accounts: Dict[Tuple[str, str], List[Tuple[int, str]]] = {}
        for r in conn.execute("SELECT id, game_id, uid, created_at FROM account_snapshots"):
            accounts.setdefault((r["game_id"], r["uid"]), []).append((r["id"], r["created_at"]))
        expired = [snap_id for rows in accounts.values() for snap_id in select_expired_snapshots(rows, today)]
        conn.executemany("DELETE FROM account_snapshots WHERE id = ?", [(i,) for i in expired])
    if expired:
        with contextlib.closing(_open_raw_connection()) as conn:
            free, page_size = (conn.execute(f"PRAGMA {p}").fetchone()[0] for p in ("freelist_count", "page_size"))
            if free * page_size >= _VACUUM_MIN_FREE_BYTES:
                try:
                    conn.execute("VACUUM")
                except sqlite3.OperationalError as exc:
                    logger.warning("[DB] VACUUM adiado: %s", exc)
    return len(expired)


def get_snapshot_characters(game_id: str, snapshot_id: int) -> Optional[List[Dict[str, Any]]]:
    """Personagens de um snapshot, só com os campos do card da timeline. None se ele não existir."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT snapshot_json FROM account_snapshots WHERE id = ? AND game_id = ?", (snapshot_id, game_id)
        ).fetchone()
    if not row:
        return None
    details = _safe_json_loads(row["snapshot_json"], dict, "account_snapshots.snapshot_json")
    if not isinstance(details, dict):
        return []
    chars = details.get("all_characters") or details.get("top_built_characters") or []
    return [{k: c[k] for k in SNAPSHOT_LIST_FIELDS if c.get(k) is not None} for c in chars]


def get_account_history_count(game_id: str, uid: Optional[str] = None) -> int:
    """Retorna o total de snapshots registrados para o jogo (e opcionalmente UID)."""
    with get_connection() as conn:
        cursor = conn.cursor()
        if uid:
            cursor.execute("SELECT COUNT(*) FROM account_snapshots WHERE game_id = ? AND uid = ?", (game_id, uid))
        else:
            cursor.execute("SELECT COUNT(*) FROM account_snapshots WHERE game_id = ?", (game_id,))
        row = cursor.fetchone()
        return int(row[0]) if row else 0


def get_account_history(
    game_id: str, uid: Optional[str] = None, limit: int = 50, offset: int = 0
) -> List[Dict[str, Any]]:
    """Retorna os snapshots mais recentes em ordem cronológica, comparando cada snapshot com o anterior."""
    from calculators.grading import formula_version_of

    with get_connection() as conn:
        cursor = conn.cursor()
        if uid:
            cursor.execute(
                """
            SELECT id, uid, game_id, character_count, five_star_count, average_build_score, created_at
            FROM account_snapshots WHERE game_id = ? AND uid = ? ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?
            """,
                (game_id, uid, limit, offset),
            )
        else:
            cursor.execute(
                """
            SELECT id, uid, game_id, character_count, five_star_count, average_build_score, created_at
            FROM account_snapshots WHERE game_id = ? ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?
            """,
                (game_id, limit, offset),
            )
        rows = list(reversed(cursor.fetchall()))

        result = []
        prev_chars_map = {}
        prev_total_chars = 0
        prev_five_stars = 0
        prev_avg_score = 0.0
        prev_version = 0

        for idx, r in enumerate(rows):
            snap = dict(r)
            # Um JSON por vez na memória: cada um passa de 500 KB
            cursor.execute("SELECT snapshot_json FROM account_snapshots WHERE id = ?", (snap["id"],))
            details = _safe_json_loads(cursor.fetchone()[0], dict, "account_snapshots.snapshot_json")
            if not isinstance(details, dict):
                details = {}

            # A listagem leva só o resumo; os personagens vêm de get_snapshot_characters
            snap["details"] = {
                k: v for k, v in details.items() if k not in ("all_characters", "top_built_characters")
            }
            current_chars = details.get("all_characters") or details.get("top_built_characters") or []

            version = formula_version_of(details)
            formula_changed = idx > 0 and version != prev_version
            snap["rv_formula_version"] = version
            snap["rv_formula_changed"] = formula_changed
            prev_version = version

            char_diffs = []
            if idx > 0:
                snap["delta_chars"] = snap["character_count"] - prev_total_chars
                snap["delta_5star"] = snap["five_star_count"] - prev_five_stars
                snap["delta_avg_score"] = round(snap["average_build_score"] - prev_avg_score, 1)

                for c in current_chars:
                    norm = c.get("norm") or c.get("name", "").lower()
                    prev_c = prev_chars_map.get(norm)

                    if not prev_c:
                        char_diffs.append(
                            {
                                "name": c.get("name"),
                                "icon": c.get("icon"),
                                "is_new": True,
                                "level_curr": c.get("level"),
                                "rank_curr": c.get("rank_str"),
                                "score_curr": c.get("score"),
                                "grade_curr": c.get("grade"),
                                "weapon_curr": c.get("weapon_name"),
                            }
                        )
                    else:
                        lvl_diff = c.get("level", 0) - prev_c.get("level", 0)
                        # Nota recalculada por outra fórmula não é mudança na build
                        score_diff = (
                            0.0 if formula_changed else round(c.get("score", 0.0) - prev_c.get("score", 0.0), 1)
                        )
                        rank_changed = c.get("rank_str") != prev_c.get("rank_str")
                        weapon_changed = c.get("weapon_name") != prev_c.get("weapon_name")

                        if lvl_diff != 0 or score_diff != 0.0 or rank_changed or weapon_changed:
                            char_diffs.append(
                                {
                                    "name": c.get("name"),
                                    "icon": c.get("icon"),
                                    "is_new": False,
                                    "level_prev": prev_c.get("level"),
                                    "level_curr": c.get("level"),
                                    "level_diff": lvl_diff,
                                    "rank_prev": prev_c.get("rank_str"),
                                    "rank_curr": c.get("rank_str"),
                                    "score_prev": prev_c.get("score"),
                                    "score_curr": c.get("score"),
                                    "score_diff": score_diff,
                                    "grade_curr": c.get("grade"),
                                    "weapon_curr": c.get("weapon_name"),
                                }
                            )
            else:
                snap["delta_chars"] = 0
                snap["delta_5star"] = 0
                snap["delta_avg_score"] = 0.0

            snap["char_diffs"] = char_diffs

            prev_chars_map = {(c.get("norm") or c.get("name", "").lower()): c for c in current_chars}
            prev_total_chars = snap["character_count"]
            prev_five_stars = snap["five_star_count"]
            prev_avg_score = snap["average_build_score"]

            result.append(snap)

        return result


# ==========================================================================
# FUNÇÕES DE PERSISTÊNCIA E LEITURA DE DADOS
# ==========================================================================


def save_game_account(uid: str, game_id: str, nickname: str, level: int, active_days: Optional[int] = None) -> None:
    """Salva ou atualiza os dados do perfil de uma conta de jogo."""
    with get_connection() as conn:
        cursor = conn.cursor()

        # Se active_days for 0 ou None, preserva o valor atual salvo se houver
        if not active_days:
            cursor.execute("SELECT active_days FROM game_accounts WHERE game_id = ? AND uid = ?", (game_id, uid))
            row = cursor.fetchone()
            if row and row["active_days"]:
                active_days = row["active_days"]

        cursor.execute(
            """
        INSERT OR REPLACE INTO game_accounts (uid, game_id, nickname, level, active_days, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
            (uid, game_id, nickname, level, active_days or 0, datetime.now().isoformat()),
        )


def save_character(
    uid: str,
    game_id: str,
    name: str,
    level: int,
    rarity: int,
    rank_str: str,
    element: str,
    icon: str,
    weapon_name: str,
    weapon_level: int,
    weapon_rank: int,
    weapon_icon: str,
    raw_md: str,
    char_id: Optional[str] = None,
    gacha_art: Optional[str] = None,
    skills_json: Optional[str] = None,
    stats_json: Optional[str] = None,
    ranks_json: Optional[str] = None,
    weapon_rarity: Optional[int] = None,
    sets_json: Optional[str] = None,
    ex_ranks_json: Optional[str] = None,
    weapon_info_json: Optional[str] = None,
    sets_detail_json: Optional[str] = None,
    base_stats_json: Optional[str] = None,
) -> None:
    """Salva ou atualiza as informações de um personagem no SQLite."""
    if weapon_rarity is None and weapon_name:
        weapon_rarity = get_weapon_rarity(game_id, weapon_name)
    if sets_json is None and raw_md:
        parsed_sets = parse_sets_from_raw_md(raw_md)
        if parsed_sets:
            sets_json = json.dumps(parsed_sets, ensure_ascii=False)

    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
        INSERT OR REPLACE INTO characters (
            uid, game_id, name, level, rarity, rank_str, element, icon, gacha_art,
            weapon_name, weapon_level, weapon_rank, weapon_icon, raw_md, char_id, skills_json, stats_json, ranks_json,
            weapon_rarity, sets_json, ex_ranks_json, weapon_info_json, sets_detail_json,
            base_stats_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                uid,
                game_id,
                name,
                level,
                rarity,
                rank_str,
                element,
                icon,
                gacha_art,
                weapon_name,
                weapon_level,
                weapon_rank,
                weapon_icon,
                raw_md,
                char_id,
                skills_json,
                stats_json,
                ranks_json,
                weapon_rarity,
                sets_json,
                ex_ranks_json,
                weapon_info_json,
                sets_detail_json,
                base_stats_json,
            ),
        )


def clear_character_relics(uid: str, game_id: str, character_name: str) -> None:
    """Remove todas as relíquias/artefatos cadastrados de um personagem para atualização."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
        DELETE FROM character_relics WHERE game_id = ? AND uid = ? AND character_name = ?
        """,
            (game_id, uid, character_name),
        )


def _serialize_sub_procs(raw_procs: Any) -> Optional[str]:
    """Serializa lista de procs para string JSON (ou None se ausente)."""
    if raw_procs is None or raw_procs == "":
        return None
    if isinstance(raw_procs, str):
        return raw_procs
    if isinstance(raw_procs, list):
        return json.dumps(raw_procs)
    return None


def save_relic(
    uid: str,
    game_id: str,
    character_name: str,
    name: str,
    slot: str,
    main_stat: str,
    sub_stats: str,
    icon: str,
    rarity: Optional[int] = 5,
    set_name: Optional[str] = None,
    sub_stats_procs: Optional[Any] = None,
) -> None:
    """Salva uma nova relíquia/artefato/disco vinculado a um personagem."""
    with get_connection() as conn:
        cursor = conn.cursor()
        clean_name = clean_relic_name(name) if name else name
        clean_set = clean_relic_name(set_name) if set_name else None
        piece_rarity = rarity if (rarity is not None and rarity > 0) else 5
        procs_json = _serialize_sub_procs(sub_stats_procs)
        cursor.execute(
            """
        INSERT INTO character_relics (uid, game_id, character_name, name, slot, main_stat, sub_stats, sub_stats_procs, icon, rarity, set_name)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (uid, game_id, character_name, clean_name, slot, main_stat, sub_stats, procs_json, icon, piece_rarity, clean_set),
        )


def save_relics_batch(
    uid: str,
    game_id: str,
    character_name: str,
    relics: List[Dict[str, Any]],
    clear_existing: bool = False,
) -> int:
    """Salva um lote de relíquias/artefatos/discos em uma única transação via executemany."""
    if not relics and not clear_existing:
        return 0
    rows = []
    for r in relics or []:
        raw_name = r.get("name", "")
        clean_name = clean_relic_name(raw_name) if raw_name else raw_name
        raw_set = r.get("set_name")
        clean_set = clean_relic_name(raw_set) if raw_set else None
        rarity = r.get("rarity")
        try:
            piece_rarity = int(rarity) if (rarity is not None and int(rarity) > 0) else 5
        except (ValueError, TypeError):
            piece_rarity = 5
        raw_procs = r.get("sub_stats_procs") if r.get("sub_stats_procs") is not None else r.get("sub_procs")
        procs_json = _serialize_sub_procs(raw_procs)
        rows.append(
            (
                uid,
                game_id,
                character_name,
                clean_name,
                r.get("slot", ""),
                r.get("main_stat", r.get("main", "")),
                r.get("sub_stats", r.get("sub", "")),
                procs_json,
                r.get("icon", ""),
                piece_rarity,
                clean_set,
            )
        )
    with get_connection() as conn:
        cursor = conn.cursor()
        if clear_existing:
            cursor.execute(
                "DELETE FROM character_relics WHERE game_id = ? AND uid = ? AND character_name = ?",
                (game_id, uid, character_name),
            )
        if rows:
            cursor.executemany(
                """
                INSERT INTO character_relics (uid, game_id, character_name, name, slot, main_stat, sub_stats, sub_stats_procs, icon, rarity, set_name)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
    return len(rows)


def get_roster_data(game_id: str, uid: Optional[str] = None) -> List[Dict[str, Any]]:
    """Obtém o roster completo de personagens e suas relíquias vinculadas para um jogo e UID ativo."""
    game_clean = (game_id or "").lower().strip()
    target_uid = str(uid).strip() if uid else get_active_uid(game_clean)
    with get_connection() as conn:
        cursor = conn.cursor()
        rows = []
        char_cols = """
            uid, game_id, name, level, rarity, rank_str, element, icon, gacha_art,
            weapon_name, weapon_level, weapon_rank, weapon_icon, char_id,
            skills_json, stats_json, ranks_json, weapon_rarity, sets_json, ex_ranks_json,
            weapon_info_json, sets_detail_json, base_stats_json, raw_md
        """
        if target_uid:
            cursor.execute(
                f"""
            SELECT {char_cols} FROM characters WHERE game_id = ? AND uid = ? ORDER BY rarity DESC, level DESC
            """,
                (game_clean, target_uid),
            )
            rows = cursor.fetchall()
        elif uid is None:
            cursor.execute(
                f"""
            SELECT {char_cols} FROM characters WHERE game_id = ? ORDER BY rarity DESC, level DESC
            """,
                (game_clean,),
            )
            rows = cursor.fetchall()

        # Pré-carrega todas as relíquias dos personagens retornados em uma única consulta em lote (elimina N+1)
        uids_present = list({r["uid"] for r in rows if r["uid"]})
        relics_by_char = {}
        if uids_present:
            placeholders = ",".join(["?"] * len(uids_present))
            cursor.execute(
                f"""
                SELECT uid, character_name, name, slot, main_stat as main, sub_stats as sub, sub_stats_procs, icon, rarity, set_name 
                FROM character_relics 
                WHERE game_id = ? AND uid IN ({placeholders})
                """,
                [game_clean, *uids_present],
            )
            for rel in cursor.fetchall():
                key = (rel["uid"], rel["character_name"])
                if key not in relics_by_char:
                    relics_by_char[key] = []
                r_dict = dict(rel)
                raw_procs_str = r_dict.pop("sub_stats_procs", None)
                if raw_procs_str:
                    parsed_procs = _safe_json_loads(raw_procs_str, list, "character_relics.sub_stats_procs")
                    if isinstance(parsed_procs, list) and parsed_procs:
                        r_dict["sub_procs"] = parsed_procs
                if r_dict.get("name"):
                    r_dict["name"] = clean_relic_name(r_dict["name"])
                if not r_dict.get("rarity"):
                    r_dict["rarity"] = 5
                relics_by_char[key].append(r_dict)

        roster = []
        for r in rows:
            r_keys = r.keys()
            relics_list = relics_by_char.get((r["uid"], r["name"]), [])

            skills_list = (
                _safe_json_loads(r["skills_json"], list, "characters.skills_json")
                if "skills_json" in r_keys
                else []
            )
            if not isinstance(skills_list, list):
                skills_list = []
            if not skills_list and "raw_md" in r_keys and r["raw_md"]:
                skills_list = parse_skills_from_raw_md(r["raw_md"])

            stats_dict = (
                _safe_json_loads(r["stats_json"], dict, "characters.stats_json")
                if "stats_json" in r_keys
                else {}
            )
            if not isinstance(stats_dict, dict):
                stats_dict = {}
            if not stats_dict and "raw_md" in r_keys and r["raw_md"]:
                stats_dict = parse_stats_from_raw_md(r["raw_md"])

            ranks_list = (
                _safe_json_loads(r["ranks_json"], list, "characters.ranks_json")
                if "ranks_json" in r_keys
                else []
            )
            if not isinstance(ranks_list, list):
                ranks_list = []

            if not ranks_list:
                rank_str_val = r["rank_str"] if "rank_str" in r_keys and r["rank_str"] else "C0"
                m_rank = re.search(r"\d+", str(rank_str_val))
                char_rank_num = int(m_rank.group(0)) if m_rank else 0
                name_prefix = (
                    "Constelação" if game_id == "genshin" else ("Cinema Mental" if game_id == "zzz" else "Eidolon")
                )
                for p in range(1, 7):
                    ranks_list.append(
                        {
                            "pos": p,
                            "name": f"{name_prefix} {p}",
                            "icon": "",
                            "desc": "",
                            "is_unlocked": p <= char_rank_num,
                        }
                    )

            # Arma com raridade calculada/preservada e metadados extras (passiva/stats)
            weapon_data = None
            if r["weapon_name"]:
                calc_rarity = get_weapon_rarity(game_clean, r["weapon_name"])
                w_rarity = calc_rarity if calc_rarity else (r["weapon_rarity"] if ("weapon_rarity" in r_keys and r["weapon_rarity"]) else 4)
                weapon_data = {
                    "name": r["weapon_name"],
                    "level": r["weapon_level"],
                    "rank": r["weapon_rank"],
                    "icon": r["weapon_icon"],
                    "rarity": w_rarity,
                }
                if "weapon_info_json" in r_keys and r["weapon_info_json"]:
                    parsed_w_info = _safe_json_loads(r["weapon_info_json"], dict, "characters.weapon_info_json")
                    if isinstance(parsed_w_info, dict):
                        for extra_k in ("passive_name", "desc", "main_stat", "sub_stat", "type"):
                            if parsed_w_info.get(extra_k):
                                weapon_data[extra_k] = parsed_w_info[extra_k]

            # Conjuntos de relíquias com efeito ativo (>= 2 peças)
            sets_list = (
                _safe_json_loads(r["sets_json"], list, "characters.sets_json")
                if "sets_json" in r_keys
                else []
            )
            if not isinstance(sets_list, list):
                sets_list = []
            if not sets_list and "raw_md" in r_keys and r["raw_md"]:
                sets_list = parse_sets_from_raw_md(r["raw_md"])

            sets_detail_list = []
            if "sets_detail_json" in r_keys and r["sets_detail_json"]:
                parsed_sd = _safe_json_loads(r["sets_detail_json"], list, "characters.sets_detail_json")
                if isinstance(parsed_sd, list):
                    sets_detail_list = parsed_sd

            ex_ranks_list = []
            if "ex_ranks_json" in r_keys and r["ex_ranks_json"]:
                parsed_ex = _safe_json_loads(r["ex_ranks_json"], list, "characters.ex_ranks_json")
                if isinstance(parsed_ex, list):
                    ex_ranks_list = parsed_ex

            char_dict = {
                "id": r["char_id"] if "char_id" in r_keys and r["char_id"] else "",
                "uid": r["uid"],
                "name": r["name"],
                "level": r["level"],
                "rarity": r["rarity"],
                "rank_str": r["rank_str"],
                "element": r["element"],
                "icon": r["icon"],
                "gacha_art": r["gacha_art"] if "gacha_art" in r_keys else None,
                "weapon": weapon_data,
                "sets": sets_list,
                "sets_detail": sets_detail_list,
                "relics": relics_list,
                "skills": skills_list,
                "ranks": ranks_list,
                "ex_ranks": ex_ranks_list,
                "constellations": ranks_list,
                "mindscapes": ranks_list,
                "stats": stats_dict,
                "base_stats": _safe_json_loads(r["base_stats_json"], dict, "characters.base_stats_json") or {},
                "raw_md": r["raw_md"] if "raw_md" in r_keys else None,
            }
            roster.append(char_dict)

        return roster


def get_character_build_md(game_id: str, char_name: str) -> str:
    """Busca o detalhe bruto em markdown de um personagem no banco de dados."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
        SELECT raw_md FROM characters WHERE game_id = ? AND name = ? COLLATE NOCASE
        """,
            (game_id, char_name),
        )
        row = cursor.fetchone()
        return row["raw_md"] if row else ""


def save_daily_notes(
    uid: str, game_id: str, nickname: str, current_energy: int, max_energy: int, recovery_time: str, extra_info: dict
) -> None:
    """Salva no cache local o status de energia/resina/bateria do jogador."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
        INSERT OR REPLACE INTO daily_notes_cache (uid, game_id, nickname, current_energy, max_energy, recovery_time, extra_info, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                uid,
                game_id,
                nickname,
                current_energy,
                max_energy,
                recovery_time,
                json.dumps(extra_info, ensure_ascii=False),
                datetime.now().isoformat(),
            ),
        )


def get_cached_daily_notes() -> Dict[str, Dict[str, Any]]:
    """Retorna as notas diárias mais recentes para cada jogo registrado."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT d.uid, d.game_id, d.nickname, d.current_energy, d.max_energy,
                   d.recovery_time, d.extra_info, d.updated_at, COALESCE(a.level, 0) as account_level
            FROM daily_notes_cache d
            LEFT JOIN game_accounts a ON d.uid = a.uid AND d.game_id = a.game_id
        """)
        rows = cursor.fetchall()

        notes = {}
        for r in rows:
            game_id = r["game_id"]
            level = r["account_level"]

            # Caso haja múltiplas contas registradas para o mesmo jogo, seleciona a de maior nível
            if game_id not in notes or level > notes[game_id].get("account_level", 0):
                notes[game_id] = {
                    "uid": r["uid"],
                    "nickname": r["nickname"],
                    "current_energy": r["current_energy"],
                    "max_energy": r["max_energy"],
                    "recovery_time": r["recovery_time"],
                    "extra_info": _safe_json_loads(r["extra_info"], dict, "daily_notes_cache.extra_info"),
                    "updated_at": r["updated_at"],
                    "account_level": level,
                }
        return notes


def save_checkin_log(game_id: str, uid: str, status: str, message: str) -> None:
    """Registra uma execução de check-in diário no histórico do SQLite."""
    with get_connection() as conn:
        cursor = conn.cursor()
        today = datetime.now().strftime("%Y-%m-%d")
        timestamp = datetime.now().isoformat()
        cursor.execute(
            """
        INSERT INTO daily_checkin_logs (date, game_id, uid, status, message, timestamp)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
            (today, game_id, uid, status, message, timestamp),
        )


def get_today_checkin_logs() -> List[Dict[str, Any]]:
    """Retorna os logs de check-in diário efetuados na data atual."""
    with get_connection() as conn:
        cursor = conn.cursor()
        today = datetime.now().strftime("%Y-%m-%d")
        cursor.execute(
            """
        SELECT game_id, uid, status, message, timestamp FROM daily_checkin_logs 
        WHERE date = ? ORDER BY timestamp DESC
        """,
            (today,),
        )
        rows = cursor.fetchall()
        return [dict(r) for r in rows]


def set_active_account(game_id: str, uid: str) -> bool:
    """Define a conta ativa para um determinado jogo no SQLite."""
    game_clean = (game_id or "").lower().strip()
    uid_clean = str(uid).strip()
    updated_at = datetime.now().isoformat()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT OR REPLACE INTO active_accounts (game_id, active_uid, updated_at)
            VALUES (?, ?, ?)
        """,
            (game_clean, uid_clean, updated_at),
        )
    return True


def _resolve_fallback_active_uid(cursor: sqlite3.Cursor, game_clean: str) -> Optional[str]:
    """Resolve o UID padrão priorizando contas com personagens sincronizados, maior nível e atualização recente."""
    cursor.execute(
        """
        SELECT ga.uid
        FROM game_accounts ga
        WHERE ga.game_id = ?
        ORDER BY
            (SELECT COUNT(*) FROM characters c WHERE c.game_id = ga.game_id AND c.uid = ga.uid) DESC,
            ga.level DESC,
            ga.updated_at DESC
        LIMIT 1
        """,
        (game_clean,),
    )
    fb = cursor.fetchone()
    return str(fb["uid"]) if fb and fb["uid"] else None


def _is_orphan_uid(cursor: sqlite3.Cursor, game_clean: str, uid: str) -> bool:
    """UID sem conta cadastrada, sem personagens e sem histórico de gacha no banco local."""
    cursor.execute(
        """
        SELECT EXISTS(SELECT 1 FROM game_accounts WHERE game_id = :g AND uid = :u)
            OR EXISTS(SELECT 1 FROM characters WHERE game_id = :g AND uid = :u)
            OR EXISTS(SELECT 1 FROM gacha_pulls_history WHERE game_id = :g AND uid = :u)
        """,
        {"g": game_clean, "u": uid},
    )
    return not cursor.fetchone()[0]


def _resolve_active_uid(cursor: sqlite3.Cursor, game_clean: str, marked_uid: Any) -> Optional[str]:
    """Usa o UID marcado; se ele for órfão e houver uma conta conhecida, cai nela."""
    uid = str(marked_uid) if marked_uid else ""
    if uid and not _is_orphan_uid(cursor, game_clean, uid):
        return uid
    return _resolve_fallback_active_uid(cursor, game_clean) or uid or None


def get_selected_uid(game_id: str) -> Optional[str]:
    """UID que o usuário marcou como ativo, ou None se ele nunca escolheu uma conta válida."""
    game_clean = (game_id or "").lower().strip()
    with get_connection() as conn:
        cursor = conn.cursor()
        row = cursor.execute("SELECT active_uid FROM active_accounts WHERE game_id = ?", (game_clean,)).fetchone()
        uid = str(row["active_uid"]) if row and row["active_uid"] else None
        return uid if uid and _resolve_active_uid(cursor, game_clean, uid) == uid else None


def get_active_uid(game_id: str) -> Optional[str]:
    """Retorna o UID da conta ativa para um jogo ou o mais recente."""
    game_clean = (game_id or "").lower().strip()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT active_uid FROM active_accounts WHERE game_id = ?", (game_clean,))
        row = cursor.fetchone()
        return _resolve_active_uid(cursor, game_clean, row["active_uid"] if row else None)


def get_active_accounts_map() -> Dict[str, str]:
    """Retorna dicionário mapeando cada game_id para o seu active_uid."""
    res = {}
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT game_id, active_uid FROM active_accounts")
        marked = {row["game_id"]: row["active_uid"] for row in cursor.fetchall()}
        for g in [*marked, *(g for g in ("hsr", "genshin", "zzz") if g not in marked)]:
            uid = _resolve_active_uid(cursor, g, marked.get(g))
            if uid:
                res[g] = uid
    return res


_ACCOUNT_TABLES = (
    ("character_relics", "uid"),
    ("characters", "uid"),
    ("daily_notes_cache", "uid"),
    ("endgame_records", "uid"),
    ("endgame_cycle_history", "uid"),
    ("active_accounts", "active_uid"),
    ("gacha_pulls_history", "uid"),
    ("account_snapshots", "uid"),
    ("daily_checkin_logs", "uid"),
    ("promo_code_history", "uid"),
    ("game_accounts", "uid"),
)


def delete_account_profile(uid: str, game_id: Optional[str] = None) -> int:
    """Exclui um perfil e tudo que pertence a ele. Sem game_id, apaga o UID em todos os jogos."""
    params = [str(uid).strip()]
    game_filter = ""
    if game_id:
        params.append(game_id.lower().strip())
        game_filter = " AND game_id = ?"
    total_deleted = 0
    with get_connection() as conn:
        for table, uid_column in _ACCOUNT_TABLES:
            total_deleted += conn.execute(f"DELETE FROM {table} WHERE {uid_column} = ?{game_filter}", params).rowcount
    return total_deleted


def get_overview_data() -> Dict[str, Dict[str, Any]]:
    """Retorna estatísticas resumidas das contas ativas por jogo."""
    active_map = get_active_accounts_map()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT uid, game_id, nickname, level FROM game_accounts")
        accounts_rows = cursor.fetchall()

        # Pré-agrega contagens de personagens por conta em uma única query agrupada (elimina N+1)
        cursor.execute(
            """
            SELECT game_id, uid, COUNT(*) as count_all, SUM(CASE WHEN rarity = 5 THEN 1 ELSE 0 END) as count_five 
            FROM characters 
            GROUP BY game_id, uid
            """
        )
        stats_map = {
            (row["game_id"], str(row["uid"])): (row["count_all"], row["count_five"] or 0)
            for row in cursor.fetchall()
        }

        overview = {}
        for r in accounts_rows:
            game_id = r["game_id"]
            u_id = str(r["uid"])
            is_active_account = active_map.get(game_id) == u_id

            count_all, count_five = stats_map.get((game_id, u_id), (0, 0))

            current_lvl = int(r["level"]) if r["level"] is not None else 0
            if (
                game_id not in overview
                or is_active_account
                or (not overview[game_id].get("is_active") and current_lvl > int(overview[game_id]["level"]))
            ):
                overview[game_id] = {
                    "active": True,
                    "uid": r["uid"],
                    "nickname": r["nickname"] or "Jogador",
                    "level": str(r["level"]),
                    "char_count": count_all,
                    "five_stars": count_five or 0,
                    "is_active": is_active_account,
                }

        return overview


def get_game_account(game_id: str, uid: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Retorna a conta principal/ativa de um jogo específico com nickname, UID e nível."""
    game_clean = (game_id or "").lower().strip()
    target_uid = uid or get_active_uid(game_clean)
    with get_connection() as conn:
        cursor = conn.cursor()
        if target_uid:
            cursor.execute(
                """
                SELECT uid, game_id, nickname, level, active_days, updated_at 
                FROM game_accounts 
                WHERE game_id = ? AND uid = ?
            """,
                (game_clean, target_uid),
            )
            row = cursor.fetchone()
            if row:
                return dict(row)
        cursor.execute(
            """
            SELECT uid, game_id, nickname, level, active_days, updated_at 
            FROM game_accounts 
            WHERE game_id = ? 
            ORDER BY level DESC, updated_at DESC 
            LIMIT 1
        """,
            (game_clean,),
        )
        row = cursor.fetchone()
        return dict(row) if row else None


def get_all_saved_accounts() -> List[Dict[str, Any]]:
    """Retorna uma lista de todas as contas salvas no banco de dados com contagens e status ativo."""
    active_map = get_active_accounts_map()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT uid, game_id, nickname, level, active_days, updated_at FROM game_accounts ORDER BY updated_at DESC"
        )
        rows = cursor.fetchall()

        # Pré-agrega contagens de personagens por conta em uma única query agrupada (elimina N+1)
        cursor.execute(
            """
            SELECT game_id, uid, COUNT(*) as char_count, SUM(CASE WHEN rarity = 5 THEN 1 ELSE 0 END) as five_stars_count 
            FROM characters 
            GROUP BY game_id, uid
            """
        )
        stats_map = {
            (row["game_id"], str(row["uid"])): (row["char_count"], row["five_stars_count"] or 0)
            for row in cursor.fetchall()
        }

        accounts = []
        for r in rows:
            acc = dict(r)
            g_id = acc["game_id"]
            u_id = str(acc["uid"])
            acc["is_active"] = active_map.get(g_id) == u_id
            c_count, f_count = stats_map.get((g_id, u_id), (0, 0))
            acc["char_count"] = c_count
            acc["five_stars_count"] = f_count
            accounts.append(acc)
        return accounts


def reset_database() -> None:
    """Remove todas as tabelas e recria a estrutura limpa. Exige backup prévio: sem cópia, não há reset."""
    db_key = os.path.abspath(DATABASE_NAME)
    with _INIT_LOCK:
        db_backup.create_backup(DATABASE_NAME, db_backup.KIND_PRE_RESET)
        with get_connection(ensure_init=False) as conn:
            cursor = conn.cursor()
            for table_name in (
                "character_relics",
                "characters",
                "active_accounts",
                "game_accounts",
                "daily_notes_cache",
                "daily_checkin_logs",
                "account_snapshots",
                "endgame_records",
                "endgame_cycle_history",
                "security_settings",
                "promo_code_history",
                "static_data_manifests",
                "sync_runs",
                "daily_farm_tasks_completed",
                "gacha_forecast_goals",
                "chat_history",  # legado: bancos criados antes da remoção do Chat
                "gacha_pulls_history",
            ):
                cursor.execute(f"DROP TABLE IF EXISTS {table_name}")
            cursor.execute("PRAGMA user_version = 0")
        _DB_SCHEMA_READY_PATHS.discard(db_key)
        invalidate_security_settings_cache()
        init_db()


def _safe_opt_int(val: Any) -> Optional[int]:
    """Converte inteiros ou strings numéricas formatadas (ex.: '107.240') em int >= 0."""
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        iv = int(val)
        return iv if iv >= 0 else None
    raw = str(val).strip()
    if not raw or raw in ("?", "None", "-"):
        return None
    digits = re.sub(r"[^\d]", "", raw)
    if digits:
        return int(digits)
    return None


def _derive_endgame_schedule_id(mode: Dict[str, Any]) -> str:
    """Deriva chave determinística de temporada/ciclo para evitar sobrescrita de ciclos distintos."""
    explicit = str(mode.get("schedule_id") or "").strip()
    if explicit:
        return explicit
    stage = str(mode.get("stage") or "").strip()
    m_season = re.search(r"(?:Temporada|Season)\s*#?\s*(\d+)", stage, re.IGNORECASE)
    if m_season:
        return f"s{m_season.group(1)}"
    begin_at = str(mode.get("begin_at") or "").strip()
    reset_at = str(mode.get("reset_at") or "").strip()
    if begin_at or reset_at:
        b_part = begin_at[:10] if len(begin_at) >= 10 else begin_at
        r_part = reset_at[:10] if len(reset_at) >= 10 else reset_at
        return f"{b_part}_{r_part}".strip("_")
    mid = str(mode.get("id") or "mode").strip()
    digest = hashlib.sha1(f"{mid}|{stage}|{begin_at}|{reset_at}".encode("utf-8")).hexdigest()[:12]
    return f"h_{digest}"


def _extract_mode_numeric_score(mode: Dict[str, Any]) -> Optional[int]:
    """Extrai pontuação numérica do modo quando disponível."""
    if mode.get("score") is not None:
        sc = _safe_opt_int(mode.get("score"))
        if sc is not None:
            return sc
    ml = str(mode.get("metric_label") or "").lower()
    if "pontua" in ml or "score" in ml:
        sc = _safe_opt_int(mode.get("metric_value"))
        if sc is not None:
            return sc
    team_scores = [_safe_opt_int(t.get("score")) for t in (mode.get("teams") or []) if isinstance(t, dict)]
    valid_scores = [s for s in team_scores if s is not None]
    return sum(valid_scores) if valid_scores else None


def _extract_mode_numeric_cycles(mode: Dict[str, Any]) -> Optional[int]:
    if mode.get("cycles_used") is not None:
        cy = _safe_opt_int(mode.get("cycles_used"))
        if cy is not None:
            return cy
    ml = str(mode.get("metric_label") or "").lower()
    if any(k in ml for k in ("ciclo", "cycle", "rodada", "round")):
        cy = _safe_opt_int(mode.get("metric_value"))
        if cy is not None:
            return cy
    return None


def _reconcile_schedule_id(
    cursor: sqlite3.Cursor,
    game_id: str,
    uid: str,
    mode_id: str,
    schedule_id: str,
    start_time: Optional[str],
    end_time: Optional[str],
) -> str:
    """Mantém uma linha por ciclo quando o ID oficial só aparece depois (ou some) entre dois syncs."""
    if not start_time or not end_time:
        return schedule_id
    key = (game_id, uid, mode_id)
    others = cursor.execute(
        """
        SELECT id, schedule_id FROM endgame_cycle_history
        WHERE game_id = ? AND uid = ? AND mode_id = ? AND schedule_id != ?
          AND substr(start_time, 1, 10) = ? AND substr(end_time, 1, 10) = ?
        """,
        (*key, schedule_id, start_time[:10], end_time[:10]),
    ).fetchall()
    for row in others:
        if not _RE_FALLBACK_SCHEDULE_ID.match(row["schedule_id"]):
            if _RE_FALLBACK_SCHEDULE_ID.match(schedule_id):
                return row["schedule_id"]
            continue
        cursor.execute(
            "UPDATE OR IGNORE endgame_cycle_history SET schedule_id = ? WHERE id = ?", (schedule_id, row["id"])
        )
        cursor.execute(
            "DELETE FROM endgame_cycle_history WHERE id = ? AND schedule_id != ?", (row["id"], schedule_id)
        )
    return schedule_id


def upsert_endgame_cycle_history(
    uid: str,
    game_id: str,
    modes_data: List[Dict[str, Any]],
    synced_at: Optional[str] = None,
) -> int:
    """Persiste cada modo no histórico permanente usando chave única (game_id, uid, mode_id, schedule_id)."""
    if not modes_data:
        return 0
    uid_clean = str(uid or "000000000").strip() or "000000000"
    game_id_clean = (game_id or "hsr").lower().strip()
    ts = synced_at or datetime.now().isoformat()
    written = 0
    with get_connection() as conn:
        cursor = conn.cursor()
        for mode in modes_data:
            if not isinstance(mode, dict):
                continue
            mode_id = str(mode.get("id") or "").strip()
            if not mode_id:
                continue
            teams = mode.get("teams") or []
            stars = _safe_opt_int(mode.get("stars"))
            max_stars = _safe_opt_int(mode.get("max_stars"))
            if not teams and stars is None and not mode.get("metric_value"):
                continue
            sched_id = _derive_endgame_schedule_id(mode)
            season_name = str(mode.get("stage") or mode.get("name") or mode_id).strip()
            start_time = mode.get("begin_at") or None
            end_time = mode.get("reset_at") or None
            sched_id = _reconcile_schedule_id(
                cursor, game_id_clean, uid_clean, mode_id, sched_id, start_time, end_time
            )
            total_cycles = _extract_mode_numeric_cycles(mode)
            total_score = _extract_mode_numeric_score(mode)
            total_av = _safe_opt_int(mode.get("action_value_used"))
            clear_time_sec = _safe_opt_int(mode.get("clear_time_seconds"))
            battles = _safe_opt_int(mode.get("total_battles"))
            wins = _safe_opt_int(mode.get("total_wins"))
            sides_json = json.dumps(teams, ensure_ascii=False)

            cursor.execute(
                """
                INSERT INTO endgame_cycle_history (
                    game_id, uid, mode_id, schedule_id, season_name,
                    start_time, end_time, stars, max_stars,
                    total_cycles, total_score, total_av, clear_time_sec,
                    battles, wins, sides_json, synced_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(game_id, uid, mode_id, schedule_id) DO UPDATE SET
                    season_name = excluded.season_name,
                    start_time = COALESCE(excluded.start_time, endgame_cycle_history.start_time),
                    end_time = COALESCE(excluded.end_time, endgame_cycle_history.end_time),
                    stars = COALESCE(excluded.stars, endgame_cycle_history.stars),
                    max_stars = COALESCE(excluded.max_stars, endgame_cycle_history.max_stars),
                    total_cycles = COALESCE(excluded.total_cycles, endgame_cycle_history.total_cycles),
                    total_score = COALESCE(excluded.total_score, endgame_cycle_history.total_score),
                    total_av = COALESCE(excluded.total_av, endgame_cycle_history.total_av),
                    clear_time_sec = COALESCE(excluded.clear_time_sec, endgame_cycle_history.clear_time_sec),
                    battles = COALESCE(excluded.battles, endgame_cycle_history.battles),
                    wins = COALESCE(excluded.wins, endgame_cycle_history.wins),
                    sides_json = CASE
                        WHEN length(excluded.sides_json) >= 4 THEN excluded.sides_json
                        ELSE endgame_cycle_history.sides_json
                    END,
                    synced_at = excluded.synced_at
                """,
                (
                    game_id_clean,
                    uid_clean,
                    mode_id,
                    sched_id,
                    season_name,
                    start_time,
                    end_time,
                    stars,
                    max_stars,
                    total_cycles,
                    total_score,
                    total_av,
                    clear_time_sec,
                    battles,
                    wins,
                    sides_json,
                    ts,
                ),
            )
            written += 1
    return written


def backfill_endgame_cycle_history() -> int:
    """Backfill idempotente de endgame_cycle_history a partir de endgame_records."""
    total_written = 0
    try:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT uid, game_id, modes_json, updated_at FROM endgame_records"
            ).fetchall()
        for row in rows:
            modes = _safe_json_loads(row["modes_json"], list, "endgame_records.modes_json")
            if isinstance(modes, list) and modes:
                total_written += upsert_endgame_cycle_history(
                    uid=row["uid"],
                    game_id=row["game_id"],
                    modes_data=modes,
                    synced_at=row["updated_at"],
                )
    except Exception as exc:
        logger.warning("[DB] Falha no backfill de endgame_cycle_history: %s", exc)
    return total_written


def get_endgame_cycle_history(
    game_id: str,
    uid: Optional[str] = None,
    mode_id: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[Dict[str, Any]], int]:
    """Consulta paginada do histórico permanente de ciclos de endgame."""
    game_id_clean = (game_id or "hsr").lower().strip()
    clauses = ["game_id = ?"]
    params: List[Any] = [game_id_clean]
    if uid:
        clauses.append("uid = ?")
        params.append(str(uid).strip())
    if mode_id and mode_id.lower().strip() not in ("", "all"):
        clauses.append("mode_id = ?")
        params.append(mode_id.lower().strip())
    where_sql = " AND ".join(clauses)
    eff_limit = max(1, min(200, int(limit or 50)))
    eff_offset = max(0, int(offset or 0))

    with get_connection() as conn:
        total_row = conn.execute(
            f"SELECT COUNT(*) AS cnt FROM endgame_cycle_history WHERE {where_sql}",
            params,
        ).fetchone()
        total_cnt = int(total_row["cnt"]) if total_row else 0
        rows = conn.execute(
            f"""
            SELECT game_id, uid, mode_id, schedule_id, season_name,
                   start_time, end_time, stars, max_stars,
                   total_cycles, total_score, total_av, clear_time_sec,
                   battles, wins, sides_json, synced_at
            FROM endgame_cycle_history
            WHERE {where_sql}
            ORDER BY COALESCE(start_time, synced_at) DESC, id DESC
            LIMIT ? OFFSET ?
            """,
            params + [eff_limit, eff_offset],
        ).fetchall()

    out: List[Dict[str, Any]] = []
    for r in rows:
        sides = _safe_json_loads(r["sides_json"], list, "endgame_cycle_history.sides_json")
        if not isinstance(sides, list):
            sides = []
        out.append(
            {
                "game_id": r["game_id"],
                "uid": r["uid"],
                "mode_id": r["mode_id"],
                "schedule_id": r["schedule_id"],
                "season_name": r["season_name"] or "",
                "start_time": r["start_time"],
                "end_time": r["end_time"],
                "stars": r["stars"],
                "max_stars": r["max_stars"],
                "total_cycles": r["total_cycles"],
                "total_score": r["total_score"],
                "total_av": r["total_av"],
                "clear_time_sec": r["clear_time_sec"],
                "battles": r["battles"],
                "wins": r["wins"],
                "sides": sides,
                "synced_at": r["synced_at"] or "",
            }
        )
    return out, total_cnt


def save_endgame_data(uid: str, game_id: str, modes_data: List[Dict[str, Any]], raw_md: str = "") -> None:
    """Salva ou atualiza os registros de endgame para uma conta no banco de dados SQLite e arquiva o ciclo."""
    if not uid:
        uid = "000000000"
    game_id_clean = (game_id or "hsr").lower().strip()
    updated_at = datetime.now().isoformat()
    modes_json_str = json.dumps(modes_data, ensure_ascii=False)

    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
        INSERT INTO endgame_records (uid, game_id, modes_json, raw_md, updated_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(uid, game_id) DO UPDATE SET
            modes_json = excluded.modes_json,
            raw_md = excluded.raw_md,
            updated_at = excluded.updated_at
        """,
            (str(uid), game_id_clean, modes_json_str, raw_md, updated_at),
        )
    if modes_data:
        try:
            upsert_endgame_cycle_history(str(uid), game_id_clean, modes_data, synced_at=updated_at)
        except Exception as exc:
            logger.warning("[DB] Falha ao arquivar histórico de ciclo de endgame (%s): %s", game_id_clean, exc)


def get_endgame_data(game_id: str, uid: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Recupera os registros de endgame mais recentes salvos para o jogo especificado."""
    game_id_clean = (game_id or "hsr").lower().strip()
    with get_connection() as conn:
        cursor = conn.cursor()
        if uid:
            cursor.execute(
                "SELECT uid, game_id, modes_json, updated_at FROM endgame_records WHERE game_id = ? AND uid = ?",
                (game_id_clean, str(uid)),
            )
        else:
            cursor.execute(
                "SELECT uid, game_id, modes_json, updated_at FROM endgame_records WHERE game_id = ? ORDER BY updated_at DESC LIMIT 1",
                (game_id_clean,),
            )
        row = cursor.fetchone()
        if row:
            modes = _safe_json_loads(row["modes_json"], list, "endgame_progress.modes_json")
            if not isinstance(modes, list):
                modes = []
            return {
                "uid": row["uid"],
                "game_id": row["game_id"],
                "modes": modes,
                "raw_md": None,
                "updated_at": row["updated_at"],
            }
    return None


# ==========================================
# GESTÃO DE SEGURANÇA, PIN E ACESSO LAN
# ==========================================


def get_security_settings() -> Dict[str, Any]:
    """Retorna as configurações atuais de segurança e autenticação (com cache em memória invalidado em escrita)."""
    global _SECURITY_SETTINGS_CACHE
    db_key = os.path.abspath(DATABASE_NAME)
    with _SECURITY_CACHE_LOCK:
        if _SECURITY_SETTINGS_CACHE is not None and _SECURITY_SETTINGS_CACHE[0] == db_key:
            return dict(_SECURITY_SETTINGS_CACHE[1])

    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT pin_enabled, pin_hash, pin_salt, allow_lan_access, updated_at FROM security_settings WHERE id = 1"
        )
        row = cursor.fetchone()
        if row:
            result = {
                "pin_enabled": bool(row["pin_enabled"]),
                "has_pin": bool(row["pin_hash"]),
                "allow_lan_access": bool(row["allow_lan_access"]),
                "updated_at": row["updated_at"],
            }
        else:
            result = {"pin_enabled": False, "has_pin": False, "allow_lan_access": False, "updated_at": ""}

    with _SECURITY_CACHE_LOCK:
        _SECURITY_SETTINGS_CACHE = (db_key, dict(result))
    return result


def set_security_pin(pin: str) -> bool:
    """Configura ou atualiza o PIN local de proteção."""
    from security_vault import hash_security_pin

    if not pin or len(str(pin).strip()) < 4:
        return False

    pin_clean = str(pin).strip()
    pin_hash, pin_salt = hash_security_pin(pin_clean)
    now = datetime.now().isoformat()

    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
        UPDATE security_settings
        SET pin_enabled = 1, pin_hash = ?, pin_salt = ?, updated_at = ?
        WHERE id = 1
        """,
            (pin_hash, pin_salt, now),
        )
    invalidate_security_settings_cache()
    return True


def verify_security_pin_attempt(pin: str) -> bool:
    """Valida uma tentativa de PIN contra o hash armazenado. Sem PIN configurado, nenhuma tentativa é válida."""
    from security_vault import verify_security_pin

    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT pin_enabled, pin_hash, pin_salt FROM security_settings WHERE id = 1")
        row = cursor.fetchone()
        if not row or not row["pin_enabled"] or not row["pin_hash"]:
            return False

        return verify_security_pin(str(pin).strip(), row["pin_salt"], row["pin_hash"])


def disable_security_pin(current_pin: Optional[str] = None) -> bool:
    """Desativa o PIN. Com PIN ativo, exige o atual."""
    if get_security_settings().get("pin_enabled") and not verify_security_pin_attempt(current_pin or ""):
        return False

    now = datetime.now().isoformat()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
        UPDATE security_settings
        SET pin_enabled = 0, pin_hash = NULL, pin_salt = NULL, updated_at = ?
        WHERE id = 1
        """,
            (now,),
        )
    invalidate_security_settings_cache()
    return True


def set_lan_access(enabled: bool) -> None:
    """Ativa ou desativa a permissão para acesso de outros dispositivos na rede local."""
    now = datetime.now().isoformat()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
        UPDATE security_settings
        SET allow_lan_access = ?, updated_at = ?
        WHERE id = 1
        """,
            (1 if enabled else 0, now),
        )
    invalidate_security_settings_cache()


def is_lan_access_allowed() -> bool:
    """Informa se conexões originadas de IPs externos na LAN, Tailscale ou VPN são permitidas."""
    if (
        os.environ.get("ALLOW_LAN", "").lower() in ("1", "true", "yes", "on")
        or os.environ.get("ALLOW_TAILSCALE", "").lower() in ("1", "true", "yes", "on")
        or os.environ.get("HOST", "") in ("0.0.0.0", "::")
    ):
        return True
    try:
        return bool(get_security_settings().get("allow_lan_access", False))
    except sqlite3.Error as exc:
        logger.debug("[DB] Falha ao consultar allow_lan_access: %s", exc)
        return False


# ==========================================
# 9. GESTÃO DE CÓDIGOS PROMOCIONAIS & AUTO-REDEEM
# ==========================================
def save_code_redemption(game_id: str, uid: str, code: str, status: str, message: str) -> None:
    """Registra uma tentativa ou sucesso de resgate de código promocional no SQLite."""
    with get_connection() as conn:
        cursor = conn.cursor()
        now = datetime.now().isoformat()
        cursor.execute(
            """
        INSERT INTO promo_code_history (game_id, uid, code, status, message, redeemed_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(game_id, uid, code) DO UPDATE SET
            status = excluded.status,
            message = excluded.message,
            redeemed_at = excluded.redeemed_at
        """,
            (
                game_id.lower().strip(),
                str(uid).strip(),
                str(code).upper().strip(),
                status.lower().strip(),
                message,
                now,
            ),
        )


def get_redeemed_codes(game_id: str, uid: str) -> set:
    """Retorna o conjunto de códigos que já foram processados (sucesso, já resgatado ou inválido) para a conta."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
        SELECT code FROM promo_code_history 
        WHERE game_id = ? AND uid = ? AND status IN ('success', 'claimed', 'invalid')
        """,
            (game_id.lower().strip(), str(uid).strip()),
        )
        rows = cursor.fetchall()
        return {r["code"].upper() for r in rows}


def get_code_redemption_history(
    game_id: Optional[str] = None, limit: int = 50, offset: int = 0
) -> List[Dict[str, Any]]:
    """Retorna o histórico cronológico de resgates de códigos."""
    with get_connection() as conn:
        cursor = conn.cursor()
        if game_id:
            cursor.execute(
                """
            SELECT code, status, message, redeemed_at, game_id FROM promo_code_history WHERE game_id = ? ORDER BY redeemed_at DESC LIMIT ? OFFSET ?
            """,
                (game_id.lower().strip(), limit, offset),
            )
        else:
            cursor.execute(
                """
            SELECT code, status, message, redeemed_at, game_id FROM promo_code_history ORDER BY redeemed_at DESC LIMIT ? OFFSET ?
            """,
                (limit, offset),
            )
        rows = cursor.fetchall()
        return [dict(r) for r in rows]


# ==========================================
# 10. GESTÃO DE MANIFESTOS DE DADOS ESTÁTICOS
# ==========================================
def record_sync_run(game_id: str, result: str, message: str = "", now: Optional[datetime] = None) -> None:
    """Guarda o resultado do último sync. Falha nova, ou diferente da anterior, deixa um alerta pendente."""
    finished_at = (now or datetime.now()).isoformat(timespec="seconds")
    ok = result == "SUCCESS"
    with get_connection() as conn:
        prev = conn.execute("SELECT * FROM sync_runs WHERE game_id = ?", (game_id,)).fetchone()
        if ok:
            pending = 0
        elif prev and (prev["result"], prev["message"]) == (result, message):
            pending = prev["alert_pending"]
        else:
            pending = 1
        last_success = finished_at if ok else (prev["last_success_at"] if prev else None)
        conn.execute(
            """
            INSERT OR REPLACE INTO sync_runs (game_id, result, message, finished_at, last_success_at, alert_pending)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (game_id, result, message, finished_at, last_success, pending),
        )


def get_sync_runs() -> Dict[str, Dict[str, Any]]:
    """Último sync de cada jogo."""
    with get_connection() as conn:
        return {r["game_id"]: dict(r) for r in conn.execute("SELECT * FROM sync_runs")}


def clear_sync_alert(game_id: str) -> None:
    with get_connection() as conn:
        conn.execute("UPDATE sync_runs SET alert_pending = 0 WHERE game_id = ?", (game_id,))


def save_static_data_manifest(game_id: str, version: str, item_count: int, status: str, source: str) -> None:
    """Registra ou atualiza o status de sincronização de um manifesto de jogo no SQLite."""
    with get_connection() as conn:
        cursor = conn.cursor()
        now = datetime.now().isoformat()
        cursor.execute(
            """
        INSERT INTO static_data_manifests (game_id, version, item_count, last_synced, status, source)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(game_id) DO UPDATE SET
            version = excluded.version,
            item_count = excluded.item_count,
            last_synced = excluded.last_synced,
            status = excluded.status,
            source = excluded.source
        """,
            (game_id.lower().strip(), version, item_count, now, status, source),
        )


def save_static_data_manifests(results: Dict[str, Dict[str, Any]], version: str = "1.0") -> None:
    """Persiste em lote o resultado de sincronização de manifestos para múltiplos jogos."""
    # O sync também devolve contagens e catálogos auxiliares, que não são manifestos de jogo
    games = {g: info for g, info in (results or {}).items() if isinstance(info, dict) and "character_count" in info}
    if not games:
        return
    now = datetime.now().isoformat()
    rows = [
        (
            gid.lower().strip(),
            version,
            info.get("character_count", 0),
            now,
            info.get("status", "success"),
            info.get("source", "seed"),
        )
        for gid, info in games.items()
    ]
    with get_connection() as conn:
        conn.cursor().executemany(
            """
            INSERT INTO static_data_manifests (game_id, version, item_count, last_synced, status, source)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(game_id) DO UPDATE SET
                version = excluded.version,
                item_count = excluded.item_count,
                last_synced = excluded.last_synced,
                status = excluded.status,
                source = excluded.source
            """,
            rows,
        )


def get_static_data_manifests() -> List[Dict[str, Any]]:
    """Retorna o status de sincronização de todos os manifestos de dados estáticos."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT game_id, version, item_count, last_synced, status FROM static_data_manifests ORDER BY game_id ASC")
        rows = cursor.fetchall()
        return [dict(r) for r in rows]


def get_static_data_manifest(game_id: str) -> Optional[Dict[str, Any]]:
    """Retorna o manifesto de um jogo específico."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT game_id, version, item_count, last_synced, status FROM static_data_manifests WHERE game_id = ?", (game_id.lower().strip(),))
        row = cursor.fetchone()
        return dict(row) if row else None


# ==========================================
# 11. TAREFAS DE FARM DIÁRIO (ORDEM DE SERVIÇO)
# ==========================================
def get_completed_farm_tasks(date_str: str, game_id: str) -> List[str]:
    """Retorna a lista de IDs de tarefas de farm marcadas como concluídas para a data e jogo."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
        SELECT task_id FROM daily_farm_tasks_completed
        WHERE date = ? AND game_id = ?
        """,
            (date_str, game_id.lower().strip()),
        )
        return [r["task_id"] for r in cursor.fetchall()]


def set_farm_task_completed(date_str: str, game_id: str, task_id: str, completed: bool = True) -> bool:
    """Marca ou desmarca uma tarefa de farm como concluída no banco de dados SQLite."""
    with get_connection() as conn:
        cursor = conn.cursor()
        if completed:
            now_iso = datetime.now().isoformat()
            cursor.execute(
                """
            INSERT OR REPLACE INTO daily_farm_tasks_completed (date, game_id, task_id, completed_at)
            VALUES (?, ?, ?, ?)
            """,
                (date_str, game_id.lower().strip(), task_id, now_iso),
            )
        else:
            cursor.execute(
                """
            DELETE FROM daily_farm_tasks_completed
            WHERE date = ? AND game_id = ? AND task_id = ?
            """,
                (date_str, game_id.lower().strip(), task_id),
            )
        return completed


def clear_completed_farm_tasks(date_str: str, game_id: str) -> None:
    """Limpa todas as tarefas de farm concluídas para uma data e jogo."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
        DELETE FROM daily_farm_tasks_completed
        WHERE date = ? AND game_id = ?
        """,
            (date_str, game_id.lower().strip()),
        )


# ==========================================
# 12. GESTÃO DE METAS DE GACHA FORECAST
# ==========================================
def get_banner_schedule_time(game_id: str, phase: int = 1) -> tuple[int, int]:
    """
    Retorna (hora, minuto) do horário oficial de início do banner:
    - 1ª Fase (todos os 3 jogos): 23:30
    - 2ª Fase:
      - Genshin: 20:00 (20h)
      - Honkai (HSR): 14:00 (14h)
      - ZZZ: 14:00 (14h)
    """
    g = (game_id or "genshin").lower().strip()
    p = int(phase or 1)
    if p == 2:
        if g == "genshin":
            return (20, 0)
        return (14, 0)
    return (23, 30)


def _parse_iso_datetime(dt_str: Optional[str], fallback: datetime) -> datetime:
    """Converte string ISO 8601 para datetime local (naive) com segurança."""
    if not dt_str:
        return fallback
    try:
        clean_str = str(dt_str).strip().replace("Z", "+00:00")
        parsed = datetime.fromisoformat(clean_str)
        if parsed.tzinfo is not None:
            parsed = parsed.astimezone().replace(tzinfo=None)
        return parsed
    except (ValueError, TypeError):
        return fallback


def compute_goal_time_metrics(g_dict: Dict[str, Any], now_dt: Optional[datetime] = None) -> Dict[str, Any]:
    """
    Calcula o progresso temporal em tempo real de uma meta de banner salva:
    - Data de criação (created_at) e Data da atualização/chegada do banner (target_date)
    - Horário oficial ajustado por fase e jogo (1ª Fase: 23:30 para os 3 jogos; 2ª Fase: 20h Genshin, 14h HSR/ZZZ)
    - Segundos e dias decorridos vs restantes
    - Percentual de progresso do tempo e estimativa de tiros acumulados até o momento atual
    """
    ref_now = now_dt or datetime.now()
    target_days = max(1, int(g_dict.get("target_days") or 21))
    game_id = (g_dict.get("game_id") or "genshin").lower().strip()
    phase = int(g_dict.get("banner_phase") or 1)
    sched_hour, sched_min = get_banner_schedule_time(game_id, phase)
    banner_time_str = f"{sched_hour:02d}:{sched_min:02d}"

    created_dt = _parse_iso_datetime(g_dict.get("created_at"), ref_now)
    raw_target_date = g_dict.get("target_date")
    if raw_target_date:
        target_dt = _parse_iso_datetime(raw_target_date, created_dt + timedelta(days=target_days))
    else:
        target_dt = (created_dt + timedelta(days=target_days)).replace(
            hour=sched_hour, minute=sched_min, second=0, microsecond=0
        )

    total_seconds = max(1.0, (target_dt - created_dt).total_seconds())
    elapsed_seconds = max(0.0, (ref_now - created_dt).total_seconds())
    remaining_seconds = max(0.0, (target_dt - ref_now).total_seconds())

    progress_ratio = min(1.0, max(0.0, elapsed_seconds / total_seconds))
    time_progress_pct = round(progress_ratio * 100.0, 1)

    days_elapsed = min(target_days, int(elapsed_seconds // 86400))
    days_remaining = max(0, int(math.ceil(remaining_seconds / 86400.0))) if remaining_seconds > 0 else 0
    is_arrived = remaining_seconds <= 0

    cur_pulls = int(g_dict.get("current_pulls") or 0)
    proj_pulls = int(g_dict.get("projected_pulls") or cur_pulls)
    extra_pulls_planned = max(0, proj_pulls - cur_pulls)
    accumulated_pulls_now = cur_pulls + int(round(extra_pulls_planned * progress_ratio))

    g_dict["banner_phase"] = phase
    g_dict["banner_time"] = banner_time_str
    g_dict["created_at"] = created_dt.isoformat()
    g_dict["target_date"] = target_dt.isoformat()
    g_dict["days_elapsed"] = days_elapsed
    g_dict["days_remaining"] = days_remaining
    g_dict["seconds_elapsed"] = int(elapsed_seconds)
    g_dict["seconds_remaining"] = int(remaining_seconds)
    g_dict["time_progress_pct"] = time_progress_pct
    g_dict["is_arrived"] = is_arrived
    g_dict["accumulated_pulls_now"] = accumulated_pulls_now
    return g_dict


def save_gacha_goal(
    game_id: str,
    character_name: str,
    target_rank_str: str,
    current_pulls: int,
    current_pity: int,
    is_guaranteed: bool,
    target_days: int,
    has_daily_pass: bool,
    success_rate: float,
    projected_pulls: int,
    notes: str = "",
    target_date: Optional[str] = None,
    created_at: Optional[str] = None,
    banner_phase: int = 1,
) -> int:
    """Salva uma meta de planejamento de gacha/banner futuro no SQLite com data de criação, data alvo e fase do banner."""
    with get_connection() as conn:
        cursor = conn.cursor()
        now_dt = datetime.now()
        clean_game = game_id.lower().strip()
        clean_phase = 2 if int(banner_phase or 1) == 2 else 1
        sched_hour, sched_min = get_banner_schedule_time(clean_game, clean_phase)

        created_dt = _parse_iso_datetime(created_at, now_dt) if created_at else now_dt
        created_iso = created_dt.isoformat()

        clean_days = max(1, int(target_days or 21))
        if target_date:
            target_dt = _parse_iso_datetime(target_date, created_dt + timedelta(days=clean_days))
            # Garante que o horário do banner seja precisamente o da fase e jogo se a string alvo for apenas data
            if "T" not in str(target_date):
                target_dt = target_dt.replace(hour=sched_hour, minute=sched_min, second=0, microsecond=0)
        else:
            target_dt = (created_dt + timedelta(days=clean_days)).replace(
                hour=sched_hour, minute=sched_min, second=0, microsecond=0
            )
        target_iso = target_dt.isoformat()

        cursor.execute(
            """
        INSERT INTO gacha_forecast_goals (
            game_id, character_name, target_rank_str, current_pulls,
            current_pity, is_guaranteed, target_days, has_daily_pass,
            success_rate, projected_pulls, notes, created_at, target_date, banner_phase
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                clean_game,
                character_name.strip(),
                target_rank_str.strip(),
                current_pulls,
                current_pity,
                1 if is_guaranteed else 0,
                clean_days,
                1 if has_daily_pass else 0,
                round(success_rate, 1),
                projected_pulls,
                notes.strip(),
                created_iso,
                target_iso,
                clean_phase,
            ),
        )
        return cursor.lastrowid


def get_gacha_goals(game_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """Retorna as metas de gacha salvas enriquecidas com progresso temporal em tempo real."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cols = """
            id, game_id, character_name, target_rank_str, current_pulls, current_pity,
            is_guaranteed, target_days, has_daily_pass, success_rate, projected_pulls,
            target_date, banner_phase, created_at
        """
        if game_id and game_id.lower().strip() not in ["", "all", "todos"]:
            cursor.execute(
                f"""
            SELECT {cols} FROM gacha_forecast_goals WHERE game_id = ? ORDER BY id DESC
            """,
                (game_id.lower().strip(),),
            )
        else:
            cursor.execute(f"SELECT {cols} FROM gacha_forecast_goals ORDER BY id DESC")
        rows = cursor.fetchall()
        goals = []
        now_dt = datetime.now()
        for r in rows:
            g_dict = dict(r)
            g_dict["is_guaranteed"] = bool(g_dict.get("is_guaranteed"))
            g_dict["has_daily_pass"] = bool(g_dict.get("has_daily_pass"))
            compute_goal_time_metrics(g_dict, now_dt=now_dt)
            goals.append(g_dict)
        return goals


def update_all_saved_goals_schedule() -> int:
    """
    Atualiza os horários e datas de chegada de todas as metas já salvas no SQLite:
    - 1ª Fase (os 3 jogos): 23:30
    - 2ª Fase:
      - Genshin: 20:00 (20h)
      - Honkai (HSR): 14:00 (14h)
      - ZZZ: 14:00 (14h)
    Persiste a data/hora exata em 'target_date' e a fase em 'banner_phase'.
    Retorna a quantidade de metas atualizadas.
    """
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, game_id, target_days, created_at, target_date, banner_phase, notes FROM gacha_forecast_goals"
        )
        rows = cursor.fetchall()
        updates = []
        now_dt = datetime.now()

        for r in rows:
            g_id = r["id"]
            game_id = (r["game_id"] or "genshin").lower().strip()
            target_days = max(1, int(r["target_days"] or 21))
            created_dt = _parse_iso_datetime(r["created_at"], now_dt)
            notes_str = (r["notes"] or "").lower()

            raw_phase = r["banner_phase"]
            if raw_phase in [1, 2]:
                phase = raw_phase
            elif "fase 2" in notes_str or "phase 2" in notes_str:
                phase = 2
            else:
                phase = 1

            sched_hour, sched_min = get_banner_schedule_time(game_id, phase)

            raw_target = r["target_date"]
            if raw_target:
                tgt_dt = _parse_iso_datetime(raw_target, created_dt + timedelta(days=target_days))
            else:
                tgt_dt = created_dt + timedelta(days=target_days)

            tgt_dt = tgt_dt.replace(hour=sched_hour, minute=sched_min, second=0, microsecond=0)
            target_iso = tgt_dt.isoformat()
            updates.append((target_iso, phase, g_id))

        if updates:
            cursor.executemany(
                "UPDATE gacha_forecast_goals SET target_date = ?, banner_phase = ? WHERE id = ?",
                updates,
            )

        return len(updates)


def delete_gacha_goal(goal_id: int) -> bool:
    """Remove uma meta de gacha salva pelo ID."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM gacha_forecast_goals WHERE id = ?", (goal_id,))
        return cursor.rowcount > 0


# ==========================================================================
# RASTREADOR REAL DE TIROS / GACHA TRACKER (ETAPA 8)
# ==========================================================================


def _normalize_gacha_name(name: str) -> str:
    """Normaliza nome de item para busca textual sem acentos e em minúsculas."""
    from calculators.gacha_rules import normalize_item_key

    return normalize_item_key(name)


# Ordem cronológica real: o jogo grava os 10 tiros de um multi no mesmo segundo
_GACHA_ORDER_ASC = "time ASC, COALESCE(seq, 0) ASC, id ASC"
_GACHA_ORDER_DESC = "time DESC, COALESCE(seq, 0) DESC, id DESC"


def _gacha_category_clause(game_id: str, category: str) -> Tuple[str, List[Any]]:
    """Filtro SQL por categoria; a collab do HSR usa o código do banner, que separa personagem e cone."""
    from calculators.gacha_rules import COLLAB_GACHA_TYPES, expand_category_filter

    categories = expand_category_filter(category)
    codes = [code for code, cat in COLLAB_GACHA_TYPES.items() if cat in categories]
    if game_id == "hsr" and codes:
        return f"gacha_type IN ({','.join('?' for _ in codes)})", list(codes)
    return f"banner_category IN ({','.join('?' for _ in categories)})", list(categories)


_gacha_history_version = 0


def _touch_gacha_history() -> None:
    global _gacha_history_version
    _gacha_history_version += 1


def gacha_history_signature(game_id: str, uid: str) -> Tuple[str, int, int]:
    """Muda sempre que o histórico de tiros é gravado, recalculado ou apagado. Serve de chave de cache."""
    with get_connection() as conn:
        total = conn.execute(
            "SELECT COUNT(*) FROM gacha_pulls_history WHERE game_id = ? AND uid = ?", (game_id, uid)
        ).fetchone()[0]
    return os.path.abspath(DATABASE_NAME), _gacha_history_version, int(total)


def save_gacha_pulls(game_id: str, uid: str, pulls: List[Dict[str, Any]]) -> Tuple[int, int]:
    """
    Salva uma lista de puxadas no banco de dados SQLite ignorando duplicatas existentes.
    Retorna (quantidade_inserida, quantidade_duplicada_ignorada).
    """
    clean_game = (game_id or "").lower().strip()
    clean_uid = str(uid).strip()
    if not clean_game or not clean_uid or not pulls:
        return 0, 0

    inserted_count = 0
    ignored_count = 0
    now_str = datetime.now().isoformat()
    from calculators.gacha_rules import assign_sequences

    sequences = assign_sequences(pulls)

    with get_connection() as conn:
        cursor = conn.cursor()
        occ_counts: Dict[Tuple[str, str, str], int] = {}
        for p, seq in zip(pulls, sequences):
            item_name = str(p.get("name") or p.get("item_name") or "Item Desconhecido").strip()
            time_val = str(p.get("time") or p.get("datetime") or now_str).strip()
            gacha_type = str(p.get("gacha_type") or p.get("gacha_id") or "default").strip()
            banner_category = str(p.get("banner_category") or "character").strip()

            rarity_raw = p.get("rarity") or p.get("rank_type") or 3
            try:
                rarity = int(rarity_raw)
            except (ValueError, TypeError):
                rarity = 3

            item_type = str(p.get("item_type") or "character").lower().strip()
            item_id = str(p.get("item_id") or "")
            pity_count = p.get("pity") or p.get("pity_count")
            name_norm = _normalize_gacha_name(item_name)

            pull_id = str(p.get("id") or "").strip()
            if not pull_id:
                occ_key = (gacha_type, time_val, item_name)
                occ_idx = occ_counts.get(occ_key, 0)
                occ_counts[occ_key] = occ_idx + 1
                raw_hash = f"{clean_uid}_{clean_game}_{gacha_type}_{time_val}_{item_name}_{occ_idx}"
                pull_id = hashlib.sha1(raw_hash.encode("utf-8")).hexdigest()

            try:
                cursor.execute(
                    """
                INSERT OR IGNORE INTO gacha_pulls_history (
                    id, uid, game_id, gacha_type, banner_category, item_id, item_name,
                    item_type, rarity, time, pity_count, name_norm, seq, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                    (
                        pull_id,
                        clean_uid,
                        clean_game,
                        gacha_type,
                        banner_category,
                        item_id,
                        item_name,
                        item_type,
                        rarity,
                        time_val,
                        pity_count,
                        name_norm,
                        seq,
                        now_str,
                    ),
                )
                if cursor.rowcount > 0:
                    inserted_count += 1
                else:
                    ignored_count += 1
            except sqlite3.Error as exc:
                logger.warning("[DB] Falha ao inserir pull %s (%s): %s", pull_id, clean_game, exc)
                ignored_count += 1

    _touch_gacha_history()
    return inserted_count, ignored_count


def recompute_gacha_pull_metrics(
    game_id: str,
    uid: str,
    loss_pool: Any = None,
) -> int:
    """
    Recalcula cronologicamente categoria do banner, pity 5★/4★, pull_index, outcome, is_up, contador de
    Capturing Radiance (Genshin) e name_norm para paginação direta no SQLite.

    `loss_pool` é um `LossPool` (catálogo completo) ou um conjunto de nomes do pool padrão.
    """
    from calculators.gacha_rules import track_pulls

    clean_game = (game_id or "").lower().strip()
    clean_uid = str(uid or "").strip()
    if not clean_game or not clean_uid:
        return 0

    with get_connection() as conn:
        rows = conn.execute(
            f"""
            SELECT id, gacha_type, banner_category, item_id, item_name, rarity, time
            FROM gacha_pulls_history
            WHERE game_id = ? AND uid = ?
            ORDER BY {_GACHA_ORDER_ASC}
            """,
            (clean_game, clean_uid),
        ).fetchall()
        tracks = track_pulls(clean_game, [dict(r) for r in rows], loss_pool)
        updates = [
            (
                p.category,
                p.pity_5,
                p.pity_4,
                p.index,
                p.outcome,
                int(p.is_up),
                p.radiance_count,
                _normalize_gacha_name(p.pull["item_name"]),
                p.pull["id"],
            )
            for track in tracks.values()
            for p in track.pulls
        ]
        conn.executemany(
            """
            UPDATE gacha_pulls_history
            SET banner_category = ?, pity_count = ?, pity_4star = ?, pull_index = ?, outcome = ?,
                is_up = ?, capturing_radiance = ?, name_norm = ?
            WHERE id = ?
            """,
            updates,
        )
        _touch_gacha_history()
        return len(updates)


def get_existing_gacha_pull_ids(
    game_id: str,
    uid: str,
    gacha_types: Optional[List[str]] = None,
) -> Set[str]:
    """Retorna o conjunto de IDs de pulls já persistidos para permitir sync incremental."""
    clean_game = (game_id or "").lower().strip()
    clean_uid = str(uid or "").strip()
    if not clean_game or not clean_uid:
        return set()
    with get_connection() as conn:
        cursor = conn.cursor()
        sql = "SELECT id FROM gacha_pulls_history WHERE game_id = ? AND uid = ?"
        params: List[Any] = [clean_game, clean_uid]
        if gacha_types:
            placeholders = ",".join("?" for _ in gacha_types)
            sql += f" AND gacha_type IN ({placeholders})"
            params.extend(str(gt) for gt in gacha_types)
        cursor.execute(sql, params)
        return {str(r[0]) for r in cursor.fetchall()}


def get_legacy_gacha_pull_counts(game_id: str, uid: str) -> Dict[Tuple[str, str, int], int]:
    """Conta pulls salvos sem ID oficial (15+ dígitos), agrupados por (gacha_type, time, rarity)."""
    counts: Dict[Tuple[str, str, int], int] = {}
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, gacha_type, time, rarity FROM gacha_pulls_history WHERE game_id = ? AND uid = ?",
            ((game_id or "").lower().strip(), str(uid or "").strip()),
        ).fetchall()
    for pull_id, gacha_type, time_val, rarity in rows:
        if not re.search(r"_\d{15,}$", str(pull_id)):
            key = (str(gacha_type), str(time_val), int(rarity))
            counts[key] = counts.get(key, 0) + 1
    return counts


def list_gacha_uids(game_id: str) -> List[Dict[str, Any]]:
    """Lista UIDs com histórico de gacha salvo para um jogo e contagem de pulls."""
    clean_game = (game_id or "").lower().strip()
    if not clean_game:
        return []
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT uid, COUNT(*) AS total_pulls, MAX(time) AS last_pull_time
            FROM gacha_pulls_history
            WHERE game_id = ?
            GROUP BY uid
            ORDER BY total_pulls DESC, last_pull_time DESC
            """,
            (clean_game,),
        )
        return [dict(r) for r in cursor.fetchall()]


def _gacha_pity_limits_sql(game_id: str) -> Tuple[str, str]:
    """Expressões SQL (soft pity, hard pity) por categoria, geradas da tabela de regras."""
    from calculators.gacha_rules import BANNER_RULES, get_banner_rules

    default = get_banner_rules(game_id)
    rules = BANNER_RULES.get(game_id) or {"character": default}

    def _case(attr: str) -> str:
        whens = " ".join(f"WHEN '{cat}' THEN {int(getattr(rule, attr))}" for cat, rule in rules.items())
        return f"(CASE banner_category {whens} ELSE {int(getattr(default, attr))} END)"

    return _case("soft_start"), _case("hard_pity")


def get_gacha_pulls_paginated(
    game_id: str,
    uid: Optional[str] = None,
    gacha_type: Optional[str] = None,
    banner_category: Optional[str] = None,
    rarities: Optional[List[int]] = None,
    item_type: Optional[str] = None,
    outcome: Optional[str] = None,
    pity_band: Optional[str] = None,
    q: Optional[str] = None,
    sort: str = "newest",
    page: int = 1,
    page_size: int = 50,
) -> Tuple[List[Dict[str, Any]], int]:
    """Consulta paginada e filtrada diretamente no SQLite via LIMIT/OFFSET."""
    clean_game = (game_id or "").lower().strip()
    target_uid = str(uid).strip() if uid else get_active_uid(clean_game)
    if not target_uid:
        return [], 0

    where_parts = ["game_id = ?", "uid = ?"]
    params: List[Any] = [clean_game, target_uid]

    if gacha_type and str(gacha_type).strip() not in ("", "all"):
        gt = str(gacha_type).strip()
        if clean_game == "genshin" and gt == "301":
            where_parts.append("gacha_type IN ('301', '400')")
        else:
            where_parts.append("gacha_type = ?")
            params.append(gt)

    if banner_category and banner_category.lower().strip() not in ("all", "todos", ""):
        cat_sql, cat_params = _gacha_category_clause(clean_game, banner_category)
        where_parts.append(cat_sql)
        params.extend(cat_params)

    if rarities:
        valid_r = [int(r) for r in rarities if r in (3, 4, 5)]
        if valid_r:
            placeholders = ",".join("?" for _ in valid_r)
            where_parts.append(f"rarity IN ({placeholders})")
            params.extend(valid_r)

    if item_type and item_type.lower().strip() not in ("all", "todos", ""):
        where_parts.append("item_type = ?")
        params.append(item_type.lower().strip())

    if outcome and outcome.lower().strip() not in ("all", "todos", ""):
        out_clean = outcome.lower().strip()
        if out_clean == "win":
            where_parts.append("outcome IN ('win', 'capturing_radiance')")
        else:
            where_parts.append("outcome = ?")
            params.append(out_clean)

    if pity_band and pity_band.lower().strip() not in ("all", "todos", ""):
        pb = pity_band.lower().strip()
        soft_expr, hard_expr = _gacha_pity_limits_sql(clean_game)
        pity_expr = "COALESCE(pity_count, 1)"
        if pb == "early":
            where_parts.append(f"{pity_expr} <= 30")
        elif pb == "mid":
            where_parts.append(f"{pity_expr} > 30 AND {pity_expr} < {soft_expr}")
        elif pb == "soft":
            where_parts.append(f"{pity_expr} >= {soft_expr} AND {pity_expr} < {hard_expr}")
        elif pb == "hard":
            where_parts.append(f"{pity_expr} >= {hard_expr}")

    if q and q.strip():
        q_norm = _normalize_gacha_name(q)
        if q_norm:
            where_parts.append("(name_norm LIKE ? OR LOWER(item_name) LIKE ?)")
            params.extend([f"%{q_norm}%", f"%{q.strip().lower()}%"])

    where_sql = "WHERE " + " AND ".join(where_parts)

    sort_map = {
        "newest": _GACHA_ORDER_DESC,
        "oldest": _GACHA_ORDER_ASC,
        "pity_desc": f"COALESCE(pity_count, 0) DESC, {_GACHA_ORDER_DESC}",
        "pity_asc": f"COALESCE(pity_count, 999) ASC, {_GACHA_ORDER_DESC}",
    }
    order_sql = sort_map.get((sort or "newest").lower().strip(), sort_map["newest"])

    safe_size = max(1, min(int(page_size or 50), 200))
    safe_page = max(1, int(page or 1))
    offset = (safe_page - 1) * safe_size

    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(f"SELECT COUNT(*) FROM gacha_pulls_history {where_sql}", params)
        total = int(cursor.fetchone()[0])

        data_sql = f"""
        SELECT id, uid, game_id, gacha_type, banner_category, item_id, item_name,
               item_type, rarity, time, pity_count, pull_index, outcome, is_up,
               pity_4star, capturing_radiance, created_at
        FROM gacha_pulls_history
        {where_sql}
        ORDER BY {order_sql}
        LIMIT ? OFFSET ?
        """
        cursor.execute(data_sql, params + [safe_size, offset])
        rows = [dict(r) for r in cursor.fetchall()]
        return rows, total


def get_gacha_collection_aggregated(
    game_id: str,
    uid: Optional[str] = None,
    rarities: Optional[List[int]] = None,
    item_type: Optional[str] = None,
    q: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Agrega contagem de cópias obtidas no histórico por item."""
    clean_game = (game_id or "").lower().strip()
    target_uid = str(uid).strip() if uid else get_active_uid(clean_game)
    if not target_uid:
        return []

    where_parts = ["game_id = ?", "uid = ?"]
    params: List[Any] = [clean_game, target_uid]

    if rarities:
        valid_r = [int(r) for r in rarities if r in (3, 4, 5)]
        if valid_r:
            placeholders = ",".join("?" for _ in valid_r)
            where_parts.append(f"rarity IN ({placeholders})")
            params.extend(valid_r)

    if item_type and item_type.lower().strip() not in ("all", "todos", ""):
        where_parts.append("item_type = ?")
        params.append(item_type.lower().strip())

    if q and q.strip():
        q_norm = _normalize_gacha_name(q)
        if q_norm:
            where_parts.append("(name_norm LIKE ? OR LOWER(item_name) LIKE ?)")
            params.extend([f"%{q_norm}%", f"%{q.strip().lower()}%"])

    where_sql = "WHERE " + " AND ".join(where_parts)
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            f"""
            SELECT
                MAX(item_name) AS item_name,
                MAX(item_id) AS item_id,
                item_type,
                rarity,
                COUNT(*) AS count,
                MIN(time) AS first_time,
                MAX(time) AS last_time
            FROM gacha_pulls_history
            {where_sql}
            GROUP BY LOWER(item_name), item_type, rarity
            ORDER BY rarity DESC, count DESC, LOWER(item_name) ASC
            """,
            params,
        )
        return [dict(r) for r in cursor.fetchall()]


def get_gacha_pulls(
    game_id: str, uid: Optional[str] = None, banner_category: Optional[str] = None, limit: int = 50000
) -> List[Dict[str, Any]]:
    """
    Retorna o histórico de puxadas ordenado cronologicamente (time, seq, id).
    """
    clean_game = (game_id or "").lower().strip()
    target_uid = str(uid).strip() if uid else get_active_uid(clean_game)
    if not target_uid:
        return []

    with get_connection() as conn:
        cursor = conn.cursor()
        query = """
        SELECT id, uid, game_id, gacha_type, banner_category, item_id, item_name,
               item_type, rarity, time, pity_count, created_at
        FROM gacha_pulls_history
        WHERE game_id = ? AND uid = ?
        """
        params: List[Any] = [clean_game, target_uid]

        if banner_category and banner_category.lower() not in ["all", "todos", ""]:
            cat_sql, cat_params = _gacha_category_clause(clean_game, banner_category)
            query += f" AND {cat_sql}"
            params.extend(cat_params)

        query += f" ORDER BY {_GACHA_ORDER_ASC} LIMIT ?"
        params.append(limit)

        cursor.execute(query, params)
        rows = cursor.fetchall()
        return [dict(r) for r in rows]


def delete_gacha_pulls(game_id: str, uid: Optional[str] = None, banner_category: Optional[str] = None) -> int:
    """
    Exclui registros de histórico de tiros para o jogo e UID especificados.
    """
    clean_game = (game_id or "").lower().strip()
    target_uid = str(uid).strip() if uid else get_active_uid(clean_game)
    if not target_uid:
        return 0

    with get_connection() as conn:
        cursor = conn.cursor()
        query = "DELETE FROM gacha_pulls_history WHERE game_id = ? AND uid = ?"
        params: List[Any] = [clean_game, target_uid]

        if banner_category and banner_category.lower() not in ["all", "todos", ""]:
            cat_sql, cat_params = _gacha_category_clause(clean_game, banner_category)
            query += f" AND {cat_sql}"
            params.extend(cat_params)

        cursor.execute(query, params)
        _touch_gacha_history()
        return cursor.rowcount


def get_gacha_pulls_filtered(
    game_id: str,
    uid: Optional[str] = None,
    banner_category: Optional[str] = None,
    rarity: Optional[int] = None,
    order_desc: bool = True,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[Dict[str, Any]], int]:
    """
    Retorna uma tupla (lista_de_puxadas, total_registros) aplicando filtros opcionais de categoria e raridade.
    """
    clean_game = (game_id or "").lower().strip()
    target_uid = str(uid).strip() if uid else get_active_uid(clean_game)
    if not target_uid:
        return [], 0

    with get_connection() as conn:
        cursor = conn.cursor()
        base_where = "WHERE game_id = ? AND uid = ?"
        params: List[Any] = [clean_game, target_uid]

        if banner_category and banner_category.lower() not in ["all", "todos", ""]:
            cat_sql, cat_params = _gacha_category_clause(clean_game, banner_category)
            base_where += f" AND {cat_sql}"
            params.extend(cat_params)

        if rarity and rarity in [3, 4, 5]:
            base_where += " AND rarity = ?"
            params.append(rarity)

        # 1. Total count
        count_query = f"SELECT COUNT(*) FROM gacha_pulls_history {base_where}"
        cursor.execute(count_query, params)
        total_count = cursor.fetchone()[0]

        # 2. Registros paginados
        order_sql = _GACHA_ORDER_DESC if order_desc else _GACHA_ORDER_ASC
        data_query = f"""
        SELECT id, uid, game_id, gacha_type, banner_category, item_id, item_name,
               item_type, rarity, time, pity_count, created_at
        FROM gacha_pulls_history
        {base_where}
        ORDER BY {order_sql}
        LIMIT ? OFFSET ?
        """
        data_params = list(params) + [limit, offset]
        cursor.execute(data_query, data_params)
        rows = [dict(r) for r in cursor.fetchall()]

        return rows, total_count

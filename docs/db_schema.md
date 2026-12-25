# Esquema do Banco de Dados SQLite (`hoyo_app.db`)

Referência das 16 tabelas e índices do banco local do **Cabeça de Droid** (schema **v11**, `CURRENT_DB_VERSION = 11`). Ao criar novas queries ou mexer no `database.py`, mantenha exatamente os nomes de colunas e tipos abaixo.

---

## Tabelas Principais

### 1. `game_accounts`
Contas de jogadores vinculadas por jogo (chave composta com `game_id` desde a migração v8).
```sql
CREATE TABLE IF NOT EXISTS game_accounts (
    uid TEXT NOT NULL,
    game_id TEXT NOT NULL,
    nickname TEXT,
    level INTEGER,
    active_days INTEGER,
    updated_at TEXT,
    PRIMARY KEY (game_id, uid)
);
```

### 2. `active_accounts`
Mapeamento de qual UID está atualmente selecionado/ativo por jogo (Multi-UID Switcher).
```sql
CREATE TABLE IF NOT EXISTS active_accounts (
    game_id TEXT PRIMARY KEY,
    active_uid TEXT NOT NULL,
    updated_at TEXT
);
```

### 3. `characters`
Personagens do jogador por conta e jogo, incluindo status, habilidades, armas, artefatos em JSON e status base (desde v10).
```sql
CREATE TABLE IF NOT EXISTS characters (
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
    base_stats_json TEXT,
    PRIMARY KEY (game_id, uid, name)
);
```

### 4. `character_relics`
Relíquias, discos e artefatos equipados nos personagens.
```sql
CREATE TABLE IF NOT EXISTS character_relics (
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
);
```

### 5. `daily_notes_cache`
Cache de resina, energia e baterias em tempo real coletadas do HoYoLAB.
```sql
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
);
```

### 6. `daily_checkin_logs`
Histórico de execuções do check-in automático diário.
```sql
CREATE TABLE IF NOT EXISTS daily_checkin_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    game_id TEXT NOT NULL,
    uid TEXT,
    status TEXT,
    message TEXT,
    timestamp TEXT
);
```

### 7. `account_snapshots`
Snapshots periódicos do estado da conta para a timeline de evolução e gráficos de progresso.
```sql
CREATE TABLE IF NOT EXISTS account_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uid TEXT NOT NULL,
    game_id TEXT NOT NULL,
    character_count INTEGER,
    five_star_count INTEGER,
    average_build_score REAL,
    snapshot_json TEXT,
    created_at TEXT NOT NULL
);
```

### 8. `endgame_records`
Relatórios e registros dos modos de endgame (MoC, Ficção Pura, Sombra Apocalíptica, Espiral do Abismo, Teatro Imaginário, Defesa Shiyu, Assalto Mortal).
```sql
CREATE TABLE IF NOT EXISTS endgame_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uid TEXT NOT NULL,
    game_id TEXT NOT NULL,
    modes_json TEXT,
    raw_md TEXT,
    updated_at TEXT NOT NULL,
    UNIQUE(uid, game_id)
);
```

### 8.1 `endgame_cycle_history` (SQLite v5)
Histórico permanente de ciclos/temporadas de endgame sem sobrescrita entre resets.
```sql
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
);
```

### 9. `security_settings`
Configurações de proteção por PIN local e liberação de acesso em rede local (LAN).
```sql
CREATE TABLE IF NOT EXISTS security_settings (
    id INTEGER PRIMARY KEY,
    pin_enabled INTEGER DEFAULT 0,
    pin_hash TEXT,
    pin_salt TEXT,
    allow_lan_access INTEGER DEFAULT 0,
    updated_at TEXT
);
```

### 10. `promo_code_history`
Registro de códigos promocionais já resgatados por jogo e conta para evitar requisições repetidas.
```sql
CREATE TABLE IF NOT EXISTS promo_code_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    game_id TEXT NOT NULL,
    uid TEXT NOT NULL,
    code TEXT NOT NULL,
    status TEXT NOT NULL,
    message TEXT,
    redeemed_at TEXT NOT NULL,
    UNIQUE(game_id, uid, code)
);
```

### 11. `static_data_manifests`
Metadados sobre os arquivos JSON de dados estáticos e fontes de sincronização.
```sql
CREATE TABLE IF NOT EXISTS static_data_manifests (
    game_id TEXT PRIMARY KEY,
    version TEXT,
    item_count INTEGER,
    last_synced TEXT NOT NULL,
    status TEXT NOT NULL,
    source TEXT
);
```

### 12. `daily_farm_tasks_completed`
Controle diário das tarefas concluídas no farm diário.
```sql
CREATE TABLE IF NOT EXISTS daily_farm_tasks_completed (
    date TEXT NOT NULL,
    game_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    completed_at TEXT NOT NULL,
    PRIMARY KEY (date, game_id, task_id)
);
```

### 13. `gacha_forecast_goals`
Metas de tiros, pity e taxa de sucesso planejados no simulador de forecast.
```sql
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
    target_date TEXT,
    banner_phase INTEGER DEFAULT 1
);
```

### 14. `gacha_pulls_history`
Histórico oficial importado de tiros / saltos (Warp, Wish, Signal) de banners da HoYoverse.
```sql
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
);
```

### 15. `sync_runs` (SQLite v7)
Estado do último sync por jogo, usado por `GET /healthz` e alertas de falha.
```sql
CREATE TABLE IF NOT EXISTS sync_runs (
    game_id TEXT PRIMARY KEY,
    result TEXT NOT NULL,
    message TEXT NOT NULL DEFAULT '',
    finished_at TEXT NOT NULL,
    last_success_at TEXT,
    alert_pending INTEGER NOT NULL DEFAULT 0
);
```

---

## Migrações Numeradas (`PRAGMA user_version`)

Antes de aplicar qualquer migração pendente, `core/db_backup.py` gera um backup automático (`KIND_PRE_MIGRATION`) com retenção. Cada item roda uma única vez em transação própria:

| Versão | Descrição |
| :---: | :--- |
| `6` | Estrutura base (inclui `sub_stats_procs`, `endgame_cycle_history`, `gacha_pulls_history.seq`). |
| `7` | Criação da tabela `sync_runs` para acompanhamento de syncs e `/healthz`. |
| `8` | Chaves compostas com `game_id` em `game_accounts`, `characters` e `character_relics`. |
| `9` | Correção de `uid`/`game_id` trocados e deduplicação em `endgame_records`/`endgame_cycle_history`. |
| `10` | Coluna `base_stats_json` em `characters` para o Sandbox aplicar `%` sobre a base. |
| `11` | Corrige os tetos das habilidades do ZZZ (Passiva Principal 7, demais 12) e limpa ícones inexistentes. |

---

## Índices de Performance

```sql
CREATE INDEX IF NOT EXISTS idx_characters_game_uid ON characters(game_id, uid);
CREATE INDEX IF NOT EXISTS idx_relics_uid_char ON character_relics(uid, character_name);
CREATE INDEX IF NOT EXISTS idx_relics_game_uid_char ON character_relics(game_id, uid, character_name);
CREATE INDEX IF NOT EXISTS idx_checkin_date ON daily_checkin_logs(date);
CREATE INDEX IF NOT EXISTS idx_snapshots_uid ON account_snapshots(game_id, uid);
CREATE INDEX IF NOT EXISTS idx_snapshots_uid_created ON account_snapshots(game_id, uid, created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_endgame_game_uid ON endgame_records(game_id, uid);
CREATE INDEX IF NOT EXISTS idx_endgame_history_lookup ON endgame_cycle_history(game_id, uid, mode_id, start_time DESC, synced_at DESC);
CREATE INDEX IF NOT EXISTS idx_promo_history_lookup ON promo_code_history(game_id, uid, code);
CREATE INDEX IF NOT EXISTS idx_static_data_game ON static_data_manifests(game_id);
CREATE INDEX IF NOT EXISTS idx_farm_tasks_lookup ON daily_farm_tasks_completed(date, game_id);
CREATE INDEX IF NOT EXISTS idx_gacha_goals_game ON gacha_forecast_goals(game_id);
CREATE INDEX IF NOT EXISTS idx_gacha_pulls_lookup ON gacha_pulls_history(uid, game_id, banner_category, time);
CREATE INDEX IF NOT EXISTS idx_gacha_pulls_game_uid_time ON gacha_pulls_history(game_id, uid, time DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_gacha_pulls_banner_sort ON gacha_pulls_history(game_id, uid, banner_category, time DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_gacha_pulls_rarity ON gacha_pulls_history(game_id, uid, rarity);
CREATE INDEX IF NOT EXISTS idx_gacha_pulls_name_norm ON gacha_pulls_history(game_id, uid, name_norm);
```

# Cabeça de Droid

<p align="center">
  <b>Language / Idioma:</b> <a href="README.md">🇧🇷 Português (Brasil)</a> | <a href="README.en.md">🇺🇸 English</a>
</p>

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109+-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![UI: Sakuga VFX](https://img.shields.io/badge/UI-Sakuga%20VFX%20(Offline)-ff477e.svg)](static/vendor/sakuga-vfx/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Tests: 765 Passed](https://img.shields.io/badge/tests-765%20passed-success.svg?logo=python&logoColor=white)](tests/)
[![Security: Local Vault](https://img.shields.io/badge/Security-Local%20Vault-green.svg)](SECURITY.md)

**Cabeça de Droid** is a local app for analyzing builds, tracking gacha, and organizing daily farming across **Honkai: Star Rail**, **Genshin Impact**, and **Zenless Zone Zero**. It combines automatic guide and tier list collection, gear Roll Value (RV) calculation, a gacha simulator (10,000 runs), an offline **Sakuga VFX** web UI, and a Windows standalone executable with GitHub Releases auto-updating.

> [!NOTE]
> **Name origin:** "Cabeça de Droid" (Droid Head) comes from *Honkai: Star Rail* lore: Herta's nickname for **Nous**, the Aeon of Erudition.

<p align="center">
  <img src="docs/screenshots/01_home.webp" alt="Cabeça de Droid Home screen with Energy Monitor, Daily Notes, and Unified Reset Radar" width="100%">
</p>

---

## Screenshots

| Full-Screen Build Inspector | `03 Endgame` — Current Cycle (`Cost` & `RV`) |
| :---: | :---: |
| ![Full-screen Build Inspector with diagonal Splash Art, Eidolons, and Traces](docs/screenshots/02_build_inspector.webp) | ![Endgame MoC with 3 sides, Cost badges, average RV, and 4-corner portrait badges](docs/screenshots/03_endgame_cycle.webp) |
| **`03 Endgame` — Analytics, MVPs & Cores** | **`03 Endgame` — HSR Action Value Simulator** |
| ![Endgame Analytics with KPIs, SVG cycle evolution, MVP ranking, and synergy cores](docs/screenshots/04_endgame_analytics.webp) | ![HSR Action Value SVG timeline (Cycle 0 and Cycle 1) and SPD breakpoint alerts](docs/screenshots/05_endgame_av_planner.webp) |

<p align="center">
  <b><code>04 Gacha</code> — Analytics, Hall of Fame & 5★ Pity Evolution (MA5)</b><br>
  <img src="docs/screenshots/06_gacha_hub.webp" alt="Gacha Hub with Hall of Fame and 5-star Pity Evolution SVG chart with moving average" width="90%">
</p>

---

## How to download and run on Windows (`.exe`)

If you just want to run the app on Windows without setting up a dev environment:

1. Download **`Cabeca_de_Droid-Windows-x64.zip`** from **[GitHub Releases](https://github.com/Lacas0010/Cabeca_de_Droid/releases)**.
2. Extract the `.zip` into any folder (e.g., `C:\Games\Cabeca_de_Droid`).
3. Double-click **`Cabeca_de_Droid.exe`**.
   - The app starts on `http://127.0.0.1:8000`, adds a Windows system tray icon, and opens in your default browser.
   - Your SQLite database, encrypted cookies, cache, and logs live in `%APPDATA%\Cabeca_de_Droid`.
   - Closing all open browser tabs automatically stops the background server in `.exe` mode. When a new GitHub release drops, the updater downloads the `.zip`, keeps your local data intact, and restarts the app.
   - *(Optional)* Rename `.env.example` to `.env` next to the `.exe` to customize `HOST`, `PORT`, or `ALLOW_LAN`.

> [!IMPORTANT]
> **Windows SmartScreen warning:** Since this open-source `.exe` isn't signed with a paid Microsoft certificate, SmartScreen may show *"Windows protected your PC"*. Click **"More info"** and then **"Run anyway"**.

*(To run from source with Python/Git or self-host on Linux/Docker, see sections [4](#4-developer-setup) and [5](#5-self-hosted-deployment).)*

---

## 1. Features

- **Automatic guide, banner & official icon collection:** Pulls character guides, tier lists, and recommended builds from Prydwen, Enka Network, and HoYoLAB (using `curl_cffi` to get past 403 CDN blocks), official icons for Paths, Weapons, Specialties, Endgame Modes, and Resources (Resin, Trailblaze Power, Battery, currencies & summon tickets) from official APIs (**StarRailRes**, **HoYoWiki**, **Prydwen**), plus active banners with per-banner phase (`Phase 1`, `Phase 2`, `Full Patch`) and live countdowns saved to `static_data/*.json`. Works offline from local JSON caches whenever needed.
- **Energy Monitor & Full Daily Notes on Home:** Displays segmented HP/SP-style bars with official icons, **exact cap clock time** in your local timezone (`Full today/tomorrow at HH:MM`), and sharp per-game status micro-tags: Commissions, timed Expeditions, Weekly Bosses, Parametric Transformer & Teapot (Genshin); Reserve Power, Daily Training, SU/DU, Echo of War & Expeditions (HSR); Engagement, Scratch Card, Coffee, Video Store & Hollow Zero (ZZZ).
- **Unified Reset Radar & Active Banner Turnovers on Home:** Urgency-sorted strip covering all **7 endgame modes**, live **Daily (04:00)** and **Weekly (Mon 04:00)** server reset timers, amber alerts for pending modes near reset (`<= 72h`), an **Active Banner Turnovers** strip with `< 48h` alerts, and one-click navigation straight to the mode or prefilled Gacha Simulator.
- **Roll Value (RV) v2 & substat proc counter (`+1` to `+5`):** Scores HSR Relics and Planar Ornaments, Genshin Artifacts (Flower, Plume, Sands, Goblet, Circlet), and ZZZ Drive Discs (Slots 1–6) using `RV_FORMULA_VERSION = 2` (exact fixed ZZZ roll steps, guide-faithful substat caps, and a single `score_to_grade` scale), displaying per-substat upgrade counts (`+1` to `+5`) in the Build Inspector, exported Build Cards, Roster tooltips, and snapshot comparator.
- **Meta Comparator (Radar) & gear tooltips:** Matches builds against dynamic community targets via canonical ID lookup in `static_data/{game}_equipment_effects.json`, rendering real stat values (`2,450 / 2,200+`) on the SVG Radar chart alongside hover tooltips for Weapons/Light Cones/W-Engines (R1–R5/S1–S5/W1–W5) and 2pc/4pc set effects.
- **Gacha Hub, Analytics & 10k Roadmap:** Groups `History`, `Plan` (editable single-sentence planner with live recalculation replacing separate Simulator and Forecast views), `Collection`, and `Analytics`. Runs 10,000 Monte Carlo runs for single targets or **queued Roadmaps (2–4 targets)** with cashback estimation, pull percentiles (`P25`/`P50`/`P75`/`P90`), and prioritized goals. Includes dynamic `3★/4★/5★` + Bangboo catalogs (`static_data/*_gacha_catalog.json`), unified gacha rules (`calculators/gacha_rules.py`), anti-SSRF official sync, multi-format import/export (UIGF v4/v3/v2, SRGF v1, Paimon.moe, StarDB/SRS, RNG.moe, CSV), 5 offline SVG charts (Pity Timeline + MA5, 5-axis Radar, 50/50 Saboteurs, 53×7 Heatmap, Economy/Cashback + Top 4★), Hall of Fame, `Gacha × RV × Endgame` ROI Scatter Plot, and **`Gacha Card HD (2400 × 1350 px)`** export.
- **Daily farming with official costs & 3-game summary:** Maps open daily domains with real rotations and official ID-based materials (`static_data/progression_*.json`, no element guessing), estimates runs from actual remaining needs with completion stamps, prioritizes Resin / Trailblaze Power / Battery spending, and builds a daily summary across all 3 games with optional Discord and Telegram delivery.
- **Safe trash finder & expected-gain crafting:** Compares pieces against every guide for that slot and never marks equipped gear as trash; suggests where to spend *Self-Modeling Resin* (HSR), *Sanctifying Elixir* (Genshin), and Drive Disc *Tuning* (ZZZ) by expected gain.
- **Luck index & unified Canvas 2D HD kit:** Compares only equivalent pieces to measure true roll efficiency, highlights your **God Roll** and **Cursed Roll** in a dense ranking, and exports Build Cards, Team Cards (without `html2canvas`), Tier Lists, Comparisons, Endgame Cards, and Gacha Cards as `2400 × 1350 px` PNGs via a unified Canvas 2D kit.
- **`03 Endgame` Hub (History, Team Builder & Analytics):** Archives every season in permanent SQLite storage (`endgame_cycle_history`), organized in 3 top sub-tabs (`Current Cycle`, `Team Builder` unifying active-cycle weakness Team Matcher, Conflict-Free Draft, and HSR Action Value / Speed Tuning Simulator, and `Analytics`), with automatic limited 5★ `team_cost`, average side RV, `88px` portraits with 4-corner badges, offline SVG cycle evolution charts, MVP rankings, synergy cores, benched 5★ report, boss history, and **`Endgame Clear Card HD (2400 × 1350 px)`** PNG export.
- **`06 Account` tab, promo codes & auto-login:** Groups `Tier List`, `Gaps` (by real combat role), and `Timeline` (showing only real changes by default), checks and redeems promo codes every 3 hours, and captures HoYoLAB cookies via Playwright (falling back to installed Chrome or Edge if needed).
- **Local protection, SQLite backups & SHA-256 Auto-Updater:** Encrypts `ltuid_v2`, `ltoken_v2`, `cookie_token_v2`, and sensitive settings (`cookies.enc` / `config.enc`) with atomic writes and stable entropy (`MachineGuid` with Windows DPAPI or AES-256-GCM on Linux), masks tokens and `discord_webhook_url` (`mask_token`), binds to `127.0.0.1` by default, supports an optional PBKDF2 PIN lock, creates automatic SQLite backups before migrations/resets, and verifies release SHA-256 checksums before extracting.
- **Offline Action-Cut UI (PT-BR / EN-US) + keyboard shortcuts:** Unified `56px` header with 6 tabs (`01 Home`, `02 Characters`, `03 Endgame`, `04 Gacha`, `05 Farm`, `06 Account`), live stamina in the `ZZZ` | `Genshin` | `HSR` switcher, single solid accent per screen, 5-level type scale, exception-only badges, Build Inspector opening on the verdict with a `3×2` gear grid, **`Ctrl+K` / `Cmd+K` Quick Search**, shortcuts (`1–6`, `Q`/`E`, `Z`/`G`/`H`, `/`, `←`/`→`, `Alt`), 11 local **Sakuga VFX** Web Components, offline **DOMPurify**, local WOFF2 fonts, and instant language switching.

---

## 2. How Roll Value (RV) calculation works

### 2.1 Basic formula and weights (`RV_FORMULA_VERSION = 2`)

Formula **v2** (`calculators/grading.py`) caps substat score strictly against stats requested by the guide (no forced max CRIT weight on supports) and uses a single grade helper (`score_to_grade`) across every screen. For each substat, Roll Value divides the rolled value by the maximum single roll of a 5★ / S-Rank piece:

```text
RV_substat = rolled_value / max_5star_roll
Piece_score = sum(RV_substat * weight_W)
```

Weights `W` follow the build's substat priority:
- **Priority 1:** `1.00`
- **Priority 2:** `0.85`
- **Priority 3:** `0.70`
- **Priority 4:** `0.55`
- **Priority 5:** `0.40`
- **Other substats:** `0.30`
- **Flat stats:** Flat ATK, Flat HP, and Flat DEF get `50%` of the weight of their percentage counterpart when prioritized.

### 2.2 Main stat bonus

- **Recommended main stat:** `+40%` base credit.
- **Viable alternative:** `+24%` base credit.
- **Incompatible main stat:** `0%` base credit.
- **Fixed main stat slots (Flower/Plume in Genshin, Head/Hands in HSR, Discs 1/2/3 in ZZZ):** `30%` fixed + `70%` from substats.

### 2.3 Overall build score and grades

```text
Build_score = sum(equipped_piece_scores) / total_slots
```
*(6 slots for HSR and ZZZ; 5 slots for Genshin Impact.)*

| Grade | Score | Meaning |
| :---: | :---: | :--- |
| **SSS** | `>= 90.0%` | Near-perfect rolls on the right substats |
| **SS** | `75.0% - 89.9%` | Heavy investment, minimal wasted rolls |
| **S** | `60.0% - 74.9%` | Endgame ready |
| **A** | `45.0% - 59.9%` | Solid working build, room to upgrade |
| **B** | `30.0% - 44.9%` | Transitional gear |
| **C** | `15.0% - 29.9%` | Wrong main stats or weak substats |
| **D** | `< 15.0%` | Replace when possible |

### 2.4 Reference 5★ / S-Rank roll values

#### Honkai: Star Rail (5★ Relics & Planar Ornaments)

| Substat | Min Roll | Avg Roll | Max Roll (1.0 RV) |
| :--- | :---: | :---: | :---: |
| **CRIT Rate** | 2.59% | 2.91% | 3.24% |
| **CRIT DMG** | 5.18% | 5.83% | 6.48% |
| **SPD** | 2.00 | 2.30 | 2.60 |
| **Break Effect** | 5.18% | 5.83% | 6.48% |
| **Effect Hit Rate (EHR)** | 3.45% | 3.88% | 4.32% |
| **Effect RES** | 3.45% | 3.88% | 4.32% |
| **ATK% / HP%** | 3.45% | 3.88% | 4.32% |
| **DEF%** | 4.32% | 4.86% | 5.40% |
| **Flat ATK / Flat DEF** | 17.00 | 19.15 | 21.30 |
| **Flat HP** | 33.80 | 38.05 | 42.30 |

#### Genshin Impact (5★ Artifacts)

| Substat | Min Roll | Avg Roll | Max Roll (1.0 RV) |
| :--- | :---: | :---: | :---: |
| **CRIT Rate** | 2.72% | 3.30% | 3.89% |
| **CRIT DMG** | 5.44% | 6.61% | 7.77% |
| **Energy Recharge** | 4.53% | 5.51% | 6.48% |
| **Elemental Mastery** | 16.32 | 19.82 | 23.31 |
| **ATK% / HP%** | 4.08% | 4.96% | 5.83% |
| **DEF%** | 5.10% | 6.20% | 7.29% |
| **Flat ATK** | 13.62 | 16.54 | 19.45 |
| **Flat HP** | 209.13 | 253.94 | 298.75 |
| **Flat DEF** | 16.20 | 19.68 | 23.15 |

#### Zenless Zone Zero (S-Rank Drive Discs)

*(ZZZ roll steps are fixed — there is no random variance between min, average, and max rolls.)*

| Substat | Min Roll | Avg Roll | Max Roll (1.0 RV) |
| :--- | :---: | :---: | :---: |
| **CRIT Rate** | 2.40% | 2.40% | 2.40% |
| **CRIT DMG** | 4.80% | 4.80% | 4.80% |
| **ATK% / HP%** | 3.00% | 3.00% | 3.00% |
| **DEF%** | 4.80% | 4.80% | 4.80% |
| **Anomaly Proficiency** | 9.00 | 9.00 | 9.00 |
| **PEN** | 9.00 | 9.00 | 9.00 |
| **Flat ATK** | 19.00 | 19.00 | 19.00 |
| **Flat HP** | 112.00 | 112.00 | 112.00 |
| **Flat DEF** | 15.00 | 15.00 | 15.00 |

### 2.5 Substat upgrade procs (`+1` to `+5`)

Each substat shows how many extra upgrades it rolled beyond its initial line (`+0` displays no badge to keep the layout clean):

| Procs | Badge Color | Meaning |
| :---: | :--- | :--- |
| **`+1`** | Slate | 1 upgrade beyond initial roll |
| **`+2`** | Sky | 2 upgrades |
| **`+3`** | Purple | 3 upgrades |
| **`+4` / `+5`** | Gold | 4 or 5 upgrades into the same substat |

- **Genshin Impact & Honkai: Star Rail:** During HoYoLAB sync, exact roll counts come from the API `times` field (normalized as 0-based for Genshin and 1-based for HSR) and are stored in `character_relics.sub_stats_procs`. Legacy pieces stored before re-syncing use a deterministic estimate bounded by rarity `[min, max]` roll ranges and piece upgrade caps (`+5` on 5★, `+4` on 4★, `+3` on 3★).
- **Zenless Zone Zero:** Because Drive Discs have no per-roll variance, procs are computed exactly from fixed game steps — e.g., S-Rank: `2.4%` CRIT Rate, `4.8%` CRIT DMG/DEF%, `3.0%` ATK%/HP%, `9` Anomaly Proficiency/PEN, `19` Flat ATK, `112` Flat HP, and `15` Flat DEF (scaled for A-Rank and B-Rank).

---

## 3. Architecture

```mermaid
graph TD
    UI["Vanilla Frontend (HTML5 / CSS3 / ES6+ + Sakuga VFX)"] -->|REST / SSE| API["FastAPI (server.py)"]
    API --> Routers["routers/"]
    Routers -.-> Schemas["schemas/ (Pydantic v2)"]
    Routers --> Services["services/"]
    Routers --> Updater["updater.py & version.py"]
    Services --> DB[("SQLite (hoyo_app.db)")]
    Services --> Static["Offline cache (static_data/)"]
    Services --> Vault["Local vault (core/security.py)"]
    Services --> Scrapers["scrapers/ (curl_cffi / Playwright)"]
    Scrapers --> Ext["HoYoLAB / Prydwen / Enka"]
```

- **Backend:** Python 3.10+, FastAPI, Pydantic v2, Uvicorn, `httpx`, `packaging`, with math helpers in `calculators/`.
- **Scrapers:** `curl_cffi`, BeautifulSoup4, `genshin`, `rapidfuzz`, Playwright.
- **Storage:** SQLite (16 tables documented in [docs/db_schema.md](docs/db_schema.md), schema v10 with numbered migrations and automatic pre-migration backups, `sync_runs`, `game_id`-scoped keys, `endgame_cycle_history`, and `base_stats_json`) + JSON files in `static_data/`.
- **Windows build:** `pyinstaller`, `pystray`, `Pillow`, workflow in [.github/workflows/release.yml](.github/workflows/release.yml).
- **Frontend:** HTML5, CSS3 (`:root` + `static/css/`), ES6 modules in `static/js/modules/`, and **Sakuga VFX** Web Components in `static/vendor/sakuga-vfx/`.

---

## 4. Developer setup

Requirements: Python 3.10+, Git, and Chromium (via Playwright).

```bash
git clone https://github.com/Lacas0010/Cabeca_de_Droid.git
cd Cabeca_de_Droid

python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux / macOS:      source .venv/bin/activate

pip install -r requirements-desktop.txt
playwright install chromium

python main.py
```

Open `http://127.0.0.1:8000` in your browser.

To build the Windows ZIP locally into `dist/Cabeca_de_Droid-Windows-x64.zip`:

```bash
python build.py
```

---

## 5. Self-hosted deployment

### 5.1 Systemd (Linux)

The script creates `venv`, installs `requirements.txt` and registers the service from [scripts/cabeca-de-droid.service](scripts/cabeca-de-droid.service). The project is expected in `~/Cabeca_de_Droid`:

```bash
cd ~/Cabeca_de_Droid
bash scripts/setup_service.sh --print-unit   # shows the unit without installing it
bash scripts/setup_service.sh
```

`HOST=tailscale` listens on `127.0.0.1` and the Tailscale IP. Other devices need a PIN to change data; set the first one from the server terminal with `venv/bin/python scripts/set_pin.py`, then restart the service.

For HTTPS, use `sudo tailscale serve --bg 8000`. With your own domain, there is a proxy template in [scripts/nginx-cabeca-de-droid.conf](scripts/nginx-cabeca-de-droid.conf).

`GET /healthz` reports the database state and the age of each game's last sync. It returns `503` when the database does not open and `"status": "degraded"` when a sync failed or is older than 36 hours.

The server does not install a browser. Paste the HoYoLAB cookies in the Settings tab.

### 5.2 Docker

```dockerfile
FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl git && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000
CMD ["python", "main.py", "--host", "0.0.0.0", "--port", "8000", "--no-browser"]
```

```bash
docker build -t cabeca-de-droid .
docker run -d -p 8000:8000 -v $(pwd)/hoyo_app.db:/app/hoyo_app.db cabeca-de-droid
```

---

## 6. CLI flags

| Flag | Type | Default | What it does |
| :--- | :---: | :---: | :--- |
| `--host` | `str` | `127.0.0.1` | Host interface (`0.0.0.0` exposes to LAN). |
| `--port` | `int` | `8000` | Listening HTTP port. |
| `--lan` | `flag` | `False` | Shortcut for `--host 0.0.0.0`. |
| `--no-browser` | `flag` | `False` | Skips auto-opening the browser on startup. |
| `--no-tray` | `flag` | `False` | Disables the Windows system tray icon. |

---

## 7. Main REST endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/overview` | Accounts summary, stamina counters, and rosters across all 3 games. |
| `GET` | `/api/roster/{game_id}` | Character roster with RV scores, grades, and `substats_detail` (`+1..+5` procs). |
| `GET` | `/api/build/{game_id}/{char_name}` | Gear breakdown with procs (`substats_detail`), `weapon_info`, `sets_detail`, and Traces/Talents. |
| `GET` | `/api/compare/{game_id}/{char_name}` | Canonical build comparison against community recommendations and real Radar values. |
| `POST` | `/api/sync/{game_id}` / `/api/sync/all` | Runs background roster and local data sync. |
| `GET` | `/api/endgame/reset-radar` | Unified Reset Radar (7 endgame modes sorted by urgency, Daily/Weekly server resets & Active Banner turnovers). |
| `GET` | `/api/endgame/{game_id}` | Endgame clears (Abyss Floor 12 chambers, cycles, AV, per-side `Cost`/RV, clear times), boss/buff metadata, and reset schedules. |
| `GET` | `/api/endgame/{game_id}/analytics` | Paginated cycle history, cycle diff, `team_cost`/RV, MVPs, synergy cores, benched 5★ report, and boss history. |
| `POST` | `/api/endgame/hsr/simulate-av` | HSR Action Value / Speed Tuning simulator (`Vonwacq`, `Eagle 4pc`, `DDD S1–S5`, and breakpoint alerts). |
| `GET` | `/api/endgame/team-match/{game_id}` | Team suggestions, substitutes, active cycle affinity, and conflict-free Side 1 + Side 2 pairing. |
| `GET` | `/api/strategy/account-gaps/{game_id}` | Missing elements and combat roles on the account. |
| `GET` / `POST` | `/api/gacha/current-banners` & `/sync` | Fetches or refreshes active banners from Prydwen. |
| `GET` | `/api/gacha/defaults/{game_id}` | Current pity, guarantee state, and simulator defaults. |
| `POST` | `/api/gacha/calculate` | Gacha simulation (10,000 runs). |
| `POST` | `/api/gacha/simulate-roadmap` | 10k Monte Carlo queue simulation (2–4 targets with carryover and cashback). |
| `POST` | `/api/gacha/forecast/calculate` | Pull accumulation projection for upcoming banners. |
| `GET` / `POST` | `/api/gacha/goals` | Lists and saves banner goals in SQLite. |
| `GET` / `POST` | `/api/gacha/tracker/{game_id}` & `/import` | Paginated Warp/Wish/Signal history and multi-format import (UIGF/SRGF/CSV). |
| `GET` | `/api/gacha/tracker/{game_id}/analytics`, `/cross-analysis` & `/collection` | Deep SVG telemetry, `Gacha × RV × Endgame` ROI cross-analysis, and aggregated collection. |
| `GET` | `/api/farming/today` | Open domains today and prioritized farm list. |
| `GET` | `/api/trash/{game_id}` | Inventory gear candidates for salvage. |
| `GET` | `/api/relics/craft-recommendations/{game_id}` | Suggestions for Self-Modeling Resin, Sanctifying Elixir, and Drive Disc tuning. |
| `GET` | `/api/luck/{game_id}` | Account luck score, God Roll, and Cursed Roll. |
| `GET` | `/api/notes` | Full Daily Notes (stamina, exact cap clock time, commissions, expeditions, teapot, SU/DU, video store, etc.). |
| `GET` | `/assets/{icons,resources,endgame}/{file}` | Auto-cached local official icons (Paths, Weapons, Specialties, Resources, and Endgame Modes). |
| `POST` | `/api/checkin/run` | Runs HoYoLAB daily check-in. |
| `GET` | `/api/briefing/today` | Daily summary across all 3 games. |
| `GET` | `/healthz` | SQLite health and last sync age per game (`503` if DB unavailable; `degraded` on failure or > 36h). |
| `GET` / `POST` | `/api/history/{game_id}`, `/snapshots/{snapshot_id}` & `/snapshot` | Paginated snapshot timeline, snapshot detail, and manual snapshot creation. |
| `GET` | `/api/codes` & `/history/{game_id}` | Active promo codes and redemption log. |
| `GET` | `/api/proxy_image` | Local image proxy with LANCZOS resizing and WebP caching. |
| `GET` / `POST` | `/api/static-data/status` & `/sync` | Status and refresh of `static_data/` JSON caches. |
| `GET` / `POST` | `/api/updater/check`, `/start`, `/status` | GitHub Releases check, download, and update progress. |
| `POST` | `/api/system/heartbeat` & `/disconnect` | Tracks open tabs to shut down `.exe` cleanly on exit. |

---

## 8. Bundled frontend libraries

All frontend assets live locally under `static/vendor/` so the app runs offline without external CDNs:
- **[Sakuga VFX](https://github.com/finktheartist/sakuga-vfx)**: animated Web Components.
- **DOMPurify** (`static/vendor/dompurify/`): client-side HTML sanitization.
- **FontAwesome**, **Marked.js**, and **Inter / Outfit** fonts.

---

## 9. License, tests & security

- **License:** [MIT](LICENSE).
- **Tests:** Pull requests to `main` must pass `python -m unittest discover tests`. Optional lint/type config is in [pyproject.toml](pyproject.toml). See [CONTRIBUTING.md](CONTRIBUTING.md).
- **Security:** Vault details and vulnerability reporting are in [SECURITY.md](SECURITY.md).

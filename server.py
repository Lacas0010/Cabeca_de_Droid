import asyncio
import os
import threading
import time

from fastapi import FastAPI, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles

# Core modules
from core.config import get_resource_path, get_data_path, seed_bundled_resources, get_cookies, get_config, parse_cookie_string
from core.static_cache import inject_app_js_cache_busters, inject_index_cache_busters
from core.security import (
    create_session,
    is_valid_session,
    active_sessions,
    security_guard_middleware,
    add_no_cache_header,
)

# Services and logic
import database
import security_vault
from notifications import notifier
from static_data_manager import static_data_manager
from services.media_service import get_raw_url, download_element_icons, download_hsr_eidolon_shards, ELEMENT_ICONS_MAP
from services.translation_service import traduzir_item
from services.sync_service import (
    sync_status,
    log_game,
    bundle_guides,
    _bg_sync_thread,
    start_auto_sync_scheduler,
)
from services.backup_service import start_backup_scheduler
from services.checkin_service import (
    perform_auto_checkin,
    fetch_realtime_notes,
    start_checkin_scheduler,
    start_energy_watchdog_scheduler,
)
from services.promo_codes_service import (
    perform_auto_promo_code_redeem,
    redeem_promo_codes_for_game,
    start_auto_code_redeemer,
)
from services.roster_service import (
    parse_roster_md_fallback,
    get_roster,
    get_character_build_detail,
    parse_character_build_data,
    parse_meta_target,
    get_overview,
    get_account_audit,
)
from services.endgame_service import get_endgame
from services.gacha_service import (
    KNOWN_4STAR_NAMES,
    is_4star_char,
    make_prydwen_slug,
    make_fallback_urls,
    get_gacha_characters,
)
from services.roast_service import generate_account_roast_stream

# Schemas for backward compatibility
from schemas import (
    SyncRequest,
    ConfigSaveRequest,
    NotificationTestRequest,
    MaterialsCalculateRequest,
    StaticDataSyncRequest,
    FarmOrderToggleRequest,
    FarmOrderSendNotificationRequest,
    GachaRequest,
    GachaForecastRequest,
    GachaGoalSaveRequest,
    StrategyAskAIRequest,
    RedeemCodeRequest,
    BreakpointRequest,
    ManualCookieRequest,
    PinSetRequest,
    PinVerifyRequest,
    PinDisableRequest,
    LanToggleRequest,
)

# Routers
from routers import all_routers
import meta_comparator

# Proxies retrocompatíveis para funções e dicionários legados
HOYOLAB_ID_TO_CANONICAL = meta_comparator.get_hoyolab_mappings()
CHAR_GUIDE_ALIASES = meta_comparator.get_character_aliases()
CHARACTER_SPECIFIC_BENCHMARKS = meta_comparator.get_character_benchmarks()
STAT_EN_TO_PT = meta_comparator.get_stat_mappings()

normalize_slug_text = meta_comparator.normalize_slug_text
resolve_character_canonical_slug = meta_comparator.resolve_character_canonical_slug
find_best_guide_file = meta_comparator.find_best_guide_file
clean_meta_item_name = meta_comparator.clean_meta_item_name
get_section_lines_from_md = meta_comparator.get_section_lines_from_md
derive_dynamic_benchmarks = meta_comparator.derive_dynamic_benchmarks

# ==============================================================================
# FASTAPI APPLICATION ORCHESTRATION & LIFECYCLE
# ==============================================================================

app = FastAPI(
    title="Cabeça de Droid API",
    version="5.1",
    description="Assistente local completo para jogos da HoYoverse (Genshin Impact, Honkai: Star Rail e Zenless Zone Zero)",
)


# Inicialização de banco de dados e migração transparente de cofre seguro
@app.on_event("startup")
def startup_event():
    database.init_db()
    security_vault.load_secure_cookies()
    security_vault.purge_legacy_config()


# Agendadores em segundo plano
@app.on_event("startup")
def startup_schedulers():
    start_backup_scheduler()
    start_checkin_scheduler()
    start_auto_sync_scheduler()
    start_energy_watchdog_scheduler()
    start_auto_code_redeemer()


@app.on_event("startup")
def startup_asset_downloads():
    """Baixa ícones que faltam só com o servidor no ar; importar o módulo não abre rede."""
    threading.Thread(target=download_element_icons, daemon=True).start()
    threading.Thread(target=download_hsr_eidolon_shards, daemon=True).start()


@app.on_event("startup")
def startup_static_data_sync_scheduler():
    def static_sync_loop():
        time.sleep(5)
        try:
            from build_calculator import generate_meta_json_from_markdown
            from services.roster_service import invalidate_roster_cache

            results = static_data_manager.sync_upstream_data()
            database.save_static_data_manifests(results)
            for g in ("hsr", "genshin", "zzz"):
                if os.path.exists(f"{g}/guias"):
                    try:
                        generate_meta_json_from_markdown(g)
                    except Exception as meta_err:
                        print(f"[STATIC-DATA] meta_data_{g}.json não foi regenerado: {meta_err}")
            invalidate_roster_cache()
            print("[STATIC-DATA] Dados locais carregados.")
        except Exception as s_err:
            print(f"[STATIC-DATA] Erro ao inicializar: {s_err}")

        while True:
            time.sleep(86400)
            try:
                from build_calculator import generate_meta_json_from_markdown
                from services.roster_service import invalidate_roster_cache

                results = static_data_manager.sync_upstream_data()
                database.save_static_data_manifests(results)
                for g in ("hsr", "genshin", "zzz"):
                    if os.path.exists(f"{g}/guias"):
                        try:
                            generate_meta_json_from_markdown(g)
                        except Exception as meta_err:
                            print(f"[STATIC-DATA] meta_data_{g}.json não foi regenerado: {meta_err}")
                invalidate_roster_cache()
            except Exception as loop_err:
                print(f"[STATIC-DATA] Erro no loop diário de sincronização estática: {loop_err}")

    threading.Thread(target=static_sync_loop, daemon=True).start()


# Middlewares
async def request_latency_tracker_middleware(request: Request, call_next):
    """Mede a latência de processamento das requisições, adiciona X-Process-Time e alerta rotas lentas (>500ms)."""
    start_time = time.perf_counter()
    response = await call_next(request)
    process_time_ms = (time.perf_counter() - start_time) * 1000.0
    response.headers["X-Process-Time"] = f"{process_time_ms:.2f}ms"

    path = request.url.path
    if process_time_ms > 500.0 and not path.startswith(("/api/sync/stream", "/api/proxy_image")):
        print(f"[PERF-WARN] Rota lenta detectada: {request.method} {path} finalizada em {process_time_ms:.2f}ms")

    return response


# Nível 9 (padrão) gasta várias vezes mais CPU por quase o mesmo tamanho
app.add_middleware(GZipMiddleware, minimum_size=1000, compresslevel=4)
app.middleware("http")(add_no_cache_header)
app.middleware("http")(security_guard_middleware)
app.middleware("http")(request_latency_tracker_middleware)

for router in all_routers:
    app.include_router(router)

# Copia assets/manifestos empacotados para o diretório gravável
seed_bundled_resources()

static_dir = get_resource_path("static")
assets_dir = get_data_path("assets")

os.makedirs(static_dir, exist_ok=True)
os.makedirs(assets_dir, exist_ok=True)


def _read_static_text(rel_path: str) -> str:
    target = os.path.join(static_dir, *rel_path.split("/"))
    with open(target, "r", encoding="utf-8") as f:
        return f.read()


def _render_index_html() -> str:
    return inject_index_cache_busters(_read_static_text("index.html"), static_dir)


def _render_app_js() -> str:
    return inject_app_js_cache_busters(_read_static_text("js/app.js"), static_dir)


@app.get("/", include_in_schema=False)
@app.get("/index.html", include_in_schema=False)
async def serve_index_with_cache_busters():
    html = await asyncio.to_thread(_render_index_html)
    return HTMLResponse(content=html)


@app.get("/js/app.js", include_in_schema=False)
@app.get("/static/js/app.js", include_in_schema=False)
async def serve_app_js_with_cache_busters():
    js_src = await asyncio.to_thread(_render_app_js)
    return Response(
        content=js_src,
        media_type="application/javascript",
    )


app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")
app.mount("/static", StaticFiles(directory=static_dir), name="static_files")
app.mount("/", StaticFiles(directory=static_dir, html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    import webbrowser

    def open_browser():
        time.sleep(3.5)
        print("[INFO] Abrindo Cabeça de Droid no navegador...")
        webbrowser.open("http://127.0.0.1:8000")

    threading.Thread(target=open_browser, daemon=True).start()
    uvicorn.run("server:app", host="127.0.0.1", port=8000, reload=False)

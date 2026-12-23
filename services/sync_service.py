import os
import asyncio
import datetime
import threading
import time
import traceback
from collections import deque
from typing import Dict, Any, Optional

import database
import security_vault
from core.atomic_io import atomic_write_text
from core.config import get_cookies, get_config
from log_sanitizer import sanitize_log
from notifications import notifier
from extractor import MultiGameExtractor
from scrapers import (
    PrydwenScraper,
    PrydwenZZZScraper,
    PrydwenGenshinScraper,
    PrydwenMetaScraper,
)

# Estado global para progresso da sincronização
MAX_SYNC_LOG_LINES = 500


def new_sync_status(running: bool = False, message: str = "Aguardando...") -> Dict[str, Any]:
    return {
        "running": running,
        "progress": 0.0,
        "message": message,
        "result": None,
        "logs": deque(maxlen=MAX_SYNC_LOG_LINES),
    }


def sync_result(done: list, failed: list, incomplete: list) -> str:
    """SUCCESS se tudo gravou, ERROR se nenhuma etapa terminou, PARTIAL no meio-termo."""
    if not failed and not incomplete:
        return "SUCCESS"
    return "PARTIAL" if done or incomplete else "ERROR"


sync_status: Dict[str, Dict[str, Any]] = {game: new_sync_status() for game in ("zzz", "genshin", "hsr")}
_SYNC_LOCKS: Dict[str, threading.Lock] = {game: threading.Lock() for game in sync_status}


def is_sync_running(game_id: str) -> bool:
    return bool(sync_status[game_id]["running"]) or _SYNC_LOCKS[game_id].locked()


def log_game(game_id: str, msg: str, level: str = "INFO", progresso: Optional[float] = None) -> None:
    timestamp = datetime.datetime.now().strftime("%H:%M:%S")
    clean_msg = sanitize_log(msg)
    formatted_msg = f"[{timestamp}] [{level}] {clean_msg}"
    print(formatted_msg)

    status = sync_status[game_id]
    status["logs"].append(formatted_msg)
    status["message"] = f"{level == 'ERROR' and ' ' or ''}{clean_msg}"
    if progresso is not None:
        status["progress"] = progresso


def bundle_guides(guides_dir: str, output_file: str, game_name: str) -> None:
    """Consolida arquivos Markdown individuais em um único arquivo consolidado."""
    if not os.path.exists(guides_dir):
        return

    files = [f for f in os.listdir(guides_dir) if f.endswith(".md")]
    if not files:
        return
    files.sort()

    lines = [f"# Biblioteca Consolidada de Guias - {game_name}\n"]
    for file in files:
        filepath = os.path.join(guides_dir, file)
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read()
                lines.append(f"## Personagem: {file[:-3]}")
                lines.append(content)
                lines.append("\n---\n")
        except Exception as e:
            print(f"Erro ao ler {file} para consolidação: {e}")

    atomic_write_text(output_file, "\n".join(lines))


def _bg_sync_thread(game_id: str, run_roster: bool, run_guides: bool, run_meta: bool) -> bool:
    """Sincroniza um jogo. Retorna False, sem mexer no status, se já houver outro sync dele em andamento."""
    game_id = game_id.lower()
    if not _SYNC_LOCKS[game_id].acquire(blocking=False):
        print(f"[SYNC] {game_id.upper()} já está sincronizando; pedido ignorado.")
        return False
    try:
        sync_status[game_id] = new_sync_status(running=True, message="Inicializando...")
        _run_sync(game_id, run_roster, run_guides, run_meta)
        return True
    finally:
        _SYNC_LOCKS[game_id].release()


def _run_sync(game_id: str, run_roster: bool, run_guides: bool, run_meta: bool) -> None:
    log_game(game_id, f"Iniciando sincronização de {game_id.upper()}...", "INFO", progresso=0.01)
    status = sync_status[game_id]
    status["running"] = True
    done: list = []
    failed: list = []
    incomplete: list = []

    def finish_step(label: str, error: Optional[Exception] = None) -> None:
        if error is None:
            done.append(label)
            return
        traceback.print_exception(error)
        failed.append(label)
        log_game(game_id, f"Falha em {label}: {error}", "ERROR")

    def finish_guides(total: int, errors: int) -> None:
        if total == 0:
            raise RuntimeError("a fonte devolveu uma lista de personagens vazia")
        if errors == total:
            raise RuntimeError(f"nenhum dos {total} guias foi baixado")
        # Páginas isoladas quebram com frequência; metade delas já indica mudança no site
        if errors * 2 >= total:
            incomplete.append("guias")
        finish_step("guias")

    try:
        # 0. ATUALIZAÇÃO AUTOMÁTICA UPSTREAM (Datamines & Manifestos Públicos)
        try:
            from static_data_manager import static_data_manager

            log_game(
                game_id,
                f"Verificando atualizações de manifestos upstream ({game_id.upper()})...",
                "INFO",
                progresso=0.03,
            )
            up_res = static_data_manager.sync_upstream_data(game_id)
            g_info = up_res.get(game_id, {})
            log_game(
                game_id,
                f"Catálogo atualizado: {g_info.get('character_count', 0)} entidades ({g_info.get('source', 'Local')})",
                "INFO",
                progresso=0.05,
            )
        except Exception as up_err:
            log_game(game_id, f"Aviso na sincronização upstream: {up_err}", "WARN")

        # 1. EXTRAÇÃO DE ROSTER
        if run_roster:
            cookies = get_cookies()
            if not cookies:
                log_game(
                    game_id,
                    "Cookies da HoYoLAB ausentes em cookies.json. Configure-os na aba Configurações.",
                    "ERROR",
                    progresso=0.0,
                )
                status["result"] = "ERROR"
                return

            log_game(game_id, "Conectando à API HoYoLAB para extrair Roster...", "INFO", progresso=0.08)
            try:
                extractor = MultiGameExtractor(cookies)
                # Esta função roda em thread própria, sem event loop ativo
                filename = asyncio.run(extractor.extrair_jogo(game_id))
                log_game(game_id, f"Roster salvo em {filename}.", "SUCCESS", progresso=0.25)

                if extractor.warnings:
                    incomplete.append("roster")
                    log_game(game_id, f"Roster incompleto: {'; '.join(extractor.warnings)}", "WARN")

                roster_data = database.get_roster_data(game_id, extractor.uid)
                if roster_data:
                    database.save_account_snapshot(uid=extractor.uid, game_id=game_id, roster_data=roster_data)
                    log_game(game_id, "Snapshot de evolução da conta registrado no histórico!", "INFO", progresso=0.26)
                finish_step("roster")
            except Exception as roster_err:
                finish_step("roster", roster_err)

        # 2. EXTRAÇÃO DE GUIAS
        if run_guides:
            log_game(game_id, "Iniciando busca de guias no meta-hub...", "INFO", progresso=0.28)
            if game_id == "hsr":
                try:
                    log_game(game_id, "Buscando personagens HSR...", "INFO", progresso=0.30)
                    scraper = PrydwenScraper()
                    chars = scraper.get_character_list()
                    log_game(
                        game_id, f"Encontrados {len(chars)} personagens. Baixando guias...", "INFO", progresso=0.32
                    )
                    total_chars = len(chars)
                    guide_errors = 0
                    for idx, c in enumerate(chars, 1):
                        p_val = 0.32 + 0.50 * (idx / total_chars if total_chars > 0 else 1.0)
                        log_game(
                            game_id, f"({idx}/{total_chars}) Coletando guia de {c['name']}...", "INFO", progresso=p_val
                        )
                        try:
                            data = scraper.scrape_character_guide(c["name"], c["url"])
                            scraper.save_to_markdown(c["name"], data)
                        except Exception as child_err:
                            guide_errors += 1
                            log_game(game_id, f"Aviso no guia de {c['name']}: {child_err}", "WARN", progresso=p_val)
                    log_game(game_id, "Guias de HSR baixados.", "SUCCESS", progresso=0.82)
                    log_game(game_id, "Consolidando biblioteca de guias de HSR...", "INFO", progresso=0.84)
                    bundle_guides("hsr/guias", "hsr/todos_os_guias_hsr.md", "Honkai: Star Rail")
                    finish_guides(total_chars, guide_errors)
                except Exception as scraper_err:
                    finish_step("guias", scraper_err)

            elif game_id == "zzz":
                try:
                    log_game(game_id, "Buscando agentes ZZZ...", "INFO", progresso=0.30)
                    scraper_zzz = PrydwenZZZScraper()
                    agents = scraper_zzz.get_agent_list()
                    log_game(game_id, f"Encontrados {len(agents)} agentes. Baixando guias...", "INFO", progresso=0.32)
                    total_agents = len(agents)
                    guide_errors = 0
                    for idx, a in enumerate(agents, 1):
                        p_val = 0.32 + 0.50 * (idx / total_agents if total_agents > 0 else 1.0)
                        log_game(
                            game_id, f"({idx}/{total_agents}) Coletando guia de {a['name']}...", "INFO", progresso=p_val
                        )
                        try:
                            data = scraper_zzz.scrape_agent_guide(a["name"], a["url"])
                            scraper_zzz.save_to_markdown(a["name"], data)
                        except Exception as child_err:
                            guide_errors += 1
                            log_game(game_id, f"Aviso no guia de {a['name']}: {child_err}", "WARN", progresso=p_val)
                    log_game(game_id, "Guias de ZZZ baixados.", "SUCCESS", progresso=0.82)
                    log_game(game_id, "Consolidando biblioteca de guias de ZZZ...", "INFO", progresso=0.84)
                    bundle_guides("zzz/guias", "zzz/todos_os_guias_zzz.md", "Zenless Zone Zero")
                    finish_guides(total_agents, guide_errors)
                except Exception as scraper_err:
                    finish_step("guias", scraper_err)

            elif game_id == "genshin":
                try:
                    log_game(game_id, "Buscando personagens Genshin Impact no Prydwen...", "INFO", progresso=0.30)
                    scraper_genshin = PrydwenGenshinScraper()
                    chars = scraper_genshin.get_character_list()
                    log_game(
                        game_id, f"Encontrados {len(chars)} personagens. Baixando guias...", "INFO", progresso=0.32
                    )
                    total_chars = len(chars)
                    guide_errors = 0
                    for idx, c in enumerate(chars, 1):
                        p_val = 0.32 + 0.50 * (idx / total_chars if total_chars > 0 else 1.0)
                        log_game(
                            game_id, f"({idx}/{total_chars}) Coletando guia de {c['name']}...", "INFO", progresso=p_val
                        )
                        try:
                            data = scraper_genshin.scrape_character_guide(c["name"], c["url"])
                            scraper_genshin.save_to_markdown(c["name"], data)
                        except Exception as child_err:
                            guide_errors += 1
                            log_game(game_id, f"Aviso no guia de {c['name']}: {child_err}", "WARN", progresso=p_val)
                    log_game(game_id, "Guias de Genshin baixados.", "SUCCESS", progresso=0.82)
                    log_game(game_id, "Consolidando biblioteca de guias de Genshin...", "INFO", progresso=0.84)
                    bundle_guides("genshin/guias", "genshin/todos_os_guias_genshin.md", "Genshin Impact")
                    finish_guides(total_chars, guide_errors)
                except Exception as scraper_err:
                    finish_step("guias", scraper_err)

        # 2.5 VERIFICAÇÃO AUTOMÁTICA DE GUIAS DAY-1 PARA PERSONAGENS DO ROSTER
        try:
            roster_data = database.get_roster_data(game_id)
            if roster_data:
                from services.ai_build_generator import AIBuildGenerator

                for r_char in roster_data:
                    c_name = r_char.get("name", "")
                    c_elem = r_char.get("element", "")
                    if c_name:
                        AIBuildGenerator.get_or_generate_guide(game_id, c_name, c_elem)
        except Exception as auto_guide_err:
            print(f"[AUTO-GUIDE] Aviso na verificação de guias Day-1: {auto_guide_err}")

        # 3. EXTRAÇÃO DE META E ENDGAME
        if run_meta:
            log_game(game_id, "Iniciando sincronização do meta...", "INFO", progresso=0.86)
            if game_id == "hsr":
                try:
                    log_game(game_id, "Coletando Tier Lists HSR do Prydwen...", "INFO", progresso=0.88)
                    scraper_m = PrydwenMetaScraper()
                    data = scraper_m.scrape_tier_list()
                    filepath_tier = scraper_m.save_meta_markdown(data, "hsr/meta_e_tierlists_atual.md")

                    log_game(game_id, "Coletando estatísticas de endgame HSR...", "INFO", progresso=0.92)
                    reports = scraper_m.scrape_endgame_reports()
                    filepath_endgame = scraper_m.save_endgame_markdown(reports, "hsr/meta_endgame_report.md")

                    # Consolidado
                    consolidated_path = "hsr/meta_endgame_hsr.md"
                    parts = []
                    for part_path in (filepath_tier, filepath_endgame):
                        if os.path.exists(part_path):
                            with open(part_path, "r", encoding="utf-8") as part_f:
                                parts.append(part_f.read())
                    atomic_write_text(consolidated_path, "\n\n---\n\n".join(parts))
                    log_game(game_id, "Meta de HSR consolidado.", "SUCCESS", progresso=0.98)
                    finish_step("meta")
                except Exception as meta_err:
                    finish_step("meta", meta_err)
            elif game_id == "zzz":
                try:
                    log_game(
                        game_id, "Coletando meta, tier list e relatórios de endgame do ZZZ...", "INFO", progresso=0.90
                    )
                    scraper_zzz_meta = PrydwenZZZScraper()
                    scraper_zzz_meta.save_meta_to_markdown()
                    log_game(game_id, "Meta de ZZZ salvo.", "SUCCESS", progresso=0.98)
                    finish_step("meta")
                except Exception as meta_err:
                    finish_step("meta", meta_err)
            elif game_id == "genshin":
                try:
                    log_game(game_id, "Coletando meta e Tier List de Genshin do Prydwen...", "INFO", progresso=0.90)
                    scraper_genshin_meta = PrydwenGenshinScraper()
                    scraper_genshin_meta.save_meta_to_markdown()
                    log_game(game_id, "Meta de Genshin salvo.", "SUCCESS", progresso=0.98)
                    finish_step("meta")
                except Exception as meta_err:
                    finish_step("meta", meta_err)

        # Regenera a base estruturada meta_data_{game_id}.json com os guias recém-baixados
        try:
            from build_calculator import generate_meta_json_from_markdown

            generate_meta_json_from_markdown(game_id)
            log_game(
                game_id,
                f"Metadados meta_data_{game_id}.json atualizados.",
                "INFO",
                progresso=0.99,
            )
        except Exception as json_err:
            log_game(game_id, f"Aviso ao atualizar cache JSON de metadados: {json_err}", "WARN")

        # Atualiza o catálogo de arquétipos de endgame do Team Matcher
        try:
            from services.team_matcher_service import load_team_archetypes

            load_team_archetypes(game_id, force_reload=True)
            log_game(
                game_id,
                f"Arquétipos de endgame ({game_id.upper()}) sincronizados.",
                "INFO",
                progresso=0.99,
            )
        except Exception as arch_err:
            log_game(game_id, f"Aviso ao atualizar arquétipos de endgame: {arch_err}", "WARN")

        # Atualiza os banners atuais e imagens oficiais de gacha
        try:
            PrydwenScraper().get_current_banners(game_id)
            log_game(
                game_id,
                f"Banners atuais ({game_id.upper()}) sincronizados.",
                "INFO",
                progresso=0.99,
            )
        except Exception as banner_err:
            log_game(game_id, f"Aviso ao sincronizar banners atuais: {banner_err}", "WARN")

        # Atualiza incrementalmente os efeitos de armas e conjuntos em static_data/
        try:
            from scrapers.equipment_effects_scraper import sync_equipment_effects

            sync_equipment_effects([game_id], force=False)
            log_game(
                game_id,
                f"Catálogo de armas e conjuntos ({game_id.upper()}) sincronizado.",
                "INFO",
                progresso=0.99,
            )
        except Exception as eq_err:
            log_game(game_id, f"Aviso ao sincronizar efeitos de equipamentos: {eq_err}", "WARN")

        # Atualiza catálogo dinâmico de itens pulláveis (3★/4★/5★ e Bangboos)
        try:
            from scrapers.gacha_catalog_scraper import sync_gacha_catalogs

            sync_gacha_catalogs([game_id], force=False)
            log_game(
                game_id,
                f"Catálogo de gacha ({game_id.upper()}) sincronizado.",
                "INFO",
                progresso=0.99,
            )
        except Exception as cat_err:
            log_game(game_id, f"Aviso ao sincronizar catálogo de gacha: {cat_err}", "WARN")

        # Invalida os caches em memória de Roster e Endgame para refletir a sincronização imediatamente
        try:
            from services.roster_service import invalidate_roster_cache
            from services.endgame_service import invalidate_endgame_cache

            invalidate_roster_cache(game_id)
            invalidate_endgame_cache(game_id)
        except Exception as cache_err:
            log_game(game_id, f"Aviso ao invalidar cache em memória: {cache_err}", "WARN")

        status["result"] = sync_result(done, failed, incomplete)
        if status["result"] == "SUCCESS":
            log_game(game_id, "Sincronização concluída.", "SUCCESS", progresso=1.0)
        else:
            problems = "; ".join(
                [f"{label} falhou" for label in failed] + [f"{label} incompleto" for label in incomplete]
            )
            prefix = "Sincronização parcial" if status["result"] == "PARTIAL" else "Sincronização falhou"
            log_game(game_id, f"{prefix}: {problems}.", status["result"], progresso=1.0)
    except Exception as general_err:
        status["result"] = "ERROR"
        log_game(game_id, f"Erro crítico na sincronização: {general_err}", "ERROR", progresso=0.0)
    finally:
        try:
            result = status["result"] or "ERROR"
            database.record_sync_run(game_id, result, "" if result == "SUCCESS" else status["message"])
            dispatch_sync_alerts(get_config())
        except Exception as record_err:
            print(f"[SYNC] Falha ao registrar o resultado de {game_id}: {sanitize_log(str(record_err))}")
        status["running"] = False


def dispatch_sync_alerts(config: Dict[str, Any]) -> None:
    """Avisa sobre falhas de sync ainda não notificadas. No horário de silêncio, o aviso fica para depois."""
    if not config.get("notifications_enabled") or notifier.is_in_quiet_hours(config):
        return
    for game_id, run in database.get_sync_runs().items():
        if run["alert_pending"]:
            notifier.notify_sync_problem(game_id, run, config)
            database.clear_sync_alert(game_id)


def _parse_schedule_time(raw: Any) -> datetime.time:
    try:
        return datetime.datetime.strptime(str(raw).strip(), "%H:%M").time()
    except ValueError:
        return datetime.time(4, 0)


def is_auto_sync_due(config: Dict[str, Any], now: datetime.datetime) -> bool:
    """True se o horário programado de hoje já passou e o sync ainda não rodou hoje."""
    if not config.get("auto_sync_enabled", True):
        return False
    if config.get("last_auto_sync_date", "") == now.strftime("%Y-%m-%d"):
        return False
    return now.time() >= _parse_schedule_time(config.get("auto_sync_time", "04:00"))


def run_auto_sync(config: Dict[str, Any], now: datetime.datetime) -> bool:
    """Sincroniza os três jogos e grava a data no cofre. Retorna False se não houver cookies."""
    if not get_cookies():
        return False
    for game_id in ("hsr", "genshin", "zzz"):
        try:
            print(f"[AUTO-SYNC] Sincronizando {game_id.upper()} em segundo plano...")
            _bg_sync_thread(
                game_id,
                run_roster=config.get("auto_sync_roster", True),
                run_guides=config.get("auto_sync_guides", True),
                run_meta=False,
            )
        except Exception as game_err:
            print(f"[AUTO-SYNC] Erro ao sincronizar {game_id}: {game_err}")
    security_vault.update_secure_config({"last_auto_sync_date": now.strftime("%Y-%m-%d")})
    return True


def start_auto_sync_scheduler() -> None:
    """Inicia thread do agendador automático de sincronização diária."""

    def auto_sync_loop():
        # Aguarda 15 segundos antes da primeira verificação
        time.sleep(15)
        # Datas em memória: sem elas, um cofre ilegível repetiria o sync a cada volta do loop
        done_date = warned_date = ""
        while True:
            try:
                now = datetime.datetime.now()
                today = now.strftime("%Y-%m-%d")
                config = get_config()
                if done_date != today and is_auto_sync_due(config, now):
                    if get_cookies():
                        done_date = today
                        print("[AUTO-SYNC] Iniciando a sincronização diária.")
                        run_auto_sync(config, now)
                        print(f"[AUTO-SYNC] Sincronização diária de {today} finalizada.")
                    elif warned_date != today:
                        warned_date = today
                        print("[AUTO-SYNC] Cookies HoYoLAB não configurados. Sincronização automática em espera.")
            except Exception as sched_err:
                print(f"[AUTO-SYNC] Erro no loop do agendador: {sched_err}")

            time.sleep(30)

    threading.Thread(target=auto_sync_loop, daemon=True).start()

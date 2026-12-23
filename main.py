import os
import sys
import time
import socket
import argparse
import threading
import subprocess
import webbrowser
import uvicorn

from core.network import resolve_bind_hosts
from core.paths import get_data_dir, is_frozen, load_local_env


def configure_runtime_environment() -> None:
    """
    Prepara o ambiente de execução compatível com modo desenvolvimento e executável PyInstaller (--noconsole):
    - Carrega variáveis de ambiente locais opcionais (.env).
    - Redireciona stdout/stderr ausentes (--noconsole) para arquivo de log em %APPDATA%/Cabeca_de_Droid/logs/app.log.
    - Garante diretório de trabalho gravável fora de _MEIPASS quando empacotado.
    """
    load_local_env()
    data_dir = get_data_dir()

    if is_frozen():
        try:
            os.chdir(data_dir)
        except OSError:
            pass

    if sys.stdout is None or sys.stderr is None:
        log_dir = os.path.join(data_dir, "logs")
        os.makedirs(log_dir, exist_ok=True)
        log_path = os.path.join(log_dir, "app.log")
        log_file = open(log_path, "a", encoding="utf-8", buffering=1, errors="replace")
        if sys.stdout is None:
            sys.stdout = log_file
        if sys.stderr is None:
            sys.stderr = log_file


def _find_chromium_exe(pw_path: str) -> bool:
    """Verifica se há pelo menos um executável chrome.exe completo dentro de ms-playwright."""
    if not os.path.isdir(pw_path):
        return False
    for entry in os.listdir(pw_path):
        if entry.startswith("chromium-"):
            candidate = os.path.join(pw_path, entry, "chrome-win64", "chrome.exe")
            if os.path.isfile(candidate):
                return True
    return False


def setup_playwright() -> None:
    """
    Configura PLAYWRIGHT_BROWSERS_PATH para o diretório padrão AppData/Local/ms-playwright no Windows.
    O fallback inteligente em auth.py utiliza Chrome/Edge instalados ou baixa sob demanda se necessário.
    """
    if sys.platform != "win32":
        return

    local_app_data = os.environ.get("LOCALAPPDATA", os.path.expanduser("~\\AppData\\Local"))
    pw_path = os.path.join(local_app_data, "ms-playwright")
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = pw_path

    if not _find_chromium_exe(pw_path):
        def _install_chromium_bg() -> None:
            try:
                from playwright._impl._driver import compute_driver_executable, get_driver_env

                driver_executable, driver_cli = compute_driver_executable()
                env = get_driver_env()
                env["PLAYWRIGHT_BROWSERS_PATH"] = pw_path

                creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
                subprocess.run(
                    [driver_executable, driver_cli, "install", "chromium"],
                    env=env,
                    creationflags=creationflags,
                    check=False,
                )
            except Exception as e:
                print(f"[WARN] Não foi possível verificar/instalar o Chromium do Playwright automaticamente: {e}")

        threading.Thread(target=_install_chromium_bg, daemon=True).start()


configure_runtime_environment()
setup_playwright()

from server import app

_uvicorn_server = None


def get_local_ip() -> str:
    """Obtém o IP local da máquina na rede Wi-Fi/Ethernet."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def find_available_port(host: str = "127.0.0.1", start_port: int = 8000, max_attempts: int = 20) -> int:
    """Encontra uma porta TCP disponível a partir da porta inicial informada."""
    target_hosts = [host]
    if host not in ("127.0.0.1", "0.0.0.0"):
        target_hosts.append("127.0.0.1")

    for port in range(start_port, start_port + max_attempts):
        in_use = False
        # Verifica se já há conexão respondendo na porta
        for check_ip in ("127.0.0.1", "localhost"):
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                    s.settimeout(0.15)
                    if s.connect_ex((check_ip, port)) == 0:
                        in_use = True
                        break
            except Exception:
                pass
        if in_use:
            continue

        # Testa o bind
        can_bind = True
        for h in target_hosts:
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                    s.bind((h, port))
            except OSError:
                can_bind = False
                break
        if can_bind:
            return port

    return start_port


def wait_for_server(port: int, timeout: float = 10.0, host: str = "127.0.0.1") -> bool:
    """Realiza polling ativamente até a API aceitar conexões TCP na porta especificada."""
    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(0.5)
                if s.connect_ex((host, port)) == 0:
                    return True
        except Exception:
            pass
        time.sleep(0.1)
    return False


def parse_args():
    parser = argparse.ArgumentParser(description="Cabeça de Droid - Assistente HoYoLAB")
    parser.add_argument(
        "--host", "-H", type=str, default=None, help="Endereço de escuta; aceita lista (127.0.0.1,100.64.0.1) ou 'tailscale'"
    )
    parser.add_argument("--port", "-p", type=int, default=None, help="Porta TCP do servidor (padrão: 8000)")
    parser.add_argument(
        "--lan",
        "--allow-lan",
        "--tailscale",
        action="store_true",
        help="Permite acesso via rede local (LAN), Tailscale ou VPN",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Não abre a janela do navegador automaticamente (ideal para servidores Linux/VMs)",
    )
    parser.add_argument(
        "--no-tray",
        action="store_true",
        help="Não inicializa o ícone na bandeja do sistema (ideal para servidores ou modo CLI)",
    )
    return parser.parse_args()


def start_server(hosts: list[str], port: int) -> None:
    """Inicia o servidor web FastAPI usando Uvicorn em um ou mais endereços de escuta."""
    global _uvicorn_server
    config = uvicorn.Config(app, host=hosts[0], port=port, log_level="info")
    server = uvicorn.Server(config)
    _uvicorn_server = server
    if len(hosts) == 1:
        server.run()
        return
    sockets = [uvicorn.Config(app, host=h, port=port, log_level="info").bind_socket() for h in hosts]
    server.run(sockets=sockets)


def should_enable_browser_watchdog(should_open_browser: bool) -> bool:
    """Ativa o encerramento automático ao fechar o navegador somente no executável empacotado (releases)."""
    return is_frozen() and bool(should_open_browser)


def main() -> None:
    """
    Ponto de entrada unificado da aplicação.
    Inicializa o servidor FastAPI e abre a interface gráfica no navegador.
    """
    args = parse_args()
    from database import is_lan_access_allowed, set_lan_access

    if args.lan:
        os.environ["ALLOW_LAN"] = "1"
        try:
            set_lan_access(True)
        except Exception:
            pass

    allow_lan = (
        is_lan_access_allowed() or args.lan or os.environ.get("ALLOW_LAN", "").lower() in ("1", "true", "yes", "on")
    )

    # Define o host de binding
    if args.host:
        bind_host = args.host
        if bind_host in ("0.0.0.0", "::"):
            os.environ["ALLOW_LAN"] = "1"
            allow_lan = True
    elif os.environ.get("HOST"):
        bind_host = os.environ["HOST"]
        if bind_host in ("0.0.0.0", "::"):
            os.environ["ALLOW_LAN"] = "1"
            allow_lan = True
    else:
        bind_host = "0.0.0.0" if allow_lan else "127.0.0.1"

    bind_hosts = resolve_bind_hosts(bind_host)
    bind_host = bind_hosts[0]

    # Define a porta
    if args.port:
        port = args.port
    elif os.environ.get("PORT"):
        port = int(os.environ["PORT"])
    else:
        port = find_available_port(bind_host, 8000)

    server_thread = threading.Thread(target=start_server, args=(bind_hosts, port), daemon=True)
    server_thread.start()

    # Aguarda ativamente o servidor responder no socket antes de prosseguir
    ready = wait_for_server(port, host="127.0.0.1" if bind_host in ("0.0.0.0", "::") else bind_host)

    local_ip = get_local_ip()
    url_local = f"http://127.0.0.1:{port}/?v=5.1"
    url_rede = f"http://{local_ip}:{port}/?v=5.1"

    print("[INFO] Iniciando Cabeça de Droid...")
    print(f"[INFO] Servidor em {', '.join(bind_hosts)} porta {port} -> {url_local}")
    if bind_host in ("0.0.0.0", "::"):
        print(f"[SUCCESS] LAN liberada na porta {port} (IP: {local_ip})")
    elif len(bind_hosts) == 1 and bind_host == "127.0.0.1":
        print("[SECURITY] Servidor restrito a 127.0.0.1 (local).")
        print("[TIP] Para liberar LAN, rode: python main.py --lan")

    stop_event = threading.Event()
    tray_manager = None
    if not args.no_tray:
        try:
            from core.tray import SystemTrayManager

            tray_manager = SystemTrayManager(port=port, host=bind_host, on_stop=lambda: stop_event.set())
            tray_manager.start()
        except Exception as tray_err:
            print(f"[INFO] System Tray indisponível: {tray_err}")

    should_open_browser = not args.no_browser and (sys.platform == "win32" or bool(os.environ.get("DISPLAY")))

    from services.browser_lifecycle_service import browser_lifecycle_manager

    browser_lifecycle_manager.configure(
        enabled=should_enable_browser_watchdog(should_open_browser),
        on_shutdown=stop_event.set,
    )

    if ready and should_open_browser:
        try:
            webbrowser.open(url_local)
        except Exception:
            pass

    try:
        while server_thread.is_alive() and not stop_event.is_set():
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n[INFO] Servidor encerrado.")
    finally:
        browser_lifecycle_manager.shutdown()
        if _uvicorn_server is not None:
            _uvicorn_server.should_exit = True
        if tray_manager:
            tray_manager.stop()
        server_thread.join(timeout=3.0)
        if is_frozen():
            os._exit(0)


if __name__ == "__main__":
    main()

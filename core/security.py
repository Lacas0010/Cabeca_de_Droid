import threading
import time
from typing import Dict, Optional
from fastapi import Request
from fastapi.responses import JSONResponse
import security_vault
import database
from core.network import is_same_origin_request


def mask_token(val: str, show_prefix: int = 4, show_suffix: int = 4) -> str:
    """Mascara tokens/chaves sensíveis delegando para o cofre (evita import circular na carga)."""
    return security_vault.mask_secret_string(val, show_prefix=show_prefix, show_suffix=show_suffix)

# Gestão de Sessões Ativas para PIN e Autenticação
active_sessions: Dict[str, float] = {}
_SESSIONS_LOCK = threading.Lock()
_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "::ffff:127.0.0.1", "localhost", "testclient"})
_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
_LAN_PROTECTED_READ_PATHS = frozenset({"/api/config"})
# Toda rota que altera dados pede sessão fora do loopback. Exceções: desbloqueio, sinais de aba
# (só contam no loopback) e cálculos puros, que recebem os dados e devolvem o resultado sem gravar.
_LAN_OPEN_WRITE_PATHS = frozenset(
    {
        "/api/security/pin/verify",
        "/api/system/heartbeat",
        "/api/system/disconnect",
        "/api/materials/calculate",
        "/api/gacha/calculate",
        "/api/gacha/forecast/calculate",
        "/api/gacha/simulate-roadmap",
        "/api/stats/breakpoints",
        "/api/relics/simulate-swap",
        "/api/endgame/hsr/simulate-av",
    }
)
_LAN_OPEN_WRITE_PREFIXES = ("/api/evaluate-stats/",)


def is_loopback_ip(client_ip: Optional[str]) -> bool:
    """Retorna True se o endereço IP pertencer ao loopback local ou TestClient."""
    return (client_ip or "").strip().lower() in _LOOPBACK_HOSTS


def is_loopback_request(request: Request) -> bool:
    """Retorna True se a requisição FastAPI veio do loopback local."""
    client_ip = request.client.host if request.client else "127.0.0.1"
    return is_loopback_ip(client_ip)


def _requires_lan_session(path: str, method: str) -> bool:
    clean = path.rstrip("/") or "/"
    if method.upper() in _SAFE_METHODS:
        return clean in _LAN_PROTECTED_READ_PATHS
    return clean not in _LAN_OPEN_WRITE_PATHS and not clean.startswith(_LAN_OPEN_WRITE_PREFIXES)


def create_session() -> str:
    """Cria e registra um token efêmero de sessão para desbloqueio local."""
    token = security_vault.generate_session_token()
    now = time.time()
    with _SESSIONS_LOCK:
        if len(active_sessions) > 64:
            expired = [k for k, exp in active_sessions.items() if now > exp]
            for k in expired:
                del active_sessions[k]
        active_sessions[token] = now + 86400  # 24 horas de validade
    return token


def revoke_all_sessions() -> None:
    """Derruba todas as sessões (troca ou remoção do PIN)."""
    with _SESSIONS_LOCK:
        active_sessions.clear()


def is_valid_session(token: Optional[str]) -> bool:
    """Verifica a validade do token de sessão ativo."""
    if not token:
        return False
    now = time.time()
    with _SESSIONS_LOCK:
        exp = active_sessions.get(token)
        if exp is None:
            return False
        if now > exp:
            del active_sessions[token]
            return False
        return True


async def security_guard_middleware(request: Request, call_next):
    """Middleware de controle de acesso de rede (LAN), isolamento de rotas e bloqueio por PIN."""
    client_ip = request.client.host if request.client else "127.0.0.1"
    is_loopback = is_loopback_ip(client_ip)
    path = request.url.path

    # 1. Proteção de Rede LAN: rejeita conexões externas se LAN estiver desativada
    if not is_loopback and not database.is_lan_access_allowed():
        return JSONResponse(
            status_code=403,
            content={
                "error": "Acesso de outros dispositivos na rede local (LAN) está desativado nas Configurações do servidor."
            },
        )

    # 2. Rotas que alteram dados só aceitam a própria interface (CSRF e DNS rebinding)
    if request.method.upper() not in _SAFE_METHODS and not is_same_origin_request(
        request.headers.get("origin"), request.headers.get("sec-fetch-site"), request.headers.get("host", "")
    ):
        return JSONResponse(status_code=403, content={"error": "Origem não permitida.", "detail": "Origem não permitida."})

    # 3. Rotas que alteram dados exigem sessão para clientes na LAN
    if not is_loopback and _requires_lan_session(path, request.method):
        token = request.cookies.get("hoyo_session") or request.headers.get("X-Session-Token")
        if not is_valid_session(token):
            has_pin = bool(database.get_security_settings().get("pin_enabled"))
            message = (
                "Digite o PIN para alterar dados a partir deste dispositivo."
                if has_pin
                else "Defina um PIN no computador onde o app roda para liberar alterações por outros dispositivos."
            )
            return JSONResponse(
                status_code=401,
                content={"error": message, "detail": message},
                headers={"X-Pin-Required": "1"} if has_pin else None,
            )

    # 4. Proteção por PIN Local (se habilitado)
    sec_settings = database.get_security_settings()
    if sec_settings.get("pin_enabled"):
        is_public = (
            path == "/"
            or path.startswith("/assets")
            or path.startswith("/static")
            or path in (
                "/api/security/status",
                "/api/security/pin/verify",
                "/api/proxy_image",
                "/api/system/heartbeat",
                "/api/system/disconnect",
            )
            or not path.startswith("/api")
        )
        if not is_public:
            token = request.cookies.get("hoyo_session") or request.headers.get("X-Session-Token")
            if not is_valid_session(token):
                return JSONResponse(
                    status_code=423,
                    content={
                        "error": "Aplicação bloqueada por PIN. Digite seu PIN de acesso para desbloquear.",
                        "locked": True,
                    },
                )

    response = await call_next(request)
    return response


async def add_no_cache_header(request: Request, call_next):
    """Middleware para gerenciar cache HTTP (permite cache em estáticos e protege rotas dinâmicas)."""
    response = await call_next(request)
    path = request.url.path.lower()

    is_static = (
        path.startswith("/assets")
        or path.startswith("/static")
        or path.endswith((".css", ".js", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".ico", ".woff2", ".woff", ".ttf"))
    )
    is_app_entrypoint = path in ("/js/app.js", "/static/js/app.js")
    is_proxy_image = path.startswith("/api/proxy_image")

    if is_proxy_image:
        if "Cache-Control" not in response.headers:
            response.headers["Cache-Control"] = "public, max-age=604800"
        response.headers["CDN-Cache-Control"] = "public, max-age=2592000"
    elif is_static and path != "/" and not path.endswith(".html") and not is_app_entrypoint:
        if "Cache-Control" not in response.headers:
            response.headers["Cache-Control"] = "public, max-age=86400"
            response.headers["CDN-Cache-Control"] = "public, max-age=2592000"
        if "Pragma" in response.headers and "no-store" not in response.headers.get("Cache-Control", ""):
            del response.headers["Pragma"]
        if "Expires" in response.headers and "no-store" not in response.headers.get("Cache-Control", ""):
            del response.headers["Expires"]
    else:
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response

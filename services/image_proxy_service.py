"""Serviço de utilidades de sistema: proxy de imagens anti-SSRF, otimização WebP, ZIP de guias e reset local."""

import hashlib
import io
import ipaddress
import os
import shutil
import socket
import tempfile
import threading
import time
import zipfile
from typing import Callable, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

from fastapi import HTTPException

import database
from core.config import get_data_path

_PROXY_THREAD_LOCAL = threading.local()
MAX_PROXY_IMAGE_BYTES = 15 * 1024 * 1024  # 15 MB

# Origens das imagens que o app realmente usa. Subdomínios entram pelo sufixo com ponto.
ALLOWED_IMAGE_HOSTS = (
    ".hoyoverse.com",
    ".hoyolab.com",
    ".prydwen.gg",
    ".yatta.moe",
    ".jsdelivr.net",
    ".wikia.nocookie.net",
    ".ambr.top",
    "enka.network",
    "genshin.jmp.blue",
    "raw.githubusercontent.com",
)
ALLOWED_IMAGE_WIDTHS = (48, 64, 80, 96, 128, 160, 256, 512, 1024)
ALLOWED_IMAGE_FORMATS = ("webp", "png", "jpeg", "raw")

DEFAULT_IMAGE_CACHE_MAX_MB = 512
_CACHE_PURGE_TARGET = 0.8
_CACHE_TOUCH_SEC = 86400
_CACHE_SUFFIXES = (".bin", ".raw", ".tmp")
_CACHE_LOCK = threading.Lock()
_cache_sizes: Dict[str, int] = {}


def get_proxy_session():
    session = getattr(_PROXY_THREAD_LOCAL, "session", None)
    if session is None:
        try:
            from curl_cffi import requests

            session = requests.Session(impersonate="chrome")
            _PROXY_THREAD_LOCAL.session = session
        except Exception:
            session = None
    return session


def is_blocked_ip(ip_obj: ipaddress._BaseAddress) -> bool:
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def is_allowed_image_host(hostname: str) -> bool:
    clean = (hostname or "").lower().rstrip(".")
    return any(clean.endswith(h) if h.startswith(".") else clean == h for h in ALLOWED_IMAGE_HOSTS)


def normalize_image_request(w: Optional[int], fmt: Optional[str]) -> Tuple[Optional[int], str]:
    """Encaixa largura e formato nas opções fixas, para uma imagem não gerar arquivos sem fim no cache."""
    clean_fmt = (fmt or "raw").lower().strip()
    clean_fmt = {"jpg": "jpeg"}.get(clean_fmt, clean_fmt)
    if clean_fmt not in ALLOWED_IMAGE_FORMATS:
        clean_fmt = "webp"
    if not w or w <= 0:
        return None, clean_fmt
    return next((size for size in ALLOWED_IMAGE_WIDTHS if size >= w), ALLOWED_IMAGE_WIDTHS[-1]), clean_fmt


def image_cache_limit_bytes() -> int:
    """Teto do cache em bytes (IMAGE_CACHE_MAX_MB, padrão 512)."""
    try:
        limit_mb = int(os.environ.get("IMAGE_CACHE_MAX_MB", "") or DEFAULT_IMAGE_CACHE_MAX_MB)
    except ValueError:
        limit_mb = DEFAULT_IMAGE_CACHE_MAX_MB
    return max(1, limit_mb) * 1024 * 1024


def _list_cache_files(cache_dir: str) -> List[Tuple[float, int, str]]:
    files = []
    with os.scandir(cache_dir) as entries:
        for entry in entries:
            if entry.name.endswith(_CACHE_SUFFIXES):
                try:
                    stat = entry.stat()
                except OSError:
                    continue
                files.append((stat.st_mtime, stat.st_size, entry.path))
    return files


def enforce_cache_limit(cache_dir: str, added_bytes: int = 0) -> int:
    """Soma o que entrou e, acima do teto, apaga os arquivos usados há mais tempo. Retorna quantos saíram."""
    limit = image_cache_limit_bytes()
    with _CACHE_LOCK:
        # A pasta só é varrida na primeira gravação do processo e quando o teto estoura
        known = _cache_sizes.get(cache_dir)
        if known is not None:
            _cache_sizes[cache_dir] = known + added_bytes
            if _cache_sizes[cache_dir] <= limit:
                return 0
        files = sorted(_list_cache_files(cache_dir))
        total = sum(size for _, size, _ in files)
        removed = 0
        if total > limit:
            for _, size, path in files:
                if total <= limit * _CACHE_PURGE_TARGET:
                    break
                try:
                    os.remove(path)
                except OSError:
                    continue
                total -= size
                removed += 1
        _cache_sizes[cache_dir] = total
        return removed


def validate_public_image_url(url: str, socket_mod=socket) -> str:
    """Aceita só http/https dos hosts permitidos que não resolvam para rede interna (anti-SSRF)."""
    if not url or not url.startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="URL de imagem inválida.")

    parsed = urlparse(url)
    hostname = (parsed.hostname or "").strip().lower()
    if parsed.scheme not in ("http", "https") or not hostname:
        raise HTTPException(status_code=400, detail="URL de imagem inválida.")

    if not is_allowed_image_host(hostname):
        raise HTTPException(status_code=400, detail="Origem de imagem não permitida.")

    try:
        addr_infos = socket_mod.getaddrinfo(hostname, None)
    except socket.gaierror:
        addr_infos = []

    for info in addr_infos:
        raw_ip = info[4][0].split("%", 1)[0]
        try:
            resolved_ip = ipaddress.ip_address(raw_ip)
        except ValueError:
            continue
        if is_blocked_ip(resolved_ip):
            raise HTTPException(status_code=400, detail="Acesso a IPs privados ou de loopback não é permitido.")

    return url


def atomic_write_cache_file(target_path: str, content: bytes, fallback_dir: Optional[str] = None) -> None:
    """Grava arquivo de cache usando arquivo temporário único no mesmo diretório + os.replace."""
    target_dir = os.path.dirname(target_path) or fallback_dir or get_data_path(os.path.join("assets", "cache", "images"))
    os.makedirs(target_dir, exist_ok=True)
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=target_dir, prefix=".img_", suffix=".tmp", delete=False) as tf:
            tmp_path = tf.name
            tf.write(content)
        os.replace(tmp_path, target_path)
    except Exception:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def detect_image_mime(data: bytes, default: str = "image/png") -> str:
    if not data or len(data) < 4:
        return default
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"GIF87a") or data.startswith(b"GIF89a"):
        return "image/gif"
    if data.startswith(b"RIFF") and len(data) >= 12 and data[8:12] == b"WEBP":
        return "image/webp"
    if b"ftypavif" in data[:24]:
        return "image/avif"
    if data.lstrip().startswith(b"<svg") or (data.lstrip().startswith(b"<?xml") and b"<svg" in data[:250]):
        return "image/svg+xml"
    return default


def optimize_image(content_bytes: bytes, w: Optional[int] = None, fmt: Optional[str] = "webp") -> Tuple[bytes, str]:
    """Redimensiona proporcionalmente e converte imagens para WebP via Pillow."""
    if (
        not content_bytes
        or content_bytes.startswith(b"<svg")
        or b"<svg" in content_bytes[:250]
        or content_bytes.startswith((b"GIF87a", b"GIF89a"))
    ):
        return content_bytes, detect_image_mime(content_bytes)

    clean_fmt = (fmt or "webp").lower().strip()
    if clean_fmt not in ("webp", "png", "jpeg", "jpg"):
        clean_fmt = "webp"

    try:
        from PIL import Image

        with Image.open(io.BytesIO(content_bytes)) as img:
            orig_w, orig_h = img.size
            if w and w > 0 and w < orig_w:
                ratio = w / float(orig_w)
                target_h = max(1, int(orig_h * ratio))
                img = img.resize((w, target_h), Image.Resampling.LANCZOS)

            out = io.BytesIO()
            if clean_fmt == "webp":
                if img.mode not in ("RGB", "RGBA"):
                    img = img.convert("RGBA" if "transparency" in img.info else "RGB")
                img.save(out, format="WEBP", quality=82, method=4)
                return out.getvalue(), "image/webp"
            elif clean_fmt in ("jpeg", "jpg"):
                if img.mode != "RGB":
                    img = img.convert("RGB")
                img.save(out, format="JPEG", quality=85, optimize=True)
                return out.getvalue(), "image/jpeg"
            else:
                img.save(out, format="PNG", optimize=True)
                return out.getvalue(), "image/png"
    except Exception:
        return content_bytes, detect_image_mime(content_bytes)


def read_cached_bytes(path: str) -> Optional[bytes]:
    if os.path.exists(path) and os.path.getsize(path) > 100:
        try:
            with open(path, "rb") as f:
                content = f.read()
            # A data de modificação marca o último uso, e a limpeza apaga o mais antigo primeiro
            if time.time() - os.path.getmtime(path) > _CACHE_TOUCH_SEC:
                os.utime(path)
            return content
        except OSError:
            return None
    return None


def fetch_remote_image_bytes(
    url: str,
    socket_mod=socket,
    session_getter: Callable = get_proxy_session,
) -> bytes:
    referer = "https://act.hoyoverse.com/"
    if "prydwen.gg" in url:
        referer = "https://www.prydwen.gg/"
    elif "zenless" in url:
        referer = "https://zenless-zone-zero.fandom.com/"
    elif "genshin" in url or "gensin" in url:
        referer = "https://genshin-impact.fandom.com/"
    elif "wikia" in url or "fandom" in url:
        referer = "https://honkai-star-rail.fandom.com/"

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
        "Referer": referer,
    }

    from curl_cffi import requests

    session = session_getter() or requests
    last_resp = None

    for attempt in range(3):
        current_url = url
        for _redirect_hop in range(4):
            validate_public_image_url(current_url, socket_mod=socket_mod)
            try:
                resp = session.get(
                    current_url,
                    headers=headers,
                    impersonate="chrome",
                    timeout=20,
                    allow_redirects=False,
                )
            except TypeError:
                resp = session.get(current_url, headers=headers, impersonate="chrome", timeout=20)
            except Exception:
                resp = None
                break

            last_resp = resp
            status_code = getattr(resp, "status_code", 0)
            resp_headers = getattr(resp, "headers", {}) or {}
            if status_code in (301, 302, 303, 307, 308):
                loc = resp_headers.get("Location") or resp_headers.get("location")
                if not loc:
                    break
                current_url = urljoin(current_url, str(loc))
                continue

            final_url = getattr(resp, "url", None)
            if final_url and str(final_url) != current_url:
                validate_public_image_url(str(final_url), socket_mod=socket_mod)

            raw_len = resp_headers.get("Content-Length") or resp_headers.get("content-length")
            if raw_len:
                try:
                    if int(raw_len) > MAX_PROXY_IMAGE_BYTES:
                        raise HTTPException(status_code=413, detail="Imagem excede o tamanho máximo permitido.")
                except ValueError:
                    pass

            if status_code == 200:
                body = getattr(resp, "content", b"") or b""
                if len(body) > MAX_PROXY_IMAGE_BYTES:
                    raise HTTPException(status_code=413, detail="Imagem excede o tamanho máximo permitido.")
                if len(body) > 100:
                    return body
                break

            break

        if attempt < 2:
            time.sleep(0.35 * (attempt + 1))

    status_code = getattr(last_resp, "status_code", 502) if last_resp is not None else 502
    raise HTTPException(status_code=status_code, detail=f"Falha ao obter imagem da origem: {status_code}")


def process_proxy_image(
    url: str,
    w: Optional[int],
    target_fmt: str,
    cache_dir: str,
    socket_mod=socket,
    session_getter: Callable = get_proxy_session,
) -> Tuple[bytes, str, str]:
    """Executa leitura de cache, download, otimização Pillow e escrita atômica."""
    os.makedirs(cache_dir, exist_ok=True)
    w, target_fmt = normalize_image_request(w, target_fmt)
    cache_sig = f"{url}|w={w or 0}|fmt={target_fmt}"
    cache_key = hashlib.sha256(cache_sig.encode("utf-8")).hexdigest()
    cache_path = os.path.join(cache_dir, f"{cache_key}.bin")
    raw_path = os.path.join(cache_dir, f"{hashlib.sha256(url.encode('utf-8')).hexdigest()}.raw")
    if target_fmt == "raw" and not w:
        # Sem conversão, o original baixado já é a resposta: gravar também o .bin dobrava o cache
        cache_path = raw_path

    cached = read_cached_bytes(cache_path)
    if cached is not None:
        return cached, detect_image_mime(cached), "HIT"

    content_bytes = read_cached_bytes(raw_path)
    written = 0

    if content_bytes is None:
        content_bytes = fetch_remote_image_bytes(url, socket_mod=socket_mod, session_getter=session_getter)
        atomic_write_cache_file(raw_path, content_bytes, fallback_dir=cache_dir)
        written += len(content_bytes)

    if target_fmt != "raw" or (w and w > 0):
        content_bytes, content_type = optimize_image(content_bytes, w=w, fmt=target_fmt)
    else:
        content_type = detect_image_mime(content_bytes)

    if cache_path != raw_path:
        atomic_write_cache_file(cache_path, content_bytes, fallback_dir=cache_dir)
        written += len(content_bytes)
    enforce_cache_limit(cache_dir, written)
    return content_bytes, content_type, "MISS"


def build_guides_zip_bytes(target_folders: List[str], data_path_fn: Callable = get_data_path) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for folder in target_folders:
            folder_path = data_path_fn(folder)
            if os.path.exists(folder_path):
                for root, _, files in os.walk(folder_path):
                    for file in files:
                        if file.endswith((".pyc", ".tmp", ".log", ".DS_Store")):
                            continue
                        full_path = os.path.join(root, file)
                        rel_path = os.path.relpath(full_path, start=os.path.dirname(folder_path))
                        zf.write(full_path, arcname=rel_path)
    return buffer.getvalue()


def reset_all_local_data(data_path_fn: Callable = get_data_path, db_mod=database) -> None:
    # O banco vem primeiro: se o backup obrigatório falhar, nada é apagado
    db_mod.reset_database()
    for folder in ("zzz", "hsr", "genshin"):
        folder_path = data_path_fn(folder)
        if os.path.exists(folder_path):
            shutil.rmtree(folder_path, ignore_errors=True)

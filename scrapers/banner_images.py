"""Artes dos banners atuais em assets/banners. O caminho local só é gravado se a imagem está em disco."""

import hashlib
import logging
import os
import re
from typing import Any, Dict, Iterable, Set

from curl_cffi import requests

logger = logging.getLogger(__name__)

_WEB_DIR = "/assets/banners/"
_MIN_BYTES = 16
# Nome gerado aqui: <jogo>_<nome>_<8 hex da URL>.<ext>; outros arquivos da pasta nunca são apagados
_RE_GENERATED = re.compile(r"^(genshin|hsr|zzz)_.+_[0-9a-f]{8}\.(webp|png|jpg|gif)$")
_EXTENSIONS = {"image/png": "png", "image/webp": "webp", "image/jpeg": "jpg", "image/gif": "gif"}


def _local_file(web_path: str) -> str:
    from core.paths import get_data_path

    return get_data_path(os.path.join("assets", "banners", os.path.basename(web_path)))


def local_art_exists(web_path: str) -> bool:
    return bool(web_path) and web_path.startswith(_WEB_DIR) and os.path.isfile(_local_file(web_path))


def previous_art(entry: Dict[str, Any]) -> str:
    """Arte já salva que ainda serve: URL remota, ou arquivo local que não foi gerado por este módulo."""
    current = str((entry or {}).get("banner_image") or "")
    if current.startswith("http"):
        return current
    if local_art_exists(current) and not _RE_GENERATED.match(os.path.basename(current)):
        return current
    remote = str((entry or {}).get("remote_banner_image") or "")
    return remote if remote.startswith("http") else ""


def _download(url: str, stem: str, headers: Dict[str, str]) -> str:
    """Baixa a arte e devolve o caminho web, ou '' quando a resposta não é uma imagem."""
    from core.atomic_io import atomic_write_bytes
    from services.media_service import _detect_valid_image_mime

    digest = hashlib.md5(url.encode("utf-8")).hexdigest()[:8]
    for ext in _EXTENSIONS.values():
        web_path = f"{_WEB_DIR}{stem}_{digest}.{ext}"
        if local_art_exists(web_path):
            return web_path
    try:
        response = requests.get(url, headers=headers, impersonate="chrome", timeout=20)
        content = response.content if response.status_code == 200 else b""
    except Exception as exc:
        logger.warning("[BANNERS] Arte não baixada (%s): %s", stem, exc)
        return ""
    if not isinstance(content, bytes) or len(content) < _MIN_BYTES:
        return ""
    ext = _EXTENSIONS.get(_detect_valid_image_mime(content))
    if not ext:
        return ""
    web_path = f"{_WEB_DIR}{stem}_{digest}.{ext}"
    target = _local_file(web_path)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    atomic_write_bytes(target, content)
    return web_path


def _entries(all_banners: Dict[str, Any], game: str) -> Iterable[Dict[str, Any]]:
    data = all_banners.get(game) or {}
    return [b for key in ("banners", "weapon_banners") for b in data.get(key) or [] if isinstance(b, dict)]


def localize_banner_art(all_banners: Dict[str, Any], games: Iterable[str], headers: Dict[str, str]) -> None:
    """Troca a URL remota pelo arquivo local baixado; sem arquivo, fica a URL remota."""
    for game in games:
        for entry in _entries(all_banners, game):
            image = previous_art(entry)
            if image.startswith("http"):
                stem = f"{game}_{re.sub(r'[^a-z0-9]+', '_', str(entry.get('character_name') or '').lower()).strip('_')}"
                local = _download(image, stem, headers)
                if local:
                    entry["remote_banner_image"] = image
                    image = local
            entry["banner_image"] = image
    _prune({os.path.basename(str(b.get("banner_image") or "")) for g in all_banners for b in _entries(all_banners, g)}, games)


def _prune(in_use: Set[str], games: Iterable[str]) -> None:
    """Remove artes geradas aqui que nenhum banner atual usa."""
    folder = os.path.dirname(_local_file("x"))
    if not os.path.isdir(folder):
        return
    prefixes = tuple(f"{g}_" for g in games)
    for name in os.listdir(folder):
        if name.startswith(prefixes) and _RE_GENERATED.match(name) and name not in in_use:
            try:
                os.remove(os.path.join(folder, name))
            except OSError as exc:
                logger.warning("[BANNERS] Arte antiga não removida (%s): %s", name, exc)

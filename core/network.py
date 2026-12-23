"""Endereços de escuta do servidor e validação de origem das requisições de navegador."""

import ipaddress
import os
import subprocess
import time
from typing import List, Optional
from urllib.parse import urlsplit

LOOPBACK = "127.0.0.1"
TAILSCALE_ALIAS = "tailscale"
_LOCAL_SUFFIXES = (".ts.net", ".local", ".localhost")


def _tailscale_ipv4() -> Optional[str]:
    try:
        result = subprocess.run(["tailscale", "ip", "-4"], capture_output=True, text=True, timeout=5, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    candidate = (result.stdout or "").strip().splitlines()[:1]
    try:
        return str(ipaddress.IPv4Address(candidate[0])) if candidate else None
    except ValueError:
        return None


def resolve_bind_hosts(raw_host: str, wait_sec: float = 60.0) -> List[str]:
    """
    Traduz HOST em endereços de escuta. Aceita lista separada por vírgula e o apelido `tailscale`,
    que vira o IP do Tailscale + loopback (setup do PIN por túnel SSH). Sem Tailscale, só loopback.
    """
    hosts: List[str] = []
    for part in (p.strip() for p in (raw_host or LOOPBACK).split(",")):
        if not part:
            continue
        if part.lower() != TAILSCALE_ALIAS:
            hosts.append(part)
            continue
        hosts.append(LOOPBACK)
        # No boot da VM o tailscaled pode subir depois do serviço
        deadline = time.monotonic() + wait_sec
        address = _tailscale_ipv4()
        while address is None and time.monotonic() < deadline:
            time.sleep(2)
            address = _tailscale_ipv4()
        if address:
            hosts.append(address)
        else:
            print("[SECURITY] IP do Tailscale não encontrado: escutando apenas em 127.0.0.1.")
    return list(dict.fromkeys(hosts)) or [LOOPBACK]


def _split_netloc(netloc: str, scheme: str) -> Optional[tuple]:
    try:
        parts = urlsplit(f"//{netloc}")
        port = parts.port
    except ValueError:
        return None
    if not parts.hostname:
        return None
    return parts.hostname.lower().rstrip("."), port or (443 if scheme == "https" else 80)


def is_trusted_host(hostname: str) -> bool:
    """
    Nomes que um site externo não controla: IP literal, nome sem domínio, sufixos locais e os de
    ALLOWED_HOSTS. Domínio público fora da lista pode ser DNS rebinding.
    """
    clean = (hostname or "").lower().strip("[]").rstrip(".")
    if not clean:
        return False
    try:
        ipaddress.ip_address(clean)
        return True
    except ValueError:
        pass
    allowed = {h.strip().lower() for h in os.environ.get("ALLOWED_HOSTS", "").split(",") if h.strip()}
    return "." not in clean or clean.endswith(_LOCAL_SUFFIXES) or clean in allowed


def is_same_origin_request(origin: Optional[str], sec_fetch_site: Optional[str], host_header: str) -> bool:
    """
    True quando a requisição partiu da própria interface. Clientes fora do navegador (curl, scripts)
    não enviam Origin nem Sec-Fetch-Site e passam aqui; a sessão e o PIN cuidam deles.
    """
    if (sec_fetch_site or "").lower() in ("cross-site", "same-site"):
        return False
    if not origin:
        return True
    parsed = urlsplit(origin)
    if parsed.scheme not in ("http", "https"):
        return False
    source = _split_netloc(parsed.netloc, parsed.scheme)
    target = _split_netloc(host_header, parsed.scheme)
    return source is not None and source == target and is_trusted_host(target[0])

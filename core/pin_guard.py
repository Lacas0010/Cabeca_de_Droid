"""Bloqueio progressivo contra força bruta no PIN."""

import ipaddress
import threading
import time
from typing import Dict, List

FREE_ATTEMPTS = 5
GLOBAL_FREE_ATTEMPTS = 20
BASE_LOCK_SEC = 30
MAX_LOCK_SEC = 3600
FORGET_AFTER_SEC = 86400
_MAX_TRACKED = 1024
_GLOBAL_KEY = "*"


class PinAttemptGuard:
    """
    Conta falhas por endereço e no total. A tentativa é registrada antes da checagem do hash,
    então requisições paralelas não ganham tentativas extras.
    """

    def __init__(self, clock=time.monotonic) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._entries: Dict[str, List[float]] = {}  # chave -> [falhas, bloqueado_até, última]

    @staticmethod
    def _key(client_ip: str) -> str:
        try:
            addr = ipaddress.ip_address((client_ip or "").strip())
        except ValueError:
            return (client_ip or "?").strip().lower()
        if addr.version == 6:
            if addr.ipv4_mapped:
                return str(addr.ipv4_mapped)
            # Um cliente IPv6 costuma controlar o /64 inteiro
            return str(ipaddress.ip_network(f"{addr}/64", strict=False))
        return str(addr)

    def _register(self, key: str, free: int, now: float) -> None:
        entry = self._entries.setdefault(key, [0, 0.0, now])
        entry[0] += 1
        entry[2] = now
        if entry[0] >= free:
            entry[1] = now + min(MAX_LOCK_SEC, BASE_LOCK_SEC * 2 ** min(entry[0] - free, 10))

    def begin_attempt(self, client_ip: str, is_loopback: bool) -> int:
        """Registra a tentativa. Retorna 0 se liberada ou os segundos que faltam para tentar de novo."""
        now = self._clock()
        key = self._key(client_ip)
        with self._lock:
            for stale in [k for k, e in self._entries.items() if now - e[2] > FORGET_AFTER_SEC and now >= e[1]]:
                del self._entries[stale]
            if len(self._entries) >= _MAX_TRACKED and key not in self._entries:
                oldest = min((k for k in self._entries if k != _GLOBAL_KEY), key=lambda k: self._entries[k][2])
                del self._entries[oldest]

            # O teto global não atinge o loopback: atacante remoto não tranca o dono da máquina
            watched = [key] if is_loopback else [key, _GLOBAL_KEY]
            wait = max((self._entries[k][1] - now for k in watched if k in self._entries), default=0.0)
            if wait > 0:
                return int(wait) + 1
            self._register(key, FREE_ATTEMPTS, now)
            if not is_loopback:
                self._register(_GLOBAL_KEY, GLOBAL_FREE_ATTEMPTS, now)
            return 0

    def succeeded(self, client_ip: str, is_loopback: bool) -> None:
        """PIN correto: zera o endereço e devolve a tentativa contada no total."""
        key = self._key(client_ip)
        with self._lock:
            self._entries.pop(key, None)
            total = self._entries.get(_GLOBAL_KEY)
            if total and not is_loopback:
                total[0] = max(0, total[0] - 1)
                if total[0] < GLOBAL_FREE_ATTEMPTS:
                    total[1] = 0.0

    def reset(self) -> None:
        with self._lock:
            self._entries.clear()


pin_guard = PinAttemptGuard()

"""Execução de fluxos async que fazem I/O bloqueante fora do event loop do servidor."""

import asyncio
from typing import Any, Awaitable, Callable


_HEAVY_SIMULATION_LOCK = asyncio.Lock()


async def run_heavy_simulation(fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """Uma simulação de CPU por vez: as demais esperam aqui sem prender threads nem disputar o processador."""
    async with _HEAVY_SIMULATION_LOCK:
        return await asyncio.to_thread(fn, *args, **kwargs)


async def run_off_loop(async_fn: Callable[..., Awaitable[Any]], *args: Any, **kwargs: Any) -> Any:
    """Roda a corrotina em uma thread com loop próprio, para requests, SQLite e notificações não travarem as outras rotas."""
    return await asyncio.to_thread(lambda: asyncio.run(async_fn(*args, **kwargs)))

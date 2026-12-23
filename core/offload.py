"""Execução de fluxos async que fazem I/O bloqueante fora do event loop do servidor."""

import asyncio
from typing import Any, Awaitable, Callable


async def run_off_loop(async_fn: Callable[..., Awaitable[Any]], *args: Any, **kwargs: Any) -> Any:
    """Roda a corrotina em uma thread com loop próprio, para requests, SQLite e notificações não travarem as outras rotas."""
    return await asyncio.to_thread(lambda: asyncio.run(async_fn(*args, **kwargs)))

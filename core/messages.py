"""Mensagens por chave: o backend manda chave + parâmetros e o `i18n.js` monta a frase no idioma ativo."""

from typing import Any, Dict


def msg(key: str, **params: Any) -> Dict[str, Any]:
    """Monta `{key, params}` para `window.tMsg`. Um parâmetro pode ser outra mensagem."""
    return {"key": key, "params": params}

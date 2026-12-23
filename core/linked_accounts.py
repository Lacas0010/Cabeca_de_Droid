"""Escolha da conta vinculada ao HoYoLAB que deve ser usada em cada jogo."""

from typing import Any, Iterable, Optional

GAME_BIZ_PREFIXES = {"genshin": "hk4e", "hsr": "hkrpg", "zzz": "nap"}


class AccountNotLinkedError(ValueError):
    """O UID pedido não pertence ao perfil HoYoLAB dos cookies atuais."""


def game_id_from_biz(game_biz: str) -> Optional[str]:
    for game_id, prefix in GAME_BIZ_PREFIXES.items():
        if str(game_biz or "").startswith(prefix):
            return game_id
    return None


def select_linked_account(accounts: Iterable[Any], game_id: str, uid: Optional[str] = None) -> Optional[Any]:
    """Devolve a conta do jogo a usar, ou None se o perfil não tiver nenhuma.

    `uid` ou a conta marcada como ativa são obrigatórios: se não estiverem vinculados, levanta
    AccountNotLinkedError. Sem conta marcada, vale a conta padrão do app e, por fim, a primeira vinculada.
    """
    import database

    linked = [acc for acc in accounts if game_id_from_biz(acc.game_biz) == game_id]
    if not linked:
        return None
    by_uid = {str(acc.uid): acc for acc in linked}
    required = str(uid).strip() if uid else database.get_selected_uid(game_id)
    if required:
        if required not in by_uid:
            raise AccountNotLinkedError(
                f"A conta ativa de {game_id.upper()} (UID {required}) não está vinculada a este perfil HoYoLAB. "
                "Troque a conta ativa ou atualize os cookies."
            )
        return by_uid[required]
    return by_uid.get(str(database.get_active_uid(game_id)), linked[0])

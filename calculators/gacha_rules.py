"""Regras oficiais por jogo/banner e motor único de pity, 50/50 e estatística de gacha (funções puras)."""

from __future__ import annotations

import re
import unicodedata
from bisect import bisect_right
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Dict, FrozenSet, Iterable, List, Mapping, Optional, Sequence, Set, Tuple, Union

# Banners em que o 5★ disputa a vaga com o pool de derrota
CONTESTED_CATEGORIES = frozenset({"character", "weapon", "collab_character", "collab_weapon"})
CHARACTER_CATEGORIES = frozenset({"character", "collab_character"})
# Filtro agregado, aceito por compatibilidade com links e filtros antigos
COLLAB_FILTER = "collab"
COLLAB_GACHA_TYPES = {"21": "collab_character", "22": "collab_weapon"}

# Capturing Radiance (Genshin 5.0): três 50/50 perdidos em sequência garantem a captura no próximo
CAPTURING_RADIANCE_LOSSES = 3
CAPTURING_RADIANCE_SINCE = "2024-08-28"

GACHA_TYPE_CATEGORIES: Dict[str, Dict[str, str]] = {
    "genshin": {
        "100": "beginner",
        "200": "standard",
        "301": "character",
        "400": "character",
        "302": "weapon",
        "500": "chronicled",
    },
    "hsr": {"1": "standard", "2": "beginner", "11": "character", "12": "weapon", **COLLAB_GACHA_TYPES},
    # 102/103 (2003/3003) são os canais de reprise: o jogo soma o pity com o canal principal
    "zzz": {
        "1": "standard",
        "1001": "standard",
        "2": "character",
        "102": "character",
        "2001": "character",
        "2003": "character",
        "3": "weapon",
        "103": "weapon",
        "3001": "weapon",
        "3003": "weapon",
        "5": "bangboo",
        "5001": "bangboo",
    },
}

_FALLBACK_KEYWORDS: Tuple[Tuple[Tuple[str, ...], str], ...] = (
    (("beginner", "iniciante", "novato", "partida"), "beginner"),
    (("bangboo",), "bangboo"),
    (("chronicled", "crônica", "cronica"), "chronicled"),
    (("char", "personagem", "limitado", "event"), "character"),
    (("weapon", "cone", "arma", "engine", "motor"), "weapon"),
    (("standard", "mochileiro", "padrao", "padrão", "regular"), "standard"),
)


@dataclass(frozen=True)
class BannerRules:
    """Taxas do 5★ e chance de vir o item em destaque quando não há garantido."""

    display_name: str
    base_rate: float
    soft_start: int
    soft_increment: float
    hard_pity: int
    win_rate: Optional[float] = None
    # Itens 5★ em destaque simultâneos; no Genshin a vitória ainda se divide entre duas armas
    featured_count: int = 1

    def five_star_rate(self, pity: int) -> float:
        if pity >= self.hard_pity:
            return 1.0
        if pity < self.soft_start:
            return self.base_rate
        return min(1.0, self.base_rate + (pity - self.soft_start + 1) * self.soft_increment)


# win_rate vem do texto oficial de cada banner:
# - Genshin personagem: 55% consolidado com Capturing Radiance.
# - HSR: a derrota sorteia entre 8 itens, com o destaque incluso (50% + 50%/8 e 75% + 25%/8).
#   Confere com as chances consolidadas oficiais de 1,113% e 1,534%.
# - ZZZ: 50% e 75% exatos (consolidado oficial de 1,067% e 1,600%).
BANNER_RULES: Dict[str, Dict[str, BannerRules]] = {
    "genshin": {
        "character": BannerRules("Banner de Personagem Limitado", 0.006, 74, 0.06, 90, 0.55),
        "weapon": BannerRules("Banner de Armas de Evento", 0.007, 63, 0.07, 80, 0.75, featured_count=2),
        "standard": BannerRules("Banner Padrão / Mochileiro", 0.006, 74, 0.06, 90),
        "beginner": BannerRules("Desejo dos Novatos (Iniciante)", 0.006, 20, 0.0, 20),
        "chronicled": BannerRules("Oração das Crônicas (Regional)", 0.006, 74, 0.06, 90),
    },
    "hsr": {
        "character": BannerRules("Salto Hiperespacial de Personagem", 0.006, 74, 0.06, 90, 0.5625),
        "weapon": BannerRules("Salto de Cones de Luz", 0.008, 65, 0.065, 80, 0.78125),
        "collab_character": BannerRules("Colaboração: Personagem", 0.006, 74, 0.06, 90, 0.5625),
        "collab_weapon": BannerRules("Colaboração: Cone de Luz", 0.008, 65, 0.065, 80, 0.78125),
        "standard": BannerRules("Salto Estelar Padrão", 0.006, 74, 0.06, 90),
        "beginner": BannerRules("Salto de Partida (Iniciante)", 0.006, 50, 0.0, 50),
    },
    "zzz": {
        "character": BannerRules("Canal Exclusivo de Agente", 0.006, 75, 0.06, 90, 0.50),
        "weapon": BannerRules("Canal de Motores-W", 0.010, 65, 0.065, 80, 0.75),
        "bangboo": BannerRules("Canal de Bangboos de Destaque", 0.010, 65, 0.065, 80, 1.0),
        "standard": BannerRules("Canal Estelar Padrão", 0.006, 75, 0.06, 90),
    },
}

_WEAPON_ALIASES = frozenset({"weapon", "light_cone", "w_engine", "arma", "cone"})


def is_weapon_banner(banner_type: str) -> bool:
    return str(banner_type or "").lower().strip() in _WEAPON_ALIASES


def get_banner_rules(game_id: str, category: str = "character") -> BannerRules:
    """Regras do banner; jogo ou categoria desconhecidos caem no banner de personagem."""
    game_rules = BANNER_RULES.get((game_id or "").lower().strip()) or BANNER_RULES["genshin"]
    return game_rules.get((category or "").lower().strip()) or game_rules["character"]


def normalize_item_key(text: Any) -> str:
    """Chave de comparação de nomes: minúscula, sem acento e sem pontuação."""
    decomposed = unicodedata.normalize("NFD", str(text or "").strip().lower())
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", stripped).strip()


def resolve_banner_category(game_id: str, gacha_type: Any, fallback_cat: str = "") -> str:
    """Categoria do banner pelo código oficial; o texto só vale quando o código é desconhecido."""
    game = (game_id or "").lower().strip()
    code = str(gacha_type or "").strip()
    fallback = (fallback_cat or "").lower().strip()

    if game == "hsr" and code in COLLAB_GACHA_TYPES:
        return COLLAB_GACHA_TYPES[code]
    if fallback in ("beginner", "bangboo", "chronicled") or fallback in COLLAB_GACHA_TYPES.values():
        return fallback
    if code in GACHA_TYPE_CATEGORIES.get(game, {}):
        return GACHA_TYPE_CATEGORIES[game][code]
    if "collab" in fallback or "colabora" in fallback:
        return "collab_weapon" if any(k in fallback for k in ("weapon", "cone", "arma")) else "collab_character"
    for known in GACHA_TYPE_CATEGORIES.values():
        if code in known:
            return known[code]
    for keywords, category in _FALLBACK_KEYWORDS:
        if any(k in fallback for k in keywords):
            return category
    return "character"


def expand_category_filter(category: str) -> List[str]:
    """Categorias cobertas por um filtro da API ("collab" abrange personagem e cone)."""
    clean = (category or "").lower().strip()
    return sorted(COLLAB_GACHA_TYPES.values()) if clean == COLLAB_FILTER else [clean]


# ==========================================================================
# POOL DE DERROTA (padrão, customizável e calendário de destaques)
# ==========================================================================

# O histórico usa a hora do servidor da conta e o calendário publica a abertura em UTC+8:
# na América a virada de versão aparece até 13h antes.
_GLOBAL_START_SLACK = timedelta(hours=16)
_LOCAL_START_SLACK = timedelta(hours=2)
_END_SLACK = timedelta(hours=2)


@dataclass(frozen=True)
class FeaturedBanner:
    category: str
    start: datetime
    end: datetime
    keys: FrozenSet[str]


def parse_pull_time(value: Any) -> Optional[datetime]:
    try:
        return datetime.fromisoformat(str(value or "")[:19].replace("/", "-").replace(" ", "T"))
    except ValueError:
        return None


class LossPool:
    """Decide se um 5★ foi derrota no 50/50 (ou 75/25).

    - Item exclusivo de evento só sai quando está em destaque: vitória.
    - Item do pool padrão é derrota, salvo se estava em destaque na data (ex.: Amos' Bow no Genshin).
    - Item do pool customizável (HSR e ZZZ) é derrota quando o calendário cobre a data e não o destaca;
      sem calendário para a data, conta como vitória.
    """

    def __init__(
        self,
        standard: Iterable[str] = (),
        custom: Iterable[str] = (),
        banners: Iterable[FeaturedBanner] = (),
    ) -> None:
        self.standard: FrozenSet[str] = frozenset(k for k in map(normalize_item_key, standard) if k)
        self.custom: FrozenSet[str] = frozenset(k for k in map(normalize_item_key, custom) if k) - self.standard
        self._banners: Dict[str, List[FeaturedBanner]] = {}
        for banner in sorted(banners, key=lambda b: b.start):
            self._banners.setdefault(banner.category, []).append(banner)
        self._starts = {cat: [b.start for b in items] for cat, items in self._banners.items()}

    @classmethod
    def coerce(cls, value: Union["LossPool", Iterable[str], None]) -> "LossPool":
        return value if isinstance(value, cls) else cls(standard=value or ())

    def _active_featured(self, category: str, when: Optional[datetime]) -> Optional[Set[str]]:
        """União dos destaques ativos na data, ou None se o calendário não cobre a data."""
        if when is None or category not in self._banners:
            return None
        last = bisect_right(self._starts[category], when)
        active = [b for b in self._banners[category][:last] if b.end >= when]
        return set().union(*(b.keys for b in active)) if active else None

    def is_loss(self, pull: Mapping[str, Any], category: str) -> bool:
        if category not in CONTESTED_CATEGORIES:
            return False
        keys = {
            normalize_item_key(pull.get("item_name") or pull.get("name")),
            normalize_item_key(pull.get("item_id")),
        } - {""}
        in_standard = bool(keys & self.standard)
        if not in_standard and not keys & self.custom:
            return False
        featured = self._active_featured(category, parse_pull_time(pull.get("time")))
        if featured is None:
            return in_standard
        return not keys & featured


def build_loss_pool(catalog: Mapping[str, Any]) -> LossPool:
    """Monta o pool de derrota a partir do catálogo gerado pelo scraper, resolvendo tudo por ID oficial."""
    keys_by_id: Dict[str, Set[str]] = {}
    standard: Set[str] = {normalize_item_key(n) for n in catalog.get("standard_5stars") or []}
    for entry in (catalog.get("items") or {}).values():
        if not isinstance(entry, dict):
            continue
        names = [entry.get("name_pt"), entry.get("name_en"), *(entry.get("aliases") or [])]
        keys = {normalize_item_key(n) for n in names} - {""}
        item_id = str(entry.get("item_id") or "").strip()
        if item_id:
            keys_by_id.setdefault(item_id, {item_id}).update(keys)
        if entry.get("is_standard"):
            standard |= keys | ({item_id} if item_id else set())

    def _expand(ids: Iterable[Any]) -> Set[str]:
        return set().union(*(keys_by_id.get(str(i), {str(i)}) for i in ids or []))

    banners: List[FeaturedBanner] = []
    for raw in (catalog.get("featured_banners") or {}).values():
        start, keys = parse_pull_time(raw.get("start")), _expand(raw.get("item_ids"))
        if start is None or not keys:
            continue
        slack = _GLOBAL_START_SLACK if raw.get("global_start") else _LOCAL_START_SLACK
        end = parse_pull_time(raw.get("end"))
        banners.append(
            FeaturedBanner(
                category=str(raw.get("category") or ""),
                start=start - slack,
                end=end + _END_SLACK if end else datetime.max,
                keys=frozenset(keys),
            )
        )
    return LossPool(standard=standard, custom=_expand(catalog.get("custom_pool_ids")), banners=banners)


# ==========================================================================
# MOTOR DE PITY
# ==========================================================================


@dataclass(frozen=True)
class TrackedPull:
    """Um tiro com as métricas calculadas na ordem cronológica do banner."""

    pull: Mapping[str, Any]
    category: str
    index: int
    rarity: int
    pity_5: int
    pity_4: int
    outcome: str
    is_up: bool
    radiance_count: int


@dataclass
class BannerTrack:
    """Estado final e estatísticas de um banner."""

    category: str
    pulls: List[TrackedPull] = field(default_factory=list)
    pity_5: int = 0
    pity_4: int = 0
    is_guaranteed: bool = False
    radiance_count: int = 0

    @property
    def five_stars(self) -> List[TrackedPull]:
        return [p for p in self.pulls if p.rarity == 5]

    @property
    def five_pities(self) -> List[int]:
        return [p.pity_5 for p in self.five_stars]

    @property
    def up_pities(self) -> List[int]:
        return [p.pity_5 for p in self.five_stars if p.is_up]

    @property
    def four_pities(self) -> List[int]:
        return [p.pity_4 for p in self.pulls if p.rarity == 4]

    @property
    def coinflips(self) -> List[str]:
        """Disputas em ordem cronológica: 'win', 'capturing_radiance' ou 'loss' (garantido não conta)."""
        if self.category not in CONTESTED_CATEGORIES:
            return []
        return [p.outcome for p in self.five_stars if p.outcome in ("win", "capturing_radiance", "loss")]

    @property
    def wins(self) -> int:
        return sum(1 for o in self.coinflips if o != "loss")

    @property
    def losses(self) -> int:
        return self.coinflips.count("loss")

    @property
    def guaranteed_hits(self) -> int:
        return sum(1 for p in self.five_stars if p.outcome == "guaranteed")

    def count(self, rarity: int) -> int:
        return sum(1 for p in self.pulls if p.rarity == rarity)


def coinflip_win_rate(wins: int, losses: int) -> Optional[float]:
    """Taxa de vitória (%) só sobre disputas reais; None quando ainda não houve disputa."""
    total = wins + losses
    return round(wins / total * 100.0, 1) if total else None


def compute_streaks(outcomes: Sequence[str]) -> Tuple[Optional[str], int, int, int]:
    """(tipo da sequência atual, tamanho atual, maior sequência de vitórias, maior de derrotas)."""
    current: Optional[str] = None
    length = 0
    best = {"win": 0, "loss": 0}
    for outcome in outcomes:
        kind = "loss" if outcome == "loss" else "win"
        length = length + 1 if kind == current else 1
        current = kind
        best[kind] = max(best[kind], length)
    return current, length, best["win"], best["loss"]


def _resolve_five_star(game: str, track: BannerTrack, pull: Mapping[str, Any], pool: LossPool) -> Tuple[str, bool]:
    """Classifica o 5★ e atualiza o garantido e o contador de Capturing Radiance do banner."""
    if track.category == "bangboo":
        return "win", True
    if track.category not in CONTESTED_CATEGORIES:
        return "standard", False

    has_radiance = (
        game == "genshin"
        and track.category == "character"
        and str(pull.get("time") or "") >= CAPTURING_RADIANCE_SINCE
    )
    if pool.is_loss(pull, track.category):
        # Derrota com garantido ativo só acontece com lacuna no histórico; o garantido continua valendo
        track.is_guaranteed = True
        if has_radiance:
            track.radiance_count = min(CAPTURING_RADIANCE_LOSSES, track.radiance_count + 1)
        return "loss", False
    if track.is_guaranteed:
        track.is_guaranteed = False
        return "guaranteed", True
    captured = has_radiance and track.radiance_count >= CAPTURING_RADIANCE_LOSSES
    track.radiance_count = 0
    return ("capturing_radiance" if captured else "win"), True


def track_pulls(
    game_id: str,
    pulls: Iterable[Mapping[str, Any]],
    loss_pool: Union[LossPool, Iterable[str], None] = None,
) -> Dict[str, BannerTrack]:
    """Percorre o histórico já ordenado (time, seq) e calcula pity, garantido e resultado por banner."""
    game = (game_id or "").lower().strip()
    pool = LossPool.coerce(loss_pool)
    tracks: Dict[str, BannerTrack] = {}
    for pull in pulls:
        category = resolve_banner_category(game, pull.get("gacha_type"), str(pull.get("banner_category") or ""))
        track = tracks.setdefault(category, BannerTrack(category=category))
        rarity = int(pull.get("rarity") or 3)
        track.pity_5 += 1
        track.pity_4 += 1
        outcome, is_up = _resolve_five_star(game, track, pull, pool) if rarity == 5 else ("none", False)
        track.pulls.append(
            TrackedPull(
                pull=pull,
                category=category,
                index=len(track.pulls) + 1,
                rarity=rarity,
                pity_5=track.pity_5,
                pity_4=track.pity_4,
                outcome=outcome,
                is_up=is_up,
                radiance_count=track.radiance_count,
            )
        )
        if rarity == 5:
            track.pity_5 = 0
        if rarity >= 4:
            track.pity_4 = 0
    return tracks


# ==========================================================================
# ORDEM DENTRO DO MESMO SEGUNDO
# ==========================================================================

_MAX_SQLITE_INT = 2**63 - 1


def official_sequence(pull_id: Any) -> Optional[int]:
    """Sequência numérica do ID ("..._301_10" -> 10); None para hash ou ID sem número próprio."""
    match = re.search(r"(?:^|_)(\d{1,19})$", str(pull_id or "").strip())
    if not match:
        return None
    value = int(match.group(1))
    return value if value <= _MAX_SQLITE_INT else None


def assign_sequences(pulls: Sequence[Mapping[str, Any]]) -> List[int]:
    """`seq` de cada tiro do lote: número do ID quando existe, senão a posição cronológica no arquivo.

    Exportadores listam do mais novo para o mais antigo ou o contrário; o sentido sai dos horários.
    """
    times = [str(p.get("time") or "") for p in pulls]
    newest_first = bool(times) and times[0] > times[-1]
    size = len(pulls)
    result: List[int] = []
    for position, pull in enumerate(pulls):
        official = official_sequence(pull.get("id"))
        if official is None:
            official = size - position if newest_first else position + 1
        result.append(official)
    return result

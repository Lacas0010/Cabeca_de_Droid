from pydantic import BaseModel, Field
from typing import List, Dict, Optional, Any, Union


class GachaPullItem(BaseModel):
    id: str = Field(description="Identificador único universal da puxada/tiro extraído da API da HoYoverse")
    time: str = Field(description="Data e hora da puxada em formato string 'YYYY-MM-DD HH:MM:SS'")
    name: str = Field(description="Nome do personagem ou cone/arma/w-engine obtido")
    item_type: str = Field(default="character", description="Tipo do item ('character' ou 'weapon')")
    rarity: int = Field(default=3, description="Raridade estelar do item (3, 4 ou 5)")
    gacha_type: str = Field(default="301", description="Código numérico do tipo de banner na API")
    banner_category: str = Field(
        default="character", description="Categoria agregada do banner ('character', 'weapon' ou 'standard')"
    )
    pity: int = Field(default=1, description="Contador de pity calculado no momento em que o item veio")
    is_win_5050: Optional[bool] = Field(default=None, description="Indica se venceu o 50/50 em pulls 5 estrelas")
    icon: Optional[str] = Field(default="", description="URL do ícone oficial ou imagem do item obtido")


class FiveStarRecord(BaseModel):
    name: str = Field(description="Nome do item 5 estrelas obtido")
    rarity: int = Field(default=5, description="Raridade do item (sempre 5)")
    time: str = Field(description="Data e hora do registro")
    pity: int = Field(description="Contagem de pity em que o item 5 estrelas foi dropado")
    is_win_5050: bool = Field(description="Verdadeiro se o item 5 estrelas foi ganho no 50/50")
    is_rate_up: bool = Field(description="Verdadeiro se era o item de destaque (rate-up) do banner")
    banner_category: str = Field(description="Categoria do banner onde ocorreu a obtenção")
    icon: Optional[str] = Field(default="", description="URL do ícone oficial ou imagem do item 5 estrelas")
    item_type: Optional[str] = Field(default="character", description="Tipo do item ('character', 'weapon', 'bangboo')")


class BannerTrackerStats(BaseModel):
    banner_category: str = Field(description="Categoria do banner analisado ('character', 'weapon', 'standard', etc.)")
    display_name: str = Field(description="Nome legível para exibição visual do banner")
    current_pity: int = Field(default=0, description="Pity acumulado desde o último item 5 estrelas")
    is_guaranteed: bool = Field(default=False, description="Indica se o próximo 5 estrelas deste banner é garantido")
    total_pulls: int = Field(default=0, description="Total histórico de puxadas registradas no banner")
    five_stars_count: int = Field(default=0, description="Total de itens 5 estrelas obtidos")
    four_stars_count: int = Field(default=0, description="Total de itens 4 estrelas obtidos")
    three_stars_count: int = Field(default=0, description="Total de itens 3 estrelas obtidos")
    avg_five_star_pity: float = Field(default=0.0, description="Média histórica de pity por item 5 estrelas")
    win_5050_rate: float = Field(default=0.0, description="Taxa de vitórias (%) sobre disputas reais, sem os garantidos")
    recent_five_stars: List[FiveStarRecord] = Field(
        default=[], description="Lista dos últimos itens 5 estrelas obtidos"
    )
    next_soft_pity_in: int = Field(default=0, description="Pulls restantes até atingir a margem de soft pity")
    pulls_to_hard_pity: int = Field(default=90, description="Pulls restantes até o hard pity absoluto (garantia)")
    hard_pity_cap: int = Field(default=90, description="Teto de hard pity do banner")
    soft_pity_start: int = Field(default=74, description="Margem de início do soft pity")


class GachaTrackerOverviewResponse(BaseModel):
    game_id: str = Field(description="Identificador do jogo ('genshin', 'hsr' ou 'zzz')")
    uid: str = Field(description="UID da conta cujos dados de gacha foram calculados")
    character_banner: BannerTrackerStats = Field(
        description="Estatísticas consolidadas do banner promocional de personagens/agentes"
    )
    weapon_banner: BannerTrackerStats = Field(
        description="Estatísticas consolidadas do banner de armas / cones de luz / w-engines"
    )
    standard_banner: BannerTrackerStats = Field(description="Estatísticas consolidadas do banner permanente/mochilão")
    beginner_banner: Optional[BannerTrackerStats] = Field(
        default=None, description="Banner de Iniciante (Genshin e HSR)"
    )
    collab_character_banner: Optional[BannerTrackerStats] = Field(
        default=None, description="Banner de colaboração de personagem (HSR)"
    )
    collab_weapon_banner: Optional[BannerTrackerStats] = Field(
        default=None, description="Banner de colaboração de cone de luz (HSR)"
    )
    bangboo_banner: Optional[BannerTrackerStats] = Field(default=None, description="Banner de Bangboos (ZZZ)")
    chronicled_banner: Optional[BannerTrackerStats] = Field(
        default=None, description="Banner de Crônicas / Regional (Genshin)"
    )
    banners: List[BannerTrackerStats] = Field(
        default_factory=list, description="Lista de todos os banners específicos disponíveis para o jogo"
    )
    total_pulls_all_banners: int = Field(default=0, description="Soma total de tiros em todos os banners monitorados")
    total_five_stars_all_banners: int = Field(default=0, description="Soma total de 5 estrelas obtidos na conta")
    overall_luck_rating: str = Field(
        default="Normal",
        description="Classificação executiva de sorte da conta ('Lendária', 'Sortuda', 'Normal', 'Azarada')",
    )


class GachaHistoryListResponse(BaseModel):
    game_id: str = Field(description="Identificador do jogo")
    uid: str = Field(description="UID da conta")
    total_pulls: int = Field(description="Total de tiros filtrados")
    pulls: List[GachaPullItem] = Field(default_factory=list, description="Lista de puxadas detalhadas")


class ImportGachaRequest(BaseModel):
    raw_data: Optional[Union[Dict[str, Any], List[Any]]] = Field(
        default=None, description="Dump de dados crus ou formato padronizado UIGF/SRGF/Paimon.moe/StarDB/RNG.moe"
    )
    pulls_list: Optional[List[Dict[str, Any]]] = Field(
        default=None, description="Lista pré-formatada de registros de pulls"
    )
    csv_text: Optional[str] = Field(default=None, description="Conteúdo CSV opcional para importação direta")
    uid: Optional[str] = Field(default=None, description="UID associado às puxadas importadas")


class ImportGachaResponse(BaseModel):
    success: bool = Field(description="Indica se o processo de importação foi concluído")
    game_id: str = Field(description="Identificador do jogo processado")
    uid: str = Field(description="UID para o qual os tiros foram registrados")
    total_imported: int = Field(description="Número de novas puxadas inseridas no banco local")
    total_duplicates: int = Field(description="Puxadas ignoradas por já existirem no histórico")
    detected_format: Optional[str] = Field(default="uigf", description="Formato detectado automaticamente")
    message: str = Field(description="Mensagem resumida do status da importação")


# ==========================================================================
# NOVOS CONTRATOS: HUB COMPLETO 04 GACHA (SYNC, ANALYTICS, PAGINAÇÃO, COLEÇÃO)
# ==========================================================================


class GachaUrlSyncRequest(BaseModel):
    url: str = Field(description="URL oficial de histórico de gacha (allowlist estrita HoYoverse)")
    incremental: bool = Field(default=True, description="Parar ao encontrar página já salva no banco local")


class GachaSyncStatusResponse(BaseModel):
    game_id: str
    running: bool = False
    status: str = "idle"
    progress: float = 0.0
    banner_name: str = ""
    current_page: int = 0
    fetched_pulls: int = 0
    imported_pulls: int = 0
    duplicate_pulls: int = 0
    uid: Optional[str] = None
    message: str = ""
    error: Optional[str] = None
    detected_local: Optional[bool] = None


class GachaLuckPercentileInfo(BaseModel):
    sample_size: int = 0
    observed_avg: Optional[float] = None
    expected_avg: Optional[float] = None
    wins: Optional[int] = None
    losses: Optional[int] = None
    win_rate: Optional[float] = None
    expected_rate: Optional[float] = None
    top_pct: float = 50.0
    percentile: float = 50.0
    tier: str = "average"
    label_pt: str = ""
    label_en: str = ""


class GachaBannerSummary(BannerTrackerStats):
    currency_spent: int = 0
    first_pull_time: Optional[str] = None
    last_pull_time: Optional[str] = None
    current_4star_pity: int = 0
    avg_up_five_star_pity: float = 0.0
    avg_four_star_pity: float = 0.0
    five_star_rate: float = 0.0
    four_star_rate: float = 0.0
    win_5050_count: int = 0
    loss_5050_count: int = 0
    guaranteed_5_count: int = 0
    current_streak_type: Optional[str] = None
    current_streak_count: int = 0
    max_win_streak: int = 0
    max_loss_streak: int = 0
    capturing_radiance_count: int = 0
    pity_luck: Optional[GachaLuckPercentileInfo] = None
    win_luck: Optional[GachaLuckPercentileInfo] = None
    pity_histogram: List[Dict[str, Any]] = Field(default_factory=list)


class GachaMonthlyBucket(BaseModel):
    month: str
    total: int = 0
    four_stars: int = 0
    five_stars: int = 0


class GachaBannerWindow(BaseModel):
    banner_category: str
    label: str
    start_time: str
    end_time: str
    total_pulls: int = 0
    five_stars: List[str] = Field(default_factory=list)


class GachaUidOption(BaseModel):
    uid: str
    total_pulls: int = 0
    last_pull_time: Optional[str] = None


class GachaSummaryResponse(BaseModel):
    game_id: str
    uid: str
    available_uids: List[GachaUidOption] = Field(default_factory=list)
    total_pulls: int = 0
    total_currency_spent: int = 0
    five_stars_count: int = 0
    four_stars_count: int = 0
    three_stars_count: int = 0
    first_pull_time: Optional[str] = None
    last_pull_time: Optional[str] = None
    avg_five_star_pity: float = 0.0
    avg_up_five_star_pity: float = 0.0
    avg_four_star_pity: float = 0.0
    five_star_rate: float = 0.0
    four_star_rate: float = 0.0
    win_5050_count: int = 0
    loss_5050_count: int = 0
    win_5050_rate: float = 0.0
    current_streak_type: Optional[str] = None
    current_streak_count: int = 0
    max_win_streak: int = 0
    max_loss_streak: int = 0
    capturing_radiance_count: int = 0
    overall_luck_rating: str = "Sem dados"
    pity_luck: Optional[GachaLuckPercentileInfo] = None
    win_luck: Optional[GachaLuckPercentileInfo] = None
    banners: List[GachaBannerSummary] = Field(default_factory=list)
    pity_histogram: List[Dict[str, Any]] = Field(default_factory=list)
    monthly_timeline: List[GachaMonthlyBucket] = Field(default_factory=list)
    banner_windows: List[GachaBannerWindow] = Field(default_factory=list)


class GachaDetailedPullItem(BaseModel):
    id: str
    pull_index: int = 0
    time: str
    name: str
    item_id: str = ""
    item_type: str = "character"
    rarity: int = 3
    gacha_type: str = ""
    banner_category: str = "character"
    pity: int = 1
    pity_4star: int = 1
    outcome: str = "none"
    is_up: bool = False
    icon_url: str = ""
    splash_url: str = ""


class GachaPullsPageResponse(BaseModel):
    game_id: str
    uid: str
    page: int = 1
    page_size: int = 50
    total_pulls: int = 0
    total_pages: int = 1
    pulls: List[GachaDetailedPullItem] = Field(default_factory=list)


class GachaCollectionItem(BaseModel):
    item_name: str
    item_id: str = ""
    item_type: str = "character"
    rarity: int = 3
    count: int = 1
    rank_label: str = "x1"
    first_time: str = ""
    last_time: str = ""
    icon_url: str = ""
    splash_url: str = ""


class GachaCollectionResponse(BaseModel):
    game_id: str
    uid: str
    total_unique_items: int = 0
    unique_characters: int = 0
    unique_weapons: int = 0
    unique_bangboos: int = 0
    items: List[GachaCollectionItem] = Field(default_factory=list)


# ==========================================================================
# ANALYTICS PROFUNDO & CRUZAMENTO DE DADOS (ROSTER RV × ENDGAME × LACUNAS)
# ==========================================================================


class GachaPityPoint(BaseModel):
    seq: int
    time: str
    name: str
    item_id: str = ""
    icon_url: str = ""
    gacha_type: str = ""
    banner_category: str = "character"
    pity: int
    outcome: str = "none"
    moving_avg_5: float = 0.0
    global_avg: float = 0.0


class GachaRadarAxis(BaseModel):
    axis: str
    label_pt: str
    label_en: str
    score: float = 50.0
    actual_display: str = ""
    expected_display: str = ""


class GachaBenchmarkRow(BaseModel):
    metric: str
    label_pt: str
    label_en: str
    actual: float = 0.0
    expected: float = 0.0
    delta: float = 0.0
    unit: str = ""
    is_good: bool = True


class GachaLuckBenchmark(BaseModel):
    verdict_pt: str = ""
    verdict_en: str = ""
    pity_percentile: Optional[GachaLuckPercentileInfo] = None
    win_percentile: Optional[GachaLuckPercentileInfo] = None
    radar_axes: List[GachaRadarAxis] = Field(default_factory=list)
    rows: List[GachaBenchmarkRow] = Field(default_factory=list)


class GachaSaboteurItem(BaseModel):
    name: str
    item_id: str = ""
    icon_url: str = ""
    loss_count: int = 0
    pulls_drained: int = 0
    avg_pity: float = 0.0


class GachaFiftyFiftyBreakdown(BaseModel):
    wins: int = 0
    losses: int = 0
    guaranteed: int = 0
    capturing_radiance: int = 0
    current_streak_type: Optional[str] = None
    current_streak_count: int = 0
    best_win_streak: int = 0
    worst_loss_streak: int = 0
    saboteurs: List[GachaSaboteurItem] = Field(default_factory=list)


class GachaHeatmapDay(BaseModel):
    date: str
    pulls: int = 0
    count_4: int = 0
    count_5: int = 0
    items_5: List[str] = Field(default_factory=list)


class GachaWeekdayBucket(BaseModel):
    weekday: int
    label_pt: str
    label_en: str
    pulls: int = 0
    five_stars: int = 0
    five_star_rate: float = 0.0


class GachaEconomyMonth(BaseModel):
    month: str
    pulls: int = 0
    currency_spent: int = 0
    four_stars: int = 0
    five_stars: int = 0
    cashback_pulls: float = 0.0


class GachaFourStarTopItem(BaseModel):
    name: str
    item_type: str = "character"
    icon_url: str = ""
    count: int = 0


class GachaFourStarStats(BaseModel):
    total_4stars: int = 0
    avg_pity: float = 0.0
    rate_pct: float = 0.0
    char_count: int = 0
    weapon_count: int = 0
    top_items: List[GachaFourStarTopItem] = Field(default_factory=list)


class GachaMultiSession(BaseModel):
    time: str
    banner_category: str = "character"
    pull_span: int = 0
    count: int = 2
    items: List[str] = Field(default_factory=list)
    pities: List[int] = Field(default_factory=list)


class GachaHallOfFame(BaseModel):
    fastest_5star_name: Optional[str] = None
    fastest_5star_pity: Optional[int] = None
    fastest_5star_time: Optional[str] = None
    longest_dry_streak: int = 0
    biggest_single_day_date: Optional[str] = None
    biggest_single_day_pulls: int = 0
    best_win_streak: int = 0
    worst_loss_streak: int = 0
    avg_cost_per_limited_5star: float = 0.0
    multi_5star_sessions: List[GachaMultiSession] = Field(default_factory=list)


class GachaAnalyticsResponse(BaseModel):
    game_id: str
    uid: str
    gacha_type: str = "all"
    selected_year: Optional[int] = None
    available_years: List[int] = Field(default_factory=list)
    total_pulls: int = 0
    total_5stars: int = 0
    total_cashback_pulls: float = 0.0
    soft_pity_start: int = 74
    hard_pity_cap: int = 90
    pity_timeline: List[GachaPityPoint] = Field(default_factory=list)
    luck_benchmark: GachaLuckBenchmark = Field(default_factory=GachaLuckBenchmark)
    fifty_fifty_breakdown: GachaFiftyFiftyBreakdown = Field(default_factory=GachaFiftyFiftyBreakdown)
    calendar_heatmap: List[GachaHeatmapDay] = Field(default_factory=list)
    weekday_distribution: List[GachaWeekdayBucket] = Field(default_factory=list)
    economy_by_month: List[GachaEconomyMonth] = Field(default_factory=list)
    four_star_stats: GachaFourStarStats = Field(default_factory=GachaFourStarStats)
    records: GachaHallOfFame = Field(default_factory=GachaHallOfFame)


class GachaCharacterRoiItem(BaseModel):
    name: str
    item_id: str = ""
    icon_url: str = ""
    copies_pulled: int = 1
    direct_pulls: int = 0
    true_cost_pulls: int = 0
    weapon_pulls: int = 0
    current_rank_str: str = ""
    build_rv_score: float = 0.0
    build_grade: str = "N/A"
    used_in_endgame: bool = False
    endgame_modes: List[str] = Field(default_factory=list)
    roi_tag: str = "unbuilt_new"
    is_limited: bool = True


class GachaGoalGapAlignment(BaseModel):
    goal_id: int
    character_name: str
    fills_gap: bool = False
    reason: str = ""


class GachaCrossAnalysisResponse(BaseModel):
    game_id: str
    uid: str
    character_roi: List[GachaCharacterRoiItem] = Field(default_factory=list)
    best_deals: List[GachaCharacterRoiItem] = Field(default_factory=list)
    costliest_pulls: List[GachaCharacterRoiItem] = Field(default_factory=list)
    goals_gap_alignment: List[GachaGoalGapAlignment] = Field(default_factory=list)
    has_roster_data: bool = False
    has_endgame_data: bool = False

// ==========================================================================
// Módulo: stage_cast.js
// Personagem em cena no cabeçalho: MVP do ciclo (03), alvo do banner (04),
// prioridade do dia (05) e maior nota (06). Sem arte, fica só a tarja.
// ==========================================================================

const DAY_MS = 86400000;
const CACHE_MS = 5 * 60000;
const _cache = new Map();
let _castSeq = 0;
let _current = null;
let _scene = "";

const _say = (pt, en) => (window.isEn ? en : pt);

const _roster = (game) => (Array.isArray(window.globalRoster?.[game]) ? window.globalRoster[game] : []);

function _owned(game, name) {
    const key = String(name || "").toLowerCase().trim();
    return key ? _roster(game).find((c) => String(c.name || "").toLowerCase().trim() === key) : null;
}

async function _getJson(url) {
    const hit = _cache.get(url);
    if (hit && Date.now() - hit.at < CACHE_MS) return hit.data;
    const res = await fetch(url);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    _cache.set(url, { at: Date.now(), data });
    return data;
}

const _daysLeft = (iso) => Math.ceil((Date.parse(iso) - Date.now()) / DAY_MS);

/** Cada aba responde { name, tag, note } ou null. */
const CAST_BY_TAB = {
    endgame(game) {
        const fighters = (window.cachedEndgameData?.[game]?.modes || [])
            .flatMap((mode) => mode.teams || [])
            .flatMap((team) => team.characters || [])
            .filter((c) => Number(c?.rv_score) > 0 && _owned(game, c.name));
        const best = fighters.sort((a, b) => b.rv_score - a.rv_score)[0];
        return best ? { name: best.name, tag: "MVP", note: best.rv_grade } : null;
    },
    async gacha(game) {
        const { goals = [] } = await _getJson(`/api/gacha/goals/${game}`);
        const goal = goals.filter((g) => _daysLeft(g.target_date) >= 0)
            .sort((a, b) => Date.parse(a.target_date) - Date.parse(b.target_date))[0];
        if (goal) return { name: goal.character_name, tag: _say("Alvo", "Target"), note: `${_daysLeft(goal.target_date)}d` };
        const { banners = [] } = await _getJson(`/api/gacha/current-banners/${game}`);
        const live = banners.filter((b) => Date.parse(b.start_date) <= Date.now() && _daysLeft(b.end_date) >= 0);
        const banner = live.find((b) => b.is_primary) || live[0];
        return banner ? { name: banner.character_name, tag: "Banner", note: `${_daysLeft(banner.end_date)}d` } : null;
    },
    async "farm-gear"(game) {
        const { tasks = [] } = await _getJson(`/api/farm/order-of-day/${game}?lang=${window.isEn ? "en" : "pt"}`);
        const next = tasks.find((t) => !t.completed && t.available_now) || tasks.find((t) => !t.completed);
        return next ? { name: next.target_character, tag: _say("Prioridade", "Priority"), note: next.material_name } : null;
    },
    "tier-history"(game) {
        const top = [..._roster(game)].sort((a, b) => (b.overall_score ?? 0) - (a.overall_score ?? 0))[0];
        return top?.overall_score ? { name: top.name, tag: _say("Maior nota", "Top score"), note: top.overall_score.toFixed(1) } : null;
    },
};

function _clearCast() {
    _current = null;
    document.getElementById("stage-cast").hidden = true;
    document.getElementById("stage-art").classList.remove("has-cast");
}

async function syncStageCast() {
    const tab = window.activeHudTab;
    const game = window.activeGlobalGame;
    const seq = ++_castSeq;
    // Trocou de aba ou de jogo: o personagem anterior sai já, sem esperar a consulta
    if (_scene !== `${tab}:${game}`) _clearCast();
    _scene = `${tab}:${game}`;
    let cast = null;
    let art = null;
    try {
        cast = await CAST_BY_TAB[tab]?.(game);
        if (cast) art = await window.resolveInspectorSplash?.(_owned(game, cast.name) || { name: cast.name }, game);
    } catch (err) {
        console.warn("[HEADER] Personagem do cabeçalho não carregou:", err);
    }
    if (seq !== _castSeq) return;
    if (!cast || !art) {
        _clearCast();
        return;
    }
    _current = { game, name: cast.name };
    const img = document.getElementById("stage-cast-img");
    if (img.getAttribute("src") !== art) img.src = art;
    document.getElementById("stage-art").classList.add("has-cast");
    const label = document.getElementById("stage-cast");
    const name = window.formatCharacterName?.(cast.name) || cast.name;
    label.querySelector(".stage-cast-tag").textContent = cast.tag;
    label.querySelector(".stage-cast-name").textContent = name;
    label.querySelector(".stage-cast-note").textContent = cast.note || "";
    label.title = [cast.tag, name, cast.note].filter(Boolean).join(" · ");
    label.hidden = false;
}

document.getElementById("stage-cast")?.addEventListener("click", () => {
    if (!_current) return;
    const { game, name } = _current;
    const char = _owned(game, name);
    if (char) window.inspectCharacter(game, char);
    else window.navigateToBannerSimulator?.(game, name);
});

window.addEventListener("app:rosterLoaded", (ev) => {
    _cache.clear();
    if (ev.detail?.gameId === window.activeGlobalGame) syncStageCast();
});

window.StageCast = {
    sync: syncStageCast,
    /** Farm ou metas mudaram: consulta de novo. */
    refresh() {
        _cache.clear();
        syncStageCast();
    },
};

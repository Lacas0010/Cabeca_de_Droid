// ==========================================================================
// Módulo: endgame.js
// Cabeça de Droid - Vanilla ES6 Module
// ==========================================================================

// ==========================================================================
// RENDERIZAÇÃO DO PAINEL DE ENDGAME COLETADO (HSR, GENSHIN, ZZZ)
// ==========================================================================
const activeEndgameModeIdx = { hsr: 0, genshin: 0, zzz: 0 };
const activeEndgameView = { hsr: "single", genshin: "single", zzz: "single" };
const activeEndgameSubtab = { hsr: "current", genshin: "current", zzz: "current" };
const cachedEndgameData = { hsr: null, genshin: null, zzz: null };
const _pendingEndgameModeId = { hsr: null, genshin: null, zzz: null };
const _endgameAbortCtrls = { hsr: null, genshin: null, zzz: null };
const _endgameReqSeq = { hsr: 0, genshin: 0, zzz: 0 };
let _resetRadarInflight = null;

function _egRvGradeClass(grade) {
    const g = String(grade || "").toUpperCase().trim();
    if (g === "SSS" || g === "SS") return "is-top";
    if (g === "S") return "is-s";
    if (g === "A") return "is-a";
    if (g === "B") return "is-b";
    if (g === "C" || g === "D") return "is-low";
    return "is-na";
}

function _switchEndgameSubtab(gameId, subtab) {
    const clean = subtab === "team_matcher" ? "tools" : subtab;
    activeEndgameSubtab[gameId] = ["current", "tools", "analytics"].includes(clean) ? clean : "current";
    const payload = cachedEndgameData[gameId] || { has_data: false, modes: [], reset_schedules: [] };
    renderEndgame(gameId, payload);
}
window.switchEndgameSubtab = _switchEndgameSubtab;

const ENDGAME_MODE_EN_MAP = {
    "Caos da Memória (MoC)": "Memory of Chaos (MoC)",
    "Caos da Memória": "Memory of Chaos",
    "Ficção Pura": "Pure Fiction",
    "Sombra Apocalíptica": "Apocalyptic Shadow",
    "Abismo Espiral": "Spiral Abyss",
    "Teatro Imaginário": "Imaginarium Theater",
    "Defesa Shiyu (Shiyu Defense)": "Shiyu Defense",
    "Defesa Shiyu": "Shiyu Defense",
    "Assalto Mortal": "Deadly Assault",
    "Investida Fatal": "Deadly Assault",
    "Cavidade Zero": "Hollow Zero"
};

// "Atordoamento (Stun)" e "Shiyu Defense" vêm dos arquétipos com o termo em inglês junto
const ENDGAME_MODE_PT_MAP = Object.fromEntries(
    Object.entries(ENDGAME_MODE_EN_MAP).filter(([pt]) => !/\(|Investida/.test(pt)).map(([pt, en]) => [en, pt])
);

function formatEndgameModeName(name) {
    if (!name) return name;
    if (!window.isEn) return ENDGAME_MODE_PT_MAP[name] || name;
    if (ENDGAME_MODE_EN_MAP[name]) return ENDGAME_MODE_EN_MAP[name];
    let res = String(name);
    for (const [pt, en] of Object.entries(ENDGAME_MODE_EN_MAP)) {
        if (res.includes(pt)) res = res.replace(pt, en);
    }
    return res;
}

function formatEndgameStage(stage) {
    if (!stage) return stage;
    // A fonte cola o nome do modo no fim do andar: "(XII)Modo Estelar"
    const s = String(stage).replace(/(\S)(Modo Estelar)/, "$1 · $2");
    if (!window.isEn) return s;
    return s.replace(/Piso\s*(\d+)/gi, 'Floor $1')
            .replace(/Câmaras\s*(\d+)\s*[–-]\s*(\d+)/gi, 'Chambers $1–$2')
            .replace(/Câmara\s*(\d+)/gi, 'Chamber $1')
            .replace(/Desafio Arcano\s*(\d+)/gi, 'Arcane Challenge $1')
            .replace(/Temporada Atual/gi, 'Current Season')
            .replace(/Temporada\s*(\d+)/gi, 'Season $1')
            .replace(/Cruzando o Além/gi, 'Crossing the Beyond')
            .replace(/Modo Estelar/gi, 'Star Mode')
            .replace(/Palavras Imaginadas/gi, 'Imagined Words')
            .replace(/Dominação do Esquecimento/gi, 'Dominance of Oblivion')
            .replace(/Fronteira Crítica/gi, 'Critical Node')
            .replace(/Fronteira Estável/gi, 'Stable Node')
            .replace(/Nó Crítico/gi, 'Critical Node')
            .replace(/Zona Disputada/gi, 'Disputed Node')
            .replace(/(\d+)ª\s*Fronteira/gi, 'Frontier $1')
            .replace(/(\d+)\s*Chefes/gi, '$1 Bosses')
            .replace(/Ato\s*(\d+)/gi, 'Act $1');
}

function formatEndgameTeamName(teamName) {
    if (!Boolean(window.isEn) || !teamName) return teamName;
    let t = String(teamName);
    return t.replace(/Câmara\s*(\d+)/gi, 'Chamber $1')
            .replace(/1ª\s*Metade/gi, '1st Half')
            .replace(/2ª\s*Metade/gi, '2nd Half')
            .replace(/Lado\s*(\d+)/gi, 'Side $1')
            .replace(/Primeira Metade/gi, 'First Half')
            .replace(/Segunda Metade/gi, 'Second Half')
            .replace(/Ato\s*(\d+)/gi, 'Act $1')
            .replace(/Elenco Principal\s*\/\s*Destaques/gi, 'Main Cast / Highlights')
            .replace(/Agentes da Rotação/gi, 'Rotation Agents');
}


function getEndgameModeIcon(modeId) {
    if (modeId === "moc") return "fa-trophy";
    if (modeId === "pure_fiction") return "fa-wand-magic-sparkles";
    if (modeId === "apocalyptic_shadow") return "fa-skull";
    if (modeId === "spiral_abyss") return "fa-dungeon";
    if (modeId === "imaginarium_theater") return "fa-masks-theater";
    if (modeId === "shiyu_defense") return "fa-shield-halved";
    if (modeId === "deadly_assault") return "fa-fire-flame-curved";
    return "fa-award";
}

function renderEndgameModeIcon(modeId, iconUrl, sizeClass = "md", altLabel = "") {
    const fallbackFa = getEndgameModeIcon(modeId);
    const safeAlt = escapeHtml(altLabel || modeId || "");
    if (iconUrl && typeof iconUrl === "string") {
        return `
            <span class="endgame-mode-icon-wrap icon-${sizeClass}" data-mode-id="${modeId || ""}">
                <img class="endgame-mode-icon-img" src="${escapeHtml(iconUrl)}" alt="${safeAlt}" loading="lazy" decoding="async" onerror="this.style.display='none'; if (this.nextElementSibling) this.nextElementSibling.style.display='inline-flex';" />
                <i class="fa-solid ${fallbackFa} endgame-mode-icon-fallback" style="display:none;"></i>
            </span>
        `;
    }
    return `<span class="endgame-mode-icon-wrap icon-${sizeClass} is-fallback" data-mode-id="${modeId || ""}"><i class="fa-solid ${fallbackFa} endgame-mode-icon-fallback"></i></span>`;
}

function formatEndgameCountdown(resetAtIso, isEn) {
    if (!resetAtIso) {
        return { text: isEn ? "Unavailable" : "Indisponível", state: "unknown" };
    }
    const targetMs = Date.parse(resetAtIso);
    if (Number.isNaN(targetMs)) {
        return { text: isEn ? "Unavailable" : "Indisponível", state: "unknown" };
    }
    const diffMs = targetMs - Date.now();
    if (diffMs <= 0) {
        return { text: isEn ? "Reset!" : "Resetado!", state: "expired" };
    }
    const totalSec = Math.floor(diffMs / 1000);
    const days = Math.floor(totalSec / 86400);
    const hours = Math.floor((totalSec % 86400) / 3600);
    const mins = Math.floor((totalSec % 3600) / 60);
    const secs = totalSec % 60;
    const pad = (n) => String(n).padStart(2, "0");

    if (days >= 1) {
        return {
            text: `${days}d ${pad(hours)}h ${pad(mins)}m`,
            state: days < 3 ? "soon" : "normal",
        };
    }
    return {
        text: `${pad(hours)}h ${pad(mins)}m ${pad(secs)}s`,
        state: "urgent",
    };
}

function formatResetDateTooltip(resetAtIso, isEn) {
    if (!resetAtIso) return "";
    const dt = new Date(resetAtIso);
    if (Number.isNaN(dt.getTime())) return "";
    try {
        const formatted = new Intl.DateTimeFormat(isEn ? "en-US" : "pt-BR", {
            day: "2-digit",
            month: "2-digit",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit",
        }).format(dt);
        return isEn ? `Resets on ${formatted}` : `Reseta em ${formatted}`;
    } catch (_) {
        return resetAtIso;
    }
}

function renderEndgameResetStrip(resetSchedules, gameId) {
    if (!Array.isArray(resetSchedules) || resetSchedules.length === 0) return "";
    const isEn = Boolean(window.isEn);
    const cardsHtml = resetSchedules.map((sched) => {
        const displayName = formatEndgameModeName(sched.name);
        const iconHtml = renderEndgameModeIcon(sched.id, sched.icon, "strip", displayName);
        const cd = formatEndgameCountdown(sched.reset_at, isEn);
        const tooltip = formatResetDateTooltip(sched.reset_at, isEn);
        const estTag = sched.source === "estimated"
            ? `<span class="endgame-reset-source-tag" title="${isEn ? 'Estimated from server schedule' : 'Estimado pelo ciclo do servidor'}">~</span>`
            : "";
        return `
            <div class="endgame-reset-card countdown-${cd.state}" data-mode-id="${sched.id}" title="${escapeHtml(tooltip)}">
                <div class="endgame-reset-card-head">
                    <span class="endgame-reset-mode-name">
                        ${iconHtml}
                        <span class="endgame-reset-mode-label">${escapeHtml(displayName)}</span>
                    </span>
                    ${sched.badge ? `<span class="endgame-reset-badge">${escapeHtml(sched.badge)}</span>` : ""}
                </div>
                <div class="endgame-reset-card-time">
                    <span class="endgame-reset-label">${isEn ? "Resets in" : "Reseta em"}</span>
                    <span class="endgame-countdown-value" ${sched.reset_at ? `data-reset-at="${escapeHtml(sched.reset_at)}"` : ""}>${estTag}<span class="endgame-countdown-text">${escapeHtml(cd.text)}</span></span>
                </div>
            </div>
        `;
    }).join("");

    return `
        <div class="endgame-reset-strip" data-game="${gameId}">
            ${cardsHtml}
        </div>
    `;
}

let _endgameCountdownTimer = null;
let _endgameCountdownVisBound = false;

function tickEndgameCountdowns() {
    if (document.hidden) return;
    const activeView = document.querySelector(".tab-pane.active .game-subview.active[id^='view-endgame-']");
    if (!activeView) return;
    const nodes = activeView.querySelectorAll(".endgame-countdown-value[data-reset-at]");
    if (!nodes.length) return;
    const isEn = Boolean(window.isEn);
    nodes.forEach((el) => {
        const iso = el.getAttribute("data-reset-at");
        if (!iso) return;
        const cd = formatEndgameCountdown(iso, isEn);
        const textEl = el.querySelector(".endgame-countdown-text");
        if (textEl) {
            textEl.textContent = cd.text;
        } else {
            el.textContent = cd.text;
        }
        const host = el.closest(".endgame-reset-card");
        if (host) {
            host.classList.remove("countdown-normal", "countdown-soon", "countdown-urgent", "countdown-expired", "countdown-unknown");
            host.classList.add(`countdown-${cd.state}`);
        }
    });
}

function ensureEndgameCountdownTicker() {
    if (!_endgameCountdownTimer) {
        _endgameCountdownTimer = setInterval(tickEndgameCountdowns, 1000);
    }
    if (!_endgameCountdownVisBound) {
        _endgameCountdownVisBound = true;
        document.addEventListener("visibilitychange", () => {
            if (!document.hidden) tickEndgameCountdowns();
        });
    }
}

function normalizeEndgameChar(char, gameId) {
    if (!char) return char;
    let name = (char.name || "").trim();
    const id = String(char.id || "").trim();
    
    // Normaliza nomes desconhecidos do Desbravador e Viajante
    if (!name || name.toLowerCase().includes("desconhecido") || name.toLowerCase().includes("avatar")) {
        if (id.startsWith("800") || id.startsWith("801") || name.includes("8009") || name.includes("800")) {
            name = Boolean(window.isEn) ? "Trailblazer" : "Desbravador(a)";
            char.name = name;
            if (!char.element) char.element = "ice";
            char.rarity = 5;
        } else if (id === "10000005" || id === "10000007" || name.includes("1000000")) {
            name = Boolean(window.isEn) ? "Traveler" : "Viajante";
            char.name = name;
            char.rarity = 5;
        }
    }

    // Sanitiza URL de Genshin se contiver .png.png ou ide_
    if (char.icon && typeof char.icon === "string") {
        let cleanIcon = char.icon.replace(/\.png\.png/gi, ".png").replace(/\/(UI_AvatarIcon_|UI_Gacha_AvatarImg_|UI_Costume_)ide_/gi, "/$1");
        if (cleanIcon.includes("/api/proxy_image?url=")) {
            const parts = cleanIcon.split("/api/proxy_image?url=");
            let decoded = decodeURIComponent(parts[1] || "");
            if (decoded.includes("ide_") || decoded.includes(".png.png")) {
                decoded = decoded.replace(/\.png\.png/gi, ".png").replace(/\/(UI_AvatarIcon_|UI_Gacha_AvatarImg_|UI_Costume_)ide_/gi, "/$1");
                cleanIcon = `/api/proxy_image?url=${encodeURIComponent(decoded)}`;
            }
        }
        char.icon = cleanIcon;
    }

    const roster = globalRoster[gameId] || [];
    const found = roster.find(c => (c.name || "").toLowerCase() === name.toLowerCase());
    if (found) {
        if ((!char.icon || char.icon.includes(`${gameId}_icon.png`)) && found.icon) char.icon = found.icon;
        if (!char.element && found.element) char.element = found.element;
        if (!char.rarity && found.rarity) char.rarity = found.rarity;
        if (!char.rank_str && found.rank_str) char.rank_str = found.rank_str;
    }
    
    if (!char.icon) {
        if (name.toLowerCase().includes("desbravador") || name.toLowerCase().includes("trailblazer")) {
            char.icon = `/assets/hsr_icon.png`;
        } else if (name.toLowerCase().includes("viajante") || name.toLowerCase().includes("traveler")) {
            char.icon = `/assets/genshin_icon.png`;
        } else if (name.toLowerCase().includes("bangboo")) {
            char.icon = `/assets/zzz_icon.png`;
        } else {
            char.icon = `/assets/${gameId}_icon.png`;
        }
    }
    return char;
}

function _formatTacticalIconUrl(url, width = 64) {
    if (!url || typeof url !== "string") return "";
    const trimmed = url.trim();
    if (!trimmed) return "";
    if (trimmed.startsWith("http://") || trimmed.startsWith("https://")) {
        return `/api/proxy_image?url=${encodeURIComponent(trimmed)}&w=${width}&format=webp`;
    }
    if (trimmed.includes("/api/proxy_image?") && !trimmed.includes("&w=")) {
        return `${trimmed}&w=${width}&format=webp`;
    }
    return trimmed;
}

function _getBuffKindMeta(kind, isEn) {
    if (kind === "blessing") {
        return {
            label: isEn ? "Brilliant Blessing" : "Bênção Brilhante",
            fallbackIcon: "fa-sparkles",
            cls: "kind-blessing",
        };
    }
    if (kind === "card") {
        return {
            label: isEn ? "Mystery Event" : "Evento do Teatro",
            fallbackIcon: "fa-layer-group",
            cls: "kind-card",
        };
    }
    return {
        label: isEn ? "Stage Buff" : "Buff de Fase",
        fallbackIcon: "fa-wand-magic-sparkles",
        cls: "kind-buff",
    };
}

function renderEndgameTacticalStrip(team, gameId) {
    const isEn = Boolean(window.isEn);
    const boss = team && team.boss && (team.boss.name || team.boss.icon) ? team.boss : null;
    const rawBuffs = Array.isArray(team && team.buffs)
        ? team.buffs.filter(b => b && (b.name || b.icon || b.desc))
        : [];

    if (!boss && rawBuffs.length === 0) return "";

    let bossHtml = "";
    if (boss) {
        const bName = escapeHtml(boss.name || (isEn ? "Boss" : "Chefe"));
        const bLvl = boss.level ? ` (${isEn ? "Lv." : "Nv."}${escapeHtml(boss.level)})` : "";
        const bIconUrl = _formatTacticalIconUrl(boss.icon, 64);
        const bossLabel = isEn ? "Boss" : "Chefe";
        const nativeTitle = `${bossLabel}: ${bName}${bLvl}`;

        bossHtml = `
            <div class="endgame-boss-pill" tabindex="0" title="${escapeHtml(nativeTitle)}">
                <span class="endgame-boss-icon-wrap">
                    ${bIconUrl
                        ? `<img class="endgame-boss-icon-img" src="${escapeHtml(bIconUrl)}" alt="${bName}" width="26" height="26" loading="lazy" decoding="async" onerror="this.style.display='none'; if (this.nextElementSibling) this.nextElementSibling.style.display='inline-flex';" /><i class="fa-solid fa-skull endgame-tactical-icon-fallback" style="display:none;"></i>`
                        : `<i class="fa-solid fa-skull endgame-tactical-icon-fallback"></i>`
                    }
                </span>
                <div class="endgame-boss-meta">
                    <span class="endgame-boss-label">${escapeHtml(bossLabel)}</span>
                    <span class="endgame-boss-name">${bName}${bLvl}</span>
                </div>
                <div class="endgame-tactical-tooltip" role="tooltip">
                    <div class="endgame-tooltip-head">
                        <span class="endgame-tooltip-kind is-boss">${escapeHtml(bossLabel)}</span>
                        <strong class="endgame-tooltip-title">${bName}${bLvl}</strong>
                    </div>
                </div>
            </div>
        `;
    }

    let buffsHtml = "";
    if (rawBuffs.length > 0) {
        const MAX_VISIBLE_BUFFS = 5;
        const visibleBuffs = rawBuffs.slice(0, MAX_VISIBLE_BUFFS);
        const hiddenBuffs = rawBuffs.slice(MAX_VISIBLE_BUFFS);

        const chipsHtml = visibleBuffs.map(buff => {
            const meta = _getBuffKindMeta(buff.kind, isEn);
            const name = escapeHtml(buff.name || meta.label);
            const desc = escapeHtml(buff.desc || buff.simple_desc || "");
            const lvlNum = Number(buff.level || 0);
            const lvlTag = lvlNum > 0
                ? `<span class="endgame-buff-lvl">${isEn ? "Lv." : "Nv."}${lvlNum}</span>`
                : "";
            const iconUrl = _formatTacticalIconUrl(buff.icon, 64);
            const nativeTooltip = desc
                ? `${buff.name || meta.label}${lvlNum > 0 ? ` (${isEn ? "Lv." : "Nv."}${lvlNum})` : ""} — ${buff.desc || buff.simple_desc}`
                : `${buff.name || meta.label}${lvlNum > 0 ? ` (${isEn ? "Lv." : "Nv."}${lvlNum})` : ""}`;

            return `
                <div class="endgame-buff-chip ${meta.cls}" tabindex="0" title="${escapeHtml(nativeTooltip)}">
                    <span class="endgame-buff-icon-wrap">
                        ${iconUrl
                            ? `<img class="endgame-buff-icon-img" src="${escapeHtml(iconUrl)}" alt="${name}" width="20" height="20" loading="lazy" decoding="async" onerror="this.style.display='none'; if (this.nextElementSibling) this.nextElementSibling.style.display='inline-flex';" /><i class="fa-solid ${meta.fallbackIcon} endgame-tactical-icon-fallback" style="display:none;"></i>`
                            : `<i class="fa-solid ${meta.fallbackIcon} endgame-tactical-icon-fallback"></i>`
                        }
                    </span>
                    <span class="endgame-buff-name">${name}</span>
                    ${lvlTag}
                    <div class="endgame-tactical-tooltip" role="tooltip">
                        <div class="endgame-tooltip-head">
                            <span class="endgame-tooltip-kind ${meta.cls}">${escapeHtml(meta.label)}${lvlNum > 0 ? ` • ${isEn ? "Lv." : "Nv."}${lvlNum}` : ""}</span>
                            <strong class="endgame-tooltip-title">${name}</strong>
                        </div>
                        ${desc ? `<p class="endgame-tooltip-desc">${desc.replace(/\n/g, "<br>")}</p>` : ""}
                    </div>
                </div>
            `;
        }).join("");

        let overflowChipHtml = "";
        if (hiddenBuffs.length > 0) {
            const overflowLines = hiddenBuffs
                .map(b => {
                    const bLvl = Number(b.level || 0) > 0 ? ` (${isEn ? "Lv." : "Nv."}${b.level})` : "";
                    return `• ${b.name || "Buff"}${bLvl}`;
                })
                .join("\n");
            const moreLabel = isEn ? `+${hiddenBuffs.length} more` : `+${hiddenBuffs.length} mais`;
            overflowChipHtml = `
                <div class="endgame-buff-chip is-overflow" tabindex="0" title="${escapeHtml(overflowLines)}">
                    <span class="endgame-buff-name">${escapeHtml(moreLabel)}</span>
                    <div class="endgame-tactical-tooltip" role="tooltip">
                        <div class="endgame-tooltip-head">
                            <span class="endgame-tooltip-kind kind-card">${isEn ? "Additional Effects" : "Efeitos Adicionais"}</span>
                        </div>
                        <p class="endgame-tooltip-desc">${escapeHtml(overflowLines).replace(/\n/g, "<br>")}</p>
                    </div>
                </div>
            `;
        }

        buffsHtml = `<div class="endgame-buff-row">${chipsHtml}${overflowChipHtml}</div>`;
    }

    return `
        <div class="endgame-tactical-strip" data-game="${gameId}">
            ${bossHtml}
            ${buffsHtml}
        </div>
    `;
}

function formatEndgameDuration(seconds, fallbackDisplay) {
    if (fallbackDisplay && String(fallbackDisplay).trim()) {
        return String(fallbackDisplay).trim();
    }
    const secs = Number(seconds);
    if (!Number.isFinite(secs) || secs <= 0) return "";
    const total = Math.round(secs);
    if (total < 60) return `${total}s`;
    const mins = Math.floor(total / 60);
    const remS = total % 60;
    const pad = (n) => String(n).padStart(2, "0");
    if (mins < 60) return `${mins}m ${pad(remS)}s`;
    const hours = Math.floor(mins / 60);
    const remM = mins % 60;
    return `${hours}h ${pad(remM)}m ${pad(remS)}s`;
}

function formatCyclesLabel(cyclesVal, isEn) {
    const n = Number(cyclesVal);
    const unit = Number.isFinite(n) && n === 1
        ? (isEn ? "Cycle" : "Ciclo")
        : (isEn ? "Cycles" : "Ciclos");
    return `${cyclesVal} ${unit}`;
}

function renderModePerformanceChips(mode, isEn, compact = false) {
    if (!mode) return "";
    let chips = "";
    let renderedCycles = false;
    if (mode.metric_label && mode.metric_value !== null && mode.metric_value !== undefined && mode.metric_value !== "" && mode.metric_value !== "?" && mode.metric_value !== "None") {
        const ml = String(mode.metric_label).toLowerCase();
        const isScore = ml.includes("pontuação") || ml.includes("score");
        const isCycles = ml.includes("ciclo") || ml.includes("rodada") || ml.includes("cycle") || ml.includes("round");
        const chipClass = isScore ? "blue-score" : (isCycles ? "purple-rounds" : "");
        const chipIcon = isScore ? "fa-bolt" : (isCycles ? "fa-clock-rotate-left" : "fa-award");
        let labelText = `${mode.metric_value}`;
        if (isCycles) {
            renderedCycles = true;
            labelText = formatCyclesLabel(mode.metric_value, isEn);
        } else if (isScore) {
            labelText = `${mode.metric_value} ${isEn ? "Points" : "Pontos"}`;
        }
        chips += `
            <span class="endgame-metric-chip ${chipClass}">
                <i class="fa-solid ${chipIcon}"></i> ${escapeHtml(labelText)}
            </span>
        `;
    }

    if (!renderedCycles && mode.cycles_used !== null && mode.cycles_used !== undefined && mode.cycles_used !== "") {
        chips += `
            <span class="endgame-metric-chip purple-rounds" title="${isEn ? "Cycles Used" : "Ciclos Gastos"}">
                <i class="fa-solid fa-clock-rotate-left"></i> ${escapeHtml(formatCyclesLabel(mode.cycles_used, isEn))}
            </span>
        `;
    }

    const timeStr = formatEndgameDuration(mode.clear_time_seconds, mode.clear_time_display);
    if (timeStr) {
        chips += `
            <span class="endgame-metric-chip emerald-time" title="${isEn ? "Clear Time" : "Tempo Feito"}">
                <i class="fa-solid fa-stopwatch"></i> ${escapeHtml(timeStr)}
            </span>
        `;
    }

    if (mode.action_value_used !== null && mode.action_value_used !== undefined && mode.action_value_used !== "") {
        chips += `
            <span class="endgame-metric-chip cyan-av" title="${isEn ? "Action Value Used" : "Valor de Ação (AV) Gasto"}">
                <i class="fa-solid fa-gauge-high"></i> ${escapeHtml(mode.action_value_used)} AV
            </span>
        `;
    }

    if (mode.total_battles !== null && mode.total_battles !== undefined && mode.total_battles !== "") {
        const battlesNum = Number(mode.total_battles);
        const battlesUnit = isEn ? (battlesNum === 1 ? "Battle" : "Battles") : (battlesNum === 1 ? "Batalha" : "Batalhas");
        const hasWins = mode.total_wins !== null && mode.total_wins !== undefined && mode.total_wins !== "";
        const winsLabel = hasWins ? `${mode.total_wins} ${isEn ? (Number(mode.total_wins) === 1 ? "Win" : "Wins") : (Number(mode.total_wins) === 1 ? "Vitória" : "Vitórias")}` : "";
        const chipText = (!compact && hasWins) ? `${mode.total_battles} ${battlesUnit} • ${winsLabel}` : `${mode.total_battles} ${battlesUnit}`;
        const chipTitle = hasWins ? `${mode.total_battles} ${battlesUnit} • ${winsLabel}` : `${mode.total_battles} ${battlesUnit}`;
        chips += `
            <span class="endgame-metric-chip slate-battles" title="${escapeHtml(chipTitle)}">
                <i class="fa-solid fa-crosshairs"></i> ${escapeHtml(chipText)}
            </span>
        `;
    }

    if (mode.cycle_ended) {
        chips += `
            <span class="endgame-metric-chip slate-battles" title="${isEn ? "The current cycle has no saved clear yet" : "O ciclo atual ainda não tem registro"}">
                <i class="fa-solid fa-clock-rotate-left"></i> ${isEn ? "Previous cycle" : "Ciclo anterior"}
            </span>
        `;
    }

    return chips;
}

function renderEndgameCharTile(rawChar, gameId) {
    const char = normalizeEndgameChar(rawChar, gameId);
    const elemKey = (char.element || "").toLowerCase();
    const elemClass = ELEMENT_MAPPING[elemKey] || "el-physical";
    const rarityClass = (char.rarity === 5 || char.rarity === "5" || String(char.rarity).toUpperCase() === "S") ? "rarity-5" : "rarity-4";
    const fallbackIcon = `/assets/${gameId}_icon.png`;
    let avatarSrc = char.icon || fallbackIcon;
    if (avatarSrc.startsWith("http://") || avatarSrc.startsWith("https://")) {
        avatarSrc = `/api/proxy_image?url=${encodeURIComponent(avatarSrc)}&w=256&format=webp`;
    } else if (avatarSrc.includes("/api/proxy_image?") && !avatarSrc.includes("&w=")) {
        avatarSrc = `${avatarSrc}&w=256&format=webp`;
    }
    const rankBadge = char.rank_str ? `<span class="endgame-char-rank-badge">${escapeHtml(char.rank_str)}</span>` : "";
    const rvGrade = char.rv_grade && char.rv_grade !== "N/A" ? String(char.rv_grade).toUpperCase() : "";
    const rvBadge = rvGrade ? `<span class="endgame-char-rv-badge piece-grade-${rvGrade.toLowerCase()}">${escapeHtml(rvGrade)}</span>` : "";
    const weapMini = char.weapon_icon
        ? `<img src="${escapeHtml(_formatTacticalIconUrl(char.weapon_icon, 48))}" class="endgame-char-weapon-mini" width="22" height="22" loading="lazy" decoding="async" onerror="this.remove()" alt="${escapeHtml(char.weapon_name || "")}" title="${escapeHtml(char.weapon_name || "")}">`
        : "";
    const isEn = Boolean(window.isEn);
    const charName = typeof formatCharacterName === "function" ? formatCharacterName(char.name) : char.name;
    const tip = [charName, `${isEn ? "Lv." : "Nv."} ${char.level || 80}`, rvGrade ? `RV ${rvGrade} (${char.rv_score || 0}%)` : ""].filter(Boolean).join(" · ");
    return `
        <button type="button" class="endgame-char-mini ${elemClass} ${rarityClass}" data-char-name="${escapeHtml(char.name)}" title="${escapeHtml(tip)}">
            <span class="endgame-char-avatar-box">
                <img src="${escapeHtml(avatarSrc)}" class="endgame-char-avatar" width="160" height="88" loading="lazy" decoding="async" onerror="this.onerror=null; this.src='${fallbackIcon}';" alt="">
                ${rvBadge}${rankBadge}
            </span>
            <span class="endgame-char-caption">${weapMini}<span class="endgame-char-name-label">${escapeHtml(charName)}</span></span>
        </button>
    `;
}

function _extractRoomLabel(teamNameA, teamNameB, pairIdx, isEn) {
    const rawA = formatEndgameTeamName(teamNameA || "");
    const clean = (s) => s
        .replace(/\s*[-–—•]\s*(?:lado|side|metade|half|n[oó]|node|equipe|team|parte|part)\s*\d*.*$/i, "")
        .replace(/\s*(?:\(|\b)(?:1[ªa]|2[ªa])\s*(?:metade|half|parte)(?:\)|\b)/i, "")
        .replace(/\s*[-–—]\s*(?:a|b)\s*$/i, "")
        .replace(/\s*[-–—•:|/]+\s*$/, "")
        .trim();
    const baseA = clean(rawA);
    if (baseA && baseA.length >= 4 && clean(formatEndgameTeamName(teamNameB || "")) === baseA) {
        return baseA;
    }
    return isEn ? `Stage ${pairIdx + 1}` : `Confronto ${pairIdx + 1}`;
}

function renderEndgameTeamsGrid(teams, gameId) {
    if (!Array.isArray(teams) || teams.length === 0) return "";
    const isEn = Boolean(window.isEn);
    const shouldPair = teams.length === 2 || teams.length === 4 || teams.length === 6;
    if (!shouldPair) {
        return `<div class="endgame-teams-grid teams-count-${teams.length}">${teams.map(t => renderEndgameTeamCard(t, gameId)).join("")}</div>`;
    }
    let html = `<div class="rpg-vs-stack endgame-teams-grid teams-count-${teams.length}">`;
    for (let i = 0; i < teams.length; i += 2) {
        const t1 = teams[i];
        const t2 = teams[i + 1];
        const pairIdx = Math.floor(i / 2);
        const roomLabel = _extractRoomLabel(t1.name, t2.name, pairIdx, isEn);
        let roomStarsHtml = "";
        const s1 = (t1.stars !== null && t1.stars !== undefined) ? Number(t1.stars) : null;
        const m1 = (t1.max_stars !== null && t1.max_stars !== undefined) ? Number(t1.max_stars) : null;
        if (s1 !== null && m1 !== null) {
            roomStarsHtml = `<span class="rpg-stamp ${s1 >= m1 ? 'is-gold-solid' : 'is-amber'}"><span><i class="fa-solid fa-star"></i> ${s1}/${m1}</span></span>`;
        }
        html += `
            <article class="rpg-vs-card">
                <div class="rpg-vs-card-head">
                    <div class="rpg-vs-card-title">
                        <span class="rpg-stamp is-accent"><span>0${pairIdx + 1}</span></span>
                        <span>${escapeHtml(roomLabel)}</span>
                    </div>
                    <div class="rpg-vs-card-meta">
                        ${roomStarsHtml}
                    </div>
                </div>
                <div class="rpg-vs-body">
                    ${renderEndgameTeamCard(t1, gameId, Boolean(roomStarsHtml))}
                    <div class="rpg-vs-divider" aria-hidden="true"><span class="rpg-vs-slash"><span>//</span></span></div>
                    ${renderEndgameTeamCard(t2, gameId, Boolean(roomStarsHtml))}
                </div>
            </article>
        `;
    }
    html += `</div>`;
    return html;
}

function renderEndgameTeamCard(team, gameId, starsInHead = false) {
    let charsHtml = "";
    if (team.characters && team.characters.length > 0) {
        charsHtml = `<div class="endgame-chars-row">${team.characters.map(c => renderEndgameCharTile(c, gameId)).join("")}</div>`;
    }

    const tacticalHtml = renderEndgameTacticalStrip(team, gameId);

    let monstersHtml = "";
    const filteredMonsters = Array.isArray(team.monsters)
        ? team.monsters.filter(m => !(team.boss && m && m.name && team.boss.name && m.name === team.boss.name))
        : [];
    if (filteredMonsters.length > 0) {
        monstersHtml = `<div class="endgame-enemies-row">`;
        filteredMonsters.forEach(m => {
            const mName = escapeHtml(m.name || (Boolean(window.isEn) ? "Enemy" : "Inimigo"));
            const mLvl = m.level ? ` (${Boolean(window.isEn) ? 'Lv.' : 'Nv.'}${escapeHtml(m.level)})` : "";
            const mIconUrl = _formatTacticalIconUrl(m.icon, 48);
            const iconPart = mIconUrl
                ? `<img class="endgame-enemy-icon" src="${escapeHtml(mIconUrl)}" alt="" width="15" height="15" loading="lazy" decoding="async" onerror="this.style.display='none'; if (this.nextElementSibling) this.nextElementSibling.style.display='inline-block';" /><i class="fa-solid fa-skull" style="display:none;"></i>`
                : `<i class="fa-solid fa-skull"></i>`;
            monstersHtml += `<span class="endgame-enemy-chip" title="${mName}${mLvl}">${iconPart} <span class="endgame-enemy-label">${mName}${mLvl}</span></span>`;
        });
        monstersHtml += `</div>`;
    }

    const isEn = Boolean(window.isEn);
    const perfPills = [];
    const sideTime = formatEndgameDuration(team.clear_time_seconds, team.clear_time_display);
    if (sideTime) {
        perfPills.push(`<span class="endgame-team-perf-pill is-time" title="${isEn ? "Clear Time" : "Tempo Feito"}"><i class="fa-solid fa-stopwatch"></i> ${escapeHtml(sideTime)}</span>`);
    }
    if (team.cycles_used !== null && team.cycles_used !== undefined && team.cycles_used !== "") {
        perfPills.push(`<span class="endgame-team-perf-pill is-cycles" title="${isEn ? "Cycles Used" : "Ciclos Gastos"}"><i class="fa-solid fa-clock-rotate-left"></i> ${escapeHtml(formatCyclesLabel(team.cycles_used, isEn))}</span>`);
    }
    if (team.score !== null && team.score !== undefined && team.score !== "") {
        const scoreFmt = Number(team.score).toLocaleString("pt-BR");
        if (!String(team.name || "").includes(scoreFmt) && !String(team.name || "").includes(String(team.score))) {
            perfPills.push(`<span class="endgame-team-perf-pill is-score" title="${isEn ? "Score" : "Pontuação"}"><i class="fa-solid fa-bolt"></i> ${scoreFmt}</span>`);
        }
    }
    if (team.action_value_used !== null && team.action_value_used !== undefined && team.action_value_used !== "") {
        perfPills.push(`<span class="endgame-team-perf-pill is-av" title="${isEn ? "Action Value Used" : "AV Gasto"}"><i class="fa-solid fa-gauge-high"></i> ${escapeHtml(team.action_value_used)} AV</span>`);
    }
    if (!starsInHead && team.stars !== null && team.stars !== undefined && team.max_stars !== null && team.max_stars !== undefined) {
        perfPills.push(`<span class="endgame-team-perf-pill is-stars" title="${isEn ? "Chamber Stars" : "Estrelas da Câmara"}"><i class="fa-solid fa-star"></i> ${escapeHtml(team.stars)}/${escapeHtml(team.max_stars)}</span>`);
    }

    if (team.team_cost !== null && team.team_cost !== undefined) {
        perfPills.push(`<span class="endgame-team-perf-pill is-cost eg-cost-badge" title="${isEn ? "Limited 5★ Team Cost" : "Cost de 5★ Limitados"}">${escapeHtml(team.team_cost)}-COST</span>`);
    }
    if (team.avg_rv_grade && team.avg_rv_grade !== "N/A") {
        const rvScoreFmt = Number(team.avg_rv_score || 0).toFixed(0);
        perfPills.push(`<span class="endgame-team-perf-pill is-rv ${_egRvGradeClass(team.avg_rv_grade)}" title="${isEn ? "Average Build RV" : "Média RV do Lado"}">RV ${escapeHtml(team.avg_rv_grade)} · ${rvScoreFmt}%</span>`);
    }

    return `
        <div class="endgame-team-node">
            <div class="endgame-team-node-header">
                <div class="endgame-team-title-left">

                    <span>${escapeHtml(formatEndgameTeamName(team.name))}</span>
                </div>
                <div class="endgame-team-meta-right">
                    ${perfPills.join("")}
                </div>
            </div>
            ${tacticalHtml}
            ${charsHtml}
            ${monstersHtml}
        </div>
    `;
}

// Deduplica requisições simultâneas de endgame (startup + loadRoster + polling chamavam em paralelo)
const _endgameInflight = {};
function loadEndgame(gameId) {
    if (_endgameInflight[gameId]) return _endgameInflight[gameId];
    _endgameInflight[gameId] = _loadEndgameImpl(gameId).finally(() => {
        _endgameInflight[gameId] = null;
    });
    return _endgameInflight[gameId];
}

async function _loadEndgameImpl(gameId) {
    const container = document.getElementById(`endgame-container-${gameId}`);
    if (!container) return;

    if (_endgameAbortCtrls[gameId]) _endgameAbortCtrls[gameId].abort();
    const ctrl = new AbortController();
    _endgameAbortCtrls[gameId] = ctrl;
    const reqId = ++_endgameReqSeq[gameId];

    if (!container.innerHTML.trim() || container.querySelector(".endgame-empty-state")) {
        container.innerHTML = `
            <div style="display: flex; flex-direction: column; gap: 14px; padding: 12px 0;">
                <div class="skeleton-row" style="height: 120px; flex-direction: column; align-items: flex-start; justify-content: space-around; padding: 16px;">
                    <div class="skeleton-line" style="width: 35%; height: 18px;"></div>
                    <div class="skeleton-line" style="width: 70%; height: 12px;"></div>
                </div>
            </div>
        `;
    }

    try {
        const res = await fetch(`/api/endgame/${gameId}?lang=${Boolean(window.isEn) ? "en" : "pt"}`, { signal: ctrl.signal });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = await res.json();
        if (reqId !== _endgameReqSeq[gameId]) return;
        renderEndgame(gameId, data);
    } catch (err) {
        if (err && err.name === "AbortError") return;
        if (reqId !== _endgameReqSeq[gameId]) return;
        console.error(`Erro ao carregar endgame de ${gameId}:`, err);
        if (container) {
            container.innerHTML = `
                <div class="endgame-empty-state">
                    <i class="fa-solid fa-triangle-exclamation" style="color: #f87171;"></i>
                    <p>Erro ao carregar dados de endgame.</p>
                    <span>${escapeHtml(err.message || "Tente sincronizar sua conta novamente.")}</span>
                    <sakuga-button class="endgame-empty-action-btn sk-sm" onclick="document.querySelector('.sync-game-btn[data-game=\\'${gameId}\\']')?.click()">
                        <i class="fa-solid fa-rotate"></i> Tentar Sincronizar
                    </sakuga-button>
                </div>
            `;
        }
    }
}

window.openEndgameExport = function(gameId, mode = "single") {
    const openModal = () => window.openEndgameCardExportModal?.(gameId, mode);
    if (typeof window.loadEndgameModules === "function") {
        window.loadEndgameModules().then(openModal).catch(() => {});
    } else {
        openModal();
    }
};

function _bindEndgameBoard(container, gameId) {
    const modeBar = container.querySelector(".endgame-mode-selector-bar");
    requestAnimationFrame(() => window.UiMotion?.revealActiveTab?.(modeBar, modeBar?.querySelector(".endgame-mode-tab-btn.active")));
    container.querySelectorAll("[data-eg-open-export]").forEach(btn => {
        btn.addEventListener("click", () => window.openEndgameExport(gameId, btn.getAttribute("data-eg-open-export")));
    });
}

function renderEndgame(gameId, data) {
    const container = document.getElementById(`endgame-container-${gameId}`);
    if (!container) return;

    const isEn = Boolean(window.isEn);
    const activeSub = activeEndgameSubtab[gameId] || "current";
    window.StageHeader?.sync();

    if (data && Array.isArray(data.reset_schedules)) {
        cachedEndgameData[gameId] = data;
        if (window.activeHudTab === "endgame" && gameId === window.activeGlobalGame) window.StageCast?.sync();
    }

    // Sub-abas que funcionam mesmo sem clear salvo no ciclo atual
    if (activeSub === "analytics") {
        container.innerHTML = `<div class="endgame-mission-board is-fullwidth"><div id="endgame-analytics-root-${gameId}"><div class="endgame-loading-spinner"><i class="fa-solid fa-spinner fa-spin"></i> ${isEn ? "Loading analytics..." : "Carregando analytics..."}</div></div></div>`;
        _bindEndgameBoard(container, gameId);
        const runAnalytics = () => window.loadEndgameAnalytics?.(gameId);
        if (typeof window.loadEndgameModules === "function") {
            window.loadEndgameModules().then(runAnalytics).catch(() => {});
        } else {
            runAnalytics();
        }
        return;
    }

    if (activeSub === "tools") {
        container.innerHTML = `<div class="endgame-mission-board is-fullwidth"><div id="endgame-tools-root-${gameId}"><div class="skeleton-box egt-sug-sk"></div><div class="skeleton-box egt-sug-sk"></div></div></div>`;
        _bindEndgameBoard(container, gameId);
        const runTools = () => window.renderEndgameTools?.(gameId);
        if (typeof window.loadEndgameModules === "function") {
            window.loadEndgameModules().then(runTools).catch(() => {});
        } else {
            runTools();
        }
        return;
    }

    if (!data || !data.has_data || !data.modes || data.modes.length === 0) {
        const gameNames = { hsr: "Honkai: Star Rail", genshin: "Genshin Impact", zzz: "Zenless Zone Zero" };
        const modeExamples = isEn ? {
            hsr: "Memory of Chaos (MoC), Pure Fiction or Apocalyptic Shadow",
            genshin: "Spiral Abyss or Imaginarium Theater",
            zzz: "Shiyu Defense or Deadly Assault"
        } : {
            hsr: "Caos da Memória (MoC), Ficção Pura ou Sombra Apocalíptica",
            genshin: "Abismo Espiral ou Teatro Imaginário",
            zzz: "Defesa Shiyu ou Assalto Mortal"
        };
        const emptyResetStripHtml = renderEndgameResetStrip(data?.reset_schedules || [], gameId);
        container.innerHTML = `
            <div class="endgame-mission-board is-fullwidth">
                ${emptyResetStripHtml}
                <div class="endgame-empty-state">
                    <i class="fa-solid fa-hourglass-half"></i>
                    <p>${isEn ? `No recent Endgame records collected for ${gameNames[gameId] || gameId.toUpperCase()}.` : `Nenhum registro de Endgame recente coletado para ${gameNames[gameId] || gameId.toUpperCase()}.`}</p>
                    <span>${isEn ? `Clear stages of ${modeExamples[gameId] || "Endgame"} in-game and sync your Roster to view teams and scores here!` : `Conclua andares do ${modeExamples[gameId] || "Endgame"} no jogo e sincronize seu Roster para visualizar os times e pontuações aqui!`}</span>
                    <div style="display: flex; gap: 10px; justify-content: center; flex-wrap: wrap; margin-top: 12px;">
                        <sakuga-button class="endgame-empty-action-btn sk-sm" onclick="document.querySelector('.sync-game-btn[data-game=\\'${gameId}\\']')?.click()">
                            <i class="fa-solid fa-rotate"></i> ${isEn ? `Sync ${gameId.toUpperCase()} Now` : `Sincronizar ${gameId.toUpperCase()} Agora`}
                        </sakuga-button>
                        <sakuga-button class="endgame-empty-action-btn sk-sm sk-accent-cyan" onclick="window.switchEndgameSubtab('${gameId}', 'tools')">
                            <i class="fa-solid fa-people-group"></i> ${isEn ? "Build teams" : "Montar times"}
                        </sakuga-button>
                    </div>
                </div>
            </div>
        `;
        _bindEndgameBoard(container, gameId);
        if (emptyResetStripHtml) ensureEndgameCountdownTicker();
        return;
    }

    cachedEndgameData[gameId] = data;

    // Aplica seleção pendente disparada pelo Radar Unificado de Resets
    if (_pendingEndgameModeId[gameId] && Array.isArray(data.modes) && data.modes.length > 0) {
        const targetIdx = data.modes.findIndex(m => m && m.id === _pendingEndgameModeId[gameId]);
        if (targetIdx >= 0) {
            activeEndgameView[gameId] = "single";
            activeEndgameModeIdx[gameId] = targetIdx;
        }
        _pendingEndgameModeId[gameId] = null;
    }

    const totalStars = data.modes ? data.modes.reduce((acc, m) => acc + (typeof m.stars === 'number' && !m.cycle_ended ? m.stars : 0), 0) : 0;
    const maxTotalStars = data.modes ? data.modes.reduce((acc, m) => acc + (typeof m.max_stars === 'number' ? m.max_stars : 0), 0) : 0;

    const currentView = activeEndgameView[gameId] === "all" ? "all" : "single";
    const currentIdx = Math.min(activeEndgameModeIdx[gameId] || 0, Math.max(0, (data.modes ? data.modes.length - 1 : 0)));
    let starsDisplay = `${totalStars}★`;
    if (maxTotalStars > 0) starsDisplay = `${totalStars}/${maxTotalStars}★`;

    const schedMap = {};
    (data.reset_schedules || []).forEach(s => {
        if (s && s.id) schedMap[s.id] = s;
    });

    // Seletor horizontal de modos no topo (sem sidebar lateral espremendo os 3 lados do HSR)
    const modePillsHtml = `
        <div class="endgame-mode-selector-bar is-top-strip">
            ${data.modes.map((mode, idx) => {
                const displayName = formatEndgameModeName(mode.name);
                const iconHtml = renderEndgameModeIcon(mode.id, mode.icon, "sm", displayName);
                const starPill = (!mode.cycle_ended && mode.stars !== null && mode.stars !== undefined && mode.stars !== "?")
                    ? `<span class="tab-star-pill"><i class="fa-solid fa-star"></i> ${mode.stars}${mode.max_stars ? `/${mode.max_stars}` : ''}</span>`
                    : "";
                const sched = schedMap[mode.id];
                const cdHtml = (sched && sched.reset_at)
                    ? `<span class="endgame-top-cd endgame-countdown-value" data-reset-at="${escapeHtml(sched.reset_at)}">${formatEndgameCountdown(sched.reset_at, isEn).text}</span>`
                    : "";
                const isActive = (currentView === "single" && idx === currentIdx) ? "active" : "";
                return `
                    <button type="button" class="endgame-mode-tab-btn ${isActive}" data-mode-idx="${idx}" data-game="${gameId}">
                        ${iconHtml}
                        <span>${escapeHtml(displayName)}</span>
                        ${starPill}
                        ${cdHtml}
                    </button>
                `;
            }).join("")}
            <button type="button" class="endgame-mode-tab-btn ${currentView === "all" ? "active" : ""}" data-mode-idx="all" data-game="${gameId}">
                <i class="fa-solid fa-list-ul"></i>
                <span>${isEn ? "All Modes" : "Todos os Modos"}</span>
                <span class="tab-star-pill">${escapeHtml(starsDisplay)}</span>
            </button>
            <button type="button" class="eg-export-mini-btn" data-eg-open-export="dossier" data-game="${gameId}" title="${isEn ? "Export full cycle dossier (2400×1350)" : "Exportar dossiê completo do ciclo (2400×1350)"}">
                <i class="fa-solid fa-layer-group"></i>
                <span>${isEn ? "Full Dossier" : "Dossiê Completo"}</span>
            </button>
        </div>
    `;

    let heroHtml = "";
    let contentHtml = "";

    if (currentView === "all") {
        let overviewCardsHtml = `<div class="endgame-overview-matrix">`;
        data.modes.forEach((mode) => {
            const displayName = formatEndgameModeName(mode.name);
            const iconHtml = renderEndgameModeIcon(mode.id, mode.icon, "md", displayName);
            const modeMetrics = renderModePerformanceChips(mode, isEn, true);
            const teamsListHtml = renderEndgameTeamsGrid(mode.teams || [], gameId);

            overviewCardsHtml += `
                <div class="endgame-overview-mode-card">
                    <div class="endgame-overview-card-header">
                        <div class="endgame-overview-title">
                            ${iconHtml}
                            <span>${escapeHtml(displayName)}</span>
                            ${mode.badge ? `<span class="rpg-stamp is-muted"><span>${escapeHtml(mode.badge)}</span></span>` : ""}
                            ${mode.stage ? `<span class="endgame-mode-stage-desc">${escapeHtml(formatEndgameStage(mode.stage))}</span>` : ""}
                        </div>
                        <div class="endgame-metrics-group">
                            ${modeMetrics}
                        </div>
                    </div>
                    ${teamsListHtml}
                </div>
            `;
        });
        overviewCardsHtml += `</div>`;
        contentHtml = overviewCardsHtml;
    } else {
        // VISÃO FOCADA: STAGE HERO DO MODO SELECIONADO + BLOCOS VS LADO 1 // LADO 2
        const activeMode = data.modes[currentIdx];
        const activeDisplayName = formatEndgameModeName(activeMode.name);
        const activeIconHtml = renderEndgameModeIcon(activeMode.id, activeMode.icon, "lg", activeDisplayName);
        const teamsHtml = renderEndgameTeamsGrid(activeMode.teams || [], gameId);

        const heroKpis = [];
        const mlHero = String(activeMode.metric_label || "").toLowerCase();
        const hasMetricVal = activeMode.metric_value !== null && activeMode.metric_value !== undefined && activeMode.metric_value !== "" && activeMode.metric_value !== "?" && activeMode.metric_value !== "None";
        const metricIsCycles = mlHero.includes("ciclo") || mlHero.includes("rodada") || mlHero.includes("cycle") || mlHero.includes("round");
        const metricIsScore = mlHero.includes("pontuação") || mlHero.includes("score");
        let pushedCycles = false;
        if (activeMode.score !== null && activeMode.score !== undefined && activeMode.score !== "") {
            heroKpis.push(`<div class="rpg-hero-kpi"><span class="rpg-hero-kpi-val">${Number(activeMode.score).toLocaleString("pt-BR")}</span><span class="rpg-hero-kpi-lbl">${isEn ? "Score" : "Pontuação"}</span></div>`);
        } else if (hasMetricVal && metricIsScore) {
            heroKpis.push(`<div class="rpg-hero-kpi"><span class="rpg-hero-kpi-val">${escapeHtml(activeMode.metric_value)}</span><span class="rpg-hero-kpi-lbl">${isEn ? "Score" : "Pontuação"}</span></div>`);
        }
        if (hasMetricVal && metricIsCycles) {
            heroKpis.push(`<div class="rpg-hero-kpi"><span class="rpg-hero-kpi-val is-cycles">${escapeHtml(activeMode.metric_value)}</span><span class="rpg-hero-kpi-lbl">${isEn ? "Cycles" : "Ciclos"}</span></div>`);
            pushedCycles = true;
        } else if (activeMode.cycles_used !== null && activeMode.cycles_used !== undefined && activeMode.cycles_used !== "") {
            heroKpis.push(`<div class="rpg-hero-kpi"><span class="rpg-hero-kpi-val is-cycles">${escapeHtml(activeMode.cycles_used)}</span><span class="rpg-hero-kpi-lbl">${isEn ? "Cycles" : "Ciclos"}</span></div>`);
            pushedCycles = true;
        } else if (activeMode.rounds !== null && activeMode.rounds !== undefined && activeMode.rounds !== "") {
            heroKpis.push(`<div class="rpg-hero-kpi"><span class="rpg-hero-kpi-val is-cycles">${escapeHtml(activeMode.rounds)}</span><span class="rpg-hero-kpi-lbl">${isEn ? "Cycles / Acts" : "Ciclos / Atos"}</span></div>`);
            pushedCycles = true;
        }
        if (!pushedCycles) {
            const totalCycles = (activeMode.teams || []).reduce((acc, t) => acc + (Number(t.cycles_used) || 0), 0);
            if (totalCycles > 0) {
                heroKpis.push(`<div class="rpg-hero-kpi"><span class="rpg-hero-kpi-val is-cycles">${totalCycles}</span><span class="rpg-hero-kpi-lbl">${isEn ? "Cycles Used" : "Ciclos Gastos"}</span></div>`);
            }
        }
        if (activeMode.action_value_used) {
            heroKpis.push(`<div class="rpg-hero-kpi"><span class="rpg-hero-kpi-val">${escapeHtml(activeMode.action_value_used)} AV</span><span class="rpg-hero-kpi-lbl">${isEn ? "AV Used" : "AV Gasto"}</span></div>`);
        }
        const heroTimeStr = formatEndgameDuration(activeMode.clear_time_seconds, activeMode.clear_time_display);
        if (heroTimeStr) {
            heroKpis.push(`<div class="rpg-hero-kpi"><span class="rpg-hero-kpi-val">${escapeHtml(heroTimeStr)}</span><span class="rpg-hero-kpi-lbl">${isEn ? "Clear Time" : "Tempo"}</span></div>`);
        }
        const battles = activeMode.total_battles || activeMode.battle_num;
        const wins = activeMode.total_wins ?? activeMode.win_times;
        if (battles && wins !== null && wins !== undefined && wins !== "") {
            heroKpis.push(`<div class="rpg-hero-kpi"><span class="rpg-hero-kpi-val">${escapeHtml(wins)}/${escapeHtml(battles)}</span><span class="rpg-hero-kpi-lbl">${isEn ? "Wins" : "Vitórias"}</span></div>`);
        }
        // Ciclos na frente: é o número que se compara entre temporadas
        heroKpis.sort((a, b) => Number(b.includes("is-cycles")) - Number(a.includes("is-cycles")));

        heroHtml = `
            <section class="rpg-stage-hero endgame-hero-banner">
                <div class="endgame-hero-title-row">
                    ${activeIconHtml}
                    <div>
                        <h2 class="rpg-stage-hero-title">${escapeHtml(activeDisplayName)}</h2>
                        <p class="rpg-stage-hero-sub">${escapeHtml([activeMode.cycle_ended ? (isEn ? "Previous cycle" : "Ciclo anterior") : "", activeMode.stage ? formatEndgameStage(activeMode.stage) : ""].filter(Boolean).join(" · "))}</p>
                    </div>
                </div>
                ${heroKpis.length ? `<div class="rpg-hero-kpi-strip">${heroKpis.join("")}</div>` : ""}
            </section>
        `;

        contentHtml = `
            <div class="endgame-active-mode-pane">
                ${teamsHtml}
            </div>
        `;
    }

    container.innerHTML = `<div class="endgame-mission-board is-fullwidth">${modePillsHtml}<div class="endgame-mission-stage">${heroHtml}${contentHtml}</div></div>`;
    _bindEndgameBoard(container, gameId);
    window.UiMotion?.applyStagger(container, ".rpg-vs-card, .endgame-overview-mode-card", 12);
    ensureEndgameCountdownTicker();

    // Configura cliques nos botões da barra de modos
    container.querySelectorAll(".endgame-mode-tab-btn").forEach(btn => {
        btn.addEventListener("click", () => {
            const modeIdxAttr = btn.getAttribute("data-mode-idx");
            if (modeIdxAttr === "all") {
                activeEndgameView[gameId] = "all";
            } else {
                activeEndgameView[gameId] = "single";
                activeEndgameModeIdx[gameId] = parseInt(modeIdxAttr, 10);
            }
            renderEndgame(gameId, cachedEndgameData[gameId]);
        });
    });

    // Configura cliques nos mini-cards para abrir o Build Inspector
    container.querySelectorAll(".endgame-char-mini").forEach(miniBtn => {
        miniBtn.addEventListener("click", (e) => {
            e.stopPropagation();
            const charName = miniBtn.getAttribute("data-char-name");
            if (!charName) return;

            const found = (globalRoster[gameId] || []).find(c => (c.name || "").toLowerCase() === charName.toLowerCase());
            if (found) {
                inspectCharacter(gameId, found);
            } else {
                const quickChar = {
                    name: charName,
                    level: 80,
                    rarity: 5,
                    element: "fire",
                    icon: `/assets/${gameId}_icon.png`,
                    rank_str: "E0"
                };
                inspectCharacter(gameId, quickChar);
            }
        });
    });
}

// ==========================================================================
// RADAR UNIFICADO DE RESETS NA HOME (7 MODOS + DIÁRIO 04:00 / SEMANAL SEG 04:00)
// ==========================================================================
function loadHomeResetRadar(forceRefresh = false) {
    if (_resetRadarInflight && !forceRefresh) return _resetRadarInflight;
    _resetRadarInflight = fetch(`/api/endgame/reset-radar?lang=${window.isEn ? "en" : "pt"}`)
        .then(res => {
            if (!res.ok) throw new Error(`HTTP ${res.status}`);
            return res.json();
        })
        .catch(err => {
            console.error("[RADAR] Erro ao carregar o cronograma de resets:", err);
            return null;
        })
        .then(data => {
            _resetRadarInflight = null;
            window.dispatchEvent(new CustomEvent("app:resetRadarLoaded", { detail: data }));
        });
    return _resetRadarInflight;
}

function navigateToBannerSimulator(gameId, characterName) {
    const cleanGame = String(gameId || "genshin").toLowerCase().trim();
    const targetChar = String(characterName || "").trim();

    if (typeof window.setGlobalGame === "function" && ["zzz", "genshin", "hsr"].includes(cleanGame)) {
        window.setGlobalGame(cleanGame, { animate: false, refreshActiveTab: false });
    }
    if (typeof window.navigateToHudTab === "function") {
        window.navigateToHudTab("gacha");
    } else {
        const gachaNavBtn = document.querySelector('.nav-btn[data-tab="gacha"]');
        if (gachaNavBtn) gachaNavBtn.click();
    }

    const applyTarget = () => {
        if (typeof window.prefillGachaBannerTarget === "function") {
            window.prefillGachaBannerTarget(cleanGame, targetChar, "character");
        }
    };

    if (typeof window.loadGachaModules === "function") {
        window.loadGachaModules().then(applyTarget).catch(() => {});
    } else {
        setTimeout(applyTarget, 150);
    }
}

function navigateToEndgameMode(gameId, modeId) {
    const cleanGame = String(gameId || "").toLowerCase().trim();
    if (!["hsr", "genshin", "zzz"].includes(cleanGame)) return;

    if (typeof window.setGlobalGame === "function") {
        window.setGlobalGame(cleanGame, { animate: false, refreshActiveTab: false });
    }
    if (typeof window.navigateToHudTab === "function") {
        window.navigateToHudTab("endgame", { gameId: cleanGame });
    } else {
        const navBtn = document.querySelector(`.nav-btn[data-tab="${cleanGame}"]`);
        if (navBtn) navBtn.click();
        if (typeof window.activateGameSubview === "function") {
            window.activateGameSubview(cleanGame, "endgame");
        }
    }

    // 3. Foca no modo específico (se já carregado) ou agenda foco assim que terminar o fetch
    if (modeId) {
        activeEndgameSubtab[cleanGame] = "current";
        activeEndgameView[cleanGame] = "single";
        const cached = cachedEndgameData[cleanGame];
        if (cached && Array.isArray(cached.modes) && cached.modes.length > 0) {
            const idx = cached.modes.findIndex(m => m && m.id === modeId);
            if (idx >= 0) {
                activeEndgameModeIdx[cleanGame] = idx;
            }
            _pendingEndgameModeId[cleanGame] = null;
            renderEndgame(cleanGame, cached);
        } else {
            _pendingEndgameModeId[cleanGame] = modeId;
            loadEndgame(cleanGame);
        }
    } else if (!cachedEndgameData[cleanGame]) {
        loadEndgame(cleanGame);
    }

    // 4. Rola suavemente até o painel de endgame
    const endgameView = document.getElementById(`view-endgame-${cleanGame}`);
    if (endgameView) {
        requestAnimationFrame(() => {
            endgameView.scrollIntoView({ behavior: "smooth", block: "start" });
        });
    }
}

// Exposição explícita para compatibilidade com handlers inline HTML e outros módulos
if (typeof _endgameInflight !== 'undefined') window._endgameInflight = _endgameInflight;
if (typeof _loadEndgameImpl !== 'undefined') window._loadEndgameImpl = _loadEndgameImpl;
if (typeof activeEndgameModeIdx !== 'undefined') window.activeEndgameModeIdx = activeEndgameModeIdx;
if (typeof activeEndgameView !== 'undefined') window.activeEndgameView = activeEndgameView;
if (typeof activeEndgameSubtab !== 'undefined') window.activeEndgameSubtab = activeEndgameSubtab;
if (typeof cachedEndgameData !== 'undefined') window.cachedEndgameData = cachedEndgameData;
if (typeof getEndgameModeIcon !== 'undefined') window.getEndgameModeIcon = getEndgameModeIcon;
if (typeof loadEndgame !== 'undefined') window.loadEndgame = loadEndgame;
if (typeof loadHomeResetRadar !== 'undefined') window.loadHomeResetRadar = loadHomeResetRadar;
if (typeof navigateToBannerSimulator !== 'undefined') window.navigateToBannerSimulator = navigateToBannerSimulator;
if (typeof navigateToEndgameMode !== 'undefined') window.navigateToEndgameMode = navigateToEndgameMode;
if (typeof normalizeEndgameChar !== 'undefined') window.normalizeEndgameChar = normalizeEndgameChar;
if (typeof renderEndgame !== 'undefined') window.renderEndgame = renderEndgame;
if (typeof renderEndgameTeamCard !== 'undefined') window.renderEndgameTeamCard = renderEndgameTeamCard;
if (typeof renderHomeResetRadar !== 'undefined') window.renderHomeResetRadar = renderHomeResetRadar;
if (typeof tickEndgameCountdowns !== 'undefined') window.tickEndgameCountdowns = tickEndgameCountdowns;


(function setupEndgameTacticalTooltipPortal() {
    if (document.body?.dataset?.egTacTipBound) return;
    const ensureEl = () => {
        let el = document.getElementById("endgame-tactical-floating-tooltip");
        if (!el) {
            el = document.createElement("div");
            el.id = "endgame-tactical-floating-tooltip";
            el.className = "endgame-tactical-tooltip";
            el.setAttribute("role", "tooltip");
            document.body.appendChild(el);
        }
        return el;
    };
    const hideTip = () => {
        const el = document.getElementById("endgame-tactical-floating-tooltip");
        if (el) el.classList.remove("visible");
    };
    const showTipFor = (trigger) => {
        const tpl = trigger?.querySelector(".endgame-tactical-tooltip");
        if (!tpl) return;
        const el = ensureEl();
        el.innerHTML = tpl.innerHTML;
        el.classList.add("visible");
        const rect = trigger.getBoundingClientRect();
        const tipW = el.offsetWidth || 240;
        const tipH = el.offsetHeight || 72;
        const margin = 10;
        const gap = 8;
        let top = rect.top - tipH - gap;
        if (top < margin) {
            top = rect.bottom + gap;
        }
        top = Math.min(Math.max(margin, top), Math.max(margin, window.innerHeight - tipH - margin));
        let left = rect.left;
        if (left + tipW + margin > window.innerWidth) {
            left = window.innerWidth - tipW - margin;
        }
        left = Math.max(margin, left);
        el.style.left = `${Math.round(left)}px`;
        el.style.top = `${Math.round(top)}px`;
    };

    const bind = () => {
        if (!document.body || document.body.dataset.egTacTipBound) return;
        document.body.dataset.egTacTipBound = "true";
        let activeTrigger = null;
        document.addEventListener("pointerover", (e) => {
            if (e.pointerType && e.pointerType !== "mouse") return;
            const trigger = e.target.closest?.(".endgame-boss-pill, .endgame-buff-chip");
            if (!trigger || trigger === activeTrigger) return;
            activeTrigger = trigger;
            showTipFor(trigger);
        });
        document.addEventListener("pointerout", (e) => {
            if (!activeTrigger) return;
            const rel = e.relatedTarget;
            if (rel && activeTrigger.contains(rel)) return;
            if (e.target.closest?.(".endgame-boss-pill, .endgame-buff-chip") === activeTrigger) {
                activeTrigger = null;
                hideTip();
            }
        });
        document.addEventListener("focusin", (e) => {
            const trigger = e.target.closest?.(".endgame-boss-pill, .endgame-buff-chip");
            if (!trigger) return;
            activeTrigger = trigger;
            showTipFor(trigger);
        });
        document.addEventListener("focusout", (e) => {
            if (e.target.closest?.(".endgame-boss-pill, .endgame-buff-chip")) {
                activeTrigger = null;
                hideTip();
            }
        });
        window.addEventListener("scroll", () => {
            if (activeTrigger) {
                activeTrigger = null;
                hideTip();
            }
        }, { capture: true, passive: true });
    };
    if (document.body) bind();
    else document.addEventListener("DOMContentLoaded", bind, { once: true });
})();

window.addEventListener("app:languageChanged", () => {
    ["hsr", "genshin", "zzz"].forEach(gId => {
        if (typeof cachedEndgameData !== "undefined" && cachedEndgameData[gId]) {
            renderEndgame(gId, cachedEndgameData[gId]);
        }
    });
    loadHomeResetRadar(true);
});

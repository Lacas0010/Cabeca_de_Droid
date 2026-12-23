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
let _cachedResetRadar = null;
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
    const clean = ["current", "analytics", "tools", "team_matcher"].includes(subtab) ? subtab : "current";
    activeEndgameSubtab[gameId] = clean;
    if (clean === "team_matcher") {
        activeEndgameView[gameId] = "team_matcher";
    } else if (clean === "current" && activeEndgameView[gameId] === "team_matcher") {
        activeEndgameView[gameId] = "single";
    }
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
    if (!Boolean(window.isEn) || !stage) return stage;
    let s = String(stage);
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

function formatEndgameRole(role) {
    if (!role) return role;
    if (!window.isEn) return String(role).replace(" (Stun)", "");
    const rLower = String(role).toLowerCase().trim();
    const roleMap = {
        'dps principal': 'Main DPS',
        'dps': 'DPS',
        'sub-dps': 'Sub-DPS',
        'suporte': 'Support',
        'sustentação': 'Sustain',
        'sustentacao': 'Sustain',
        'amplificador': 'Buffer',
        'atordoador': 'Stunner',
        'anomalia': 'Anomaly',
        'defesa': 'Defense',
        'ataque': 'Attack',
        'buffer': 'Buffer',
        'debuffer': 'Debuffer',
        'healer': 'Healer',
        'shielder': 'Shielder'
    };
    return roleMap[rLower] || role;
}

function formatSynergyReason(reason) {
    if (!Boolean(window.isEn) || !reason) return reason;
    let r = String(reason);
    return r.replace(/Mesmo papel tático/gi, 'Same tactical role')
            .replace(/e mesmo elemento/gi, 'and same element')
            .replace(/já preparado/gi, 'battle-ready')
            .replace(/Substituto BiS/gi, 'BiS Substitute')
            .replace(/Opção Viável/gi, 'Viable Option')
            .replace(/Sinergia de Elemento/gi, 'Element Synergy')
            .replace(/Mesmo Elemento/gi, 'Same Element')
            .replace(/Mesma Função/gi, 'Same Role')
            .replace(/Nv\.\s*/gi, 'Lv. ');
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

function renderModeResetChip(resetAtIso, isEn) {
    if (!resetAtIso) return "";
    const cd = formatEndgameCountdown(resetAtIso, isEn);
    const tooltip = formatResetDateTooltip(resetAtIso, isEn);
    const prefix = isEn ? "Resets in" : "Reseta em";
    return `
        <span class="endgame-metric-chip reset-countdown countdown-${cd.state}" title="${escapeHtml(tooltip)}">
            <i class="fa-regular fa-clock"></i>
            <span class="endgame-reset-prefix">${prefix}</span>
            <strong class="endgame-countdown-value" data-reset-at="${escapeHtml(resetAtIso)}">${escapeHtml(cd.text)}</strong>
        </span>
    `;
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
                    <span class="endgame-countdown-value" ${sched.reset_at ? `data-reset-at="${escapeHtml(sched.reset_at)}"` : ""}>${estTag}${escapeHtml(cd.text)}</span>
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
    const nodes = document.querySelectorAll(".endgame-countdown-value[data-reset-at]");
    if (!nodes.length) return;
    const isEn = Boolean(window.isEn);
    nodes.forEach((el) => {
        const iso = el.getAttribute("data-reset-at");
        if (!iso) return;
        const cd = formatEndgameCountdown(iso, isEn);
        const prefixTag = el.querySelector(".endgame-reset-source-tag");
        if (prefixTag) {
            el.innerHTML = `${prefixTag.outerHTML}${cd.text}`;
        } else {
            el.textContent = cd.text;
        }
        const host = el.closest(".endgame-reset-card, .endgame-metric-chip.reset-countdown, .reset-radar-item, .reset-cycle-pill, .banner-reset-item");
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
    if (mode.stars !== null && mode.stars !== undefined && mode.stars !== "?") {
        const starText = compact
            ? `${mode.stars}${mode.max_stars ? `/${mode.max_stars}` : ""}`
            : `${mode.stars}${mode.max_stars ? `/${mode.max_stars}` : ""} ${isEn ? "Stars" : "Estrelas"}`;
        chips += `
            <span class="endgame-metric-chip gold-stars" title="${isEn ? "Stars" : "Estrelas"}">
                <i class="fa-solid fa-star"></i> ${escapeHtml(starText)}
            </span>
        `;
    }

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

    if (mode.reset_at) {
        chips += renderModeResetChip(mode.reset_at, isEn);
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
        avatarSrc = `/api/proxy_image?url=${encodeURIComponent(avatarSrc)}&w=80&format=webp`;
    } else if (avatarSrc.includes("/api/proxy_image?") && !avatarSrc.includes("&w=")) {
        avatarSrc = `${avatarSrc}&w=80&format=webp`;
    }
    const rankBadge = char.rank_str ? `<span class="endgame-char-rank-badge">${escapeHtml(char.rank_str)}</span>` : "";
    const rvGrade = char.rv_grade && char.rv_grade !== "N/A" ? String(char.rv_grade).toUpperCase() : "";
    const rvBadge = rvGrade
        ? `<span class="endgame-char-rv-badge ${_egRvGradeClass(rvGrade)}" title="RV ${char.rv_score || 0}%">${escapeHtml(rvGrade)}</span>`
        : "";
    const weapIconRaw = char.weapon_icon ? _formatTacticalIconUrl(char.weapon_icon, 48) : "";
    const weapMini = weapIconRaw
        ? `<img src="${escapeHtml(weapIconRaw)}" class="endgame-char-weapon-mini" width="16" height="16" loading="lazy" decoding="async" onerror="this.style.display='none';" alt="${escapeHtml(char.weapon_name || '')}" title="${escapeHtml(char.weapon_name || '')}">`
        : "";
    const endgameCharName = typeof formatCharacterName === 'function' ? formatCharacterName(char.name) : char.name;
    const isEn = Boolean(window.isEn);
    const elemIconUrl = (elemKey && elemKey !== "bangboo")
        ? (typeof getElementIconUrl === 'function' ? getElementIconUrl(gameId, char.element || elemKey) : `/assets/elements/${gameId}_${elemKey}.png?v=2`)
        : "";
    return `
        <div class="endgame-char-mini ${elemClass} ${rarityClass}" data-char-name="${escapeHtml(char.name)}" title="${escapeHtml(endgameCharName)} (${isEn ? 'Lv.' : 'Nv.'} ${char.level || 80})${rvGrade ? ` • RV ${escapeHtml(rvGrade)} (${char.rv_score || 0}%)` : ''} • ${isEn ? 'Inspect Build' : 'Inspecionar Build'}">
            <div class="endgame-char-avatar-box">
                <img src="${escapeHtml(avatarSrc)}" class="endgame-char-avatar" width="44" height="44" loading="lazy" decoding="async" onerror="this.onerror=null; this.src='${fallbackIcon}';" alt="${escapeHtml(endgameCharName)}">
                ${elemIconUrl ? `<img src="${escapeHtml(elemIconUrl)}" class="endgame-char-elem-icon" width="15" height="15" loading="lazy" decoding="async" onerror="this.style.display='none';" alt="">` : ""}
                ${weapMini}
                ${rvBadge}
                ${rankBadge}
            </div>
            <span class="endgame-char-name-label">${escapeHtml(endgameCharName)}</span>
            <span class="endgame-char-lvl-label">${isEn ? 'Lv.' : 'Nv.'} ${char.level || 80}</span>
        </div>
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
                        <span class="rpg-stamp is-muted"><span>${isEn ? "SIDE 1 // SIDE 2" : "LADO 1 // LADO 2"}</span></span>
                    </div>
                </div>
                <div class="rpg-vs-body">
                    ${renderEndgameTeamCard(t1, gameId)}
                    <div class="rpg-vs-divider" aria-hidden="true"><span class="rpg-vs-slash"><span>//</span></span></div>
                    ${renderEndgameTeamCard(t2, gameId)}
                </div>
            </article>
        `;
    }
    html += `</div>`;
    return html;
}

function renderEndgameTeamCard(team, gameId) {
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
    if (team.stars !== null && team.stars !== undefined && team.max_stars !== null && team.max_stars !== undefined) {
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
                    <span class="endgame-side-dot"></span>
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

function _buildEndgameSubtabBar(gameId, activeSub, isEn) {
    const tabs = [
        { id: "current", icon: "fa-flag-checkered", label: isEn ? "Current Cycle" : "Ciclo Atual" },
        { id: "analytics", icon: "fa-chart-line", label: isEn ? "Analytics & MVPs" : "Analytics & MVPs" },
        { id: "tools", icon: "fa-screwdriver-wrench", label: gameId === "hsr" ? (isEn ? "Planner & AV" : "Planejador & AV") : (isEn ? "Draft Planner" : "Planejador") },
        { id: "team_matcher", icon: "fa-people-group", label: "Team Matcher" },
    ];
    return `
        <div class="eg-subtab-bar-wrap">
            <div class="eg-subtab-bar" role="tablist" data-game="${gameId}">
                ${tabs.map(t => `
                    <button type="button" role="tab" aria-selected="${activeSub === t.id ? "true" : "false"}"
                        class="eg-subtab-btn ${activeSub === t.id ? "active" : ""}" data-eg-subtab="${t.id}" data-game="${gameId}">
                        <i class="fa-solid ${t.icon}"></i>
                        <span>${escapeHtml(t.label)}</span>
                    </button>
                `).join("")}
            </div>
            <div class="eg-subtab-actions">
                <button type="button" class="eg-export-hd-btn" data-eg-open-export="single" data-game="${gameId}">
                    <i class="fa-solid fa-image"></i>
                    <span>${isEn ? "Export Clear Card HD" : "Exportar Clear Card HD"}</span>
                </button>
            </div>
        </div>
    `;
}

function _bindEndgameSubtabBar(container, gameId) {
    const bar = container.querySelector(".eg-subtab-bar");
    const activeBtn = bar?.querySelector(".eg-subtab-btn.active");
    if (bar && window.UiMotion?.updateInkBar) {
        window.UiMotion.updateInkBar(bar, activeBtn);
        requestAnimationFrame(() => window.UiMotion.updateInkBar(bar, activeBtn));
    }
    const modeBar = container.querySelector(".endgame-mode-selector-bar");
    requestAnimationFrame(() => window.UiMotion?.revealActiveTab?.(modeBar, modeBar?.querySelector(".endgame-mode-tab-btn.active")));
    container.querySelectorAll(".eg-subtab-btn").forEach(btn => {
        btn.addEventListener("click", () => {
            _switchEndgameSubtab(gameId, btn.getAttribute("data-eg-subtab"));
        });
    });
    container.querySelectorAll("[data-eg-open-export]").forEach(btn => {
        btn.addEventListener("click", () => {
            const mode = btn.getAttribute("data-eg-open-export") || "single";
            const openModal = () => window.openEndgameCardExportModal?.(gameId, mode);
            if (typeof window.loadEndgameModules === "function") {
                window.loadEndgameModules().then(openModal).catch(() => {});
            } else {
                openModal();
            }
        });
    });
}

function renderEndgame(gameId, data) {
    const container = document.getElementById(`endgame-container-${gameId}`);
    const badgeEl = document.getElementById(`endgame-badge-${gameId}`);
    if (!container) return;

    const isEn = Boolean(window.isEn);
    const activeSub = activeEndgameSubtab[gameId] || (activeEndgameView[gameId] === "team_matcher" ? "team_matcher" : "current");
    const subtabBarHtml = _buildEndgameSubtabBar(gameId, activeSub, isEn);

    if (data && Array.isArray(data.reset_schedules)) {
        cachedEndgameData[gameId] = data;
    }

    // Sub-abas que funcionam mesmo sem clear salvo no ciclo atual
    if (activeSub === "analytics") {
        container.innerHTML = `<div class="endgame-mission-board is-fullwidth">${subtabBarHtml}<div id="endgame-analytics-root-${gameId}"><div class="endgame-loading-spinner"><i class="fa-solid fa-spinner fa-spin"></i> ${isEn ? "Loading analytics..." : "Carregando analytics..."}</div></div></div>`;
        _bindEndgameSubtabBar(container, gameId);
        const runAnalytics = () => window.loadEndgameAnalytics?.(gameId);
        if (typeof window.loadEndgameModules === "function") {
            window.loadEndgameModules().then(runAnalytics).catch(() => {});
        } else {
            runAnalytics();
        }
        return;
    }

    if (activeSub === "tools") {
        container.innerHTML = `<div class="endgame-mission-board is-fullwidth">${subtabBarHtml}<div id="endgame-tools-root-${gameId}"></div></div>`;
        _bindEndgameSubtabBar(container, gameId);
        const runTools = () => window.renderEndgameTools?.(gameId);
        if (typeof window.loadEndgameModules === "function") {
            window.loadEndgameModules().then(runTools).catch(() => {});
        } else {
            runTools();
        }
        return;
    }

    if (activeSub === "team_matcher") {
        container.innerHTML = `<div class="endgame-mission-board is-fullwidth">${subtabBarHtml}<div id="team-matcher-container-${gameId}"><div class="endgame-loading-spinner"><i class="fa-solid fa-spinner fa-spin"></i> ${isEn ? "Loading team compatibility..." : "Carregando compatibilidade de equipes..."}</div></div></div>`;
        _bindEndgameSubtabBar(container, gameId);
        renderTeamMatcher(gameId);
        return;
    }

    if (!data || !data.has_data || !data.modes || data.modes.length === 0) {
        if (badgeEl) badgeEl.innerText = isEn ? "No Data" : "Sem Dados";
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
                ${subtabBarHtml}
                ${emptyResetStripHtml}
                <div class="endgame-empty-state">
                    <i class="fa-solid fa-hourglass-half"></i>
                    <p>${isEn ? `No recent Endgame records collected for ${gameNames[gameId] || gameId.toUpperCase()}.` : `Nenhum registro de Endgame recente coletado para ${gameNames[gameId] || gameId.toUpperCase()}.`}</p>
                    <span>${isEn ? `Clear stages of ${modeExamples[gameId] || "Endgame"} in-game and sync your Roster to view teams and scores here!` : `Conclua andares do ${modeExamples[gameId] || "Endgame"} no jogo e sincronize seu Roster para visualizar os times e pontuações aqui!`}</span>
                    <div style="display: flex; gap: 10px; justify-content: center; flex-wrap: wrap; margin-top: 12px;">
                        <sakuga-button class="endgame-empty-action-btn sk-sm" onclick="document.querySelector('.sync-game-btn[data-game=\\'${gameId}\\']')?.click()">
                            <i class="fa-solid fa-rotate"></i> ${isEn ? `Sync ${gameId.toUpperCase()} Now` : `Sincronizar ${gameId.toUpperCase()} Agora`}
                        </sakuga-button>
                        <sakuga-button class="endgame-empty-action-btn sk-sm sk-accent-cyan" onclick="window.switchEndgameSubtab('${gameId}', 'team_matcher')">
                            <i class="fa-solid fa-people-group"></i> ${isEn ? "View Recommended Teams (Team Matcher)" : "Ver Times Recomendados (Team Matcher)"}
                        </sakuga-button>
                    </div>
                </div>
            </div>
        `;
        _bindEndgameSubtabBar(container, gameId);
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

    if (badgeEl) {
        if (totalStars > 0) {
            badgeEl.innerHTML = `<i class="fa-solid fa-star" style="color: #facc15;"></i> ${totalStars}★ (${data.modes.length} ${isEn ? "Modes" : "Modos"})`;
        } else {
            badgeEl.innerText = `${(data.modes || []).length} ${isEn ? "Modes" : "Modos"}`;
        }
    }

    const currentView = activeEndgameView[gameId] === "all" ? "all" : "single";
    const currentIdx = Math.min(activeEndgameModeIdx[gameId] || 0, Math.max(0, (data.modes ? data.modes.length - 1 : 0)));
    const gameLabels = { hsr: "Honkai: Star Rail", genshin: "Genshin Impact", zzz: "Zenless Zone Zero" };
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

    const buildHeroBanner = (titleHtml, subText, iconHtml, wmText, kpis, rightMetaCells) => `
        <section class="rpg-stage-hero endgame-hero-banner">
            <span class="rpg-stage-hero-wm" aria-hidden="true">${escapeHtml(wmText)}</span>
            <div class="rpg-stage-hero-left">
                <div class="rpg-stage-hero-kicker">
                    <span class="rpg-stamp is-accent"><span>${gameLabels[gameId] || gameId.toUpperCase()}</span></span>
                    ${data.uid ? `<span class="rpg-stamp is-muted"><span>UID ${escapeHtml(data.uid)}</span></span>` : ""}
                </div>
                <div class="endgame-hero-title-row">
                    ${iconHtml}
                    <div>
                        <h2 class="rpg-stage-hero-title">${titleHtml}</h2>
                        ${subText ? `<p class="rpg-stage-hero-sub">${escapeHtml(subText)}</p>` : ""}
                    </div>
                </div>
                <div class="rpg-hero-kpi-strip">${kpis.join("")}</div>
            </div>
            <div class="rpg-stage-hero-right">
                <div class="endgame-hero-tech-grid">${rightMetaCells.join("")}</div>
            </div>
        </section>
    `;

    let heroHtml = "";
    let contentHtml = "";

    if (currentView === "all") {
        heroHtml = buildHeroBanner(
            isEn ? "Endgame Overview" : "Visão Geral de Endgame",
            isEn ? "All active cycles consolidated in tactical confrontation order." : "Todos os ciclos ativos consolidados em ordem tática de confronto.",
            `<span class="endgame-mode-icon-wrap icon-lg"><i class="fa-solid fa-shield-halved" style="color: var(--game-accent);"></i></span>`,
            "ENDGAME",
            [
                `<div class="rpg-hero-kpi"><span class="rpg-hero-kpi-val is-gold">${escapeHtml(starsDisplay)}</span><span class="rpg-hero-kpi-lbl">${isEn ? "Total Stars" : "Estrelas Totais"}</span></div>`,
                `<div class="rpg-hero-kpi"><span class="rpg-hero-kpi-val is-accent">${(data.modes || []).length}</span><span class="rpg-hero-kpi-lbl">${isEn ? "Active Modes" : "Modos Ativos"}</span></div>`
            ],
            [
                `<div class="rpg-telemetry-cell is-gold"><span class="rpg-telemetry-lbl">${isEn ? "Cycles" : "Ciclos"}</span><span class="rpg-telemetry-val">${(data.reset_schedules || []).length || (data.modes || []).length}</span></div>`,
                `<div class="rpg-telemetry-cell is-accent"><span class="rpg-telemetry-lbl">${isEn ? "Status" : "Status"}</span><span class="rpg-telemetry-val">${maxTotalStars > 0 && totalStars >= maxTotalStars ? "FULL CLEAR" : (isEn ? "IN PROGRESS" : "EM CURSO")}</span></div>`
            ]
        );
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
        if (activeMode.stars !== null && activeMode.stars !== undefined && activeMode.stars !== "?") {
            const mStarStr = activeMode.max_stars ? `${activeMode.stars}/${activeMode.max_stars}` : `${activeMode.stars}`;
            heroKpis.push(`<div class="rpg-hero-kpi"><span class="rpg-hero-kpi-val is-gold">${mStarStr}★</span><span class="rpg-hero-kpi-lbl">${isEn ? "Mode Stars" : "Estrelas"}</span></div>`);
        }
        const mlHero = String(activeMode.metric_label || "").toLowerCase();
        const hasMetricVal = activeMode.metric_value !== null && activeMode.metric_value !== undefined && activeMode.metric_value !== "" && activeMode.metric_value !== "?" && activeMode.metric_value !== "None";
        const metricIsCycles = mlHero.includes("ciclo") || mlHero.includes("rodada") || mlHero.includes("cycle") || mlHero.includes("round");
        const metricIsScore = mlHero.includes("pontuação") || mlHero.includes("score");
        let pushedCycles = false;
        if (activeMode.score !== null && activeMode.score !== undefined && activeMode.score !== "") {
            heroKpis.push(`<div class="rpg-hero-kpi"><span class="rpg-hero-kpi-val is-accent">${Number(activeMode.score).toLocaleString("pt-BR")}</span><span class="rpg-hero-kpi-lbl">${isEn ? "Score" : "Pontuação"}</span></div>`);
        } else if (hasMetricVal && metricIsScore) {
            heroKpis.push(`<div class="rpg-hero-kpi"><span class="rpg-hero-kpi-val is-accent">${escapeHtml(activeMode.metric_value)}</span><span class="rpg-hero-kpi-lbl">${isEn ? "Score" : "Pontuação"}</span></div>`);
        }
        if (hasMetricVal && metricIsCycles) {
            heroKpis.push(`<div class="rpg-hero-kpi"><span class="rpg-hero-kpi-val is-cyan">${escapeHtml(activeMode.metric_value)}</span><span class="rpg-hero-kpi-lbl">${isEn ? "Cycles" : "Ciclos"}</span></div>`);
            pushedCycles = true;
        } else if (activeMode.cycles_used !== null && activeMode.cycles_used !== undefined && activeMode.cycles_used !== "") {
            heroKpis.push(`<div class="rpg-hero-kpi"><span class="rpg-hero-kpi-val is-cyan">${escapeHtml(activeMode.cycles_used)}</span><span class="rpg-hero-kpi-lbl">${isEn ? "Cycles" : "Ciclos"}</span></div>`);
            pushedCycles = true;
        } else if (activeMode.rounds !== null && activeMode.rounds !== undefined && activeMode.rounds !== "") {
            heroKpis.push(`<div class="rpg-hero-kpi"><span class="rpg-hero-kpi-val is-cyan">${escapeHtml(activeMode.rounds)}</span><span class="rpg-hero-kpi-lbl">${isEn ? "Cycles / Acts" : "Ciclos / Atos"}</span></div>`);
            pushedCycles = true;
        }
        if (!pushedCycles) {
            const totalCycles = (activeMode.teams || []).reduce((acc, t) => acc + (Number(t.cycles_used) || 0), 0);
            if (totalCycles > 0) {
                heroKpis.push(`<div class="rpg-hero-kpi"><span class="rpg-hero-kpi-val is-cyan">${totalCycles}</span><span class="rpg-hero-kpi-lbl">${isEn ? "Cycles Used" : "Ciclos Gastos"}</span></div>`);
            }
        }
        if (activeMode.action_value_used) {
            heroKpis.push(`<div class="rpg-hero-kpi"><span class="rpg-hero-kpi-val">${escapeHtml(activeMode.action_value_used)} AV</span><span class="rpg-hero-kpi-lbl">${isEn ? "AV Used" : "AV Gasto"}</span></div>`);
        }
        const heroTimeStr = formatEndgameDuration(activeMode.clear_time_seconds, activeMode.clear_time_display);
        if (heroTimeStr) {
            heroKpis.push(`<div class="rpg-hero-kpi"><span class="rpg-hero-kpi-val">${escapeHtml(heroTimeStr)}</span><span class="rpg-hero-kpi-lbl">${isEn ? "Clear Time" : "Tempo"}</span></div>`);
        }
        if (heroKpis.length === 0) {
            heroKpis.push(`<div class="rpg-hero-kpi"><span class="rpg-hero-kpi-val is-gold">${escapeHtml(starsDisplay)}</span><span class="rpg-hero-kpi-lbl">${isEn ? "Total Stars" : "Estrelas Totais"}</span></div>`);
        }

        const rightCells = [];
        const activeSched = schedMap[activeMode.id];
        if (activeSched && activeSched.reset_at) {
            const cd = formatEndgameCountdown(activeSched.reset_at, isEn);
            rightCells.push(`<div class="rpg-telemetry-cell is-amber endgame-reset-card ${cd.cls || ''}"><span class="rpg-telemetry-lbl">${isEn ? "Resets In" : "Reseta Em"}</span><span class="rpg-telemetry-val endgame-countdown-value" data-reset-at="${escapeHtml(activeSched.reset_at)}">${escapeHtml(cd.text)}</span></div>`);
        }
        const teamsCount = (activeMode.teams || []).length;
        rightCells.push(`<div class="rpg-telemetry-cell is-accent"><span class="rpg-telemetry-lbl">${isEn ? "Sides / Nodes" : "Lados / Nós"}</span><span class="rpg-telemetry-val">${teamsCount}</span></div>`);
        if (activeMode.total_battles || activeMode.battle_num) {
            const bCount = activeMode.total_battles || activeMode.battle_num;
            const wCount = (activeMode.total_wins !== null && activeMode.total_wins !== undefined && activeMode.total_wins !== "")
                ? activeMode.total_wins
                : (activeMode.win_times !== null && activeMode.win_times !== undefined && activeMode.win_times !== "" ? activeMode.win_times : bCount);
            rightCells.push(`<div class="rpg-telemetry-cell is-green"><span class="rpg-telemetry-lbl">${isEn ? "Wins" : "Vitórias"}</span><span class="rpg-telemetry-val">${wCount}/${bCount}</span></div>`);
        }

        heroHtml = buildHeroBanner(
            `${escapeHtml(activeDisplayName)} ${activeMode.badge ? `<span class="rpg-stamp is-muted"><span>${escapeHtml(activeMode.badge)}</span></span>` : ""}${activeMode.cycle_ended ? ` <span class="rpg-stamp is-muted"><span>${isEn ? "Previous cycle" : "Ciclo anterior"}</span></span>` : ""}`,
            activeMode.stage ? formatEndgameStage(activeMode.stage) : "",
            activeIconHtml,
            (activeMode.id || activeDisplayName || "MODE").toUpperCase().replace(/_/g, " ").slice(0, 10),
            heroKpis,
            rightCells
        );

        contentHtml = `
            <div class="endgame-active-mode-pane">
                ${teamsHtml}
            </div>
        `;
    }

    container.innerHTML = `<div class="endgame-mission-board is-fullwidth">${subtabBarHtml}${modePillsHtml}<div class="endgame-mission-stage">${heroHtml}${contentHtml}</div></div>`;
    _bindEndgameSubtabBar(container, gameId);
    window.UiMotion?.applyStagger(container, ".rpg-vs-card, .endgame-overview-mode-card", 12);
    ensureEndgameCountdownTicker();

    // Configura botões de alternância de visão (Modo Focado vs Visão Geral vs Team Matcher)
    container.querySelectorAll(".endgame-view-toggle-btn").forEach(tBtn => {
        tBtn.addEventListener("click", () => {
            const view = tBtn.getAttribute("data-view");
            activeEndgameView[gameId] = view;
            renderEndgame(gameId, cachedEndgameData[gameId]);
        });
    });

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
// ENDGAME TEAM MATCHER (METAGAME X ROSTER REAL)
// ==========================================================================
const teamMatcherFilterState = {
    hsr: { mode: "", minMatch: 0 },
    genshin: { mode: "", minMatch: 0 },
    zzz: { mode: "", minMatch: 0 }
};

async function renderTeamMatcher(gameId) {
    const subContainer = document.getElementById(`team-matcher-container-${gameId}`);
    if (!subContainer) return;

    const state = teamMatcherFilterState[gameId] || { mode: "", minMatch: 0 };
    
    try {
        let url = `/api/endgame/team-match/${gameId}?min_match=${state.minMatch}&lang=${Boolean(window.isEn) ? "en" : "pt"}`;
        if (state.mode) {
            url += `&mode=${encodeURIComponent(state.mode)}`;
        }
        
        const res = await fetch(url);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = await res.json();
        
        renderTeamMatcherContent(gameId, subContainer, data);
    } catch (err) {
        console.error(`Erro ao carregar Team Matcher para ${gameId}:`, err);
        subContainer.innerHTML = `
            <div class="endgame-empty-state">
                <i class="fa-solid fa-triangle-exclamation" style="color: #f87171;"></i>
                <p>Falha ao cruzar composições de endgame.</p>
                <span>${escapeHtml(err.message)}</span>
            </div>
        `;
    }
}

function renderTeamMatcherContent(gameId, container, data) {
    const state = teamMatcherFilterState[gameId] || { mode: "", minMatch: 0 };
    const isEn = Boolean(window.isEn);
    const modesList = data.available_modes || [];
    
    // Barra de Filtros
    let filterBarHtml = `
        <div class="team-matcher-filter-bar">
            <div class="team-matcher-filter-group">
                <span style="font-size: 12px; font-weight: 700; color: #94a3b8;"><i class="fa-solid fa-filter"></i> ${isEn ? "Filter:" : "Filtrar:"}</span>
                <select class="team-matcher-select" id="matcher-mode-select-${gameId}">
                    <option value="" ${state.mode === "" ? "selected" : ""}>${isEn ? "All Modes" : "Todos os Modos"} (${modesList.length})</option>
                    ${modesList.map(m => `<option value="${escapeHtml(m)}" ${state.mode === m ? "selected" : ""}>${escapeHtml(formatEndgameModeName(m))}</option>`).join("")}
                </select>
                <select class="team-matcher-select" id="matcher-compat-select-${gameId}">
                    <option value="0" ${state.minMatch == 0 ? "selected" : ""}>${isEn ? "All Compositions" : "Todas as Composições"}</option>
                    <option value="50" ${state.minMatch == 50 ? "selected" : ""}>${isEn ? "Viable (≥ 50%)" : "Viáveis (≥ 50%)"}</option>
                    <option value="75" ${state.minMatch == 75 ? "selected" : ""}>${isEn ? "Nearly Ready (≥ 75%)" : "Quase Prontas (≥ 75%)"}</option>
                    <option value="100" ${state.minMatch == 100 ? "selected" : ""}>${isEn ? "100% Complete (Ready)" : "100% Completas (Prontas)"}</option>
                </select>
            </div>
            <div class="team-matcher-filter-group">
                <span style="font-size: 11.5px; color: #38bdf8; font-weight: 700;">
                    <i class="fa-solid fa-circle-check"></i> ${data.ready_teams_count} ${isEn ? "Ready" : "Prontas"}
                </span>
                <span style="font-size: 11.5px; color: #94a3b8;">
                    ${isEn ? "of" : "de"} ${data.total_teams} ${isEn ? "analyzed" : "analisadas"}
                </span>
            </div>
        </div>
    `;

    if (!data.teams || data.teams.length === 0) {
        container.innerHTML = filterBarHtml + `
            <div class="endgame-empty-state" style="margin-top: 16px;">
                <i class="fa-solid fa-users-slash"></i>
                <p>${isEn ? "No metagame teams found with the selected filters." : "Nenhuma equipe metagame encontrada com os filtros selecionados."}</p><span>${isEn ? "Try lowering the minimum compatibility filter to view teams with substitute recommendations." : "Tente reduzir o filtro de compatibilidade mínima para visualizar equipes com sugestão de substitutos."}</span>
            </div>
        `;
        setupTeamMatcherEvents(gameId, container);
        return;
    }

    let pairingHtml = "";
    const rp = data.recommended_pairing;
    if (rp && rp.conflict_free) {
        pairingHtml = `
            <div class="tm-pairing-banner">
                <div class="tm-pairing-head">
                    <span class="rpg-stamp is-green"><span><i class="fa-solid fa-check-double"></i> ${isEn ? "CONFLICT-FREE PAIRING" : "PAREAMENTO SEM CONFLITO"}</span></span>
                    <span class="tm-pairing-reason">${escapeHtml(rp.reason || "")}</span>
                </div>
                <div class="tm-pairing-sides">
                    <div class="tm-pairing-side"><strong>${isEn ? "SIDE 1" : "LADO 1"}</strong><span>${escapeHtml(rp.side_1_name)}</span></div>
                    <span class="tm-pairing-sep">//</span>
                    <div class="tm-pairing-side"><strong>${isEn ? "SIDE 2" : "LADO 2"}</strong><span>${escapeHtml(rp.side_2_name)}</span></div>
                </div>
            </div>
        `;
    }

    let cardsHtml = `<div class="team-matcher-grid" style="margin-top: 16px;">`;
    data.teams.forEach((team, idx) => {
        cardsHtml += renderTeamMatchCard(team, gameId, idx + 1);
    });
    cardsHtml += `</div>`;

    container.innerHTML = `<div class="team-matcher-section">${filterBarHtml}${pairingHtml}${cardsHtml}</div>`;
    window.UiMotion?.applyStagger?.(container, ".team-matcher-card", 10);
    setupTeamMatcherEvents(gameId, container);
}

function renderTeamMatchCard(team, gameId, rankIndex = 1) {
    const isEn = Boolean(window.isEn);
    const isReady100 = team.match_percentage === 100;
    const badgeClass = isReady100 ? "pct-100" : (team.match_percentage >= 75 ? "pct-75" : "pct-mid");
    const badgeIcon = isReady100 ? "fa-circle-check" : "fa-shield-halved";
    const compatPct = Math.min(100, Math.max(0, Number(team.match_percentage) || 0));

    const statusText = isReady100 ? (isEn ? "Complete Team" : "Equipe Completa") : `${team.owned_count}/${team.total_count} ${isEn ? "Members" : "Membros"}`;

    let slotsHtml = `<div class="team-matcher-slots-grid">`;
    team.members.forEach(m => {
        const fallbackIcon = `/assets/${gameId}_icon.png`;
        let avatarSrc = m.icon || fallbackIcon;
        if (avatarSrc.startsWith("http://") || avatarSrc.startsWith("https://")) {
            avatarSrc = `/api/proxy_image?url=${encodeURIComponent(avatarSrc)}&w=80&format=webp`;
        } else if (avatarSrc.includes("/api/proxy_image?") && !avatarSrc.includes("&w=")) {
            avatarSrc = `${avatarSrc}&w=80&format=webp`;
        }
        const elemKey = (m.element || "").toLowerCase();
        const elemClass = ELEMENT_MAPPING[elemKey] || "el-physical";
        const rarityClass = (m.rarity === 5 || m.rarity === "5" || String(m.rarity).toUpperCase() === "S") ? "rarity-5" : "rarity-4";

        const mDisplayName = typeof formatCharacterName === 'function' ? formatCharacterName(m.name) : m.name;
        if (m.is_owned) {
            slotsHtml += `
                <div class="team-matcher-slot owned" title="${escapeHtml(mDisplayName)} (Nv. ${m.level || 80} ${escapeHtml(m.rank_str || '')}) • ${isEn ? "In your Roster" : "No seu Roster"}">
                    <div class="team-matcher-avatar-box ${elemClass} ${rarityClass}">
                        <img src="${escapeHtml(avatarSrc)}" width="38" height="38" loading="lazy" decoding="async" onerror="this.onerror=null; this.src='${fallbackIcon}';" alt="${escapeHtml(mDisplayName)}">
                    </div>
                    <span class="team-matcher-slot-name">${escapeHtml(mDisplayName)}</span>
                    <span class="team-matcher-slot-role">${escapeHtml(formatEndgameRole(m.role))}</span>
                    <span class="team-matcher-slot-badge owned">${isEn ? "Lv." : "Nv."} ${m.level || 80}</span>
                </div>
            `;
        } else {
            slotsHtml += `
                <div class="team-matcher-slot missing" title="${escapeHtml(mDisplayName)} • ${isEn ? "Not Owned" : "Não Possuído"}">
                    <div class="team-matcher-avatar-box">
                        <img src="${escapeHtml(avatarSrc)}" width="38" height="38" loading="lazy" decoding="async" onerror="this.onerror=null; this.src='${fallbackIcon}';" alt="${escapeHtml(mDisplayName)}">
                    </div>
                    <span class="team-matcher-slot-name">${escapeHtml(mDisplayName)}</span>
                    <span class="team-matcher-slot-role">${escapeHtml(formatEndgameRole(m.role))}</span>
                    <span class="team-matcher-slot-badge missing"><i class="fa-solid fa-xmark"></i> ${isEn ? "Missing" : "Faltando"}</span>
                </div>
            `;
        }
    });
    slotsHtml += `</div>`;

    // Seção de Substitutos Disponíveis no Roster do Jogador
    const missingWithSubs = team.members.filter(m => !m.is_owned && m.substitutes && m.substitutes.length > 0);
    let subsHtml = "";
    if (missingWithSubs.length > 0) {
        subsHtml = `
            <div class="team-matcher-substitutes-box">
                <div class="team-matcher-subs-header">
                    <i class="fa-solid fa-arrows-rotate"></i> ${isEn ? "Recommended Substitutes in your Roster:" : "Substitutos Recomendados no seu Roster:"}
                </div>
                <div class="team-matcher-subs-list">
                    ${missingWithSubs.map(m => `
                        <div>
                            <span style="font-size: 11px; color: #f87171; font-weight: 600;">${isEn ? `For the slot of ${escapeHtml(typeof formatCharacterName === 'function' ? formatCharacterName(m.name) : m.name)} (${escapeHtml(formatEndgameRole(m.role))}):` : `Para o slot de ${escapeHtml(m.name)} (${escapeHtml(m.role)}):`}</span>
                            <div style="display: flex; flex-direction: column; gap: 4px; margin-top: 4px;">
                                ${m.substitutes.map(sub => `
                                    <div class="team-matcher-sub-chip">
                                        <div class="team-matcher-sub-info">
                                            <img src="${sub.icon || `/assets/${gameId}_icon.png`}" class="team-matcher-sub-avatar" width="28" height="28" loading="lazy" decoding="async" onerror="this.onerror=null; this.src='/assets/${gameId}_icon.png';">
                                            <div>
                                                <strong style="color: #f8fafc;">${escapeHtml(typeof formatCharacterName === 'function' ? formatCharacterName(sub.name) : sub.name)}</strong> 
                                                <span style="color: #94a3b8; font-size: 11px;">(${isEn ? "Lv." : "Nv."} ${sub.level} • ${escapeHtml(sub.rank_str)})</span>
                                            </div>
                                        </div>
                                        <span style="font-size: 11px; color: #38bdf8; text-align: right;">${escapeHtml(formatSynergyReason(sub.synergy_reason))}</span>
                                    </div>
                                `).join("")}
                            </div>
                        </div>
                    `).join("")}
                </div>
            </div>
        `;
    }

    return `
        <div class="team-matcher-card rpg-squad-row ${isReady100 ? 'ready-100' : ''}">
            <div class="rpg-squad-rank-col ${badgeClass}">
                <span class="matcher-rank-stamp">#${rankIndex}</span>
                <div class="rpg-squad-compat-val">${compatPct}%</div>
                <div class="matcher-compat-track" aria-hidden="true">
                    <div class="matcher-compat-fill ${badgeClass}" style="transform: scaleX(${(compatPct / 100).toFixed(4)})"></div>
                </div>
                <span class="rpg-squad-status-txt"><i class="fa-solid ${badgeIcon}"></i> ${escapeHtml(statusText)}</span>
            </div>
            <div class="rpg-squad-main-col">
                <div class="team-matcher-card-header">
                    <div class="team-matcher-title-box">
                        <h4>${escapeHtml(team.team_name)}</h4>
                        <div class="team-matcher-meta-chips">
                            <span class="rpg-stamp is-cyan"><span>${escapeHtml(formatEndgameModeName(team.mode))}</span></span>
                            ${team.tier_or_rank ? `<span class="rpg-stamp is-gold"><span>${escapeHtml(team.tier_or_rank)}</span></span>` : ''}
                            ${team.avg_performance ? `<span class="rpg-stamp is-muted"><span>${escapeHtml(team.avg_performance)}</span></span>` : ''}
                            ${team.usage_rate ? `<span class="rpg-stamp is-muted"><span>${isEn ? "Usage:" : "Uso:"} ${escapeHtml(team.usage_rate)}</span></span>` : ''}
                            ${(Array.isArray(team.cycle_affinity_tags) ? team.cycle_affinity_tags : []).map(tag => `<span class="rpg-stamp is-accent"><span>${escapeHtml(tag)}</span></span>`).join('')}
                        </div>
                    </div>
                </div>
                ${slotsHtml}
                ${subsHtml}
                ${team.synergy_notes ? `
                    <div class="team-matcher-synergy-text">
                        <strong><i class="fa-solid fa-bolt" style="color: #F5B82E;"></i> ${isEn ? "Strategy:" : "Estratégia:"}</strong> ${escapeHtml(team.synergy_notes)}
                        ${team.recommended_buffs_bosses ? ` <span class="matcher-ideal-tag">(${escapeHtml(team.recommended_buffs_bosses)})</span>` : ''}
                    </div>
                ` : ''}
            </div>
        </div>
    `;
}

function setupTeamMatcherEvents(gameId, container) {
    const modeSelect = container.querySelector(`#matcher-mode-select-${gameId}`);
    const compatSelect = container.querySelector(`#matcher-compat-select-${gameId}`);

    if (modeSelect) {
        modeSelect.addEventListener("change", () => {
            teamMatcherFilterState[gameId].mode = modeSelect.value;
            renderTeamMatcher(gameId);
        });
    }

    if (compatSelect) {
        compatSelect.addEventListener("change", () => {
            teamMatcherFilterState[gameId].minMatch = parseFloat(compatSelect.value || 0);
            renderTeamMatcher(gameId);
        });
    }
}

// ==========================================================================
// RADAR UNIFICADO DE RESETS NA HOME (7 MODOS + DIÁRIO 04:00 / SEMANAL SEG 04:00)
// ==========================================================================
function loadHomeResetRadar(forceRefresh = false) {
    if (_resetRadarInflight && !forceRefresh) return _resetRadarInflight;
    const strip = document.getElementById("home-reset-radar-strip");
    if (!strip) return Promise.resolve();

    const isEn = Boolean(window.isEn);
    if (!strip.querySelector(".reset-radar-item") || forceRefresh) {
        strip.innerHTML = `
            <div class="reset-radar-loading">
                <i class="fa-solid fa-spinner fa-spin"></i>
                <span>${isEn ? "Syncing schedule for all 7 endgame modes..." : "Sincronizando cronograma dos 7 modos de endgame..."}</span>
            </div>
        `;
    }

    _resetRadarInflight = fetch(`/api/endgame/reset-radar?lang=${isEn ? "en" : "pt"}`)
        .then(res => {
            if (!res.ok) throw new Error(`HTTP ${res.status}`);
            return res.json();
        })
        .then(data => {
            _cachedResetRadar = data;
            renderHomeResetRadar(data);
            window.dispatchEvent(new CustomEvent("app:resetRadarLoaded", { detail: data }));
        })
        .catch(err => {
            console.error("[RADAR] Erro ao carregar Radar Unificado de Resets:", err);
            const currEn = Boolean(window.isEn);
            strip.innerHTML = `
                <div class="reset-radar-error">
                    <i class="fa-solid fa-triangle-exclamation"></i>
                    <span>${currEn ? "Could not load the unified reset schedule." : "Não foi possível carregar o cronograma unificado de resets."}</span>
                    <sakuga-button class="sk-xs" variant="secondary" onclick="window.loadHomeResetRadar && window.loadHomeResetRadar(true)">
                        <i class="fa-solid fa-rotate"></i> ${currEn ? "Retry" : "Tentar Novamente"}
                    </sakuga-button>
                </div>
            `;
        })
        .finally(() => {
            _resetRadarInflight = null;
        });

    return _resetRadarInflight;
}

function _renderRadarStatusBadge(item, isEn) {
    const hasStars = item.stars !== null && item.stars !== undefined && item.max_stars;
    const progressText = hasStars
        ? `${item.stars}/${item.max_stars}★`
        : (item.metric_value && item.metric_value !== "?" && item.metric_value !== "None" ? escapeHtml(item.metric_value) : "");

    if (item.status === "completed") {
        const lbl = isEn ? "Completed" : "Concluído";
        return `
            <span class="reset-radar-status status-completed">
                <i class="fa-solid fa-circle-check"></i>
                <span>${lbl}${progressText ? ` · ${progressText}` : ""}</span>
            </span>
        `;
    }
    if (item.status === "in_progress") {
        const lbl = isEn ? "In Progress" : "Em Progresso";
        return `
            <span class="reset-radar-status status-in-progress ${item.is_urgent_pending ? "is-amber-alert" : ""}">
                <i class="fa-solid ${item.is_urgent_pending ? "fa-triangle-exclamation" : "fa-hourglass-half"}"></i>
                <span>${lbl}${progressText ? ` · ${progressText}` : ""}</span>
            </span>
        `;
    }
    const pendingLbl = item.is_urgent_pending
        ? (isEn ? "Pending · Soon!" : "Pendente · Urgente")
        : (isEn ? "Pending" : "Pendente");
    return `
        <span class="reset-radar-status status-pending ${item.is_urgent_pending ? "is-amber-alert" : ""}">
            <i class="fa-solid ${item.is_urgent_pending ? "fa-triangle-exclamation" : "fa-circle-dot"}"></i>
            <span>${pendingLbl}</span>
        </span>
    `;
}

function renderHomeResetRadar(data) {
    const strip = document.getElementById("home-reset-radar-strip");
    const summaryEl = document.getElementById("home-reset-radar-summary");
    if (!strip || !data) return;

    const isEn = Boolean(window.isEn);

    // 1. Atualiza timers de ciclos do servidor (Diário 04:00 e Semanal Seg 04:00)
    const srv = data.server_resets || {};
    const tzInfo = srv.server_tz_label ? ` (${srv.server_tz_label})` : "";
    const dailyEl = document.getElementById("radar-daily-countdown");
    const dailyPill = document.getElementById("radar-daily-cycle-pill");
    if (dailyEl && srv.daily_reset_at) {
        const cdDaily = formatEndgameCountdown(srv.daily_reset_at, isEn);
        dailyEl.setAttribute("data-reset-at", srv.daily_reset_at);
        dailyEl.textContent = cdDaily.text;
        if (dailyPill) {
            dailyPill.title = `${formatResetDateTooltip(srv.daily_reset_at, isEn)}${tzInfo}`;
        }
    }
    const weeklyEl = document.getElementById("radar-weekly-countdown");
    const weeklyPill = document.getElementById("radar-weekly-cycle-pill");
    if (weeklyEl && srv.weekly_reset_at) {
        const cdWeekly = formatEndgameCountdown(srv.weekly_reset_at, isEn);
        weeklyEl.setAttribute("data-reset-at", srv.weekly_reset_at);
        weeklyEl.textContent = cdWeekly.text;
        if (weeklyPill) {
            weeklyPill.title = `${formatResetDateTooltip(srv.weekly_reset_at, isEn)}${tzInfo}`;
        }
    }

    // 2. Pills de resumo no cabeçalho
    const items = Array.isArray(data.items) ? data.items : [];
    const summary = data.summary || {};
    const total = summary.total_modes ?? items.length;
    const completed = summary.completed_count ?? items.filter(i => i.status === "completed").length;
    const pending = summary.pending_count ?? Math.max(0, total - completed);
    const urgentPending = summary.urgent_pending_count ?? items.filter(i => i.is_urgent_pending).length;

    if (summaryEl) {
        summaryEl.innerHTML = `
            <span class="reset-radar-meta-pill is-done">
                <i class="fa-solid fa-check"></i> ${completed}/${total} ${isEn ? "Cleared" : "Concluídos"}
            </span>
            ${pending > 0 ? `
                <span class="reset-radar-meta-pill ${urgentPending > 0 ? "is-amber" : "is-pending"}">
                    <i class="fa-solid ${urgentPending > 0 ? "fa-bell" : "fa-clock"}"></i>
                    ${urgentPending > 0
                        ? (isEn ? `${urgentPending} Urgent` : `${urgentPending} Próximo(s)`)
                        : `${pending} ${isEn ? "Pending" : "Pendente(s)"}`
                    }
                </span>
            ` : ""}
        `;
    }

    if (items.length === 0) {
        strip.innerHTML = `
            <div class="reset-radar-empty">
                <i class="fa-regular fa-calendar-xmark"></i>
                <span>${isEn ? "No endgame modes available yet." : "Nenhum modo endgame disponível no momento."}</span>
            </div>
        `;
        return;
    }

    // 3. Renderiza os 7 modos ordenados por urgência
    strip.innerHTML = items.map(item => {
        const displayName = formatEndgameModeName(item.name);
        const iconHtml = renderEndgameModeIcon(item.id, item.icon, "strip", displayName);
        const cd = formatEndgameCountdown(item.reset_at, isEn);
        const dateTip = formatResetDateTooltip(item.reset_at, isEn);
        const estTag = item.source === "estimated"
            ? `<span class="endgame-reset-source-tag" title="${isEn ? "Estimated from server cycle" : "Estimado pelo ciclo do servidor"}">~</span>`
            : "";
        const statusCls = item.status === "completed"
            ? "is-completed"
            : (item.is_urgent_pending ? "is-urgent-pending" : "is-pending");
        const navHint = isEn
            ? `Click to open ${displayName} (${item.game_label})`
            : `Clique para abrir ${displayName} (${item.game_label})`;
        const fullTitle = dateTip ? `${displayName} • ${dateTip} • ${navHint}` : `${displayName} • ${navHint}`;

        return `
            <button type="button"
                class="reset-radar-item game-${escapeHtml(item.game_id)} ${statusCls} countdown-${cd.state}"
                data-game="${escapeHtml(item.game_id)}"
                data-mode-id="${escapeHtml(item.id)}"
                title="${escapeHtml(fullTitle)}">
                <div class="reset-radar-item-top">
                    <div class="reset-radar-item-id">
                        ${iconHtml}
                        <div class="reset-radar-item-titles">
                            <span class="reset-radar-mode-name">${escapeHtml(displayName)}</span>
                            <span class="reset-radar-game-tag game-${escapeHtml(item.game_id)}">${escapeHtml(item.game_label)} · ${escapeHtml(item.badge || "")}</span>
                        </div>
                    </div>
                    <span class="reset-radar-jump-icon" aria-hidden="true"><i class="fa-solid fa-arrow-right"></i></span>
                </div>
                <div class="reset-radar-item-timer">
                    <span class="reset-radar-timer-label">${isEn ? "Resets in" : "Reseta em"}</span>
                    <strong class="endgame-countdown-value" ${item.reset_at ? `data-reset-at="${escapeHtml(item.reset_at)}"` : ""}>${estTag}${escapeHtml(cd.text)}</strong>
                </div>
                <div class="reset-radar-item-foot">
                    ${_renderRadarStatusBadge(item, isEn)}
                </div>
            </button>
        `;
    }).join("");

    strip.querySelectorAll(".reset-radar-item").forEach(btn => {
        btn.addEventListener("click", () => {
            const gid = btn.getAttribute("data-game");
            const mid = btn.getAttribute("data-mode-id");
            if (gid) navigateToEndgameMode(gid, mid);
        });
    });

    // 4. Renderiza a subseção de Virada de Banners Ativos na Home
    renderHomeBannerResets(Array.isArray(data.banners) ? data.banners : [], isEn);

    ensureEndgameCountdownTicker();
}

function _formatRadarBannerPhaseLabel(banner, isEn) {
    const dt = String(banner?.duration_type || "").toLowerCase();
    const bTime = banner?.banner_time || "";
    if (dt === "full_patch") {
        const lbl = isEn ? "Full Patch" : "Patch Inteiro";
        return bTime ? `${lbl} · ${isEn ? "Att" : "Att"} ${bTime}` : lbl;
    }
    if (dt === "phase_2" || Number(banner?.phase) === 2) {
        const lbl = isEn ? "Phase 2" : "2ª Fase";
        return bTime ? `${lbl} · ${isEn ? "Att" : "Att"} ${bTime}` : lbl;
    }
    const lbl = isEn ? "Phase 1" : "1ª Fase";
    return bTime ? `${lbl} · ${bTime}` : lbl;
}

function renderHomeBannerResets(banners, isEn) {
    const section = document.getElementById("home-banner-reset-section");
    const strip = document.getElementById("home-banner-reset-strip");
    if (!section || !strip) return;

    if (!Array.isArray(banners) || banners.length === 0) {
        section.style.display = "none";
        strip.innerHTML = "";
        return;
    }

    section.style.display = "";
    strip.innerHTML = banners.map(b => {
        const gid = String(b.game_id || "genshin").toLowerCase();
        const fallbackGameIcon = `/assets/${gid}_icon.png`;
        const chars = Array.isArray(b.characters) ? b.characters.slice(0, 3) : [];
        const avatarsHtml = chars.map(c => {
            const cName = escapeHtml(c.name || b.primary_character || "");
            const cIcon = _formatTacticalIconUrl(c.icon, 64) || fallbackGameIcon;
            return `<img class="banner-reset-avatar" src="${escapeHtml(cIcon)}" alt="${cName}" width="28" height="28" loading="lazy" decoding="async" onerror="this.onerror=null; this.src='${fallbackGameIcon}';" />`;
        }).join("");

        const cd = formatEndgameCountdown(b.end_at, isEn);
        const dateTip = formatResetDateTooltip(b.end_at, isEn);
        const phaseMeta = _formatRadarBannerPhaseLabel(b, isEn);
        const endingSoonCls = b.is_ending_soon ? "is-ending-soon" : "";
        const endingSoonBadge = b.is_ending_soon
            ? `<span class="banner-reset-urgent-pill"><i class="fa-solid fa-fire"></i> ${isEn ? "< 48h" : "< 48h"}</span>`
            : "";
        const simHint = isEn ? "Simulate in Gacha" : "Simular no Gacha";
        const fullTitle = `${b.title} (${b.game_label} · ${phaseMeta})${dateTip ? ` • ${dateTip}` : ""} • ${simHint}`;

        return `
            <button type="button"
                class="banner-reset-item game-${escapeHtml(gid)} ${endingSoonCls} countdown-${cd.state}"
                data-game="${escapeHtml(gid)}"
                data-char="${escapeHtml(b.primary_character || "")}"
                title="${escapeHtml(fullTitle)}">
                <div class="banner-reset-top">
                    <div class="banner-reset-avatars">${avatarsHtml}</div>
                    <div class="banner-reset-titles">
                        <span class="banner-reset-names">${escapeHtml(b.title || b.primary_character || "")}</span>
                        <span class="banner-reset-sub game-${escapeHtml(gid)}">${escapeHtml(b.game_label)} · ${escapeHtml(phaseMeta)}</span>
                    </div>
                    <span class="banner-reset-jump" aria-hidden="true"><i class="fa-solid fa-wand-sparkles"></i></span>
                </div>
                <div class="banner-reset-bottom">
                    <div class="banner-reset-cd-wrap">
                        <span class="banner-reset-cd-label">${isEn ? "Ends in" : "Vira em"}</span>
                        <strong class="endgame-countdown-value" ${b.end_at ? `data-reset-at="${escapeHtml(b.end_at)}"` : ""}>${escapeHtml(cd.text)}</strong>
                    </div>
                    ${endingSoonBadge}
                </div>
            </button>
        `;
    }).join("");

    strip.querySelectorAll(".banner-reset-item").forEach(btn => {
        btn.addEventListener("click", () => {
            const gid = btn.getAttribute("data-game");
            const charName = btn.getAttribute("data-char");
            if (gid) navigateToBannerSimulator(gid, charName);
        });
    });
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
if (typeof renderTeamMatcher !== 'undefined') window.renderTeamMatcher = renderTeamMatcher;
if (typeof teamMatcherFilterState !== 'undefined') window.teamMatcherFilterState = teamMatcherFilterState;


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
    const homePane = document.getElementById("tab-home");
    if (homePane && homePane.classList.contains("active")) {
        loadHomeResetRadar(true);
    } else if (_cachedResetRadar) {
        window._dirtyLangTabs = window._dirtyLangTabs || {};
        window._dirtyLangTabs.homeRadar = true;
    }
});

// ==========================================================================
// Módulo: team_builder.js — Montador de Card de Time (02 Personagens → Montar Card de Time)
// Cabeça de Droid - Vanilla ES6 Module
// ==========================================================================
function _isTeamEn() {
    return typeof window.getCurrentLanguage === "function"
        ? window.getCurrentLanguage() === "en"
        : Boolean(window.isEn);
}

// ==========================================================================
// MONTAGEM E EXPORTAÇÃO DO CARD DE TIME
// ==========================================================================

const teamBuilderState = {
    genshin: {
        teamName: "",
        members: []
    },
    hsr: {
        teamName: "",
        members: []
    },
    zzz: {
        teamName: "",
        members: []
    }
};

// Limites estritos de cada jogo
const TEAM_MAX_MEMBERS = {
    genshin: 4,
    hsr: 4,
    zzz: 3
};

// 1. Alterna personagem no time
function toggleCharacterInTeam(gameIdRaw, charNameRaw) {
    const gameId = String(gameIdRaw || "").toLowerCase().trim();
    const charName = String(charNameRaw || "").trim();
    if (!gameId || !charName) return;

    const roster = (window.globalRoster && window.globalRoster[gameId]) || (typeof globalRoster !== "undefined" ? globalRoster[gameId] : []) || [];
    const char = roster.find(c => c.name === charName || (c.name || "").trim() === charName);
    if (!char) return;

    const team = teamBuilderState[gameId];
    if (!team) return;

    const maxSlots = TEAM_MAX_MEMBERS[gameId] || 4;
    const existingIdx = team.members.findIndex(m => m.name === char.name);

    if (existingIdx !== -1) {
        team.members.splice(existingIdx, 1);
        if (typeof showToast === "function") {
            const isEnToast = _isTeamEn();
            showToast(isEnToast ? `${char.name} removed from team.` : `${char.name} removido do time.`, "info");
        }
    } else {
        if (team.members.length >= maxSlots) {
            if (typeof showToast === "function") {
                const isEnToast = _isTeamEn();
                showToast(isEnToast ? `Limit of ${maxSlots} slots for ${gameId.toUpperCase()} reached! Remove a character to add another.` : `Limite de ${maxSlots} slots para ${gameId.toUpperCase()} atingido! Remova um personagem para adicionar outro.`, "warning");
            }
            return;
        }
        team.members.push(char);
        if (typeof showToast === "function") {
            const isEnToast = _isTeamEn();
            showToast(isEnToast ? `${char.name} added to team (#${team.members.length})!` : `${char.name} adicionado ao time (#${team.members.length})!`, "success");
        }
        ensureCharacterBuildData(gameId, char);
    }

    updateTeamUI(gameId);
}
window.toggleCharacterInTeam = toggleCharacterInTeam;

// 2. Remove membro do time por índice de slot
window.removeTeamMember = function(gameId, slotIndex) {
    const team = teamBuilderState[gameId];
    if (!team || !team.members[slotIndex]) return;

    const removed = team.members.splice(slotIndex, 1);
    if (removed.length > 0 && typeof showToast === "function") {
        showToast(_isTeamEn() ? `${removed[0].name} removed from team.` : `${removed[0].name} removido do time.`, "info");
    }
    updateTeamUI(gameId);
};

// 3. Limpa o time inteiro
window.clearTeam = function(gameId) {
    const team = teamBuilderState[gameId];
    if (!team) return;
    team.members = [];
    if (typeof showToast === "function") {
        const isEnToast = _isTeamEn();
        showToast(isEnToast ? "Team cleared." : "Time limpo.", "info");
    }
    updateTeamUI(gameId);
};

// 4. Atualiza o nome do time digitado no input (com debounce de ~300ms e AbortController)
const _teamNameDebouncers = {};
function _rawUpdateTeamName(gameId, newTitle, signal) {
    if (signal?.aborted) return;
    const team = teamBuilderState[gameId];
    if (!team) return;
    team.teamName = (newTitle || "").trim();
    renderTeamExportCard(gameId);
}

window.updateTeamName = function(gameId, newTitle) {
    if (!_teamNameDebouncers[gameId]) {
        _teamNameDebouncers[gameId] = window.createDebouncedSearch((gId, title, signal) => {
            _rawUpdateTeamName(gId, title, signal);
        }, {
            delay: 300,
            minLength: 0,
            immediateOnEmpty: true,
            getValue: (gId, title) => title
        });
    }
    _teamNameDebouncers[gameId](gameId, newTitle);
};

// 5. Filtra a grade visual de avatares obtidos (com debounce de ~300ms, AbortController e min 2 caracteres)
const _teamRosterDebouncers = {};
function _rawFilterTeamRoster(gameId, query, signal) {
    if (signal?.aborted) return;
    const q = (query || "").toLowerCase().trim();
    const activeQuery = q.length >= 2 ? q : "";
    const items = document.querySelectorAll(`#team-roster-grid-${gameId} .team-picker-item`);
    items.forEach(el => {
        const name = (el.dataset.name || "").toLowerCase();
        if (!activeQuery || name.includes(activeQuery)) {
            el.style.display = "flex";
        } else {
            el.style.display = "none";
        }
    });
}

window.filterTeamRoster = function(gameId, query) {
    const rawVal = (query || "").trim();
    if (!_teamRosterDebouncers[gameId]) {
        _teamRosterDebouncers[gameId] = window.createDebouncedSearch((gId, q, signal) => {
            _rawFilterTeamRoster(gId, q, signal);
        }, {
            delay: 300,
            minLength: 2,
            immediateOnEmpty: true,
            getValue: (gId, q) => q
        });
    }

    if (rawVal.length > 0 && rawVal.length < 2) {
        _teamRosterDebouncers[gameId].cancel();
        _rawFilterTeamRoster(gameId, "");
        return;
    }

    _teamRosterDebouncers[gameId](gameId, query);
};

// 6. Garante carregamento das informações detalhadas de build caso necessário
async function ensureCharacterBuildData(gameId, char) {
    if (char._buildLoaded) return;
    try {
        const res = await fetch(`/api/build/${gameId}/${encodeURIComponent(char.name)}`);
        if (res.ok) {
            const b = await res.json();
            if (b) {
                if (b.stats && Object.keys(b.stats).length > 0) char.stats = b.stats;
                if (b.sets && b.sets.length > 0) char.sets = b.sets;
                if (b.pieces && b.pieces.length > 0) char.relics = b.pieces;
                if (b.weapon && typeof b.weapon === "object") char.weapon = b.weapon;
                if (Array.isArray(b.ex_ranks)) char.ex_ranks = b.ex_ranks;
            }
        }
    } catch (err) {
        console.warn("Erro ao buscar detalhes de build:", err);
    } finally {
        char._buildLoaded = true;
        renderTeamExportCard(gameId);
    }
}

// 7. Atualiza toda a interface em tempo real
function updateTeamUI(gameId) {
    const team = teamBuilderState[gameId];
    if (!team) return;

    const maxSlots = TEAM_MAX_MEMBERS[gameId] || 4;
    const currentCount = team.members.length;

    // Atualiza contadores
    const counterPanel = document.getElementById(`team-counter-${gameId}`);
    if (counterPanel) counterPanel.textContent = `${currentCount} / ${maxSlots}`;

    // Atualiza badges e classes na grade de avatares do seletor
    const pickerItems = document.querySelectorAll(`#team-roster-grid-${gameId} .team-picker-item`);
    pickerItems.forEach(item => {
        const cName = item.dataset.name;
        const idx = team.members.findIndex(m => m.name === cName);
        const existingBadge = item.querySelector(".team-picker-pos-badge");
        if (idx !== -1) {
            item.classList.add("in-team");
            if (existingBadge) {
                existingBadge.textContent = idx + 1;
            } else {
                const badge = document.createElement("div");
                badge.className = "team-picker-pos-badge";
                badge.textContent = idx + 1;
                item.appendChild(badge);
            }
        } else {
            item.classList.remove("in-team");
            if (existingBadge) existingBadge.remove();
        }
    });

    // Atualiza badges e bordas na galeria principal se estiver renderizada
    const galleryCards = document.querySelectorAll(`#gallery-${gameId} .char-card`);
    galleryCards.forEach(card => {
        const nameEl = card.querySelector(".char-name");
        if (!nameEl) return;
        const cName = nameEl.innerText.trim();
        const idx = team.members.findIndex(m => m.name === cName);
        const existingBadge = card.querySelector(".gallery-team-badge");
        if (idx !== -1) {
            card.classList.add("in-team-selected");
            if (existingBadge) {
                existingBadge.innerHTML = `<i class="fa-solid fa-users"></i> #${idx + 1}`;
            } else {
                const b = document.createElement("div");
                b.className = "gallery-team-badge";
                b.innerHTML = `<i class="fa-solid fa-users"></i> #${idx + 1}`;
                const avBox = card.querySelector(".char-avatar-container");
                if (avBox) avBox.appendChild(b);
            }
        } else {
            card.classList.remove("in-team-selected");
            if (existingBadge) existingBadge.remove();
        }
    });

    // Renderiza o Card Exportável
    renderTeamExportCard(gameId);
}

// 8. Renderiza a Grade de Avatares Obtidos
window.renderTeamRosterSelector = function(gameId) {
    const container = document.getElementById(`team-roster-grid-${gameId}`);
    if (!container) return;

    const roster = (window.globalRoster && window.globalRoster[gameId]) || (typeof globalRoster !== "undefined" ? globalRoster[gameId] : []) || [];
    const isEn = _isTeamEn();
    if (roster.length === 0) {
        container.innerHTML = `<div style="padding: 12px; color: var(--text-muted); font-size: 12px;">${isEn ? "Loading synced roster..." : "Carregando elenco sincronizado..."}</div>`;
        fetch(`/api/roster/${gameId}`)
            .then(res => res.ok ? res.json() : [])
            .then(data => {
                if (Array.isArray(data) && data.length > 0) {
                    if (!window.globalRoster) window.globalRoster = {};
                    window.globalRoster[gameId] = data;
                    if (typeof globalRoster !== "undefined") globalRoster[gameId] = data;
                    window.renderTeamRosterSelector(gameId);
                    updateTeamUI(gameId);
                } else {
                    container.innerHTML = `<div style="padding: 12px; color: var(--text-muted); font-size: 12px;">${isEn ? "No characters loaded. Please sync account above." : "Nenhum personagem carregado. Sincronize a conta acima."}</div>`;
                }
            })
            .catch(() => {
                container.innerHTML = `<div style="padding: 12px; color: var(--text-muted); font-size: 12px;">${isEn ? "No characters loaded. Please sync account above." : "Nenhum personagem carregado. Sincronize a conta acima."}</div>`;
            });
        return;
    }

    const team = teamBuilderState[gameId] || { members: [] };

    container.innerHTML = roster.map(char => {
        const teamIdx = team.members.findIndex(m => m.name === char.name);
        const inTeam = teamIdx !== -1;
        const rarityNum = Number(char.rarity);
        const isFiveStar = rarityNum === 5 || char.rarity === "5" || String(char.rarity).toUpperCase() === "S";
        const rarityClass = isFiveStar ? "rarity-5" : "rarity-4";
        const defaultFallback = `/assets/${gameId}_icon.png`;
        const avatarSrc = char.icon || defaultFallback;
        const elemKey = (char.element || "").toLowerCase();
        const elemIconUrl = typeof getElementIconUrl === 'function' ? getElementIconUrl(gameId, char.element || elemKey) : `/assets/elements/${gameId}_${elemKey}.png?v=2`;
        const safeDataName = escapeHtml(char.name || "");
        const affEid = window.getUnlockedAffinitiveEidolon ? window.getUnlockedAffinitiveEidolon(char) : null;
        const affRankTag = affEid ? ` <span class="team-picker-aff-star" title="Affinitive Eidolon: ${escapeHtml(affEid.name || "")}">✦</span>` : '';

        return `
            <div class="team-picker-item ${inTeam ? 'in-team' : ''}" role="button" tabindex="0" aria-pressed="${inTeam}" data-name="${safeDataName}" onclick="window.toggleCharacterInTeam('${gameId}', this.dataset.name)">
                <div class="team-picker-avatar-box ${rarityClass}">
                    <img class="team-picker-avatar-img" src="${escapeHtml(avatarSrc)}" width="50" height="50" loading="lazy" decoding="async" onerror="this.onerror=null; this.src='${defaultFallback}';" alt="${safeDataName}">
                    <img class="team-picker-elem-icon" src="${escapeHtml(elemIconUrl)}" width="14" height="14" loading="lazy" decoding="async" onerror="this.style.display='none';" alt="">
                </div>
                ${inTeam ? `<div class="team-picker-pos-badge">${teamIdx + 1}</div>` : ''}
                <span class="team-picker-name" title="${safeDataName}">${escapeHtml(typeof formatCharacterName === 'function' ? formatCharacterName(char.name) : char.name)}</span>
                <span class="team-picker-rank">${escapeHtml(char.rank_str || 'C0')}${affRankTag} • ${isEn ? "Lv." : "Nv."}${char.level}</span>
            </div>
        `;
    }).join("");
};

// 9. Extração Inteligente de 8 Atributos Finais (Grid 2x4)
function extractTeamCardStats(gameId, char) {
    const raw = char.stats || {};
    const isEn = Boolean(window.isEn || (window.getCurrentLanguage && window.getCurrentLanguage() === 'en') || window.currentLang === 'en');
    const findStat = (candidates, fallback = "-") => {
        for (const cand of candidates) {
            for (const [k, v] of Object.entries(raw)) {
                if (k.toLowerCase().trim() === cand.toLowerCase().trim()) return v;
            }
        }
        for (const cand of candidates) {
            for (const [k, v] of Object.entries(raw)) {
                if (k.toLowerCase().includes(cand.toLowerCase())) return v;
            }
        }
        return fallback;
    };

    if (gameId === "genshin") {
        let elemBonusLabel = isEn ? "Elem. DMG" : "Dano Elem";
        let elemBonusVal = "-";
        for (const [k, v] of Object.entries(raw)) {
            const lk = k.toLowerCase();
            if (lk.includes("bônus de cura") || lk.includes("cura")) {
                elemBonusLabel = isEn ? "Healing" : "Cura";
                elemBonusVal = v;
                break;
            }
            if (lk.includes("bônus de dano")) {
                if (lk.includes("pyro")) elemBonusLabel = isEn ? "Pyro DMG" : "D. Pyro";
                else if (lk.includes("hydro")) elemBonusLabel = isEn ? "Hydro DMG" : "D. Hydro";
                else if (lk.includes("cryo")) elemBonusLabel = isEn ? "Cryo DMG" : "D. Cryo";
                else if (lk.includes("electro")) elemBonusLabel = isEn ? "Electro DMG" : "D. Electro";
                else if (lk.includes("anemo")) elemBonusLabel = isEn ? "Anemo DMG" : "D. Anemo";
                else if (lk.includes("geo")) elemBonusLabel = isEn ? "Geo DMG" : "D. Geo";
                else if (lk.includes("dendro")) elemBonusLabel = isEn ? "Dendro DMG" : "D. Dendro";
                else if (lk.includes("físico")) elemBonusLabel = isEn ? "Phys. DMG" : "D. Físico";
                else elemBonusLabel = isEn ? "Elem. DMG" : "Dano Elem";
                elemBonusVal = v;
                break;
            }
        }
        if (elemBonusVal === "-") {
            elemBonusVal = findStat(["Dano Elem", "Bônus de Dano Elemental", "Bônus de Dano Físico"], "0.0%");
        }

        return [
            { label: isEn ? "HP" : "Vida", val: findStat(["Vida Máxima", "Vida", "PV"], "0") },
            { label: isEn ? "ATK" : "ATQ", val: findStat(["ATQ", "Ataque"], "0"), highlight: true },
            { label: isEn ? "DEF" : "DEF", val: findStat(["DEF", "Defesa"], "0") },
            { label: "EM", val: findStat(["Proficiência Elemental", "Proficiência Elementar", "EM"], "0") },
            { label: isEn ? "CRIT Rate" : "Tx. CR", val: findStat(["Taxa Crítica", "Taxa CRIT", "Taxa"], "5.0%"), crit: true },
            { label: isEn ? "CRIT DMG" : "Dano CR", val: findStat(["Dano Crítico", "Dano CRIT", "Dano"], "50.0%"), crit: true },
            { label: isEn ? "ER" : "Recarga", val: findStat(["Recarga de Energia", "Recarga", "ER"], "100.0%"), highlight: true },
            { label: elemBonusLabel, val: elemBonusVal, highlight: true }
        ];
    } else if (gameId === "hsr") {
        return [
            { label: isEn ? "HP" : "Vida", val: findStat(["PV", "Vida Máxima", "Vida", "HP"], "0") },
            { label: isEn ? "ATK" : "ATQ", val: findStat(["ATQ", "Ataque", "ATK"], "0"), highlight: true },
            { label: isEn ? "DEF" : "DEF", val: findStat(["DEF", "Defesa"], "0") },
            { label: isEn ? "SPD" : "VEL", val: findStat(["VEL", "Velocidade", "SPD"], "0"), highlight: true },
            { label: isEn ? "CRIT Rate" : "Tx. CR", val: findStat(["Taxa CRIT", "Taxa Crítica", "Taxa", "CRIT Rate"], "5.0%"), crit: true },
            { label: isEn ? "CRIT DMG" : "Dano CR", val: findStat(["Dano CRIT", "Dano Crítico", "Dano", "CRIT DMG"], "50.0%"), crit: true },
            { label: isEn ? "Break" : "Quebra", val: findStat(["Quebra", "Efeito de Quebra", "Break Effect"], "0.0%") },
            { label: "EHR / ERR", val: findStat(["Acerto Efeito", "Taxa de Acerto de Efeito", "Regen. Energia", "Taxa de Regeneração de Energia"], "0.0%"), highlight: true }
        ];
    } else if (gameId === "zzz") {
        return [
            { label: isEn ? "HP" : "Vida", val: findStat(["PV", "Vida", "HP"], "0") },
            { label: isEn ? "ATK" : "ATQ", val: findStat(["ATQ", "Ataque", "ATK"], "0"), highlight: true },
            { label: isEn ? "DEF" : "DEF", val: findStat(["DEF", "Defesa"], "0") },
            { label: isEn ? "Impact" : "Impacto", val: findStat(["Impacto", "Impact"], "0"), highlight: true },
            { label: isEn ? "CRIT Rate" : "Tx. CR", val: findStat(["Taxa CRIT", "Taxa Crítica", "CRIT Rate"], "5.0%"), crit: true },
            { label: isEn ? "CRIT DMG" : "Dano CR", val: findStat(["Dano CRIT", "Dano Crítico", "CRIT DMG"], "50.0%"), crit: true },
            { label: isEn ? "Anom. Prof" : "Prof. Anom", val: findStat(["Prof. Anomalia", "Proficiência de Anomalia", "Anomaly Proficiency"], "0"), highlight: true },
            { label: isEn ? "PEN / Regen" : "PEN / Recup", val: findStat(["Perfuração", "Taxa de Perfuração", "Recup. Energia", "Recuperação de Energia"], "0"), highlight: true }
        ];
    }
    return [];
}

// 10. Extração de Equipamento Real
function extractTeamCardWeapon(gameId, char) {
    const w = char.weapon || {};
    const equipped = typeof w === "string" ? w : w.name;
    if (!equipped || /^(não equipad[oa]|not equipped|nenhuma?|none)$/i.test(equipped.trim())) {
        return { name: _isTeamEn() ? "Not equipped" : "Não equipado", level: "", refine: "", icon: "" };
    }

    const wName = typeof w === "string" ? w : (w.name);
    const wLvl = typeof w === "object" ? (w.level || (gameId === "genshin" ? 90 : (gameId === "hsr" ? 80 : 60))) : 90;
    const rawRank = typeof w === "object" ? (w.rank || 1) : 1;
    let rankPrefix = "R";
    if (gameId === "hsr") rankPrefix = "S";
    if (gameId === "zzz") rankPrefix = "★";

    const safeWFn = getSafeFileName(wName);
    const cachedPath = `/assets/weapons/${gameId}/${safeWFn}`;
    const iconUrl = (typeof w === "object" && w.icon) ? w.icon : cachedPath;

    return {
        name: wName,
        level: `${isEn ? "Lv." : "Nv."} ${wLvl}`,
        refine: `${rankPrefix}${rawRank}`,
        icon: iconUrl
    };
}

// Helper para obter a Splash Art vertical completa em alta definição para o Card de Time
function getCharacterSplashArt(gameId, char) {
    if (!char) return `/assets/${gameId}_icon.png`;

    const proxyUrl = (url) => {
        if (!url || typeof url !== "string") return null;
        if (url.startsWith("/api/proxy_image") || url.startsWith("/assets/") || url.startsWith("data:")) return url;
        if (url.startsWith("http")) return `/api/proxy_image?url=${encodeURIComponent(url)}`;
        return url;
    };

    // 1. Splash / Gacha / Portrait já presente no objeto do personagem (populado pelo backend)
    const directArt = char.splash_art || char.gacha_art || char.portrait || char.draw || char.art_url;
    if (directArt && directArt !== "None" && typeof directArt === "string" && directArt.length > 5) {
        return proxyUrl(directArt);
    }

    // 2. Resoluções específicas por jogo
    if (gameId === 'hsr') {
        const charId = char.id || char.character_id;
        if (charId) {
            return proxyUrl(`https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/image/character_portrait/${charId}.png`);
        }
    } else if (gameId === 'zzz') {
        if (typeof getZzzPrydwenSlug === 'function') {
            const slug = getZzzPrydwenSlug(char.name);
            if (slug) {
                return proxyUrl(`https://cdn.prydwen.gg/images/zenless-zone-zero/characters/${slug}_full.webp`);
            }
        }
    } else if (gameId === 'genshin') {
        if (char.icon && char.icon.includes("UI_AvatarIcon_")) {
            const rawGacha = char.icon.replace("UI_AvatarIcon_", "UI_Gacha_AvatarImg_");
            return proxyUrl(rawGacha);
        }
    }

    // 3. Fallback inteligente via getWishCharacterSplash
    if (typeof getWishCharacterSplash === "function") {
        const wishArt = getWishCharacterSplash(gameId, char.name);
        if (wishArt && !wishArt.includes("logo.svg") && !wishArt.includes("logo.png")) {
            return proxyUrl(wishArt);
        }
    }

    return proxyUrl(char.icon) || `/assets/${gameId}_icon.png`;
}

// Helper para normalizar e compactar nomes de atributos em chips de relíquias / artefatos / discos
function formatChipStat(raw, gameId, isEn) {
    if (!raw) return "-";
    let s = String(raw).trim();
    const hasPct = s.includes("%");
    s = s.replace(/\s*\([^)]*\)/g, "").trim();
    const lower = s.toLowerCase();

    // 1. Taxa de Regeneração de Energia / ERR
    if (lower.includes("regen") || lower.includes("err") || lower.includes("recup") || (lower.includes("recarga") && gameId === "hsr")) {
        return "ERR";
    }
    // 2. Recarga de Energia / ER (Genshin)
    if (lower.includes("recarga") || lower.includes("recharge") || lower === "er") {
        return isEn ? "ER" : "Recarga";
    }
    // 3. Taxa Crítica / CRIT Rate
    if (lower.includes("taxa") || lower.includes("rate") || lower.includes("crit rate") || lower.includes("tx. cr")) {
        return isEn ? "CRIT%" : "Taxa%";
    }
    // 4. Dano Crítico / CRIT DMG
    if (lower.includes("dano crit") || lower.includes("crit dmg") || lower.includes("cdmg") || lower.includes("dano cr")) {
        return isEn ? "CDMG%" : "Dano%";
    }
    // 5. Efeito de Quebra / Break Effect
    if (lower.includes("quebra") || lower.includes("break")) {
        return isEn ? "Break%" : "Quebra%";
    }
    // 6. Taxa de Acerto de Efeito / EHR
    if (lower.includes("acerto") || lower.includes("ehr") || lower.includes("hit rate")) {
        return isEn ? "EHR%" : "Acerto%";
    }
    // 7. Resistência a Efeito / RES
    if (lower.includes("res a efeito") || lower.includes("res efeito") || lower.includes("effect res")) {
        return "RES%";
    }
    // 8. Bônus de Cura / Healing Bonus
    if (lower.includes("cura") || lower.includes("heal")) {
        return isEn ? "Heal%" : "Cura%";
    }
    // 9. Velocidade / Speed
    if (lower.includes("vel") || lower.includes("spd") || lower.includes("speed")) {
        return isEn ? "SPD" : "VEL";
    }
    // 10. Proficiência Elemental / EM
    if ((lower.includes("profici") && !lower.includes("anom")) || lower.includes("elemental mastery") || lower === "em") {
        return "EM";
    }
    // 11. Proficiência de Anomalia / AP
    if (lower.includes("anomalia") || lower.includes("anomaly")) {
        return "AP";
    }
    // 12. Perfuração / PEN Ratio
    if (lower.includes("perfur") || lower.includes("pen")) {
        return "PEN%";
    }
    // 13. Impacto / Impact
    if (lower.includes("impact")) {
        return isEn ? "Impact" : "Impacto";
    }
    // 14. Bônus Elementais
    if (lower.includes("fogo") || lower.includes("fire") || lower.includes("pyro")) return isEn ? (gameId === "genshin" ? "Pyro%" : "Fire%") : "D. Fogo%";
    if (lower.includes("gelo") || lower.includes("ice") || lower.includes("cryo")) return isEn ? (gameId === "genshin" ? "Cryo%" : "Ice%") : "D. Gelo%";
    if (lower.includes("vento") || lower.includes("wind") || lower.includes("anemo")) return isEn ? (gameId === "genshin" ? "Anemo%" : "Wind%") : "D. Vento%";
    if (lower.includes("raio") || lower.includes("lightning") || lower.includes("electro") || lower.includes("elétr")) return isEn ? (gameId === "genshin" ? "Electro%" : (gameId === "zzz" ? "Elec%" : "Light%")) : "D. Raio%";
    if (lower.includes("quânt") || lower.includes("quantum")) return isEn ? "Quant%" : "D. Quânt%";
    if (lower.includes("imagin") || lower.includes("imaginary")) return isEn ? "Imag%" : "D. Imag%";
    if (lower.includes("físic") || lower.includes("physic")) return isEn ? "Phys%" : "D. Físico%";
    if (lower.includes("hydro")) return isEn ? "Hydro%" : "D. Hydro%";
    if (lower.includes("geo")) return isEn ? "Geo%" : "D. Geo%";
    if (lower.includes("dendro")) return isEn ? "Dendro%" : "D. Dendro%";
    if (lower.includes("éter") || lower.includes("ether")) return isEn ? "Ether%" : "D. Éter%";
    if (lower.includes("dano elem") || lower.includes("elem. dmg")) return isEn ? "Elem%" : "D. Elem%";

    // 15. Stats Base (ATK, HP, DEF)
    if (lower.includes("atq") || lower.includes("atk") || lower.includes("ataque") || lower.includes("attack")) {
        return isEn ? (hasPct ? "ATK%" : "ATK") : (hasPct ? "ATQ%" : "ATQ");
    }
    if (lower.includes("hp") || lower.includes("vida") || lower.includes("pv")) {
        return isEn ? (hasPct ? "HP%" : "HP") : (hasPct ? "Vida%" : "Vida");
    }
    if (lower.includes("def")) {
        return hasPct ? "DEF%" : "DEF";
    }

    // Fallback seguro via sanitizeStatName
    let clean = typeof sanitizeStatName === "function" ? sanitizeStatName(s) : s;
    if (clean.length > 8) {
        clean = clean.substring(0, 7) + ".";
    }
    if (hasPct && !clean.includes("%")) clean += "%";
    return clean;
}

// 11. Extração de Conjuntos, Ícones Representativos e Atributos Principais
function extractTeamCardRelics(gameId, char) {
    const relics = char.relics || char.artifacts || char.discs || char.pieces || [];
    let rawSets = char.sets || [];

    // Filtra e formata sets excluindo 1 peça avulsa e padronizando notação concisa (4p / 2p)
    let validSets = [];
    if (rawSets && rawSets.length > 0) {
        rawSets.forEach(s => {
            const str = String(s).trim();
            // Ignora peças avulsas de 1 peça (não formam conjunto ativo)
            if (/\(1\s*[^)]*\)/i.test(str) || /^1x\s+/i.test(str)) {
                return;
            }
            let clean = str.replace(/\s*\(([24])\s*[^)]*\)/i, ' ($1p)');
            clean = clean.replace(/^([24])x\s+/i, '$1p ');
            validSets.push(clean.trim());
        });
    }

    if (validSets.length === 0 && relics && relics.length > 0) {
        const counts = {};
        relics.forEach(r => {
            let sName = r.set_name || r.name;
            if (sName) {
                sName = sName.replace(/\s*\[\d+\]$/, '').replace(/\s+\d+$/, '').trim();
                counts[sName] = (counts[sName] || 0) + 1;
            }
        });
        for (const [k, count] of Object.entries(counts)) {
            if (count >= 4) validSets.push(`${k} (4p)`);
            else if (count >= 2) validSets.push(`${k} (2p)`);
        }
    }

    const setLines = validSets.length > 0 ? validSets.slice(0, 2) : [_isTeamEn() ? "No active set" : "Sem conjunto ativo"];
    const setTitle = setLines.join(" + ");

    const proxyIcon = (url) => {
        if (!url || typeof url !== "string") return null;
        if (url.startsWith("/api/proxy_image") || url.startsWith("/assets/") || url.startsWith("data:")) return url;
        if (url.startsWith("http")) return `/api/proxy_image?url=${encodeURIComponent(url)}`;
        return url;
    };

    // Extração do ícone representativo do set
    const setIcons = [];
    if (relics.length > 0) {
        if (gameId === "hsr") {
            const head = relics.find(r => String(r.slot).toLowerCase().includes("cabeça") || r.slot === "1" || r.slot === 1) || relics[0];
            const sphere = relics.find(r => String(r.slot).toLowerCase().includes("esfera") || r.slot === "5" || r.slot === 5);
            if (head && head.icon) setIcons.push(proxyIcon(head.icon));
            if (sphere && sphere.icon && sphere.icon !== (head && head.icon)) setIcons.push(proxyIcon(sphere.icon));
        } else if (gameId === "genshin") {
            const flower = relics.find(r => r.slot === "1" || r.slot === 1 || String(r.slot).toLowerCase().includes("flor")) || relics[0];
            if (flower && flower.icon) setIcons.push(proxyIcon(flower.icon));
            if (setLines.length > 1) {
                const other = relics.find(r => r.icon && r.icon !== (flower && flower.icon));
                if (other && other.icon) setIcons.push(proxyIcon(other.icon));
            }
        } else if (gameId === "zzz") {
            const d1 = relics.find(r => String(r.slot).includes("1")) || relics[0];
            const d5 = relics.find(r => String(r.slot).includes("5"));
            if (d1 && d1.icon) setIcons.push(proxyIcon(d1.icon));
            if (d5 && d5.icon && d5.icon !== (d1 && d1.icon)) setIcons.push(proxyIcon(d5.icon));
        }

        if (setIcons.length === 0) {
            const first = relics.find(r => r.icon);
            if (first && first.icon) setIcons.push(proxyIcon(first.icon));
        }
    }
    const setIcon = setIcons.length > 0 ? setIcons[0] : null;

    const isEn = _isTeamEn();
    const cleanChipStat = (raw) => formatChipStat(raw, gameId, isEn);

    const chips = [];
    if (gameId === "genshin") {
        const sands = relics.find(r => r.slot === "3" || r.slot === "areia" || String(r.name).toLowerCase().includes("areia"));
        const goblet = relics.find(r => r.slot === "4" || r.slot === "calice" || r.slot === "cálice" || r.slot === "copo");
        const circlet = relics.find(r => r.slot === "5" || r.slot === "tiara" || r.slot === "coroa");
        chips.push({ slot: "A", val: cleanChipStat(sands ? sands.main : (isEn ? "ATK%" : "ATQ%")) });
        chips.push({ slot: "C", val: cleanChipStat(goblet ? goblet.main : (isEn ? "Elem%" : "D. Elem%")) });
        chips.push({ slot: "T", val: cleanChipStat(circlet ? circlet.main : (isEn ? "CRIT%" : "Taxa%")) });
    } else if (gameId === "hsr") {
        const body = relics.find(r => String(r.slot).toLowerCase().includes("corpo") || r.slot === "3");
        const feet = relics.find(r => String(r.slot).toLowerCase().includes("pés") || String(r.slot).toLowerCase().includes("bota") || r.slot === "4");
        const sphere = relics.find(r => String(r.slot).toLowerCase().includes("esfera") || r.slot === "5");
        const rope = relics.find(r => String(r.slot).toLowerCase().includes("corda") || r.slot === "6");
        chips.push({ slot: "C", val: cleanChipStat(body ? body.main : (isEn ? "CRIT%" : "Taxa%")) });
        chips.push({ slot: "P", val: cleanChipStat(feet ? feet.main : (isEn ? "SPD" : "VEL")) });
        chips.push({ slot: "E", val: cleanChipStat(sphere ? sphere.main : (isEn ? "Elem%" : "D. Elem%")) });
        chips.push({ slot: "L", val: cleanChipStat(rope ? rope.main : "ERR") });
    } else if (gameId === "zzz") {
        const d4 = relics.find(r => String(r.slot).includes("4"));
        const d5 = relics.find(r => String(r.slot).includes("5"));
        const d6 = relics.find(r => String(r.slot).includes("6"));
        chips.push({ slot: "4", val: cleanChipStat(d4 ? d4.main : (isEn ? "CRIT%" : "Taxa%")) });
        chips.push({ slot: "5", val: cleanChipStat(d5 ? d5.main : (isEn ? "Elem%" : "D. Elem%")) });
        chips.push({ slot: "6", val: cleanChipStat(d6 ? d6.main : "ERR") });
    }

    return { setTitle, setLines, setIcon, setIcons, chips };
}

// 12. Card de Time em Canvas 2D (2400×1350). A prévia na tela é o próprio arquivo exportado.
const TEAM_RANK_LABEL = { genshin: ["Constelações", "Constellations"], hsr: ["Eidolons", "Eidolons"], zzz: ["Mindscapes", "Mindscapes"] };
const TEAM_GEAR_LABEL = { genshin: ["Artefatos", "Artifacts"], hsr: ["Relíquias", "Relics"], zzz: ["Discos", "Discs"] };
const _teamRenderSeq = {};

function _isFiveStar(char) {
    return Number(char.rarity) === 5 || String(char.rarity).toUpperCase() === "S";
}

// Nome e UID da conta: cache global primeiro, API uma única vez por jogo
async function _loadTeamAccount(gameId) {
    const known = window.globalOverview?.[gameId];
    if (known?.nickname) return known;
    window._accountFetchCache = window._accountFetchCache || {};
    window._accountFetchCache[gameId] ||= fetch(`/api/account/${gameId}`)
        .then((res) => (res.ok ? res.json() : null))
        .catch(() => null);
    const account = await window._accountFetchCache[gameId];
    if (!account?.nickname) {
        window._accountFetchCache[gameId] = null;
        return {};
    }
    window.globalOverview = window.globalOverview || {};
    window.globalOverview[gameId] = { ...(window.globalOverview[gameId] || {}), nickname: account.nickname, uid: account.uid };
    return window.globalOverview[gameId];
}

function _teamSummary(gameId, members, en) {
    const pick = (pair) => pair[en ? 1 : 0];
    const elements = {};
    members.forEach((m) => {
        if (m.element) elements[m.element] = (elements[m.element] || 0) + 1;
    });
    const ranks = members.reduce((sum, m) => sum + Number(String(m.rank_str || "").match(/\d+/)?.[0] || 0), 0);
    return {
        elements: Object.entries(elements)
            .sort((a, b) => b[1] - a[1])
            .map(([name, count]) => `${formatElementDisplayName(name)}${count > 1 ? ` ×${count}` : ""}`)
            .join("  ·  "),
        investment: `${members.filter(_isFiveStar).length}× 5★  ·  ${ranks} ${pick(TEAM_RANK_LABEL[gameId] || TEAM_RANK_LABEL.hsr)}`,
    };
}

function _drawEmptyTeamSlot(ctx, x, y, w, h, index, en) {
    const { INK, chamferPath, drawText, font } = window.CanvasKit;
    ctx.save();
    ctx.setLineDash([16, 12]);
    chamferPath(ctx, x, y, w, h, 22);
    ctx.strokeStyle = INK.border;
    ctx.lineWidth = 3;
    ctx.stroke();
    ctx.restore();
    drawText(ctx, String(index + 1).padStart(2, "0"), x + w / 2, y + h / 2 - 10, { font: font(900, 96, "Outfit"), color: INK.surface3, align: "center" });
    drawText(ctx, en ? "Empty slot" : "Slot vazio", x + w / 2, y + h / 2 + 40, { font: font(700, 24), color: INK.muted, align: "center" });
}

async function _drawTeamSlot(ctx, gameId, char, x, y, w, h, en) {
    const kit = window.CanvasKit;
    const { INK, font, drawText } = kit;
    const accent = kit.elementColor(char.element, kit.brand(gameId).accent);
    const rarity = _isFiveStar(char) ? INK.gold : "#C084FC";
    const weapon = extractTeamCardWeapon(gameId, char);
    const gear = extractTeamCardRelics(gameId, char);
    const stats = extractTeamCardStats(gameId, char);
    const affinitive = window.getUnlockedAffinitiveEidolon?.(char) || null;
    const splashes = window.resolveCharacterSplashCandidates?.(char, gameId)?.splashCandidates || [];
    const [splash, elementIcon, weaponIcon, ...gearIcons] = await Promise.all([
        kit.loadFirstImage([getCharacterSplashArt(gameId, char), ...splashes, char.icon]),
        kit.loadImage(typeof getElementIconUrl === "function" ? getElementIconUrl(gameId, char.element) : ""),
        kit.loadImage(weapon.icon),
        ...(gear.setIcons || []).slice(0, 2).map(kit.loadImage),
    ]);
    const pad = 24;
    const inner = w - pad * 2;
    const artH = 520;

    // Arte
    ctx.save();
    kit.chamferPath(ctx, x, y, w, h, 22);
    ctx.clip();
    ctx.fillStyle = INK.surface;
    ctx.fillRect(x, y, w, h);
    kit.drawCover(ctx, splash, x, y, w, artH, { focusY: 0.12 });
    const fade = ctx.createLinearGradient(0, y + artH * 0.5, 0, y + artH);
    fade.addColorStop(0, "rgba(20,22,26,0)");
    fade.addColorStop(1, INK.surface);
    ctx.fillStyle = fade;
    ctx.fillRect(x, y + artH * 0.5, w, artH * 0.5 + 2);
    ctx.fillStyle = accent;
    ctx.fillRect(x, y, w, 8);
    ctx.restore();
    kit.chamferPath(ctx, x, y, w, h, 22);
    ctx.strokeStyle = INK.border;
    ctx.lineWidth = 3;
    ctx.stroke();

    kit.drawStamp(ctx, formatElementDisplayName(char.element), x + pad, y + 30, { color: accent, icon: elementIcon });
    const rankW = kit.drawStamp(ctx, char.rank_str || "C0", x + w - pad, y + 30, { color: rarity, solid: true, align: "right" });
    kit.drawStamp(ctx, `${en ? "Lv." : "Nv."} ${char.level}`, x + w - pad - rankW - 10, y + 30, { color: INK.text, align: "right" });

    // Identificação
    drawText(ctx, formatCharacterName(char.name), x + pad, y + artH - 46, { font: font(900, 44, "Outfit"), maxWidth: inner });
    const role = formatPathName(char.path || char.specialty || char.weapon_type, gameId);
    const starsW = drawText(ctx, "★".repeat(_isFiveStar(char) ? 5 : 4), x + w - pad, y + artH - 8, { font: font(700, 22), color: rarity, align: "right" });
    const roleText = affinitive ? `${role}  ·  ✦ ${affinitive.name || "Affinitive Eidolon"}` : role;
    drawText(ctx, roleText, x + pad, y + artH - 8, { font: font(600, 22), color: affinitive ? INK.gold : INK.muted, maxWidth: inner - starsW - 16 });

    // Arma
    let cy = y + artH + 18;
    kit.drawChamferRect(ctx, x + pad, cy, inner, 104, { cut: 12, fill: INK.surface2, accent });
    kit.drawPortrait(ctx, weaponIcon, x + pad + 20, cy + 14, 76, 76, INK.border);
    const refineW = weapon.refine ? kit.drawStamp(ctx, weapon.refine, x + w - pad - 14, cy + 34, { color: INK.gold, size: 20, align: "right" }) : 0;
    const weaponX = x + pad + 112;
    const weaponW = inner - 112 - refineW - 28;
    const lines = kit.drawTextBlock(ctx, gameName(weapon.name), weaponX, cy + 38, { font: font(800, 22), maxWidth: weaponW, lineHeight: 26 });
    drawText(ctx, weapon.level, weaponX, cy + 38 + lines * 26, { font: font(600, 19), color: INK.muted });

    // Conjunto e main stats
    cy += 118;
    kit.drawChamferRect(ctx, x + pad, cy, inner, 172, { cut: 12, fill: INK.surface2 });
    const icons = gearIcons.filter(Boolean);
    icons.forEach((img, i) => ctx.drawImage(img, x + pad + 16 + i * 58, cy + 18, 54, 54));
    const gearX = x + pad + 20 + icons.length * 58 + (icons.length ? 8 : 0);
    const gearW = x + w - pad - 14 - gearX;
    drawText(ctx, (TEAM_GEAR_LABEL[gameId] || TEAM_GEAR_LABEL.hsr)[en ? 1 : 0].toUpperCase(), gearX, cy + 30, { font: font(700, 17), color: INK.muted });
    if (gear.setLines.length > 1) {
        gear.setLines.forEach((line, i) => drawText(ctx, gameName(line), gearX, cy + 58 + i * 27, { font: font(700, 20), color: INK.green, maxWidth: gearW }));
    } else {
        kit.drawTextBlock(ctx, gameName(gear.setTitle), gearX, cy + 58, { font: font(700, 20), color: INK.green, maxWidth: gearW, lineHeight: 27 });
    }
    const chipW = (inner - 32 - (gear.chips.length - 1) * 8) / Math.max(1, gear.chips.length);
    gear.chips.forEach((chip, i) => {
        const chipX = x + pad + 16 + i * (chipW + 8);
        ctx.fillStyle = INK.surface3;
        ctx.fillRect(chipX, cy + 108, chipW, 46);
        const slotW = drawText(ctx, chip.slot, chipX + 8, cy + 138, { font: font(700, 17), color: INK.muted });
        const valueW = chipW - slotW - 20;
        let size = 19;
        for (ctx.font = font(800, size); size > 13 && ctx.measureText(chip.val).width > valueW; ctx.font = font(800, size)) size--;
        drawText(ctx, chip.val, chipX + 14 + slotW, cy + 138, { font: font(800, size), maxWidth: valueW });
    });

    // Atributos 4×2
    cy += 186;
    const cellW = (inner - 24) / 4;
    const cellH = (y + h - pad - cy - 8) / 2;
    stats.slice(0, 8).forEach((stat, i) => {
        const cellX = x + pad + (i % 4) * (cellW + 8);
        const cellY = cy + Math.floor(i / 4) * (cellH + 8);
        ctx.fillStyle = INK.surface2;
        ctx.fillRect(cellX, cellY, cellW, cellH);
        drawText(ctx, stat.label, cellX + cellW / 2, cellY + cellH / 2 - 8, { font: font(700, 17), color: INK.muted, align: "center", maxWidth: cellW - 8 });
        drawText(ctx, stat.val, cellX + cellW / 2, cellY + cellH / 2 + 24, { font: font(800, 24), color: stat.crit ? INK.gold : INK.text, align: "center", maxWidth: cellW - 8 });
    });
}

async function drawTeamCardCanvas(gameId) {
    const kit = window.CanvasKit;
    const en = _isTeamEn();
    const { teamName, members } = teamBuilderState[gameId];
    const team = [...members];
    const [{ canvas, ctx }, account] = await Promise.all([kit.createCard(), _loadTeamAccount(gameId)]);
    const { accent, name } = kit.brand(gameId);
    const summary = _teamSummary(gameId, team, en);
    kit.drawHeader(ctx, {
        accent,
        kicker: `${name}  ·  ${en ? "TEAM" : "TIME"}`,
        title: teamName || (en ? "Team build" : "Composição de time"),
        subtitle: summary.elements,
        maxWidth: 1500,
    });
    const right = kit.CARD_W - kit.MARGIN;
    kit.drawText(ctx, account.nickname || "", right, 84, { font: kit.font(900, 40, "Outfit"), align: "right", maxWidth: 640 });
    if (account.uid) kit.drawText(ctx, `UID ${account.uid}`, right, 122, { font: kit.font(600, 22), color: kit.INK.muted, align: "right" });
    if (team.length) kit.drawText(ctx, summary.investment, right, 160, { font: kit.font(700, 22), color: accent, align: "right" });

    const slots = TEAM_MAX_MEMBERS[gameId] || 4;
    const gap = 24;
    const slotW = (kit.CARD_W - kit.MARGIN * 2 - gap * (slots - 1)) / slots;
    await Promise.all(Array.from({ length: slots }, (_, i) => {
        const x = kit.MARGIN + i * (slotW + gap);
        return team[i]
            ? _drawTeamSlot(ctx, gameId, team[i], x, 194, slotW, 1090, en)
            : _drawEmptyTeamSlot(ctx, x, 194, slotW, 1090, i, en);
    }));
    kit.drawFooter(ctx);
    return canvas;
}

async function renderTeamExportCard(gameId) {
    const container = document.getElementById(`team-export-card-${gameId}`);
    const team = teamBuilderState[gameId];
    if (!container || !team) return;
    const en = _isTeamEn();
    const roster = window.globalRoster?.[gameId] || [];
    team.members.forEach((m) => {
        if (!Array.isArray(m.ex_ranks)) m.ex_ranks = roster.find((r) => r?.name === m.name)?.ex_ranks;
    });

    const seq = (_teamRenderSeq[gameId] = (_teamRenderSeq[gameId] || 0) + 1);
    const canvas = await drawTeamCardCanvas(gameId);
    if (seq !== _teamRenderSeq[gameId]) return;
    canvas.className = "team-card-canvas";
    canvas.setAttribute("role", "img");
    canvas.setAttribute("aria-label", `${en ? "Team card" : "Card de time"}: ${team.members.map((m) => formatCharacterName(m.name)).join(", ") || (en ? "empty" : "vazio")}`);

    const slots = document.createElement("div");
    slots.className = "team-card-slots";
    slots.innerHTML = team.members.map((m, i) => `
        <sakuga-button class="slot-remove-btn sk-xs" variant="secondary" onclick="window.removeTeamMember('${gameId}', ${i})" aria-label="${en ? "Remove" : "Remover"} ${escapeHtml(formatCharacterName(m.name))}">
            ${i + 1} · ${escapeHtml(formatCharacterName(m.name))} <i class="fa-solid fa-xmark"></i>
        </sakuga-button>`).join("");
    container.replaceChildren(slots, canvas);
}

const _dirtyTeamLang = { genshin: false, hsr: false, zzz: false };

// 13. Renderiza a tela do Construtor de Time
window.renderTeamBuilderView = function(gameId) {
    _dirtyTeamLang[gameId] = false;
    window.renderTeamRosterSelector(gameId);
    window.updateTeamUI(gameId);
};

// 14. Exportação: desenha o card de novo para garantir builds e nome atualizados
async function _withTeamCard(gameId, buttonClass, busyText, action) {
    const en = _isTeamEn();
    if (!teamBuilderState[gameId]?.members.length) {
        showToast(en ? "Add at least 1 character to the team first." : "Adicione pelo menos 1 personagem ao time.", "warning");
        return;
    }
    const button = document.querySelector(`#view-teamcard-${gameId} .${buttonClass}`);
    const originalHtml = button?.innerHTML;
    if (button) {
        button.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> ${busyText}`;
        button.disabled = true;
    }
    try {
        await action(await drawTeamCardCanvas(gameId), en);
    } catch (err) {
        console.error("Erro na exportação do card de time:", err);
        showToast(`Erro ao exportar card: ${err.message}`, "error");
    } finally {
        if (button) {
            button.innerHTML = originalHtml;
            button.disabled = false;
        }
    }
}

window.exportTeamCardPNG = function(gameId) {
    return _withTeamCard(gameId, "export-team-btn", _isTeamEn() ? "Rendering..." : "Gerando...", (canvas, en) => {
        const link = document.createElement("a");
        link.download = `Card_Time_${gameId.toUpperCase()}_${getSafeFileName(teamBuilderState[gameId].teamName || "Team")}.png`;
        link.href = canvas.toDataURL("image/png");
        link.click();
        showToast(en ? "Team card exported (2400×1350)." : "Card de time exportado (2400×1350).", "success");
    });
};

// 15. Copia a imagem; sem suporte do navegador, baixa o PNG
window.copyTeamCardClipboard = function(gameId) {
    return _withTeamCard(gameId, "copy-team-btn", _isTeamEn() ? "Rendering..." : "Gerando...", async (canvas) => {
        try {
            const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
            await navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]);
        } catch (err) {
            console.warn("[TEAM] Cópia indisponível, baixando PNG:", err);
            await window.exportTeamCardPNG(gameId);
            return;
        }
        showToast("Imagem do time copiada para a área de transferência! Cole no Discord ou WhatsApp.", "success");
    });
};

if (typeof ensureCharacterBuildData !== 'undefined') window.ensureCharacterBuildData = ensureCharacterBuildData;
if (typeof extractTeamCardRelics !== 'undefined') window.extractTeamCardRelics = extractTeamCardRelics;
if (typeof extractTeamCardStats !== 'undefined') window.extractTeamCardStats = extractTeamCardStats;
if (typeof extractTeamCardWeapon !== 'undefined') window.extractTeamCardWeapon = extractTeamCardWeapon;
if (typeof getCharacterSplashArt !== 'undefined') window.getCharacterSplashArt = getCharacterSplashArt;
if (typeof renderTeamExportCard !== 'undefined') window.renderTeamExportCard = renderTeamExportCard;
if (typeof teamBuilderState !== 'undefined') window.teamBuilderState = teamBuilderState;
if (typeof toggleCharacterInTeam !== 'undefined') window.toggleCharacterInTeam = toggleCharacterInTeam;
if (typeof updateTeamUI !== 'undefined') window.updateTeamUI = updateTeamUI;
// ==========================================
// LISTENER DE INTERNACIONALIZAÇÃO (i18n)
// ==========================================
// A galeria pode terminar de carregar depois que o montador já abriu: a grade acompanha o roster.
window.addEventListener("app:rosterLoaded", (ev) => {
    const gameId = ev.detail?.gameId;
    if (gameId && document.getElementById(`team-roster-grid-${gameId}`)) {
        window.renderTeamBuilderView(gameId);
    }
});

window.addEventListener("app:languageChanged", () => {
    try {
        ['genshin', 'hsr', 'zzz'].forEach(gid => {
            const tabEl = document.getElementById(`tab-${gid}`);
            const subEl = document.getElementById(`view-teamcard-${gid}`);
            const isVisible = Boolean(tabEl?.classList.contains("active") && subEl?.classList.contains("active"));
            if (!isVisible) {
                _dirtyTeamLang[gid] = true;
                return;
            }
            _dirtyTeamLang[gid] = false;
            if (document.getElementById(`team-export-card-${gid}`) && typeof renderTeamExportCard === "function") {
                renderTeamExportCard(gid);
            }
            if (document.getElementById(`team-roster-grid-${gid}`) && typeof window.renderTeamRosterSelector === "function") {
                window.renderTeamRosterSelector(gid);
            }
        });
    } catch (e) {
        console.warn("[TEAM] Erro ao atualizar idioma:", e);
    }
});

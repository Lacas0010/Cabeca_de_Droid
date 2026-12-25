// ==========================================================================
// Módulo: gacha_sim.js
// Cabeça de Droid - Vanilla ES6 Module
// ==========================================================================

// ==========================================
// SIMULADOR DE GACHA ULTRA PREMIUM LOGIC
// ==========================================

window.GACHA_TERMS = {
    genshin: {
        gameName: "Genshin Impact",
        currency: "Gemas",
        gemCostPerPull: 160,
        term: "Constelação",
        termPlural: "Constelações",
        prefix: "C",
        unownedLabel: "Não possui (0 cópias)",
        ranks: [
            { val: 0, label: "C0 (Personagem Base)" },
            { val: 1, label: "C1 (1ª Constelação)" },
            { val: 2, label: "C2 (2ª Constelação)" },
            { val: 3, label: "C3 (3ª Constelação)" },
            { val: 4, label: "C4 (4ª Constelação)" },
            { val: 5, label: "C5 (5ª Constelação)" },
            { val: 6, label: "C6 (Constelação Máxima)" }
        ],
        character: {
            term: "Constelação",
            termPlural: "Constelações",
            prefix: "C",
            unownedLabel: "Não possui (0 cópias)",
            maxPity: 89,
            pityTitle: "Pity de Personagem (0-89):",
            guaranteedNormal: "50/50 Ativo (Normal)",
            guaranteedWon: "Garantido (Perdeu 50/50 anterior)",
            ranks: [
                { val: 0, label: "C0 (Personagem Base)" },
                { val: 1, label: "C1 (1ª Constelação)" },
                { val: 2, label: "C2 (2ª Constelação)" },
                { val: 3, label: "C3 (3ª Constelação)" },
                { val: 4, label: "C4 (4ª Constelação)" },
                { val: 5, label: "C5 (5ª Constelação)" },
                { val: 6, label: "C6 (Constelação Máxima)" }
            ]
        },
        weapon: {
            term: "Refinamento",
            termPlural: "Refinamentos",
            prefix: "R",
            unownedLabel: "Não possui a arma (0 cópias)",
            maxPity: 79,
            pityTitle: "Pity de Arma (0-79):",
            guaranteedNormal: "Caminho Divino / 75/25 Ativo",
            guaranteedWon: "Garantido (Destino / 100%)",
            ranks: [
                { val: 0, label: "R1 (Arma Base)" },
                { val: 1, label: "R2 (Refinamento 2)" },
                { val: 2, label: "R3 (Refinamento 3)" },
                { val: 3, label: "R4 (Refinamento 4)" },
                { val: 4, label: "R5 (Refinamento Máximo)" }
            ]
        }
    },
    hsr: {
        gameName: "Honkai: Star Rail",
        currency: "Jades",
        gemCostPerPull: 160,
        term: "Eidolon",
        termPlural: "Eidolons",
        prefix: "E",
        unownedLabel: "Não possui (0 cópias)",
        ranks: [
            { val: 0, label: "E0 (Personagem Base)" },
            { val: 1, label: "E1 (1º Eidolon)" },
            { val: 2, label: "E2 (2º Eidolon)" },
            { val: 3, label: "E3 (3º Eidolon)" },
            { val: 4, label: "E4 (4º Eidolon)" },
            { val: 5, label: "E5 (5º Eidolon)" },
            { val: 6, label: "E6 (Eidolon Máximo)" }
        ],
        character: {
            term: "Eidolon",
            termPlural: "Eidolons",
            prefix: "E",
            unownedLabel: "Não possui (0 cópias)",
            maxPity: 89,
            pityTitle: "Pity de Personagem (0-89):",
            guaranteedNormal: "50/50 Ativo (Normal)",
            guaranteedWon: "Garantido (Perdeu 50/50 anterior)",
            ranks: [
                { val: 0, label: "E0 (Personagem Base)" },
                { val: 1, label: "E1 (1º Eidolon)" },
                { val: 2, label: "E2 (2º Eidolon)" },
                { val: 3, label: "E3 (3º Eidolon)" },
                { val: 4, label: "E4 (4º Eidolon)" },
                { val: 5, label: "E5 (5º Eidolon)" },
                { val: 6, label: "E6 (Eidolon Máximo)" }
            ]
        },
        weapon: {
            term: "Sobreposição",
            termPlural: "Sobreposições",
            prefix: "S",
            unownedLabel: "Não possui o Cone de Luz (0 cópias)",
            maxPity: 79,
            pityTitle: "Pity de Cone de Luz (0-79):",
            guaranteedNormal: "75/25 Ativo (Normal)",
            guaranteedWon: "Garantido (Perdeu 75/25 anterior)",
            ranks: [
                { val: 0, label: "S1 (Cone de Luz Base)" },
                { val: 1, label: "S2 (Sobreposição 2)" },
                { val: 2, label: "S3 (Sobreposição 3)" },
                { val: 3, label: "S4 (Sobreposição 4)" },
                { val: 4, label: "S5 (Sobreposição Máxima)" }
            ]
        }
    },
    zzz: {
        gameName: "Zenless Zone Zero",
        currency: "Policromos",
        gemCostPerPull: 160,
        term: "Mindscape Cinema",
        termPlural: "Mindscapes",
        prefix: "M",
        unownedLabel: "Não possui (0 cópias)",
        ranks: [
            { val: 0, label: "M0 (Agente Base)" },
            { val: 1, label: "M1 (1º Cinema)" },
            { val: 2, label: "M2 (2º Cinema)" },
            { val: 3, label: "M3 (3º Cinema)" },
            { val: 4, label: "M4 (4º Cinema)" },
            { val: 5, label: "M5 (5º Cinema)" },
            { val: 6, label: "M6 (Mindscape Máximo)" }
        ],
        character: {
            term: "Mindscape Cinema",
            termPlural: "Mindscapes",
            prefix: "M",
            unownedLabel: "Não possui (0 cópias)",
            maxPity: 89,
            pityTitle: "Pity de Agente (0-89):",
            guaranteedNormal: "50/50 Ativo (Normal)",
            guaranteedWon: "Garantido (Perdeu 50/50 anterior)",
            ranks: [
                { val: 0, label: "M0 (Agente Base)" },
                { val: 1, label: "M1 (1º Cinema)" },
                { val: 2, label: "M2 (2º Cinema)" },
                { val: 3, label: "M3 (3º Cinema)" },
                { val: 4, label: "M4 (4º Cinema)" },
                { val: 5, label: "M5 (5º Cinema)" },
                { val: 6, label: "M6 (Mindscape Máximo)" }
            ]
        },
        weapon: {
            term: "Modificação de Motor",
            termPlural: "Modificações",
            prefix: "★",
            unownedLabel: "Não possui o Motor-W (0 cópias)",
            maxPity: 79,
            pityTitle: "Pity de Motor-W (0-79):",
            guaranteedNormal: "75/25 Ativo (Normal)",
            guaranteedWon: "Garantido (Perdeu 75/25 anterior)",
            ranks: [
                { val: 0, label: "★1 (Motor-W Base)" },
                { val: 1, label: "★2 (Modificação 2)" },
                { val: 2, label: "★3 (Modificação 3)" },
                { val: 3, label: "★4 (Modificação 4)" },
                { val: 4, label: "★5 (Modificação Máxima)" }
            ]
        }
    }
};

window.getGachaTerms = function(gameId, bannerType = "character") {

    const g = window.GACHA_TERMS[gameId] || window.GACHA_TERMS.genshin;
    const bType = (bannerType || "character").toLowerCase();
    const typeTerms = g[bType] || g.character || g;

    if (!isEn) {
        return {
            gameName: g.gameName,
            currency: g.currency,
            gemCostPerPull: g.gemCostPerPull,
            term: typeTerms.term,
            termPlural: typeTerms.termPlural,
            prefix: typeTerms.prefix,
            unownedLabel: typeTerms.unownedLabel,
            maxPity: typeTerms.maxPity || 89,
            pityTitle: typeTerms.pityTitle || "Pity Atual (0-89):",
            guaranteedNormal: typeTerms.guaranteedNormal || "50/50 Ativo (Normal)",
            guaranteedWon: typeTerms.guaranteedWon || "Garantido",
            ranks: typeTerms.ranks || []
        };
    }

    // English Terms
    let currencyEn = "Primogems";
    if (gameId === "hsr") currencyEn = "Stellar Jades";
    else if (gameId === "zzz") currencyEn = "Polychromes";

    let termEn = "Constellation";
    let termPluralEn = "Constellations";
    let unownedEn = "Not owned (0 copies)";
    let pityTitleEn = "Character Pity (0-89):";
    let guarNormEn = "50/50 Active (Normal)";
    let guarWonEn = "Guaranteed (Lost previous 50/50)";
    let ranksEn = [];

    if (bType === "weapon") {
        if (gameId === "genshin") {
            termEn = "Refinement";
            termPluralEn = "Refinements";
            unownedEn = "Weapon not owned (0 copies)";
            pityTitleEn = "Weapon Pity (0-79):";
            guarNormEn = "Epitomized Path / 75/25 Active";
            guarWonEn = "Guaranteed (Fate / 100%)";
            ranksEn = [
                { val: 0, label: "R1 (Base Weapon)" },
                { val: 1, label: "R2 (Refinement 2)" },
                { val: 2, label: "R3 (Refinement 3)" },
                { val: 3, label: "R4 (Refinement 4)" },
                { val: 4, label: "R5 (Max Refinement)" }
            ];
        } else if (gameId === "hsr") {
            termEn = "Superimposition";
            termPluralEn = "Superimpositions";
            unownedEn = "Light Cone not owned (0 copies)";
            pityTitleEn = "Light Cone Pity (0-79):";
            guarNormEn = "75/25 Active (Normal)";
            guarWonEn = "Guaranteed (Lost previous 75/25)";
            ranksEn = [
                { val: 0, label: "S1 (Base Light Cone)" },
                { val: 1, label: "S2 (Superimposition 2)" },
                { val: 2, label: "S3 (Superimposition 3)" },
                { val: 3, label: "S4 (Superimposition 4)" },
                { val: 4, label: "S5 (Max Superimposition)" }
            ];
        } else if (gameId === "zzz") {
            termEn = "Modification";
            termPluralEn = "Modifications";
            unownedEn = "W-Engine not owned (0 copies)";
            pityTitleEn = "W-Engine Pity (0-79):";
            guarNormEn = "75/25 Active (Normal)";
            guarWonEn = "Guaranteed (Lost previous 75/25)";
            ranksEn = [
                { val: 0, label: "W1 (Base W-Engine)" },
                { val: 1, label: "W2 (Modification 2)" },
                { val: 2, label: "W3 (Modification 3)" },
                { val: 3, label: "W4 (Modification 4)" },
                { val: 4, label: "W5 (Max Modification)" }
            ];
        }
    } else {
        if (gameId === "genshin") {
            ranksEn = [
                { val: 0, label: "C0 (Base Character)" },
                { val: 1, label: "C1 (1st Constellation)" },
                { val: 2, label: "C2 (2nd Constellation)" },
                { val: 3, label: "C3 (3rd Constellation)" },
                { val: 4, label: "C4 (4th Constellation)" },
                { val: 5, label: "C5 (5th Constellation)" },
                { val: 6, label: "C6 (Max Constellation)" }
            ];
        } else if (gameId === "hsr") {
            termEn = "Eidolon";
            termPluralEn = "Eidolons";
            pityTitleEn = "Character Pity (0-89):";
            ranksEn = [
                { val: 0, label: "E0 (Base Character)" },
                { val: 1, label: "E1 (1st Eidolon)" },
                { val: 2, label: "E2 (2nd Eidolon)" },
                { val: 3, label: "E3 (3rd Eidolon)" },
                { val: 4, label: "E4 (4th Eidolon)" },
                { val: 5, label: "E5 (5th Eidolon)" },
                { val: 6, label: "E6 (Max Eidolon)" }
            ];
        } else if (gameId === "zzz") {
            termEn = "Mindscape Cinema";
            termPluralEn = "Mindscapes";
            pityTitleEn = "Agent Pity (0-89):";
            ranksEn = [
                { val: 0, label: "M0 (Base Agent)" },
                { val: 1, label: "M1 (1st Cinema)" },
                { val: 2, label: "M2 (2nd Cinema)" },
                { val: 3, label: "M3 (3rd Cinema)" },
                { val: 4, label: "M4 (4th Cinema)" },
                { val: 5, label: "M5 (5th Cinema)" },
                { val: 6, label: "M6 (Max Cinema)" }
            ];
        }
    }

    return {
        gameName: g.gameName,
        currency: currencyEn,
        gemCostPerPull: g.gemCostPerPull,
        term: termEn,
        termPlural: termPluralEn,
        prefix: typeTerms.prefix,
        unownedLabel: unownedEn,
        maxPity: typeTerms.maxPity || 89,
        pityTitle: pityTitleEn,
        guaranteedNormal: guarNormEn,
        guaranteedWon: guarWonEn,
        ranks: ranksEn
    };
};

function formatShortBannerDate(isoDate, isEn) {
    if (!isoDate || typeof isoDate !== "string") return "";
    const m = isoDate.match(/^(\d{4})-(\d{2})-(\d{2})/);
    if (!m) return isoDate;
    return isEn ? `${m[2]}/${m[3]}` : `${m[3]}/${m[2]}`;
}

function getBannerDurationBadgeText(banner, isEn) {
    const dt = String(banner?.duration_type || "").toLowerCase();
    if (dt === "full_patch" || banner?.is_full_patch) {
        return isEn ? "Full Patch" : "Patch Inteiro";
    }
    if (dt === "collab") {
        return "Collab";
    }
    if (dt === "phase_2" || Number(banner?.phase) === 2) {
        return isEn ? "Phase 2" : "2ª Fase";
    }
    if (dt === "phase_1" || Number(banner?.phase) === 1) {
        return isEn ? "Phase 1" : "1ª Fase";
    }
    return isEn ? "Active" : "Ativo";
}

function formatBannerScheduleBadge(banner, defaultsData) {
    const isEn = Boolean(window.isEn);
    const durationText = getBannerDurationBadgeText(banner, isEn);
    const patchMatch = String(banner?.patch_label || defaultsData?.patch_info || "").match(/Patch\s+\d+(?:\.\d+)?/i);
    const patchPrefix = patchMatch ? patchMatch[0] : "";

    let dateText = "";
    if (banner?.start_date && banner?.end_date) {
        dateText = `${formatShortBannerDate(banner.start_date, isEn)} – ${formatShortBannerDate(banner.end_date, isEn)}`;
    } else if (banner?.start_date && banner?.duration_type === "collab") {
        dateText = isEn ? `Since ${banner.start_date}` : `Desde ${formatShortBannerDate(banner.start_date, false)}`;
    } else if (banner?.date_range) {
        dateText = banner.date_range;
    }

    const parts = [];
    if (patchPrefix) parts.push(patchPrefix);
    parts.push(durationText);
    if (dateText) parts.push(dateText);

    if (banner?.duration_type !== "collab") {
        const isPhase1Turnover = banner?.duration_type === "phase_1" || (Number(banner?.phase) === 1 && !banner?.is_full_patch);
        const fallbackTime = isPhase1Turnover
            ? (defaultsData?.game_id === "genshin" ? "20:00" : "14:00")
            : "23:30";
        const schedTime = banner?.banner_time || fallbackTime;
        const turnPrefix = isPhase1Turnover
            ? (isEn ? "Ends" : "Virada")
            : (isEn ? "Patch Ends" : "Virada Att");
        parts.push(`${turnPrefix} ${schedTime}`);
    }
    return parts.join(" • ");
}

function formatBannerCountdown(endAtIso, isEn, compact = false) {
    if (!endAtIso) {
        return { text: isEn ? "Long-term" : "Sem fim fixo", state: "collab" };
    }
    const targetMs = Date.parse(endAtIso);
    if (Number.isNaN(targetMs)) {
        return { text: isEn ? "Unavailable" : "Indisponível", state: "collab" };
    }
    const diffMs = targetMs - Date.now();
    if (diffMs <= 0) {
        return { text: isEn ? "Ended" : "Encerrado", state: "expired" };
    }
    const totalSec = Math.floor(diffMs / 1000);
    const days = Math.floor(totalSec / 86400);
    const hours = Math.floor((totalSec % 86400) / 3600);
    const mins = Math.floor((totalSec % 3600) / 60);
    const secs = totalSec % 60;
    const pad = (n) => String(n).padStart(2, "0");

    if (days >= 1) {
        const state = days < 2 ? "soon" : "normal";
        return {
            text: compact ? `${days}d ${pad(hours)}h` : `${days}d ${pad(hours)}h ${pad(mins)}m`,
            state,
        };
    }
    return {
        text: compact ? `${pad(hours)}h ${pad(mins)}m` : `${pad(hours)}h ${pad(mins)}m ${pad(secs)}s`,
        state: "urgent",
    };
}

function formatBannerEndTooltip(endAtIso, isPhase1Turnover, isEn) {
    if (!endAtIso) {
        return isEn ? "Special collaboration banner with no fixed end date" : "Banner especial de colaboração sem data fixa de término";
    }
    const dt = new Date(endAtIso);
    if (Number.isNaN(dt.getTime())) return "";
    try {
        const formatted = new Intl.DateTimeFormat(isEn ? "en-US" : "pt-BR", {
            day: "2-digit",
            month: "2-digit",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit",
        }).format(dt);
        if (isEn) {
            return isPhase1Turnover ? `Phase 1 ends on ${formatted}` : `Ends with patch maintenance on ${formatted}`;
        }
        return isPhase1Turnover ? `Virada da 1ª Fase em ${formatted}` : `Virada de atualização em ${formatted}`;
    } catch (_) {
        return endAtIso;
    }
}

let _activeBannerCdTimer = null;
let _activeBannerCdVisBound = false;

function isActiveBannerCountdownVisible() {
    if (document.hidden) return false;
    const tabGacha = document.getElementById("tab-gacha");
    if (!tabGacha?.classList.contains("active")) return false;
    const planView = document.getElementById("gacha-view-plan");
    if (planView && !planView.classList.contains("active")) return false;
    const bannerFold = document.getElementById("plan-banner-fold");
    if (bannerFold && !bannerFold.open) return false;
    return true;
}

function tickActiveBannerCountdowns() {
    if (!isActiveBannerCountdownVisible()) return;
    const nodes = document.querySelectorAll(".gacha-banner-cd-value[data-banner-end-at]");
    if (!nodes.length) return;
    const isEn = Boolean(window.isEn);
    nodes.forEach((el) => {
        const iso = el.getAttribute("data-banner-end-at");
        if (!iso) return;
        const compact = el.getAttribute("data-compact") === "1";
        const cd = formatBannerCountdown(iso, isEn, compact);
        el.textContent = cd.text;
        const host = el.closest(".gacha-banner-countdown-badge, .gacha-banner-tab-cd");
        if (host) {
            host.classList.remove("banner-cd-normal", "banner-cd-soon", "banner-cd-urgent", "banner-cd-expired", "banner-cd-collab");
            host.classList.add(`banner-cd-${cd.state}`);
        }
    });
}
window.tickActiveBannerCountdowns = tickActiveBannerCountdowns;

function ensureActiveBannerCountdownTicker() {
    if (!_activeBannerCdTimer) {
        _activeBannerCdTimer = setInterval(tickActiveBannerCountdowns, 1000);
    }
    if (!_activeBannerCdVisBound) {
        _activeBannerCdVisBound = true;
        document.addEventListener("visibilitychange", () => {
            if (!document.hidden) tickActiveBannerCountdowns();
        });
    }
    const bannerFold = document.getElementById("plan-banner-fold");
    if (bannerFold && !bannerFold.dataset.cdToggleBound) {
        bannerFold.dataset.cdToggleBound = "true";
        bannerFold.addEventListener("toggle", () => {
            if (bannerFold.open) tickActiveBannerCountdowns();
        });
    }
}

window.renderActiveBannerCard = function(defaultsData, selectedIndex = 0, bannerTypeOverride = null) {
    if (!defaultsData) return;

    const bannerType = bannerTypeOverride || "character";
    const availableBanners = bannerType === "weapon"
        ? (defaultsData.available_weapon_banners || [])
        : (defaultsData.available_banners || []);

    const currentBanner = availableBanners[selectedIndex] || (availableBanners.length > 0 ? availableBanners[0] : (defaultsData.active_banner_character ? {
        character_name: defaultsData.active_banner_character,
        banner_title: defaultsData.active_banner_title,
        banner_image: defaultsData.active_banner_image,
        character_info: defaultsData.active_character_info,
        featured_4stars: defaultsData.featured_4stars,
        featured_4stars_info: defaultsData.featured_4stars_info
    } : null));

    if (!currentBanner) return;

    // 1. Badge de Patch/Fase e Datas Individuais do Banner Selecionado
    window.lastDefaultsData = defaultsData;
    const isEnNow = Boolean(window.isEn);
    const patchBadge = document.getElementById("gacha-banner-patch-badge");
    if (patchBadge) {
        patchBadge.textContent = formatBannerScheduleBadge(currentBanner, defaultsData);
        patchBadge.classList.remove("phase-full", "phase-collab", "phase-2");
        if (currentBanner.duration_type === "full_patch" || currentBanner.is_full_patch) {
            patchBadge.classList.add("phase-full");
        } else if (currentBanner.duration_type === "collab") {
            patchBadge.classList.add("phase-collab");
        } else if (currentBanner.duration_type === "phase_2" || Number(currentBanner.phase) === 2) {
            patchBadge.classList.add("phase-2");
        }
    }

    // 1b. Countdown Ao Vivo de Virada do Banner Selecionado
    const cdBadge = document.getElementById("gacha-banner-countdown-badge");
    const cdPrefix = document.getElementById("gacha-banner-countdown-prefix");
    const cdVal = document.getElementById("gacha-banner-countdown-val");
    if (cdBadge && cdVal) {
        const isPhase1Turn = currentBanner.duration_type === "phase_1" || (Number(currentBanner.phase) === 1 && !currentBanner.is_full_patch);
        const endIso = currentBanner.end_at || "";
        const cd = formatBannerCountdown(endIso, isEnNow, false);
        cdBadge.style.display = "inline-flex";
        cdBadge.classList.remove("banner-cd-normal", "banner-cd-soon", "banner-cd-urgent", "banner-cd-expired", "banner-cd-collab");
        cdBadge.classList.add(`banner-cd-${cd.state}`);
        cdBadge.title = formatBannerEndTooltip(endIso, isPhase1Turn, isEnNow);
        if (cdPrefix) {
            if (!endIso) {
                cdPrefix.textContent = isEnNow ? "Collab:" : "Collab:";
            } else {
                cdPrefix.textContent = isPhase1Turn
                    ? (isEnNow ? "Phase ends in" : "Vira em")
                    : (isEnNow ? "Patch ends in" : "Att vira em");
            }
        }
        cdVal.setAttribute("data-banner-end-at", endIso);
        cdVal.textContent = cd.text;
        ensureActiveBannerCountdownTicker();
    }

    // 2. Seletor de Banners da Fase (Tabs/Pills com fase + mini-timer quando há durações diferentes)
    const switcherEl = document.getElementById("gacha-banner-switcher");
    if (switcherEl) {
        if (availableBanners.length > 1) {
            const distinctDurations = new Set(availableBanners.map(b => `${b.duration_type || ""}:${b.end_date || ""}`));
            const showDurationTag = distinctDurations.size > 1;
            switcherEl.style.display = "flex";
            switcherEl.innerHTML = "";
            availableBanners.forEach((b, idx) => {
                const btn = document.createElement("button");
                btn.type = "button";
                btn.className = `gacha-banner-tab-btn ${idx === selectedIndex ? "active" : ""}`;
                const iconClass = bannerType === "weapon" ? "fa-shield-halved" : "fa-star";
                const durLabel = getBannerDurationBadgeText(b, isEnNow);
                const durPill = showDurationTag
                    ? `<span class="gacha-banner-phase-pill type-${b.duration_type || "phase_1"}">${escapeHtml(durLabel)}</span>`
                    : "";
                let tabCdHtml = "";
                if (b.end_at) {
                    const tabCd = formatBannerCountdown(b.end_at, isEnNow, true);
                    tabCdHtml = `<span class="gacha-banner-tab-cd banner-cd-${tabCd.state}"><i class="fa-regular fa-clock"></i> <span class="gacha-banner-cd-value" data-compact="1" data-banner-end-at="${escapeHtml(b.end_at)}">${escapeHtml(tabCd.text)}</span></span>`;
                }
                btn.title = `${b.banner_title || b.character_name} — ${formatBannerScheduleBadge(b, defaultsData)}`;
                btn.innerHTML = `<i class="fa-solid ${iconClass}"></i> <span>${escapeHtml(b.character_name)}</span>${durPill}${tabCdHtml}`;
                btn.onclick = () => {
                    window.GachaPlan?.setTarget(b.character_name);
                };
                switcherEl.appendChild(btn);
            });
            ensureActiveBannerCountdownTicker();
        } else {
            switcherEl.style.display = "none";
        }
    }

    // 3. Imagem Oficial In-Game e Títulos
    const bannerArtImg = document.getElementById("gacha-banner-art-img");
    const bannerTitle = document.getElementById("gacha-banner-char-title");
    const bannerSubtitle = document.getElementById("gacha-banner-subtitle");
    const bannerTypeBadge = document.getElementById("gacha-banner-type-badge");

    if (bannerTitle) {
        bannerTitle.textContent = currentBanner.banner_title || currentBanner.character_name;
    }
    if (bannerSubtitle) {
        bannerSubtitle.textContent = bannerType === "weapon"
            ? (isEn ? `Increased 5★ Weapon / Cone Rate • ${currentBanner.character_name}` : `Taxa Aumentada de Arma / Cone 5★ • ${currentBanner.character_name}`)
            : `Taxa Aumentada de 5★ • ${currentBanner.character_name}`;
    }
    if (bannerTypeBadge) {
        if (bannerType === "weapon") {
            if (window.isEn) {
                bannerTypeBadge.textContent = defaultsData.game_id === "hsr" ? "Brilliant Fixation (Light Cones)" : (defaultsData.game_id === "zzz" ? "Dissonant Sonata (W-Engines)" : "Epitome Invocation (Weapons)");
            } else {
                bannerTypeBadge.textContent = defaultsData.game_id === "hsr" ? "Fixação Brilhante (Cones)" : (defaultsData.game_id === "zzz" ? "Sonata Dissonante (Motores-W)" : "Invocação do Epítome (Armas)");
            }
        } else {
            if (window.isEn) {
                bannerTypeBadge.textContent = defaultsData.game_id === "hsr" ? "Character Event Warp" : (defaultsData.game_id === "zzz" ? "Signal Search" : "Character Event Wish");
            } else {
                bannerTypeBadge.textContent = defaultsData.game_id === "hsr" ? "Salto de Evento" : (defaultsData.game_id === "zzz" ? "Busca de Sinal" : "Oração de Evento");
            }
        }
    }
    if (currentBanner.banner_image && bannerArtImg) {
        bannerArtImg.src = currentBanner.banner_image;
        bannerArtImg.style.display = "block";
        bannerArtImg.onerror = () => { bannerArtImg.style.display = "none"; };
    } else if (bannerArtImg) {
        bannerArtImg.style.display = "none";
    }

    // 4. Avatar e Detalhes do Item 5★ Promocional
    const avatar5Star = document.getElementById("gacha-banner-5star-avatar");
    const name5Star = document.getElementById("gacha-banner-5star-name");

    if (name5Star) {
        name5Star.textContent = currentBanner.character_name;
    }
    const charIcon = currentBanner.character_info?.icon || "";
    if (avatar5Star && charIcon) {
        avatar5Star.src = charIcon;
        avatar5Star.style.display = "block";
        avatar5Star.onerror = () => { avatar5Star.style.display = "none"; };
    } else if (avatar5Star) {
        avatar5Star.style.display = "none";
    }

    // 5. Grid de Itens 4★ Ativos
    const fourStarsGrid = document.getElementById("gacha-banner-4stars-grid");
    if (fourStarsGrid) {
        fourStarsGrid.innerHTML = "";
        const f4List = currentBanner.featured_4stars_info || [];
        if (f4List.length > 0) {
            f4List.forEach(f4 => {
                const pill = document.createElement("div");
                pill.className = "gacha-banner-4star-pill";
                pill.title = `${f4.name} (Taxa Aumentada de 4★)`;
                pill.innerHTML = `
                    <div class="gacha-banner-4star-img-box">
                        <img src="${escapeHtml(f4.icon)}" width="32" height="32" loading="lazy" decoding="async" alt="${escapeHtml(f4.name)}" onerror="this.src='/assets/unknown_avatar.png';">
                    </div>
                    <div class="gacha-banner-4star-info">
                        <span class="gacha-banner-4star-name">${escapeHtml(f4.name)}</span>
                        <span class="gacha-banner-4star-stars">★★★★</span>
                    </div>
                `;
                fourStarsGrid.appendChild(pill);
            });
        } else if (currentBanner.featured_4stars && currentBanner.featured_4stars.length > 0) {
            currentBanner.featured_4stars.forEach(name => {
                const pill = document.createElement("div");
                pill.className = "gacha-banner-4star-pill";
                pill.innerHTML = `
                    <div class="gacha-banner-4star-info" style="padding: 2px 6px;">
                        <span class="gacha-banner-4star-name">${escapeHtml(name)}</span>
                        <span class="gacha-banner-4star-stars">★★★★</span>
                    </div>
                `;
                fourStarsGrid.appendChild(pill);
            });
        } else {
            fourStarsGrid.innerHTML = `<span style="font-size: var(--fs-label); color: var(--text-muted); font-style: italic;">Pool oficial da fase</span>`;
        }
    }
};

// ==========================================================================
// GACHA FORECAST & PLANEJADOR DE BANNERS FUTUROS FRONTEND LOGIC
// ==========================================================================

window.getBannerScheduleTime = function(gameId, phase = 1) {
    const g = String(gameId || "genshin").toLowerCase().trim();
    const p = parseInt(phase) || 1;
    if (p === 2) {
        if (g === "genshin") {
            return { hour: 20, minute: 0, str: "20:00", label: "2ª Fase (20h)" };
        }
        return { hour: 14, minute: 0, str: "14:00", label: "2ª Fase (14h)" };
    }
    return { hour: 23, minute: 30, str: "23:30", label: "1ª Fase (23:30)" };
};

const GACHA_SUB_ORDER = { tracker: 0, plan: 1, collection: 2, analytics: 3, import: 4 };
// Nomes antigos continuam abrindo a tela certa
const GACHA_SUB_ALIAS = { sim: "plan", forecast: "plan", goals: "plan" };
window.activeGachaSub = "tracker";

window.switchGachaTab = function(rawTarget, { load = true } = {}) {
    const scrollToGoals = rawTarget === "goals";
    const target = GACHA_SUB_ALIAS[rawTarget] || rawTarget;
    const viewTarget = target in GACHA_SUB_ORDER ? target : "tracker";
    const lastSub = window.activeGachaSub;
    const dir = GACHA_SUB_ORDER[viewTarget] >= GACHA_SUB_ORDER[lastSub] ? 1 : -1;
    window.activeGachaSub = viewTarget;

    document.querySelectorAll(".gacha-subview").forEach(sv => {
        sv.style.display = "none";
        sv.classList.remove("active", "is-subview-enter-right", "is-subview-enter-left");
    });
    const activeView = document.getElementById(`gacha-view-${viewTarget}`);
    if (activeView) {
        activeView.style.display = "block";
        activeView.classList.add("active");
        if (lastSub !== viewTarget) window.UiMotion?.animateSubview(activeView, dir);
    }
    window.StageHeader?.sync();

    if (viewTarget !== "plan") window.stopGoalsLiveCountdown?.();
    const game = window.currentTrackerGame || window.activeGlobalGame || "hsr";
    if (viewTarget === "tracker") {
        window.loadGachaTracker?.(game);
    } else if (viewTarget === "analytics") {
        window.loadGachaAnalytics?.(game);
    } else if (viewTarget === "import") {
        window.initGachaImportHub?.();
    } else if (viewTarget === "collection") {
        window.loadGachaCollection?.(game);
    } else if (viewTarget === "plan") {
        if (load) window.GachaPlan?.load(window.activeGlobalGame || game);
        window.loadGachaGoals("all");
        window.recalcQuickResources?.();
        tickActiveBannerCountdowns();
        if (scrollToGoals) {
            setTimeout(() => {
                document.getElementById("gacha-view-goals")?.scrollIntoView({ behavior: "smooth", block: "start" });
            }, 120);
        }
    }
};

window.recalcQuickResources = function() {
    const curr = Math.max(0, parseInt(document.getElementById("qcalc-currency")?.value || "0", 10) || 0);
    const tickets = Math.max(0, parseInt(document.getElementById("qcalc-tickets")?.value || "0", 10) || 0);
    const cashback = Math.max(0, parseInt(document.getElementById("qcalc-cashback")?.value || "0", 10) || 0);
    const passDays = Math.max(0, parseInt(document.getElementById("qcalc-pass-days")?.value || "0", 10) || 0);
    const gameId = window.activeGlobalGame || "hsr";
    const cashbackDiv = gameId === "genshin" ? 5 : 20;
    const total = Math.floor(curr / 160) + tickets + Math.floor(cashback / cashbackDiv) + Math.floor((passDays * 90) / 160);
    const out = document.getElementById("qcalc-total-pulls");
    if (out) out.textContent = total.toLocaleString();
    const cbEst = document.getElementById("qcalc-cb-est");
    if (cbEst) {
        const extra = Math.round(total * 0.085);
        cbEst.textContent = total >= 10 ? (window.isEn ? `(+~${extra} cashback)` : `(+~${extra} retorno)`) : "";
    }
    return total;
};

// ==========================================================================
// SIMULADOR MULTI-ALVO / ROADMAP (FILA DE 2 A 4 BANNERS)
// ==========================================================================
window._roadmapTargets = [];

window.renderRoadmapTargets = function() {
    const host = document.getElementById("rm-targets-list");
    if (!host) return;
    const en = Boolean(window.isEn);
    host.innerHTML = window._roadmapTargets.map((t, i) => `
        <div class="ga-rm-row">
            <span class="rpg-stamp is-accent">#${i + 1}</span>
            <input class="search-input" value="${escapeHtml(t.name)}" oninput="window._roadmapTargets[${i}].name=this.value" placeholder="Nome"/>
            <select class="tracker-select" onchange="window._roadmapTargets[${i}].banner_type=this.value">
                <option value="character" ${t.banner_type === 'character' ? 'selected' : ''}>${en ? 'Character' : 'Personagem'}</option>
                <option value="weapon" ${t.banner_type === 'weapon' ? 'selected' : ''}>${en ? 'Weapon/Cone' : 'Arma/Cone'}</option>
            </select>
            <input class="search-input ga-rm-num" type="number" min="1" max="7" value="${escapeHtml(t.copies)}" oninput="window._roadmapTargets[${i}].copies=Math.max(1,parseInt(this.value)||1)" title="${en ? 'Copies' : 'Cópias'}"/>
            <input class="search-input ga-rm-num" type="number" min="0" max="365" value="${escapeHtml(t.days_until)}" oninput="window._roadmapTargets[${i}].days_until=Math.max(0,parseInt(this.value)||0)" title="${en ? 'Days' : 'Dias'}"/>
            ${window._roadmapTargets.length > 1 ? `<sakuga-button class="sk-xs sk-accent-danger" onclick="window.removeRoadmapTarget(${i})" variant="secondary"><i class="fa-solid fa-xmark"></i></sakuga-button>` : ''}
        </div>
    `).join("");
};

window.addRoadmapTarget = function() {
    if (window._roadmapTargets.length >= 4) return;
    const lastDays = window._roadmapTargets[window._roadmapTargets.length - 1]?.days_until || 0;
    window._roadmapTargets.push({ name: `Alvo ${window._roadmapTargets.length + 1}`, banner_type: "character", copies: 1, days_until: lastDays + 21 });
    window.renderRoadmapTargets();
};

window.removeRoadmapTarget = function(idx) {
    if (window._roadmapTargets.length <= 1) return;
    window._roadmapTargets.splice(idx, 1);
    window.renderRoadmapTargets();
};

window.runRoadmapSimulation = async function() {
    const out = document.getElementById("rm-results-box");
    if (!out) return;
    const gid = window.activeGlobalGame || "hsr";
    const payload = {
        game_id: gid,
        initial_pulls: Math.max(0, parseInt(document.getElementById("rm-initial-pulls")?.value || "0", 10) || 0),
        monthly_income_pulls: Math.max(0, parseFloat(document.getElementById("rm-monthly-income")?.value || "0") || 0),
        char_pity: Math.max(0, parseInt(document.getElementById("rm-char-pity")?.value || "0", 10) || 0),
        weapon_pity: Math.max(0, parseInt(document.getElementById("rm-weap-pity")?.value || "0", 10) || 0),
        char_guaranteed: Boolean(document.getElementById("rm-char-guar")?.checked),
        weapon_guaranteed: Boolean(document.getElementById("rm-weap-guar")?.checked),
        include_cashback: Boolean(document.getElementById("rm-include-cb")?.checked),
        targets: window._roadmapTargets,
    };
    out.innerHTML = `<div class="tracker-chart-empty"><i class="fa-solid fa-spinner fa-spin"></i></div>`;
    try {
        const res = await fetch("/api/gacha/simulate-roadmap", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
        });
        const d = await res.json();
        if (!res.ok) throw new Error(d.detail || "Falha na simulação");
        const en = Boolean(window.isEn);
        const pct = d.remaining_pulls_percentiles || {};
        out.innerHTML = `
            <div class="ga-rm-funnel">
                ${(d.stages || []).map(s => `
                    <div class="ga-rm-stage">
                        <span class="ga-muted">#${s.index} ${escapeHtml(s.name)} (×${s.copies})</span>
                        <strong style="color:${s.cumulative_success_rate >= 75 ? '#34D399' : s.cumulative_success_rate >= 45 ? '#FBBF24' : '#F87171'};">${s.cumulative_success_rate}%</strong>
                        <small>${en ? 'avg used' : 'média'}: ${s.avg_pulls_used}p</small>
                    </div>
                `).join("")}
                <div class="ga-rm-stage is-total">
                    <span class="ga-muted">${en ? 'ALL TARGETS' : 'TUDO'}</span>
                    <strong style="color:var(--game-accent,#F5B82E);">${d.combined_success_rate}%</strong>
                    <small>+${d.cashback_extra_pulls_avg}p cashback (+${d.cashback_rate_boost_pct}%)</small>
                </div>
            </div>
            <div class="ga-rm-pcts">
                <span>P50 ${en ? 'remaining' : 'sobra'}: <b>${pct.p50 ?? 0}</b></span>
                <span>P75: <b>${pct.p75 ?? 0}</b></span>
                <span>P90: <b>${pct.p90 ?? 0}</b></span>
            </div>
        `;
    } catch (err) {
        out.innerHTML = `<div class="tracker-error-box">${escapeHtml(err.message)}</div>`;
    }
};

window.updateGoalsCountBadge = async function() {
    try {
        const res = await fetch("/api/gacha/goals/all");
        if (res.ok) {
            const data = await res.json();
            const count = (data.goals || []).length;
            const badge = document.getElementById("gacha-goals-count-badge");
            if (badge) badge.innerText = String(count);
        }
    } catch (e) {}
};

window.goalsCountdownTimerId = null;

window.formatGoalDateTimeBR = function(isoStr, includeTime = true) {
    if (!isoStr) return "N/A";
    const dt = new Date(isoStr);
    if (isNaN(dt.getTime())) return String(isoStr);
    const dd = String(dt.getDate()).padStart(2, '0');
    const mm = String(dt.getMonth() + 1).padStart(2, '0');
    const yyyy = dt.getFullYear();
    if (!includeTime) return `${dd}/${mm}/${yyyy}`;
    const hh = String(dt.getHours()).padStart(2, '0');
    const min = String(dt.getMinutes()).padStart(2, '0');
    return `${dd}/${mm}/${yyyy} ${window.t("date_at")} ${hh}:${min}`;
};

window.formatGoalLiveCountdown = function(remainingSeconds) {
    const sec = Math.max(0, Math.floor(remainingSeconds));
    const days = Math.floor(sec / 86400);
    const hours = Math.floor((sec % 86400) / 3600);
    const mins = Math.floor((sec % 3600) / 60);
    const secs = sec % 60;
    const pad = n => String(n).padStart(2, '0');
    return `${days}d ${pad(hours)}h ${pad(mins)}m ${pad(secs)}s`;
};

window.tickGachaGoalsCountdown = function() {
    const cards = document.querySelectorAll(".gacha-goal-live-card");
    if (!cards.length) return;

    const nowMs = Date.now();
    cards.forEach(card => {
        const createdMs = parseFloat(card.dataset.createdMs || "0");
        const targetMs = parseFloat(card.dataset.targetMs || "0");
        const totalDays = Math.max(1, parseInt(card.dataset.targetDays || "21"));
        const curPulls = parseInt(card.dataset.curPulls || "0");
        const projPulls = parseInt(card.dataset.projPulls || "0");

        if (!createdMs || !targetMs) return;

        const totalSec = Math.max(1, (targetMs - createdMs) / 1000);
        const elapsedSec = Math.max(0, (nowMs - createdMs) / 1000);
        const remainingSec = Math.max(0, (targetMs - nowMs) / 1000);
        const ratio = Math.min(1, Math.max(0, elapsedSec / totalSec));
        const pct = (ratio * 100).toFixed(1);

        const daysElapsed = Math.min(totalDays, Math.floor(elapsedSec / 86400));
        const daysRemaining = remainingSec > 0 ? Math.max(0, Math.ceil(remainingSec / 86400)) : 0;
        const isArrived = remainingSec <= 0;
        const pullsNow = curPulls + Math.round(Math.max(0, projPulls - curPulls) * ratio);

        const timerEl = card.querySelector(".goal-live-countdown-val");
        const statusBadgeEl = card.querySelector(".goal-live-status-badge");
        const progressBarEl = card.querySelector(".goal-live-time-bar");
        const progressPctEl = card.querySelector(".goal-live-time-pct");
        const daysSummaryEl = card.querySelector(".goal-live-days-summary");
        const pullsNowEl = card.querySelector(".goal-live-pulls-now");

        if (isArrived) {
            if (timerEl) {
                timerEl.innerHTML = `<i class="fa-solid fa-champagne-glasses"></i> O DIA DA ATUALIZAÇÃO CHEGOU!`;
                timerEl.style.color = "#4ade80";
            }
            if (statusBadgeEl) {
                statusBadgeEl.innerHTML = `<i class="fa-solid fa-circle-check"></i> ${window.isEn ? "Banner Live!" : "Banner Disponível!"}`;
                statusBadgeEl.style.background = "rgba(16, 185, 129, 0.22)";
                statusBadgeEl.style.color = "#4ade80";
                statusBadgeEl.style.borderColor = "rgba(16, 185, 129, 0.5)";
            }
            if (daysSummaryEl) {
                daysSummaryEl.innerText = window.isEn
                    ? `${totalDays}/${totalDays} days completed • Update / Banner live!`
                    : `${totalDays}/${totalDays} dias concluídos • Atualização / Banner no ar!`;
            }
        } else {
            if (timerEl) {
                timerEl.innerText = window.formatGoalLiveCountdown(remainingSec);
            }
            if (daysSummaryEl) {
                daysSummaryEl.innerText = window.isEn
                    ? `${daysElapsed} of ${totalDays} days elapsed • ${daysRemaining} ${daysRemaining === 1 ? 'day' : 'days'} left`
                    : `${daysElapsed} de ${totalDays} dias decorridos • Faltam ${daysRemaining} ${daysRemaining === 1 ? 'dia' : 'dias'}`;
            }
        }

        if (progressBarEl) {
            progressBarEl.style.width = `${pct}%`;
        }
        if (progressPctEl) {
            progressPctEl.innerText = `${pct}%`;
        }
        if (pullsNowEl) {

    pullsNowEl.innerText = isEn ? `~${pullsNow} pulls today` : `~${pullsNow} tiros hoje`;
        }
    });
};

window.isGoalsViewVisible = function() {
    if (typeof document === "undefined" || document.hidden) return false;
    const tabGacha = document.getElementById("tab-gacha");
    const goalsView = document.getElementById("gacha-view-goals");
    return Boolean(tabGacha?.classList.contains("active") && goalsView?.closest(".gacha-subview.active"));
};

window.stopGoalsLiveCountdown = function() {
    if (window.goalsCountdownTimerId) {
        clearInterval(window.goalsCountdownTimerId);
        window.goalsCountdownTimerId = null;
    }
};

window.startGoalsLiveCountdown = function() {
    window.stopGoalsLiveCountdown();
    if (!window.isGoalsViewVisible()) return;
    window.tickGachaGoalsCountdown();
    window.goalsCountdownTimerId = setInterval(() => {
        if (!window.isGoalsViewVisible()) {
            window.stopGoalsLiveCountdown();
            return;
        }
        window.tickGachaGoalsCountdown();
    }, 1000);
};

window.loadGachaGoals = async function(gameFilter = "all") {
    const grid = document.getElementById("gacha-saved-goals-grid");
    if (!grid) return;

    grid.innerHTML = [1, 2].map(() => `
        <div class="skeleton-box" style="height: 270px; padding: 16px; box-sizing: border-box; display: flex; flex-direction: column; justify-content: space-between;">
            <div>
                <div style="display: flex; gap: 10px; align-items: center; margin-bottom: 14px;">
                    <div class="skeleton-box" style="width: 42px; height: 42px; "></div>
                    <div style="flex: 1;">
                        <div class="skeleton-line" style="width: 70px; height: 10px; margin-bottom: 6px;"></div>
                        <div class="skeleton-line" style="width: 130px; height: 16px;"></div>
                    </div>
                </div>
                <div class="skeleton-box" style="height: 50px; margin-bottom: 12px;"></div>
                <div class="skeleton-box" style="height: 60px; "></div>
            </div>
            <div class="skeleton-box" style="height: 30px; "></div>
        </div>
    `).join("");

    const goalFilterBtns = document.querySelectorAll(".goals-game-btn");
    goalFilterBtns.forEach(btn => {
        btn.onclick = () => {
            goalFilterBtns.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");
            window.loadGachaGoals(btn.dataset.game);
        };
    });

    try {
        const res = await fetch(`/api/gacha/goals/${encodeURIComponent(gameFilter || 'all')}`);
        const data = await res.json();
        const goals = data.goals || [];
        const gapMap = {};
        const uniqGames = Array.from(new Set(goals.map(x => x.game_id).filter(Boolean)));
        await Promise.all(uniqGames.map(async gid => {
            try {
                const cr = await fetch(`/api/gacha/tracker/${gid}/cross-analysis`);
                if (cr.ok) {
                    const cd = await cr.json();
                    (cd.goals_gap_alignment || []).forEach(al => { gapMap[al.goal_id] = al; });
                }
            } catch (_) {}
        }));

        window.updateGoalsCountBadge();

        if (goals.length === 0) {
            if (window.goalsCountdownTimerId) {
                clearInterval(window.goalsCountdownTimerId);
                window.goalsCountdownTimerId = null;
            }
            grid.innerHTML = `
                <div style="text-align: center; color: var(--text-muted); padding: 45px 20px; grid-column: 1 / -1; background: rgba(0,0,0,0.2); border-radius: 14px; border: 1px dashed rgba(255,255,255,0.1); max-width: 520px; margin: 0 auto;">
                    <i class="fa-solid fa-bullseye" style="font-size: var(--fs-hero); color: #9BA1AE; margin-bottom: 12px;"></i>
                    <h4 style="margin: 0 0 6px 0; color: #e2e8f0; font-size: var(--fs-title);">${isEn ? "No Saved Gacha Goals" : "Nenhuma Meta Salva no Momento"}</h4>
                    <p style="margin: 0 0 16px 0; font-size: var(--fs-body); color: #94a3b8; line-height: 1.5;">
                        ${isEn ? "The Gacha Goal Tracker calculates pulls needed, countdown, and success probability for future banners. Plan a banner to track it here." : "O Rastreador de Metas acompanha a economia de Gemas/Jades, contagem regressiva e chance de sucesso dos seus próximos banners planejados."}
                    </p>
                    <sakuga-button class="sk-sm" onclick="window.scrollTo({ top: 0 }); document.getElementById('plan-target')?.focus()">
                        <i class="fa-solid fa-calculator"></i> ${isEn ? "Plan a goal" : "Planejar uma meta"}
                    </sakuga-button>
                </div>
            `;
            return;
        }

        grid.innerHTML = goals.map(g => {
            const chance = g.success_rate;
            const col = chance >= 75 ? '#34d399' : (chance >= 50 ? '#fbbf24' : '#ef4444');
            const gameTitle = g.game_id === 'genshin' ? 'Genshin Impact' : (g.game_id === 'hsr' ? 'Honkai: Star Rail' : 'Zenless Zone Zero');

            const createdDt = g.created_at ? new Date(g.created_at) : new Date();
            const createdMs = isNaN(createdDt.getTime()) ? Date.now() : createdDt.getTime();
            const targetDays = Math.max(1, parseInt(g.target_days) || 21);
            const targetDt = g.target_date ? new Date(g.target_date) : new Date(createdMs + targetDays * 86400000);
            const targetMs = isNaN(targetDt.getTime()) ? (createdMs + targetDays * 86400000) : targetDt.getTime();

            const phaseNum = parseInt(g.banner_phase) || 1;
            const phaseSched = window.getBannerScheduleTime(g.game_id, phaseNum);
            const bannerTimeStr = g.banner_time || phaseSched.str;

            const createdFormatted = window.formatGoalDateTimeBR(createdDt.toISOString(), true);
            const targetFormatted = window.formatGoalDateTimeBR(targetDt.toISOString(), true);
            const isArrived = Boolean(g.is_arrived) || (targetMs <= Date.now());
            const timePct = g.time_progress_pct !== undefined ? g.time_progress_pct : 0;
            const pullsNow = g.accumulated_pulls_now !== undefined ? g.accumulated_pulls_now : g.current_pulls;
            const charIconHtml = g.character_icon
                ? `<img src="${escapeHtml(g.character_icon)}" width="42" height="42" loading="lazy" decoding="async" alt="${escapeHtml(g.character_name)}" style="width: 42px; height: 42px; border-radius: 0; object-fit: cover; border: 1px solid ${col}; background: #0D0E11;" onerror="this.style.display='none'">`
                : `<div style="width: 42px; height: 42px; border-radius: 0; background: #1B1E24; border: 1px solid ${col}; display: flex; align-items: center; justify-content: center; color: ${col};"><i class="fa-solid fa-star"></i></div>`;

            return `
                <div class="gacha-goal-live-card"
                     data-goal-id="${g.id}"
                     data-created-ms="${createdMs}"
                     data-target-ms="${targetMs}"
                     data-target-days="${targetDays}"
                     data-cur-pulls="${g.current_pulls || 0}"
                     data-proj-pulls="${g.projected_pulls || 0}"
                     style="border-left-color: ${col};">
                    <div class="goal-strip-main">
                        <!-- Cabeçalho com Ícone e Meta -->
                        <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; margin-bottom: 12px;">
                            <div style="display: flex; align-items: center; gap: 10px;">
                                ${charIconHtml}
                                <div>
                                    <span style="font-size: var(--fs-label); font-weight: 800; color: #9BA1AE; text-transform: uppercase; letter-spacing: 0.08em; display: block;">${escapeHtml(gameTitle)}</span>
                                    <h4 style="margin: 2px 0 0 0; color: #F2F4F8; font-size: var(--fs-title); font-weight: 800; line-height: 1.2;">${escapeHtml(g.character_name)}</h4>
                                </div>
                            </div>
                            <div class="goal-strip-badges">
                                <span class="rpg-stamp" style="border-color: ${col}; color: ${col}; background: ${col}1f;"><span>${isEn ? "Goal" : "Meta"} ${escapeHtml(g.target_rank_str)}</span></span>
                                <span class="rpg-stamp is-gold"><span><i class="fa-solid fa-clock"></i> ${phaseNum}${isEn ? "P" : "ªF"} ${bannerTimeStr}</span></span>
                                ${gapMap[g.id] ? `<span class="rpg-stamp ${gapMap[g.id].fills_gap ? 'is-green' : 'is-muted'}"><span>${escapeHtml(tText(gapMap[g.id].reason))}</span></span>` : ''}
                            </div>
                        </div>

                        <!-- Cronômetro em Tempo Real + Progresso (Mission Strip) -->
                        <div class="goal-strip-timer-box">
                            <div class="goal-strip-timer-head">
                                <span class="goal-strip-timer-kicker"><i class="fa-solid fa-stopwatch"></i> ${isEn ? "Time to Banner" : "Tempo até o Banner"}</span>
                                <span class="goal-live-status-badge rpg-stamp is-accent"><span>${isEn ? "LIVE" : "AO VIVO"}</span></span>
                            </div>
                            <div class="goal-live-countdown-val">
                                ${isArrived ? (isEn ? 'UPDATE ARRIVED!' : 'ATUALIZAÇÃO CHEGOU!') : '--d --h --m --s'}
                            </div>
                            <div class="goal-live-days-summary">${isEn ? "Calculating progress..." : "Calculando progresso..."}</div>
                            <div class="goal-strip-progress-row">
                                <div class="goal-strip-progress-lbl">
                                    <span>${isEn ? "Timeline" : "Progresso Temporal"}</span>
                                    <strong class="goal-live-time-pct">${timePct}%</strong>
                                </div>
                                <div class="gacha-dist-bar-track">
                                    <div class="gacha-dist-bar-fill goal-live-time-bar" style="width: ${timePct}%; background: var(--game-accent, #38D6FF);"></div>
                                </div>
                            </div>
                        </div>

                        <!-- Telemetria da Meta (Chance / Tiros / Pity / Datas) -->
                        <div class="goal-strip-metrics">
                            <div class="rpg-telemetry-cell" style="border-top-color: ${col};">
                                <span class="rpg-telemetry-lbl">${isEn ? "Chance" : "Chance"}</span>
                                <span class="rpg-telemetry-val" style="color: ${col};">${chance}%</span>
                                <div class="gacha-dist-bar-track" style="height: 5px; margin-top: 2px;">
                                    <div class="gacha-dist-bar-fill target-reached" style="width: ${chance}%; background: ${col};"></div>
                                </div>
                            </div>
                            <div class="rpg-telemetry-cell is-gold">
                                <span class="rpg-telemetry-lbl">${isEn ? "Pulls Plan" : "Tiros (Plano)"}</span>
                                <span class="rpg-telemetry-val">${g.current_pulls} ➔ ${g.projected_pulls}</span>
                                <span class="goal-live-pulls-now rpg-telemetry-sub">~${pullsNow} ${isEn ? "today" : "hoje"}</span>
                            </div>
                            <div class="rpg-telemetry-cell is-cyan">
                                <span class="rpg-telemetry-lbl">${isEn ? "Initial Pity" : "Pity Inicial"}</span>
                                <span class="rpg-telemetry-val">${g.current_pity}</span>
                                <span class="rpg-telemetry-sub">${g.is_guaranteed ? (isEn ? 'Guaranteed' : 'Garantido') : '50/50'}</span>
                            </div>
                            <div class="rpg-telemetry-cell is-muted">
                                <span class="rpg-telemetry-lbl">${isEn ? "Arrival" : "Chegada"}</span>
                                <span class="rpg-telemetry-val" style="font-size: var(--fs-body);">${escapeHtml(targetFormatted)}</span>
                                <span class="rpg-telemetry-sub">${targetDays}${isEn ? "d plan" : "d plano"} · ${escapeHtml(createdFormatted)}</span>
                            </div>
                        </div>
                    </div>

                    <!-- Ação de Excluir -->
                    <div class="goal-strip-actions">
                        <sakuga-button onclick="window.deleteGachaGoal(${g.id})" variant="secondary" class="sk-xs sk-accent-danger" title="${isEn ? "Delete Goal" : "Excluir Meta"}">
                            <i class="fa-solid fa-trash-can"></i> <span>${isEn ? "Delete" : "Excluir"}</span>
                        </sakuga-button>
                    </div>
                </div>
            `;
        }).join('');

        window.startGoalsLiveCountdown();

    } catch (e) {
        console.error("Erro ao carregar metas:", e);
        grid.innerHTML = `
            <div style="text-align: center; padding: 30px 20px; background: rgba(239, 68, 68, 0.08); border: 1px solid rgba(239, 68, 68, 0.3); border-radius: 12px; grid-column: 1 / -1; max-width: 480px; margin: 20px auto;">
                <i class="fa-solid fa-triangle-exclamation fa-2x" style="color: #ef4444; margin-bottom: 10px;"></i>
                <h4 style="color: #f87171; margin: 0 0 6px 0; font-size: var(--fs-title);">${isEn ? "Failed to Load Goals" : "Falha ao carregar metas de gacha"}</h4>
                <p style="color: var(--text-muted); font-size: var(--fs-body); margin: 0 0 14px 0;">${isEn ? "Could not retrieve saved goals. Please try again." : "Não foi possível consultar as metas de gacha salvas."}</p>
                <sakuga-button class="sk-sm" onclick="window.loadGachaGoals && window.loadGachaGoals('${gameFilter}')">
                    <i class="fa-solid fa-arrow-rotate-right"></i> ${isEn ? "Try Again" : "Tentar de novo"}
                </sakuga-button>
            </div>
        `;
    }
};

window.deleteGachaGoal = async function(goalId) {
    if (!(await window.showSakugaConfirm("Deseja realmente excluir esta meta de banner?", "Excluir Meta"))) return;
    try {
        const res = await fetch(`/api/gacha/goals/${goalId}`, { method: "DELETE" });
        if (res.ok) {

    if (typeof showToast === "function") showToast(isEn ? "Goal deleted successfully." : "Meta excluída com sucesso.");
            const activeBtn = document.querySelector(".goals-game-btn.active");
            window.loadGachaGoals(activeBtn ? activeBtn.dataset.game : "all");
        }
    } catch (e) {
        console.error("Erro ao excluir meta:", e);
    }
};


// ==========================================================================
// CONTROLADOR DO ÍNDICE DE SORTE & EFICIÊNCIA DE ROLAGENS (LUCK DASHBOARD)
// ==========================================================================
window.initLuckDashboard = function() {
    const luckTabs = document.getElementById("luck-game-tabs");
    if (luckTabs && !luckTabs.dataset.bound) {
        luckTabs.dataset.bound = "true";
        luckTabs.addEventListener("change", (e) => {
            const gameId = e.detail?.value || luckTabs.value || "genshin";
            window.loadLuckDashboard(gameId);
        });
    }

    const btns = document.querySelectorAll(".tab-luck-game-btn");
    btns.forEach(btn => {
        btn.onclick = () => {
            btns.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");
            const gameId = btn.getAttribute("data-game");
            window.loadLuckDashboard(gameId);
        };
    });

    const activeBtn = document.querySelector(".tab-luck-game-btn.active");
    const gameId = luckTabs?.value || (activeBtn ? activeBtn.getAttribute("data-game") : "genshin");
    window.loadLuckDashboard(gameId);
};

window.loadLuckDashboard = async function(gameId) {
    const bodyEl = document.getElementById("tab-luck-body");
    if (!bodyEl) return;

    bodyEl.innerHTML = `
        <div class="luck-hero-grid">
            <!-- SKELETON CARD 1: SORTE GERAL -->
            <div class="skeleton-luck-hero">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <div class="skeleton-line" style="width: 140px; height: 14px;"></div>
                    <div class="skeleton-box" style="width: 20px; height: 20px; "></div>
                </div>
                <div class="luck-gauge-box">
                    <div class="skeleton-line" style="width: 90px; height: 44px; margin-bottom: 8px;"></div>
                    <div class="skeleton-line" style="width: 110px; height: 16px; margin-bottom: 8px;"></div>
                    <div class="skeleton-box" style="width: 80px; height: 22px; "></div>
                </div>
                <div style="display: flex; justify-content: center;">
                    <div class="skeleton-line" style="width: 180px; height: 12px;"></div>
                </div>
            </div>

            <!-- SKELETON CARD 2: GOD ROLL -->
            <div class="skeleton-luck-hero">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <div class="skeleton-line" style="width: 160px; height: 14px;"></div>
                    <div class="skeleton-box" style="width: 50px; height: 18px; "></div>
                </div>
                <div style="display: flex; gap: 12px; align-items: center; padding: 12px 0;">
                    <div class="skeleton-box" style="width: 56px; height: 56px; "></div>
                    <div style="flex: 1;">
                        <div class="skeleton-line" style="width: 70%; height: 15px; margin-bottom: 6px;"></div>
                        <div class="skeleton-line" style="width: 45%; height: 12px;"></div>
                    </div>
                </div>
                <div style="display: flex; flex-wrap: wrap; gap: 6px;">
                    <div class="skeleton-box" style="width: 80px; height: 22px; "></div>
                    <div class="skeleton-box" style="width: 90px; height: 22px; "></div>
                    <div class="skeleton-box" style="width: 75px; height: 22px; "></div>
                </div>
            </div>

            <!-- SKELETON CARD 3: CURSED ROLL -->
            <div class="skeleton-luck-hero">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <div class="skeleton-line" style="width: 160px; height: 14px;"></div>
                    <div class="skeleton-box" style="width: 50px; height: 18px; "></div>
                </div>
                <div style="display: flex; gap: 12px; align-items: center; padding: 12px 0;">
                    <div class="skeleton-box" style="width: 56px; height: 56px; "></div>
                    <div style="flex: 1;">
                        <div class="skeleton-line" style="width: 70%; height: 15px; margin-bottom: 6px;"></div>
                        <div class="skeleton-line" style="width: 45%; height: 12px;"></div>
                    </div>
                </div>
                <div style="display: flex; flex-wrap: wrap; gap: 6px;">
                    <div class="skeleton-box" style="width: 80px; height: 22px; "></div>
                    <div class="skeleton-box" style="width: 90px; height: 22px; "></div>
                    <div class="skeleton-box" style="width: 75px; height: 22px; "></div>
                </div>
            </div>
        </div>
    `;

    try {
        const res = await fetch(`/api/luck-index/${gameId}`);
        const data = await res.json();
        window.renderLuckDashboard(data);
    } catch (e) {
        console.error("Erro ao carregar dashboard de sorte:", e);
        bodyEl.innerHTML = `
            <div style="text-align: center; padding: 40px 20px; background: rgba(239, 68, 68, 0.08); border: 1px solid rgba(239, 68, 68, 0.3); border-radius: 12px; max-width: 480px; margin: 20px auto;">
                <i class="fa-solid fa-triangle-exclamation fa-2x" style="color: #ef4444; margin-bottom: 12px;"></i>
                <h4 style="color: #f87171; margin: 0 0 6px 0; font-size: var(--fs-title);">${isEn ? "Failed to Load Luck Index" : "Falha ao carregar o Índice de Sorte"}</h4>
                <p style="color: var(--text-muted); font-size: var(--fs-body); margin: 0 0 16px 0;">${isEn ? "Could not calculate relic roll efficiency. Please try again." : "Não foi possível calcular a eficiência das rolagens das relíquias. Verifique a conexão com a API."}</p>
                <sakuga-button class="sk-sm sk-accent-emerald" onclick="window.loadLuckDashboard && window.loadLuckDashboard('${gameId}')">
                    <i class="fa-solid fa-arrow-rotate-right"></i> ${isEn ? "Try Again" : "Tentar de novo"}
                </sakuga-button>
            </div>
        `;
    }
};

function renderSubstatsPillList(substatsAnalyzed, rawFallbackStr) {
    if (substatsAnalyzed && substatsAnalyzed.length > 0) {
        return `
            <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px;">
                ${substatsAnalyzed.map(sub => `
                    <div style="background: #14161A; border: 1px solid #2B303B; border-left: 2px solid ${sub.status_color}; border-radius: 0; padding: 4px 8px; font-size: var(--fs-label); display: inline-flex; align-items: center; gap: 6px; font-variant-numeric: tabular-nums;">
                        <span style="color: #F2F4F8; font-weight: 700;">${escapeHtml(statLabel(sub.raw_text))}</span>
                        <span style="color: ${sub.status_color}; font-weight: 800; background: #0D0E11; padding: 2px 6px; border-radius: 0; font-size: var(--fs-label); border: 1px solid ${sub.status_color}; font-variant-numeric: tabular-nums;">
                            ${escapeHtml(window.translateLuckBadgeText(sub.status_badge))}
                        </span>
                    </div>
                `).join('')}
            </div>
        `;
    }
    return `<div style="font-size: var(--fs-label); color: #cbd5e1; margin-top: 4px;">${escapeHtml(String(rawFallbackStr || "").split(/\s*[|•]\s*/).map(statLabel).join(" | "))}</div>`;
}


window.translateLuckBadgeText = function(badge) {
    if (!badge || !window.isEn) return badge;
    return badge
        .replace("Deus do RNG", "RNG God")
        .replace("Abençoado pelo RNG", "Blessed by RNG")
        .replace("Abençoado", "Blessed")
        .replace("Sortudo", "Lucky")
        .replace("Boa Peça", "Good Piece")
        .replace("Mediana", "Average")
        .replace("Azarado", "Unlucky")
        .replace("Amaldiçoada pela HoYoverse", "Cursed by HoYoverse")
        .replace("Amaldiçoado", "Cursed")
        .replace("Ótimo", "Great")
        .replace("Perfeito", "Perfect")
        .replace("Útil", "Useful")
        .replace("Desperdício", "Wasted")
        .replace("Lixo", "Trash");
};

const LUCK_TOP = 10;
const LUCK_BOTTOM = 5;

// Ranking em linhas de 36px: 10 primeiros e 5 últimos; o meio fica atrás do botão. O traço na barra é a média da conta
function _renderLuckRanking(data) {
    const chars = [...(data.character_breakdown || [])].sort((a, b) => b.avg_luck - a.avg_luck);
    if (!chars.length) return "";
    const fold = chars.length > LUCK_TOP + LUCK_BOTTOM;
    const avg = Number(data.overall_account_luck) || 0;
    const row = (c, i) => {
        const middle = fold && i >= LUCK_TOP && i < chars.length - LUCK_BOTTOM;
        const tier = c.avg_luck >= 75 ? "high" : (c.avg_luck >= 50 ? "mid" : "low");
        return `
            <li class="luck-row ${middle ? "is-middle" : ""}">
                <span class="luck-row-pos">${i + 1}</span>
                <img src="${escapeHtml(c.character_icon || "/assets/logo.png")}" width="28" height="28" loading="lazy" decoding="async" alt="" onerror="this.src='/assets/logo.png'">
                <strong>${escapeHtml(formatCharacterName(c.character_name))}</strong>
                <span class="luck-row-bar ${tier}" style="--fill:${(c.avg_luck / 100).toFixed(3)};--avg:${avg}%" aria-hidden="true"></span>
                <b>${Number(c.avg_luck).toLocaleString(window.isEn ? "en-US" : "pt-BR", { minimumFractionDigits: 1 })}</b>
            </li>`;
    };
    const hidden = chars.length - LUCK_TOP - LUCK_BOTTOM;
    return `
        <section class="overview-card luck-list">
            <header class="gear-queue-head">
                <h3>${window.isEn ? "Luck by character" : "Sorte por personagem"}</h3>
                <span>${window.isEn ? `mark on the bar = account average, ${avg}` : `traço na barra = média da conta, ${avg.toLocaleString("pt-BR")}`}</span>
            </header>
            <ol class="luck-rows">${chars.map(row).join("")}</ol>
            ${fold ? `<sakuga-button class="sk-sm farm-list-more" variant="secondary" data-luck-expand>${window.isEn ? `Show the ${hidden} in between` : `Mostrar os ${hidden} do meio`}</sakuga-button>` : ""}
        </section>`;
}

function _renderLuckRelics(data) {
    const relics = data.all_relics || [];
    if (!relics.length) return "";
    const pieces = relics.map((r, i) => `
        <li class="gear-row is-luck ${i >= LUCK_TOP ? "is-middle" : ""}">
            <img src="${escapeHtml(r.relic_icon || r.character_icon || "/assets/logo.png")}" width="32" height="32" loading="lazy" decoding="async" alt="" onerror="this.src='/assets/logo.png'">
            <div class="gear-row-id">
                <strong>${escapeHtml(window.translateSlotText(String(r.slot_display || r.slot || "").replace(/^[^\p{L}\d]+/u, "")))} · ${escapeHtml(statLabel(r.main_stat))}</strong>
                <span>${escapeHtml(gameName(r.relic_name))}</span>
            </div>
            <span class="gear-row-stats">${(r.substats_analyzed || []).map((s) => escapeHtml(statLabel(s.raw_text))).join(" · ") || escapeHtml(r.substats_str || "")}</span>
            <span class="gear-row-why"><b>${Number(r.luck_score).toLocaleString(window.isEn ? "en-US" : "pt-BR")}</b> · ${escapeHtml(window.translateLuckBadgeText(r.luck_badge))}</span>
            <span class="gear-row-who">${escapeHtml(formatCharacterName(r.character_name))}</span>
        </li>`).join("");
    return `
        <section class="overview-card luck-list">
            <header class="gear-queue-head"><h3>${window.isEn ? "Luckiest pieces" : "Peças mais sortudas"}</h3></header>
            <ol class="gear-queue">${pieces}</ol>
            ${relics.length > LUCK_TOP ? `<sakuga-button class="sk-sm farm-list-more" variant="secondary" data-luck-expand>${window.isEn ? "Show" : "Mostrar"} +${relics.length - LUCK_TOP}</sakuga-button>` : ""}
        </section>`;
}

function _luckWhy(piece) {
    const num = (v) => Number(v).toLocaleString(window.isEn ? "en-US" : "pt-BR");
    return window.isEn
        ? `Beats ${num(piece.luck_score)}% of the pieces the game could have dropped: ${num(piece.useful_rolls)} useful rolls, ${num(piece.expected_rolls)} expected.`
        : `Supera ${num(piece.luck_score)}% das peças que o jogo poderia ter dado: ${num(piece.useful_rolls)} rolls úteis, ${num(piece.expected_rolls)} esperados.`;
}

window.renderLuckDashboard = function(data) {
    const bodyEl = document.getElementById("tab-luck-body");
    if (!bodyEl) return;

    if (data?.pieces_left_out > 0 && data.total_relics_analyzed === 0) {
        bodyEl.innerHTML = `
            <div class="overview-card luck-empty">
                <h3>${isEn ? "No fully upgraded 5★ pieces yet" : "Nenhuma peça 5★ totalmente aprimorada"}</h3>
                <p>${isEn ? "Luck is only measured on 5★ pieces with every upgrade applied. Finish upgrading one and sync again." : "A sorte só é medida em peças 5★ com todos os aprimoramentos. Termine de aprimorar uma e sincronize de novo."}</p>
            </div>`;
        return;
    }

    if (!data || data.total_relics_analyzed === 0) {
        bodyEl.innerHTML = `
            <div style="text-align: center; padding: 60px 20px;" class="overview-card">
                <i class="fa-solid fa-shield-halved" style="font-size: var(--fs-hero); color: #10b981; margin-bottom: 16px;"></i>
                <h3 style="color: #f8fafc; margin-bottom: 8px;">${isEn ? "No Relics Found" : "Nenhuma Relíquia Encontrada"}</h3>
                <p style="color: #94a3b8; max-width: 520px; margin: 0 auto 20px auto; line-height: 1.5;">
                    ${isEn ? "The Luck Index analyzes the statistical efficiency of every relic roll on your characters. Sync your Roster with HoYoLAB to calculate your account luck ranking." : "O Índice de Sorte analisa a eficiência matemática das rolagens de cada relíquia equipada nos seus personagens. Sincronize seu Roster com o HoYoLAB para calcular o ranking de sorte da sua conta."}
                </p>
                <sakuga-button class="sk-sm sk-accent-emerald" onclick="const b=document.querySelector('.sync-game-btn[data-game=\\'${data?.game_id || 'genshin'}\\']'); if(b) b.click(); else window.triggerSync?.('${data?.game_id || 'genshin'}', true, true, true);">
                    <i class="fa-solid fa-arrows-rotate"></i> ${isEn ? "Sync Relics Now" : "Sincronizar Relíquias da Conta"}
                </sakuga-button>
            </div>
        `;
        return;
    }

    const god = data.god_roll;
    const cursed = data.cursed_roll;
    const luckGameId = String(data.game_id || "genshin").toLowerCase();
    const luckResourceIcons = typeof window.renderResourceIcon === "function"
        ? `<span class="luck-resource-strip">${window.renderResourceIcon(luckGameId, "energy", { size: 18, title: isEn ? "Energy" : "Energia" })}${window.renderResourceIcon(luckGameId, "currency", { size: 18, title: isEn ? "Gacha Currency" : "Moeda" })}${window.renderResourceIcon(luckGameId, "ticket", { size: 18, title: isEn ? "Summon Pass" : "Passe" })}</span>`
        : `<i class="fa-solid fa-clover" style="color: #10b981;"></i>`;

    let html = `
        <!-- PÔSTER SPLIT-SCREEN 50/50: GOD ROLL // CURSED ROLL -->
        <section class="rpg-split-poster luck-split-poster">
            <!-- METADE ESQUERDA: GOD ROLL #1 -->
            <div class="rpg-split-half is-left luck-overview-card god-roll-card">
                <span class="rpg-split-wm" aria-hidden="true">${god ? `${god.luck_score}%` : '--'}</span>
                <div class="luck-poster-head">
                    <span class="rpg-stamp is-gold-solid"><span><i class="fa-solid fa-crown"></i> ${isEn ? "GOD ROLL #1" : "GOD ROLL #1"}</span></span>
                    ${god ? `<span class="rpg-stamp is-green"><span>RV ${god.total_rv}</span></span>` : ''}
                </div>
                ${god ? `
                <div class="luck-poster-piece">
                    <img src="${escapeHtml(god.character_icon || '/assets/logo.png')}" class="luck-poster-char-img is-gold" width="56" height="56" loading="lazy" decoding="async" alt="${escapeHtml(formatCharacterName(god.character_name))}">
                    <div class="luck-poster-piece-info">
                        <strong>${escapeHtml(formatCharacterName(god.character_name))}</strong>
                        <div class="luck-poster-relic-line">
                            ${god.relic_icon ? `<img src="${escapeHtml(god.relic_icon)}" class="luck-poster-relic-img is-gold" width="28" height="28" loading="lazy" decoding="async" alt="">` : ''}
                            <span class="rpg-stamp is-gold"><span>${escapeHtml(window.translateSlotText(god.slot_display || god.slot))}</span></span>
                            <span>${escapeHtml(gameName(god.relic_name))}</span>
                        </div>
                        <div class="luck-poster-mainstat">${isEn ? "Main:" : "Principal:"} <strong style="color: var(--game-accent, #38D6FF);">${escapeHtml(statLabel(god.main_stat))}</strong></div>
                    </div>
                </div>
                <div class="luck-poster-subs">
                    ${renderSubstatsPillList(god.substats_analyzed, god.substats_str)}
                </div>
                <div class="luck-poster-foot">
                    <span class="luck-poster-score is-gold">${god.luck_score}%</span>
                    <span class="rpg-stamp is-green"><span>${escapeHtml(window.translateLuckBadgeText(god.luck_badge))}</span></span>
                </div>
                <p class="luck-poster-why">${_luckWhy(god)}</p>
                ` : `<div style="color:#9BA1AE;">${isEn ? "No piece found" : "Nenhuma peça encontrada"}</div>`}
            </div>

            <div class="rpg-split-slash" aria-hidden="true"></div>

            <!-- METADE DIREITA: CURSED ROLL -->
            <div class="rpg-split-half is-right luck-overview-card cursed-roll-card">
                <span class="rpg-split-wm" aria-hidden="true">${cursed ? `${cursed.luck_score}%` : '--'}</span>
                <div class="luck-poster-head">
                    <span class="rpg-stamp is-red-solid"><span><i class="fa-solid fa-skull"></i> ${isEn ? "CURSED ROLL" : "CURSED ROLL"}</span></span>
                    ${cursed ? `<span class="rpg-stamp is-red"><span>RV ${cursed.total_rv}</span></span>` : ''}
                </div>
                ${cursed ? `
                <div class="luck-poster-piece">
                    <img src="${escapeHtml(cursed.character_icon || '/assets/logo.png')}" class="luck-poster-char-img is-red" width="56" height="56" loading="lazy" decoding="async" alt="${escapeHtml(formatCharacterName(cursed.character_name))}">
                    <div class="luck-poster-piece-info">
                        <strong>${escapeHtml(formatCharacterName(cursed.character_name))}</strong>
                        <div class="luck-poster-relic-line">
                            ${cursed.relic_icon ? `<img src="${escapeHtml(cursed.relic_icon)}" class="luck-poster-relic-img is-red" width="28" height="28" loading="lazy" decoding="async" alt="">` : ''}
                            <span class="rpg-stamp is-red"><span>${escapeHtml(window.translateSlotText(cursed.slot_display || cursed.slot))}</span></span>
                            <span>${escapeHtml(gameName(cursed.relic_name))}</span>
                        </div>
                        <div class="luck-poster-mainstat">${isEn ? "Main:" : "Principal:"} <strong style="color: #F87171;">${escapeHtml(statLabel(cursed.main_stat))}</strong></div>
                    </div>
                </div>
                <div class="luck-poster-subs">
                    ${renderSubstatsPillList(cursed.substats_analyzed, cursed.substats_str)}
                </div>
                <div class="luck-poster-foot">
                    <span class="luck-poster-score is-red">${cursed.luck_score}%</span>
                    <span class="rpg-stamp is-red"><span>${escapeHtml(window.translateLuckBadgeText(cursed.luck_badge))}</span></span>
                </div>
                <p class="luck-poster-why">${_luckWhy(cursed)}</p>
                ` : `<div style="color:#9BA1AE;">${isEn ? "No piece found" : "Nenhuma peça encontrada"}</div>`}
            </div>
        </section>

        <!-- STRIP DE TELEMETRIA GLOBAL DA CONTA -->
        <div class="luck-telemetry-strip">
            <div class="rpg-telemetry-cell is-green">
                <span class="rpg-telemetry-lbl">${isEn ? "Account Luck Score" : "Sorte Geral da Conta"}</span>
                <div class="luck-telemetry-val-row">
                    <span class="luck-gauge-value" id="luck-gauge-overall-val">${data.overall_account_luck}%</span>
                    ${luckResourceIcons}
                </div>
                <span class="rpg-telemetry-sub">${escapeHtml(tMsg(data.luck_title_msg, data.luck_title))} · ${escapeHtml(tMsg(data.luck_badge_msg, data.luck_badge))}</span>
            </div>
            <div class="rpg-telemetry-cell is-accent">
                <span class="rpg-telemetry-lbl">${isEn ? "Relics Analyzed" : "Peças Analisadas"}</span>
                <span class="rpg-telemetry-val" style="font-size: var(--fs-stage);">${data.total_relics_analyzed}</span>
                <span class="rpg-telemetry-sub">${isEn ? `5★ fully upgraded · ${data.pieces_left_out || 0} left out` : `5★ no máximo · ${data.pieces_left_out || 0} de fora`}</span>
            </div>
            ${data.luckiest_character ? `
            <div class="rpg-telemetry-cell is-gold luck-char-mini-cell">
                <img src="${escapeHtml(data.luckiest_character.character_icon || '/assets/logo.png')}" width="42" height="42" loading="lazy" decoding="async" style="width:42px;height:42px;border-radius:0;border:2px solid #22C55E;object-fit:cover;background:#0D0E11;" alt="${escapeHtml(formatCharacterName(data.luckiest_character.character_name))}">
                <div>
                    <span class="rpg-telemetry-lbl">${isEn ? "Luckiest Character" : "Mais Sortudo"}</span>
                    <strong class="rpg-telemetry-val" style="font-size:var(--fs-body);">${escapeHtml(formatCharacterName(data.luckiest_character.character_name))}</strong>
                    <span class="rpg-telemetry-sub" style="color:#4ADE80;">${data.luckiest_character.avg_luck}% (${data.luckiest_character.relic_count})</span>
                </div>
            </div>
            ` : ''}
            ${data.cursed_character ? `
            <div class="rpg-telemetry-cell is-red luck-char-mini-cell">
                <img src="${escapeHtml(data.cursed_character.character_icon || '/assets/logo.png')}" width="42" height="42" loading="lazy" decoding="async" style="width:42px;height:42px;border-radius:0;border:2px solid #EF4444;object-fit:cover;background:#0D0E11;" alt="${escapeHtml(formatCharacterName(data.cursed_character.character_name))}">
                <div>
                    <span class="rpg-telemetry-lbl">${isEn ? "Most Cursed" : "Mais Azarado"}</span>
                    <strong class="rpg-telemetry-val" style="font-size:var(--fs-body);">${escapeHtml(formatCharacterName(data.cursed_character.character_name))}</strong>
                    <span class="rpg-telemetry-sub" style="color:#F87171;">${data.cursed_character.avg_luck}% (${data.cursed_character.relic_count})</span>
                </div>
            </div>
            ` : ''}
        </div>

        ${_renderLuckRanking(data)}
        ${_renderLuckRelics(data)}
    `;

    bodyEl.innerHTML = html;
    bodyEl.querySelectorAll("[data-luck-expand]").forEach((btn) => btn.addEventListener("click", () => {
        btn.closest(".luck-list").classList.add("is-open");
        btn.remove();
    }));
    const luckValEl = document.getElementById("luck-gauge-overall-val");
    const luckNum = Number(data.overall_account_luck);
    if (luckValEl && window.UiMotion?.animateCountUp && Number.isFinite(luckNum)) {
        const dec = Number.isInteger(luckNum) ? 0 : 1;
        window.UiMotion.animateCountUp(luckValEl, luckNum, { duration: 240, decimals: dec, suffix: "%" });
    }
};

// ==========================================================================
// MOTOR DE ANIMAÇÃO INTERATIVA E SINTETIZADOR DE WISH / GACHA
// ==========================================================================

let wishAudioCtx = null;
let wishAnimId = null;
let wishAnimRunning = false;
let wishAnimTimeout = null;

// 1. Sintetizador de Áudio da Web Audio API
function playWishSound(type, rarity) {
    try {
        if (!wishAudioCtx) {
            wishAudioCtx = new (window.AudioContext || window.webkitAudioContext)();
        }
        if (wishAudioCtx.state === 'suspended') {
            wishAudioCtx.resume();
        }

        const now = wishAudioCtx.currentTime;
        if (type === 'launch') {
            const osc = wishAudioCtx.createOscillator();
            const gain = wishAudioCtx.createGain();
            osc.connect(gain);
            gain.connect(wishAudioCtx.destination);
            osc.type = 'sine';
            osc.frequency.setValueAtTime(150, now);
            osc.frequency.exponentialRampToValueAtTime(800, now + 1.2);
            gain.gain.setValueAtTime(0.05, now);
            gain.gain.linearRampToValueAtTime(0.2, now + 0.8);
            gain.gain.exponentialRampToValueAtTime(0.001, now + 1.5);
            osc.start(now);
            osc.stop(now + 1.5);
        } else if (type === 'reveal') {
            const freqMap = {
                5: [523.25, 659.25, 783.99, 1046.50],
                4: [440.00, 554.37, 659.25],
                3: [329.63, 392.00]
            };
            const freqs = freqMap[rarity] || freqMap[3];
            
            freqs.forEach((f, idx) => {
                const subOsc = wishAudioCtx.createOscillator();
                const subGain = wishAudioCtx.createGain();
                subOsc.type = rarity === 5 ? 'triangle' : 'sine';
                subOsc.frequency.setValueAtTime(f, now + idx * 0.08);
                subGain.connect(wishAudioCtx.destination);
                subOsc.connect(subGain);

                subGain.gain.setValueAtTime(0.01, now + idx * 0.08);
                subGain.gain.linearRampToValueAtTime(rarity === 5 ? 0.25 : 0.15, now + idx * 0.08 + 0.1);
                subGain.gain.exponentialRampToValueAtTime(0.001, now + idx * 0.08 + 1.8);

                subOsc.start(now + idx * 0.08);
                subOsc.stop(now + idx * 0.08 + 1.8);
            });
        }
    } catch (e) {
        console.warn("[Wish Sound] AudioContext não disponível:", e);
    }
}

// Helper para gerar URL de Splash Art / Card do Personagem via Proxy
function getWishCharacterSplash(gameId, charName) {
    if (!charName) return "/assets/logo.png";
    let clean = charName.replace(/\s*\(.*?\)/g, '').trim();
    
    let slug = clean.toLowerCase()
        .normalize("NFD").replace(/[\u0300-\u036f]/g, "")
        .replace(/[^a-z0-9]+/g, "-")
        .replace(/^-+|-+$/g, "");
        
    const slugFixes = {
        "yumemizuki-mizuki": "mizuki",
        "yumemizukimizuki": "mizuki",
        "mizuki": "mizuki",
        "dan-heng-imbibitor-lunae": "imbibitor-lunae",
        "march-7th": "march-7th",
        "trailblazer": "trailblazer-physical",
        "nekoma": "nekomata",
        "nekomata": "nekomata",
        "soldier-11": "soldier-11",
        "soldier11": "soldier-11",
        "lycaon": "von-lycaon",
        "von-lycaon": "von-lycaon"
    };
    if (slugFixes[slug]) slug = slugFixes[slug];
    if (slug.startsWith("aeon-")) slug = slug.replace(/^aeon-/, "");

    if (gameId === "genshin") {
        return `/api/proxy_image?url=${encodeURIComponent('https://cdn.prydwen.gg/images/genshin-impact/characters/' + slug + '_card.webp')}`;
    } else if (gameId === "hsr") {
        return `/api/proxy_image?url=${encodeURIComponent('https://cdn.prydwen.gg/images/star-rail/characters/' + slug + '_card.webp')}`;
    } else if (gameId === "zzz") {
        return `/api/proxy_image?url=${encodeURIComponent('https://cdn.prydwen.gg/images/zenless-zone-zero/characters/' + slug + '_full.webp')}`;
    }
    return "/assets/logo.png";
}

// 2. Lógica do Sorteio Individual com Soft Pity e 50/50 Real
function rollSingleWishItem(gameId, pity, isGuaranteed, targetCharName) {
    pity = parseInt(pity) || 0;
    pity += 1;

    let base5StarChance = 0.006;
    if (pity >= 74) {
        base5StarChance += (pity - 73) * 0.06;
    }
    base5StarChance = Math.min(1.0, base5StarChance);

    const rand5Star = Math.random();
    if (rand5Star <= base5StarChance) {
        let won5050 = true;

    let cleanTarget = (targetCharName || (isEn ? "Limited 5★ Character" : "Personagem 5★ Limitado")).replace(/\s*\(.*?\)/g, '').trim();
        let charName = cleanTarget;

        if (!isGuaranteed && Math.random() > 0.5) {
            won5050 = false;
            const standards = {
                genshin: ["Jean", "Keqing", "Qiqi", "Dehya", "Diluc", "Mona", "Tighnari", "Yumemizuki Mizuki"],
                hsr: ["Himeko", "Welt", "Bronya", "Gepard", "Clara", "Yanqing", "Bailu"],
                zzz: ["Nekomata", "Lycaon", "Soldier 11", "Koleda", "Grace", "Rina"]
            };
            const stdList = standards[gameId] || standards.genshin;
            charName = stdList[Math.floor(Math.random() * stdList.length)];
        } else {
            charName = cleanTarget;
        }

        return {
            rarity: 5,
            name: charName,
            pitySpent: pity,
            won5050: won5050,
            isGuaranteedNext: !won5050,
            newPity: 0,
            splashArt: getWishCharacterSplash(gameId, charName)
        };
    }

    const rand4Star = Math.random();
    if (rand4Star <= 0.051 || pity % 10 === 0) {
        const pool4Star = {
            genshin: [
                "Bennett", "Xingqiu", "Xiangling", "Fischl", "Sucrose", "Noelle", "Barbara", "Razor", 
                "Beidou", "Ningguang", "Chongyun", "Diona", "Xinyan", "Rosaria", "Yanfei", "Sayu", 
                "Kujou Sara", "Thoma", "Gorou", "Yunjin", "Kuki Shinobu", "Heizou", "Collei", "Dori", 
                "Candace", "Layla", "Faruzan", "Yaoyao", "Mika", "Kaveh", "Kirara", "Freminet", 
                "Charlotte", "Chevreuse", "Gaming", "Sethos", "Kachina", "Ororun", "Lanyan"
            ],
            hsr: [
                "March 7th", "Dan Heng", "Arlan", "Asta", "Herta", "Serval", "Natasha", "Pela", 
                "Sampo", "Hook", "Qingque", "Tingyun", "Sushang", "Yukong", "Luka", "Lynx", 
                "Guinaifen", "Hanya", "Xueyi", "Misha", "Gallagher", "Moze"
            ],
            zzz: [
                "Anby", "Billy", "Nicole", "Corin", "Anton", "Ben", "Soukaku", "Seth", "Lucy", "Piper", "Pulchra"
            ]
        };
        const list4 = pool4Star[gameId] || pool4Star.genshin;
        const char4Name = list4[Math.floor(Math.random() * list4.length)];

        return {
            rarity: 4,
            name: char4Name,
            pitySpent: pity,
            won5050: true,
            isGuaranteedNext: isGuaranteed,
            newPity: pity,
            splashArt: getWishCharacterSplash(gameId, char4Name)
        };
    }

    return {
        rarity: 3,
        name: isEn ? "3★ Weapon (Wanderlust)" : "Arma 3★ (Mochileiro)",
        pitySpent: pity,
        won5050: true,
        isGuaranteedNext: isGuaranteed,
        newPity: pity,
        splashArt: "/assets/logo.png"
    };
}

// 3. Controlador da Animação Pure CSS FX por Jogo (Genshin Meteoro, HSR Warp, ZZZ Signal Glitch)
function animateWishCSS(gameId, maxRarity, onComplete) {
    if (window.wishAnimTimeout) {
        clearTimeout(window.wishAnimTimeout);
        window.wishAnimTimeout = null;
    }

    const modal = document.getElementById("wish-animation-modal");
    const revealContainer = document.getElementById("wish-reveal-container");

    const fxGenshin = document.getElementById("wish-fx-genshin");
    const fxHsr = document.getElementById("wish-fx-hsr");
    const fxZzz = document.getElementById("wish-fx-zzz");

    if (modal) {
        modal.style.display = "flex";
        modal.style.opacity = "1";
        modal.style.visibility = "visible";
        modal.style.zIndex = "var(--z-wish)";
    }

    if (revealContainer) revealContainer.style.display = "none";

    if (fxGenshin) fxGenshin.style.display = "none";
    if (fxHsr) fxHsr.style.display = "none";
    if (fxZzz) fxZzz.style.display = "none";

    const rarityClass = maxRarity === 5 ? "gold" : (maxRarity === 4 ? "purple" : "blue");

    if (gameId === "genshin") {
        if (fxGenshin) fxGenshin.style.display = "block";
        const meteor = document.getElementById("wish-fx-meteor");
        const shockwave = document.getElementById("wish-fx-shockwave");
        if (meteor && shockwave) {
            meteor.className = "wish-fx-meteor";
            shockwave.className = "wish-fx-shockwave";
            void meteor.offsetWidth;
            meteor.className = `wish-fx-meteor animating ${rarityClass}`;
            shockwave.className = `wish-fx-shockwave animating ${rarityClass}`;
        }
    } else if (gameId === "hsr") {
        if (fxHsr) fxHsr.style.display = "block";
        const warpStar = document.getElementById("hsr-warp-star");
        if (warpStar) {
            warpStar.className = "hsr-warp-star-trail";
            void warpStar.offsetWidth;
            warpStar.className = `hsr-warp-star-trail animating ${rarityClass}`;
        }
    } else {
        if (fxZzz) fxZzz.style.display = "block";
        const signalBox = document.getElementById("zzz-signal-box");
        if (signalBox) {
            signalBox.className = "zzz-signal-box";
            void signalBox.offsetWidth;
            signalBox.className = `zzz-signal-box animating ${rarityClass}`;
        }
    }

    try { playWishSound('launch', maxRarity); } catch (e) {}

    window.wishAnimTimeout = setTimeout(() => {
        if (fxGenshin) fxGenshin.style.display = "none";
        if (fxHsr) fxHsr.style.display = "none";
        if (fxZzz) fxZzz.style.display = "none";

        if (onComplete) onComplete();
    }, 1200);
}

let wishCurrentResults = [];
window.wishCurrentIndex = 0;
let wishIsMultiPull = false;
let wishGameId = "genshin";

// 4. Controlador Principal da Animação do Wish
let _wishSession = { key: "", pity: 0, guaranteed: false };

window.startWishAnimation = function(pullsCount = 1) {
    try {
        const plan = window.GachaPlan.current();
        if (_wishSession.key !== `${plan.gameId}:${plan.type}:${plan.pity}`) {
            _wishSession = { key: `${plan.gameId}:${plan.type}:${plan.pity}`, pity: plan.pity, guaranteed: plan.guaranteed };
        }
        wishGameId = plan.gameId;
        const selectedCharName = plan.target;

        wishCurrentResults = [];
        let curPity = _wishSession.pity;
        let curGuat = _wishSession.guaranteed;

        for (let i = 0; i < pullsCount; i++) {
            const item = rollSingleWishItem(wishGameId, curPity, curGuat, selectedCharName);
            wishCurrentResults.push(item);
            curPity = item.newPity;
            curGuat = item.isGuaranteedNext;
        }

        _wishSession.pity = curPity;
        _wishSession.guaranteed = curGuat;

        window.wishCurrentIndex = 0;
        wishIsMultiPull = pullsCount > 1;
        const maxRarity = Math.max(...wishCurrentResults.map(r => r.rarity));

        animateWishCSS(wishGameId, maxRarity, () => {
            showWishItemAtIndex(0);
        });
    } catch (err) {
        console.error("[Wish Animation Error]", err);
    }
};

// 5. Exibe Item Individual por Índice (Sequência Item por Item)
window.showWishItemAtIndex = function(index) {
    if (index >= wishCurrentResults.length) {
        showWishSummaryGrid();
        return;
    }

    window.wishCurrentIndex = index;
    const item = wishCurrentResults[index];
    const maxRarity = item.rarity;

    const revealContainer = document.getElementById("wish-reveal-container");
    const summaryContainer = document.getElementById("wish-summary-container");

    if (summaryContainer) summaryContainer.style.display = "none";

    if (revealContainer) {
        revealContainer.style.display = "flex";
        revealContainer.style.animation = 'none';
        void revealContainer.offsetWidth;
        revealContainer.style.animation = 'wishCardPop 0.4s cubic-bezier(0.175, 0.885, 0.32, 1.275) forwards';
    }

    try { playWishSound('reveal', maxRarity); } catch (e) {}

    const glow = document.getElementById("wish-card-glow");
    if (glow) {
        if (maxRarity === 5) {
            glow.style.background = "radial-gradient(circle, #f59e0b 0%, #fbbf24 45%, rgba(245, 158, 11, 0) 75%)";
        } else if (maxRarity === 4) {
            glow.style.background = "radial-gradient(circle, #a855f7 0%, #c084fc 45%, rgba(168, 85, 247, 0) 75%)";
        } else {
            glow.style.background = "radial-gradient(circle, #0284c7 0%, #38bdf8 45%, rgba(56, 189, 248, 0) 75%)";
        }
    }

    const gameBadge = document.getElementById("wish-card-game-badge");
    if (gameBadge) {
        const titles = { genshin: "Genshin Impact", hsr: "Honkai: Star Rail", zzz: "Zenless Zone Zero" };
        gameBadge.innerText = titles[wishGameId] || "Gacha Wish";
        if (maxRarity === 5) {
            gameBadge.style.color = "#fbbf24";
            gameBadge.style.borderColor = "rgba(245, 158, 11, 0.4)";
            gameBadge.style.background = "rgba(245, 158, 11, 0.2)";
        } else if (maxRarity === 4) {
            gameBadge.style.color = "#c084fc";
            gameBadge.style.borderColor = "rgba(168, 85, 247, 0.4)";
            gameBadge.style.background = "rgba(168, 85, 247, 0.2)";
        } else {
            gameBadge.style.color = "#38bdf8";
            gameBadge.style.borderColor = "rgba(56, 189, 248, 0.4)";
            gameBadge.style.background = "rgba(56, 189, 248, 0.2)";
        }
    }

    const cardArt = document.getElementById("wish-card-art");
    if (cardArt) {
        if (item.rarity >= 4) {
            cardArt.src = item.splashArt || getWishCharacterSplash(wishGameId, item.name);
        } else {
            cardArt.src = "/assets/logo.png";
        }
    }

    const cardName = document.getElementById("wish-card-name");
    if (cardName) cardName.innerText = item.name;

    const cardStars = document.getElementById("wish-card-stars");
    if (cardStars) {
        cardStars.innerText = "★".repeat(item.rarity);
        cardStars.style.color = maxRarity === 5 ? "#fbbf24" : (maxRarity === 4 ? "#c084fc" : "#38bdf8");
    }

    const cardBadge = document.getElementById("wish-card-status-badge");
    if (cardBadge) {
        if (maxRarity === 5) {
            cardBadge.style.color = "#34d399";
            cardBadge.style.borderColor = "rgba(52, 211, 153, 0.35)";
            cardBadge.style.background = "rgba(52, 211, 153, 0.15)";
            cardBadge.innerHTML = `<i class="fa-solid fa-trophy" style="color: #fbbf24;"></i> ${item.won5050 ? '5★ LIMITADO ADQUIRIDO!' : '5★ MOCHILEIRO (Perdeu 50/50)'}`;
        } else if (maxRarity === 4) {
            cardBadge.style.color = "#c084fc";
            cardBadge.style.borderColor = "rgba(168, 85, 247, 0.35)";
            cardBadge.style.background = "rgba(168, 85, 247, 0.15)";

        cardBadge.innerHTML = isEn ? `<i class="fa-solid fa-sparkles" style="color: #c084fc;"></i> 4★ CHARACTER ACQUIRED!` : `<i class="fa-solid fa-sparkles" style="color: #c084fc;"></i> PERSONAGEM 4★ ADQUIRIDO!`;
        } else {
            cardBadge.style.color = "#38bdf8";
            cardBadge.style.borderColor = "rgba(56, 189, 248, 0.35)";
            cardBadge.style.background = "rgba(56, 189, 248, 0.15)";
            cardBadge.innerHTML = `<i class="fa-solid fa-shield" style="color: #38bdf8;"></i> Item 3★ Adquirido`;
        }
    }

    const cardPity = document.getElementById("wish-card-pity-text");
    if (cardPity) {
        if (wishIsMultiPull) {
            cardPity.innerText = `Item ${index + 1} de ${wishCurrentResults.length} • Tiro nº ${item.pitySpent}`;
        } else {
            cardPity.innerText = `Tiro nº ${item.pitySpent} • ${item.pitySpent >= 74 ? 'Soft Pity Ativo' : 'Pity Normal'}`;
        }
    }

    const nextBtn = document.getElementById("wish-next-item-btn");
    const normalActions = document.getElementById("wish-single-actions-bar");

    if (wishIsMultiPull && wishCurrentResults.length > 1) {
        if (nextBtn) nextBtn.style.display = "flex";
        if (normalActions) normalActions.style.display = "none";
        
        const nextBtnLabel = document.getElementById("wish-next-btn-label");
        if (nextBtnLabel) {

    nextBtnLabel.innerText = index === wishCurrentResults.length - 1 ? (isEn ? "View 10-Pull Summary ➔" : "Ver Resumo dos 10 Tiros ➔") : (isEn ? `Next Item (${index + 1}/${wishCurrentResults.length}) ➔` : `Próximo Item (${index + 1}/${wishCurrentResults.length}) ➔`);
        }
    } else {
        if (nextBtn) nextBtn.style.display = "none";
        if (normalActions) normalActions.style.display = "flex";
    }
};

// 6. Exibe a Tela de Resumo Final dos 10 Tiros (Lado a Lado)
window.showWishSummaryGrid = function() {
    const revealContainer = document.getElementById("wish-reveal-container");
    const summaryContainer = document.getElementById("wish-summary-container");
    const gridBox = document.getElementById("wish-summary-grid-box");

    if (revealContainer) revealContainer.style.display = "none";
    if (summaryContainer) {
        summaryContainer.style.display = "flex";
        summaryContainer.style.animation = 'none';
        void summaryContainer.offsetWidth;
        summaryContainer.style.animation = 'wishCardPop 0.4s ease-out forwards';
    }

    if (gridBox) {
        gridBox.innerHTML = wishCurrentResults.map((r, idx) => {
            const borderCol = r.rarity === 5 ? '#fbbf24' : (r.rarity === 4 ? '#a855f7' : '#38bdf8');
            const bgGradient = r.rarity === 5 
                ? 'linear-gradient(180deg, rgba(251, 191, 36, 0.3) 0%, var(--rpg-surface) 100%)' 
                : (r.rarity === 4 
                    ? 'linear-gradient(180deg, rgba(168, 85, 247, 0.3) 0%, var(--rpg-surface) 100%)' 
                    : 'linear-gradient(180deg, rgba(56, 189, 248, 0.2) 0%, var(--rpg-surface) 100%)');

            const artUrl = r.rarity >= 4 ? (r.splashArt || getWishCharacterSplash(wishGameId, r.name)) : '/assets/logo.png';

            return `
                <div style="position: relative; background: ${bgGradient}; border: 2px solid ${borderCol}; border-radius: 16px; padding: 14px 8px; display: flex; flex-direction: column; align-items: center; justify-content: space-between; text-align: center; box-shadow: 0 8px 20px rgba(0,0,0,0.6); transition: transform 0.2s;">
                    <div style="width: 72px; height: 92px; border-radius: 10px; overflow: hidden; margin-bottom: 8px; border: 1px solid rgba(255,255,255,0.2);">
                        <img src="${escapeHtml(artUrl)}" width="72" height="92" loading="lazy" decoding="async" style="width: 100%; height: 100%; object-fit: cover;" onerror="this.src='/assets/logo.png'">
                    </div>
                    <span style="font-size: var(--fs-label); font-weight: 800; color: #ffffff; line-height: 1.2; margin-bottom: 4px; max-width: 95px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">${escapeHtml(r.name)}</span>
                    <div style="font-size: var(--fs-body); color: ${borderCol}; font-weight: bold;">${'★'.repeat(r.rarity)}</div>
                </div>
            `;
        }).join('');
    }
};

window.skipWishAnimation = function() {
    if (window.wishAnimTimeout) {
        clearTimeout(window.wishAnimTimeout);
        window.wishAnimTimeout = null;
    }

    const fxGenshin = document.getElementById("wish-fx-genshin");
    const fxHsr = document.getElementById("wish-fx-hsr");
    const fxZzz = document.getElementById("wish-fx-zzz");
    if (fxGenshin) fxGenshin.style.display = "none";
    if (fxHsr) fxHsr.style.display = "none";
    if (fxZzz) fxZzz.style.display = "none";

    if (wishIsMultiPull && wishCurrentResults.length > 1) {
        showWishSummaryGrid();
    } else {
        showWishItemAtIndex(0);
    }
};

window.closeWishModal = function() {
    if (window.wishAnimTimeout) {
        clearTimeout(window.wishAnimTimeout);
        window.wishAnimTimeout = null;
    }
    const modal = document.getElementById("wish-animation-modal");
    if (modal) modal.style.display = "none";
};

/* ==========================================================================
   ROAST MY ACCOUNT FUNCTIONALITY (HERTA & NOUS IA)
   ========================================================================== */
window.lastRoastMarkdown = "";

window.openRoastModal = async function(gameId) {
    const auditTabs = document.getElementById("audit-game-tabs");
    const activeTabBtn = document.querySelector(".tab-audit-game-btn.active");
    const selectedGame = gameId || auditTabs?.value || (activeTabBtn ? activeTabBtn.dataset.game : null) || window.currentAuditGameId || "hsr";
    
    const modal = document.getElementById("modal-roast");
    const bodyEl = document.getElementById("roast-content-body");
    
    if (!modal || !bodyEl) return;
    
    modal.style.display = "flex";
    window.lastRoastMarkdown = "";
    
    bodyEl.innerHTML = `
        <div class="roast-loading-box">
            <div class="roast-flame-spinner">
                <i class="fa-solid fa-fire-flame-curved"></i>
            </div>
            <h3 style="color: #ff4b2b; margin: 0; font-size: var(--fs-title);">Consultando a Herta e o Aeon Nous...</h3>
            <p style="color: #94a3b8; font-size: var(--fs-body); margin: 0;">Analisando suas relíquias lixo e rindo dos seus atributos flat...</p>
        </div>
    `;
    
    try {
        const res = await fetch(`/api/roast/${selectedGame}`);
        if (!res.ok) {

    bodyEl.innerHTML = `<p style="color: var(--color-danger); padding: 20px;">${isEn ? `HTTP request failed: Status ${escapeHtml(res.status)}` : `Falha na requisição HTTP: Status ${escapeHtml(res.status)}`}</p>`;
            return;
        }
        
        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let rawText = "";
        let buffer = "";
        let isFirstToken = true;
        
        while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            
            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split("\n");
            buffer = lines.pop();
            
            for (const line of lines) {
                if (line.startsWith("data: ")) {
                    try {
                        const parsed = JSON.parse(line.substring(6));
                        if (parsed.token) {
                            if (isFirstToken) {
                                bodyEl.innerHTML = "";
                                isFirstToken = false;
                            }
                            rawText += parsed.token;
                            window.lastRoastMarkdown = rawText;
                            bodyEl.innerHTML = renderMarkdown(rawText);
                            bodyEl.scrollTop = bodyEl.scrollHeight;
                        } else if (parsed.error) {
                            if (isFirstToken) bodyEl.innerHTML = "";
                            rawText += `\n\n⚠️ Erro: ${parsed.error}`;
                            bodyEl.innerHTML = renderMarkdown(rawText);
                        }
                    } catch (e) {
                        // Ignora JSONs parciais em fatias de streaming
                    }
                }
            }
        }
        
        if (!rawText.trim()) {

    bodyEl.innerHTML = `<p style="color: var(--color-danger); padding: 20px;">${isEn ? "AI Roast module is temporarily disabled." : "O módulo de Roast IA está temporariamente desabilitado."}</p>`;
        }
    } catch (err) {
        console.error("Erro no Roast:", err);
        bodyEl.innerHTML = `<p style="color: var(--color-danger); padding: 20px;">Ocorreu um erro ao gerar o Roast: ${escapeHtml(err.message)}</p>`;
    }
};

window.copyRoastToClipboard = function() {
    if (!window.lastRoastMarkdown) {
        if (typeof showToast === "function") {
            showToast(window.isEn ? "No Roast to copy yet!" : "Nenhum Roast para copiar ainda!", "info");
        }
        return;
    }
    navigator.clipboard.writeText(window.lastRoastMarkdown).then(() => {
        const btn = document.getElementById("btn-copy-roast");
        if (btn) {
            if (typeof btn.done === "function") btn.done();
            if (!btn.dataset.origHtml) {
                btn.dataset.origHtml = btn.innerHTML;
            }
            if (btn._copyTimeoutId) {
                clearTimeout(btn._copyTimeoutId);
            }
            btn.innerHTML = `<i class="fa-solid fa-check" style="color: #4ade80;"></i> ${window.isEn ? "Copied!" : "Copiado!"}`;
            btn._copyTimeoutId = setTimeout(() => {
                if (btn.dataset.origHtml !== undefined) {
                    btn.innerHTML = btn.dataset.origHtml;
                    delete btn.dataset.origHtml;
                }
                btn._copyTimeoutId = null;
            }, 2000);
        }
        if (typeof showToast === "function") {
            showToast(window.isEn ? "Roast copied to clipboard!" : "Roast copiado!", "success");
        }
    }).catch(err => {
        console.error("Erro ao copiar:", err);
    });
};



// Exposição explícita para compatibilidade com handlers inline HTML e outros módulos
if (typeof animateWishCSS !== 'undefined') window.animateWishCSS = animateWishCSS;
if (typeof getWishCharacterSplash !== 'undefined') window.getWishCharacterSplash = getWishCharacterSplash;
if (typeof playWishSound !== 'undefined') window.playWishSound = playWishSound;
if (typeof renderSubstatsPillList !== 'undefined') window.renderSubstatsPillList = renderSubstatsPillList;
if (typeof rollSingleWishItem !== 'undefined') window.rollSingleWishItem = rollSingleWishItem;
if (typeof wishAnimId !== 'undefined') window.wishAnimId = wishAnimId;
if (typeof wishAnimRunning !== 'undefined') window.wishAnimRunning = wishAnimRunning;
if (typeof wishAnimTimeout !== 'undefined') window.wishAnimTimeout = wishAnimTimeout;
if (typeof wishAudioCtx !== 'undefined') window.wishAudioCtx = wishAudioCtx;
if (typeof wishCurrentResults !== 'undefined') window.wishCurrentResults = wishCurrentResults;
if (typeof wishGameId !== 'undefined') window.wishGameId = wishGameId;
if (typeof wishIsMultiPull !== 'undefined') window.wishIsMultiPull = wishIsMultiPull;

window.syncGachaGameFromHud = async function(gameId, opts = {}) {
    if (!["genshin", "hsr", "zzz"].includes(gameId)) return;
    const tabGacha = document.getElementById("tab-gacha");
    const isGachaActive = Boolean(tabGacha && tabGacha.classList.contains("active"));
    const force = Boolean(opts?.force);

    // Captura estado anterior ANTES de sobrescrever
    const prevTrackerGame = window.currentTrackerGame;
    const trackerChanged = prevTrackerGame !== gameId;
    const shouldResetTracker = trackerChanged || force;

    if (shouldResetTracker) {
        window.abortGachaTrackerRequests?.();
        window.abortGachaAnalyticsRequests?.();
        if (window._gachaSyncPollTimer) {
            clearInterval(window._gachaSyncPollTimer);
            window._gachaSyncPollTimer = null;
        }
        window._lastGachaSummaryData = null;
        window._lastGachaCollectionData = null;
        window.currentTrackerUid = null;
        window.currentHistoryPage = 1;
        window.cancelPendingGachaImport?.();

        const resetIds = {
            "tracker-history-filter-banner": "all",
            "tracker-history-filter-type": "all",
            "tracker-history-filter-outcome": "all",
            "tracker-history-filter-pity": "all",
            "tracker-history-search": "",
            "collection-filter-type": "all",
            "collection-search-input": "",
            "ga-scope-select": "all",
        };
        Object.entries(resetIds).forEach(([id, val]) => {
            const el = document.getElementById(id);
            if (el) el.value = val;
        });

        if (window._gachaAnalyticsState) {
            window._gachaAnalyticsState.gameId = gameId;
            window._gachaAnalyticsState.gachaType = "all";
            window._gachaAnalyticsState.year = null;
            window._gachaAnalyticsState.lastAnalytics = null;
            window._gachaAnalyticsState.lastCross = null;
        }
    }

    // Só a sub-aba aberta recarrega; as outras carregam ao abrir
    document.querySelectorAll(".tracker-game-btn").forEach(b => {
        b.classList.toggle("active", b.getAttribute("data-game") === gameId);
    });
    window.currentTrackerGame = gameId;
    const trackerView = document.getElementById("gacha-view-tracker");
    const analyticsView = document.getElementById("gacha-view-analytics");
    const collectionView = document.getElementById("gacha-view-collection");
    const importView = document.getElementById("gacha-view-import");
    const planView = document.getElementById("gacha-view-plan");

    if (isGachaActive && trackerView?.classList.contains("active") && (shouldResetTracker || !trackerView.dataset.loadedOnce)) {
        trackerView.dataset.loadedOnce = "true";
        window.switchGachaTrackerGame?.(gameId);
    }
    if (isGachaActive && analyticsView?.classList.contains("active") && shouldResetTracker) {
        window.loadGachaAnalytics?.(gameId, { gachaType: "all", year: null });
    }
    if (isGachaActive && collectionView?.classList.contains("active") && shouldResetTracker) {
        window.loadGachaCollection?.(gameId);
    }
    if (isGachaActive && importView?.classList.contains("active")) {
        window.initGachaImportHub?.();
        window.renderActiveGachaScript?.();
    }
    if (isGachaActive && planView?.classList.contains("active") && shouldResetTracker) {
        window.GachaPlan?.load(gameId);
        window.recalcQuickResources?.();
    }
};

window.addEventListener("app:languageChanged", () => {
    const tabGacha = document.getElementById("tab-gacha");
    const goalsView = document.getElementById("gacha-view-goals");
    if (tabGacha?.classList.contains("active") && goalsView?.closest(".gacha-subview.active")) {
        if (typeof window.loadGachaGoals === "function") {
            window.loadGachaGoals();
        }
    } else {
        window._dirtyLangTabs = window._dirtyLangTabs || {};
        window._dirtyLangTabs.gachaGoals = true;
    }
    const tabLuck = document.getElementById("tab-luck");
    const luckGame = document.getElementById("luck-game-tabs")?.value || document.querySelector(".tab-luck-game-btn.active")?.dataset?.game || "genshin";
    if (tabLuck?.classList.contains("active")) {
        if (typeof window.loadLuckDashboard === "function") {
            window.loadLuckDashboard(luckGame);
        }
    } else {
        window._dirtyLangTabs = window._dirtyLangTabs || {};
        window._dirtyLangTabs.luck = true;
    }
});

if (typeof document !== "undefined" && !window._goalsVisibilityBound) {
    window._goalsVisibilityBound = true;
    document.addEventListener("visibilitychange", () => {
        if (document.hidden) {
            window.stopGoalsLiveCountdown?.();
        } else if (window.isGoalsViewVisible?.() && document.querySelector(".gacha-goal-live-card")) {
            window.startGoalsLiveCountdown?.();
        }
    });
}

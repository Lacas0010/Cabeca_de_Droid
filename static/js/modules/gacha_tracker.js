// ==========================================================================
// Módulo: gacha_tracker.js
// Cabeça de Droid - Vanilla ES6 Module (v6.1+)
// Central Completa 04 Gacha: Histórico, Analytics SVG, Scripts, Coleção & Sync
// ==========================================================================

window.currentTrackerGame = window.currentTrackerGame || "hsr";
window.currentTrackerUid = null;
window.currentHistoryPage = 1;
window.currentHistoryPageSize = 48;
window.currentHistoryTotal = 0;
window.currentHistoryTotalPages = 1;
window.trackerViewMode = (function() {
    try {
        const saved = localStorage.getItem("gacha_tracker_view_mode");
        return saved === "grid" ? "grid" : "list";
    } catch (_) {
        return "list";
    }
})();
window.trackerRaritySet = new Set([3, 4, 5]);
window.collectionRaritySet = new Set([3, 4, 5]);
window._gachaScriptPlatform = "windows";
window._gachaScriptRegion = "global";
window._pendingGachaImport = null;
window._gachaSyncPollTimer = null;

function _isEn() {
    return Boolean(window.isEn);
}

function _isLocalhostClient() {
    const h = (window.location.hostname || "").toLowerCase();
    return h === "127.0.0.1" || h === "localhost" || h === "::1" || h === "[::1]";
}

function _rarityMeta(rarity) {
    const r = Number(rarity || 3);
    if (r === 5) return { cls: "rarity-5", color: "#F5B82E", label: "5★" };
    if (r === 4) return { cls: "rarity-4", color: "#C084FC", label: "4★" };
    return { cls: "rarity-3", color: "#38BDF8", label: "3★" };
}

function _outcomeBadgeHtml(outcome) {
    const o = String(outcome || "none").toLowerCase();
    if (o === "capturing_radiance") {
        return `<span class="tracker-outcome-tag is-radiance">${_isEn() ? "RADIANCE" : "CAPTURA"}</span>`;
    }
    if (o === "win") return `<span class="tracker-outcome-tag is-win">WIN</span>`;
    if (o === "loss") return `<span class="tracker-outcome-tag is-loss">LOSS</span>`;
    if (o === "guaranteed") return `<span class="tracker-outcome-tag is-guaranteed">${_isEn() ? "GUAR." : "GARANT."}</span>`;
    if (o === "standard") return `<span class="tracker-outcome-tag is-std">STD</span>`;
    return "";
}

function _bannerShortLabel(cat) {
    const map = _isEn()
        ? {
              character: "Character",
              weapon: "Weapon / Cone",
              standard: "Standard",
              beginner: "Beginner",
              collab_character: "Collab Character",
              collab_weapon: "Collab Light Cone",
              bangboo: "Bangboo",
              chronicled: "Chronicled",
          }
        : {
              character: "Personagem",
              weapon: "Arma / Cone",
              standard: "Mochileiro",
              beginner: "Iniciante",
              collab_character: "Collab Personagem",
              collab_weapon: "Collab Cone",
              bangboo: "Bangboo",
              chronicled: "Crônicas",
          };
    return map[cat] || cat;
}

function _buildInlineSvgFallback(itemType, rarity) {
    const r = Number(rarity || 3);
    const col = r === 5 ? "#F5B82E" : r === 4 ? "#A855F7" : "#38BDF8";
    const bg = r === 5 ? "#2B2210" : r === 4 ? "#231730" : "#102430";
    const icon = itemType === "bangboo"
        ? `<rect x='34' y='38' width='52' height='42' rx='10' fill='none' stroke='${col}' stroke-width='3'/>`
        : itemType === "character"
            ? `<circle cx='60' cy='46' r='16' fill='none' stroke='${col}' stroke-width='3'/><path d='M32 94c4-18 16-28 28-28s24 10 28 28' fill='none' stroke='${col}' stroke-width='3'/>`
            : `<path d='M60 22l10 34 26 4-20 18 6 26-22-14-22 14 6-26-20-18 26-4z' fill='none' stroke='${col}' stroke-width='3'/>`;
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120"><rect width="120" height="120" fill="${bg}"/>${icon.replace(/'/g, '"')}</svg>`;
    return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}

let _trackerSummaryController = null;
let _trackerSummaryReqSeq = 0;
let _trackerHistoryController = null;
let _trackerHistoryReqSeq = 0;
let _trackerCollectionController = null;
let _trackerCollectionReqSeq = 0;

window.abortGachaTrackerRequests = function() {
    if (_trackerSummaryController) {
        _trackerSummaryController.abort();
        _trackerSummaryController = null;
    }
    if (_trackerHistoryController) {
        _trackerHistoryController.abort();
        _trackerHistoryController = null;
    }
    if (_trackerCollectionController) {
        _trackerCollectionController.abort();
        _trackerCollectionController = null;
    }
};

/**
 * Alterna o jogo ativo no Gacha Tracker e sincroniza filtros/scripts.
 */
window.switchGachaTrackerGame = function(gameId) {
    const gid = gameId || "hsr";
    window.abortGachaTrackerRequests();
    window.currentTrackerGame = gid;
    window.currentTrackerUid = null;
    window.currentHistoryPage = 1;
    window._lastGachaSummaryData = null;
    window._lastGachaCollectionData = null;

    const resetIds = {
        "tracker-history-filter-banner": "all",
        "tracker-history-filter-type": "all",
        "tracker-history-filter-outcome": "all",
        "tracker-history-filter-pity": "all",
        "tracker-history-search": "",
        "collection-filter-type": "all",
        "collection-search-input": "",
    };
    Object.entries(resetIds).forEach(([id, val]) => {
        const el = document.getElementById(id);
        if (el) el.value = val;
    });

    document.querySelectorAll(".tracker-game-btn").forEach(btn => {
        btn.classList.toggle("active", btn.getAttribute("data-game") === gid);
    });

    updateBannerFilterOptions(gid);
    window.loadGachaTracker(gid);
    if (document.getElementById("gacha-view-import")?.classList.contains("active")) {
        window.initGachaImportHub?.();
        window.renderActiveGachaScript?.();
    }
    if (document.getElementById("gacha-view-collection")?.classList.contains("active")) {
        window.loadGachaCollection?.(gid);
    }
};

window.switchGachaTrackerUid = function(uid) {
    window.currentTrackerUid = uid || null;
    window.currentHistoryPage = 1;
    window.loadGachaTracker(window.currentTrackerGame);
};

function updateBannerFilterOptions(gameId) {
    const bannerSelect = document.getElementById("tracker-history-filter-banner");
    if (!bannerSelect) return;
    const prev = bannerSelect.value || "all";
    const en = _isEn();
    let html = en
        ? `<option value="all">All Banners</option>
           <option value="character">Character / Agent</option>
           <option value="weapon">Weapon / Light Cone / W-Engine</option>
           <option value="standard">Standard / Wanderlust</option>`
        : `<option value="all">Todos os Banners</option>
           <option value="character">Personagem / Agente</option>
           <option value="weapon">Arma / Cone / Motor-W</option>
           <option value="standard">Padrão / Mochileiro</option>`;

    if (gameId === "genshin") {
        html += en
            ? `<option value="beginner">Beginners' Wish</option><option value="chronicled">Chronicled Wish</option>`
            : `<option value="beginner">Desejo dos Novatos</option><option value="chronicled">Oração das Crônicas</option>`;
    } else if (gameId === "hsr") {
        html += en
            ? `<option value="beginner">Departure Warp</option><option value="collab_character">Collab Warp: Character</option><option value="collab_weapon">Collab Warp: Light Cone</option>`
            : `<option value="beginner">Salto de Partida</option><option value="collab_character">Colaboração: Personagem</option><option value="collab_weapon">Colaboração: Cone de Luz</option>`;
    } else if (gameId === "zzz") {
        html += en
            ? `<option value="bangboo">Bangboo Channel</option>`
            : `<option value="bangboo">Canal de Bangboos</option>`;
    }
    bannerSelect.innerHTML = html;
    if (Array.from(bannerSelect.options).some(o => o.value === prev)) {
        bannerSelect.value = prev;
    }
}

function _syncViewModeButtons() {
    document.querySelectorAll("#tracker-view-mode-toggle .tracker-vm-btn").forEach(btn => {
        btn.classList.toggle("active", btn.dataset.mode === window.trackerViewMode);
    });
}

window.setTrackerViewMode = function(mode) {
    window.trackerViewMode = mode === "grid" ? "grid" : "list";
    try {
        localStorage.setItem("gacha_tracker_view_mode", window.trackerViewMode);
    } catch (_) {}
    _syncViewModeButtons();
    window.loadGachaTrackerHistory();
};

window.toggleTrackerRarityFilter = function(rarity) {
    const r = Number(rarity);
    if (window.trackerRaritySet.has(r) && window.trackerRaritySet.size > 1) {
        window.trackerRaritySet.delete(r);
    } else {
        window.trackerRaritySet.add(r);
    }
    document.querySelectorAll("#tracker-rarity-toggles .tracker-rar-btn").forEach(btn => {
        const br = Number(btn.dataset.rarity);
        btn.classList.toggle("active", window.trackerRaritySet.has(br));
    });
    window.currentHistoryPage = 1;
    window.loadGachaTrackerHistory();
};

window.selectBannerCardFilter = function(bannerCategory) {
    const sel = document.getElementById("tracker-history-filter-banner");
    if (!sel) return;
    sel.value = sel.value === bannerCategory ? "all" : bannerCategory;
    document.querySelectorAll(".tracker-banner-card").forEach(card => {
        card.classList.toggle("is-filtered", card.dataset.bannerCat === sel.value);
    });
    _updateHistoryChartsForFilter(sel.value);
    window.currentHistoryPage = 1;
    window.loadGachaTrackerHistory();
};

function _updateHistoryChartsForFilter(bannerCat) {
    const summary = window._lastGachaSummaryData;
    if (!summary) return;
    const gid = window.currentTrackerGame || "hsr";
    if (bannerCat && bannerCat !== "all") {
        const b = (summary.banners || []).find(x => x.banner_category === bannerCat);
        renderPityHistogramSvg(b ? (b.pity_histogram || []) : (summary.pity_histogram || []), gid);
    } else {
        renderPityHistogramSvg(summary.pity_histogram || [], gid);
    }
    renderMonthlyTimelineSvg(summary.monthly_timeline || []);
}

/** Escreve o mesmo conteúdo nos 5 KPIs: skeleton enquanto carrega, travessão se falhar. */
function _setTrackerKpis(html) {
    ["total-pulls", "total-fives", "avg-pity", "winrate", "main-status"].forEach(id => {
        const el = document.getElementById(`tracker-stat-${id}`);
        if (el) el.innerHTML = html;
    });
    ["pity-pct", "streak", "cr-pill"].forEach(id => {
        const el = document.getElementById(`tracker-stat-${id}`);
        if (el) el.textContent = "";
    });
    const badge = document.getElementById("tracker-luck-badge");
    if (badge) badge.hidden = true;
}

/**
 * Carrega KPIs globais, banner cards, gráficos SVG e histórico paginado via /summary + /pulls.
 */
window.loadGachaTracker = async function(gameId) {
    if (_trackerSummaryController) _trackerSummaryController.abort();
    _trackerSummaryController = new AbortController();
    const { signal } = _trackerSummaryController;
    const reqSeq = ++_trackerSummaryReqSeq;

    const gid = gameId || window.currentTrackerGame || "hsr";
    window.currentTrackerGame = gid;
    _syncViewModeButtons();
    updateBannerFilterOptions(gid);

    _setTrackerKpis('<span class="skeleton-value"></span>');
    const bannersContainer = document.getElementById("tracker-banners-container");
    if (bannersContainer) {
        bannersContainer.innerHTML = [1, 2, 3, 4].map(() => `
            <div class="tracker-banner-card is-loading">
                <div class="skeleton-line" style="width: 55%; height: 14px; margin-bottom: 14px;"></div>
                <div class="skeleton-line" style="width: 38%; height: 28px; margin-bottom: 14px;"></div>
                <div class="skeleton-box" style="width: 100%; height: 10px; margin-bottom: 14px;"></div>
                <div style="display:flex; gap:6px;">
                    <div class="skeleton-box" style="width:36px; height:36px;"></div>
                    <div class="skeleton-box" style="width:36px; height:36px;"></div>
                </div>
            </div>
        `).join("");
    }

    try {
        const uidQs = window.currentTrackerUid ? `?uid=${encodeURIComponent(window.currentTrackerUid)}` : "";
        const res = await fetch(`/api/gacha/tracker/${gid}/summary${uidQs}`, { signal });
        if (!res.ok) throw new Error("Falha ao carregar resumo");
        const data = await res.json();
        if (signal.aborted || reqSeq !== _trackerSummaryReqSeq || window.currentTrackerGame !== gid) return;
        window._lastGachaSummaryData = data;
        window.currentTrackerUid = data.uid || window.currentTrackerUid;

        // Seletor de UID
        const uidSel = document.getElementById("tracker-uid-select");
        if (uidSel) {
            const uids = data.available_uids || [];
            if (uids.length > 1) {
                uidSel.style.display = "";
                uidSel.innerHTML = uids.map(u =>
                    `<option value="${escapeHtml(u.uid)}" ${u.uid === data.uid ? "selected" : ""}>UID ${escapeHtml(u.uid)} (${u.total_pulls})</option>`
                ).join("");
            } else {
                uidSel.style.display = "none";
            }
        }

        // KPIs Globais
        const en = _isEn();
        const totalPullsEl = document.getElementById("tracker-stat-total-pulls");
        if (totalPullsEl) {
            const totalNum = Number(data.total_pulls || 0);
            const totalGems = Number(data.total_currency_spent || totalNum * 160);
            const currNames = en
                ? { genshin: "Primogems", hsr: "Stellar Jades", zzz: "Polychromes" }
                : { genshin: "Gemas", hsr: "Jades", zzz: "Policromos" };
            const ticketIcon = typeof window.renderResourceIcon === "function" ? window.renderResourceIcon(gid, "ticket", { size: 17 }) : "";
            const currIcon = typeof window.renderResourceIcon === "function" ? window.renderResourceIcon(gid, "currency", { size: 13 }) : "";
            totalPullsEl.innerHTML = `
                <span class="tracker-kpi-with-icon">${ticketIcon}<span>${totalNum.toLocaleString()}</span></span>
                ${totalNum > 0 ? `<span class="tracker-kpi-currency-sub">${currIcon}<span>${totalGems.toLocaleString()} ${currNames[gid] || ""}</span></span>` : ""}
            `;
        }

        const totalFivesEl = document.getElementById("tracker-stat-total-fives");
        if (totalFivesEl) {
            const rateStr = data.five_star_rate ? ` (${data.five_star_rate}%)` : "";
            totalFivesEl.innerHTML = `${Number(data.five_stars_count || 0)}<small class="tracker-kpi-rate">${rateStr}</small>`;
        }

        const avgPityEl = document.getElementById("tracker-stat-avg-pity");
        if (avgPityEl) {
            avgPityEl.textContent = data.avg_five_star_pity > 0 ? `${data.avg_five_star_pity}` : "--";
        }
        const pityPctEl = document.getElementById("tracker-stat-pity-pct");
        if (pityPctEl) {
            const pl = data.pity_luck;
            pityPctEl.textContent = pl ? (en ? pl.label_en : pl.label_pt) : "";
            pityPctEl.className = `tracker-kpi-sub-pill tier-${pl?.tier || "average"}`;
        }

        const wrEl = document.getElementById("tracker-stat-winrate");
        if (wrEl) {
            const cf = Number(data.win_5050_count || 0) + Number(data.loss_5050_count || 0);
            wrEl.textContent = cf > 0 ? `${data.win_5050_rate}% (${data.win_5050_count}W/${data.loss_5050_count}L)` : "--";
        }
        const streakEl = document.getElementById("tracker-stat-streak");
        if (streakEl) {
            if (data.current_streak_count > 0 && data.current_streak_type) {
                const stLbl = data.current_streak_type === "win" ? (en ? "Win streak" : "Vitórias") : (en ? "Loss streak" : "Derrotas");
                streakEl.textContent = `${stLbl}: ${data.current_streak_count} (Max ${data.max_win_streak}W)`;
            } else {
                streakEl.textContent = "";
            }
        }

        const mainBanner = (data.banners || []).find(b => b.banner_category === "character") || (data.banners || [])[0];
        const statusEl = document.getElementById("tracker-stat-main-status");
        if (statusEl) {
            if (mainBanner && Number(data.total_pulls) > 0) {
                statusEl.textContent = mainBanner.is_guaranteed ? (en ? "GUARANTEED" : "GARANTIDO") : "50/50";
                statusEl.style.color = mainBanner.is_guaranteed ? "#34D399" : "#FBBF24";
            } else {
                statusEl.textContent = "--";
            }
        }
        const crEl = document.getElementById("tracker-stat-cr-pill");
        if (crEl) {
            if (gid === "genshin" && Number(data.capturing_radiance_count || 0) > 0) {
                crEl.textContent = `${en ? "Radiance" : "Captura"}: ${data.capturing_radiance_count}/3`;
            } else {
                crEl.textContent = "";
            }
        }

        const luckBadgeEl = document.getElementById("tracker-luck-badge");
        if (luckBadgeEl) {
            luckBadgeEl.hidden = false;
            const label = data.pity_luck ? (en ? data.pity_luck.label_en : data.pity_luck.label_pt) : (data.overall_luck_rating || (en ? "No data" : "Sem dados"));
            luckBadgeEl.innerHTML = `<i class="fa-solid fa-clover" style="color: #34d399;"></i> ${escapeHtml(label)}`;
        }

        // Banner Pity Cards (banner iniciante concluído vira chip compacto CONCLUÍDO)
        if (bannersContainer) {
            const list = data.banners || [];
            const activeFilter = document.getElementById("tracker-history-filter-banner")?.value || "all";
            const isBeginnerDone = (b) => b.banner_category === "beginner" && (Number(b.total_pulls || 0) >= Number(b.hard_pity_cap || 50) || Number(b.five_stars_count || 0) >= 1);
            const activeCards = list.filter(b => !isBeginnerDone(b));
            const doneBeginners = list.filter(isBeginnerDone);
            const cardsHtml = activeCards.length
                ? activeCards.map(b => renderBannerCardHtml(gid, b, activeFilter === b.banner_category)).join("")
                : `<div class="tracker-empty-box">${en ? "No banner data yet." : "Sem dados de banners ainda."}</div>`;
            const doneStrip = doneBeginners.map(b => {
                const f5 = (b.recent_five_stars || [])[0];
                const f5Txt = f5 ? ` · ${gameName(f5.name)} (P${f5.pity})` : "";
                return `<div class="tracker-beginner-done-chip" onclick="window.selectBannerCardFilter('beginner')" role="button" tabindex="0">
                    <i class="fa-solid fa-circle-check" style="color:#34D399;"></i>
                    <span>${escapeHtml(_bannerName(gid, b))}</span>
                    <span class="rpg-stamp is-green">${en ? "COMPLETED" : "CONCLUÍDO"}</span>
                    <small>${b.total_pulls} ${en ? "pulls" : "tiros"}${escapeHtml(f5Txt)}</small>
                </div>`;
            }).join("");
            bannersContainer.innerHTML = cardsHtml;
            let doneHost = document.getElementById("tracker-beginner-done-strip");
            if (!doneHost) {
                doneHost = document.createElement("div");
                doneHost.id = "tracker-beginner-done-strip";
                doneHost.className = "tracker-beginner-done-strip";
                bannersContainer.insertAdjacentElement("afterend", doneHost);
            }
            doneHost.innerHTML = doneStrip;
            doneHost.style.display = doneStrip ? "flex" : "none";
            window.UiMotion?.applyStagger?.(bannersContainer, ".tracker-banner-card", 8);
        }

        // Gráficos SVG Offline (sincronizados ao filtro ativo)
        const curBanFilter = document.getElementById("tracker-history-filter-banner")?.value || "all";
        _updateHistoryChartsForFilter(curBanFilter);

        await window.loadGachaTrackerHistory();
    } catch (err) {
        if (err.name === "AbortError" || reqSeq !== _trackerSummaryReqSeq) return;
        console.error("Erro ao carregar resumo do Gacha Tracker:", err);
        _setTrackerKpis("—");
        if (bannersContainer) {
            bannersContainer.innerHTML = `
                <div class="tracker-error-box">
                    <i class="fa-solid fa-triangle-exclamation fa-2x"></i>
                    <h4>${_isEn() ? "Failed to Load Gacha Summary" : "Falha ao carregar o resumo de gacha"}</h4>
                    <sakuga-button class="sk-sm" onclick="window.loadGachaTracker('${gid}')">
                        <i class="fa-solid fa-arrow-rotate-right"></i> ${_isEn() ? "Try Again" : "Tentar de novo"}
                    </sakuga-button>
                </div>
            `;
        }
    }
};

function _bannerName(gid, banner) {
    return window.t(`gacha_banner_${gid}_${banner.banner_category || "character"}`, banner.display_name);
}

function renderBannerCardHtml(gameId, banner, isFiltered = false) {
    if (!banner) return "";
    const en = _isEn();
    const cat = banner.banner_category || "character";
    const cap = banner.hard_pity_cap || 90;
    const softStart = banner.soft_pity_start || 74;
    const currentPity = banner.current_pity || 0;
    const current4Pity = banner.current_4star_pity || 0;
    const pct = Math.min(100, Math.round((currentPity / cap) * 100));

    let iconClass = "fa-user-astronaut";
    let iconColor = "var(--game-accent, #38D6FF)";
    let badgeText = "50/50";
    let badgeColor = "#fbbf24";
    let badgeBg = "rgba(251, 191, 36, 0.15)";
    let badgeBorder = "rgba(251, 191, 36, 0.45)";
    let progressBarBg = "var(--game-accent, #38D6FF)";
    let customCardClass = "";

    if (cat === "character") {
        if (banner.is_guaranteed) {
            badgeText = en ? "GUARANTEED" : "GARANTIDO";
            badgeBg = "rgba(34, 197, 94, 0.18)";
            badgeBorder = "#22C55E";
            badgeColor = "#34d399";
        } else {
            badgeText = en ? "50/50" : "50/50";
        }
    } else if (cat === "weapon") {
        iconClass = "fa-wand-magic-sparkles";
        iconColor = "#38BDF8";
        badgeText = banner.is_guaranteed ? (en ? "GUARANTEED" : "GARANTIDO") : "75/25";
        badgeBg = banner.is_guaranteed ? "rgba(34, 197, 94, 0.18)" : "rgba(56, 189, 248, 0.16)";
        badgeBorder = banner.is_guaranteed ? "#22C55E" : "#38BDF8";
        badgeColor = banner.is_guaranteed ? "#34d399" : "#38BDF8";
        progressBarBg = "#38BDF8";
    } else if (cat === "bangboo") {
        iconClass = "fa-robot";
        iconColor = "#fbbf24";
        customCardClass = "tracker-banner-bangboo";
        badgeText = en ? "100% GUARANTEED" : "100% GARANTIDO";
        badgeBg = "rgba(234, 179, 8, 0.2)";
        badgeBorder = "#eab308";
        progressBarBg = "#F5B82E";
    } else if (cat === "collab_character" || cat === "collab_weapon") {
        iconClass = "fa-burst";
        iconColor = "#f87171";
        customCardClass = "tracker-banner-collab";
        badgeText = banner.is_guaranteed ? (en ? "GUARANTEED" : "GARANTIDO") : (cat === "collab_weapon" ? "COLLAB 75/25" : "COLLAB 50/50");
        badgeColor = banner.is_guaranteed ? "#34d399" : "#f87171";
        badgeBorder = banner.is_guaranteed ? "#22C55E" : "#ef4444";
        badgeBg = banner.is_guaranteed ? "rgba(34, 197, 94, 0.18)" : "rgba(239, 68, 68, 0.2)";
        progressBarBg = "#f87171";
    } else if (cat === "beginner") {
        iconClass = "fa-graduation-cap";
        iconColor = "#34d399";
        customCardClass = "tracker-banner-beginner";
        badgeText = en ? "BEGINNER" : "INICIANTE";
        badgeColor = "#34d399";
        badgeBorder = "#22C55E";
        badgeBg = "rgba(34, 197, 94, 0.18)";
        progressBarBg = "#10b981";
    } else if (cat === "chronicled") {
        iconClass = "fa-book-bookmark";
        iconColor = "#F5B82E";
        customCardClass = "tracker-banner-chronicled";
        badgeText = en ? "CHRONICLED" : "CRÔNICAS";
        badgeColor = "#F5B82E";
        badgeBorder = "#F5B82E";
        badgeBg = "rgba(245, 184, 46, 0.16)";
        progressBarBg = "#F5B82E";
    } else {
        iconClass = "fa-compass";
        iconColor = "#9BA1AE";
        badgeText = en ? "STANDARD" : "PERMANENTE";
        badgeColor = "#cbd5e1";
        badgeBorder = "#2B303B";
        badgeBg = "rgba(255, 255, 255, 0.08)";
        progressBarBg = "#9BA1AE";
    }

    if (currentPity >= softStart) progressBarBg = "#F59E0B";
    const softLeftPct = Math.min(95, Math.max(5, Math.round((softStart / cap) * 100)));
    const softZoneWidthPct = Math.max(5, 100 - softLeftPct);
    const softText = banner.next_soft_pity_in > 0
        ? (en ? `${banner.next_soft_pity_in} pulls to Soft Pity (${softStart}+)` : `Faltam ${banner.next_soft_pity_in} p/ Soft Pity (${softStart}+)`)
        : (en ? "Soft Pity Active" : "Soft Pity Ativo");

    // Capturing Radiance pips (Genshin character banner)
    let crHtml = "";
    if (gameId === "genshin" && cat === "character") {
        const cr = Number(banner.capturing_radiance_count || 0);
        const pips = [1, 2, 3].map(i => `<span class="cr-pip ${i <= cr ? "is-on" : ""}"></span>`).join("");
        crHtml = `<div class="tracker-cr-row" title="Capturing Radiance"><span>${en ? "Radiance" : "Captura"}</span><div class="cr-pips">${pips}</div><small>${cr}/3</small></div>`;
    }

    const recents = banner.recent_five_stars || [];
    const recentsHtml = recents.length === 0
        ? `<span class="tracker-recent-empty">${en ? "No 5★ yet." : "Sem 5★ neste banner."}</span>`
        : recents.map(f => {
            const pVal = Number(f.pity) || 0;
            const pityTierCls = pVal <= 40 ? "pity-tier-early" : (pVal >= softStart ? "pity-tier-hard" : "pity-tier-mid");
            const winColor = f.is_win_5050 ? "#34d399" : "#f87171";
            const imgTag = f.icon
                ? `<img src="${escapeHtml(f.icon)}" alt="${escapeHtml(gameName(f.name))}" width="32" height="32" loading="lazy" decoding="async" onerror="this.src='${_buildInlineSvgFallback(f.item_type, 5)}'">`
                : `<i class="fa-solid fa-star" style="color: #F5B82E; font-size: 13px;"></i>`;
            return `
                <div class="tracker-recent-row tracker-recent-chip ${pityTierCls}" title="${escapeHtml(gameName(f.name))} · Pity ${f.pity}">
                    <div class="tracker-item-avatar-box rarity-5">${imgTag}</div>
                    <div class="tracker-recent-meta">
                        <strong class="tracker-recent-name">${escapeHtml(gameName(f.name))}</strong>
                        <div class="tracker-recent-tags">
                            <span class="tracker-pity-tag ${pityTierCls}">P${f.pity}</span>
                            ${["character", "weapon", "collab_character", "collab_weapon"].includes(cat) ? `<span class="tracker-wl-tag" style="color:${winColor};">${f.is_win_5050 ? "W" : "L"}</span>` : ""}
                        </div>
                    </div>
                </div>
            `;
        }).join("");

    return `
        <div class="tracker-banner-card tracker-pity-gauge-card ${customCardClass} ${isFiltered ? "is-filtered" : ""}" data-banner-cat="${cat}" onclick="window.selectBannerCardFilter('${cat}')" role="button" tabindex="0">
            <div class="tracker-gauge-head">
                <span class="tracker-gauge-title">
                    <i class="fa-solid ${iconClass}" style="color: ${iconColor};"></i> ${escapeHtml(_bannerName(gameId, banner))}
                </span>
                <span class="tracker-status-stamp rpg-stamp" style="background: ${badgeBg}; border-color: ${badgeBorder}; color: ${badgeColor};">
                    <span>${escapeHtml(badgeText)}</span>
                </span>
            </div>

            <div class="tracker-gauge-body">
                <div class="tracker-gauge-counter-wrap">
                    <span class="tracker-gauge-counter-kicker">5★ PITY · 4★ ${current4Pity}/10</span>
                    <div class="tracker-gauge-big-num"><span>${currentPity}</span><small> / ${cap}</small></div>
                </div>
                <div class="tracker-gauge-stats-mini">
                    <div class="rpg-telemetry-cell"><span class="rpg-telemetry-lbl">${en ? "Total" : "Total"}</span><span class="rpg-telemetry-val">${banner.total_pulls}</span></div>
                    <div class="rpg-telemetry-cell is-gold"><span class="rpg-telemetry-lbl">5★</span><span class="rpg-telemetry-val" style="color: #F5B82E;">${banner.five_stars_count}</span></div>
                    <div class="rpg-telemetry-cell is-cyan"><span class="rpg-telemetry-lbl">${en ? "Avg" : "Média"}</span><span class="rpg-telemetry-val" style="color: #38BDF8;">${banner.avg_five_star_pity || "--"}</span></div>
                </div>
            </div>

            <div class="tracker-pity-track-wrap">
                <div class="tracker-pity-track is-wide" title="Soft Pity: ${softStart}/${cap}">
                    <div class="tracker-soft-pity-zone" style="left: ${softLeftPct}%; width: ${softZoneWidthPct}%;"></div>
                    <div class="tracker-pity-fill" style="background: ${progressBarBg}; transform: scaleX(${(pct / 100).toFixed(4)});"></div>
                    <div class="tracker-soft-pity-marker" style="left: ${softLeftPct}%;" title="Soft Pity (${softStart})">
                        <span class="tracker-soft-tag">SOFT ${softStart}+</span>
                    </div>
                </div>
                <span class="tracker-soft-caption">${escapeHtml(softText)}</span>
            </div>
            ${crHtml}
            <div class="tracker-recents-wrap">
                <span class="tracker-recents-kicker">${en ? "Recent 5★:" : "Últimos 5★:"}</span>
                <div class="tracker-recent-strip">${recentsHtml}</div>
            </div>
        </div>
    `;
}

/**
 * Gráficos SVG 100% offline: Histograma de Pity 5★ e Timeline Mensal.
 */
function renderPityHistogramSvg(bins, gameId) {
    const host = document.getElementById("tracker-pity-histogram-svg");
    if (!host) return;
    const hint = document.getElementById("tracker-chart-pity-hint");
    const total = (bins || []).reduce((acc, b) => acc + Number(b.count || 0), 0);
    if (hint) hint.textContent = total > 0 ? `${total} × 5★` : "";
    if (!bins || !bins.length || total === 0) {
        host.innerHTML = `<div class="tracker-chart-empty">${_isEn() ? "No 5★ drops to plot." : "Sem 5★ registrados ainda."}</div>`;
        return;
    }

    const W = 420;
    const H = 165;
    const padL = 24;
    const padR = 10;
    const padT = 18;
    const padB = 26;
    const chartW = W - padL - padR;
    const chartH = H - padT - padB;
    const maxVal = Math.max(1, ...bins.map(b => Number(b.count || 0)));
    const barGap = 8;
    const barW = Math.max(14, (chartW - barGap * (bins.length - 1)) / bins.length);

    const bars = bins.map((b, i) => {
        const val = Number(b.count || 0);
        const h = (val / maxVal) * chartH;
        const x = padL + i * (barW + barGap);
        const y = padT + (chartH - h);
        const lo = Number(b.min || 0);
        const fill = lo >= 74 ? "#EF4444" : (lo >= 61 ? "#F59E0B" : (lo <= 40 ? "#22C55E" : "var(--game-accent, #38BDF8)"));
        return `
            <g class="svg-bar-grp">
                <title>Pity ${escapeHtml(b.label)}: ${escapeHtml(val)}</title>
                <rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${Math.max(2, h).toFixed(1)}" fill="${fill}" opacity="${val ? 0.92 : 0.2}"/>
                ${val > 0 ? `<text x="${(x + barW / 2).toFixed(1)}" y="${Math.max(12, y - 4).toFixed(1)}" text-anchor="middle" fill="#F2F4F8" font-size="10" font-weight="700">${escapeHtml(val)}</text>` : ""}
                <text x="${(x + barW / 2).toFixed(1)}" y="${H - 8}" text-anchor="middle" fill="#9BA1AE" font-size="9.5">${escapeHtml(b.label)}</text>
            </g>
        `;
    }).join("");

    host.innerHTML = `
        <svg viewBox="0 0 ${W} ${H}" class="tracker-svg-chart" role="img" aria-label="Pity histogram ${gameId}">
            <line x1="${padL}" y1="${padT + chartH}" x2="${W - padR}" y2="${padT + chartH}" stroke="#2B303B" stroke-width="1"/>
            ${bars}
        </svg>
    `;
}

function renderMonthlyTimelineSvg(months) {
    const host = document.getElementById("tracker-monthly-timeline-svg");
    if (!host) return;
    if (!months || !months.length) {
        host.innerHTML = `<div class="tracker-chart-empty">${_isEn() ? "No monthly data yet." : "Sem histórico mensal ainda."}</div>`;
        return;
    }

    const recent = months.slice(-12);
    const W = 420;
    const H = 165;
    const padL = 24;
    const padR = 10;
    const padT = 18;
    const padB = 26;
    const chartW = W - padL - padR;
    const chartH = H - padT - padB;
    const maxVal = Math.max(1, ...recent.map(m => Number(m.total || 0)));
    const barGap = 5;
    const barW = Math.max(10, (chartW - barGap * (recent.length - 1)) / recent.length);

    const bars = recent.map((m, i) => {
        const tot = Number(m.total || 0);
        const f5 = Number(m.five_stars || 0);
        const f4 = Number(m.four_stars || 0);
        const hTot = (tot / maxVal) * chartH;
        const h4 = (f4 / maxVal) * chartH;
        const h5 = (f5 / maxVal) * chartH;
        const x = padL + i * (barW + barGap);
        const yTot = padT + (chartH - hTot);
        const y4 = padT + (chartH - h4);
        const y5 = Math.max(yTot, y4 - h5);
        const lbl = String(m.month || "").slice(2);
        return `
            <g class="svg-bar-grp">
                <title>${escapeHtml(m.month)} — Total: ${tot} · 4★: ${f4} · 5★: ${f5}</title>
                <rect x="${x.toFixed(1)}" y="${yTot.toFixed(1)}" width="${barW.toFixed(1)}" height="${Math.max(2, hTot).toFixed(1)}" fill="#242832" stroke="#3C4352" stroke-width="0.5"/>
                ${f4 > 0 ? `<rect x="${x.toFixed(1)}" y="${y4.toFixed(1)}" width="${barW.toFixed(1)}" height="${Math.max(2, h4).toFixed(1)}" fill="#A855F7" opacity="0.85"/>` : ""}
                ${f5 > 0 ? `<rect x="${x.toFixed(1)}" y="${y5.toFixed(1)}" width="${barW.toFixed(1)}" height="${Math.max(2, h5).toFixed(1)}" fill="#F5B82E"/>` : ""}
                <text x="${(x + barW / 2).toFixed(1)}" y="${Math.max(11, yTot - 3).toFixed(1)}" text-anchor="middle" fill="#9BA1AE" font-size="8.5">${tot}</text>
                <text x="${(x + barW / 2).toFixed(1)}" y="${H - 8}" text-anchor="middle" fill="#9BA1AE" font-size="8.5">${escapeHtml(lbl)}</text>
            </g>
        `;
    }).join("");

    host.innerHTML = `
        <svg viewBox="0 0 ${W} ${H}" class="tracker-svg-chart" role="img" aria-label="Monthly pulls timeline">
            <line x1="${padL}" y1="${padT + chartH}" x2="${W - padR}" y2="${padT + chartH}" stroke="#2B303B" stroke-width="1"/>
            ${bars}
        </svg>
    `;
}

let _trackerSearchTimer = null;

window.debouncedTrackerSearch = function() {
    clearTimeout(_trackerSearchTimer);
    _trackerSearchTimer = setTimeout(() => {
        window.currentHistoryPage = 1;
        window.loadGachaTrackerHistory();
    }, 300);
};

window.changeTrackerPageSize = function(val) {
    window.currentHistoryPageSize = Math.max(12, Math.min(200, Number(val) || 48));
    window.currentHistoryPage = 1;
    window.loadGachaTrackerHistory();
};

window.goToTrackerPage = function(pageNum) {
    const p = Math.max(1, Math.min(window.currentHistoryTotalPages || 1, Number(pageNum) || 1));
    window.currentHistoryPage = p;
    window.loadGachaTrackerHistory();
};

window.paginateGachaHistory = function(direction) {
    window.goToTrackerPage(window.currentHistoryPage + direction);
};

window.filterGachaTrackerHistory = function() {
    window.currentHistoryPage = 1;
    const bannerFilter = document.getElementById("tracker-history-filter-banner")?.value || "all";
    document.querySelectorAll(".tracker-banner-card").forEach(card => {
        card.classList.toggle("is-filtered", bannerFilter !== "all" && card.dataset.bannerCat === bannerFilter);
    });
    _updateHistoryChartsForFilter(bannerFilter);
    window.loadGachaTrackerHistory();
};

window.openGachaCharacterInInspector = async function(gameId, charName) {
    if (!charName || typeof window.inspectCharacter !== "function") return;
    let list = window.filteredRoster?.[gameId] || [];
    const targetLower = String(charName).toLowerCase();
    let match = Array.isArray(list)
        ? list.find(c => String(c?.name || "").toLowerCase() === targetLower)
        : null;
    if (!match) {
        try {
            const res = await fetch(`/api/roster/${encodeURIComponent(gameId)}`);
            if (res.ok) {
                const roster = await res.json();
                if (Array.isArray(roster)) {
                    match = roster.find(c => String(c?.name || "").toLowerCase() === targetLower) || null;
                }
            }
        } catch (_) {}
    }
    if (match) {
        window.inspectCharacter(gameId, match);
    } else if (typeof window.showToast === "function") {
        window.showToast(_isEn() ? `${charName} is not in your synced roster.` : `${charName} não está no seu roster sincronizado.`, "info");
    }
};

/**
 * Consulta paginada SQLite via GET /api/gacha/tracker/{game_id}/pulls (Lista & Grade).
 */
window.loadGachaTrackerHistory = async function() {
    if (_trackerHistoryController) _trackerHistoryController.abort();
    _trackerHistoryController = new AbortController();
    const { signal } = _trackerHistoryController;
    const reqSeq = ++_trackerHistoryReqSeq;

    const gid = window.currentTrackerGame || "hsr";
    const container = document.getElementById("tracker-history-container");
    if (!container) return;

    const bannerFilter = document.getElementById("tracker-history-filter-banner")?.value || "all";
    const typeFilter = document.getElementById("tracker-history-filter-type")?.value || "all";
    const outcomeFilter = document.getElementById("tracker-history-filter-outcome")?.value || "all";
    const pityFilter = document.getElementById("tracker-history-filter-pity")?.value || "all";
    const sortVal = document.getElementById("tracker-history-sort")?.value || "newest";
    const qVal = (document.getElementById("tracker-history-search")?.value || "").trim();
    const rarities = Array.from(window.trackerRaritySet).sort().join(",");

    const params = new URLSearchParams({
        page: String(window.currentHistoryPage || 1),
        page_size: String(window.currentHistoryPageSize || 48),
        sort: sortVal,
    });
    if (window.currentTrackerUid) params.set("uid", window.currentTrackerUid);
    if (bannerFilter && bannerFilter !== "all") params.set("banner_category", bannerFilter);
    if (rarities) params.set("rarities", rarities);
    if (typeFilter && typeFilter !== "all") params.set("item_type", typeFilter);
    if (outcomeFilter && outcomeFilter !== "all") params.set("outcome", outcomeFilter);
    if (pityFilter && pityFilter !== "all") params.set("pity_band", pityFilter);
    if (qVal) params.set("q", qVal);

    try {
        const res = await fetch(`/api/gacha/tracker/${gid}/pulls?${params.toString()}`, { signal });
        if (!res.ok) throw new Error("Erro ao consultar pulls");
        const data = await res.json();
        if (signal.aborted || reqSeq !== _trackerHistoryReqSeq || window.currentTrackerGame !== gid) return;

        window.currentHistoryTotal = Number(data.total_pulls || 0);
        window.currentHistoryTotalPages = Math.max(1, Number(data.total_pages || 1));
        const pulls = data.pulls || [];

        const totalLabel = document.getElementById("tracker-history-total-label");
        if (totalLabel) {
            const startIdx = window.currentHistoryTotal ? ((data.page - 1) * data.page_size + 1) : 0;
            const endIdx = Math.min(window.currentHistoryTotal, data.page * data.page_size);
            totalLabel.textContent = _isEn()
                ? `Showing ${startIdx}–${endIdx} of ${window.currentHistoryTotal.toLocaleString()}`
                : `Mostrando ${startIdx}–${endIdx} de ${window.currentHistoryTotal.toLocaleString()}`;
        }

        const pageInfo = document.getElementById("tracker-history-page-info");
        if (pageInfo) pageInfo.textContent = _isEn() ? `Page ${data.page} / ${window.currentHistoryTotalPages}` : `Página ${data.page} / ${window.currentHistoryTotalPages}`;
        const prevBtn = document.getElementById("tracker-history-prev-btn");
        const nextBtn = document.getElementById("tracker-history-next-btn");
        if (prevBtn) prevBtn.disabled = data.page <= 1;
        if (nextBtn) nextBtn.disabled = data.page >= window.currentHistoryTotalPages;
        _renderPageNumbers(data.page, window.currentHistoryTotalPages);

        if (!pulls.length) {
            container.innerHTML = `
                <div class="tracker-empty-box">
                    <i class="fa-solid fa-cloud-arrow-up" style="font-size: 28px; color: #38bdf8;"></i>
                    <h4>${_isEn() ? "No pulls found" : "Nenhum pull encontrado"}</h4>
                    <p>${_isEn() ? "Adjust filters or import your history in Import & Scripts." : "Ajuste os filtros ou importe seu histórico na sub-aba Importar & Scripts."}</p>
                    <sakuga-button class="sk-xs sk-accent-cyan" onclick="window.switchGachaTab && window.switchGachaTab('import')">
                        <i class="fa-solid fa-file-import"></i> ${_isEn() ? "Go to Import & Scripts" : "Abrir Importar & Scripts"}
                    </sakuga-button>
                </div>
            `;
            return;
        }

        if (window.trackerViewMode === "grid") {
            container.innerHTML = `<div class="tracker-pull-grid">${pulls.map(p => renderPullGridCardHtml(gid, p)).join("")}</div>`;
        } else {
            container.innerHTML = `
                <div class="tracker-table-scroll">
                    <table class="tracker-history-table">
                        <thead>
                            <tr>
                                <th style="text-align:center; width:46px;">#</th>
                                <th style="text-align:left;">${_isEn() ? "Date & Time" : "Data / Hora"}</th>
                                <th style="text-align:left;">${_isEn() ? "Item" : "Item"}</th>
                                <th style="text-align:left;">${_isEn() ? "Type / Banner" : "Tipo / Banner"}</th>
                                <th style="text-align:center;">Pity</th>
                                <th style="text-align:center;">${_isEn() ? "Result" : "Resultado"}</th>
                            </tr>
                        </thead>
                        <tbody>${pulls.map(p => renderHistoryRowHtml(gid, p)).join("")}</tbody>
                    </table>
                </div>
            `;
        }
    } catch (err) {
        if (err.name === "AbortError" || reqSeq !== _trackerHistoryReqSeq) return;
        console.error("Erro ao carregar pulls:", err);
        container.innerHTML = `<div class="tracker-error-box">${_isEn() ? "Failed to load pulls." : "Falha ao carregar pulls."}</div>`;
    }
};

function _renderPageNumbers(cur, total) {
    const host = document.getElementById("tracker-page-numbers");
    if (!host) return;
    if (total <= 1) {
        host.innerHTML = "";
        return;
    }
    const pages = new Set([1, total, cur - 1, cur, cur + 1]);
    const sorted = Array.from(pages).filter(p => p >= 1 && p <= total).sort((a, b) => a - b);
    let html = "";
    let last = 0;
    for (const p of sorted) {
        if (last && p - last > 1) html += `<span class="tracker-page-dots">…</span>`;
        html += `<sakuga-button class="sk-xs tracker-page-num-btn ${p === cur ? "active" : ""}" onclick="window.goToTrackerPage(${p})" variant="secondary">${p}</sakuga-button>`;
        last = p;
    }
    host.innerHTML = html;
}

function renderHistoryRowHtml(gid, pull) {
    const meta = _rarityMeta(pull.rarity);
    const pVal = Number(pull.pity || 1);
    const pityCls = pull.rarity === 5
        ? (pVal <= 30 ? "pity-tier-early" : (pVal >= 74 ? "pity-tier-hard" : "pity-tier-mid"))
        : (pull.rarity === 4 ? "pity-purple" : "pity-blue");
    const typeLbl = pull.item_type === "bangboo" ? "Bangboo" : (pull.item_type === "weapon" ? (_isEn() ? "Weapon/Cone" : "Arma/Cone") : (_isEn() ? "Character" : "Personagem"));
    const fbSvg = _buildInlineSvgFallback(pull.item_type, pull.rarity);
    const imgSrc = pull.icon_url || fbSvg;
    const isChar = pull.item_type === "character";
    const clickAttr = isChar ? `onclick="window.openGachaCharacterInInspector('${gid}', ${jsArg(pull.name)})"` : "";
    return `
        <tr class="tracker-history-row ${isChar ? "is-clickable" : ""}" ${clickAttr}>
            <td class="tracker-history-cell" style="text-align:center; color:#9BA1AE; font-variant-numeric:tabular-nums;">${pull.pull_index || "—"}</td>
            <td class="tracker-history-cell" style="white-space:nowrap; font-size:11px; color:#9BA1AE; font-variant-numeric:tabular-nums;">${escapeHtml(pull.time || "--")}</td>
            <td class="tracker-history-cell">
                <div class="tracker-row-item">
                    <div class="tracker-item-avatar-box ${meta.cls}">
                        <img src="${escapeHtml(imgSrc)}" alt="${escapeHtml(gameName(pull.name))}" width="30" height="30" loading="lazy" decoding="async" onerror="this.onerror=null; this.src='${fbSvg}'">
                    </div>
                    <div>
                        <strong style="color:${meta.color}; font-size:13px;">${escapeHtml(gameName(pull.name))}</strong>
                        <span class="tracker-row-stars" style="color:${meta.color};">${"★".repeat(pull.rarity || 3)}</span>
                    </div>
                </div>
            </td>
            <td class="tracker-history-cell">
                <span style="font-size:12px; color:#F2F4F8; font-weight:600;">${escapeHtml(typeLbl)}</span>
                <span style="font-size:11px; color:#9BA1AE; display:block;">${escapeHtml(_bannerShortLabel(pull.banner_category))}</span>
            </td>
            <td class="tracker-history-cell" style="text-align:center;">
                <span class="tracker-pity-tag ${pityCls}">P${escapeHtml(pVal)}</span>
            </td>
            <td class="tracker-history-cell" style="text-align:center;">${_outcomeBadgeHtml(pull.outcome)}</td>
        </tr>
    `;
}

function renderPullGridCardHtml(gid, pull) {
    const meta = _rarityMeta(pull.rarity);
    const pVal = Number(pull.pity || 1);
    const pityCls = pull.rarity === 5
        ? (pVal <= 30 ? "pity-tier-early" : (pVal >= 74 ? "pity-tier-hard" : "pity-tier-mid"))
        : (pull.rarity === 4 ? "pity-purple" : "pity-blue");
    const fbSvg = _buildInlineSvgFallback(pull.item_type, pull.rarity);
    const artSrc = pull.splash_url || pull.icon_url || fbSvg;
    const isChar = pull.item_type === "character";
    const clickAttr = isChar ? `onclick="window.openGachaCharacterInInspector('${gid}', ${jsArg(pull.name)})"` : "";
    const dateShort = String(pull.time || "").split(" ")[0];
    return `
        <article class="tracker-pull-card ${meta.cls} ${isChar ? "is-clickable" : ""}" ${clickAttr} title="${escapeHtml(gameName(pull.name))} · Pity ${escapeHtml(pVal)}">
            <div class="tracker-pull-card-art">
                <img src="${escapeHtml(artSrc)}" alt="${escapeHtml(gameName(pull.name))}" loading="lazy" decoding="async" onerror="this.onerror=null; this.src='${escapeHtml(pull.icon_url || fbSvg)}'">
                <span class="tracker-pull-card-pity tracker-pity-tag ${pityCls}">P${escapeHtml(pVal)}</span>
                ${pull.outcome && pull.outcome !== "none" ? `<div class="tracker-pull-card-outcome">${_outcomeBadgeHtml(pull.outcome)}</div>` : ""}
            </div>
            <div class="tracker-pull-card-foot">
                <strong class="tracker-pull-card-name" style="color:${meta.color};">${escapeHtml(gameName(pull.name))}</strong>
                <div class="tracker-pull-card-meta">
                    <span>${escapeHtml(meta.label)} · ${escapeHtml(_bannerShortLabel(pull.banner_category))}</span>
                    <span>${escapeHtml(dateShort)}</span>
                </div>
            </div>
        </article>
    `;
}

// ==========================================================================
// SUB-ABA 2: IMPORTAR & SCRIPTS (URL SYNC, AUTO-DETECT, POWERSHELL, DROPZONE)
// ==========================================================================

window.initGachaImportHub = function() {
    const isLocal = _isLocalhostClient();
    const detectBtn = document.getElementById("btn-detect-local-url");
    const detectNote = document.getElementById("gacha-local-detect-note");
    if (detectBtn) detectBtn.style.display = isLocal ? "" : "none";
    if (detectNote) detectNote.style.display = isLocal ? "" : "none";

    window.renderActiveGachaScript();

    const dz = document.getElementById("gacha-import-dropzone");
    if (dz && !dz.dataset.dndBound) {
        dz.dataset.dndBound = "true";
        dz.addEventListener("dragover", e => {
            e.preventDefault();
            dz.classList.add("is-dragover");
        });
        dz.addEventListener("dragleave", () => dz.classList.remove("is-dragover"));
        dz.addEventListener("drop", e => {
            e.preventDefault();
            dz.classList.remove("is-dragover");
            const file = e.dataTransfer?.files?.[0];
            if (file) window.previewGachaImportFile(file);
        });
    }
};

window.toggleSyncUrlVisibility = function() {
    const inp = document.getElementById("gacha-sync-url-input");
    if (!inp) return;
    inp.type = inp.type === "password" ? "text" : "password";
};

window.setScriptPlatform = function(plat) {
    window._gachaScriptPlatform = plat || "windows";
    document.querySelectorAll(".gacha-plat-btn").forEach(b => {
        b.classList.toggle("active", b.dataset.platform === window._gachaScriptPlatform);
    });
    window.renderActiveGachaScript();
};

window.setScriptRegion = function(reg) {
    window._gachaScriptRegion = reg === "cn" ? "cn" : "global";
    document.querySelectorAll(".gacha-reg-btn").forEach(b => {
        b.classList.toggle("active", b.dataset.region === window._gachaScriptRegion);
    });
    window.renderActiveGachaScript();
};

window.renderActiveGachaScript = function() {
    const box = document.getElementById("gacha-script-code-box");
    if (!box) return;
    const gid = window.currentTrackerGame || "hsr";
    const plat = window._gachaScriptPlatform || "windows";
    const reg = window._gachaScriptRegion || "global";

    if (plat === "windows") {
        const logPathMap = {
            genshin: reg === "cn" ? "$env:USERPROFILE\\AppData\\LocalLow\\miHoYo\\原神\\output_log.txt" : "$env:USERPROFILE\\AppData\\LocalLow\\miHoYo\\Genshin Impact\\output_log.txt",
            hsr: reg === "cn" ? "$env:USERPROFILE\\AppData\\LocalLow\\miHoYo\\崩坏：星穹铁道\\Player.log" : "$env:USERPROFILE\\AppData\\LocalLow\\Cognosphere\\Star Rail\\Player.log",
            zzz: reg === "cn" ? "$env:USERPROFILE\\AppData\\LocalLow\\miHoYo\\绝区零\\Player.log" : "$env:USERPROFILE\\AppData\\LocalLow\\miHoYo\\ZenlessZoneZero\\Player.log",
        };
        const dataRe = {
            genshin: "([A-Z]:[\\\\/].*?GenshinImpact_Data|[A-Z]:[\\\\/].*?YuanShen_Data)",
            hsr: "([A-Z]:[\\\\/].*?StarRail_Data)",
            zzz: "([A-Z]:[\\\\/].*?ZenlessZoneZero_Data)",
        }[gid] || "([A-Z]:[\\\\/].*?_Data)";
        box.textContent = [
            `# Cabeça de Droid — Extração somente leitura (${gid.toUpperCase()} / ${reg.toUpperCase()})`,
            `$log = "${logPathMap[gid] || logPathMap.hsr}"`,
            `$txt = Get-Content $log -Raw -ErrorAction Stop`,
            `$dir = ([regex]::Match($txt, '${dataRe}')).Value`,
            `$cache = Get-ChildItem (Join-Path $dir 'webCaches\\*\\Cache\\Cache_Data\\data_2') | Sort-Object LastWriteTime -Desc | Select-Object -First 1`,
            `$fs = [IO.File]::Open($cache.FullName, 'Open', 'Read', 'ReadWrite, Delete')`,
            `$raw = (New-Object IO.StreamReader($fs, [Text.Encoding]::UTF8)).ReadToEnd(); $fs.Close()`,
            `$urls = [regex]::Matches($raw, 'https://[a-z0-9.-]+/(?:gacha_info|common/(?:[a-z0-9]+_)?gacha_record)/api/getGachaLog(?:V[0-9]+)?\\?[^\\s"''<>\\\\\\x00-\\x1f]+')`,
            `$url = $null; $best = -1`,
            `foreach ($m in $urls) { $ts = [long]('0' + [regex]::Match($m.Value, '[?&]timestamp=([0-9]+)').Groups[1].Value); if ($ts -ge $best) { $best = $ts; $url = $m.Value } }`,
            `if ($url) { Set-Clipboard $url; Write-Host 'URL copiada! Cole no Cabeça de Droid.' -ForegroundColor Green } else { Write-Host 'Abra o histórico no jogo e tente de novo.' -ForegroundColor Yellow }`,
        ].join("\n");
    } else if (plat === "linux") {
        const subDir = { genshin: "GenshinImpact_Data", hsr: "StarRail_Data", zzz: "ZenlessZoneZero_Data" }[gid] || "StarRail_Data";
        box.textContent = [
            `# Linux / Proton — Extração somente leitura (${gid.toUpperCase()})`,
            `CACHE=$(find "$HOME" -path "*/${subDir}/webCaches/*/Cache/Cache_Data/data_2" -printf '%T@ %p\\n' 2>/dev/null | sort -rn | head -n 1 | cut -d' ' -f2-)`,
            `TMP=$(mktemp) && cp "$CACHE" "$TMP"`,
            `grep -aoE 'https://[a-z0-9.-]+/(gacha_info|common/([a-z0-9]+_)?gacha_record)/api/getGachaLog(V[0-9]+)?\\?[^[:space:]"\\x27<>\\\\]+' "$TMP" | tail -n 1`,
            `rm -f "$TMP"`,
        ].join("\n");
    } else {
        box.textContent = _isEn()
            ? `# Android / iOS (${gid.toUpperCase()})\n1. Export your history from Paimon.moe, StarDB, or RNG.moe as JSON (UIGF v4 / SRGF).\n2. Transfer the .json file to this device.\n3. Drop it in the Import File box below — duplicates are ignored automatically.`
            : `# Android / iOS (${gid.toUpperCase()})\n1. Exporte seu histórico pelo Paimon.moe, StarDB ou RNG.moe em JSON (UIGF v4 / SRGF).\n2. Envie o arquivo .json para este dispositivo.\n3. Solte-o no bloco Importar Arquivo abaixo — duplicados são ignorados automaticamente.`;
    }
};

window.copyActiveGachaScript = async function() {
    const text = document.getElementById("gacha-script-code-box")?.textContent || "";
    if (!text) return;
    try {
        await navigator.clipboard.writeText(text);
        window.showToast?.(_isEn() ? "Script copied." : "Script copiado.", "success");
    } catch (_) {
        window.showToast?.(_isEn() ? "Select and copy manually." : "Selecione e copie manualmente.", "info");
    }
};

function _startSyncStatusPolling(gid) {
    if (window._gachaSyncPollTimer) clearInterval(window._gachaSyncPollTimer);
    const box = document.getElementById("gacha-sync-progress-box");
    const txt = document.getElementById("gacha-sync-progress-text");
    const pctEl = document.getElementById("gacha-sync-progress-pct");
    const fill = document.getElementById("gacha-sync-progress-fill");
    if (box) box.style.display = "";

    const poll = async () => {
        try {
            const res = await fetch(`/api/gacha/tracker/${gid}/sync-status`);
            if (!res.ok) return;
            const st = await res.json();
            const pct = Math.round((Number(st.progress || 0)) * 100);
            if (txt) txt.textContent = st.message || st.status || "";
            if (pctEl) pctEl.textContent = `${pct}%`;
            if (fill) {
                fill.style.transform = `scaleX(${(pct / 100).toFixed(3)})`;
                fill.style.background = st.status === "error" ? "#EF4444" : (st.status === "done" ? "#22C55E" : "#38BDF8");
            }
            if (!st.running) {
                clearInterval(window._gachaSyncPollTimer);
                window._gachaSyncPollTimer = null;
                if (st.status === "done") {
                    window.showToast?.(st.message || "Sync concluído.", "success");
                    window.loadGachaTracker(gid);
                } else if (st.status === "error" || st.status === "not_found") {
                    window.showToast?.(st.error || st.message || "Erro no sync.", "error");
                }
            }
        } catch (_) {}
    };
    poll();
    window._gachaSyncPollTimer = setInterval(poll, 750);
}

window.startGachaUrlSync = async function() {
    const inp = document.getElementById("gacha-sync-url-input");
    const url = (inp?.value || "").trim();
    if (!url) {
        window.showToast?.(_isEn() ? "Paste the official getGachaLog URL." : "Cole a URL oficial de getGachaLog.", "warning");
        return;
    }
    const gid = window.currentTrackerGame || "hsr";
    const incEl = document.getElementById("gacha-sync-incremental-chk");
    const incremental = incEl ? Boolean(incEl.checked) : true;
    try {
        const res = await fetch(`/api/gacha/tracker/${gid}/sync-url`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ url, incremental }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "URL rejeitada");
        if (inp) inp.value = "";
        _startSyncStatusPolling(gid);
    } catch (err) {
        window.showToast?.(err.message || "Falha ao iniciar sync.", "error");
    }
};

window.detectLocalGachaUrl = async function() {
    const gid = window.currentTrackerGame || "hsr";
    const incEl = document.getElementById("gacha-sync-incremental-chk");
    const incremental = incEl ? Boolean(incEl.checked) : true;
    try {
        const res = await fetch(`/api/gacha/tracker/${gid}/detect-local-url?incremental=${incremental}`, { method: "POST" });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Falha na auto-detecção");
        if (data.status === "not_found" || data.status === "error") {
            window.showToast?.(data.error || data.message, "warning");
            return;
        }
        _startSyncStatusPolling(gid);
    } catch (err) {
        window.showToast?.(err.message || "Falha na auto-detecção.", "error");
    }
};

window.handleGachaLogFileImport = async function(inputEl) {
    const file = inputEl?.files?.[0];
    if (!file) return;
    await window.previewGachaImportFile(file);
    inputEl.value = "";
};

window.previewGachaImportFile = async function(file) {
    try {
        const text = await file.text();
        const isCsv = file.name.toLowerCase().endsWith(".csv");
        let count = 0;
        let fmt = "CSV";
        let payload = null;
        let extraNote = "";
        const activeGid = (window.currentTrackerGame || window.activeGlobalGame || "hsr").toLowerCase();
        if (isCsv) {
            count = Math.max(0, text.trim().split(/\r?\n/).length - 1);
            payload = { csv_text: text };
        } else {
            const parsed = JSON.parse(text);
            payload = { raw_data: parsed };
            if (parsed.hk4e || parsed.hkrpg || parsed.nap) {
                fmt = "UIGF v4";
                const keyMap = { hk4e: "genshin", hkrpg: "hsr", nap: "zzz" };
                const foundParts = [];
                let activeCount = 0;
                ["hk4e", "hkrpg", "nap"].forEach(k => {
                    if (!(k in parsed)) return;
                    const arr = Array.isArray(parsed[k]) ? parsed[k] : (parsed[k] ? [parsed[k]] : []);
                    let gCount = 0;
                    arr.forEach(a => { gCount += (a?.list || a?.pulls || []).length; });
                    count += gCount;
                    foundParts.push(`${keyMap[k].toUpperCase()}: ${gCount.toLocaleString()}`);
                    if (keyMap[k] === activeGid) activeCount = gCount;
                });
                extraNote = foundParts.join(" | ");
                if (activeCount === 0) {
                    extraNote += _isEn()
                        ? ` — ⚠️ No entries for ${activeGid.toUpperCase()}!`
                        : ` — ⚠️ Sem registros para ${activeGid.toUpperCase()}!`;
                }
            } else if (parsed.info?.srgf_version) {
                fmt = "SRGF v1";
                count = (parsed.list || []).length;
            } else if (Object.keys(parsed).some(k => k.startsWith("wish-counter-"))) {
                fmt = "Paimon.moe";
                Object.keys(parsed).filter(k => k.startsWith("wish-counter-")).forEach(k => {
                    const blk = parsed[k];
                    count += Array.isArray(blk) ? blk.length : (blk?.pulls?.length || 0);
                });
            } else if (parsed.warps) {
                fmt = "StarDB / SRS";
                count = parsed.warps.length;
            } else if (parsed.signals || parsed.profiles) {
                fmt = "RNG.moe";
                count = Array.isArray(parsed.signals) ? parsed.signals.length : Object.keys(parsed.profiles || {}).length;
            } else if (Array.isArray(parsed.list)) {
                fmt = "UIGF";
                count = parsed.list.length;
            } else if (Array.isArray(parsed)) {
                fmt = "JSON List";
                count = parsed.length;
            }
        }
        window._pendingGachaImport = { filename: file.name, fmt, count, payload, isMulti: fmt === "UIGF v4" };
        const box = document.getElementById("gacha-import-preview-box");
        const info = document.getElementById("gacha-import-preview-info");
        if (info) {
            info.innerHTML = `<strong>${escapeHtml(file.name)}</strong> · <span>${escapeHtml(fmt)}</span> · <span>${count.toLocaleString()} ${_isEn() ? "entries" : "registros"}</span>${extraNote ? `<div class="ga-muted" style="margin-top:4px;">${escapeHtml(extraNote)}</div>` : ""}`;
        }
        if (box) box.style.display = "";
    } catch (err) {
        window.showToast?.((_isEn() ? "Invalid file: " : "Arquivo inválido: ") + err.message, "error");
    }
};

window.cancelPendingGachaImport = function() {
    window._pendingGachaImport = null;
    const box = document.getElementById("gacha-import-preview-box");
    if (box) box.style.display = "none";
};

window.confirmPendingGachaImport = async function() {
    const pend = window._pendingGachaImport;
    if (!pend) return;
    const gid = (window.currentTrackerGame || window.activeGlobalGame || "hsr").toLowerCase();
    const endpoint = `/api/gacha/tracker/import/${encodeURIComponent(gid)}`;
    try {
        const res = await fetch(endpoint, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(pend.payload),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Falha ao importar");
        window.showToast?.(data.message || "Importado.", "success");
        window.cancelPendingGachaImport();
        window.currentTrackerUid = data.uid || null;
        window.currentHistoryPage = 1;
        window._lastGachaSummaryData = null;
    window._lastGachaCollectionData = null;
        if (window._gachaAnalyticsState) {
            window._gachaAnalyticsState.lastAnalytics = null;
            window._gachaAnalyticsState.lastCross = null;
        }
        window.loadGachaTracker(gid);
        window.switchGachaTab?.("tracker");
    } catch (err) {
        window.showToast?.("Erro na importação: " + err.message, "error");
    }
};

window.exportGachaLogFormat = async function(fmt = "uigf4") {
    const gid = window.currentTrackerGame || "hsr";
    const qs = new URLSearchParams({ format: fmt });
    if (window.currentTrackerUid) qs.set("uid", window.currentTrackerUid);
    try {
        const res = await fetch(`/api/gacha/tracker/export/${gid}?${qs.toString()}`);
        if (!res.ok) throw new Error("Falha ao exportar");
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `gacha_${gid}_${fmt}.${fmt === "csv" ? "csv" : "json"}`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
        window.showToast?.(_isEn() ? "Backup exported." : "Backup exportado.", "success");
    } catch (err) {
        window.showToast?.("Erro ao exportar: " + err.message, "error");
    }
};

window.exportGachaLogUIGF = () => window.exportGachaLogFormat("uigf4");

window.clearGachaLogHistory = async function() {
    const gid = window.currentTrackerGame || "hsr";
    const bannerCat = document.getElementById("gacha-delete-banner-select")?.value || "all";
    const confirmFn = window.showSakugaConfirm
        ? (msg, title) => window.showSakugaConfirm(msg, title)
        : async msg => window.confirm(msg);
    const label = bannerCat === "all" ? gid.toUpperCase() : `${gid.toUpperCase()} (${bannerCat})`;
    if (!(await confirmFn(_isEn() ? `Clear pull history for ${label}?` : `Apagar histórico de ${label}?`, _isEn() ? "Confirm Clear" : "Confirmar Exclusão"))) return;
    if (!(await confirmFn(_isEn() ? "This action cannot be undone. Proceed?" : "Ação irreversível. Confirmar mesmo assim?", _isEn() ? "Final Confirmation" : "Confirmação Final"))) return;

    const qs = new URLSearchParams();
    if (window.currentTrackerUid) qs.set("uid", window.currentTrackerUid);
    if (bannerCat !== "all") qs.set("banner_category", bannerCat);
    try {
        const res = await fetch(`/api/gacha/tracker/${gid}?${qs.toString()}`, { method: "DELETE" });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Falha ao limpar");
        window.showToast?.(data.message || "Histórico limpo.", "success");
        window.loadGachaTracker(gid);
    } catch (err) {
        window.showToast?.("Erro: " + err.message, "error");
    }
};

// ==========================================================================
// SUB-ABA 3: COLEÇÃO DE DROPS (5★ / 4★ / 3★ / BANGBOOS)
// ==========================================================================

let _collectionSearchTimer = null;

window.debouncedCollectionSearch = function() {
    clearTimeout(_collectionSearchTimer);
    _collectionSearchTimer = setTimeout(() => window.loadGachaCollection(), 280);
};

window.toggleCollectionRarity = function(rarity) {
    const r = Number(rarity);
    if (window.collectionRaritySet.has(r) && window.collectionRaritySet.size > 1) {
        window.collectionRaritySet.delete(r);
    } else {
        window.collectionRaritySet.add(r);
    }
    document.querySelectorAll("#collection-rarity-toggles .col-rar-btn").forEach(btn => {
        btn.classList.toggle("active", window.collectionRaritySet.has(Number(btn.dataset.rarity)));
    });
    window.loadGachaCollection();
};

window.loadGachaCollection = async function(gameId) {
    if (_trackerCollectionController) _trackerCollectionController.abort();
    _trackerCollectionController = new AbortController();
    const { signal } = _trackerCollectionController;
    const reqSeq = ++_trackerCollectionReqSeq;

    const gid = gameId || window.currentTrackerGame || "hsr";
    const grid = document.getElementById("gacha-collection-grid");
    const summaryLbl = document.getElementById("gacha-collection-summary-lbl");
    if (!grid) return;

    const params = new URLSearchParams();
    if (window.currentTrackerUid) params.set("uid", window.currentTrackerUid);
    const rars = Array.from(window.collectionRaritySet).sort().join(",");
    if (rars) params.set("rarities", rars);
    const tVal = document.getElementById("collection-filter-type")?.value || "all";
    if (tVal !== "all") params.set("item_type", tVal);
    const qVal = (document.getElementById("collection-search-input")?.value || "").trim();
    if (qVal) params.set("q", qVal);

    try {
        const res = await fetch(`/api/gacha/tracker/${gid}/collection?${params.toString()}`, { signal });
        if (!res.ok) throw new Error("Falha ao carregar coleção");
        const data = await res.json();
        if (signal.aborted || reqSeq !== _trackerCollectionReqSeq || window.currentTrackerGame !== gid) return;
        window._lastGachaCollectionData = {
            gameId: gid,
            data,
            uid: window.currentTrackerUid || "",
            rarities: rars,
            item_type: tVal,
            q: qVal,
        };
        if (summaryLbl) {
            summaryLbl.textContent = _isEn()
                ? `${data.unique_characters} unique characters · ${data.unique_weapons} weapons/cones · ${data.unique_bangboos} bangboos`
                : `${data.unique_characters} personagens únicos · ${data.unique_weapons} armas/cones/motores${data.unique_bangboos ? ` · ${data.unique_bangboos} bangboos` : ""}`;
        }
        const items = data.items || [];
        if (!items.length) {
            grid.innerHTML = `<div class="tracker-empty-box" style="grid-column:1/-1;">${_isEn() ? "No items in collection." : "Nenhum item na coleção com esses filtros."}</div>`;
            return;
        }
        grid.innerHTML = items.map(it => {
            const meta = _rarityMeta(it.rarity);
            const fbSvg = _buildInlineSvgFallback(it.item_type, it.rarity);
            const imgSrc = it.splash_url || it.icon_url || fbSvg;
            return `
                <article class="tracker-pull-card ${meta.cls}">
                    <div class="tracker-pull-card-art">
                        <img src="${escapeHtml(imgSrc)}" alt="${escapeHtml(gameName(it.item_name))}" loading="lazy" decoding="async" onerror="this.onerror=null; this.src='${escapeHtml(it.icon_url || fbSvg)}'">
                        <span class="gacha-col-count-badge">${escapeHtml(it.rank_label)}</span>
                    </div>
                    <div class="tracker-pull-card-foot">
                        <strong class="tracker-pull-card-name" style="color:${meta.color};">${escapeHtml(gameName(it.item_name))}</strong>
                        <div class="tracker-pull-card-meta">
                            <span>${escapeHtml(meta.label)}</span>
                            <span>×${it.count}</span>
                        </div>
                    </div>
                </article>
            `;
        }).join("");
    } catch (err) {
        if (err.name === "AbortError" || reqSeq !== _trackerCollectionReqSeq) return;
        console.error("Erro ao carregar coleção:", err);
        grid.innerHTML = `<div class="tracker-error-box" style="grid-column:1/-1;">${_isEn() ? "Failed to load collection." : "Falha ao carregar coleção."}</div>`;
    }
};

window.addEventListener("app:languageChanged", () => {
    updateBannerFilterOptions(window.currentTrackerGame || "hsr");
    if (document.getElementById("gacha-view-import")?.classList.contains("active")) {
        window.renderActiveGachaScript?.();
    }
    const tabGacha = document.getElementById("tab-gacha");
    const trackerView = document.getElementById("gacha-view-tracker");
    if (tabGacha?.classList.contains("active") && trackerView?.classList.contains("active")) {
        window.loadGachaTracker(window.currentTrackerGame || "hsr");
    }
    if (tabGacha?.classList.contains("active") && document.getElementById("gacha-view-collection")?.classList.contains("active")) {
        window.loadGachaCollection(window.currentTrackerGame || "hsr");
    }
});

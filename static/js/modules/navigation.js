// ==========================================================================
// Módulo: navigation.js
// HUD Superior Unificado, Jogo Global, Sub-abas & Sistema de Animações
// Cabeça de Droid - Vanilla ES6 Module
// ==========================================================================

const VALID_GAMES = ["zzz", "genshin", "hsr"];
const GAME_BADGE_LABELS = { zzz: "ZZZ", genshin: "GENSHIN", hsr: "HSR" };
const HUD_TAB_ORDER = {
    home: 0,
    characters: 1,
    endgame: 2,
    gacha: 3,
    "farm-gear": 4,
    "tier-history": 5,
    codes: 6,
    config: 7,
    help: 8,
};
const CHAR_SUBVIEW_ORDER = { gallery: 0, charts: 1, teamcard: 2, endgame: 3 };
const FARM_GEAR_SUB_ORDER = { farm: 0, finder: 1, craft: 2, luck: 3 };
const TIER_HIST_SUB_ORDER = { tierlist: 0, gaps: 1, history: 2 };

window.activeGlobalGame = (() => {
    const saved = localStorage.getItem("active_game");
    return VALID_GAMES.includes(saved) ? saved : "hsr";
})();
window.activeHudTab = "home";
window.activeFarmGearSub = "farm";
window.activeTierHistorySub = "tierlist";

// ==========================================================================
// CONTROLE DE ANIMAÇÕES & PREFERÊNCIA DE MOVIMENTO (FULL / REDUCED)
// ==========================================================================
function getUiMotion() {
    const saved = localStorage.getItem("ui_motion");
    if (saved === "full" || saved === "reduced") return saved;
    const prefersReduced = typeof window.matchMedia === "function"
        && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    return prefersReduced ? "reduced" : "full";
}

function isFullMotion() {
    const docMotion = document.documentElement.getAttribute("data-motion");
    if (docMotion === "reduced") return false;
    if (docMotion === "full") {
        const prefersReduced = typeof window.matchMedia === "function"
            && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        return !prefersReduced;
    }
    return getUiMotion() === "full";
}

function setUiMotion(mode, persist = true) {
    const normalized = mode === "reduced" ? "reduced" : "full";
    if (persist) {
        localStorage.setItem("ui_motion", normalized);
    }
    document.documentElement.setAttribute("data-motion", normalized);
    const radio = document.getElementById("cfg-ui-motion");
    if (radio && radio.value !== normalized) {
        radio.value = normalized;
    }
    if (window.SakugaFX) {
        try {
            window.SakugaFX.calm = normalized === "reduced";
        } catch (_) {}
    }
}

function setupUiMotionPreference() {
    const initial = getUiMotion();
    setUiMotion(initial, false);
    const radio = document.getElementById("cfg-ui-motion");
    if (radio && !radio.dataset.bound) {
        radio.dataset.bound = "true";
        radio.addEventListener("change", (e) => {
            const nextVal = e?.detail?.value || radio.value || "full";
            setUiMotion(nextVal, true);
        });
    }
}

function runWithViewTransition(fn, animate = true) {
    if (animate && isFullMotion() && typeof document.startViewTransition === "function") {
        try {
            document.startViewTransition(() => fn());
            return;
        } catch (_) {}
    }
    fn();
}

function triggerGameWipe(nextGame = window.activeGlobalGame, onMidpoint = null) {
    if (window.UiMotion && typeof window.UiMotion.runGameWipe === "function") {
        window.UiMotion.runGameWipe(nextGame, onMidpoint);
        return;
    }
    if (typeof onMidpoint === "function") onMidpoint();
}

// ==========================================================================
// CONTROLE DO MENU MOBILE DRAWER & POPOVERS DE SYNC
// ==========================================================================
function closeMobileHudDrawer() {
    const drawer = document.getElementById("hud-mobile-drawer");
    const overlay = document.getElementById("sidebar-overlay");
    if (drawer) drawer.classList.remove("open");
    if (overlay) overlay.classList.remove("active");
}

function setupSidebarToggle() {
    const drawer = document.getElementById("hud-mobile-drawer");
    const sidebarOverlay = document.getElementById("sidebar-overlay");
    const mobileMenuBtn = document.getElementById("mobile-menu-btn");
    const sidebarCloseBtn = document.getElementById("sidebar-close-btn");

    function openMobileDrawer() {
        if (drawer) drawer.classList.add("open");
        if (sidebarOverlay) sidebarOverlay.classList.add("active");
    }

    if (mobileMenuBtn) mobileMenuBtn.addEventListener("click", openMobileDrawer);
    if (sidebarCloseBtn) sidebarCloseBtn.addEventListener("click", closeMobileHudDrawer);
    if (sidebarOverlay) sidebarOverlay.addEventListener("click", closeMobileHudDrawer);

    setupSyncScopePopovers();
    setupHomeQuickJumpCards();
    setupUiMotionPreference();
}

function setupSyncScopePopovers() {
    const positionPopover = (btn, pop) => {
        const rect = btn.getBoundingClientRect();
        const popW = pop.offsetWidth || 200;
        const popH = pop.offsetHeight || 120;
        const margin = 10;
        const gap = 6;
        let top = rect.bottom + gap;
        if (top + popH + margin > window.innerHeight) {
            top = rect.top - popH - gap;
        }
        top = Math.min(Math.max(margin, top), Math.max(margin, window.innerHeight - popH - margin));
        let left = rect.left;
        if (left + popW + margin > window.innerWidth) {
            left = window.innerWidth - popW - margin;
        }
        left = Math.max(margin, left);
        pop.style.left = `${Math.round(left)}px`;
        pop.style.top = `${Math.round(top)}px`;
    };

    const closeAllPopovers = () => {
        document.querySelectorAll(".sync-scope-popover.open").forEach(p => p.classList.remove("open"));
    };

    document.querySelectorAll(".sync-scope-toggle-btn").forEach(btn => {
        if (btn.dataset.bound === "true") return;
        btn.dataset.bound = "true";
        btn.addEventListener("click", (e) => {
            e.stopPropagation();
            const gameId = btn.getAttribute("data-game");
            const pop = document.getElementById(`sync-scope-popover-${gameId}`);
            if (!pop) return;
            const willOpen = !pop.classList.contains("open");
            closeAllPopovers();
            if (willOpen) {
                pop.classList.add("open");
                positionPopover(btn, pop);
            }
        });
    });

    if (!document.body.dataset.syncScopeDismissBound) {
        document.body.dataset.syncScopeDismissBound = "true";
        document.addEventListener("click", (e) => {
            if (!e.target.closest(".sync-scope-wrap")) {
                closeAllPopovers();
            }
        });
        document.addEventListener("keydown", (e) => {
            if (e.key === "Escape") {
                closeAllPopovers();
                closeMobileHudDrawer();
            }
        });
        window.addEventListener("resize", closeAllPopovers, { passive: true });
        window.addEventListener("scroll", closeAllPopovers, { capture: true, passive: true });
    }
}

function setupHomeQuickJumpCards() {
    document.querySelectorAll(".energy-box.is-clickable[data-game], .overview-card.game-card.is-clickable[data-game]").forEach(card => {
        if (card.dataset.jumpBound === "true") return;
        card.dataset.jumpBound = "true";
        card.addEventListener("click", () => {
            const gameId = card.getAttribute("data-game");
            if (!VALID_GAMES.includes(gameId)) return;
            setGlobalGame(gameId, { animate: true });
            navigateToHudTab("characters", { gameId, subview: "gallery" });
        });
    });
}

function closeInspector() {
    try {
        const inspector = document.getElementById("build-inspector");
        const overlay = document.getElementById("inspector-overlay");
        const wasOpen = Boolean(inspector?.classList.contains("open"));
        if (inspector) {
            inspector.classList.remove("open", "is-cut-in-next", "is-cut-in-prev");
            inspector.style.display = "";
        }
        if (overlay) {
            overlay.classList.remove("active");
            overlay.style.display = "";
        }
        if (wasOpen) {
            const origin = window._inspectorReturnFocus;
            window._inspectorReturnFocus = null;
            if (origin?.isConnected && origin.offsetParent) origin.focus({ preventScroll: true });
        }
    } catch (e) {}
}

// Cards clicáveis que não são <button>: Enter e Espaço equivalem ao clique.
const KEY_ACTIVATED_CARDS = ".char-card, .team-picker-item, .diff-card-clickable";
document.addEventListener("keydown", (e) => {
    if ((e.key !== "Enter" && e.key !== " ") || !e.target.matches?.(KEY_ACTIVATED_CARDS)) return;
    e.preventDefault();
    e.target.click();
});

// ==========================================================================
// SINCRONIZADOR DE SELECTORS INTERNOS DE JOGO (COMPATIBILIDADE)
// ==========================================================================
function syncHiddenSakugaGameTabs(tabsId, gameId) {
    const el = document.getElementById(tabsId);
    if (!el) return;
    const opts = Array.from(el.querySelectorAll("option"));
    const idx = opts.findIndex(o => o.value === gameId);
    if (idx >= 0 && el.selected !== idx) {
        el.selected = idx;
    }
}

function syncAllGameSelectorsTo(gameId) {
    syncHiddenSakugaGameTabs("farm-game-tabs", gameId);
    syncHiddenSakugaGameTabs("trash-game-tabs", gameId);
    syncHiddenSakugaGameTabs("luck-game-tabs", gameId);
    syncHiddenSakugaGameTabs("audit-game-tabs", gameId);
    syncHiddenSakugaGameTabs("gaps-game-tabs", gameId);
    syncHiddenSakugaGameTabs("history-game-tabs", gameId);
    syncHiddenSakugaGameTabs("codes-game-tabs", gameId);
    window.currentTrashGame = gameId;
    window.currentAuditGameId = gameId;
    window.currentGapsGame = gameId;
    window.currentGameIdHistory = gameId;
    if (typeof window.syncGachaGameFromHud === "function") {
        window.syncGachaGameFromHud(gameId, { force: true });
    } else {
        window.currentTrackerGame = gameId;
    }
}

// ==========================================================================
// ATIVAÇÃO DE DOM DE ABAS & SUB-ABAS
// ==========================================================================
function _setActiveTabPane(paneId) {
    document.querySelectorAll(".tab-pane").forEach(pane => {
        pane.classList.remove("active", "mode-endgame", "is-tab-enter-right", "is-tab-enter-left");
    });
    const targetPane = document.getElementById(paneId);
    if (targetPane) {
        targetPane.classList.add("active");
    }
    return targetPane;
}

function _syncSubbarInkBar(subbarId) {
    const subbar = document.getElementById(subbarId);
    if (!subbar) return;
    const tabsWrap = subbar.querySelector(".hud-subbar-tabs");
    const activeBtn = tabsWrap?.querySelector(".hud-subtab-btn.active");
    if (tabsWrap && window.UiMotion?.updateInkBar) {
        window.UiMotion.updateInkBar(tabsWrap, activeBtn);
        requestAnimationFrame(() => window.UiMotion?.updateInkBar(tabsWrap, activeBtn));
    }
}

function _setHudNavActive(hudTab) {
    window.activeHudTab = hudTab;
    document.querySelectorAll(".hud-nav-btn, .hud-sys-btn[data-hud-tab]").forEach(btn => {
        btn.classList.toggle("active", btn.getAttribute("data-hud-tab") === hudTab);
    });
    const fgSubbar = document.getElementById("farm-gear-subbar");
    const thSubbar = document.getElementById("tier-history-subbar");
    if (fgSubbar) fgSubbar.classList.toggle("active", hudTab === "farm-gear");
    if (thSubbar) thSubbar.classList.toggle("active", hudTab === "tier-history");
    const nav = document.getElementById("hud-main-nav");
    window.UiMotion?.revealActiveTab?.(nav, nav?.querySelector(".hud-nav-btn.active"));
}

function _syncLegacyNavBtn(tabName) {
    document.querySelectorAll(".nav-btn").forEach(b => {
        b.classList.toggle("active", b.getAttribute("data-tab") === tabName);
    });
}

function _updateSubbarGamePills(gameId) {
    const label = GAME_BADGE_LABELS[gameId] || gameId.toUpperCase();
    const fgPill = document.getElementById("farm-gear-game-pill");
    const thPill = document.getElementById("tier-history-game-pill");
    if (fgPill) fgPill.textContent = label;
    if (thPill) thPill.textContent = label;
}

function _loadGachaTabReady(subview = null) {
    const onGachaReady = () => {
        if (window.initGachaNavigation) window.initGachaNavigation();
        if (window.initGachaSimulator) window.initGachaSimulator();
        if (typeof window.syncGachaGameFromHud === "function") {
            window.syncGachaGameFromHud(window.activeGlobalGame);
        }
        if (subview && typeof window.switchGachaTab === "function") {
            window.switchGachaTab(subview);
        }
        const trackerView = document.getElementById("gacha-view-tracker");
        if (trackerView?.classList.contains("active") && typeof window.loadGachaTracker === "function") {
            trackerView.dataset.loadedOnce = "true";
            window.loadGachaTracker(window.currentTrackerGame || window.activeGlobalGame || "hsr");
        }
        const goalsView = document.getElementById("gacha-view-goals");
        if (goalsView?.closest(".gacha-subview.active")) {
            if (window._dirtyLangTabs?.gachaGoals) {
                window._dirtyLangTabs.gachaGoals = false;
                window.loadGachaGoals?.("all");
            } else if (document.querySelector(".gacha-goal-live-card")) {
                window.startGoalsLiveCountdown?.();
            }
        }
    };
    if (window.loadGachaModules) {
        window.loadGachaModules().then(onGachaReady).catch(err => {
            console.error("[NAV] Falha ao carregar módulos de Gacha:", err);
            if (typeof showToast === "function") {
                showToast(window.isEn ? "Failed to load Gacha module. Please reload." : "Falha ao carregar o módulo de Gacha. Tente recarregar.", "error");
            }
        });
    } else {
        onGachaReady();
    }
}

function _loadLuckSubtab(gameId) {
    syncHiddenSakugaGameTabs("luck-game-tabs", gameId);
    if (window.loadGachaModules) {
        window.loadGachaModules().then(() => {
            if (window._dirtyLangTabs?.luck) window._dirtyLangTabs.luck = false;
            if (typeof window.loadLuckDashboard === "function") {
                window.loadLuckDashboard(gameId);
            } else if (window.initLuckDashboard) {
                window.initLuckDashboard();
            }
        }).catch(err => {
            console.error("[NAV] Falha ao carregar módulo Luck:", err);
            if (typeof showToast === "function") {
                showToast(window.isEn ? "Failed to load Roll Efficiency module." : "Falha ao carregar o módulo Roll Efficiency.", "error");
            }
        });
    } else if (typeof window.loadLuckDashboard === "function") {
        if (window._dirtyLangTabs?.luck) window._dirtyLangTabs.luck = false;
        window.loadLuckDashboard(gameId);
    } else if (window.initLuckDashboard) {
        if (window._dirtyLangTabs?.luck) window._dirtyLangTabs.luck = false;
        window.initLuckDashboard();
    }
}

function switchFarmGearSubtab(sub, gameId = window.activeGlobalGame) {
    const cleanSub = ["farm", "finder", "craft", "luck"].includes(sub) ? sub : "farm";
    const prevOrder = FARM_GEAR_SUB_ORDER[window.activeFarmGearSub] ?? 0;
    const nextOrder = FARM_GEAR_SUB_ORDER[cleanSub] ?? 0;
    const dir = nextOrder >= prevOrder ? 1 : -1;

    window.activeFarmGearSub = cleanSub;
    document.querySelectorAll("[data-farm-gear-sub]").forEach(btn => {
        btn.classList.toggle("active", btn.getAttribute("data-farm-gear-sub") === cleanSub);
    });
    _setHudNavActive("farm-gear");
    _syncSubbarInkBar("farm-gear-subbar");

    if (cleanSub === "farm") {
        const pane = _setActiveTabPane("tab-farm");
        _syncLegacyNavBtn("farm");
        syncHiddenSakugaGameTabs("farm-game-tabs", gameId);
        if (window.loadFarmData) window.loadFarmData(gameId, "tab-farm-content-body");
        window.UiMotion?.animateSubview(pane, dir);
    } else if (cleanSub === "finder" || cleanSub === "craft") {
        _setActiveTabPane("tab-trash");
        _syncLegacyNavBtn("trash");
        syncHiddenSakugaGameTabs("trash-game-tabs", gameId);
        window.currentTrashGame = gameId;
        if (typeof window.switchTrashSubView === "function") {
            window.switchTrashSubView(cleanSub);
        }
        const subEl = document.getElementById(cleanSub === "craft" ? "trash-view-craft" : "trash-view-finder");
        window.UiMotion?.animateSubview(subEl, dir);
    } else if (cleanSub === "luck") {
        const pane = _setActiveTabPane("tab-luck");
        _syncLegacyNavBtn("luck");
        _loadLuckSubtab(gameId);
        window.UiMotion?.animateSubview(pane, dir);
    }
}

function switchTierHistorySubtab(sub, gameId = window.activeGlobalGame) {
    const cleanSub = ["tierlist", "gaps", "history"].includes(sub) ? sub : "tierlist";
    const prevOrder = TIER_HIST_SUB_ORDER[window.activeTierHistorySub] ?? 0;
    const nextOrder = TIER_HIST_SUB_ORDER[cleanSub] ?? 0;
    const dir = nextOrder >= prevOrder ? 1 : -1;

    window.activeTierHistorySub = cleanSub;
    document.querySelectorAll("[data-tier-history-sub]").forEach(btn => {
        btn.classList.toggle("active", btn.getAttribute("data-tier-history-sub") === cleanSub);
    });
    _setHudNavActive("tier-history");
    _syncSubbarInkBar("tier-history-subbar");

    if (cleanSub === "tierlist" || cleanSub === "gaps") {
        _setActiveTabPane("tab-audit");
        _syncLegacyNavBtn("audit");
        syncHiddenSakugaGameTabs("audit-game-tabs", gameId);
        syncHiddenSakugaGameTabs("gaps-game-tabs", gameId);
        window.currentAuditGameId = gameId;
        window.currentGapsGame = gameId;
        if (typeof window.switchAuditSubView === "function") {
            window.switchAuditSubView(cleanSub);
        }
        const subEl = document.getElementById(cleanSub === "gaps" ? "audit-view-gaps" : "audit-view-tierlist");
        window.UiMotion?.animateSubview(subEl, dir);
    } else if (cleanSub === "history") {
        const pane = _setActiveTabPane("tab-history");
        _syncLegacyNavBtn("history");
        syncHiddenSakugaGameTabs("history-game-tabs", gameId);
        window.currentGameIdHistory = gameId;
        if (window.loadAccountHistory) window.loadAccountHistory(gameId);
        window.UiMotion?.animateSubview(pane, dir);
    }
}

function _activateCharactersTab(gameId, subview = "gallery") {
    const pane = _setActiveTabPane(`tab-${gameId}`);
    if (pane) {
        const banner = pane.querySelector(".game-banner");
        if (banner) banner.setAttribute("data-stage-num", "02");
    }
    _syncLegacyNavBtn(gameId);
    _setHudNavActive("characters");
    if (window._flushDirtyRosterLang) {
        window._flushDirtyRosterLang(gameId);
    }
    const targetSubview = ["gallery", "charts", "teamcard"].includes(subview) ? subview : "gallery";
    activateGameSubview(gameId, targetSubview);
    return pane;
}

function _activateEndgameTab(gameId) {
    const pane = _setActiveTabPane(`tab-${gameId}`);
    if (pane) {
        pane.classList.add("mode-endgame");
        const banner = pane.querySelector(".game-banner");
        if (banner) banner.setAttribute("data-stage-num", "03");
    }
    _syncLegacyNavBtn(gameId);
    _setHudNavActive("endgame");
    activateGameSubview(gameId, "endgame");
    if (window.cachedEndgameData?.[gameId] && typeof window.renderEndgame === "function") {
        window.renderEndgame(gameId, window.cachedEndgameData[gameId]);
    } else if (typeof window.loadEndgame === "function") {
        window.loadEndgame(gameId);
    }
    return pane;
}

function navigateToHudTab(hudTab, opts = {}) {
    const gameId = VALID_GAMES.includes(opts.gameId) ? opts.gameId : window.activeGlobalGame;
    const shouldAnimate = opts.animate !== false;
    const prevTab = window.activeHudTab || "home";
    const oldIdx = HUD_TAB_ORDER[prevTab] ?? 0;
    const newIdx = HUD_TAB_ORDER[hudTab] ?? 0;
    const direction = newIdx >= oldIdx ? 1 : -1;

    const applyNav = () => {
        if (hudTab !== "gacha" && window.stopGoalsLiveCountdown) {
            window.stopGoalsLiveCountdown();
        }
        if (!opts.keepInspector) {
            closeInspector();
        }
        closeMobileHudDrawer();

        if (prevTab !== hudTab) _resetMainScroll();
        let activePane = null;
        if (hudTab === "home") {
            activePane = _setActiveTabPane("tab-home");
            _syncLegacyNavBtn("home");
            _setHudNavActive("home");
            if (window.loadDailyFarmOrder) window.loadDailyFarmOrder(window.currentFarmOrderGame || gameId || "genshin");
            if (window.loadAccountsManagement) window.loadAccountsManagement();
            if (window._dirtyLangTabs?.homeBriefing && typeof window.loadMorningBriefing === "function") {
                window._dirtyLangTabs.homeBriefing = false;
                window.loadMorningBriefing();
            }
            if (window._dirtyLangTabs?.homeRadar && typeof window.loadHomeResetRadar === "function") {
                window._dirtyLangTabs.homeRadar = false;
                window.loadHomeResetRadar(true);
            }
        } else if (hudTab === "characters") {
            activePane = _activateCharactersTab(gameId, opts.subview || window.activeCharactersSub);
        } else if (hudTab === "endgame") {
            activePane = _activateEndgameTab(gameId);
        } else if (hudTab === "gacha") {
            activePane = _setActiveTabPane("tab-gacha");
            _syncLegacyNavBtn("gacha");
            _setHudNavActive("gacha");
            _loadGachaTabReady(opts.subview || null);
        } else if (hudTab === "farm-gear") {
            switchFarmGearSubtab(opts.subview || window.activeFarmGearSub || "farm", gameId);
            activePane = document.querySelector(".tab-pane.active");
        } else if (hudTab === "tier-history") {
            switchTierHistorySubtab(opts.subview || window.activeTierHistorySub || "tierlist", gameId);
            activePane = document.querySelector(".tab-pane.active");
        } else if (hudTab === "codes") {
            activePane = _setActiveTabPane("tab-codes");
            _syncLegacyNavBtn("codes");
            _setHudNavActive("codes");
            syncHiddenSakugaGameTabs("codes-game-tabs", gameId);
            if (window.loadPromoCodes) window.loadPromoCodes(gameId);
        } else if (hudTab === "config") {
            activePane = _setActiveTabPane("tab-config");
            _syncLegacyNavBtn("config");
            _setHudNavActive("config");
            if (window.loadAccountsManagement) window.loadAccountsManagement();
        } else if (hudTab === "help") {
            activePane = _setActiveTabPane("tab-help");
            _syncLegacyNavBtn("help");
            _setHudNavActive("help");
        }

        if (shouldAnimate && prevTab !== hudTab) {
            window.UiMotion?.animateTabTransition(activePane, direction, newIdx);
        } else {
            const shiftPx = (newIdx - 2) * -14;
            document.documentElement.style.setProperty("--bg-parallax-x", `${shiftPx}px`);
        }
    };

    runWithViewTransition(applyNav, shouldAnimate);
}

function _resetMainScroll() {
    const main = document.querySelector(".main-content");
    if (main) main.scrollTop = 0;
}

function setGlobalGame(gameId, opts = {}) {
    if (!VALID_GAMES.includes(gameId)) return;
    const prevGame = window.activeGlobalGame;
    const changed = prevGame !== gameId;

    window.activeGlobalGame = gameId;
    localStorage.setItem("active_game", gameId);

    const applyGameSwap = () => {
        document.documentElement.setAttribute("data-active-game", gameId);

        document.querySelectorAll(".hud-game-btn[data-global-game]").forEach(btn => {
            btn.classList.toggle("active", btn.getAttribute("data-global-game") === gameId);
        });
        _updateSubbarGamePills(gameId);
        syncAllGameSelectorsTo(gameId);

        if (opts.refreshActiveTab !== false && changed) {
            _resetMainScroll();
            const curTab = window.activeHudTab;
            if (curTab === "characters") {
                _activateCharactersTab(gameId, window.activeCharactersSub);
            } else if (curTab === "endgame") {
                const sub = window.activeEndgameSubtab?.[prevGame];
                if (sub && window.activeEndgameSubtab) window.activeEndgameSubtab[gameId] = sub;
                _activateEndgameTab(gameId);
            } else if (curTab === "farm-gear") {
                switchFarmGearSubtab(window.activeFarmGearSub || "farm", gameId);
            } else if (curTab === "tier-history") {
                switchTierHistorySubtab(window.activeTierHistorySub || "tierlist", gameId);
            } else if (curTab === "codes") {
                if (window.loadPromoCodes) window.loadPromoCodes(gameId);
            } else if (curTab === "gacha") {
                if (typeof window.syncGachaGameFromHud !== "function") {
                    window.loadGachaModules?.()
                        .then(() => window.syncGachaGameFromHud?.(gameId, { force: true }))
                        .catch(() => {});
                }
            }
        }
    };

    if (changed && opts.animate !== false) {
        triggerGameWipe(gameId, applyGameSwap);
    } else {
        applyGameSwap();
    }
}

function navigateToLegacyTab(targetTab) {
    if (!targetTab) return;
    if (targetTab === "home") {
        navigateToHudTab("home");
    } else if (VALID_GAMES.includes(targetTab)) {
        setGlobalGame(targetTab, { animate: true, refreshActiveTab: false });
        navigateToHudTab("characters", { gameId: targetTab, subview: "gallery" });
    } else if (targetTab === "gacha") {
        navigateToHudTab("gacha");
    } else if (targetTab === "farm") {
        navigateToHudTab("farm-gear", { subview: "farm" });
    } else if (targetTab === "trash") {
        navigateToHudTab("farm-gear", { subview: "finder" });
    } else if (targetTab === "luck") {
        navigateToHudTab("farm-gear", { subview: "luck" });
    } else if (targetTab === "audit") {
        navigateToHudTab("tier-history", { subview: "tierlist" });
    } else if (targetTab === "gaps") {
        navigateToHudTab("tier-history", { subview: "gaps" });
    } else if (targetTab === "history") {
        navigateToHudTab("tier-history", { subview: "history" });
    } else if (targetTab === "codes" || targetTab === "config" || targetTab === "help") {
        navigateToHudTab(targetTab);
    }
}

// ==========================================================================
// GERENCIAMENTO DE ABAS (HUD + SUB-ABAS + LEGACY BRIDGE)
// ==========================================================================
function setupTabSwitching() {
    // 1. Seletor Global de Jogo no HUD
    document.querySelectorAll(".hud-game-btn[data-global-game]").forEach(btn => {
        if (btn.dataset.bound === "true") return;
        btn.dataset.bound = "true";
        btn.addEventListener("click", () => {
            const gameId = btn.getAttribute("data-global-game");
            if (gameId) setGlobalGame(gameId, { animate: true });
        });
    });

    // 2. 6 Abas Principais + Atalhos de Sistema no HUD
    document.querySelectorAll(".hud-nav-btn[data-hud-tab], .hud-sys-btn[data-hud-tab]").forEach(btn => {
        if (btn.dataset.bound === "true") return;
        btn.dataset.bound = "true";
        btn.addEventListener("click", () => {
            const hudTab = btn.getAttribute("data-hud-tab");
            if (hudTab) navigateToHudTab(hudTab);
        });
    });

    // 3. Sub-barras contextuais (05 Farm & Peças / 06 Tier List & Histórico)
    document.querySelectorAll("[data-farm-gear-sub]").forEach(btn => {
        if (btn.dataset.bound === "true") return;
        btn.dataset.bound = "true";
        btn.addEventListener("click", () => {
            const sub = btn.getAttribute("data-farm-gear-sub");
            if (sub) switchFarmGearSubtab(sub, window.activeGlobalGame);
        });
    });

    document.querySelectorAll("[data-tier-history-sub]").forEach(btn => {
        if (btn.dataset.bound === "true") return;
        btn.dataset.bound = "true";
        btn.addEventListener("click", () => {
            const sub = btn.getAttribute("data-tier-history-sub");
            if (sub) switchTierHistorySubtab(sub, window.activeGlobalGame);
        });
    });

    // 4. Bridge Legado (.nav-btn[data-tab])
    document.querySelectorAll(".nav-btn").forEach(btn => {
        if (btn.dataset.bound === "true") return;
        btn.dataset.bound = "true";
        btn.addEventListener("click", () => {
            const targetTab = btn.getAttribute("data-tab");
            if (targetTab) navigateToLegacyTab(targetTab);
        });
    });

    // Estado inicial sincronizado sem wipe
    setGlobalGame(window.activeGlobalGame, { animate: false, refreshActiveTab: false });
    _setHudNavActive("home");
}

// ==========================================================================
// CONTROLE DE SUB-NAVEGAÇÃO DAS ABAS DE JOGO (GALERIA / ENDGAME / STATS)
// ==========================================================================
function activateGameSubview(gameId, targetView) {
    if (!gameId || !targetView) return;
    const section = document.getElementById(`tab-${gameId}`);
    if (!section) return;

    // A barra acompanha a sub-aba mesmo quando a troca não veio de um clique nela
    const tabsEl = section.querySelector("sakuga-tabs.sk-game-subnav");
    const tabIdx = tabsEl ? [...tabsEl.querySelectorAll("option")].findIndex(o => o.value === targetView) : -1;
    if (tabIdx >= 0) {
        window.activeCharactersSub = targetView;
        if (tabsEl.selected !== tabIdx) tabsEl.selected = tabIdx;
    }

    const prevActive = section.querySelector(".game-subview.active");
    const prevId = prevActive?.id?.replace(`view-`, "")?.replace(`-${gameId}`, "") || "gallery";
    const dir = (CHAR_SUBVIEW_ORDER[targetView] ?? 0) >= (CHAR_SUBVIEW_ORDER[prevId] ?? 0) ? 1 : -1;

    section.querySelectorAll(".game-subview").forEach(v => v.classList.remove("active", "is-subview-enter-right", "is-subview-enter-left"));
    const targetEl = document.getElementById(`view-${targetView}-${gameId}`);
    if (targetEl) {
        targetEl.classList.add("active");
        if (prevId !== targetView) {
            window.UiMotion?.animateSubview(targetEl, dir);
        }
    }

    if (targetView === "charts" && typeof renderRosterCharts === "function") {
        renderRosterCharts();
    }
    if (targetView === "teamcard" && window.renderTeamBuilderView) {
        window.renderTeamBuilderView(gameId);
    }
}

function setupSubnavTabs() {
    document.querySelectorAll("sakuga-tabs.sk-game-subnav").forEach(tabsEl => {
        tabsEl.addEventListener("change", (e) => {
            const gameId = tabsEl.getAttribute("data-game");
            const targetView = e?.detail?.value || tabsEl.value;
            activateGameSubview(gameId, targetView);
        });
    });

    document.querySelectorAll(".game-subnav-btn").forEach(btn => {
        btn.addEventListener("click", () => {
            const gameId = btn.getAttribute("data-game");
            const targetView = btn.getAttribute("data-view");
            if (!gameId || !targetView) return;

            const section = document.getElementById(`tab-${gameId}`);
            if (!section) return;

            section.querySelectorAll(".game-subnav-btn").forEach(b => b.classList.remove("active"));
            btn.classList.add("active");
            activateGameSubview(gameId, targetView);
        });
    });
}

// Exposição explícita para compatibilidade com handlers inline HTML e outros módulos
window.activateGameSubview = activateGameSubview;
window.closeInspector = closeInspector;
window.setupSidebarToggle = setupSidebarToggle;
window.setupSubnavTabs = setupSubnavTabs;
window.setupTabSwitching = setupTabSwitching;
window.setGlobalGame = setGlobalGame;
window.navigateToHudTab = navigateToHudTab;
window.switchFarmGearSubtab = switchFarmGearSubtab;
window.switchTierHistorySubtab = switchTierHistorySubtab;
window.closeMobileHudDrawer = closeMobileHudDrawer;
window.getUiMotion = getUiMotion;
window.setUiMotion = setUiMotion;
window.isFullMotion = isFullMotion;
window.setupUiMotionPreference = setupUiMotionPreference;

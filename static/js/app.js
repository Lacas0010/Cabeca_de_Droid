// ==========================================================================
// Ponto de Entrada Principal (ES6 Entry Point) - Cabeça de Droid
// ==========================================================================

// Importação ordenada dos módulos desacoplados
import "./modules/html_safe.js?v=1.0";
import "./modules/i18n.js?v=45.14";
import "./modules/ui_motion.js?v=2.5";
import "./modules/i18n_texts.js?v=1.3";
import "./modules/chart_frame.js?v=1.0";
import "./modules/canvas_kit.js?v=1.0";
import "./modules/api_client.js?v=32.3";
import "./modules/modal.js?v=25.5";
import "./modules/navigation.js?v=31.5";
import "./modules/stage_cast.js?v=1.1";
import "./modules/stage_header.js?v=1.2";
import "./modules/completion_stamp.js?v=1.0";
import "./modules/home_now.js?v=1.5";
import "./modules/config_manager.js?v=29.6";
import "./modules/sync_manager.js?v=31.7";
import "./modules/endgame.js?v=37.4";
import "./modules/inspector_diagnosis.js?v=1.2";
import "./modules/roster.js?v=39.14";
import "./modules/card_exporter.js?v=5.6";
import "./modules/build_comparator.js?v=40.12";
import "./modules/account_timeline.js?v=1.2";
import "./modules/team_builder.js?v=1.3";
import "./modules/farming.js?v=34.15";
import "./modules/gear_queue.js?v=1.2";
import "./modules/updater_ui.js?v=3.1";
import "./modules/quick_search.js?v=3.5";
import "./modules/shortcuts.js?v=1.0";

// Módulos pesados carregados sob demanda via import() dinâmico:
// endgame_analytics.js, endgame_tools.js e endgame_card_exporter.js carregados sob demanda na aba 03 Endgame
let _endgameModulesPromise = null;
window.loadEndgameModules = function() {
    if (!_endgameModulesPromise) {
        _endgameModulesPromise = Promise.all([
            import("./modules/endgame_analytics.js?v=1.1"),
            import("./modules/endgame_tools.js?v=1.3"),
            import("./modules/endgame_card_exporter.js?v=1.3")
        ]).catch(err => {
            console.error("[PERF] Falha ao carregar módulos de Endgame sob demanda:", err);
            _endgameModulesPromise = null;
            throw err;
        });
    }
    return _endgameModulesPromise;
};

// gacha_sim.js e gacha_tracker.js são carregados apenas quando a aba Gacha/Sorte for ativada ou em idle
let _gachaModulesPromise = null;
window.loadGachaModules = function() {
    if (!_gachaModulesPromise) {
        _gachaModulesPromise = Promise.all([
            import("./modules/gacha_sim.js?v=39.5"),
            import("./modules/gacha_plan.js?v=1.0"),
            import("./modules/gacha_tracker.js?v=31.5"),
            import("./modules/gacha_analytics.js?v=1.6"),
            import("./modules/gacha_card_exporter.js?v=1.6")
        ]).then(() => {
            console.log("[PERF] Módulos de Gacha carregados dinamicamente sob demanda.");
        }).catch(err => {
            console.error("[PERF] Falha ao carregar módulos de Gacha sob demanda:", err);
            _gachaModulesPromise = null;
            throw err;
        });
    }
    return _gachaModulesPromise;
};

// ==========================================================================
// Monitor de Ciclo de Vida da Janela (Auto-Shutdown Desktop)
// ==========================================================================
(function setupBrowserLifecycleHeartbeat() {
    const clientId = (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function")
        ? crypto.randomUUID()
        : `tab_${Date.now()}_${Math.random().toString(36).slice(2)}`;
    const bodyPayload = JSON.stringify({ client_id: clientId });
    let disconnectSent = false;

    const sendHeartbeat = () => {
        fetch("/api/system/heartbeat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: bodyPayload,
        }).catch(() => {});
    };

    const sendDisconnect = () => {
        if (disconnectSent) return;
        disconnectSent = true;
        try {
            if (navigator.sendBeacon) {
                const blob = new Blob([bodyPayload], { type: "application/json" });
                if (navigator.sendBeacon("/api/system/disconnect", blob)) {
                    return;
                }
            }
        } catch (_) {}
        fetch("/api/system/disconnect", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: bodyPayload,
            keepalive: true,
        }).catch(() => {});
    };

    const refreshActiveClient = () => {
        disconnectSent = false;
        sendHeartbeat();
    };

    sendHeartbeat();
    setInterval(sendHeartbeat, 15000);

    window.addEventListener("pageshow", refreshActiveClient);
    window.addEventListener("focus", refreshActiveClient);
    document.addEventListener("resume", refreshActiveClient);
    document.addEventListener("visibilitychange", () => {
        if (document.visibilityState === "visible") {
            refreshActiveClient();
        }
    });
    window.addEventListener("pagehide", sendDisconnect);
    window.addEventListener("beforeunload", sendDisconnect);
})();

// Inicialização da Aplicação
// ==========================================================================
// INICIALIZAÇÃO DA APLICAÇÃO
// ==========================================================================
document.addEventListener("DOMContentLoaded", () => {
    setupSidebarToggle();
    setupTabSwitching();
    setupConfigForm();
    setupSyncControls();
    setupEnergyMonitor();
    setupCheckinSystem();
    setupInspectorTabs();
    setupPinSecurityUI();
    if (typeof setupRosterViewModeToggle === "function") {
        setupRosterViewModeToggle();
    }
    if (typeof setupUpdaterUI === "function") {
        setupUpdaterUI();
    }
    if (typeof setupQuickSearch === "function") {
        setupQuickSearch();
    }
    
    // Carrega dados iniciais sem duplicidade (loadRoster já orquestra loadEndgame)
    fetchConfig();
    loadOverview();
    if (typeof window.loadHomeResetRadar === "function") {
        window.loadHomeResetRadar();
    }
    loadRoster("zzz");
    loadRoster("genshin");
    loadRoster("hsr");

    // Pré-carregamento não bloqueante em background no tempo ocioso do navegador
    const preloadGacha = () => {
        window.loadGachaModules().catch(err => {
            console.warn("[PERF] Pré-carregamento em background de Gacha falhou:", err);
        });
        window.loadEndgameModules?.().catch(() => {});
    };
    if ("requestIdleCallback" in window) {
        requestIdleCallback(preloadGacha, { timeout: 4000 });
    } else {
        setTimeout(preloadGacha, 3000);
    }
});

async function loadOverview() {
    try {
        // Busca simultaneamente o overview agregado e a lista detalhada de contas salvas
        const [resOverview, resAccounts] = await Promise.allSettled([
            fetch("/api/overview").then(r => r.json()),
            fetch("/api/accounts").then(r => r.json())
        ]);

        const overview = resOverview.status === "fulfilled" ? resOverview.value : {};
        
        let accountsList = [];
        let activeAccountsMap = {};
        if (resAccounts.status === "fulfilled" && resAccounts.value) {
            if (Array.isArray(resAccounts.value)) {
                accountsList = resAccounts.value;
            } else if (resAccounts.value.accounts) {
                accountsList = resAccounts.value.accounts;
                activeAccountsMap = resAccounts.value.active_accounts || {};
            }
            if (typeof window.loadAccountsManagement === "function") {
                window.loadAccountsManagement(false, resAccounts.value);
            }
        }

        // Mapeia contas por jogo (priorizando conta ativa configurada no SQLite, ou maior nível)
        const accountByGame = {};
        accountsList.forEach(acc => {
            const gid = acc.game_id;
            const lvl = parseInt(acc.level) || 0;
            const isActive = (activeAccountsMap[gid] && String(activeAccountsMap[gid]) === String(acc.uid)) || acc.is_active;

            if (!accountByGame[gid]) {
                accountByGame[gid] = acc;
            } else if (isActive) {
                accountByGame[gid] = acc;
            } else if (!accountByGame[gid].is_active && lvl > (parseInt(accountByGame[gid].level) || 0)) {
                accountByGame[gid] = acc;
            }
        });

        // Mescla dados de nickname e UID com o overview
        ["zzz", "genshin", "hsr"].forEach(gid => {
            if (!overview[gid]) overview[gid] = {};
            if (accountByGame[gid]) {
                if (accountByGame[gid].nickname && !overview[gid].nickname) {
                    overview[gid].nickname = accountByGame[gid].nickname;
                }
                if (accountByGame[gid].uid && (!overview[gid].uid || overview[gid].uid === "Não sincronizado")) {
                    overview[gid].uid = accountByGame[gid].uid;
                }
                if (accountByGame[gid].level && (!overview[gid].level || overview[gid].level === "N/A")) {
                    overview[gid].level = String(accountByGame[gid].level);
                }
            }
        });

        window.globalOverview = overview;
        window.dispatchEvent(new CustomEvent("app:overviewLoaded"));
        window.globalAccounts = accountByGame;

        renderOverviewUI(overview);
    } catch (err) {
        console.error("Erro ao carregar visão geral:", err);
    }
}

function renderOverviewUI(overview) {
    if (!overview) return;
    const notSyncedText = window.t ? window.t("ov_not_synced", "Não sincronizado") : "Não sincronizado";
    // ZZZ
    if (overview.zzz) {
        const zNick = overview.zzz.nickname ? `${overview.zzz.nickname} • ` : "";
        const zUidEl = document.getElementById("ov-zzz-uid");
        if (zUidEl) zUidEl.innerText = overview.zzz.uid && overview.zzz.uid !== "Não sincronizado" && overview.zzz.uid !== notSyncedText ? `${zNick}UID: ${overview.zzz.uid}` : notSyncedText;
        const zLvlEl = document.getElementById("ov-zzz-lvl");
        if (zLvlEl) zLvlEl.innerText = overview.zzz.level || "N/A";
        const zCharsEl = document.getElementById("ov-zzz-chars");
        if (zCharsEl) zCharsEl.innerText = overview.zzz.char_count || 0;
    }

    // Genshin
    if (overview.genshin) {
        const gNick = overview.genshin.nickname ? `${overview.genshin.nickname} • ` : "";
        const gUidEl = document.getElementById("ov-genshin-uid");
        if (gUidEl) gUidEl.innerText = overview.genshin.uid && overview.genshin.uid !== "Não sincronizado" && overview.genshin.uid !== notSyncedText ? `${gNick}UID: ${overview.genshin.uid}` : notSyncedText;
        const gLvlEl = document.getElementById("ov-genshin-lvl");
        if (gLvlEl) gLvlEl.innerText = overview.genshin.level || "N/A";
        const gCharsEl = document.getElementById("ov-genshin-chars");
        if (gCharsEl) gCharsEl.innerText = overview.genshin.char_count || 0;
    }

    // HSR
    if (overview.hsr) {
        const hNick = overview.hsr.nickname ? `${overview.hsr.nickname} • ` : "";
        const hUidEl = document.getElementById("ov-hsr-uid");
        if (hUidEl) hUidEl.innerText = overview.hsr.uid && overview.hsr.uid !== "Não sincronizado" && overview.hsr.uid !== notSyncedText ? `${hNick}UID: ${overview.hsr.uid}` : notSyncedText;
        const hLvlEl = document.getElementById("ov-hsr-lvl");
        if (hLvlEl) hLvlEl.innerText = overview.hsr.level || "N/A";
        const hCharsEl = document.getElementById("ov-hsr-chars");
        if (hCharsEl) hCharsEl.innerText = overview.hsr.char_count || 0;
    }

    // Se houver cards de time renderizados na interface, atualiza o nome e UID do jogador
    ["zzz", "genshin", "hsr"].forEach(g => {
        const acc = overview[g];
        if (acc) {
            const nickEl = document.getElementById(`team-player-name-${g}`);
            if (nickEl && acc.nickname) nickEl.innerText = acc.nickname;
            const uidEl = document.getElementById(`team-player-uid-${g}`);
            if (uidEl && acc.uid && acc.uid !== "Não sincronizado") uidEl.innerText = `UID: ${acc.uid}`;
        }
    });
}

// Usada pelos módulos ao terminar uma sincronização ou trocar de conta
window.loadOverview = loadOverview;

// Atualiza textos da visão geral ao alternar idioma sem refazer fetches
window.addEventListener("app:languageChanged", () => {
    if (window.globalOverview) {
        renderOverviewUI(window.globalOverview);
    } else {
        loadOverview();
    }
});



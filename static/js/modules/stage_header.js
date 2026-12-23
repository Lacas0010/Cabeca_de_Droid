// ==========================================================================
// Módulo: stage_header.js
// Cabeçalho único: número da aba, sub-abas e ações da tela
// ==========================================================================

const STAGE_NUMS = {
    home: "01", characters: "02", endgame: "03", gacha: "04", "farm-gear": "05",
    "tier-history": "06", codes: "07", config: "08", help: "09",
};

function currentStageSub(tab) {
    const game = window.activeGlobalGame;
    if (tab === "characters") return window.activeCharactersSub || "gallery";
    if (tab === "endgame") return window.activeEndgameSubtab?.[game] || "current";
    if (tab === "gacha") return window.activeGachaSub || "tracker";
    if (tab === "farm-gear") return window.activeFarmGearSub || "farm";
    if (tab === "tier-history") return window.activeTierHistorySub || "tierlist";
    return "";
}

function selectStageSub(tab, sub) {
    const game = window.activeGlobalGame;
    if (tab === "characters") window.activateGameSubview(game, sub);
    else if (tab === "endgame") window.switchEndgameSubtab(game, sub);
    else if (tab === "gacha") {
        if (window.switchGachaTab) window.switchGachaTab(sub);
        else window.navigateToHudTab("gacha", { subview: sub });
    } else if (tab === "farm-gear") window.switchFarmGearSubtab(sub, game);
    else if (tab === "tier-history") window.switchTierHistorySubtab(sub, game);
}

/** Mostra as sub-abas e ações da aba aberta. Chamado a cada troca de aba, sub-aba ou jogo. */
function syncStageHeader() {
    const header = document.getElementById("stage-header");
    if (!header) return;
    const tab = window.activeHudTab || "home";
    const sub = currentStageSub(tab);
    const num = STAGE_NUMS[tab] || "";

    header.dataset.stageTab = tab;
    header.dataset.stageView = sub;
    document.getElementById("stage-num").textContent = num;
    document.getElementById("stage-art").dataset.stageNum = num;

    header.querySelectorAll("[data-stage-tabs]").forEach(group => {
        const visible = group.dataset.stageTabs === tab;
        group.hidden = !visible;
        if (!visible) return;
        let activeBtn = null;
        group.querySelectorAll("[data-stage-sub]").forEach(btn => {
            const isActive = btn.dataset.stageSub === sub;
            btn.classList.toggle("active", isActive);
            if (isActive) btn.setAttribute("aria-current", "page");
            else btn.removeAttribute("aria-current");
            if (isActive) activeBtn = btn;
        });
        window.UiMotion?.updateInkBar?.(group, activeBtn);
        if (activeBtn) requestAnimationFrame(() => window.UiMotion?.updateInkBar?.(group, activeBtn));
    });

    header.querySelectorAll("[data-stage-actions]").forEach(group => {
        const { stageActions, stageGame, stageSubs } = group.dataset;
        group.hidden = stageActions !== tab
            || Boolean(stageGame && stageGame !== window.activeGlobalGame)
            || Boolean(stageSubs && !stageSubs.split(" ").includes(sub));
    });
    window.StageCast?.sync();
}

/** Sub-aba anterior (-1) ou seguinte (+1) da aba aberta. */
function cycleStageSub(step) {
    const group = document.querySelector("#stage-header [data-stage-tabs]:not([hidden])");
    const subs = [...(group?.querySelectorAll("[data-stage-sub]") || [])].map(b => b.dataset.stageSub);
    if (subs.length < 2) return;
    const tab = window.activeHudTab;
    const idx = subs.indexOf(currentStageSub(tab));
    selectStageSub(tab, subs[(idx + step + subs.length) % subs.length]);
}

document.getElementById("stage-header")?.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-stage-sub]");
    if (btn) selectStageSub(btn.closest("[data-stage-tabs]").dataset.stageTabs, btn.dataset.stageSub);
});

document.getElementById("btn-export-clear-card")?.addEventListener("click", () => {
    window.openEndgameExport?.(window.activeGlobalGame, "single");
});

window.addEventListener("app:languageChanged", () => requestAnimationFrame(syncStageHeader));

window.StageHeader = { sync: syncStageHeader, cycleSub: cycleStageSub, currentSub: currentStageSub };

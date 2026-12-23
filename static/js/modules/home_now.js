// ==========================================================================
// Módulo: home_now.js — faixa "O que fazer agora" do Início
// Cabeça de Droid - Vanilla ES6 Module
// ==========================================================================

const SOON_MS = 48 * 3600 * 1000;
const GAMES = ["zzz", "genshin", "hsr"];
const GAME_LABEL = { zzz: "ZZZ", genshin: "Genshin", hsr: "HSR" };
const ENERGY_LABEL = {
    genshin: ["Resina cheia", "Resin full"],
    hsr: ["Poder de Desbravamento cheio", "Trailblaze Power full"],
    zzz: ["Bateria cheia", "Battery full"],
};

let _notes = null;
let _radar = null;

function _finishedExpeditions(notes) {
    const list = notes?.extra_info?.expeditions;
    if (!Array.isArray(list)) return 0;
    return list.filter((exp) => {
        if (String(exp.status || "").toLowerCase().includes("finish")) return true;
        return Boolean(exp.finish_at) && Date.parse(exp.finish_at) <= Date.now();
    }).length;
}

function _timeLeft(ms) {
    const hours = Math.floor(ms / 3600000);
    if (hours >= 24) return `${Math.floor(hours / 24)}d ${hours % 24}h`;
    return hours > 0 ? `${hours}h` : `${Math.max(1, Math.floor(ms / 60000))}min`;
}

function collectPending(notes, radar, en) {
    const say = (pair) => pair[en ? 1 : 0];
    const items = [];
    GAMES.forEach((game) => {
        const data = notes?.[game];
        const max = Number(data?.max_energy) || 0;
        if (max && Number(data.current_energy) >= max) {
            items.push({ game, tone: "red", icon: "fa-bolt", text: say(ENERGY_LABEL[game]), tab: "farm-gear", subview: "farm" });
        }
        const ready = _finishedExpeditions(data);
        if (ready) {
            items.push({ game, tone: "green", icon: "fa-compass", text: say([ready === 1 ? "1 expedição pronta" : `${ready} expedições prontas`, `${ready} expedition${ready > 1 ? "s" : ""} ready`]) });
        }
    });
    (radar?.items || []).forEach((mode) => {
        const left = Date.parse(mode.reset_at) - Date.now();
        if (mode.status === "completed" || !(left > 0 && left < SOON_MS)) return;
        const name = window.formatEndgameModeName?.(mode.name) || mode.name;
        items.push({ game: mode.game_id, tone: "amber", icon: "fa-hourglass-half", text: say([`${name} reseta em ${_timeLeft(left)}`, `${name} resets in ${_timeLeft(left)}`]), tab: "endgame" });
    });
    return items;
}

function renderHomeNow() {
    const list = document.getElementById("home-now-list");
    if (!list || !(_notes || _radar)) return;
    const en = Boolean(window.isEn);
    const items = collectPending(_notes, _radar, en);
    if (!items.length) {
        list.innerHTML = `<span class="home-now-empty"><i class="fa-solid fa-check" aria-hidden="true"></i> ${en ? "Nothing pending right now." : "Nada pendente agora."}</span>`;
        return;
    }
    list.replaceChildren(...items.map((item) => {
        const el = document.createElement(item.tab ? "sakuga-button" : "span");
        el.className = `home-now-item is-${item.tone}${item.tab ? " sk-sm" : ""}`;
        el.innerHTML = `<i class="fa-solid ${item.icon}" aria-hidden="true"></i> <strong>${GAME_LABEL[item.game] || ""}</strong> ${escapeHtml(item.text)}`;
        if (item.tab) {
            el.setAttribute("variant", "secondary");
            el.addEventListener("click", () => {
                window.setGlobalGame(item.game, { refreshActiveTab: false, animate: false });
                window.navigateToHudTab(item.tab, { gameId: item.game, subview: item.subview });
            });
        }
        return el;
    }));
}

window.addEventListener("app:notesLoaded", (ev) => {
    _notes = ev.detail;
    renderHomeNow();
});
window.addEventListener("app:resetRadarLoaded", (ev) => {
    _radar = ev.detail;
    renderHomeNow();
});
window.addEventListener("app:languageChanged", renderHomeNow);

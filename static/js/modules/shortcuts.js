// ==========================================================================
// Módulo: shortcuts.js
// Teclas de uma letra: 1-6 abas, Q/E sub-abas, Z/G/H jogo, / busca e Alt para ver as teclas
// ==========================================================================

const TAB_KEYS = { 1: "home", 2: "characters", 3: "endgame", 4: "gacha", 5: "farm-gear", 6: "tier-history" };
const GAME_KEYS = { z: "zzz", g: "genshin", h: "hsr" };
const EDITABLE = "input, textarea, select, [contenteditable]:not([contenteditable='false']), sakuga-input, sakuga-select";
const OPEN_LAYERS = ".build-inspector.open, .quick-search-overlay.open, .hud-mobile-drawer.open, .sync-scope-popover.open";
const MODAL_LAYERS = ".modal-overlay, .pin-lock-overlay, .wish-modal-overlay";
const HINT_DELAY_MS = 220;

function _isTyping(event) {
    const target = event?.composedPath?.()[0] || document.activeElement;
    return Boolean(target?.isContentEditable || target?.closest?.(EDITABLE) || document.activeElement?.closest?.(EDITABLE));
}

function _hasOpenLayer() {
    return Boolean(document.querySelector(OPEN_LAYERS))
        || [...document.querySelectorAll(MODAL_LAYERS)].some((el) => getComputedStyle(el).display !== "none");
}

/** Campo de busca da tela aberta; sem um, abre a busca global. */
function _focusSearch() {
    const field = [...document.querySelectorAll(".tab-pane.active :is(sakuga-input, input)[type='search'], .tab-pane.active .tracker-search-input")]
        .find((el) => el.offsetParent);
    if (!field) {
        window.openQuickSearch?.("");
        return;
    }
    field.scrollIntoView({ block: "nearest" });
    (field.shadowRoot?.querySelector("input") || field).focus();
}

function _runShortcut(key) {
    if (TAB_KEYS[key]) window.navigateToHudTab(TAB_KEYS[key]);
    else if (GAME_KEYS[key]) window.setGlobalGame(GAME_KEYS[key]);
    else if (key === "q" || key === "e") window.StageHeader?.cycleSub(key === "q" ? -1 : 1);
    else if (key === "/") _focusSearch();
    else return false;
    return true;
}

/**
 * Tab alterna Build e Meta com o foco na barra de abas do inspetor.
 * Da última aba (ou da primeira, com Shift) o foco segue adiante, para o teclado não ficar preso.
 */
function _switchInspectorTab(event) {
    const bar = document.activeElement?.closest?.(".inspector-tabs-segmented");
    if (!bar) return false;
    const tabs = [...bar.querySelectorAll(".ins-tab-btn")];
    const next = tabs[tabs.findIndex((tab) => tab.classList.contains("active")) + (event.shiftKey ? -1 : 1)];
    if (!next) return false;
    next.click();
    next.focus();
    return true;
}

// ==========================================================================
// DICAS NO HUD ENQUANTO ALT ESTÁ PRESSIONADO
// ==========================================================================
let _hintTimer = null;

function _hintTargets() {
    const subs = [...document.querySelectorAll("#stage-header [data-stage-tabs]:not([hidden]) [data-stage-sub]")];
    return [
        ...Object.entries(TAB_KEYS).map(([key, tab]) => [key, document.querySelector(`#hud-main-nav [data-hud-tab="${tab}"]`)]),
        ...Object.entries(GAME_KEYS).map(([key, game]) => [key.toUpperCase(), document.querySelector(`#hud-game-switcher [data-global-game="${game}"]`)]),
        ["/", document.getElementById("btn-open-quick-search")],
        ...(subs.length > 1 ? [["Q", subs[0]], ["E", subs.at(-1)]] : []),
    ].filter(([, el]) => el?.offsetWidth);
}

function _showHints() {
    _hideHints();
    const layer = document.createElement("div");
    layer.id = "key-hints";
    layer.setAttribute("aria-hidden", "true");
    _hintTargets().forEach(([key, el]) => {
        const rect = el.getBoundingClientRect();
        const hint = document.createElement("kbd");
        hint.textContent = key;
        hint.style.left = `${Math.round(rect.left + rect.width / 2)}px`;
        hint.style.top = `${Math.round(rect.bottom)}px`;
        layer.append(hint);
    });
    document.body.append(layer);
}

function _hideHints() {
    clearTimeout(_hintTimer);
    _hintTimer = null;
    document.getElementById("key-hints")?.remove();
}

document.addEventListener("keydown", (e) => {
    if (e.key === "Alt" && !e.ctrlKey && !e.metaKey) {
        if (e.repeat || _hasOpenLayer()) return;
        e.preventDefault();
        _hintTimer = setTimeout(_showHints, HINT_DELAY_MS);
        return;
    }
    _hideHints();
    if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === "Tab") {
        if (_switchInspectorTab(e)) e.preventDefault();
        return;
    }
    if (e.repeat || e.key.length !== 1 || _isTyping(e) || _hasOpenLayer()) return;
    if (_runShortcut(e.key.toLowerCase())) e.preventDefault();
});

document.addEventListener("keyup", (e) => {
    if (e.key !== "Alt") return;
    // Sem isto o navegador leva o foco para o menu da janela ao soltar Alt
    if (document.getElementById("key-hints")) e.preventDefault();
    _hideHints();
});
window.addEventListener("blur", _hideHints);

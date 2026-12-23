// ==========================================================================
// Módulo: completion_stamp.js
// Carimbo de conclusão e estado do dia por jogo (vale até o reset diário)
// ==========================================================================

const STAMP_MS = 160;
const COLLAPSE_MS = 90;

const _say = (pt, en) => (window.isEn ? en : pt);

/** Bate o carimbo sobre a linha e a recolhe. Resolve quando a linha pode ser redesenhada. */
async function stampRow(row) {
    if (!row || window.UiMotion?.isReducedMotion?.()) return;
    const stamp = document.createElement("span");
    stamp.className = "done-stamp";
    stamp.textContent = _say("Feito", "Done");
    row.classList.add("is-stamping");
    row.append(stamp);
    await new Promise((resolve) => setTimeout(resolve, STAMP_MS));
    if (!row.isConnected) return;
    row.style.overflow = "hidden";
    row.style.minHeight = "0";
    const collapse = row.animate(
        [{ height: `${row.offsetHeight}px`, opacity: 1 }, { height: "0px", paddingBlock: "0px", opacity: 0 }],
        { duration: COLLAPSE_MS, easing: "ease-in", fill: "forwards" },
    );
    await collapse.finished.catch(() => {});
}

/** Aviso com "Desfazer" por 5 segundos. */
function offerUndo(label, undo) {
    showToast(_say(`Feito: ${label}`, `Done: ${label}`), "success", {
        label: _say("Desfazer", "Undo"),
        seconds: 5,
        onClick: undo,
    });
}

// ==========================================================================
// ESTADO DO DIA: pendências marcadas à mão e selo de dia fechado
// ==========================================================================
let _serverResetAt = 0;

/** Próximo reset diário: o horário do servidor quando o cronograma já carregou; 04:00 locais até lá. */
function _nextDailyReset() {
    if (_serverResetAt > Date.now()) return _serverResetAt;
    const reset = new Date();
    reset.setHours(4, 0, 0, 0);
    if (reset.getTime() <= Date.now()) reset.setDate(reset.getDate() + 1);
    return reset.getTime();
}

function readDay(game) {
    try {
        const saved = JSON.parse(localStorage.getItem(`day_board_${game}`));
        if (saved?.until > Date.now() && Array.isArray(saved.done)) return saved;
    } catch (_) {}
    return { done: [], closed: false };
}

function writeDay(game, patch) {
    const next = { ...readDay(game), ...patch };
    localStorage.setItem(`day_board_${game}`, JSON.stringify({ ...next, until: next.until || _nextDailyReset() }));
}

window.addEventListener("app:resetRadarLoaded", (ev) => {
    _serverResetAt = Date.parse(ev.detail?.server_resets?.daily_reset_at) || _serverResetAt;
});

window.DayStamp = { stampRow, offerUndo, readDay, writeDay };

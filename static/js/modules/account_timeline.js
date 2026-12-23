// ==========================================================================
// Módulo: account_timeline.js
// Linha do Tempo da conta: o que mudou entre dois snapshots e a lista de snapshots
// Cabeça de Droid - Vanilla ES6 Module
// ==========================================================================

const PAGE_SIZE = 12;
const WEEK_MS = 7 * 86400000;

const _say = (pt, en) => (window.isEn ? en : pt);
const _num = (v) => Number(v || 0).toLocaleString(_say("pt-BR", "en-US"), { maximumFractionDigits: 1 });
const _signed = (v) => `${v > 0 ? "+" : "−"}${_num(Math.abs(v))}`;
const _time = (stamp) => Date.parse(String(stamp || "").replace(" ", "T")) || 0;

let _state = null;

window.historyOnlyChanged ??= true;

function _date(stamp) {
    const date = new Date(_time(stamp));
    const sameYear = date.getFullYear() === new Date().getFullYear();
    return date.toLocaleString(_say("pt-BR", "en-US"), {
        day: "2-digit", month: "2-digit", ...(sameYear ? {} : { year: "2-digit" }),
        hour: "2-digit", minute: "2-digit", hour12: false,
    }).replace(",", "");
}

const _changed = (snap) => Boolean(snap.char_diffs?.length || snap.delta_chars);

/** Índice do snapshot em que a conta mudou pela última vez (0 = nada mudou desde o primeiro da lista). */
function _lastChangeIndex(list) {
    let i = list.length - 1;
    while (i > 0 && !_changed(list[i])) i--;
    return i;
}

function _syncToggle() {
    const btn = document.getElementById("btn-toggle-changed-only");
    if (!btn) return;
    btn.classList.toggle("active", window.historyOnlyChanged);
    btn.setAttribute("aria-pressed", String(window.historyOnlyChanged));
}

// ==========================================================================
// COMPARAÇÃO
// ==========================================================================
function _whatChanged(diff) {
    if (diff.is_new) return [_say("novo", "new")];
    if (diff.is_removed) return [_say("saiu do roster", "left the roster")];
    const d = diff.diffs || {};
    const out = [];
    if (d.score_diff) out.push(`${_say("nota", "score")} ${_num(diff.base?.score)} → ${_num(diff.target?.score)}`);
    if (d.level_diff) out.push(`${window.t("lvl_short")} ${diff.base?.level} → ${diff.target?.level}`);
    if (d.rank_changed) out.push(`${diff.base?.rank_str || "?"} → ${diff.target?.rank_str || "?"}`);
    if (d.weapon_changed) out.push(_say("arma trocada", "weapon swapped"));
    else if (d.weapon_upgraded) out.push(_say("arma melhorada", "weapon upgraded"));
    if (d.relics_changed) out.push(_say("peças", "gear"));
    if (d.skills_changed) out.push(_say("talentos", "talents"));
    if (d.stats_changed && !out.length) out.push(_say("atributos", "stats"));
    return out;
}

function _renderDiffRow(diff, i) {
    const what = _whatChanged(diff);
    const delta = diff.diffs?.score_diff || 0;
    const tone = diff.is_new || delta > 0 ? "is-up" : (delta < 0 || diff.is_removed ? "is-down" : "");
    return `
        <li class="tl-diff ${tone}" role="button" tabindex="0" data-tl-diff="${i}">
            <img src="${escapeHtml(diff.icon || "/assets/logo.png")}" width="32" height="32" loading="lazy" decoding="async" alt="" onerror="this.src='/assets/logo.png'">
            <strong>${escapeHtml(formatCharacterName(diff.name))}</strong>
            <span>${escapeHtml(what.join(" · ") || _say("sem mudança", "no change"))}</span>
        </li>`;
}

function _renderTotals(data) {
    const pairs = [
        [_say("Personagens", "Characters"), data.snap_a.character_count, data.snap_b.character_count, ""],
        [_say("Nota média", "Average score"), data.snap_a.average_build_score, data.snap_b.average_build_score, ""],
        [_say("Prontos para endgame", "Endgame ready"), data.snap_a.endgame_readiness_pct, data.snap_b.endgame_readiness_pct, "%"],
    ];
    return pairs.map(([label, a, b, unit]) => `
        <span>${label} <b>${a === b ? `${_num(b)}${unit}` : `${_num(a)} → ${_num(b)}${unit}`}</b></span>`).join("");
}

async function _runCompare() {
    const box = document.getElementById("tl-compare-result");
    if (!box || !_state) return;
    const { gameId } = _state;
    const base = document.getElementById("select-snap-base").value;
    const target = document.getElementById("select-snap-target").value;
    if (base === target) {
        box.innerHTML = `<p class="gear-queue-note">${_say("Escolha dois snapshots diferentes.", "Pick two different snapshots.")}</p>`;
        return;
    }
    box.innerHTML = `<div class="skeleton-box gear-row-skeleton"></div>`;
    const token = (_state.token = Symbol("compare"));
    try {
        const res = await fetch(`/api/history/${encodeURIComponent(gameId)}/compare/${base}/${target}`);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = await res.json();
        if (_state?.token !== token) return;
        const all = data.char_diffs || [];
        const touched = all.filter((d) => d.is_new || d.is_modified || d.is_removed);
        const rows = (window.historyOnlyChanged ? touched : all)
            .sort((a, b) => Math.abs(b.diffs?.score_diff || 0) - Math.abs(a.diffs?.score_diff || 0));
        _state.diffs = rows;
        box.innerHTML = `
            <p class="tl-totals">${_renderTotals(data)}</p>
            ${data.rv_formula_changed ? `<p class="gear-queue-note tl-formula-note">${_say(
                "Fórmula de nota diferente nos dois: a diferença de nota inclui a mudança de cálculo, não só da build.",
                "Different score formulas: the score gap includes the calculation change, not just the build.")}</p>` : ""}
            ${rows.length
                ? `<ul class="tl-diffs">${rows.map(_renderDiffRow).join("")}</ul>`
                : `<p class="gear-queue-note">${_say("Nenhum personagem mudou entre os dois.", "No character changed between the two.")}</p>`}`;
    } catch (err) {
        console.error("Erro ao comparar snapshots:", err);
        box.innerHTML = `<p class="gear-queue-note">${_say("Não foi possível comparar os snapshots.", "Could not compare the snapshots.")}</p>`;
    }
}

function _compareWithWeekAgo() {
    const { list } = _state;
    const weekAgo = _time(list[list.length - 1].created_at) - WEEK_MS;
    const gap = (s) => Math.abs(_time(s.created_at) - weekAgo);
    const base = list.slice(0, -1).reduce((best, s) => (gap(s) < gap(best) ? s : best));
    document.getElementById("select-snap-base").value = String(base.id);
    document.getElementById("select-snap-target").value = String(list[list.length - 1].id);
    _runCompare();
}

function _renderCompare() {
    const { list, firstNumber } = _state;
    const last = list.length - 1;
    const changeAt = _lastChangeIndex(list);
    const baseAt = Math.max(0, changeAt - 1);
    const options = (selected) => list.map((s, i) => `
        <option value="${s.id}" ${i === selected ? "selected" : ""}>#${firstNumber + i} · ${_date(s.created_at)}</option>`).join("");
    const still = changeAt < last || last === 0;
    const since = list[changeAt].created_at;
    return `
        <section class="tl-compare">
            <div class="tl-status">
                <strong>${still
                    ? _say(`Nada mudou desde ${_date(since)}`, `Nothing changed since ${_date(since)}`)
                    : _say(`Mudou desde ${_date(list[baseAt].created_at)}`, `Changed since ${_date(list[baseAt].created_at)}`)}</strong>
                ${still && last > 0 ? `<span>${_say("Abaixo, a última mudança registrada.", "Below, the last recorded change.")}</span>` : ""}
                ${last > 0 ? `<sakuga-button class="sk-xs" variant="secondary" id="tl-week-ago">${_say("Comparar com 7 dias atrás", "Compare with 7 days ago")}</sakuga-button>` : ""}
            </div>
            ${last > 0 ? `
            <div class="tl-pick">
                <label>${_say("De", "From")} <select id="select-snap-base" class="snap-select">${options(baseAt)}</select></label>
                <label>${_say("até", "to")} <select id="select-snap-target" class="snap-select">${options(last)}</select></label>
            </div>
            <div id="tl-compare-result"></div>` : ""}
        </section>`;
}

// ==========================================================================
// LISTA DE SNAPSHOTS
// ==========================================================================
function _snapSummary(snap) {
    const text = _snapChanges(snap);
    return snap.rv_formula_changed ? `${text} · ${_say("nova fórmula de nota", "new score formula")}` : text;
}

function _snapChanges(snap) {
    const diffs = snap.char_diffs || [];
    if (!diffs.length) return snap.delta_chars ? _signed(snap.delta_chars) : _say("sem alteração", "no change");
    const names = diffs.slice(0, 3).map((d) => {
        const name = formatCharacterName(d.name);
        if (d.is_new) return `${name} (${_say("novo", "new")})`;
        if (d.score_diff) return `${name} ${_signed(d.score_diff)}`;
        if (d.rank_prev !== d.rank_curr) return `${name} ${d.rank_prev} → ${d.rank_curr}`;
        if (d.level_diff) return `${name} ${window.t("lvl_short")} ${d.level_curr}`;
        return `${name} (${_say("arma", "weapon")})`;
    });
    return names.join(" · ") + (diffs.length > 3 ? ` · +${diffs.length - 3}` : "");
}

function _renderSnaps() {
    const box = document.getElementById("tl-snaps");
    if (!box || !_state) return;
    const { list, firstNumber, limit } = _state;
    const all = list.map((snap, i) => ({ snap, number: firstNumber + i })).reverse();
    const shown = window.historyOnlyChanged ? all.filter(({ snap }) => _changed(snap)) : all;
    const hidden = all.length - shown.length;
    box.innerHTML = `
        <div class="gear-queue-head">
            <h3>Snapshots</h3>
            <span>${hidden
                ? _say(`${shown.length} com alteração · ${hidden} iguais ao anterior ocultos`, `${shown.length} with changes · ${hidden} identical ones hidden`)
                : _say(`${shown.length} mais recentes`, `latest ${shown.length}`)}</span>
        </div>
        ${shown.slice(0, limit).map(({ snap, number }) => `
            <details class="ins-fold tl-snap" data-tl-snap="${snap.id}">
                <summary>
                    <span class="tl-snap-id">#${number}</span>
                    <span class="ins-fold-title">${_date(snap.created_at)}</span>
                    <span class="tl-snap-what">${escapeHtml(_snapSummary(snap))}</span>
                    <span class="tl-snap-score">${_say("nota", "score")} ${_num(snap.average_build_score)} · ${snap.character_count} ${_say("pers.", "chars")}</span>
                </summary>
                <div class="tl-snap-chars"></div>
            </details>`).join("")}
        ${shown.length > limit ? `<sakuga-button class="sk-sm farm-list-more" variant="secondary" id="tl-more">${_say("Mostrar mais", "Show more")} (${shown.length - limit})</sakuga-button>` : ""}`;
}

async function _loadSnapChars(details) {
    if (!details.open || details.dataset.loaded) return;
    details.dataset.loaded = "1";
    const box = details.querySelector(".tl-snap-chars");
    const snap = _state.list.find((s) => String(s.id) === details.dataset.tlSnap);
    box.innerHTML = `<div class="skeleton-box gear-row-skeleton"></div>`;
    try {
        const res = await fetch(`/api/history/${encodeURIComponent(_state.gameId)}/snapshots/${snap.id}`);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const changed = new Set((snap.char_diffs || []).map((d) => d.name));
        const chars = ((await res.json()).characters || []).filter((c) => !window.historyOnlyChanged || changed.has(c.name));
        box.innerHTML = `<ul class="tl-diffs">${chars.map((c) => `
            <li class="tl-diff">
                <img src="${escapeHtml(c.icon || "/assets/logo.png")}" width="32" height="32" loading="lazy" decoding="async" alt="" onerror="this.src='/assets/logo.png'">
                <strong>${escapeHtml(formatCharacterName(c.name))}</strong>
                <span>${window.t("lvl_short")} ${c.level} · ${escapeHtml(c.rank_str || "")} · ${_num(c.score)} ${escapeHtml(c.grade || "")}</span>
            </li>`).join("")}</ul>`;
    } catch (err) {
        console.error("Erro ao abrir snapshot:", err);
        delete details.dataset.loaded;
        box.innerHTML = `<p class="gear-queue-note">${_say("Não foi possível abrir este snapshot.", "Could not open this snapshot.")}</p>`;
    }
}

// ==========================================================================
// CARGA
// ==========================================================================
function _bind(container) {
    if (container.dataset.tlBound) return;
    container.dataset.tlBound = "1";
    const openDiff = (el) => {
        const row = el.closest("[data-tl-diff]");
        const diff = row && _state?.diffs?.[Number(row.dataset.tlDiff)];
        if (diff) window.openCharacterDiffModal(diff);
        return Boolean(diff);
    };
    container.addEventListener("click", (e) => {
        if (e.target.closest("#tl-week-ago")) _compareWithWeekAgo();
        else if (e.target.closest("#tl-more")) {
            _state.limit += PAGE_SIZE;
            _renderSnaps();
        } else openDiff(e.target);
    });
    container.addEventListener("keydown", (e) => {
        if ((e.key === "Enter" || e.key === " ") && openDiff(e.target)) e.preventDefault();
    });
    container.addEventListener("change", (e) => {
        if (e.target.closest(".snap-select")) _runCompare();
    });
    container.addEventListener("toggle", (e) => {
        if (e.target.matches?.(".tl-snap")) _loadSnapChars(e.target);
    }, true);
}

function _bindSnapshotButton() {
    const btnSnapshot = document.getElementById("btn-create-snapshot-now");
    if (btnSnapshot && !btnSnapshot.dataset.bound) {
        btnSnapshot.dataset.bound = "true";
        btnSnapshot.addEventListener("click", async () => {
            const historyTabs = document.getElementById("history-game-tabs");
            const activeTabBtn = document.querySelector(".tab-history-game-btn.active");
            const targetGame = historyTabs?.value || (activeTabBtn && activeTabBtn.dataset.game) || window.currentGameIdHistory || "hsr";
            btnSnapshot.disabled = true;
            btnSnapshot.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> ${window.t ? window.t("history_btn_creating") : "Gerando Snapshot..."}`;
            try {
                const res = await fetch(`/api/history/${encodeURIComponent(targetGame)}/snapshot`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ refresh_from_hoyolab: true })
                });
                const resData = await res.json().catch(() => ({}));
                if (res.ok && resData.success) {
                    if (typeof btnSnapshot.done === "function") btnSnapshot.done();
                    showToast(window.t ? window.t("history_toast_created") : "Snapshot de evolução criado com sucesso!", "success");
                    window.loadAccountHistory(targetGame);
                } else {
                    showToast(_say("Erro ao criar snapshot: ", "Could not create the snapshot: ") + (resData.detail || resData.message || _say("erro desconhecido", "unknown error")), "error");
                }
            } catch (e) {
                showToast(_say("Erro de rede ao criar snapshot.", "Network error while creating the snapshot."), "error");
            } finally {
                btnSnapshot.disabled = false;
                btnSnapshot.innerHTML = `<i class="fa-solid fa-camera-retro"></i> ${window.t ? window.t("history_btn_create") : "Criar Novo Snapshot Agora"}`;
            }
        });
    }
}

window.loadAccountHistory = async (gameId = "hsr") => {
    window.currentGameIdHistory = gameId;
    const container = document.getElementById("tab-history-body");
    if (!container) return;
    _syncToggle();
    _bind(container);
    container.innerHTML = `<div class="gear-queue">${`<div class="skeleton-box gear-row-skeleton"></div>`.repeat(6)}</div>`;
    try {
        const res = await fetch(`/api/history/${gameId}`);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = await res.json();
        if (window.currentGameIdHistory !== gameId) return;
        const list = data.history || [];
        if (!list.length) {
            _state = null;
            container.innerHTML = `
                <div class="rpg-empty-state">
                    <i class="fa-solid fa-clock-rotate-left"></i>
                    <h4>${escapeHtml(window.t("history_empty_title"))}</h4>
                    <p>${escapeHtml(window.t("history_empty_desc"))}</p>
                    <sakuga-button class="sk-sm" onclick="document.getElementById('btn-create-snapshot-now')?.click()"><i class="fa-solid fa-camera-retro"></i> ${escapeHtml(window.t("history_btn_create"))}</sakuga-button>
                </div>`;
            return;
        }
        const total = Number(data.total_count || list.length);
        _state = { gameId, list, firstNumber: Math.max(1, total - list.length + 1), limit: PAGE_SIZE, diffs: [] };
        container.innerHTML = `${_renderCompare()}<section id="tl-snaps"></section>`;
        _renderSnaps();
        await _runCompare();
    } catch (err) {
        console.error("Erro ao carregar histórico:", err);
        container.innerHTML = `
            <div class="rpg-empty-state">
                <i class="fa-solid fa-triangle-exclamation"></i>
                <h4>${_say("Falha ao carregar a linha do tempo", "Could not load the timeline")}</h4>
                <sakuga-button class="sk-sm" onclick="window.loadAccountHistory('${gameId}')"><i class="fa-solid fa-arrow-rotate-right"></i> ${escapeHtml(window.t("btn_try_again"))}</sakuga-button>
            </div>`;
    }
};

_bindSnapshotButton();

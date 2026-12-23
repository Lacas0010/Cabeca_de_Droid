// ==========================================================================
// Módulo: gear_queue.js
// Filas de decisão de peças: Descarte (o que jogar fora) e Síntese (o que fabricar)
// Cabeça de Droid - Vanilla ES6 Module
// ==========================================================================

const _say = (pt, en) => (window.isEn ? en : pt);
const _char = (name) => escapeHtml(formatCharacterName(name || ""));
const GENSHIN_SLOTS = ["", "Flor da Vida", "Pluma da Morte", "Ampulheta", "Cálice", "Tiara"];

function _slot(gameId, slot) {
    const raw = String(slot || "");
    return escapeHtml(window.translateSlotText((gameId === "genshin" && GENSHIN_SLOTS[Number(raw)]) || raw));
}

const _icon = (src) => (src
    ? `<img src="${escapeHtml(src)}" width="32" height="32" loading="lazy" decoding="async" alt="" onerror="this.src='/assets/logo.png'">`
    : `<span class="gear-row-noicon"><i class="fa-solid fa-shield-halved"></i></span>`);

// Genshin chama de Vida o que HSR e ZZZ chamam de PV
function _stat(gameId, raw) {
    const label = statLabel(raw?.name || raw);
    if (window.isEn) return label;
    return gameId === "genshin" ? label.replace(/\bPV\b/g, "Vida") : label.replace(/\bVida\b/g, "PV");
}

const _stats = (gameId, list) => (list || []).map((s) => escapeHtml(_stat(gameId, s))).join(" · ");

const _skeleton = (rows) => `<div class="gear-queue">${`<div class="skeleton-box gear-row-skeleton"></div>`.repeat(rows)}</div>`;

function _renderError(body, title, retry) {
    body.innerHTML = `
        <div class="rpg-empty-state">
            <i class="fa-solid fa-triangle-exclamation"></i>
            <h4>${title}</h4>
            <sakuga-button class="sk-sm" data-gear-retry><i class="fa-solid fa-rotate-right"></i> ${_say("Tentar de novo", "Try again")}</sakuga-button>
        </div>`;
    body.querySelector("[data-gear-retry]").addEventListener("click", retry);
}

function _renderEmpty(body, gameId, title, desc) {
    body.innerHTML = `
        <div class="rpg-empty-state">
            <i class="fa-solid fa-gem"></i>
            <h4>${title}</h4>
            <p>${desc}</p>
            <sakuga-button class="sk-sm" data-gear-sync><i class="fa-solid fa-arrows-rotate"></i> ${escapeHtml(window.t("finder_empty_btn"))}</sakuga-button>
        </div>`;
    body.querySelector("[data-gear-sync]").addEventListener("click", () => {
        document.querySelector(`.sync-game-btn[data-game="${gameId}"]`)?.click();
    });
}

// ==========================================================================
// DESCARTE
// ==========================================================================
function _pieceRow(gameId, relic, kind) {
    const wearer = relic.character_name ? `${_say("em", "on")} ${_char(relic.character_name)}` : "";
    const tier = kind === "keep" ? tMsg(relic.coringa_tier_msg, relic.coringa_tier) : "";
    const action = kind === "discard" ? `<b class="gear-row-action">${escapeHtml(window.t(`finder_action_${relic.action || "salvage"}`))}</b> ` : "";
    return `
        <li class="gear-row is-${kind}">
            ${_icon(relic.icon)}
            <div class="gear-row-id">
                <strong>${_slot(gameId, relic.slot)} · ${escapeHtml(_stat(gameId, relic.main_stat))}</strong>
                <span>${escapeHtml(gameName(relic.name))}</span>
            </div>
            <span class="gear-row-stats">${_stats(gameId, relic.substats) || _say("sem substats", "no substats")}</span>
            <span class="gear-row-why">${escapeHtml(kind === "keep" ? tier : tMsg(relic.reason_msg, relic.reason))}</span>
            <span class="gear-row-who">${action}${wearer}</span>
        </li>`;
}

// Lista longa: mostra a primeira página e abre o resto sob demanda
const PAGE_SIZE = 15;

function _pagedList(id, rows) {
    const rest = rows.length - PAGE_SIZE;
    return `
        <ul class="gear-queue" id="${id}">${rows.slice(0, PAGE_SIZE).join("")}</ul>
        ${rest > 0 ? `<sakuga-button class="sk-sm farm-list-more" variant="secondary" data-gear-more="${id}">${_say(`Mostrar mais (${rest})`, `Show more (${rest})`)}</sakuga-button>` : ""}`;
}

function _bindPagedList(body, id, rows) {
    body.querySelector(`[data-gear-more="${id}"]`)?.addEventListener("click", (ev) => {
        body.querySelector(`#${id}`).insertAdjacentHTML("beforeend", rows.slice(PAGE_SIZE).join(""));
        ev.currentTarget.remove();
    });
}

window.loadTrashRelics = async (gameId, targetContainerId = "tab-trash-relics-body") => {
    const body = document.getElementById(targetContainerId);
    if (!body) return;
    body.innerHTML = _skeleton(4);
    try {
        const res = await fetch(`/api/relics/trash/${gameId}`);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = await res.json();
        if (!data.total_analyzed) {
            _renderEmpty(body, gameId, escapeHtml(window.t("finder_empty_title")), escapeHtml(window.t("finder_empty_desc")));
            return;
        }
        const trash = (data.trash_relics || []).map((r) => _pieceRow(gameId, r, "discard"));
        const keep = (data.coringa_relics || []).map((r) => _pieceRow(gameId, r, "keep"));
        body.innerHTML = `
            <header class="gear-queue-head">
                <h3>${_say("Trocar ou reciclar", "Replace or salvage")} <b>${data.trash_count}</b></h3>
                <span>${_say(`de ${data.total_analyzed} peças analisadas`, `of ${data.total_analyzed} pieces checked`)}</span>
            </header>
            ${trash.length
                ? _pagedList("gear-discard-list", trash)
                : `<p class="gear-queue-none">${_say("Nada para trocar: toda peça serve a quem usa ou a outro guia.", "Nothing to replace: every piece fits its wearer or another guide.")}</p>`}
            ${data.coringa_count ? `
            <details class="ins-fold gear-keep-fold">
                <summary>
                    <span class="ins-fold-title">${_say("Protegidas", "Protected")} (${data.coringa_count})</span>
                    <span class="ins-fold-info">${_say("off-pieces com CRIT alto ou main raro, não recicle", "off-pieces with high CRIT or a rare main, keep them")}</span>
                </summary>
                ${_pagedList("gear-keep-list", keep)}
            </details>` : ""}`;
        _bindPagedList(body, "gear-discard-list", trash);
        _bindPagedList(body, "gear-keep-list", keep);
        window.UiMotion?.applyStagger?.(body, "#gear-discard-list > .gear-row", 10);
    } catch (e) {
        console.error("Erro ao analisar relíquias:", e);
        _renderError(body, _say("Não foi possível analisar as peças", "Could not check your pieces"), () => window.loadTrashRelics(gameId, targetContainerId));
    }
};

// ==========================================================================
// SÍNTESE
// ==========================================================================
function _currentPiece(gameId, piece, expected) {
    if (!piece) return `<span class="gear-row-why is-bad">${escapeHtml(window.t("craft_piece_empty"))}</span>`;
    const score = piece.grade && piece.grade !== "N/A" ? `${piece.grade} ${piece.score.toLocaleString(_say("pt-BR", "en-US"))}` : "";
    const why = window.t(piece.main_ok ? "craft_piece_low_score" : "craft_piece_wrong_main");
    const gain = expected ? ` → ~${expected}` : "";
    return `
        <span class="gear-row-why ${piece.main_ok ? "" : "is-bad"}" title="${escapeHtml(gameName(piece.name))}">
            <b>${escapeHtml(_stat(gameId, piece.main))}</b>${score ? ` · ${escapeHtml(score)}${gain}` : ""}<br>${escapeHtml(why)}
        </span>`;
}

function _craftRow(gameId, rec, shared) {
    const own = (rec.recommended_substats || []).filter((s) => !shared.includes(s));
    return `
        <li class="gear-row is-craft">
            ${_icon(rec.character_icon)}
            <div class="gear-row-id">
                <strong>${_char(rec.character_name)}</strong>
                <span>${escapeHtml(tText(gameName(rec.target_set_name)))}</span>
            </div>
            <span class="gear-row-target"><b>${escapeHtml(window.translateSlotText(rec.slot_name))}</b> ${escapeHtml(_stat(gameId, rec.recommended_main_stat))}</span>
            <span class="gear-row-stats">${_stats(gameId, own) || (shared.length ? "" : "—")}</span>
            ${_currentPiece(gameId, rec.current_piece, rec.expected_score)}
        </li>`;
}

window.loadCraftRecommendations = async function(gameId) {
    window.currentTrashGame = gameId;
    const body = document.getElementById("tab-craft-recommendations-body");
    if (!body) return;
    body.innerHTML = _skeleton(5);
    try {
        const res = await fetch(`/api/relics/craft-recommendations/${gameId}`);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = await res.json();
        const recs = data.recommendations || [];
        if (!recs.length) {
            _renderEmpty(body, gameId, _say("Nenhum alvo de síntese", "No crafting target"),
                _say("Sincronize o jogo para comparar as peças equipadas com os guias.", "Sync the game to compare equipped pieces with the guides."));
            return;
        }
        const shared = (recs[0].recommended_substats || []).filter((s) => recs.every((r) => (r.recommended_substats || []).includes(s)));
        body.innerHTML = `
            <header class="gear-queue-head">
                <h3>${escapeHtml(tMsg(data.crafting_item_msg, data.crafting_item_name))}</h3>
                <span>${renderMarkdown(tMsg(data.summary_tip_msg, data.summary_tip)).replace(/<\/?p>/g, "")}</span>
                ${shared.length ? `<span class="gear-shared-subs">${_say("Substats para todos:", "Substats for all:")} <b>${_stats(gameId, shared)}</b></span>` : ""}
            </header>
            <div class="gear-craft-cols" aria-hidden="true">
                <span>${_say("Personagem", "Character")}</span><span>${_say("Fabricar", "Craft")}</span>
                <span>${shared.length ? _say("Mais", "Also") : "Substats"}</span><span>${_say("Peça atual → nota esperada", "Current piece → expected score")}</span>
            </div>
            <ol class="gear-queue" id="gear-craft-list">${recs.map((r) => _craftRow(gameId, r, shared)).join("")}</ol>`;
        window.UiMotion?.applyStagger?.(body, ".gear-row", 12);
    } catch (err) {
        console.error("Erro ao carregar recomendações de craft:", err);
        _renderError(body, _say("Não foi possível calcular a síntese", "Could not work out what to craft"), () => window.loadCraftRecommendations(gameId));
    }
};

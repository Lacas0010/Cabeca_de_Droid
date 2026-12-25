// Primeira dobra do #build-inspector: veredito, peças em grade e status com a meta ao lado (UX-13).

const USEFUL_WEIGHT = 0.35;

const _en = () => Boolean(window.isEn);
const _pick = (pt, en) => (_en() ? (en || pt) : (pt || en)) || "";
const _isWeakGrade = (grade) => /^[BCD]/.test(String(grade || "").toUpperCase());

/** true = útil, false = morto, null = guia sem pesos para julgar. */
function isSubUseful(sub, char) {
    const weights = char.recommended_weights || {};
    const priority = char.substats_priority || [];
    if (sub.stat_key && Object.keys(weights).length > 0) return (weights[sub.stat_key] || 0) > USEFUL_WEIGHT;
    if (sub.stat_key && priority.length > 0) return priority.includes(sub.stat_key);
    return null;
}

function _parseSubs(piece) {
    if (Array.isArray(piece.substats_detail) && piece.substats_detail.length > 0) return piece.substats_detail;
    return String(piece.sub || "").split(",")
        .map(s => s.trim())
        .filter(s => s && s.toLowerCase() !== "sem substatus")
        .map(s => {
            const [name, value = ""] = s.includes(":") ? s.split(":") : s.replace(")", "").split("(");
            return { name: name.trim(), value: value.trim() };
        });
}

function _slotIssue(compare, slot) {
    const key = window.getNormalizedSlot(slot);
    return (compare?.comparison_eval?.slots || []).find(s => s.status === "mismatch" && window.getNormalizedSlot(s.slot) === key) || null;
}

const _targetLabel = (issue) => window.sanitizeStatName(_pick(issue.target_pt, issue.target_en));

function _weakReason(piece, subs, char, issue) {
    if (issue) return window.t("ins_reason_main").replace("{stat}", _targetLabel(issue));
    const judged = subs.map(s => ({ s, ok: isSubUseful(s, char) })).filter(x => x.ok !== null);
    if (!judged.length) return "";
    const dead = judged.filter(x => !x.ok);
    if (dead.length >= 2) return window.t("ins_reason_dead").replace("{n}", dead.length).replace("{total}", judged.length);
    const procs = (list) => list.reduce((sum, x) => sum + Math.max(0, Number(x.s.procs) || 0), 0);
    return window.t("ins_reason_procs").replace("{n}", procs(judged.filter(x => x.ok))).replace("{total}", procs(judged));
}

function _pieceCard(piece, { char, gameId, issue, isWorst }) {
    const subs = _parseSubs(piece);
    const grade = piece.grade && piece.grade !== "N/A" ? piece.grade : "";
    const icon = piece.icon || `/assets/relics/${gameId}/${window.getSafeFileName(piece.name)}`;
    const reason = isWorst ? _weakReason(piece, subs, char, issue) : (issue ? window.t("ins_reason_main").replace("{stat}", _targetLabel(issue)) : "");
    const rows = subs.map(s => {
        const useful = isSubUseful(s, char);
        const procs = Math.max(0, Number(s.procs) || 0);
        const est = s.exact === false ? (_en() ? " (estimated)" : " (estimado)") : "";
        return `<div class="sub-item${useful === false ? " is-dead" : ""}"><span class="sub-label">${escapeHtml(window.sanitizeStatName(s.name))}</span>`
            + `<span class="sub-procs"${procs ? ` title="+${procs} proc${procs > 1 ? "s" : ""}${est}"` : ""}>${procs ? `+${procs}` : ""}</span>`
            + `<span class="sub-value">${escapeHtml(s.value || "")}</span></div>`;
    }).join("");
    return `<article class="relic-piece-row${isWorst ? " is-worst" : ""}" data-relic-grade="${escapeHtml(String(grade || "na").toLowerCase())}">
        <header class="piece-head">
            <img class="relic-piece-icon" src="${escapeHtml(icon)}" width="32" height="32" loading="lazy" decoding="async" alt="" onerror="this.style.visibility='hidden'">
            <div class="piece-id">
                <span class="piece-slot">${escapeHtml(window.translateSlotText(piece.slot) || "")}${isWorst ? ` <b class="piece-worst-tag">${window.t("ins_worst")}</b>` : ""}</span>
                <strong class="piece-main${issue ? " is-wrong" : ""}" title="${escapeHtml(piece.name || "")}">${escapeHtml(window.sanitizeStatName(piece.main))}</strong>
            </div>
            ${grade ? `<span class="piece-grade piece-grade-${grade.toLowerCase()}">${escapeHtml(grade)}<small>${escapeHtml(String(piece.score ?? ""))}</small></span>` : ""}
        </header>
        <div class="piece-subs-grid">${rows || `<span class="text-muted">${window.t("ins_no_subs")}</span>`}</div>
        ${reason ? `<p class="piece-reason">${escapeHtml(reason)}</p>` : ""}
    </article>`;
}

function _worstIndex(pieces) {
    if (pieces.length < 2) return -1;
    const scores = pieces.map(p => parseFloat(p.score) || 0);
    return scores.indexOf(Math.min(...scores));
}

/** Peças em 3×2; no Genshin o 6º espaço recebe arma e conjuntos. */
function renderInspectorPieces(pieces, char, gameId, compare = null) {
    const list = document.getElementById("ins-relic-pieces");
    if (!list) return;
    const worst = _worstIndex(pieces);
    list.innerHTML = pieces.length
        ? pieces.map((p, i) => _pieceCard(p, { char, gameId, issue: _slotIssue(compare, p.slot), isWorst: i === worst })).join("")
        : `<p class="ins-pieces-empty text-muted">${window.t("ins_no_pieces")}</p>`;
}

/** No Genshin arma e conjuntos ocupam o 6º espaço da grade; nos outros ficam na linha recolhida. */
function placeInspectorEquipment(gameId) {
    const inGrid = gameId === "genshin";
    const slot = document.getElementById("ins-equip-slot");
    const fold = document.getElementById("ins-weapon-fold");
    const equip = document.getElementById("ins-equip");
    if (!slot || !fold || !equip) return;
    (inGrid ? slot : fold.querySelector(".ins-fold-body")).appendChild(equip);
    slot.hidden = !inGrid;
    fold.hidden = inGrid;
}

const _cleanTarget = (txt) => String(txt || "").replace(/\s*\([^)]*\)/g, "").trim();

/** Meta que não saiu do guia do personagem recebe a marca de referência. */
function _referenceTag(source) {
    if (source !== "preset" && source !== "derived") return "";
    return ` <small class="stat-target-ref" title="${window.t(source === "preset" ? "ins_goal_preset_tip" : "ins_goal_derived_tip")}">${window.t("ins_goal_ref")}</small>`;
}

/** Status em lista: os que têm meta no guia primeiro, com a meta ao lado. */
function renderInspectorStats(stats, compare = null) {
    const grid = document.getElementById("ins-stats-grid");
    if (!grid) return;
    const rest = Object.entries(stats || {}).map(([k, v]) => ({ label: window.sanitizeStatName(k), value: String(v) }));
    if (!rest.length) {
        grid.innerHTML = `<p class="text-muted">${window.t("ins_no_stats")}</p>`;
        return;
    }
    const goals = (compare?.meta_radar?.axes || []).filter(ax => !(ax.tags || []).includes("baseline")).map(ax => {
        const label = window.sanitizeStatName(_pick(ax.label_pt, ax.label_en));
        const same = rest.filter(r => r.value === String(ax.actual_display));
        const hit = same.find(r => r.label === label) || (same.length === 1 ? same[0] : null);
        if (hit) rest.splice(rest.indexOf(hit), 1);
        return { label: hit?.label || label, value: String(ax.actual_display), target: _cleanTarget(ax.target_display), status: ax.status, source: ax.goal_source };
    });
    grid.innerHTML = [...goals, ...rest].map(r => `<div class="stat-row${r.target ? ` is-goal goal-${escapeHtml(r.status || "ok")}` : ""}">`
        + `<span class="stat-label" title="${escapeHtml(r.label)}">${escapeHtml(r.label)}</span>`
        + `<span class="stat-value">${escapeHtml(r.value)}</span>`
        + `<span class="stat-target">${r.target ? escapeHtml(r.target) + _referenceTag(r.source) : ""}</span></div>`).join("");
}

/** Uma troca só: main errado > peça vazia > peça fraca > status longe da meta > conjunto > arma. */
function pickMainSwap(pieces, maxSlots, compare) {
    const ev = compare?.comparison_eval;
    const say = (key, map) => Object.entries(map).reduce((txt, [k, v]) => txt.replace(`{${k}}`, v), window.t(key));
    const issue = (ev?.slots || []).find(s => s.status === "mismatch" && pieces.some(p => window.getNormalizedSlot(p.slot) === window.getNormalizedSlot(s.slot)));
    if (issue) return say("ins_swap_main", { slot: window.translateSlotText(issue.slot), stat: _targetLabel(issue) });
    if (pieces.length < maxSlots) return say("ins_swap_empty", { n: maxSlots - pieces.length });
    const weak = pieces[_worstIndex(pieces)];
    if (weak && _isWeakGrade(weak.grade)) return say("ins_swap_piece", { slot: window.translateSlotText(weak.slot), grade: weak.grade });
    const axis = (compare?.meta_radar?.axes || [])
        .filter(ax => ax.status === "low" && !(ax.tags || []).some(tag => tag === "baseline" || tag === "optional" || tag === "in_combat"))
        .sort((a, b) => (a.ratio_pct || 0) - (b.ratio_pct || 0))[0];
    if (axis) {
        return say("ins_swap_stat", {
            stat: window.sanitizeStatName(_pick(axis.label_pt, axis.label_en)),
            now: axis.actual_display, goal: _cleanTarget(axis.target_display)
        });
    }
    if (ev?.sets && Number(ev.sets.tier) === 0 && _pick(ev.sets.bis_set_pt, ev.sets.bis_set_en)) {
        return say("ins_swap_set", { name: _pick(ev.sets.bis_set_pt, ev.sets.bis_set_en) });
    }
    if (ev?.weapon && [0, 3].includes(Number(ev.weapon.tier)) && _pick(ev.weapon.bis_name_pt, ev.weapon.bis_name_en)) {
        return say("ins_swap_weapon", { name: _pick(ev.weapon.bis_name_pt, ev.weapon.bis_name_en) });
    }
    return "";
}

/** Mesma soma do Comparador Meta: arma 25 + conjuntos 25 + mains 30 + metas 20. */
function metaCompliance(compare) {
    const ev = compare?.comparison_eval;
    if (!ev) return null;
    const total = Number(ev.weapon?.score || 0) + Number(ev.sets?.score || 0) + Number(ev.slots_score || 0)
        + Number(compare.meta_radar?.summary?.benchmark_score_20 || 0);
    return Math.min(100, Math.max(0, Math.round(total)));
}

/** compare: undefined = carregando, null = guia indisponível. */
function renderInspectorVerdict({ grade, score, pieces, maxSlots, compare, subsSource }) {
    const el = document.getElementById("ins-verdict");
    if (!el) return;
    const none = !pieces.length || !grade || grade === "N/A";
    const pct = metaCompliance(compare);
    const swap = compare === undefined ? null : pickMainSwap(pieces, maxSlots, compare);
    const metaHtml = compare === undefined
        ? `<span class="skeleton-line ins-verdict-sk"></span>`
        : (pct === null ? window.t("ins_no_guide") : `<b>${pct}%</b> ${window.t("ins_of_meta")}`);
    const swapHtml = swap === null
        ? `<span class="skeleton-line ins-verdict-sk is-wide"></span>`
        : (swap ? `<i class="fa-solid fa-caret-down" aria-hidden="true"></i> ${escapeHtml(swap)}` : window.t("ins_swap_none"));
    el.innerHTML = `<span class="ins-verdict-grade piece-grade-${none ? "na" : escapeHtml(grade.toLowerCase())}">${none ? "—" : escapeHtml(grade)}<small>${none ? "" : escapeHtml(String(score))}</small></span>`
        + (!none && subsSource === "estimated" ? `<span class="ins-verdict-est" title="${window.t("ins_subs_estimated_tip")}">${window.t("ins_subs_estimated")}</span>` : "")
        + `<span class="ins-verdict-meta">${metaHtml}</span><span class="ins-verdict-swap${swap ? " has-swap" : ""}">${swapHtml}</span>`;
}

async function fetchInspectorCompare(gameId, name, signal) {
    try {
        const res = await fetch(`/api/compare/${gameId}/${encodeURIComponent(name)}`, { signal });
        return res.ok ? await res.json() : null;
    } catch (err) {
        if (err?.name === "AbortError") throw err;
        return null;
    }
}

window.InspectorDiagnosis = {
    renderPieces: renderInspectorPieces,
    renderStats: renderInspectorStats,
    renderVerdict: renderInspectorVerdict,
    placeEquipment: placeInspectorEquipment,
    fetchCompare: fetchInspectorCompare
};

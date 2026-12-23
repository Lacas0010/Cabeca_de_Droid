// ==========================================================================
// Módulo: gacha_plan.js
// Gacha → Planejar: uma frase editável responde "dá pra pegar?"
// ==========================================================================

const PLAN_DEBOUNCE_MS = 400;
const PLAN_DAY_OPTIONS = [7, 21, 42, 63];
const PLAN_SOURCES = { pass: false, bp: false, shop: true, events: true };
const PLAN_FIELDS = "#plan-target, #plan-target-rank, #plan-current-rank, #plan-days, #plan-date, #plan-phase, #plan-pulls, #plan-pity, #plan-guaranteed";

const _plan = {
    gameId: null, type: "character", chars: [], defaults: null, result: null,
    saved: null, pendingTarget: "", controller: null, calcController: null, timer: null, bound: false,
};

const _pEl = (id) => document.getElementById(id);
const _pInt = (id, fallback = 0) => {
    const n = parseInt(_pEl(id)?.value, 10);
    return Number.isFinite(n) ? n : fallback;
};
const _planBanners = () => (_plan.type === "weapon"
    ? _plan.defaults?.available_weapon_banners
    : _plan.defaults?.available_banners) || [];
const _planSame = (a, b) => String(a || "").toLowerCase() === String(b || "").toLowerCase();
const _planBannerOf = (name) => _planBanners().find(b => _planSame(b.character_name, name));

// ---- Memória por jogo: saldo, prazo e renda não voltam ao padrão a cada visita ----

function _planLoadSaved(gameId) {
    let raw = {};
    try { raw = JSON.parse(localStorage.getItem(`gacha_plan_${gameId}`) || "{}") || {}; } catch (_) { raw = {}; }
    return {
        type: raw.type === "weapon" ? "weapon" : "character",
        pulls: Math.max(0, parseInt(raw.pulls, 10) || 0),
        days: raw.days || "banner",
        sources: { ...PLAN_SOURCES, ...(raw.sources || {}) },
    };
}

function _planSave() {
    if (!_plan.gameId) return;
    try { localStorage.setItem(`gacha_plan_${_plan.gameId}`, JSON.stringify(_plan.saved)); } catch (_) { /* cota cheia */ }
}

// ---- Prazo ----

function _planBannerDays(name) {
    const banner = _planBannerOf(name);
    const end = banner?.end_at || (banner?.end_date ? `${banner.end_date}T23:59:00` : "");
    const ms = end ? new Date(end).getTime() - Date.now() : NaN;
    return Number.isFinite(ms) && ms > 0 ? Math.max(1, Math.min(180, Math.ceil(ms / 86400000))) : null;
}

function _planDays() {
    const val = _pEl("plan-days")?.value;
    if (val === "banner") return _planBannerDays(_pEl("plan-target")?.value) || 21;
    return Math.max(1, parseInt(val, 10) || 21);
}

function _planPaintDays() {
    const sel = _pEl("plan-days");
    if (!sel) return;
    const en = window.isEn;
    const bannerDays = _planBannerDays(_pEl("plan-target")?.value);
    const wanted = String(_plan.saved.days);
    const plural = (n) => (en ? `${n} day${n === 1 ? "" : "s"}` : `${n} dia${n === 1 ? "" : "s"}`);
    const opts = [];
    if (bannerDays) opts.push(["banner", en ? `${plural(bannerDays)} (banner ends)` : `${plural(bannerDays)} (fim do banner)`]);
    const days = [...PLAN_DAY_OPTIONS];
    const custom = parseInt(wanted, 10);
    if (custom && !days.includes(custom)) days.push(custom);
    days.sort((a, b) => a - b).forEach(d => opts.push([String(d), plural(d)]));
    sel.innerHTML = opts.map(([v, l]) => `<option value="${v}">${l}</option>`).join("");
    sel.value = opts.some(([v]) => v === wanted) ? wanted : (bannerDays ? "banner" : "21");
    _planPaintDate();
}

function _planPaintDate() {
    const input = _pEl("plan-date");
    if (!input) return;
    const iso = (ms) => {
        const d = new Date(ms);
        return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
    };
    input.min = iso(Date.now() + 86400000);
    input.value = iso(Date.now() + _planDays() * 86400000);
}

// ---- Alvo e cópias ----

function _planPaintTargets() {
    const sel = _pEl("plan-target");
    if (!sel) return;
    const en = window.isEn;
    const banners = _planBanners();
    const inBanner = (name) => banners.some(b => _planSame(b.character_name, name));
    const opt = (value, label) => `<option value="${escapeHtml(value)}">${escapeHtml(label)}</option>`;
    const group = (label, rows) => (rows.length ? `<optgroup label="${escapeHtml(label)}">${rows.join("")}</optgroup>` : "");
    const generic = _plan.type === "weapon"
        ? (en ? "Next limited weapon" : "Próxima arma limitada")
        : (en ? "Next limited character" : "Próximo personagem limitado");
    const chars = _plan.type === "weapon" ? [] : _plan.chars.filter(c => !inBanner(c.name));
    sel.innerHTML = group(en ? "On banner now" : "No banner agora", banners.map(b => opt(b.character_name, b.character_name)))
        + `<option value="${escapeHtml(generic)}" data-generic>${escapeHtml(generic)}</option>`
        + group(en ? "Not owned" : "Não possui", chars.filter(c => !c.owned).map(c => opt(c.name, c.name)))
        + group(en ? "In your roster" : "No seu roster", chars.filter(c => c.owned).map(c => opt(c.name, `${c.name} (${c.rank_str || ""})`)));

    const wanted = _plan.pendingTarget || _plan.defaults?.active_banner_character;
    const match = [...sel.options].find(o => (wanted === "*" ? "generic" in o.dataset : _planSame(o.value, wanted)));
    _plan.pendingTarget = "";
    sel.value = (match || sel.options[0])?.value ?? "";
}

function _planPaintRanks() {
    const terms = window.getGachaTerms(_plan.gameId, _plan.type);
    const en = window.isEn;
    const name = _pEl("plan-target").value;
    const char = _plan.type === "weapon" ? null : _plan.chars.find(c => _planSame(c.name, name));
    const owned = char?.owned ? Math.max(0, Number(char.current_rank) || 0) : -1;
    const label = (r) => `${terms.prefix}${_plan.type === "weapon" ? r.val + 1 : r.val}`;
    _pEl("plan-current-rank").innerHTML = `<option value="-1">${en ? "no copies" : "nenhuma cópia"}</option>`
        + terms.ranks.map(r => `<option value="${r.val}">${label(r)}</option>`).join("");
    _pEl("plan-current-rank").value = String(owned);
    _pEl("plan-target-rank").innerHTML = ""; // alvo novo começa na próxima cópia
    _planPaintTargetRank();

    const icon = _pEl("plan-target-icon");
    const src = char?.icon || _planBannerOf(name)?.character_info?.icon || "";
    icon.hidden = !src;
    if (src) icon.src = src;
}

function _planPaintTargetRank() {
    const terms = window.getGachaTerms(_plan.gameId, _plan.type);
    const cur = _pInt("plan-current-rank", -1);
    const sel = _pEl("plan-target-rank");
    const prev = parseInt(sel.value, 10);
    const open = terms.ranks.filter(r => r.val > cur);
    sel.innerHTML = (open.length ? open : terms.ranks.slice(-1))
        .map(r => `<option value="${r.val}">${terms.prefix}${_plan.type === "weapon" ? r.val + 1 : r.val}</option>`).join("");
    if (prev > cur) sel.value = String(prev);
}

function _planPaintPity() {
    const d = _plan.defaults || {};
    const weapon = _plan.type === "weapon";
    _pEl("plan-pity").value = String((weapon ? d.weapon_pity : d.character_pity) ?? d.current_pity ?? 0);
    const guaranteed = Boolean((weapon ? d.weapon_guaranteed : d.character_guaranteed) ?? d.is_guaranteed);
    const sel = _pEl("plan-guaranteed");
    sel.innerHTML = `<option value="false">${weapon ? "75/25" : "50/50"}</option><option value="true">${window.isEn ? "guaranteed" : "garantido"}</option>`;
    sel.value = String(guaranteed);
    _planMarkPitySource();
}

/** Mostra o botão de voltar só quando o valor digitado difere do histórico. */
function _planMarkPitySource() {
    const d = _plan.defaults || {};
    const weapon = _plan.type === "weapon";
    const pity = (weapon ? d.weapon_pity : d.character_pity) ?? d.current_pity ?? 0;
    const guaranteed = Boolean((weapon ? d.weapon_guaranteed : d.character_guaranteed) ?? d.is_guaranteed);
    _pEl("plan-pity-reset").hidden = _pInt("plan-pity") === pity && _pEl("plan-guaranteed").value === String(guaranteed);
}

function _planPaintType() {
    document.querySelectorAll("#plan-type [data-plan-type]").forEach(btn => {
        const active = btn.dataset.planType === _plan.type;
        btn.classList.toggle("active", active);
        btn.setAttribute("aria-pressed", String(active));
    });
    _pEl("plan-pity").max = _plan.type === "weapon" ? "79" : "89";
}

function _planPaintBanner() {
    const idx = _planBanners().findIndex(b => _planSame(b.character_name, _pEl("plan-target").value));
    _pEl("plan-banner-fold").hidden = _planBanners().length === 0;
    if (_plan.defaults) window.renderActiveBannerCard(_plan.defaults, Math.max(0, idx), _plan.type);
}

// ---- Resultado ----

function _planVerdict(rate) {
    const en = window.isEn;
    if (rate >= 95) return ["is-green", en ? "LOCKED" : "SEGURO"];
    if (rate >= 75) return ["is-accent", en ? "FAVORED" : "FAVORÁVEL"];
    if (rate >= 45) return ["is-amber", en ? "COIN FLIP" : "MOEDA AO AR"];
    return ["is-red", en ? "RISKY" : "ARRISCADO"];
}

function _planPaintBar(data) {
    const host = _pEl("plan-bar");
    const en = window.isEn;
    const terms = window.getGachaTerms(_plan.gameId, _plan.type);
    const worst = Math.max(1, data.worst_case_pulls);
    const have = data.total_projected_pulls;
    const max = Math.max(worst, have);
    const pct = (n) => Math.max(0, Math.min(100, (n / max) * 100));
    const firstFive = terms.maxPity + 1 - data.current_pity;
    const mark = (n, label, cls) => `<span class="plan-mark ${cls}" style="--at:${pct(n).toFixed(2)}%"><b>${label}</b> ${n}</span>`;
    host.innerHTML = `
        <div class="plan-marks is-above">${mark(have, en ? "you have" : "tenho", "is-have")}</div>
        <div class="plan-track">
            <i class="plan-fill is-projected" style="--w:${pct(have).toFixed(2)}%"></i>
            <i class="plan-fill is-now" style="--w:${pct(data.current_pulls).toFixed(2)}%"></i>
            ${firstFive < worst ? `<i class="plan-tick" style="--at:${pct(firstFive).toFixed(2)}%"></i>` : ""}
            <i class="plan-tick is-worst" style="--at:${pct(worst).toFixed(2)}%"></i>
        </div>
        <div class="plan-marks">
            ${firstFive < worst ? mark(firstFive, data.is_guaranteed ? (en ? "1st copy" : "1ª cópia") : (_plan.type === "weapon" ? "75/25" : "50/50"), "") : ""}
            ${mark(worst, en ? "guarantee" : "garantia", "is-worst")}
        </div>`;
}

function _planPaintDistribution(data, odds) {
    const en = window.isEn;
    const terms = window.getGachaTerms(_plan.gameId, _plan.type);
    const offset = _plan.type === "weapon" ? 1 : 0;
    _pEl("tab-gacha-dist-list").innerHTML = Object.entries(data.distribution || {}).map(([key, value]) => {
        const copies = parseInt(key.match(/\d+/)?.[0] || "0", 10);
        const goal = copies >= data.needed_new_copies;
        const label = copies === 0
            ? (en ? "No copies" : "Nenhuma cópia")
            : `${terms.prefix}${data.current_rank + copies + offset}${goal ? (en ? " (goal)" : " (meta)") : ""}`;
        return `<div class="plan-dist-row ${goal ? "is-goal" : ""}"><span>${label}</span><i><b style="--w:${value}%"></b></i><strong>${value}%</strong></div>`;
    }).join("");
    const pct = odds?.percentiles || {};
    ["p25", "p50", "p75", "p90"].forEach(k => { _pEl(`tab-gacha-${k}`).textContent = pct[k] ?? "—"; });
    const avg = odds?.avg_pulls_spent;
    const cost = avg ? Math.round(avg * terms.gemCostPerPull).toLocaleString(en ? "en-US" : "pt-BR") : "";
    _pEl("plan-avg").textContent = avg
        ? (en ? `When it lands, it costs ${avg} pulls on average (~${cost} ${terms.currency}).` : `Quando sai, custa ${avg} tiros em média (~${cost} ${terms.currency}).`)
        : "";
}

function _planPaintIncome(data) {
    const en = window.isEn;
    const inc = data.income_breakdown || {};
    const rows = [
        [en ? "Saved now" : "Guardado agora", inc.current_pulls, true],
        [en ? "Daily missions" : "Missões diárias", inc.daily_f2p?.pulls, true],
        [en ? "Monthly pass" : "Passe mensal", inc.daily_pass?.pulls, inc.daily_pass?.active],
        [en ? "Battle pass" : "Passe de batalha", inc.battle_pass?.pulls, inc.battle_pass?.active],
        [en ? "Monthly shop" : "Loja mensal", inc.shop_resets?.pulls, inc.shop_resets?.pulls > 0],
        [en ? "Events" : "Eventos", inc.events?.pulls, inc.events?.pulls > 0],
        ["Endgame", inc.endgame?.pulls, inc.endgame?.pulls > 0],
    ].filter(r => r[2]);
    _pEl("plan-income-list").innerHTML = rows.map(([label, pulls]) =>
        `<div class="plan-income-row"><span>${label}</span><strong>${pulls ?? 0}</strong></div>`).join("")
        + `<div class="plan-income-row is-total"><span>Total</span><strong>${data.total_projected_pulls}</strong></div>`;
}

function _planPaintResult(data, odds) {
    const en = window.isEn;
    const rate = Number(data.success_rate) || 0;
    const [cls, txt] = _planVerdict(rate);
    const lbl = _pEl("tab-gacha-chance-lbl");
    lbl.textContent = `${data.success_rate}%`;
    lbl.className = `plan-chance ${cls}`;
    const stamp = _pEl("tab-gacha-verdict-stamp");
    stamp.className = `rpg-stamp ${cls}`;
    stamp.innerHTML = `<span>${txt}</span>`;
    const future = Math.max(0, data.total_projected_pulls - data.current_pulls);
    _pEl("plan-future").textContent = `~${future}`;

    const missing = data.pulls_needed_for_guarantee;
    const notes = [missing > 0
        ? (en ? `Full guarantee: ${missing} pulls short` : `Garantia total: faltam ${missing} tiros`)
        : (en ? "Full guarantee covered" : "Garantia total coberta")];
    if (data.f2p_pure_success_rate !== data.success_rate) {
        notes.push(en ? `without events or passes: ${data.f2p_pure_success_rate}%` : `sem eventos nem passes: ${data.f2p_pure_success_rate}%`);
    }
    _pEl("plan-note").textContent = notes.join(" · ");
    _planPaintBar(data);
    _planPaintDistribution(data, odds);
    _planPaintIncome(data);
    _pEl("btn-save-forecast-goal").disabled = false;
    _pEl("plan-result").classList.remove("is-stale");
}

async function _planPost(url, body, signal) {
    const res = await fetch(url, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal,
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res.json();
}

async function calculatePlan() {
    clearTimeout(_plan.timer);
    if (!_plan.defaults) return;
    _plan.calcController?.abort();
    const { signal } = _plan.calcController = new AbortController();
    const src = _plan.saved.sources;
    const base = {
        game_id: _plan.gameId,
        banner_type: _plan.type,
        current_pity: Math.max(0, _pInt("plan-pity")),
        is_guaranteed: _pEl("plan-guaranteed").value === "true",
        current_rank: _pInt("plan-current-rank", -1),
        target_rank: _pInt("plan-target-rank"),
    };
    try {
        const data = await _planPost("/api/gacha/forecast/calculate", {
            ...base,
            character_name: _pEl("plan-target").value,
            current_pulls: Math.max(0, _pInt("plan-pulls")),
            target_days: _planDays(),
            has_daily_pass: src.pass,
            has_battle_pass: src.bp,
            include_shop_resets: src.shop,
            include_events_estimate: src.events,
            include_endgame_resets: src.events,
        }, signal);
        // Percentis só interessam com a distribuição aberta
        const odds = _pEl("plan-dist-fold").open
            ? await _planPost("/api/gacha/calculate", { ...base, pulls_available: data.total_projected_pulls, char_name: data.character_name }, signal)
            : null;
        if (signal.aborted) return;
        _plan.result = data;
        _plan.odds = odds;
        _planPaintResult(data, odds);
    } catch (err) {
        if (err?.name === "AbortError") return;
        console.error("Erro no planejamento de gacha:", err);
        window.showToast?.(window.t("gacha_sim_error"), "error", { label: window.t("btn_try_again"), onClick: calculatePlan });
    }
}

function schedulePlan() {
    _pEl("plan-result").classList.add("is-stale");
    clearTimeout(_plan.timer);
    _plan.timer = setTimeout(calculatePlan, PLAN_DEBOUNCE_MS);
}

// ---- Carga e eventos ----

async function loadPlan(gameId, { type } = {}) {
    if (!_pEl("plan-target")) return;
    _planBind();
    if (gameId !== _plan.gameId) {
        _plan.gameId = gameId;
        _plan.saved = _planLoadSaved(gameId);
        _plan.type = _plan.saved.type;
        _plan.defaults = null;
        _plan.result = null;
        _pEl("tab-gacha-chance-lbl").textContent = "—";
        _pEl("plan-bar").innerHTML = "";
        _pEl("plan-note").textContent = "";
        _pEl("btn-save-forecast-goal").disabled = true;
    }
    if (type) {
        _plan.type = type;
        _plan.saved.type = type;
        _planSave();
    }
    _plan.controller?.abort();
    const { signal } = _plan.controller = new AbortController();
    _planPaintType();
    _pEl("plan-pulls").value = String(_plan.saved.pulls);
    Object.keys(PLAN_SOURCES).forEach(k => {
        const box = document.querySelector(`#plan-sources [data-plan-source="${k}"]`);
        if (box) box.checked = _plan.saved.sources[k];
    });
    syncPlanIcons();
    try {
        const get = (url) => fetch(url, { signal }).then(r => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); });
        const [chars, defaults] = await Promise.all([
            get(`/api/gacha/characters/${gameId}`),
            get(`/api/gacha/defaults/${gameId}?banner_type=${_plan.type}`),
        ]);
        if (signal.aborted) return;
        _plan.chars = chars.characters || [];
        _plan.defaults = defaults;
        _pEl("plan-phase").value = Number(defaults.banner_phase) === 2 ? "2" : "1";
        _planPaintTargets();
        _planPaintRanks();
        _planPaintPity();
        _planPaintDays();
        _planPaintBanner();
        await calculatePlan();
    } catch (err) {
        if (err?.name === "AbortError") return;
        console.error("Erro ao carregar o planejamento:", err);
        window.showToast?.(window.t("plan_load_error"), "error", { label: window.t("btn_try_again"), onClick: () => loadPlan(gameId) });
    }
}

function setPlanTarget(name) {
    const sel = _pEl("plan-target");
    const match = [...sel.options].find(o => _planSame(o.value, name));
    if (!match) return;
    sel.value = match.value;
    sel.dispatchEvent(new Event("change", { bubbles: true }));
}

function _planOnField(e) {
    const id = e.target.id;
    if (id === "plan-target") {
        _planPaintRanks();
        _planPaintDays();
        _planPaintBanner();
    } else if (id === "plan-current-rank") {
        _planPaintTargetRank();
    } else if (id === "plan-days") {
        _plan.saved.days = e.target.value;
        _planPaintDate();
        _planSave();
    } else if (id === "plan-date") {
        if (!e.target.value) return;
        const ms = new Date(`${e.target.value}T12:00:00`).getTime() - Date.now();
        _plan.saved.days = Math.max(1, Math.min(180, Math.round(ms / 86400000)));
        _planPaintDays();
        _planSave();
    } else if (id === "plan-pulls") {
        _plan.saved.pulls = Math.max(0, _pInt("plan-pulls"));
        _planSave();
    } else if (id === "plan-pity" || id === "plan-guaranteed") {
        _planMarkPitySource();
    } else if (id === "plan-phase") {
        return;
    }
    schedulePlan();
}

function _planBind() {
    if (_plan.bound) return;
    _plan.bound = true;
    document.querySelectorAll(PLAN_FIELDS).forEach(el => {
        el.addEventListener(el.type === "number" ? "input" : "change", _planOnField);
    });
    _pEl("plan-type").addEventListener("click", (e) => {
        const btn = e.target.closest("[data-plan-type]");
        if (btn && btn.dataset.planType !== _plan.type) loadPlan(_plan.gameId, { type: btn.dataset.planType });
    });
    _pEl("plan-pity-reset").addEventListener("click", () => { _planPaintPity(); schedulePlan(); });
    _pEl("plan-sources").addEventListener("change", (e) => {
        const box = e.target.closest("[data-plan-source]");
        if (!box) return;
        _plan.saved.sources[box.dataset.planSource] = Boolean(box.checked);
        _planSave();
        schedulePlan();
    });
    _pEl("plan-dist-fold").addEventListener("toggle", (e) => {
        if (e.target.open && !_plan.odds) calculatePlan();
    });
    _pEl("gacha-roadmap-panel").addEventListener("toggle", (e) => {
        if (e.target.open) prefillRoadmap();
    });
    _pEl("btn-save-forecast-goal").addEventListener("click", savePlanGoal);
}

/** A fila parte do mesmo saldo, pity e renda da frase. */
function prefillRoadmap() {
    const d = _plan.defaults || {};
    const inc = _plan.result?.income_breakdown;
    _pEl("rm-initial-pulls").value = String(_pInt("plan-pulls"));
    if (inc) _pEl("rm-monthly-income").value = String(Math.round((inc.total_future_pulls / _plan.result.target_days) * 30));
    _pEl("rm-char-pity").value = String(d.character_pity ?? 0);
    _pEl("rm-weap-pity").value = String(d.weapon_pity ?? 0);
    _pEl("rm-char-guar").checked = Boolean(d.character_guaranteed);
    _pEl("rm-weap-guar").checked = Boolean(d.weapon_guaranteed);
    if (!window._roadmapTargets.length) {
        window._roadmapTargets.push({ name: _pEl("plan-target").value, banner_type: _plan.type, copies: 1, days_until: 0 });
        window.addRoadmapTarget();
    } else {
        window.renderRoadmapTargets();
    }
}

window.applyQuickResourcesToPlan = function() {
    const total = window.recalcQuickResources();
    _pEl("plan-pulls").value = String(total);
    _plan.saved.pulls = total;
    _planSave();
    schedulePlan();
};

async function savePlanGoal() {
    const data = _plan.result;
    if (!data) return;
    const btn = _pEl("btn-save-forecast-goal");
    btn.disabled = true;
    const now = new Date();
    const phase = _pInt("plan-phase", 1);
    const banner = _pEl("plan-days").value === "banner" ? _planBannerOf(data.character_name) : null;
    let target = banner?.end_at ? new Date(banner.end_at) : null;
    if (!target) {
        const sched = window.getBannerScheduleTime(data.game_id, phase);
        target = new Date(now.getTime() + data.target_days * 86400000);
        target.setHours(sched.hour, sched.minute, 0, 0);
    }
    try {
        await _planPost("/api/gacha/goals", {
            game_id: data.game_id,
            character_name: data.character_name,
            target_rank_str: data.target_rank_str,
            current_pulls: data.current_pulls,
            current_pity: data.current_pity,
            is_guaranteed: data.is_guaranteed,
            target_days: data.target_days,
            has_daily_pass: Boolean(data.income_breakdown?.daily_pass?.active),
            success_rate: data.success_rate,
            projected_pulls: data.total_projected_pulls,
            notes: "",
            created_at: now.toISOString(),
            target_date: target.toISOString(),
            banner_phase: phase,
        });
        window.showToast?.(window.t("plan_goal_saved").replace("{name}", data.character_name), "success");
        window.loadGachaGoals?.("all");
    } catch (err) {
        console.error("Erro ao salvar meta:", err);
        window.showToast?.(window.t("plan_goal_error"), "error", { label: window.t("btn_try_again"), onClick: savePlanGoal });
    } finally {
        btn.disabled = false;
    }
}

function syncPlanIcons() {
    const host = _pEl("gacha-pulls-ticket-icon");
    if (host && window.renderResourceIcon) host.innerHTML = window.renderResourceIcon(_plan.gameId, "ticket", { size: 18 });
    document.querySelectorAll("#gacha-view-plan .gacha-btn-ticket-icon").forEach(img => {
        img.style.display = "";
        img.src = window.getResourceIconUrl(_plan.gameId, "ticket");
    });
}

/** Abre Planejar já com o alvo escolhido em outra tela. */
window.prefillGachaBannerTarget = async function(gameId, characterName = "", bannerType = "character") {
    const game = String(gameId || "genshin").toLowerCase().trim();
    _plan.pendingTarget = String(characterName || "").trim();
    if (window.activeGachaSub !== "plan") window.switchGachaTab("plan", { load: false });
    await loadPlan(game, { type: bannerType === "weapon" ? "weapon" : "character" });
};

window.addEventListener("app:languageChanged", () => {
    if (!_plan.defaults) return;
    const chosen = _pEl("plan-target").selectedOptions[0];
    _plan.pendingTarget = chosen && "generic" in chosen.dataset ? "*" : _pEl("plan-target").value;
    const rank = _pEl("plan-target-rank").value;
    const current = _pEl("plan-current-rank").value;
    const pity = _pEl("plan-pity").value;
    const guaranteed = _pEl("plan-guaranteed").value;
    _planPaintTargets();
    _planPaintRanks();
    _pEl("plan-current-rank").value = current;
    _planPaintTargetRank();
    _pEl("plan-target-rank").value = rank;
    _planPaintPity();
    _pEl("plan-pity").value = pity;
    _pEl("plan-guaranteed").value = guaranteed;
    _planMarkPitySource();
    _planPaintDays();
    _planPaintBanner();
    if (_plan.result) _planPaintResult(_plan.result, _plan.odds);
});

window.GachaPlan = {
    load: loadPlan,
    calculate: calculatePlan,
    setTarget: setPlanTarget,
    current: () => ({
        gameId: _plan.gameId,
        type: _plan.type,
        target: _pEl("plan-target")?.value || "",
        pity: _pInt("plan-pity"),
        guaranteed: _pEl("plan-guaranteed")?.value === "true",
    }),
};

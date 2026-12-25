// ==========================================================================
// Módulo: home_now.js
// Quadro do dia: energia, pendências, farm e próximo reset por jogo,
// linha do tempo de resets e banners e HUD vivo (energia no seletor de jogo)
// Cabeça de Droid - Vanilla ES6 Module
// ==========================================================================

const HOUR_MS = 3600000;
const DAY_MS = 24 * HOUR_MS;
const URGENT_MS = 2 * DAY_MS;
const PENDING_MODE_MS = 7 * DAY_MS;
const FARM_FIRST_LEVEL = 2;
const GAMES = ["zzz", "genshin", "hsr"];
const GAME_LABEL = { zzz: "ZZZ", genshin: "Genshin", hsr: "HSR" };

const _orders = {};
const _wasFull = {};
let _notes = null;
let _radar = null;
let _radarFailed = false;
let _ordersLang = null;

const _say = (pt, en) => (window.isEn ? en : pt);
const _byId = (id) => document.getElementById(id);

function _setText(id, text) {
    const el = _byId(id);
    if (el) el.textContent = text;
}

function _shortTime(ms) {
    const days = Math.floor(ms / DAY_MS);
    const hours = Math.floor((ms % DAY_MS) / HOUR_MS);
    if (days >= 7) return `${days}d`;
    if (days > 0) return hours ? `${days}d ${hours}h` : `${days}d`;
    return hours > 0 ? `${hours}h` : `${Math.max(1, Math.floor(ms / 60000))}min`;
}

function _clock(ms) {
    const date = new Date(ms);
    const locale = window.isEn ? "en-US" : "pt-BR";
    const time = date.toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit", hour12: false });
    if (date.toDateString() === new Date().toDateString()) return time;
    if (date.toDateString() === new Date(Date.now() + DAY_MS).toDateString()) return _say(`amanhã ${time}`, `tomorrow ${time}`);
    return `${date.toLocaleDateString(locale, { day: "2-digit", month: "2-digit" })} ${time}`;
}

// ==========================================================================
// ENERGIA
// ==========================================================================

/** Energia projetada para agora. A HoYoLAB não diz desde quando está cheia; o último horário previsto fica salvo. */
function energyState(game, notes) {
    const max = Number(notes?.max_energy) || 0;
    if (!max) return null;
    const key = `hud_energy_full_at_${game}_${notes.uid || ""}`;
    let current = Number(notes.current_energy) || 0;
    let fullAt = Date.parse(notes.full_at || notes.extra_info?.full_at || "") || 0;
    if (current < max && fullAt > Date.now()) {
        const read = Date.parse(notes.updated_at || "") || Date.now();
        const perUnit = (fullAt - read) / (max - current);
        if (perUnit > 0) current = Math.max(current, Math.floor(max - (fullAt - Date.now()) / perUnit));
        localStorage.setItem(key, String(fullAt));
    } else if (current < max && fullAt) {
        current = max;
        localStorage.setItem(key, String(fullAt));
    } else if (current >= max) {
        fullAt = Number(localStorage.getItem(key)) || 0;
    }
    const isFull = current >= max;
    if (isFull && fullAt > Date.now()) fullAt = 0;
    const pct = Math.min(1, current / max);
    let detail = "";
    if (isFull) {
        const since = fullAt ? _shortTime(Date.now() - fullAt) : "";
        detail = since ? _say(`cheia há ${since}`, `full for ${since}`) : _say("cheia", "full");
    } else if (fullAt) {
        detail = _say(`lota ${_clock(fullAt)}`, `full ${_clock(fullAt)}`);
    }
    return { current, max, pct, isFull, isHigh: !isFull && pct >= 0.9, detail };
}

function _paintEnergy(el, state) {
    if (!el) return;
    el.style.transform = `scaleX(${(state?.pct || 0).toFixed(4)})`;
    el.classList.toggle("is-full", Boolean(state?.isFull));
    el.classList.toggle("is-high", Boolean(state?.isHigh));
}

function _renderEnergy(game, state) {
    const value = _byId(`lbl-${game}-val`);
    if (!value) return;
    value.classList.remove("skeleton-value");
    value.textContent = state ? `${state.current}/${state.max}` : "—";
    const time = _byId(`lbl-${game}-time`);
    time.textContent = state ? state.detail : _say("sem dados da HoYoLAB", "no HoYoLAB data");
    time.classList.toggle("is-full", Boolean(state?.isFull));
    time.classList.toggle("is-high", Boolean(state?.isHigh));
    _paintEnergy(_byId(`energy-bar-fill-${game}`), state);
}

// ==========================================================================
// PENDÊNCIAS
// ==========================================================================
function _finishedExpeditions(list) {
    return list.filter((exp) => String(exp.status || "").toLowerCase().includes("finish")
        || (Boolean(exp.finish_at) && Date.parse(exp.finish_at) <= Date.now())).length;
}

function _expeditionTasks(info, slots) {
    if (!Array.isArray(info.expeditions) || !slots) return [];
    const ready = _finishedExpeditions(info.expeditions);
    if (ready) return [{ key: "expeditions", urgent: true, text: _say(ready === 1 ? "1 expedição pronta" : `${ready} expedições prontas`, `${ready} expedition${ready > 1 ? "s" : ""} ready`) }];
    const free = slots - info.expeditions.length;
    return free > 0 ? [{ key: "expeditions", text: _say("Enviar expedições", "Dispatch expeditions"), meta: `${info.expeditions.length}/${slots}` }] : [];
}

/** Linha "feito/total" que some quando completa. */
function _progressTask(pt, en, done, total, weekly = false) {
    const cur = Number(done) || 0;
    const max = Number(total) || 0;
    if (!max || cur >= max) return [];
    const fmt = (n) => n.toLocaleString(window.isEn ? "en-US" : "pt-BR");
    return [{ key: pt, text: _say(pt, en), meta: `${fmt(cur)}/${fmt(max)}`, weekly }];
}

const NOTE_TASKS = {
    genshin(info) {
        const tasks = _progressTask("Comissões", "Commissions", info.completed_commissions, info.max_commissions);
        if (!tasks.length && info.max_commissions && info.claimed_commission_reward === false) {
            tasks.push({ key: "katheryne", text: _say("Resgatar bônus da Katheryne", "Claim Katheryne's bonus") });
        }
        tasks.push(..._expeditionTasks(info, info.max_expeditions));
        if (info.transformer_available && Number(info.transformer_seconds) <= 0) {
            tasks.push({ key: "transformer", text: _say("Transformador Paramétrico pronto", "Parametric Transformer ready"), weekly: true });
        }
        if (info.max_realm_currency && info.current_realm_currency / info.max_realm_currency >= 0.9) {
            tasks.push({ key: "teapot", urgent: true, text: _say("Moedas do Bule quase cheias", "Teapot currency nearly full"), meta: `${info.current_realm_currency}/${info.max_realm_currency}` });
        }
        const bosses = Number(info.max_resin_discounts) || 0;
        tasks.push(..._progressTask("Chefes semanais", "Weekly bosses", bosses - (Number(info.remaining_resin_discounts) || 0), bosses, true));
        return tasks;
    },
    hsr(info) {
        const echoes = Number(info.max_weekly_discounts) || 0;
        return [
            ..._progressTask("Treino diário", "Daily training", info.current_train_score, info.max_train_score),
            ..._expeditionTasks(info, info.total_expedition_num),
            ...(info.is_reserve_stamina_full ? [{ key: "reserve", urgent: true, text: _say("Reserva de Poder cheia", "Power reserve full") }] : []),
            ..._progressTask("Eco da Guerra", "Echo of War", echoes - (Number(info.remaining_weekly_discounts) || 0), echoes, true),
            ..._progressTask("Universo Simulado / Divergente", "Simulated / Divergent Universe", info.current_rogue_score, info.max_rogue_score, true),
        ];
    },
    zzz(info) {
        const store = String(info.video_store_state || "").toUpperCase();
        const tasks = _progressTask("Engajamento", "Engagement", info.engagement, info.max_engagement);
        if (info.scratch_card_completed === false) tasks.push({ key: "scratch", text: _say("Raspadinha", "Scratch card") });
        if (info.coffee_state === "available") tasks.push({ key: "coffee", text: _say("Café diário", "Daily coffee"), meta: "+60" });
        if (store.includes("DONE") || store.includes("REVENUE_AVAILABLE")) tasks.push({ key: "store", text: _say("Receita da Locadora", "Video store revenue") });
        else if (/SALESTATENO|WAITING_TO_OPEN|CLOSED/.test(store)) tasks.push({ key: "store", text: _say("Abrir a Locadora", "Open the video store") });
        tasks.push(..._progressTask("Cavidade Zero", "Hollow Zero", info.hollow_zero_bounty_current, info.hollow_zero_bounty_max, true));
        return tasks;
    },
};

function _modeName(name) {
    return window.formatEndgameModeName?.(name) || name;
}

/** Pendências do dia de um jogo, da mais urgente para a semanal, com as já marcadas em `done`. */
function _dayTasks(game) {
    const info = _notes?.[game]?.extra_info;
    const tasks = info ? NOTE_TASKS[game](info) : [];
    (_radar?.items || []).forEach((mode) => {
        const left = Date.parse(mode.reset_at) - Date.now();
        if (mode.game_id !== game || mode.status === "completed" || !(left > 0 && left < PENDING_MODE_MS)) return;
        tasks.push({
            key: `mode-${mode.id}`,
            text: _modeName(mode.name),
            meta: _shortTime(left),
            urgent: left < URGENT_MS,
            modeId: mode.id,
        });
    });
    const rank = (task) => (task.urgent ? 0 : task.weekly ? 2 : 1);
    const { done } = window.DayStamp.readDay(game);
    return tasks.sort((a, b) => rank(a) - rank(b)).map((task) => ({ ...task, done: done.includes(task.key) }));
}

/** Pendências abertas. A coluna do Início e o contador do HUD usam esta lista. */
function collectPending(game) {
    return _dayTasks(game).filter((task) => !task.done);
}

function _taskRow(game, task) {
    const li = document.createElement("li");
    li.className = `day-task${task.urgent ? " is-urgent" : ""}${task.modeId ? " is-link" : ""}${task.done ? " is-done" : ""}`;
    li.innerHTML = `<span class="day-task-box" role="checkbox" tabindex="0" aria-checked="${Boolean(task.done)}" aria-label="${escapeHtml(task.text)}"></span>`
        + `<span class="day-task-text">${escapeHtml(task.text)}</span>`
        + (task.weekly ? `<span class="day-task-scope">${_say("semanal", "weekly")}</span>` : "")
        + (task.meta ? `<span class="day-task-meta">${escapeHtml(task.meta)}</span>` : "");
    const box = li.querySelector(".day-task-box");
    const toggle = (e) => {
        e.stopPropagation();
        _setTaskDone(game, task, !task.done, li);
    };
    box.addEventListener("click", toggle);
    box.addEventListener("keydown", (e) => {
        if (e.key !== " " && e.key !== "Enter") return;
        e.preventDefault();
        toggle(e);
    });
    if (task.modeId) {
        const link = li.querySelector(".day-task-text");
        const open = () => window.navigateToEndgameMode?.(game, task.modeId);
        link.tabIndex = 0;
        link.setAttribute("role", "button");
        li.addEventListener("click", open);
        link.addEventListener("keydown", (e) => { if (e.key === "Enter") open(); });
    }
    return li;
}

/** Marca à mão uma pendência que a HoYoLAB ainda não atualizou. Vale até o reset diário. */
async function _setTaskDone(game, task, done, row) {
    const day = window.DayStamp.readDay(game);
    const keys = day.done.filter((key) => key !== task.key);
    window.DayStamp.writeDay(game, done ? { done: [...keys, task.key] } : { done: keys, closed: false });
    if (done) {
        window.DayStamp.offerUndo(task.text, () => _setTaskDone(game, task, false));
        await window.DayStamp.stampRow(row);
    }
    _renderFarm(game);
    renderDayBoard();
}

function _renderTasks(game, tasks) {
    const list = _byId(`day-tasks-${game}`);
    if (!list) return;
    if (!tasks.length) {
        list.innerHTML = `<li class="day-task is-empty">${_notes ? _say("Nada pendente", "Nothing pending") : _say("Sem notas diárias", "No daily notes")}</li>`;
        return;
    }
    list.replaceChildren(...tasks.map((task) => _taskRow(game, task)));
}

// ==========================================================================
// FARM DO DIA
// ==========================================================================
function _farmStepHtml(game, step) {
    const target = window.formatCharacterName?.(step.target_character) || step.target_character;
    const tip = `${step.location} · ${step.time_estimate}`;
    const icon = step.character_icon
        ? `<img src="${escapeHtml(step.character_icon)}" width="28" height="28" loading="lazy" decoding="async" alt="">`
        : `<i class="fa-solid ${escapeHtml(step.type_icon || "fa-seedling")}" aria-hidden="true"></i>`;
    return `
        <li class="day-step${step.completed ? " is-done" : ""}${step.available_now ? "" : " is-waiting"}" data-task-id="${escapeHtml(step.id)}" title="${escapeHtml(tip)}">
            <sakuga-checkbox class="day-step-cb" ${step.completed ? "checked" : ""} aria-label="${escapeHtml(`${target}: ${step.material_name}`)}"></sakuga-checkbox>
            <span class="day-step-icon">${icon}</span>
            <span class="day-step-main"><strong>${escapeHtml(target)}</strong><span>${escapeHtml(step.material_name)}</span></span>
            <span class="day-step-cost">${step.runs > 1 ? `${step.runs}× · ` : ""}${step.cost_energy}</span>
        </li>`;
}

function _renderFarm(game) {
    const first = _byId(`day-farm-${game}`);
    if (!first) return;
    const order = _orders[game];
    if (order?.failed) {
        first.innerHTML = `<li class="day-task is-empty">${_say("Farm não carregou.", "Farm plan failed to load.")} <sakuga-button class="sk-xs" variant="secondary" data-farm-retry>${window.t("btn_try_again")}</sakuga-button></li>`;
        return;
    }
    if (!order) return;
    const steps = order.tasks || [];
    const open = steps.filter((step) => !step.completed);
    const done = steps.filter((step) => step.completed);
    const rest = [...open.slice(FARM_FIRST_LEVEL), ...done];
    const doneTasks = _dayTasks(game).filter((task) => task.done);
    const doneCount = done.length + doneTasks.length;
    const empty = steps.length ? _say("Roteiro de hoje concluído", "Today's plan is done") : _say("Nenhum farm para hoje", "Nothing to farm today");
    first.innerHTML = open.slice(0, FARM_FIRST_LEVEL).map((step) => _farmStepHtml(game, step)).join("")
        || `<li class="day-task is-empty">${empty}</li>`;
    const restList = _byId(`day-farm-rest-${game}`);
    restList.innerHTML = rest.map((step) => _farmStepHtml(game, step)).join("");
    restList.append(...doneTasks.map((task) => _taskRow(game, task)));
    const parts = [];
    if (open.length > FARM_FIRST_LEVEL) parts.push(_say(`+${open.length - FARM_FIRST_LEVEL} de farm`, `+${open.length - FARM_FIRST_LEVEL} farm`));
    if (doneCount) parts.push(_say(`${doneCount} feito${doneCount > 1 ? "s" : ""}`, `${doneCount} done`));
    _setText(`day-more-label-${game}`, parts.join(" · ") || _say("Contadores do dia", "Daily counters"));
}

function _paintFarm(game) {
    _renderFarm(game);
    renderDayBoard();
}

async function _toggleFarmStep(game, taskId, completed) {
    const step = _orders[game]?.tasks?.find((item) => item.id === taskId);
    if (!step) return;
    step.completed = completed;
    if (completed) {
        const row = document.querySelector(`#day-col-${game} .day-step[data-task-id="${CSS.escape(taskId)}"]`);
        window.DayStamp.offerUndo(window.formatCharacterName?.(step.target_character) || step.target_character, () => _toggleFarmStep(game, taskId, false));
        window.DayStamp.stampRow(row).then(() => _paintFarm(game));
    } else {
        window.DayStamp.writeDay(game, { closed: false });
        _paintFarm(game);
    }
    try {
        const res = await fetch("/api/farm/order-of-day/toggle-step", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ game_id: game, task_id: taskId, completed }),
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        window.StageCast?.refresh();
    } catch (err) {
        console.error("Erro ao salvar etapa de farm:", err);
        step.completed = !completed;
        if (completed) window.DayStamp.writeDay(game, { closed: false });
        _paintFarm(game);
        showToast(_say("A etapa não foi salva.", "The step was not saved."), "error", {
            label: window.t("btn_try_again"),
            onClick: () => _toggleFarmStep(game, taskId, completed),
        });
    }
}

const FARM_ORDER_TTL_MS = 45000;
const _ordersFetchedAt = { zzz: 0, genshin: 0, hsr: 0 };

async function _loadFarmOrder(game) {
    try {
        const res = await fetch(`/api/farm/order-of-day/${game}?lang=${window.isEn ? "en" : "pt"}`);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        _orders[game] = await res.json();
        _ordersFetchedAt[game] = Date.now();
    } catch (err) {
        console.error(`Erro ao carregar o farm do dia (${game}):`, err);
        _orders[game] = { failed: true };
        _ordersFetchedAt[game] = 0;
    }
    _paintFarm(game);
}

/** Sem jogo, recarrega o farm das três colunas. */
function loadDailyFarmOrder(game, { force = true } = {}) {
    const games = GAMES.includes(game) ? [game] : GAMES;
    const curLang = Boolean(window.isEn);
    const targets = force
        ? games
        : games.filter((g) => !_orders[g] || _orders[g].failed || _ordersLang !== curLang || (Date.now() - _ordersFetchedAt[g] >= FARM_ORDER_TTL_MS));
    if (!targets.length) return Promise.resolve();
    if (games === GAMES) _ordersLang = curLang;
    return Promise.all(targets.map(_loadFarmOrder));
}
window.invalidateDailyFarmOrder = (game) => {
    const games = GAMES.includes(game) ? [game] : GAMES;
    games.forEach((g) => { _ordersFetchedAt[g] = 0; });
};

// ==========================================================================
// PÔSTER: PERFIL, PERSONAGEM EM CENA, ENDGAME E BANNER
// ==========================================================================
const PITY_MAX = 90;
const _pity = {};
const _leadShown = {};

/** Clique, Enter e Espaço chamam open(). */
function _asButton(el, open) {
    el.tabIndex = 0;
    el.setAttribute("role", "button");
    el.onclick = open;
    el.onkeydown = (e) => {
        if (e.key !== "Enter" && e.key !== " ") return;
        e.preventDefault();
        open();
    };
}

function _renderProfile(game) {
    const account = window.globalOverview?.[game];
    const count = Number(account?.char_count) || 0;
    _setText(`day-profile-${game}`, count
        ? [account.nickname, `${_say("Nv.", "Lv.")} ${account.level}`, `${count} ${_say("personagens", "characters")}`].filter(Boolean).join(" · ")
        : _say("Conta não sincronizada", "Account not synced"));
}

/** Quem estrela o pôster: a prioridade do farm de hoje; sem farm, a maior nota da conta. */
function _pickLead(game) {
    const roster = Array.isArray(window.globalRoster?.[game]) ? window.globalRoster[game] : [];
    const steps = (_orders[game]?.tasks || []).filter((step) => !step.completed);
    const names = [...steps.filter((step) => step.available_now), ...steps].map((step) => step.target_character);
    for (const name of names) {
        const char = roster.find((c) => c.name === name);
        if (char) return { char, tag: _say("Prioridade do dia", "Today's priority") };
    }
    const top = [...roster].sort((a, b) => (b.overall_score ?? 0) - (a.overall_score ?? 0))[0];
    return top ? { char: top, tag: _say("Maior nota", "Top score") } : null;
}

async function _renderLead(game) {
    if (!_orders[game]) return;
    const lead = _pickLead(game);
    const key = lead && `${lead.char.name}|${lead.tag}`;
    if (!lead || _leadShown[game] === key) return;
    _leadShown[game] = key;
    const { char, tag } = lead;
    const el = _byId(`day-lead-${game}`);
    const grade = char.overall_grade && char.overall_grade !== "N/A" ? `${char.overall_grade} ${Number(char.overall_score || 0).toFixed(1)}` : "";
    el.innerHTML = `<span>${escapeHtml(tag)}</span><strong>${escapeHtml(window.formatCharacterName?.(char.name) || char.name)}</strong>`
        + `<span>${escapeHtml([char.rank_str, grade].filter(Boolean).join(" · "))}</span>`;
    el.hidden = false;
    _asButton(el, () => window.inspectCharacter?.(game, char));
    const url = await window.resolveInspectorSplash?.(char, game);
    if (_leadShown[game] !== key) return;
    const art = _byId(`day-art-${game}`);
    const img = art.firstElementChild;
    if (url) img.src = url;
    art.classList.toggle("is-ready", Boolean(url));
}

function _renderModes(game) {
    const list = _byId(`day-modes-${game}`);
    const modes = (_radar?.items || []).filter((mode) => mode.game_id === game);
    if (!modes.length) {
        list.innerHTML = `<li class="day-task is-empty">${_say("Sem dados de endgame", "No endgame data")}</li>`;
        return;
    }
    list.replaceChildren(...modes.map((mode) => {
        const left = Date.parse(mode.reset_at) - Date.now();
        const done = mode.status === "completed";
        const li = document.createElement("li");
        li.className = `day-mode${done ? " is-done" : ""}${!done && left < URGENT_MS ? " is-urgent" : ""}`;
        li.innerHTML = `
            <img src="${escapeHtml(mode.icon)}" width="24" height="24" loading="lazy" decoding="async" alt="">
            <span class="day-mode-name">${escapeHtml(_modeName(mode.name))}</span>
            <strong class="day-mode-stars">${mode.max_stars ? `${mode.stars}/${mode.max_stars} ★` : _say("sem registro", "no record")}</strong>
            <span class="day-mode-time">${left > 0 ? _shortTime(left) : "—"}</span>`;
        _asButton(li, () => window.navigateToEndgameMode?.(game, mode.id));
        return li;
    }));
}

function _renderBanner(game) {
    const el = _byId(`day-banner-${game}`);
    const banner = (_radar?.banners || []).find((item) => item.game_id === game && Date.parse(item.end_at) > Date.now());
    if (!banner) {
        el.innerHTML = `<span class="day-task is-empty">${_say("Sem banner ativo", "No active banner")}</span>`;
        el.classList.remove("is-link");
        return;
    }
    const pity = _pity[game];
    el.innerHTML = `
        <span class="day-banner-faces">${(banner.characters || []).slice(0, 2).map((c) => `<img src="${escapeHtml(c.icon)}" width="44" height="44" loading="lazy" decoding="async" alt="">`).join("")}</span>
        <span class="day-banner-main">
            <strong>${escapeHtml(banner.title || banner.primary_character)}</strong>
            ${pity ? `<span class="day-pity"><span class="day-pity-track" aria-hidden="true"><span style="--p:${Math.min(1, pity.current / PITY_MAX).toFixed(3)}"></span></span><b>${pity.current}/${PITY_MAX}</b> ${pity.guaranteed ? _say("garantido", "guaranteed") : "50/50"}</span>` : ""}
        </span>
        <strong class="day-mode-time">${_shortTime(Date.parse(banner.end_at) - Date.now())}</strong>`;
    el.classList.add("is-link");
    _asButton(el, () => window.navigateToBannerSimulator?.(game, banner.primary_character));
}

async function _loadPity(game) {
    try {
        const res = await fetch(`/api/gacha/tracker/${game}/summary`);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = await res.json();
        const limited = data.total_pulls && data.banners?.find((b) => b.banner_category === "character");
        if (limited) _pity[game] = { current: Number(limited.current_pity) || 0, guaranteed: Boolean(limited.is_guaranteed) };
    } catch (err) {
        console.warn(`Pity não carregou (${game}):`, err);
    }
    if (_radar) _renderBanner(game);
}

// ==========================================================================
// COLUNAS
// ==========================================================================
function _urgency(energy, tasks) {
    return (energy?.isFull ? 100 : energy?.isHigh ? 40 : 0)
        + tasks.reduce((sum, task) => sum + (task.urgent ? 20 : task.weekly ? 1 : 4), 0);
}

function _renderCount(id, count) {
    const el = _byId(id);
    if (!el) return;
    el.hidden = !count;
    el.textContent = count;
}

/** Dia fechado: nada pendente e nenhum passo aberto cabe na energia de agora. Vale até o reset diário. */
function _isDayClosed(game, energy, tasks) {
    if (window.DayStamp.readDay(game).closed) return true;
    const steps = _orders[game]?.tasks;
    if (!_radar || !_notes?.[game]?.extra_info || !energy || energy.isFull || !steps || tasks.length) return false;
    const fits = steps.some((step) => !step.completed && step.available_now
        && step.cost_energy / Math.max(1, step.runs) <= energy.current);
    if (!fits) window.DayStamp.writeDay(game, { closed: true });
    return !fits;
}

function _renderDaySeal(game, closed) {
    const col = _byId(`day-col-${game}`);
    if (!col) return;
    const wasClosed = col.classList.contains("is-closed");
    col.classList.toggle("is-closed", closed);
    let seal = col.querySelector(".day-seal");
    if (!closed) {
        seal?.remove();
        return;
    }
    if (!seal) {
        seal = document.createElement("strong");
        seal.className = "day-seal";
        col.append(seal);
    }
    seal.textContent = _say("Dia fechado", "Day cleared");
    seal.classList.toggle("is-hit", !wasClosed);
}

function _renderColumn(game) {
    const energy = energyState(game, _notes?.[game]);
    const tasks = collectPending(game);
    if (_notes) {
        _renderEnergy(game, energy);
        _renderTasks(game, tasks);
    }
    _renderCount(`day-count-${game}`, tasks.length);
    _renderLead(game);
    if (_radar || _radarFailed) {
        _renderModes(game);
        _renderBanner(game);
    }
    _renderHud(game, energy, tasks);
    const closed = _isDayClosed(game, energy, tasks);
    _renderDaySeal(game, closed);
    return closed ? -1 : _urgency(energy, tasks);
}

function renderDayBoard() {
    const board = _byId("home-energy-section");
    if (!board) return;
    const scores = Object.fromEntries(GAMES.map((game) => [game, _renderColumn(game)]));
    // Só reordena com as duas fontes prontas, para as colunas não pularem durante a carga
    if (!_notes || !(_radar || _radarFailed)) return;
    const order = [...GAMES].sort((a, b) => scores[b] - scores[a]);
    const now = [...board.children].map((col) => col.dataset.game);
    if (order.join() !== now.join() && !board.contains(document.activeElement)) {
        board.append(...order.map((game) => _byId(`day-col-${game}`)));
    }
}

// ==========================================================================
// HUD VIVO: ENERGIA E PENDÊNCIAS NO SELETOR DE JOGO
// ==========================================================================
function _renderHud(game, energy, tasks) {
    const btn = document.querySelector(`#hud-game-switcher [data-global-game="${game}"]`);
    if (!btn || !_notes) return;
    const bar = btn.querySelector(".hud-energy");
    _paintEnergy(bar?.firstElementChild, energy);
    _renderCount(`hud-count-${game}`, tasks.length);
    const full = Boolean(energy?.isFull);
    if (full && _wasFull[game] === false && !window.UiMotion?.isReducedMotion?.()) {
        bar.classList.add("is-cutting");
        setTimeout(() => bar.classList.remove("is-cutting"), 260);
    }
    _wasFull[game] = full;
    const parts = [GAME_LABEL[game]];
    if (energy) parts.push(`${energy.current}/${energy.max}`, energy.detail);
    if (tasks.length) parts.push(_say(`${tasks.length} pendência${tasks.length > 1 ? "s" : ""}`, `${tasks.length} pending`));
    const label = parts.filter(Boolean).join(" · ");
    btn.title = label;
    btn.setAttribute("aria-label", label);
}

// ==========================================================================
// LINHA DO TEMPO: RESETS E VIRADAS DE BANNER
// ==========================================================================
function _timelineNodes() {
    const nodes = [];
    const push = (iso, node) => {
        const at = Date.parse(iso);
        if (at > Date.now()) nodes.push({ at, ...node });
    };
    const srv = _radar?.server_resets || {};
    push(srv.daily_reset_at, { icon: "fa-sun", name: _say("Diário", "Daily"), sub: _say("os três jogos", "all three games") });
    push(srv.weekly_reset_at, { icon: "fa-calendar-check", name: _say("Semanal", "Weekly"), sub: _say("os três jogos", "all three games") });
    (_radar?.items || []).forEach((mode) => {
        const done = mode.status === "completed";
        const stars = mode.max_stars ? ` ${mode.stars}/${mode.max_stars}` : "";
        push(mode.reset_at, {
            img: mode.icon, icon: "fa-trophy", game: mode.game_id, done, name: _modeName(mode.name),
            sub: `${GAME_LABEL[mode.game_id]} · ${done ? _say("feito", "done") : _say("aberto", "open")}${stars}`,
            open: () => window.navigateToEndgameMode?.(mode.game_id, mode.id),
        });
    });
    (_radar?.banners || []).forEach((banner) => push(banner.end_at, {
        img: banner.characters?.[0]?.icon, icon: "fa-star", game: banner.game_id, name: banner.title || banner.primary_character,
        sub: `${GAME_LABEL[banner.game_id]} · ${_say("banner vira", "banner ends")}`,
        open: () => window.navigateToBannerSimulator?.(banner.game_id, banner.primary_character),
    }));
    return nodes.sort((a, b) => a.at - b.at);
}

function renderHomeTimeline() {
    const list = _byId("home-timeline-list");
    if (!list) return;
    if (_radarFailed && !_radar) {
        list.innerHTML = `<li class="day-task is-empty">${_say("O cronograma não carregou.", "The schedule failed to load.")} <sakuga-button class="sk-xs" variant="secondary" data-radar-retry>${window.t("btn_try_again")}</sakuga-button></li>`;
        return;
    }
    if (!_radar) return;
    const nodes = _timelineNodes();
    list.replaceChildren(...nodes.map((node) => {
        const left = node.at - Date.now();
        const li = document.createElement("li");
        li.className = `tl-node${node.done ? " is-done" : ""}${left < URGENT_MS && !node.done && node.open ? " is-urgent" : ""}${node.open ? " is-link" : ""}`;
        if (node.game) li.dataset.game = node.game;
        li.title = `${node.name} · ${_clock(node.at)}`;
        const icon = `<i class="fa-solid ${node.icon}" aria-hidden="true"></i>`;
        li.innerHTML = `
            <strong class="tl-time">${_shortTime(left)}</strong>
            <span class="tl-icon">${node.img ? `<img src="${escapeHtml(node.img)}" width="26" height="26" loading="lazy" decoding="async" alt="">` : icon}</span>
            <span class="tl-text"><strong>${escapeHtml(node.name)}</strong><span>${escapeHtml(node.sub)}</span></span>`;
        li.querySelector("img")?.addEventListener("error", (e) => { e.target.outerHTML = icon; });
        if (node.open) {
            li.tabIndex = 0;
            li.setAttribute("role", "button");
            li.addEventListener("click", node.open);
            li.addEventListener("keydown", (e) => { if (e.key === "Enter") node.open(); });
        }
        return li;
    }));
    const undated = (_radar.items || []).filter((mode) => !mode.reset_at);
    const note = _byId("home-timeline-note");
    note.hidden = !undated.length;
    note.textContent = _say("Sem data na última sincronização: ", "No date in the last sync: ")
        + undated.map((mode) => `${_modeName(mode.name)} (${GAME_LABEL[mode.game_id]})`).join(", ");
}

// ==========================================================================
// MENU "⋯" DO INÍCIO
// ==========================================================================
async function _copyFarmOrder() {
    const text = _orders[window.activeGlobalGame]?.quick_summary_text;
    if (!text) return;
    try {
        await navigator.clipboard.writeText(text);
        showToast(_say("Roteiro copiado.", "Plan copied."), "success");
    } catch (err) {
        console.error("Erro ao copiar roteiro:", err);
        showToast(_say("O navegador bloqueou a cópia.", "The browser blocked the copy."), "error");
    }
}

async function _sendTo(url, body) {
    try {
        const res = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
        const data = await res.json().catch(() => ({}));
        if (!res.ok || data.status !== "success") throw new Error(`HTTP ${res.status}`);
        showToast(_say("Enviado.", "Sent."), "success");
    } catch (err) {
        console.error("Erro ao enviar notificação:", err);
        showToast(_say("Não enviado. Confira os webhooks em Configurações.", "Not sent. Check the webhooks in Settings."), "error", {
            label: window.t("btn_try_again"),
            onClick: () => _sendTo(url, body),
        });
    }
}

const HOME_ACTIONS = {
    "copy-farm": _copyFarmOrder,
    "send-farm": () => _sendTo("/api/farm/order-of-day/send-notification", { game_id: window.activeGlobalGame }),
    "send-briefing": () => _sendTo("/api/briefing/send-now", {}),
    reload: () => {
        loadDailyFarmOrder();
        window.loadHomeResetRadar?.(true);
    },
};

document.querySelectorAll("[data-home-action]").forEach((btn) => {
    btn.addEventListener("click", () => HOME_ACTIONS[btn.dataset.homeAction]());
});

_byId("home-energy-section")?.addEventListener("change", (e) => {
    const cb = e.target.closest(".day-step-cb");
    if (cb) _toggleFarmStep(cb.closest(".day-col").dataset.game, cb.closest(".day-step").dataset.taskId, cb.checked);
});
_byId("tab-home")?.addEventListener("click", (e) => {
    if (e.target.closest("[data-farm-retry]")) _loadFarmOrder(e.target.closest(".day-col").dataset.game);
    else if (e.target.closest("[data-radar-retry]")) window.loadHomeResetRadar?.(true);
    else if (e.target.closest(".day-col-open")) {
        const game = e.target.closest(".day-col").dataset.game;
        window.setGlobalGame(game, { refreshActiveTab: false, animate: false });
        window.navigateToHudTab("characters", { gameId: game, subview: "gallery" });
    }
});

const _isHomeVisible = () => !document.hidden && Boolean(_byId("tab-home")?.classList.contains("active"));

function _renderAll() {
    renderDayBoard();
    renderHomeTimeline();
}

window.addEventListener("app:notesLoaded", (ev) => {
    _notes = ev.detail;
    if (_isHomeVisible()) {
        _renderAll();
    } else if (!document.hidden && _notes) {
        GAMES.forEach((game) => _renderHud(game, energyState(game, _notes?.[game]), collectPending(game)));
    }
});
window.addEventListener("app:resetRadarLoaded", (ev) => {
    _radarFailed = !ev.detail;
    _radar = ev.detail || _radar;
    if (_isHomeVisible()) {
        _renderAll();
    } else if (!document.hidden && _notes) {
        GAMES.forEach((game) => _renderHud(game, energyState(game, _notes?.[game]), collectPending(game)));
    }
});
window.addEventListener("app:overviewLoaded", () => GAMES.forEach(_renderProfile));
window.addEventListener("app:rosterLoaded", (ev) => _renderLead(ev.detail?.gameId));
window.addEventListener("app:languageChanged", () => {
    GAMES.forEach(_renderProfile);
    _renderAll();
    if (_ordersLang !== Boolean(window.isEn)) loadDailyFarmOrder();
});

loadDailyFarmOrder();
// O pity só entra depois do cronograma, que define os pôsteres e não deve esperar por ele
window.addEventListener("app:resetRadarLoaded", async () => {
    for (const game of GAMES) await _loadPity(game);
}, { once: true });
setInterval(() => {
    if (_isHomeVisible()) _renderAll();
}, 60000);
document.addEventListener("visibilitychange", () => {
    if (_isHomeVisible()) _renderAll();
});
window.refreshHomeNow = () => {
    if (_isHomeVisible()) _renderAll();
};

window.loadDailyFarmOrder = loadDailyFarmOrder;

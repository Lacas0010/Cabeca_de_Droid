
// ==========================================================================
// FARM DIÁRIO: por domínio (padrão) ou por personagem
// ==========================================================================
const FARM_PAGE_SIZE = 10;
const ENDGAME_FOCUS = "__endgame__";
const _say = (pt, en) => (window.isEn ? en : pt);

// Foco salvo pelo jogador. null = ainda não escolheu, vale a sugestão do endgame recente
function _savedFarmFocus(gameId) {
    try {
        const parsed = JSON.parse(localStorage.getItem(`hoyo_farm_selected_${gameId}`));
        return Array.isArray(parsed) ? parsed : null;
    } catch (e) {
        return null;
    }
}

function _renderDomainRow(domain) {
    const people = domain.beneficiaries;
    const shown = people.slice(0, 5);
    const faces = shown.map((b) => `
        <span class="farm-domain-who" role="button" tabindex="0" data-farm-open="${escapeHtml(b.name)}" title="${escapeHtml(formatCharacterName(b.name))}">
            ${b.icon ? `<img src="${escapeHtml(b.icon)}" width="28" height="28" loading="lazy" decoding="async" alt="">` : ""}
            <span>${escapeHtml(formatCharacterName(b.name))}</span>
        </span>`).join("");
    const spend = domain.runs
        ? `<b>${domain.runs}×</b> ${domain.runs * domain.cost_per_run}`
        : (domain.open_today ? `${domain.cost_per_run} ${_say("cada", "each")}` : _say("fechado hoje", "closed today"));
    return `
        <li class="farm-domain-row ${domain.completed ? "is-done" : (domain.runs ? "is-fit" : "")} ${domain.open_today ? "" : "is-closed"}" data-domain-task="${escapeHtml(domain.task_id)}">
            <sakuga-checkbox class="farm-domain-cb" ${domain.completed ? "checked" : ""} aria-label="${escapeHtml(_say(`Marcar ${domain.title} como feito`, `Mark ${domain.title} as done`))}"></sakuga-checkbox>
            <div class="farm-domain-id">
                <strong>${escapeHtml(domain.title)}</strong>
                ${domain.material ? `<span>${escapeHtml(gameName(domain.material))}</span>` : ""}
            </div>
            <span class="farm-domain-spend">${spend}</span>
            <div class="farm-domain-people">${faces}${people.length > shown.length ? `<span class="farm-domain-more">+${people.length - shown.length}</span>` : ""}</div>
        </li>`;
}

function _renderDomainPlan(gameId, plan) {
    const domains = plan?.domains || [];
    const done = domains.filter((d) => d.completed);
    const runs = domains.reduce((sum, d) => sum + d.runs, 0);
    const energy = plan?.energy;
    const icon = typeof window.renderResourceIcon === "function" ? window.renderResourceIcon(gameId, "energy", { size: 16 }) : "";
    const fits = !energy
        ? _say("Sem energia sincronizada: custo por corrida em cada linha", "No energy data synced: each row shows the cost per run")
        : (runs
            ? _say(`${runs} ${runs === 1 ? "corrida cabe" : "corridas cabem"} agora · sobra ${plan.leftover}`, `${runs} ${runs === 1 ? "run fits" : "runs fit"} now · ${plan.leftover} left`)
            : _say("Nenhuma corrida cabe agora", "No run fits right now"));
    return `
        <div class="farm-energy-line">
            ${energy ? `<strong>${icon} ${energy.current}/${energy.max}</strong><span class="farm-energy-track" aria-hidden="true"><span style="--fill:${Math.min(1, energy.current / energy.max).toFixed(3)}"></span></span>` : ""}
            <span>${fits}</span>
        </div>
        <ul class="farm-domain-list">${domains.filter((d) => !d.completed).map(_renderDomainRow).join("")
            || `<li class="farm-domain-empty">${_say("Todos os domínios marcados como feitos hoje.", "Every domain is marked as done today.")}</li>`}</ul>
        ${done.length ? `<details class="farm-domain-done"><summary>${_say(`${done.length} feito${done.length > 1 ? "s" : ""} hoje`, `${done.length} done today`)}</summary><ul class="farm-domain-list">${done.map(_renderDomainRow).join("")}</ul></details>` : ""}`;
}

/** Marca o domínio como feito no banco (mesma tabela da Ordem de Farm) e redesenha a lista. */
async function _toggleDomain(gameId, plan, taskId, completed, domainsEl) {
    const domain = plan.domains.find((d) => d.task_id === taskId);
    if (!domain) return;
    const paint = () => { domainsEl.innerHTML = _renderDomainPlan(gameId, plan); };
    domain.completed = completed;
    if (completed) {
        window.DayStamp.offerUndo(domain.title, () => _toggleDomain(gameId, plan, taskId, false, domainsEl));
        const row = [...domainsEl.querySelectorAll("[data-domain-task]")].find((el) => el.dataset.domainTask === taskId);
        window.DayStamp.stampRow(row).then(paint);
    } else {
        paint();
    }
    try {
        const res = await fetch("/api/farm/order-of-day/toggle-step", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ game_id: gameId, task_id: taskId, completed }),
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
    } catch (err) {
        console.error("Erro ao salvar domínio de farm:", err);
        domain.completed = !completed;
        paint();
        showToast(_say("O domínio não foi salvo.", "The domain was not saved."), "error", {
            label: window.t("btn_try_again"),
            onClick: () => _toggleDomain(gameId, plan, taskId, completed, domainsEl),
        });
    }
}

function _renderFocusNotice(gameId, focus, total) {
    const names = focus?.names || [];
    const text = {
        endgame: _say(`Foco sugerido: ${names.length} personagens do seu endgame recente.`, `Suggested focus: ${names.length} characters from your recent endgame.`),
        custom: _say(`Foco escolhido por você: ${names.length} de ${total}.`, `Focus you picked: ${names.length} of ${total}.`),
        all: _savedFarmFocus(gameId)
            ? _say(`Roster inteiro em foco (${total}).`, `Whole roster in focus (${total}).`)
            : _say(`Sem endgame sincronizado para sugerir foco: roster inteiro (${total}).`, `No endgame data to suggest a focus: whole roster (${total}).`),
    }[focus?.source || "all"];
    return `
        <div class="farm-focus-tray">
            <span class="farm-focus-text"><i class="fa-solid fa-crosshairs"></i> ${text}</span>
            <div class="farm-focus-faces">${names.length <= 12 ? names.map((n) => {
                const char = (window.farmRosterCache[gameId] || []).find((c) => c.name === n);
                const label = escapeHtml(formatCharacterName(n));
                return char?.icon ? `<img src="${escapeHtml(char.icon)}" width="28" height="28" loading="lazy" decoding="async" title="${label}" alt="${label}">` : "";
            }).join("") : ""}</div>
            <div class="farm-focus-actions">
                <sakuga-button class="sk-xs" variant="secondary" data-farm-focus="pick"><i class="fa-solid fa-user-pen"></i> ${_say("Trocar foco", "Change focus")}</sakuga-button>
                ${focus?.source === "endgame" ? `<sakuga-button class="sk-xs" variant="secondary" data-farm-focus="all">${_say("Usar todos", "Use all")}</sakuga-button>` : ""}
                ${_savedFarmFocus(gameId) ? `<sakuga-button class="sk-xs" variant="secondary" data-farm-focus="endgame">${_say("Usar sugestão do endgame", "Use endgame suggestion")}</sakuga-button>` : ""}
            </div>
        </div>`;
}

function _renderFarmListToolbar(gameId, plan) {
    return `
        <div class="farm-list">
            <div class="farm-list-toolbar">
                <div class="farm-list-modes" role="group" aria-label="${_say("Agrupar por", "Group by")}">
                    <sakuga-button class="sk-xs" variant="secondary" data-farm-group="domain">${_say("Por domínio", "By domain")}</sakuga-button>
                    <sakuga-button class="sk-xs" variant="secondary" data-farm-group="priority">${_say("Por personagem", "By character")}</sakuga-button>
                </div>
                <sakuga-button class="sk-xs" variant="secondary" data-farm-expand></sakuga-button>
            </div>
            <div class="farm-list-domains">${_renderDomainPlan(gameId, plan)}</div>
            <div class="farm-list-rows">
    `;
}

function _setupFarmList(list, isEn, gameId, plan) {
    if (!list) return;
    const domainsEl = list.querySelector(".farm-list-domains");
    const rowsEl = list.querySelector(".farm-list-rows");
    const expandBtn = list.querySelector("[data-farm-expand]");
    const rows = [...rowsEl.children];
    let limit = FARM_PAGE_SIZE;
    let expanded = false;
    let mode = localStorage.getItem("farm_group_mode") === "priority" ? "priority" : "domain";

    const more = document.createElement("sakuga-button");
    more.className = "sk-sm farm-list-more";
    more.setAttribute("variant", "secondary");
    more.addEventListener("click", () => {
        limit += FARM_PAGE_SIZE;
        paint();
    });

    const paint = () => {
        const byDomain = mode === "domain";
        domainsEl.hidden = !byDomain;
        rowsEl.hidden = byDomain;
        expandBtn.hidden = byDomain;
        list.querySelectorAll("[data-farm-group]").forEach(btn => {
            const active = btn.dataset.farmGroup === mode;
            btn.classList.toggle("active", active);
            btn.setAttribute("aria-pressed", String(active));
        });
        more.hidden = byDomain || rows.length <= limit;
        if (byDomain) return;

        const groups = new Map();
        rows.forEach(row => groups.set(row.dataset.prio, [...(groups.get(row.dataset.prio) || []), row]));
        const prioNames = isEn
            ? { P1: "Level up today", P2: "Talents or level", P3: "Gear only" }
            : { P1: "Subir de nível hoje", P2: "Talentos ou nível", P3: "Só peças" };
        const nodes = [];
        let left = limit;
        groups.forEach((members, title) => {
            if (left <= 0) return;
            // Prioridade e custo iguais em todo o grupo saem das linhas e aparecem uma vez aqui
            const sameCost = members.every(m => m.dataset.cost === members[0].dataset.cost);
            members.forEach(m => {
                m.classList.add("is-prio-shared");
                m.classList.toggle("is-cost-shared", sameCost);
            });
            const head = document.createElement("h5");
            head.className = "farm-domain-head";
            head.textContent = [
                `${title} · ${prioNames[title]} · ${members.length}`,
                sameCost && (isEn ? `~${members[0].dataset.cost} each` : `~${members[0].dataset.cost} cada`),
            ].filter(Boolean).join(" · ");
            nodes.push(head);
            nodes.push(...members.slice(0, left));
            left -= members.length;
        });
        rowsEl.replaceChildren(...nodes);
        more.textContent = isEn ? `Show more (${rows.length - limit})` : `Mostrar mais (${rows.length - limit})`;
        expandBtn.textContent = expanded ? (isEn ? "Collapse details" : "Recolher detalhes") : (isEn ? "Open details" : "Abrir detalhes");
    };

    const setMode = (next) => {
        mode = next;
        limit = FARM_PAGE_SIZE;
        localStorage.setItem("farm_group_mode", mode);
        paint();
    };

    // Retrato no domínio leva à linha do personagem, com os materiais abertos
    const openCharacter = (name) => {
        const row = rows.find(r => r.dataset.char === name);
        if (!row) return;
        mode = "priority";
        limit = rows.length;
        paint();
        row.open = true;
        row.scrollIntoView({ block: "center" });
        row.querySelector("summary")?.focus({ preventScroll: true });
    };

    list.append(more);
    expandBtn.addEventListener("click", () => {
        expanded = !expanded;
        rows.forEach(row => { row.open = expanded; });
        paint();
    });
    list.querySelectorAll("[data-farm-group]").forEach(btn => btn.addEventListener("click", () => setMode(btn.dataset.farmGroup)));
    domainsEl.addEventListener("click", (e) => {
        const who = e.target.closest("[data-farm-open]");
        if (who) openCharacter(who.dataset.farmOpen);
    });
    domainsEl.addEventListener("change", (e) => {
        const cb = e.target.closest(".farm-domain-cb");
        if (cb) _toggleDomain(gameId, plan, cb.closest("[data-domain-task]").dataset.domainTask, cb.checked, domainsEl);
    });
    domainsEl.addEventListener("keydown", (e) => {
        if (e.key !== "Enter" && e.key !== " ") return;
        const who = e.target.closest("[data-farm-open]");
        if (!who) return;
        e.preventDefault();
        openCharacter(who.dataset.farmOpen);
    });
    paint();
}

function formatFarmingDay(dayStr) {
    if (!dayStr) return (window.isEn || window.currentLang === "en") ? "Today" : "Hoje";
    const isEn = Boolean(window.isEn || (window.getCurrentLanguage && window.getCurrentLanguage() === 'en') || window.currentLang === 'en');
    if (!isEn) return dayStr;
    const dayMap = {
        "Segunda-feira": "Monday",
        "Terça-feira": "Tuesday",
        "Quarta-feira": "Wednesday",
        "Quinta-feira": "Thursday",
        "Sexta-feira": "Friday",
        "Sábado": "Saturday",
        "Domingo": "Sunday",
        "Hoje": "Today"
    };
    return dayMap[dayStr] || dayStr;
}

function formatFarmingNote(noteStr) {
    if (!noteStr) return "";
    const isEn = Boolean(window.isEn || (window.getCurrentLanguage && window.getCurrentLanguage() === 'en') || window.currentLang === 'en');
    if (!isEn) return noteStr;
    let s = String(noteStr);
    return s.replace(/Reset Semanal do Notorious Hunt \(3x Caça aos Chefes de Dano\)\./gi, "Weekly Reset of Notorious Hunt (3x Boss Hunt).")
            .replace(/Reset Semanal do Universo Simulado e Eco da Guerra \(3x recompensas\)\./gi, "Weekly Reset of Simulated Universe and Echo of War (3x rewards).")
            .replace(/Calyx de Traço & Ascensão com drop normal\./gi, "Trace & Ascension Calyx with normal drop.")
            .replace(/Calyx de Traço & Ascensão\./gi, "Trace & Ascension Calyx.")
            .replace(/Foco recomendado:\s*Farm de Túnel de Relíquias\./gi, "Recommended focus: Relic Tunnel Farming.")
            .replace(/Foco recomendado:\s*Ornamentos Planares \(Universo Divergente\/Simulado\)\./gi, "Recommended focus: Planar Ornaments (Divergent/Simulated Universe).")
            .replace(/Farm livre de Relíquias e Materiais de Ascensão\./gi, "Free farming of Relics and Ascension Materials.")
            .replace(/Preparação de Energia para o Reset de Segunda\./gi, "Stamina preparation for Monday Reset.")
            .replace(/Foco recomendado:\s*HIA Club - Chips de Atributo de Especialidade\./gi, "Recommended focus: HIA Club - Specialty Attribute Chips.")
            .replace(/Foco recomendado:\s*HIA Club - Certificados de Promoção\./gi, "Recommended focus: HIA Club - Promotion Seals.")
            .replace(/Foco recomendado:\s*Drive Disc Tuning & Limpeza de Rótulo\./gi, "Recommended focus: Drive Disc Tuning & Label Cleanup.")
            .replace(/HIA Club - Materiais de Agente\./gi, "HIA Club - Agent Materials.")
            .replace(/Farm livre de Discos e Materiais na Cavidade Zero\./gi, "Free farming of Drive Discs and Hollow Zero Materials.")
            .replace(/Preparação de Bateria para o Reset Semanal\./gi, "Battery preparation for Weekly Reset.")
            .replace(/Todos os materiais abertos/gi, "All materials open");
}

// ==========================================================================
// Módulo: farming.js
// Cabeça de Droid - Vanilla ES6 Module
// ==========================================================================

    // ==========================================
    // LOGICA DOS 8 NOVOS MÓDULOS AVANÇADOS
    // ==========================================

    window.farmRosterCache = window.farmRosterCache || {};
    window.farmFocusCache = window.farmFocusCache || {};
    window.currentFarmModalGame = "genshin";
    window.currentFarmModalContainer = "tab-farm-content-body";
    window.farmModalSelectedSet = new Set();
    window.currentFarmFilterPill = "all";

    // 2. CENTRAL DE FARM DIÁRIO
    window.loadFarmData = async (gameId, targetContainerId = "tab-farm-content-body") => {
        const body = document.getElementById(targetContainerId);
        if (!body) return;

        body.innerHTML = `
            <div style="display: flex; flex-direction: column; gap: 14px; padding: 12px 0;">
                <div class="skeleton-box" style="height: 52px; "></div>
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 12px;">
                    ${Array(4).fill(0).map(() => `
                        <div class="skeleton-box" style="height: 140px; padding: 14px; display: flex; flex-direction: column; gap: 10px;">
                            <div class="skeleton-line" style="width: 55%; height: 16px;"></div>
                            <div style="display: flex; gap: 8px;">
                                <div class="skeleton-box" style="width: 38px; height: 38px; "></div>
                                <div class="skeleton-box" style="width: 38px; height: 38px; "></div>
                                <div class="skeleton-box" style="width: 38px; height: 38px; "></div>
                            </div>
                            <div class="skeleton-line" style="width: 75%; height: 12px; margin-top: auto;"></div>
                        </div>
                    `).join('')}
                </div>
            </div>
        `;
        
        try {
            const savedSelected = _savedFarmFocus(gameId);
            const focusParam = savedSelected ? savedSelected.join(",") : ENDGAME_FOCUS;
            const apiUrl = `/api/farming/today/${gameId}?lang=${isEn ? "en" : "pt"}&selected_chars=${encodeURIComponent(focusParam)}`;

            const res = await fetch(apiUrl);
            if (!res.ok) {
                const errData = await res.json().catch(() => ({}));
                throw new Error(errData.detail || `Erro HTTP ${res.status}`);
            }
            const data = await res.json();
            const cal = data.calendar_info || {};
            const allRosterNames = data.all_roster_names || [];
            const allRosterChars = data.all_roster_characters || allRosterNames.map(n => ({ name: n, level: 90, rarity: 5, icon: '' }));
            const targets = data.priority_targets || [];
            const maxLvl = data.max_level || (gameId === "genshin" ? 90 : (gameId === "hsr" ? 80 : 60));

            // Salva no cache para o seletor modal
            window.farmRosterCache[gameId] = allRosterChars;

            window.farmFocusCache[gameId] = data.focus?.names || allRosterNames;

            const weekDays = isEn
                ? ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"]
                : ["DOM", "SEG", "TER", "QUA", "QUI", "SEX", "SÁB"];
            const todayDow = new Date().getDay();
            const weekStripHtml = [1, 2, 3, 4, 5, 6, 0].map(dow => {
                const isToday = dow === todayDow;
                return `<span class="farm-week-tab ${isToday ? 'is-today' : ''}"><span>${weekDays[dow]}</span></span>`;
            }).join("");

            let html = `
                <!-- CALENDÁRIO SEMANAL CINÉTICO -->
                <div class="farm-calendar-deck">
                    <div class="farm-week-strip" aria-label="${isEn ? "Weekly Domain Schedule" : "Calendário Semanal"}">
                        ${weekStripHtml}
                    </div>
                    <div class="farm-calendar-meta">
                        <div class="farm-calendar-head">
                            <span class="rpg-stamp is-accent"><span><i class="fa-solid fa-calendar-day"></i> ${escapeHtml(formatFarmingDay(cal.days))}</span></span>
                            <span class="rpg-stamp is-muted"><span>${isEn ? "MAX LV." : "NV. MÁX"} ${maxLvl}</span></span>
                        </div>
                        <div class="farm-calendar-lines">
            `;
            if (cal.talents) html += `<div><strong>${isEn ? "Talents / Mats:" : "Livros / Mat.:"}</strong> ${cal.talents.join(", ")}</div>`;
            if (cal.weapons) html += `<div><strong>${isEn ? "Weapons / Asc.:" : "Armas / Elev.:"}</strong> ${cal.weapons.join(", ")}</div>`;
            if (cal.note) html += `<div class="is-note"><strong>${isEn ? "Note:" : "Nota:"}</strong> ${escapeHtml(formatFarmingNote(cal.note))}</div>`;
            html += `</div></div></div>`;

            html += savedSelected?.includes("__none__")
                ? `<div class="farm-focus-tray"><span class="farm-focus-text"><i class="fa-solid fa-circle-exclamation"></i> ${_say("Nenhum personagem em foco.", "No character in focus.")}</span><div class="farm-focus-actions"><sakuga-button class="sk-xs" variant="secondary" data-farm-focus="pick">${_say("Escolher foco", "Pick focus")}</sakuga-button><sakuga-button class="sk-xs" variant="secondary" data-farm-focus="endgame">${_say("Usar sugestão do endgame", "Use endgame suggestion")}</sakuga-button></div></div>`
                : _renderFocusNotice(gameId, data.focus, allRosterNames.length);

            // RECOMENDAÇÕES E DETALHAMENTO DE ITENS
            let farmableOnlyKey = `hoyo_farmable_only_${gameId}`;
            let isFarmableOnly = localStorage.getItem(farmableOnlyKey) === "true";

            html += `
                ${gameId === "genshin" ? `<sakuga-checkbox class="farm-open-only" id="${targetContainerId}-farmable-only" ${isFarmableOnly ? 'checked' : ''}>${isEn ? "Only domains open today" : "Só domínios abertos hoje"}</sakuga-checkbox>` : ''}
            `;

            let displayTargets = targets;
            if (gameId === "genshin" && isFarmableOnly) {
                displayTargets = targets.filter(t => t.farmable_today !== false);
                data.domain_plan.domains = data.domain_plan.domains.filter(d => d.open_today);
            }

            if (displayTargets.length === 0) {
                if (targets.length > 0 && isFarmableOnly) {
                    html += `
                        <div style="padding:18px; background:rgba(234,179,8,0.08); border:1px solid rgba(234,179,8,0.25); border-radius:10px; font-size:var(--fs-body); color:#fde047; text-align:center; line-height:1.6;">
                            <i class="fa-solid fa-calendar-xmark" style="font-size:var(--fs-title); margin-bottom:6px; display:block; color:#facc15;"></i>
                            <strong>${isEn ? "Talent domains for selected characters are closed today!" : "Os domínios de talento dos personagens selecionados estão fechados hoje!"}</strong><br>
                            <span style="font-size:var(--fs-body); color:#94a3b8;">${isEn ? "Uncheck the option above to view all ascension, boss and talent materials even when domains are closed." : "Desmarque a opção <strong>\"Apenas Materiais Abertos Hoje\"</strong> acima para visualizar todos os materiais de ascensão, chefes e talentos mesmo com o domínio fechado."}</span>
                        </div>
                    `;
                } else {
                    html += `
                        <div style="padding:18px; background:rgba(255,255,255,0.02); border-radius:10px; font-size:var(--fs-body); color:#94a3b8; text-align:center;">
                            <i class="fa-solid fa-circle-check" style="color:#10b981; margin-right:6px;"></i>
                            ${isEn ? `No selected characters need ascension at the moment. All selected are at maximum level (${maxLvl}) with up-to-date talents and weapons!` : `Nenhum personagem selecionado precisa de ascensão no momento. Todos os selecionados estão no nível máximo (${maxLvl}) com talentos e armas atualizados!`}
                        </div>
                    `;
                }
            } else {
                html += _renderFarmListToolbar(gameId, data.domain_plan);
                const priorityOf = (t) => {
                    const lacksLevel = t.level < t.max_level;
                    if (lacksLevel && t.farmable_today !== false) return 1;
                    return lacksLevel || t.items_needed?.talents ? 2 : 3;
                };
                [...displayTargets].sort((a, b) => priorityOf(a) - priorityOf(b)).forEach(t => {
                    const gradeColors = { SSS: "#F5B82E", SS: "#ec4899", S: "#22C55E", A: "#38BDF8", B: "#9BA1AE", C: "#68707E", D: "#EF4444" };
                    const gColor = gradeColors[t.grade] || "#9BA1AE";
                    const elemColor = window.UiMotion?.getElementAccentColor(t.element) || "var(--game-accent)";
                    const pct = Math.min(100, Math.round((t.level / t.max_level) * 100));
                    const isP1 = priorityOf(t) === 1;
                    const isP2 = priorityOf(t) === 2;
                    const pLabel = isP1 ? "P1" : (isP2 ? "P2" : "P3");
                    const pCls = isP1 ? "is-p1" : (isP2 ? "is-p2" : "is-p3");
                    const pStampCls = isP1 ? "is-gold-solid" : (isP2 ? "is-green" : "is-cyan");
                    const estEnergy = isP1 ? (gameId === "zzz" ? 180 : 160) : (isP2 ? (gameId === "zzz" ? 120 : 80) : 40);
                    const energyIconHtml = typeof window.renderResourceIcon === "function" ? window.renderResourceIcon(gameId, "energy", { size: 14 }) : `<i class="fa-solid fa-bolt"></i>`;

                    html += `
                        <details class="rpg-op-row farm-op-row farm-target-row ${pCls}" data-char="${escapeHtml(t.name)}" data-prio="${pLabel}" data-cost="${estEnergy}">
                            <summary class="farm-op-summary">
                            <div class="farm-op-side">
                                <span class="rpg-stamp farm-op-prio ${pStampCls}"><span>${escapeHtml(pLabel)}</span></span>
                                ${t.icon ? `<img src="${escapeHtml(t.icon)}" class="farm-op-avatar" width="48" height="48" loading="lazy" decoding="async" style="border-color: ${elemColor};" alt="${escapeHtml(t.name)}">` : ''}
                                <span class="farm-op-energy" title="${isEn ? "Estimated energy cost" : "Custo estimado de energia"}">${energyIconHtml}<span>~${estEnergy}</span></span>
                            </div>
                            <div class="farm-op-main">
                                <div class="farm-op-head">
                                    <div class="farm-op-title-group">
                                        <strong>${escapeHtml(t.name)}</strong>
                                        <span class="rpg-stamp is-muted" style="border-color: ${elemColor}; color: ${elemColor};"><span>${escapeHtml(window.formatElementDisplayName ? window.formatElementDisplayName(t.element) : (t.element || (isEn ? "Element" : "Elemento")))}</span></span>
                                        <span class="farm-op-lvl-bar">
                                            <span>${isEn ? "Lv." : "Nv."} ${t.level}</span>
                                            <span class="farm-op-track"><span style="width:${pct}%; background:${elemColor};"></span></span>
                                        </span>
                                    </div>
                                    <div class="farm-op-badges">
                                        ${t.talent_priority ? `<span class="rpg-stamp is-accent"><span>${isEn ? "Prio:" : "Prio:"} ${escapeHtml(t.talent_priority)}</span></span>` : ''}
                                        ${t.level < t.max_level ? `<span class="rpg-stamp is-red"><span>ASC ${t.level}/${t.max_level}</span></span>` : ""}
                                        <span class="rpg-stamp" style="border-color: ${gColor}; color: ${gColor};"><span>${escapeHtml(t.grade)} · ${t.score.toFixed(1)}%</span></span>
                                    </div>
                                </div>
                            </div>
                            <i class="fa-solid fa-chevron-down farm-op-chevron" aria-hidden="true"></i>
                            </summary>
                            <div class="farm-op-details">
                    `;

                    const gameIdStr = (t.game_id || gameId || "genshin").toLowerCase().trim();
                    const ic = (t.items_needed && t.items_needed.icons) || {};

                    const defaultTermsByGame = isEn ? {
                        genshin: {
                            currency_name: "Mora",
                            xp_book_name: "Hero's Wit",
                            talent_category: "Talents",
                            green_book: "Teachings (2★)",
                            blue_book: "Guide (3★)",
                            purple_book: "Philosophies (4★)",
                            enemy_t1: "Common Enemy Drop (1★)",
                            enemy_t2: "Uncommon Enemy Drop (2★)",
                            enemy_t3: "Rare Enemy Drop (3★)",
                            boss_mat: "Field Boss Material",
                            weekly_boss_mat: "Weekly Boss Material",
                            crown_mat: "Crown of Insight",
                            ore_name: "Mystic Enhancement Ore",
                            w_mat_green: "Weapon Domain Mat. (2★)",
                            w_mat_blue: "Weapon Domain Mat. (3★)",
                            w_mat_purple: "Weapon Domain Mat. (4★)",
                            w_mat_gold: "Weapon Domain Mat. (5★)"
                        },
                        hsr: {
                            currency_name: "Credits",
                            xp_book_name: "Traveler's Guide",
                            talent_category: "Traces",
                            green_book: "Trace Material (2★)",
                            blue_book: "Trace Material (3★)",
                            purple_book: "Trace Material (4★)",
                            enemy_t1: "Enemy Component (1★)",
                            enemy_t2: "Enemy Core (2★)",
                            enemy_t3: "Enemy Essence (3★)",
                            boss_mat: "Stagnant Shadow Material",
                            weekly_boss_mat: "Echo of War Material",
                            crown_mat: "Tracks of Destiny",
                            ore_name: "Refined Aether",
                            w_mat_green: "Light Cone Material (2★)",
                            w_mat_blue: "Light Cone Material (3★)",
                            w_mat_purple: "Light Cone Material (4★)",
                            w_mat_gold: "Light Cone Material (5★)"
                        },
                        zzz: {
                            currency_name: "Dennys",
                            xp_book_name: "Official Investigator Log",
                            talent_category: "Skills",
                            green_book: "Basic Skill Chip (2★)",
                            blue_book: "Advanced Skill Chip (3★)",
                            purple_book: "Specialized Skill Chip (4★)",
                            enemy_t1: "Basic Certification Seal (1★)",
                            enemy_t2: "Advanced Certification Seal (2★)",
                            enemy_t3: "Specialized Certification Seal (3★)",
                            boss_mat: "Higher Dimensional Data",
                            weekly_boss_mat: "Notorious Hunt Material",
                            crown_mat: "Hamster Cage Pass",
                            ore_name: "W-Engine Power Supply",
                            w_mat_green: "Basic W-Engine Component (2★)",
                            w_mat_blue: "Advanced W-Engine Component (3★)",
                            w_mat_purple: "Specialized Component (4★)",
                            w_mat_gold: "Master Component (5★)"
                        }
                    } : {
                        genshin: {
                            currency_name: "Mora",
                            xp_book_name: "EXP do Herói",
                            talent_category: "Talentos",
                            green_book: "Ensinamentos (2★)",
                            blue_book: "Guia (3★)",
                            purple_book: "Filosofias (4★)",
                            enemy_t1: "Drop Inimigo Comum (1★)",
                            enemy_t2: "Drop Inimigo Incomum (2★)",
                            enemy_t3: "Drop Inimigo Raro (3★)",
                            boss_mat: "Material de Chefe de Campo",
                            weekly_boss_mat: "Material de Chefe Semanal",
                            crown_mat: "Coroa da Sabedoria",
                            ore_name: "Minério de Amplificação Místico",
                            w_mat_green: "Material de Domínio de Arma (2★)",
                            w_mat_blue: "Material de Domínio de Arma (3★)",
                            w_mat_purple: "Material de Domínio de Arma (4★)",
                            w_mat_gold: "Material de Domínio de Arma (5★)"
                        },
                        hsr: {
                            currency_name: "Créditos",
                            xp_book_name: "Guia do Mochileiro",
                            talent_category: "Rastros",
                            green_book: "Esboço / Mat. de Traço (2★)",
                            blue_book: "Dinâmica / Mat. de Traço (3★)",
                            purple_book: "Conhecimento / Mat. de Traço (4★)",
                            enemy_t1: "Componente de Inimigo (1★)",
                            enemy_t2: "Núcleo de Inimigo (2★)",
                            enemy_t3: "Essência de Inimigo (3★)",
                            boss_mat: "Material de Sombra Estagnada",
                            weekly_boss_mat: "Material do Eco da Guerra",
                            crown_mat: "Rastro do Destino",
                            ore_name: "Éter Refinado",
                            w_mat_green: "Componente de Cone de Luz (2★)",
                            w_mat_blue: "Módulo de Cone de Luz (3★)",
                            w_mat_purple: "Núcleo de Cone de Luz (4★)",
                            w_mat_gold: "Matriz de Cone de Luz (5★)"
                        },
                        zzz: {
                            currency_name: "Dennys",
                            xp_book_name: "Registro Oficial de Investigador",
                            talent_category: "Habilidades",
                            green_book: "Chip Básico de Habilidade (2★)",
                            blue_book: "Chip Avançado de Habilidade (3★)",
                            purple_book: "Chip Especializado de Habilidade (4★)",
                            enemy_t1: "Sinalizador Básico (1★)",
                            enemy_t2: "Sinalizador Avançado (2★)",
                            enemy_t3: "Sinalizador Especializado (3★)",
                            boss_mat: "Dado de Alta Dimensão",
                            weekly_boss_mat: "Material de Caça Notória",
                            crown_mat: "Passaporte da Gaiola de Hamster",
                            ore_name: "Fonte de Alimentação de W-Engine",
                            w_mat_green: "Componente Básico de W-Engine (2★)",
                            w_mat_blue: "Componente Avançado de W-Engine (3★)",
                            w_mat_purple: "Componente Especializado (4★)",
                            w_mat_gold: "Componente Mestre (5★)"
                        }
                    };

                    const terms = Object.assign({}, defaultTermsByGame[gameIdStr] || defaultTermsByGame.genshin, (t.items_needed && t.items_needed.terms) || {});

                    const defaultIconsByGame = {
                        genshin: {
                            mora: "https://enka.network/ui/UI_ItemIcon_202.png",
                            xp: "https://enka.network/ui/UI_ItemIcon_104003.png",
                            talent_book: "https://enka.network/ui/UI_ItemIcon_104303.png",
                            boss: "https://enka.network/ui/UI_ItemIcon_113001.png",
                            weekly_boss: "https://enka.network/ui/UI_ItemIcon_113021.png",
                            crown: "https://enka.network/ui/UI_ItemIcon_104319.png",
                            weapon_ore: "https://enka.network/ui/UI_ItemIcon_104013.png"
                        },
                        hsr: {
                            mora: "https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/icon/item/2.png",
                            xp: "https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/icon/item/22.png",
                            talent_book: "https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/icon/item/110.png",
                            boss: "https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/icon/item/201.png",
                            weekly_boss: "https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/icon/item/3.png",
                            crown: "https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/icon/item/11.png",
                            weapon_ore: "https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/icon/item/102.png"
                        },
                        zzz: {
                            mora: "https://act-webstatic.hoyoverse.com/darkmatter/nap/prod_gf_cn/item_icon_u8d5de/4fde02b5f3a4c790dcbef6c74cb4fabf.png",
                            xp: "https://act-webstatic.hoyoverse.com/darkmatter/nap/prod_gf_cn/item_icon_u8d5de/55c259888e808554c02a3161944d7868.png",
                            talent_book: "https://act-webstatic.hoyoverse.com/darkmatter/nap/prod_gf_cn/item_icon_u8d5de/ba07d11da190b24386fca2f75b4581a0.png",
                            boss: "https://act-webstatic.hoyoverse.com/darkmatter/nap/prod_gf_cn/item_icon_u8d5de/e1c89620556d60ab11c7b143162d0f4a.png",
                            weekly_boss: "https://act-webstatic.hoyoverse.com/darkmatter/nap/prod_gf_cn/item_icon_u8d5de/2196659ee41fc22d1533519c53644f37.png",
                            crown: "https://act-webstatic.hoyoverse.com/darkmatter/nap/prod_gf_cn/item_icon_u8d5de/faeebca44b20e03ee23b610c4f8ea03d.png",
                            weapon_ore: "https://act-webstatic.hoyoverse.com/darkmatter/nap/prod_gf_cn/item_icon_u8d5de/4f1444b51f52e8e0ad4a8dc13432b04f.png"
                        }
                    };

                    const finalIcons = Object.assign({}, defaultIconsByGame[gameIdStr] || defaultIconsByGame.genshin, ic);

                    const moraIcon = `<img src="${escapeHtml(finalIcons.mora)}" width="18" height="18" loading="lazy" decoding="async" style="width:18px; height:18px; vertical-align:middle; margin-right:4px; object-fit:contain;" onerror="this.onerror=null; this.outerHTML=' ';">`;
                    const xpIcon = `<img src="${escapeHtml(finalIcons.xp)}" width="18" height="18" loading="lazy" decoding="async" style="width:18px; height:18px; vertical-align:middle; margin-right:4px; object-fit:contain;" onerror="this.onerror=null; this.outerHTML=' ';">`;
                    const talentIcon = `<img src="${escapeHtml(finalIcons.talent_book)}" width="18" height="18" loading="lazy" decoding="async" style="width:18px; height:18px; vertical-align:middle; margin-right:4px; object-fit:contain;" onerror="this.onerror=null; this.outerHTML=' ';">`;
                    const bossIcon = `<img src="${escapeHtml(finalIcons.boss)}" width="18" height="18" loading="lazy" decoding="async" style="width:18px; height:18px; vertical-align:middle; margin-right:4px; object-fit:contain;" onerror="this.onerror=null; this.outerHTML=' ';">`;

                    // Helper para renderizar ícone com fallback seguro
                    const makeMatIcon = (src, fallbackSrc, size = 18) => {
                        const effectiveSrc = src || fallbackSrc;
                        return `<img src="${escapeHtml(effectiveSrc)}" width="${size}" height="${size}" loading="lazy" decoding="async" style="width:${size}px; height:${size}px; vertical-align:middle; margin-right:4px; object-fit:contain; border-radius:0;" onerror="this.onerror=null; this.src='${fallbackSrc}';">`;
                    };

                    // 1. Ascensão de Personagem
                    if (t.items_needed && t.items_needed.ascension) {
                        const asc = t.items_needed.ascension;
                        const bIconHtml = makeMatIcon(asc.boss_item_icon, finalIcons.boss);
                        const specIconHtml = makeMatIcon(asc.specialty_icon, finalIcons.boss);
                        html += `
                            <div style="background:#0D0E11; padding:10px 12px; border:1px solid #2B303B; border-radius:0; border-left:3px solid #ef4444;">
                                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px; flex-wrap:wrap; gap:6px;">
                                    <strong style="color:#f87171; display:flex; align-items:center; gap:6px; font-size:var(--fs-body);">
                                         ${isEn ? "Level Up & Character Ascension" : "Elevação de Nível & Ascensão do Personagem"} (${isEn ? "Lv." : "Nv."} ${t.level} ➔ ${isEn ? "Lv." : "Nv."} ${t.max_level})
                                    </strong>
                                    <span style="font-size:var(--fs-label); padding:2px 8px; border-radius:0; background:#14161A; border:1px solid rgba(34,197,94,0.45); color:#34d399; font-weight:700;">
                                        <i class="fa-solid fa-earth-americas"></i> ${isEn ? "Open Today (Field Boss & Specialties 24/7)" : "Aberto Hoje (Chefe de Campo & Especialidades 24/7)"}
                                    </span>
                                </div>
                                <div style="color:#cbd5e1; line-height:1.6; font-size:var(--fs-body); display:grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap:6px;">
                                    <div>${xpIcon} <strong>${escapeHtml(terms.xp_book_name)}:</strong> ${asc.xp_needed.toLocaleString()} EXP (~${asc.xp_books_purple} ${isEn ? "Purples" : "un. Roxos"})</div>
                                    <div>${moraIcon} <strong>${escapeHtml(terms.currency_name)}:</strong> ${asc.currency_needed.toLocaleString()}</div>
                                    ${asc.boss_items_needed > 0 ? `<div>${bIconHtml} <strong>${escapeHtml(asc.boss_item_name || terms.boss_mat)}:</strong> ${asc.boss_items_needed} ${isEn ? "pcs." : "un."}</div>` : ''}
                                    ${asc.local_specialty ? `<div>${specIconHtml} <strong>${asc.local_specialty}:</strong> ${isEn ? "Local Specialty" : "Especialidade Local"}</div>` : ''}
                                </div>
                            </div>
                        `;
                    }

                    // 2. Talentos / Habilidades
                    if (t.items_needed && t.items_needed.talent_upgrade_details && t.items_needed.talent_upgrade_details.length > 0) {
                        const isTalentOpen = t.talent_domain_open !== false;
                        html += `
                            <div style="background:#0D0E11; padding:10px 12px; border:1px solid #2B303B; border-radius:0; border-left:3px solid #38bdf8;">
                                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px; flex-wrap:wrap; gap:6px;">
                                    <strong style="color:#38bdf8; display:flex; align-items:center; gap:6px; font-size:var(--fs-body);">
                                         ${isEn ? `Detailed ${terms.talent_category} Upgrades:` : `Elevação de ${terms.talent_category} Detalhada por Habilidade:`}
                                    </strong>
                                    ${gameIdStr === "genshin" ? `
                                        <span style="font-size:var(--fs-label); padding:2px 8px; border-radius:0; background:#14161A; border:1px solid ${isTalentOpen ? 'rgba(56,189,248,0.45)' : 'rgba(245,184,46,0.45)'}; color:${isTalentOpen ? '#38bdf8' : '#F5B82E'}; font-weight:700;">
                                            <i class="fa-solid ${isTalentOpen ? 'fa-door-open' : 'fa-clock'}"></i> ${isTalentOpen ? (isEn ? 'Domain Open Today!' : 'Domínio Aberto Hoje!') : (isEn ? 'Domain Closed Today' : 'Domínio Fechado Hoje')}
                                        </span>
                                    ` : ''}
                                </div>
                                <div style="display:flex; flex-direction:column; gap:6px;">
                        `;
                        t.items_needed.talent_upgrade_details.forEach(td => {
                            let matsList = [];
                            if (td.green_books > 0) matsList.push(`${makeMatIcon(td.green_book_icon, finalIcons.talent_book)} ${td.green_books}x ${escapeHtml(td.green_book_name || terms.green_book)}`);
                            if (td.blue_books > 0) matsList.push(`${makeMatIcon(td.blue_book_icon, finalIcons.talent_book)} ${td.blue_books}x ${escapeHtml(td.blue_book_name || terms.blue_book)}`);
                            if (td.purple_books > 0) matsList.push(`${makeMatIcon(td.purple_book_icon, finalIcons.talent_book)} ${td.purple_books}x ${escapeHtml(td.purple_book_name || terms.purple_book)}`);
                            if (td.enemy_tier1 > 0) matsList.push(`${makeMatIcon(td.enemy_t1_icon, finalIcons.boss)} ${td.enemy_tier1}x ${escapeHtml(td.enemy_t1_name || terms.enemy_t1 || 'Drop Inimigo (1★)')}`);
                            if (td.enemy_tier2 > 0) matsList.push(`${makeMatIcon(td.enemy_t2_icon, finalIcons.boss)} ${td.enemy_tier2}x ${escapeHtml(td.enemy_t2_name || terms.enemy_t2 || 'Drop Inimigo (2★)')}`);
                            if (td.enemy_tier3 > 0) matsList.push(`${makeMatIcon(td.enemy_t3_icon, finalIcons.boss)} ${td.enemy_tier3}x ${escapeHtml(td.enemy_t3_name || terms.enemy_t3 || 'Drop Inimigo (3★)')}`);
                            if (td.weekly_boss_mats > 0) matsList.push(`${makeMatIcon(td.weekly_boss_mat_icon, finalIcons.weekly_boss)} ${td.weekly_boss_mats}x ${escapeHtml(td.weekly_boss_mat_name || terms.weekly_boss_mat)}`);
                            if (td.crowns_needed > 0) matsList.push(`${makeMatIcon(td.crown_icon, finalIcons.crown)} ${td.crowns_needed}x ${escapeHtml(td.crown_mat_name || terms.crown_mat)}`);

                            const skillIconHtml = td.skill_icon ? `<img src="${escapeHtml(td.skill_icon)}" width="20" height="20" loading="lazy" decoding="async" style="width:20px; height:20px; vertical-align:middle; margin-right:6px; object-fit:contain; border-radius:0; background:#14161A; border:1px solid #2B303B; padding:2px;">` : talentIcon;

                            html += `
                                <div style="background:#14161A; padding:8px 12px; border-radius:0; border:1px solid #2B303B;">
                                    <div style="font-weight:700; color:#F2F4F8; display:flex; justify-content:space-between; align-items:center; font-size:var(--fs-body);">
                                        <span style="display:flex; align-items:center; gap:4px;">${skillIconHtml} ${escapeHtml(td.skill_name)}</span>
                                        <span style="font-size:var(--fs-label); color:#38bdf8; background:#0D0E11; border:1px solid rgba(56,189,248,0.45); padding:2px 8px; border-radius:0; font-weight:700;">
                                            ${isEn ? "Lv." : "Nv."} ${td.current_level} ➔ ${isEn ? "Lv." : "Nv."} ${td.target_level}
                                        </span>
                                    </div>
                                    <div style="font-size:var(--fs-label); color:#cbd5e1; margin-top:5px; display:flex; gap:12px; flex-wrap:wrap; align-items:center;">
                                        <span>${moraIcon} <strong>${escapeHtml(terms.currency_name)}:</strong> ${td.currency_needed.toLocaleString()}</span>
                                        ${matsList.length > 0 ? `<span style="display:flex; gap:8px; align-items:center; flex-wrap:wrap;">${matsList.join(" • ")}</span>` : ''}
                                    </div>
                                </div>
                            `;
                        });
                        html += `
                                </div>
                            </div>
                        `;
                    }

                    // 3. Arma / W-Engine Equipado
                    if (t.items_needed && t.items_needed.weapon_upgrade_details) {
                        const wd = t.items_needed.weapon_upgrade_details;
                        const wIconImg = wd.weapon_icon ? `<img src="${escapeHtml(wd.weapon_icon)}" width="24" height="24" loading="lazy" decoding="async" style="width:24px; height:24px; object-fit:contain; background:#14161A; border-radius:0; padding:2px; border:1px solid #2B303B;">` : '';

                        let wMats = [];
                        if (wd.ores_needed > 0) wMats.push(`<div>${makeMatIcon(wd.ore_icon, finalIcons.weapon_ore)} <strong>${escapeHtml(wd.ore_name || terms.ore_name)}:</strong> ~${wd.ores_needed} un.</div>`);
                        if (wd.w_mat_green > 0) wMats.push(`<div>${makeMatIcon(wd.w_mat_green_icon, finalIcons.weapon_mat)} <strong>${escapeHtml(wd.w_mat_green_name || terms.w_mat_green || (isEn ? 'Weapon Domain Mat. (2★)' : 'Mat. Domínio Arma (2★)'))}:</strong> ${wd.w_mat_green} un.</div>`);
                        if (wd.w_mat_blue > 0) wMats.push(`<div>${makeMatIcon(wd.w_mat_blue_icon, finalIcons.weapon_mat)} <strong>${escapeHtml(wd.w_mat_blue_name || terms.w_mat_blue || (isEn ? 'Weapon Domain Mat. (3★)' : 'Mat. Domínio Arma (3★)'))}:</strong> ${wd.w_mat_blue} un.</div>`);
                        if (wd.w_mat_purple > 0) wMats.push(`<div>${makeMatIcon(wd.w_mat_purple_icon, finalIcons.weapon_mat)} <strong>${escapeHtml(wd.w_mat_purple_name || terms.w_mat_purple || (isEn ? 'Weapon Domain Mat. (4★)' : 'Mat. Domínio Arma (4★)'))}:</strong> ${wd.w_mat_purple} un.</div>`);
                        if (wd.w_mat_gold > 0) wMats.push(`<div>${makeMatIcon(wd.w_mat_gold_icon, finalIcons.weapon_mat)} <strong>${escapeHtml(wd.w_mat_gold_name || terms.w_mat_gold || (isEn ? 'Weapon Domain Mat. (5★)' : 'Mat. Domínio Arma (5★)'))}:</strong> ${wd.w_mat_gold} un.</div>`);
                        if (wd.w_enemy_t1 > 0) wMats.push(`<div>${makeMatIcon(wd.w_enemy_t1_icon, finalIcons.boss)} <strong>${escapeHtml(wd.w_enemy_t1_name || terms.enemy_t1 || 'Drop Inimigo (1★)')}:</strong> ${wd.w_enemy_t1} un.</div>`);
                        if (wd.w_enemy_t2 > 0) wMats.push(`<div>${makeMatIcon(wd.w_enemy_t2_icon, finalIcons.boss)} <strong>${escapeHtml(wd.w_enemy_t2_name || terms.enemy_t2 || 'Drop Inimigo (2★)')}:</strong> ${wd.w_enemy_t2} un.</div>`);
                        if (wd.w_enemy_t3 > 0) wMats.push(`<div>${makeMatIcon(wd.w_enemy_t3_icon, finalIcons.boss)} <strong>${escapeHtml(wd.w_enemy_t3_name || terms.enemy_t3 || 'Drop Inimigo (3★)')}:</strong> ${wd.w_enemy_t3} un.</div>`);
                        if (wd.currency_needed > 0) wMats.push(`<div>${moraIcon} <strong>${escapeHtml(terms.currency_name)}:</strong> ${wd.currency_needed.toLocaleString()}</div>`);

                        html += `
                            <div style="background:#0D0E11; padding:10px 12px; border:1px solid #2B303B; border-radius:0; border-left:3px solid #22C55E;">
                                <strong style="color:#4ADE80; display:flex; align-items:center; gap:8px; margin-bottom:6px; font-size:var(--fs-body);">
                                    ${wIconImg} ${isEn ? "Equipped Weapon Ascension" : "Elevação da Arma Equipada"} (${escapeHtml(wd.weapon_name)}) - ${isEn ? "Lv." : "Nv."} ${wd.current_level} ➔ ${isEn ? "Lv." : "Nv."} ${wd.target_level}
                                </strong>
                                <div style="color:#cbd5e1; line-height:1.6; font-size:var(--fs-body); display:grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap:6px;">
                                    ${wMats.join("")}
                                </div>
                            </div>
                        `;
                    }

                    // 4. Relíquias / Discos
                    if (t.items_needed && t.items_needed.relics) {
                        html += `
                            <div style="background:#0D0E11; padding:8px 10px; border:1px solid #2B303B; border-radius:0; border-left:3px solid #F5B82E;">
                                <strong style="color:#F5B82E; display:block; margin-bottom:2px;"> ${isEn ? (gameIdStr === "zzz" ? "Drive Discs & Equipment:" : "Relics & Equipment:") : (gameIdStr === "zzz" ? "Discos de Acionamento & Equipamentos:" : "Relíquias & Equipamentos:")}</strong>
                                <div style="color:#cbd5e1;">${escapeHtml(t.items_needed.relics)}</div>
                            </div>
                        `;
                    }

                    html += `
                            </div>
                        </details>
                    `;
                });
                html += `</div></div>`;
            }

            body.innerHTML = html;
            _setupFarmList(body.querySelector(".farm-list"), isEn, gameId, data.domain_plan);
            body.querySelectorAll("[data-farm-focus]").forEach(btn => btn.addEventListener("click", () => {
                const action = btn.dataset.farmFocus;
                if (action === "pick") {
                    window.openFarmCharSelectorModal(gameId, targetContainerId);
                    return;
                }
                if (action === "all") localStorage.setItem(`hoyo_farm_selected_${gameId}`, JSON.stringify(allRosterNames));
                else localStorage.removeItem(`hoyo_farm_selected_${gameId}`);
                window.loadFarmData(gameId, targetContainerId);
            }));
            window.UiMotion?.applyStagger?.(body, ".farm-op-row", 12);

            // Event Listener para Filtro do Dia Genshin
            const cbFarmable = document.getElementById(`${targetContainerId}-farmable-only`);
            if (cbFarmable) {
                cbFarmable.addEventListener("change", (e) => {
                    localStorage.setItem(farmableOnlyKey, e.target.checked ? "true" : "false");
                    window.loadFarmData(gameId, targetContainerId);
                });
            }

        } catch (e) {
            console.error("Erro na Central de Farm:", e);
            body.innerHTML = `
                <div class="error-state-box" style="padding: 32px 20px; text-align: center; background: rgba(239, 68, 68, 0.08); border: 1px solid rgba(239, 68, 68, 0.25); border-radius: 14px;">
                    <div style="width: 46px; height: 46px; border-radius: 50%; background: rgba(239, 68, 68, 0.15); display: inline-flex; align-items: center; justify-content: center; margin-bottom: 12px; color: #ef4444; font-size: var(--fs-stage);">
                        <i class="fa-solid fa-triangle-exclamation"></i>
                    </div>
                    <h4 style="color: var(--text-primary); font-size: var(--fs-title); font-weight: 700; margin-bottom: 6px;">Não foi possível carregar a Central de Farm</h4>
                    <p style="color: var(--text-secondary); font-size: var(--fs-body); max-width: 440px; margin: 0 auto 16px auto; line-height: 1.4;">Ocorreu uma falha ao obter o cronograma de domínios. Verifique sua conexão e tente novamente.</p>
                    <sakuga-button onclick="window.loadFarmData('${gameId}', '${targetContainerId}')" class="sk-sm sk-accent-danger">
                        <i class="fa-solid fa-rotate-right"></i> ${isEn ? "Try again" : "Tentar de novo"}
                    </sakuga-button>
                </div>
            `;
        }
    };

    // ==========================================
    // 2.0 CONTROLADOR DO SELETOR VISUAL DE PERSONAGENS ALVO DO FARM
    // ==========================================
    window.openFarmCharSelectorModal = async (gameId = "genshin", targetContainerId = "tab-farm-content-body") => {
        window.currentFarmModalGame = gameId;
        window.currentFarmModalContainer = targetContainerId;

        const modal = document.getElementById("modal-farm-char-selector");
        if (!modal) return;

        // Atualiza abas do modal
        document.querySelectorAll(".farm-modal-game-btn").forEach(btn => {
            if (btn.dataset.game === gameId) {
                btn.classList.add("active");
                btn.style.background = "#10b981";
                btn.style.color = "#fff";
                btn.style.fontWeight = "700";
            } else {
                btn.classList.remove("active");
                btn.style.background = "transparent";
                btn.style.color = "#94a3b8";
                btn.style.fontWeight = "normal";
            }
        });

        // Carrega seleção salva
        const storageKey = `hoyo_farm_selected_${gameId}`;
        let savedSelected = null;
        try {
            const rawSaved = localStorage.getItem(storageKey);
            if (rawSaved) {
                const parsed = JSON.parse(rawSaved);
                if (Array.isArray(parsed)) savedSelected = parsed;
            }
        } catch(e) {}

        // Busca lista de personagens do cache ou API
        let rosterList = window.farmRosterCache[gameId] || [];
        if (rosterList.length === 0) {
            try {
                const res = await fetch(`/api/farming/today/${gameId}`);
                if (res.ok) {
                    const d = await res.json();
                    rosterList = d.all_roster_characters || (d.all_roster_names || []).map(n => ({ name: n, level: 90, rarity: 5, icon: '' }));
                    window.farmRosterCache[gameId] = rosterList;
                }
            } catch(e) {}
        }

        if (savedSelected && Array.isArray(savedSelected)) {
            if (savedSelected.includes("__none__")) {
                window.farmModalSelectedSet = new Set();
            } else {
                window.farmModalSelectedSet = new Set(savedSelected);
            }
        } else {
            window.farmModalSelectedSet = new Set(window.farmFocusCache[gameId] || rosterList.map(c => c.name));
        }

        // Reseta campo de busca e filtros
        const searchInput = document.getElementById("farm-char-search-input");
        if (searchInput) searchInput.value = "";
        window.currentFarmFilterPill = "all";
        document.querySelectorAll(".farm-filter-pill").forEach(p => {
            if (p.dataset.filter === "all") p.classList.add("active");
            else p.classList.remove("active");
        });

        window.renderFarmModalGrid();
        modal.style.display = "flex";
    };

    window.closeFarmCharSelectorModal = () => {
        const modal = document.getElementById("modal-farm-char-selector");
        if (modal) modal.style.display = "none";
    };

    window.switchFarmModalGame = (gameId) => {
        window.currentFarmModalGame = gameId;
        window.openFarmCharSelectorModal(gameId, window.currentFarmModalContainer);
    };

    window.renderFarmModalGrid = (signal) => {
        if (signal?.aborted) return;
        const grid = document.getElementById("farm-modal-char-grid");
        const countEl = document.getElementById("farm-modal-selection-count");
        if (!grid) return;

        const gameId = window.currentFarmModalGame || "genshin";
        const rosterList = window.farmRosterCache[gameId] || [];
        const rawSearch = (document.getElementById("farm-char-search-input")?.value || "").toLowerCase().trim();
        const searchVal = rawSearch.length >= 2 ? rawSearch : "";
        const filterType = window.currentFarmFilterPill || "all";

        let filtered = rosterList.filter(c => {
            const nameMatch = !searchVal || (c.name || "").toLowerCase().includes(searchVal) || (typeof formatCharacterName === 'function' && formatCharacterName(c.name).toLowerCase().includes(searchVal));
            if (!nameMatch) return false;

            const rarityNum = parseInt(c.rarity) || (String(c.rarity).includes("5") || String(c.rarity).toUpperCase() === "S" ? 5 : 4);
            if (filterType === "5star" && rarityNum !== 5) return false;
            if (filterType === "4star" && rarityNum !== 4) return false;
            if (filterType === "pending" && !c.needs_ascension) return false;
            if (filterType === "needs_build" && !c.needs_relics) return false;

            return true;
        });

        if (countEl) {
            countEl.innerText = `${window.farmModalSelectedSet.size} / ${rosterList.length} ${isEn ? "selected" : "selecionados"}`;
        }

        if (filtered.length === 0) {
            grid.innerHTML = `<div style="grid-column: 1 / -1; padding: 24px; text-align: center; color: #94a3b8; font-size: var(--fs-body);">${isEn ? "No characters found matching the applied filters." : "Nenhum personagem encontrado com os filtros aplicados."}</div>`;
            return;
        }

        const gradeColors = { SSS: "#f59e0b", SS: "#ec4899", S: "#10b981", A: "#3b82f6", B: "#8b5cf6", C: "#6b7280", D: "#ef4444" };

        let html = "";
        filtered.forEach(c => {
            const isSelected = window.farmModalSelectedSet.has(c.name);
            const isFiveStar = (parseInt(c.rarity) === 5) || String(c.rarity).includes("5") || String(c.rarity).toUpperCase() === "S";
            const gColor = gradeColors[c.grade] || "#94a3b8";

            html += `
                <div class="farm-char-card ${isSelected ? 'selected' : ''} ${isFiveStar ? 'five-star' : 'four-star'}" data-char-name="${escapeHtml(c.name)}" onclick="window.toggleFarmModalCharCard(${jsArg(c.name)})">
                    <div class="card-check-badge">
                        <i class="fa-solid fa-check"></i>
                    </div>
                    <div class="avatar-wrapper">
                        <img src="${escapeHtml(c.icon || '/assets/logo.png')}" width="38" height="38" loading="lazy" decoding="async" onerror="this.src='/assets/logo.png'" style="width: 100%; height: 100%; object-fit: cover;">
                    </div>
                    <div style="font-weight: 700; color: #fff; font-size: var(--fs-body); margin-bottom: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; width: 100%;">
                        ${escapeHtml(typeof formatCharacterName === 'function' ? formatCharacterName(c.name) : c.name)}
                    </div>
                    <div style="display: flex; gap: 4px; align-items: center; justify-content: center; flex-wrap: wrap;">
                        <span style="font-size: var(--fs-label); padding: 1px 5px; border-radius: 4px; background: rgba(255,255,255,0.08); color: #cbd5e1;">${isEn ? 'Lv.' : 'Nv.'} ${c.level}</span>
                        ${c.grade && c.grade !== 'N/A' ? `<span style="font-size: var(--fs-label); padding: 1px 5px; border-radius: 4px; background: ${gColor}22; color: ${gColor}; font-weight: 700; border: 1px solid ${gColor}44;">${escapeHtml(c.grade)}</span>` : ''}
                    </div>
                </div>
            `;
        });

        grid.innerHTML = html;
    };

    window.toggleFarmModalCharCard = (charName) => {
        let isSelected;
        if (window.farmModalSelectedSet.has(charName)) {
            window.farmModalSelectedSet.delete(charName);
            isSelected = false;
        } else {
            window.farmModalSelectedSet.add(charName);
            isSelected = true;
        }

        const grid = document.getElementById("farm-modal-char-grid");
        if (grid) {
            const cardEl = Array.from(grid.querySelectorAll(".farm-char-card"))
                .find(el => el.dataset.charName === charName);
            if (cardEl) {
                cardEl.classList.toggle("selected", isSelected);
            }
        }

        const countEl = document.getElementById("farm-modal-selection-count");
        if (countEl) {
            const gameId = window.currentFarmModalGame || "genshin";
            const rosterList = window.farmRosterCache[gameId] || [];
            countEl.innerText = `${window.farmModalSelectedSet.size} / ${rosterList.length} ${window.isEn ? "selected" : "selecionados"}`;
        }
    };

    window.selectAllFarmModalChars = () => {
        const gameId = window.currentFarmModalGame || "genshin";
        const rosterList = window.farmRosterCache[gameId] || [];
        rosterList.forEach(c => window.farmModalSelectedSet.add(c.name));
        window.renderFarmModalGrid();
    };

    window.deselectAllFarmModalChars = () => {
        window.farmModalSelectedSet.clear();
        window.renderFarmModalGrid();
    };

    window.selectMetaPicksFarmModal = () => {
        const gameId = window.currentFarmModalGame || "genshin";
        const rosterList = window.farmRosterCache[gameId] || [];
        window.farmModalSelectedSet.clear();
        rosterList.forEach(c => {
            const isFiveStar = (parseInt(c.rarity) === 5) || String(c.rarity).includes("5") || String(c.rarity).toUpperCase() === "S";
            if (isFiveStar || c.needs_ascension || c.needs_relics) {
                window.farmModalSelectedSet.add(c.name);
            }
        });
        window.renderFarmModalGrid();
    };

    window.setFarmFilterPill = (filterType) => {
        window.currentFarmFilterPill = filterType;
        document.querySelectorAll(".farm-filter-pill").forEach(btn => {
            if (btn.dataset.filter === filterType) btn.classList.add("active");
            else btn.classList.remove("active");
        });
        window.renderFarmModalGrid();
    };

    let _farmCharDebouncer = null;
    window.filterFarmCharCards = () => {
        const inputEl = document.getElementById("farm-char-search-input");
        const rawVal = (inputEl ? inputEl.value : "").trim();

        if (!_farmCharDebouncer) {
            _farmCharDebouncer = window.createDebouncedSearch((val, signal) => {
                if (signal?.aborted) return;
                window.renderFarmModalGrid(signal);
            }, { delay: 300, minLength: 2, immediateOnEmpty: true });
        }

        if (rawVal.length > 0 && rawVal.length < 2) {
            _farmCharDebouncer.cancel();
            window.renderFarmModalGrid();
            return;
        }

        _farmCharDebouncer(rawVal);
    };

    window.saveAndApplyFarmCharSelection = () => {
        const gameId = window.currentFarmModalGame || "genshin";
        const storageKey = `hoyo_farm_selected_${gameId}`;
        const selectedArr = Array.from(window.farmModalSelectedSet);
        localStorage.setItem(storageKey, JSON.stringify(selectedArr.length > 0 ? selectedArr : ["__none__"]));
        window.closeFarmCharSelectorModal();
        window.loadFarmData(gameId, window.currentFarmModalContainer);
        if (typeof window.loadDailyFarmOrder === "function") {
            window.loadDailyFarmOrder(gameId);
        }
    };

    const farmGameTabs = document.getElementById("farm-game-tabs");
    if (farmGameTabs && !farmGameTabs.dataset.bound) {
        farmGameTabs.dataset.bound = "true";
        farmGameTabs.addEventListener("change", (e) => {
            const gameId = e.detail?.value || farmGameTabs.value || "genshin";
            window.loadFarmData(gameId, "tab-farm-content-body");
        });
    }

    const trashGameTabs = document.getElementById("trash-game-tabs");
    if (trashGameTabs && !trashGameTabs.dataset.bound) {
        trashGameTabs.dataset.bound = "true";
        trashGameTabs.addEventListener("change", (e) => {
            const gameId = e.detail?.value || trashGameTabs.value || "hsr";
            window.currentTrashGame = gameId;
            if (window.currentTrashSubView === "craft" && typeof window.loadCraftRecommendations === "function") {
                window.loadCraftRecommendations(gameId);
            } else {
                window.loadTrashRelics(gameId, "tab-trash-relics-body");
            }
        });
    }

    // 4. TIER LIST & AUDIT REPORT
    window.loadAuditReport = async (gameId, targetContainerId = "tab-audit-report-body") => {
        window.currentAuditGameId = gameId;
        const body = document.getElementById(targetContainerId);
        if (!body) return;

        body.innerHTML = `
            <div style="display: flex; flex-direction: column; gap: 14px; padding: 10px 0;">
                <div style="display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 12px;">
                    <div class="skeleton-box" style="height: 70px; "></div>
                    <div class="skeleton-box" style="height: 70px; "></div>
                    <div class="skeleton-box" style="height: 70px; "></div>
                </div>
                ${Array(3).fill(0).map(() => `
                    <div class="skeleton-row" style="height: 78px; padding: 12px; gap: 14px;">
                        <div class="skeleton-box" style="width: 54px; height: 54px; "></div>
                        <div style="display: flex; gap: 10px; flex: 1;">
                            <div class="skeleton-box" style="width: 140px; height: 54px; "></div>
                            <div class="skeleton-box" style="width: 140px; height: 54px; "></div>
                        </div>
                    </div>
                `).join('')}
            </div>
        `;
        try {
            const res = await fetch(`/api/audit/${gameId}`);
            const data = await res.json();
            
            if (!data.total_characters || data.total_characters === 0) {
                body.innerHTML = `
                    <div class="rpg-empty-state">
                        <i class="fa-solid fa-trophy"></i>
                        <h4>Tier List & Auditoria da Conta</h4>
                        <p>Esta tela gera o ranking dos seus personagens classificados em tiers de investimento (SSS a D) com base na eficiência das relíquias equipadas.</p>
                        <sakuga-button class="sk-sm" onclick="const btn = document.querySelector('.sync-game-btn[data-game=\\'${gameId}\\']'); if (btn) btn.click(); else window.loadAuditReport('${gameId}', '${targetContainerId}');">
                            <i class="fa-solid fa-arrows-rotate"></i> Sincronizar Personagens Agora
                        </sakuga-button>
                    </div>
                `;
                return;
            }
            
            let html = `
                <div class="audit-kpi-strip">
                    <div class="rpg-telemetry-cell is-accent">
                        <span class="rpg-telemetry-lbl">${isEn ? "Total Characters" : "Total Personagens"}</span>
                        <span class="rpg-telemetry-val audit-kpi-num" id="audit-kpi-total" style="color:var(--game-accent, #38D6FF); font-size:var(--fs-stage);">${data.total_characters}</span>
                    </div>
                    <div class="rpg-telemetry-cell is-gold">
                        <span class="rpg-telemetry-lbl">${isEn ? "Average RV Grade" : "Média de Nota RV"}</span>
                        <span class="rpg-telemetry-val audit-kpi-num" id="audit-kpi-avgrv" style="color:#F5B82E; font-size:var(--fs-stage);">${data.avg_rv}%</span>
                    </div>
                    <div class="rpg-telemetry-cell is-green">
                        <span class="rpg-telemetry-lbl">${isEn ? "S/SSS Builds" : "Builds Nota S/SSS"}</span>
                        <span class="rpg-telemetry-val audit-kpi-num" id="audit-kpi-scount" style="color:#22C55E; font-size:var(--fs-stage);">${data.s_count}</span>
                    </div>
                </div>
                <div class="audit-section-head">
                    <h4><i class="fa-solid fa-trophy"></i> ${isEn ? "Character Tier List by RV Grade" : "Tier List dos seus Personagens por Nota RV"}</h4>
                    <span class="rpg-stamp is-muted"><span>${isEn ? "CLICK TO INSPECT" : "CLIQUE P/ INSPECIONAR"}</span></span>
                </div>
            `;

            const tierColors = { "S+": "#ef4444", "S": "#F5B82E", "A": "#22C55E", "B": "#38D6FF", "C/D": "#9BA1AE", "Sem Equipamento": "#68707E" };
            const tierList = data.tier_list || {};

            for (const [tier, chars] of Object.entries(tierList)) {
                if (tier === "Sem Equipamento" && (!chars || chars.length === 0)) continue;
                const isUnequipped = tier === "Sem Equipamento";
                const color = tierColors[tier] || '#9BA1AE';
                const badgeLabel = isUnequipped ? '<i class="fa-solid fa-box-open" style="font-size:var(--fs-title);"></i>' : tier;
                const tierCount = (chars || []).length;
                html += `
                    <div class="audit-tier-band" style="border-left-color: ${color};">
                        <div class="audit-tier-stamp" style="background:${color};" title="${isUnequipped ? 'Sem Equipamentos' : tier}">
                            <span class="audit-tier-stamp-inner">
                                <span class="audit-tier-label" style="font-size:${isUnequipped ? '15px' : '24px'};">${badgeLabel}</span>
                                <span class="audit-tier-count">${tierCount}</span>
                            </span>
                        </div>
                        <div class="audit-tier-chars-grid">
                `;
                if (!chars || chars.length === 0) {
                    html += `<span class="audit-tier-empty">${isEn ? "No characters in this category" : "Nenhum personagem nesta categoria"}</span>`;
                } else {
                    chars.forEach(c => {
                        const iconSrc = c.icon || '';
                        const safeName = escapeHtml(c.name);
                        const iconHtml = iconSrc ? `<img src="${escapeHtml(iconSrc)}" alt="${safeName}" width="48" height="48" loading="lazy" decoding="async" style="border-color:${color};" onerror="this.style.display='none'">` : '';
                        const elemKey = (c.element || "").toLowerCase().trim();
                        const elemIcon = elemKey && typeof getElementIconUrl === "function"
                            ? `<img class="audit-char-elem" src="${getElementIconUrl(gameId, elemKey)}" alt="" width="14" height="14" loading="lazy" decoding="async" onerror="this.style.display='none'">`
                            : "";
                        html += `
                            <div class="audit-char-chip" data-char-name="${safeName}" style="--tier-color:${color};" onclick="window.openAuditCharInspector && window.openAuditCharInspector('${gameId}', ${jsArg(c.name)})" title="${safeName} · ${isEn ? 'Inspect Build' : 'Inspecionar Build'}">
                                <div class="audit-char-avatar-wrap">${iconHtml}${elemIcon}</div>
                                <div class="audit-char-info">
                                    <strong>${escapeHtml(typeof formatCharacterName === 'function' ? formatCharacterName(c.name) : c.name)}</strong>
                                    <div class="audit-char-meta">
                                        ${isUnequipped ? `<span class="is-unequipped">${isEn ? "Unequipped" : "Sem Equipamento"}</span>` : `<span class="audit-char-rv" style="color:${color};">${c.score.toFixed(1)}%</span><span class="audit-char-grade">${escapeHtml(c.grade)}</span>`}
                                    </div>
                                </div>
                            </div>
                        `;
                    });
                }
                html += `</div></div>`;
            }
            body.innerHTML = html;
            window.UiMotion?.applyStagger(body, ".audit-tier-band", 12);
            if (window.UiMotion?.animateCountUp) {
                const totEl = document.getElementById("audit-kpi-total");
                const rvEl = document.getElementById("audit-kpi-avgrv");
                const sEl = document.getElementById("audit-kpi-scount");
                if (totEl && Number.isFinite(Number(data.total_characters))) window.UiMotion.animateCountUp(totEl, Number(data.total_characters), { duration: 240, decimals: 0 });
                if (rvEl && Number.isFinite(Number(data.avg_rv))) window.UiMotion.animateCountUp(rvEl, Number(data.avg_rv), { duration: 240, decimals: 1, suffix: "%" });
                if (sEl && Number.isFinite(Number(data.s_count))) window.UiMotion.animateCountUp(sEl, Number(data.s_count), { duration: 240, decimals: 0 });
            }
            if (!window.openAuditCharInspector) {
                window.openAuditCharInspector = (gid, cName) => {
                    const cached = (window.currentRosters && window.currentRosters[gid]) || (window.rosterCache && window.rosterCache[gid]) || [];
                    const found = cached.find(x => (x.name || "").toLowerCase() === String(cName || "").toLowerCase());
                    if (found && typeof window.inspectCharacter === "function") {
                        window.inspectCharacter(gid, found);
                    } else if (typeof window.navigateToHudTab === "function") {
                        window.navigateToHudTab("characters", gid);
                    }
                };
            }
        } catch (e) {
            console.error("Erro ao gerar auditoria:", e);
            body.innerHTML = `
                <div class="error-state-box" style="padding: 32px 20px; text-align: center; background: rgba(239, 68, 68, 0.08); border: 1px solid rgba(239, 68, 68, 0.25); border-radius: 12px;">
                    <i class="fa-solid fa-triangle-exclamation" style="color: #ef4444; font-size: var(--fs-stage); margin-bottom: 10px; display: inline-block;"></i>
                    <h4 style="color: var(--text-primary); font-size: var(--fs-title); font-weight: 700; margin-bottom: 6px;">Não foi possível gerar a auditoria da conta</h4>
                    <p style="color: var(--text-secondary); font-size: var(--fs-body); max-width: 440px; margin: 0 auto 14px auto; line-height: 1.4;">Ocorreu uma falha ao calcular o ranking dos personagens. Verifique os dados locais e tente novamente.</p>
                    <sakuga-button onclick="window.loadAuditReport('${gameId}', '${targetContainerId}')" class="sk-sm sk-accent-danger">
                        <i class="fa-solid fa-rotate-right"></i> ${isEn ? "Try again" : "Tentar de novo"}
                    </sakuga-button>
                </div>
            `;
        }
    };

    const auditGameTabs = document.getElementById("audit-game-tabs");
    if (auditGameTabs && !auditGameTabs.dataset.bound) {
        auditGameTabs.dataset.bound = "true";
        auditGameTabs.addEventListener("change", (e) => {
            const gameId = e.detail?.value || auditGameTabs.value || "hsr";
            window.loadAuditReport(gameId, "tab-audit-report-body");
        });
    }

    const gapsGameTabs = document.getElementById("gaps-game-tabs");
    if (gapsGameTabs && !gapsGameTabs.dataset.bound) {
        gapsGameTabs.dataset.bound = "true";
        gapsGameTabs.addEventListener("change", (e) => {
            const gameId = e.detail?.value || gapsGameTabs.value || "hsr";
            if (typeof window.loadAccountGapsAnalysis === "function") {
                window.loadAccountGapsAnalysis(gameId);
            }
        });
    }

    // Event listener para o botão de apagar pastas e banco de dados (Zona de Perigo)
    const btnResetData = document.getElementById("btn-reset-data");
    if (btnResetData) {
        btnResetData.addEventListener("click", async () => {
            const confirmed = await window.showSakugaConfirm("ATENÇÃO: Deseja realmente apagar as 3 pastas (zzz, hsr, genshin) e todo o banco de dados? Esta ação não pode ser desfeita.", "Zona de Perigo");
            if (!confirmed) return;

            btnResetData.disabled = true;
            btnResetData.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Apagando dados...';

            try {
                const res = await fetch("/api/reset-data", { method: "POST" });
                const data = await res.json();
                if (res.ok) {
                    if (typeof btnResetData.done === "function") btnResetData.done();
                    if (typeof showToast === "function") showToast(data.message || (window.isEn ? "Folders and database deleted successfully!" : "Pastas e banco de dados apagados!"), "success");
                    setTimeout(() => window.location.reload(), 900);
                } else {
                    if (typeof showToast === "function") showToast("Erro ao apagar dados: " + (data.detail || "Erro desconhecido."), "error");
                }
            } catch (err) {
                console.error("Erro ao apagar dados:", err);
                if (typeof showToast === "function") showToast("Falha na comunicação com o servidor ao tentar apagar os dados.", "error");
            } finally {
                btnResetData.disabled = false;
                btnResetData.innerHTML = '<i class="fa-solid fa-trash-can"></i> Apagar Pastas e Banco de Dados';
            }
        });
    }



    const historyGameTabs = document.getElementById("history-game-tabs");
    if (historyGameTabs && !historyGameTabs.dataset.bound) {
        historyGameTabs.dataset.bound = "true";
        historyGameTabs.addEventListener("change", (e) => {
            const gameId = e.detail?.value || historyGameTabs.value || "hsr";
            window.loadAccountHistory(gameId);
        });
    }

    const btnToggleChanged = document.getElementById("btn-toggle-changed-only");
    if (btnToggleChanged && !btnToggleChanged.dataset.bound) {
        btnToggleChanged.dataset.bound = "true";
        btnToggleChanged.addEventListener("click", () => {
            window.historyOnlyChanged = !window.historyOnlyChanged;
            const gameId = document.getElementById("history-game-tabs")?.value || "hsr";
            window.loadAccountHistory(gameId);
        });
    }

    const codesGameTabs = document.getElementById("codes-game-tabs");
    if (codesGameTabs && !codesGameTabs.dataset.bound) {
        codesGameTabs.dataset.bound = "true";
        codesGameTabs.addEventListener("change", (e) => {
            const gameId = e.detail?.value || codesGameTabs.value || "hsr";
            window.loadPromoCodes(gameId);
        });
    }

    const btnRedeemAllCodes = document.getElementById("btn-redeem-all-codes");
    if (btnRedeemAllCodes) {
        btnRedeemAllCodes.addEventListener("click", async () => {
            const gameId = document.getElementById("codes-game-tabs")?.value || "hsr";
            btnRedeemAllCodes.disabled = true;
            btnRedeemAllCodes.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Resgatando Lote...`;
            try {
                const res = await fetch("/api/codes/redeem", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ game_id: gameId })
                });
                const data = await res.json();
                const statusBox = document.getElementById("codes-redeem-status");
                if (data.results && data.results.length) {
                    statusBox.innerHTML = `<div style="padding: 12px; border-radius: 8px; background: rgba(16,185,129,0.1); border: 1px solid #10b981; color: #4ade80;">
                        <strong>Resultados do Resgate (${gameId.toUpperCase()}):</strong>
                        <ul style="margin-left: 16px; margin-top: 6px;">
                            ${data.results.map(r => `<li>${escapeHtml(r.code)}: ${escapeHtml(r.message)}</li>`).join('')}
                        </ul>
                    </div>`;
                }
                if (res.ok && typeof btnRedeemAllCodes.done === "function") {
                    btnRedeemAllCodes.done();
                }
            } catch (e) {
                showToast("Erro ao resgatar lote de códigos.", "error");
            } finally {
                btnRedeemAllCodes.disabled = false;
                btnRedeemAllCodes.innerHTML = `<i class="fa-solid fa-wand-magic-sparkles"></i> Resgatar Todos os Códigos`;
            }
        });
    }

    // Auto-carregamento fallback (apenas se navigation.js unificado não estiver presente)
    document.querySelectorAll(".nav-btn").forEach(btn => {
        btn.addEventListener("click", () => {
            if (typeof window.navigateToHudTab === "function") return;
            const tab = btn.getAttribute("data-tab");
            if (tab === "farm") window.loadFarmData(document.getElementById("farm-game-tabs")?.value || window.activeGlobalGame || "genshin", "tab-farm-content-body");
            if (tab === "trash") window.loadTrashRelics(document.getElementById("trash-game-tabs")?.value || window.activeGlobalGame || "hsr", "tab-trash-relics-body");
            if (tab === "audit") window.loadAuditReport(document.getElementById("audit-game-tabs")?.value || window.activeGlobalGame || "hsr", "tab-audit-report-body");
            if (tab === "history") window.loadAccountHistory(document.getElementById("history-game-tabs")?.value || window.activeGlobalGame || "hsr");
        });
    });

window.currentDiffDataCache = null;

window.openCharacterDiffModal = function(cData) {
    const gameId = window.currentGameIdHistory || window.activeGlobalGame;
    if (!cData) return;
    window.currentDiffDataCache = cData;

    const modal = document.getElementById("modal-character-diff-detail");
    const iconEl = document.getElementById("diff-modal-char-icon");
    const nameEl = document.getElementById("diff-modal-char-name");
    const subEl = document.getElementById("diff-modal-char-sub");
    const bodyEl = document.getElementById("character-diff-detail-body");

    if (!modal || !bodyEl) return;

    const name = cData.name || (isEn ? "Character" : "Personagem");
    iconEl.src = cData.icon || "/assets/logo.png";
    nameEl.textContent = name;

    const base = cData.base || {};
    const target = cData.target || {};
    const diffs = cData.diffs || {};

    if (cData.is_new) {
        subEl.innerHTML = isEn ? `<span style="color: #f59e0b; font-weight: 700;">★ New Character Acquired!</span>` : `<span style="color: #f59e0b; font-weight: 700;">★ Novo Personagem Adquirido!</span>`;
    } else {
        subEl.innerHTML = `Comparativo de Evolução de Build (${cData.rarity || 4}★ ${cData.element || ''})`;
    }

    let html = '';

    // KPI Header Cards
    const levelPrev = base.level || 0;
    const levelCurr = target.level || 0;
    const levelDiff = diffs.level_diff !== undefined ? diffs.level_diff : (levelCurr - levelPrev);

    const rankPrev = base.rank_str || 'E0/C0';
    const rankCurr = target.rank_str || 'E0/C0';

    const scorePrev = base.score || 0.0;
    const scoreCurr = target.score || 0.0;
    const scoreDiff = diffs.score_diff !== undefined ? diffs.score_diff : (scoreCurr - scorePrev).toFixed(1);

    html += `
        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin-bottom: 20px;">
            <div style="background: rgba(0,0,0,0.3); border: 1px solid rgba(255,255,255,0.08); padding: 12px; border-radius: 10px; text-align: center;">
                <span style="font-size: var(--fs-label); color: var(--text-secondary); display: block; font-weight: 600; text-transform: uppercase;">Nível</span>
                <strong style="font-size: var(--fs-title); color: #fff;">${levelPrev ? `Nv. ${levelPrev} ➔ ` : ''}Nv. ${levelCurr}</strong>
                ${levelDiff > 0 ? `<span class="diff-badge-gain" style="display: inline-block; margin-top: 4px;">+${levelDiff} Níveis</span>` : ''}
            </div>
            <div style="background: rgba(0,0,0,0.3); border: 1px solid rgba(255,255,255,0.08); padding: 12px; border-radius: 10px; text-align: center;">
                <span style="font-size: var(--fs-label); color: var(--text-secondary); display: block; font-weight: 600; text-transform: uppercase;">Constelação / Rank</span>
                <strong style="font-size: var(--fs-title); color: #f59e0b;">${rankPrev !== rankCurr ? `${escapeHtml(rankPrev)} ➔ ${escapeHtml(rankCurr)}` : rankCurr}</strong>
                ${diffs.rank_changed ? `<span class="diff-badge-gain" style="display: inline-block; margin-top: 4px;">Evoluiu!</span>` : ''}
            </div>
            <div style="background: rgba(0,0,0,0.3); border: 1px solid rgba(255,255,255,0.08); padding: 12px; border-radius: 10px; text-align: center;">
                <span style="font-size: var(--fs-label); color: var(--text-secondary); display: block; font-weight: 600; text-transform: uppercase;">Build Score (RV)</span>
                <strong style="font-size: var(--fs-title); color: #10b981;">${scorePrev ? `${scorePrev}% ➔ ` : ''}${scoreCurr}%</strong>
                ${scoreDiff > 0 ? `<span class="diff-badge-gain" style="display: inline-block; margin-top: 4px;">+${scoreDiff}%</span>` : (scoreDiff < 0 ? `<span class="diff-badge-loss" style="display: inline-block; margin-top: 4px;">${scoreDiff}%</span>` : '')}
            </div>
        </div>
    `;

    // 1. ARMA / CONE DE LUZ / W-ENGINE
    const wBase = base.weapon || (base.weapon_name ? { name: base.weapon_name, level: base.weapon_level, rank: base.weapon_rank, icon: base.weapon_icon } : null);
    const wTarget = target.weapon || (target.weapon_name ? { name: target.weapon_name, level: target.weapon_level, rank: target.weapon_rank, icon: target.weapon_icon } : null);

    html += `<div class="diff-section-title"><i class="fa-solid fa-wand-magic-sparkles"></i> ${isEn ? "Equipped Weapon / Light Cone / W-Engine" : "Arma / Cone de Luz / W-Engine Equipado"}</div>`;
    if (wBase || wTarget) {
        const weaponSwapped = (wBase?.name || '') !== (wTarget?.name || '');
        const weaponLeveled = (wBase?.level || 0) !== (wTarget?.level || 0) || (wBase?.rank || 1) !== (wTarget?.rank || 1);

        html += `
            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 14px; background: rgba(0,0,0,0.25); padding: 14px; border-radius: 12px; border: 1px solid ${weaponSwapped ? 'var(--game-accent-border)' : 'rgba(255,255,255,0.06)'};">
                <div style="border-right: 1px solid rgba(255,255,255,0.08); padding-right: 10px;">
                    <span style="font-size: var(--fs-label); color: #ef4444; display: block; margin-bottom: 6px; font-weight: 700;">SNAPSHOT ANTERIOR (BASE)</span>
                    ${wBase && wBase.name ? `
                        <div style="display: flex; align-items: center; gap: 10px;">
                            <img src="${escapeHtml(wBase.icon || '/assets/logo.png')}" width="44" height="44" loading="lazy" decoding="async" style="width: 44px; height: 44px; border-radius: 8px; object-fit: cover; border: 1px solid rgba(255,255,255,0.15);" onerror="this.src='/assets/logo.png'">
                            <div>
                                <strong style="font-size: var(--fs-body); color: var(--text-primary); display: block;">${escapeHtml(gameName(wBase.name))}</strong>
                                <span style="font-size: var(--fs-label); color: var(--text-secondary);">${window.t("lvl_short")} ${wBase.level || 1} ${wBase.rank ? `• ${weaponRankLabel(gameId, wBase.rank)}` : ''}</span>
                            </div>
                        </div>
                    ` : `<span style="font-size: var(--fs-body); color: var(--text-muted); font-style: italic;">${isEn ? "No weapon in previous snapshot" : "Nenhuma arma no snapshot anterior"}</span>`}
                </div>
                <div>
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
                        <span style="font-size: var(--fs-label); color: #10b981; font-weight: 700;">SNAPSHOT ATUAL (COMPARADO)</span>
                        ${weaponSwapped ? `<span class="diff-arrow-badge">${isEn ? "Weapon Swapped" : "Arma Trocada"}</span>` : (weaponLeveled ? `<span class="diff-badge-gain">${isEn ? "Leveled Up" : "Evoluída"}</span>` : '')}
                    </div>
                    ${wTarget && wTarget.name ? `
                        <div style="display: flex; align-items: center; gap: 10px;">
                            <img src="${escapeHtml(wTarget.icon || '/assets/logo.png')}" width="44" height="44" loading="lazy" decoding="async" style="width: 44px; height: 44px; border-radius: 8px; object-fit: cover; border: 2px solid ${weaponSwapped ? 'var(--game-accent)' : '#10b981'}; box-shadow: 0 0 10px ${weaponSwapped ? 'var(--game-accent-border)' : 'rgba(16,185,129,0.3)'};" onerror="this.src='/assets/logo.png'">
                            <div>
                                <strong style="font-size: var(--fs-body); color: #fff; display: block;">${escapeHtml(gameName(wTarget.name))}</strong>
                                <span style="font-size: var(--fs-label); color: #10b981; font-weight: 600;">${window.t("lvl_short")} ${wTarget.level || 1} ${wTarget.rank ? `• ${weaponRankLabel(gameId, wTarget.rank)}` : ''}</span>
                            </div>
                        </div>
                    ` : `<span style="font-size: var(--fs-body); color: var(--text-muted); font-style: italic;">${isEn ? "No weapon recorded" : "Nenhuma arma registrada"}</span>`}
                </div>
            </div>
        `;
    } else {
        html += `<p style="font-size: var(--fs-body); color: var(--text-muted); font-style: italic;">${isEn ? "Weapon information unavailable." : "Informações de arma não disponíveis."}</p>`;
    }

    // 2. TALENTOS E HABILIDADES
    const skillsBase = base.skills || [];
    const skillsTarget = target.skills || [];
    if (skillsTarget.length > 0 || skillsBase.length > 0) {
        html += `<div class="diff-section-title"><i class="fa-solid fa-bolt"></i> Evolução de Habilidades e Talentos</div>`;
        html += `<div style="background: rgba(0,0,0,0.25); border: 1px solid rgba(255,255,255,0.06); border-radius: 10px; padding: 12px;">`;

        const allSkillNames = listUniqueSkillKeys(skillsBase, skillsTarget);
        html += `<div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 10px;">`;
        allSkillNames.forEach(sName => {
            const sb = skillsBase.find(x => (x.name || x.skill_name) === sName);
            const st = skillsTarget.find(x => (x.name || x.skill_name) === sName);
            const lvlB = sb ? (sb.level || sb.lvl || 0) : 0;
            const lvlT = st ? (st.level || st.lvl || 0) : 0;
            const diff = lvlT - lvlB;
            const icon = (st || sb || {}).icon || "";

            html += `
                <div style="background: var(--rpg-surface-2); border: 1px solid var(--rpg-border); padding: 8px 12px; border-radius: 0; display: flex; justify-content: space-between; align-items: center;">
                    <div style="display: flex; align-items: center; gap: 8px;">
                        ${icon ? `<img src="${escapeHtml(icon)}" width="24" height="24" loading="lazy" decoding="async" style="width: 24px; height: 24px; border-radius: 50%;" onerror="this.style.display='none'">` : ''}
                        <span style="font-size: var(--fs-body); color: var(--text-primary); font-weight: 500;">${escapeHtml(sName)}</span>
                    </div>
                    <div style="display: flex; align-items: center; gap: 6px;">
                        <span style="font-size: var(--fs-body); color: var(--text-secondary);">${lvlB ? `Nv. ${lvlB} ➔ ` : ''}Nv. ${lvlT}</span>
                        ${diff > 0 ? `<span class="diff-badge-gain">+${diff}</span>` : ''}
                    </div>
                </div>
            `;
        });
        html += `</div></div>`;
    }

    // 3. STATUS GERAIS DO PERSONAGEM (DETALHADO E CATEGORIZADO)
    const statsBase = base.stats || {};
    const statsTarget = target.stats || {};
    const allStatKeys = listUniqueDictKeys(statsBase, statsTarget);

    if (allStatKeys.length > 0) {
        html += `<div class="diff-section-title"><i class="fa-solid fa-chart-line"></i> ${isEn ? "General Character Stats (Final Attributes)" : "Status Gerais do Personagem (Atributos Finais)"}</div>`;
        html += `<div class="diff-stats-category-card">`;
        html += `<div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 10px;">`;

        allStatKeys.forEach(key => {
            const valB = statsBase[key] !== undefined ? String(statsBase[key]) : 'N/A';
            const valT = statsTarget[key] !== undefined ? String(statsTarget[key]) : 'N/A';
            
            let diffBadge = '';
            const numB = parseFloat(valB.replace(/[^0-9.-]/g, ''));
            const numT = parseFloat(valT.replace(/[^0-9.-]/g, ''));

            if (!isNaN(numB) && !isNaN(numT) && numB !== numT) {
                const diffVal = (numT - numB).toFixed(1);
                const isPct = valT.includes('%');
                if (parseFloat(diffVal) > 0) {
                    diffBadge = `<span class="diff-badge-gain">+${escapeHtml(diffVal)}${isPct ? '%' : ''}</span>`;
                } else if (parseFloat(diffVal) < 0) {
                    diffBadge = `<span class="diff-badge-loss">${escapeHtml(diffVal)}${isPct ? '%' : ''}</span>`;
                }
            } else if (valB === valT && valT !== 'N/A') {
                diffBadge = `<span class="diff-badge-same">Inalterado</span>`;
            }

            // Define ícone para cada status
            let statIcon = 'fa-chart-simple';
            const kLower = key.toLowerCase();
            if (kLower.includes('hp') || kLower.includes('vida')) statIcon = 'fa-heart';
            else if (kLower.includes('atq') || kLower.includes('atk') || kLower.includes('ataque')) statIcon = 'fa-hand-fist';
            else if (kLower.includes('def') || kLower.includes('defesa')) statIcon = 'fa-shield-halved';
            else if (kLower.includes('taxa') || kLower.includes('crit_rate')) statIcon = 'fa-crosshair';
            else if (kLower.includes('dano crit') || kLower.includes('crit_dmg')) statIcon = 'fa-burst';
            else if (kLower.includes('recarga') || kLower.includes('energy')) statIcon = 'fa-bolt';
            else if (kLower.includes('prof') || kLower.includes('mastery')) statIcon = 'fa-wand-magic-sparkles';
            else if (kLower.includes('cura') || kLower.includes('heal')) statIcon = 'fa-notes-medical';

            html += `
                <div class="diff-stat-row-item">
                    <div style="display: flex; align-items: center; gap: 8px; min-width: 0;">
                        <i class="fa-solid ${statIcon}" style="color: #38bdf8; font-size: var(--fs-body); width: 16px; text-align: center;"></i>
                        <span style="font-size: var(--fs-label); color: var(--text-secondary); font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">${key}</span>
                    </div>
                    <div style="display: flex; align-items: center; gap: 8px; flex-shrink: 0;">
                        <span style="font-size: var(--fs-body); font-weight: 700; color: #fff;">${valB !== 'N/A' && valB !== valT ? `${escapeHtml(valB)} ➔ ` : ''}${escapeHtml(valT)}</span>
                        ${diffBadge}
                    </div>
                </div>
            `;
        });
        html += `</div></div>`;
    }

    // 4. RELÍQUIAS / ARTEFATOS / DISCOS ("FOI DESSE PRA ESSE")
    const relicsBase = base.relics || [];
    const relicsTarget = target.relics || [];

    html += `<div class="diff-section-title"><i class="fa-solid fa-gem"></i> ${isEn ? "Comparison of Equipped Artifacts & Relics" : "Comparativo de Artefatos & Relíquias Equipados"}</div>`;
    
    // Mapeia todas as peças por Slot
    const slotPairs = buildRelicSlotPairs(relicsBase, relicsTarget);

    if (slotPairs.length > 0) {
        html += `<div style="display: flex; flex-direction: column; gap: 14px;">`;

        slotPairs.forEach((pair, pIdx) => {
            const rb = pair.base || {};
            const rt = pair.target || {};
            const slotName = pair.slot || `Slot #${pIdx + 1}`;

            const nameB = rb.name || '';
            const mainB = rb.main || rb.main_stat || '';
            const subListB = parseSubstats(rb.sub, rb.substats_detail);

            const nameT = rt.name || '';
            const mainT = rt.main || rt.main_stat || '';
            const subListT = parseSubstats(rt.sub, rt.substats_detail);

            const isReplaced = nameB && nameT && (nameB !== nameT || mainB !== mainT);
            const isNew = !nameB && nameT;
            const isRemoved = nameB && !nameT;

            let cardStateClass = 'state-kept';
            let badgeHtml = `<span class="diff-badge-same">Mantida</span>`;

            if (isReplaced) {
                cardStateClass = 'state-replaced';
                badgeHtml = `<span class="diff-arrow-badge"><i class="fa-solid fa-rotate"></i> Peça Trocada</span>`;
            } else if (isNew) {
                cardStateClass = 'state-new';
                badgeHtml = `<span class="diff-badge-gain" style="background: rgba(245, 158, 11, 0.2); color: #f59e0b; border-color: rgba(245, 158, 11, 0.4);">★ Nova Peça</span>`;
            } else if (isRemoved) {
                cardStateClass = 'state-replaced';
                badgeHtml = `<span class="diff-badge-loss">Removida</span>`;
            }

            html += `
                <div class="diff-relic-card ${cardStateClass}">
                    <div style="display: flex; justify-content: space-between; align-items: center; padding-bottom: 8px; border-bottom: 1px solid rgba(255,255,255,0.06); margin-bottom: 8px;">
                        <span style="font-size: var(--fs-body); font-weight: 800; color: #38bdf8; text-transform: uppercase; letter-spacing: 0.5px;">
                            <i class="fa-regular fa-square-minus" style="margin-right: 4px;"></i> ${escapeHtml(slotName)}
                        </span>
                        ${badgeHtml}
                    </div>

                    ${isReplaced ? `
                        <!-- VISUALIZADOR DE TRANSIÇÃO: FOI DESSE PRA ESSE -->
                        <div class="diff-relic-transition-grid">
                            <!-- ANTERIOR (BASE) -->
                            <div class="diff-relic-box box-anterior">
                                <div class="diff-relic-box-header">
                                    <span><i class="fa-solid fa-clock-rotate-left"></i> Anterior (Base)</span>
                                </div>
                                <div class="diff-relic-item-header">
                                    <img src="${escapeHtml(rb.icon || '/assets/logo.png')}" width="42" height="42" loading="lazy" decoding="async" class="diff-relic-thumb" onerror="this.src='/assets/logo.png'">
                                    <div>
                                        <div class="diff-relic-name-text" style="color: var(--text-muted); text-decoration: line-through;">${escapeHtml(nameB)}</div>
                                        <span class="diff-relic-mainstat-pill" style="opacity: 0.8;">${escapeHtml(mainB || 'Sem Main')}</span>
                                    </div>
                                </div>
                                ${subListB.length ? `
                                    <div class="diff-relic-substats-list">
                                        ${subListB.map(renderDiffSubstatPill).join('')}
                                    </div>
                                ` : ''}
                            </div>

                            <!-- ÍCONE DE TRANSIÇÃO DA TROCA -->
                            <div class="diff-arrow-indicator">
                                <i class="fa-solid fa-right-long" style="font-size: var(--fs-stage);"></i>
                                <span class="diff-arrow-badge">TROCADO POR</span>
                            </div>

                            <!-- ATUAL (COMPARADO) -->
                            <div class="diff-relic-box box-atual">
                                <div class="diff-relic-box-header">
                                    <span><i class="fa-solid fa-sparkles"></i> Atual (Comparado)</span>
                                </div>
                                <div class="diff-relic-item-header">
                                    <img src="${escapeHtml(rt.icon || '/assets/logo.png')}" width="42" height="42" loading="lazy" decoding="async" class="diff-relic-thumb thumb-active" onerror="this.src='/assets/logo.png'">
                                    <div>
                                        <div class="diff-relic-name-text">${escapeHtml(nameT)}</div>
                                        <span class="diff-relic-mainstat-pill">${escapeHtml(mainT)}</span>
                                    </div>
                                </div>
                                ${subListT.length ? `
                                    <div class="diff-relic-substats-list">
                                        ${subListT.map(renderDiffSubstatPill).join('')}
                                    </div>
                                ` : ''}
                            </div>
                        </div>
                    ` : (isNew ? `
                        <div class="diff-relic-transition-grid">
                            <div class="diff-relic-box box-anterior" style="justify-content: center; align-items: center; min-height: 80px;">
                                <span style="font-size: var(--fs-label); color: var(--text-muted); font-style: italic;">Nenhum artefato neste slot</span>
                            </div>
                            <div class="diff-arrow-indicator">
                                <i class="fa-solid fa-right-long" style="font-size: var(--fs-title);"></i>
                            </div>
                            <div class="diff-relic-box box-atual">
                                <div class="diff-relic-item-header">
                                    <img src="${escapeHtml(rt.icon || '/assets/logo.png')}" width="42" height="42" loading="lazy" decoding="async" class="diff-relic-thumb thumb-active" onerror="this.src='/assets/logo.png'">
                                    <div>
                                        <div class="diff-relic-name-text">${escapeHtml(nameT)}</div>
                                        <span class="diff-relic-mainstat-pill">${escapeHtml(mainT)}</span>
                                    </div>
                                </div>
                                ${subListT.length ? `
                                    <div class="diff-relic-substats-list">
                                        ${subListT.map(renderDiffSubstatPill).join('')}
                                    </div>
                                ` : ''}
                            </div>
                        </div>
                    ` : `
                        <!-- ARTEFATO MANTIDO (EXIBE DETALHADO DO ATUAL) -->
                        <div style="display: flex; gap: 12px; align-items: flex-start; margin-top: 4px;">
                            <img src="${escapeHtml(rt.icon || rb.icon || '/assets/logo.png')}" width="42" height="42" loading="lazy" decoding="async" class="diff-relic-thumb" onerror="this.src='/assets/logo.png'">
                            <div style="flex: 1; min-width: 0;">
                                <strong style="font-size: var(--fs-body); color: #fff; display: block;">${escapeHtml(nameT || nameB)}</strong>
                                <span class="diff-relic-mainstat-pill" style="margin-top: 4px;">${escapeHtml(mainT || mainB)}</span>
                                ${subListT.length ? `
                                    <div class="diff-relic-substats-list" style="margin-top: 6px;">
                                        ${subListT.map(renderDiffSubstatPill).join('')}
                                    </div>
                                ` : ''}
                            </div>
                        </div>
                    `)}
                </div>
            `;
        });
        html += `</div>`;
    } else {
        html += `<p style="font-size: var(--fs-body); color: var(--text-muted); font-style: italic;">${isEn ? "Relic details not saved in base/compared snapshot." : "Detalhes de relíquias não salvos no snapshot base/comparado."}</p>`;
    }

    bodyEl.innerHTML = html;
    modal.style.display = "flex";
};

function buildRelicSlotPairs(relicsBase, relicsTarget) {
    const pairs = [];
    const maxLen = Math.max((relicsBase || []).length, (relicsTarget || []).length);
    for (let i = 0; i < maxLen; i++) {
        const rb = (relicsBase || [])[i] || null;
        const rt = (relicsTarget || [])[i] || null;
        const slotName = (rt && rt.slot) || (rb && rb.slot) || `Slot #${i + 1}`;
        pairs.push({ slot: slotName, base: rb, target: rt });
    }
    return pairs;
}

function renderDiffSubstatPill(s) {
    const procs = Number(s?.procs) || 0;
    const procHtml = procs >= 1
        ? `<span class="sub-proc-badge sub-proc-${Math.min(5, procs)}">+${procs}</span>`
        : '';
    return `<span class="diff-substat-pill ${s?.isCrit ? 'is-crit' : ''}">${escapeHtml(s?.text || '')}${procHtml}</span>`;
}

function parseSubstats(subData, substatsDetail = null) {
    if (Array.isArray(substatsDetail) && substatsDetail.length > 0) {
        return substatsDetail.map(sd => {
            const text = `${sd.name || ''}: ${sd.value || ''}`;
            const sLower = text.toLowerCase();
            const isCrit = sLower.includes('crit') || sLower.includes('taxa') || sLower.includes('dano');
            return {
                text,
                isCrit,
                procs: Math.max(0, Number(sd.procs) || 0),
                exact: sd.exact !== false
            };
        });
    }
    if (!subData) return [];
    let items = [];
    if (typeof subData === 'string') {
        items = subData.split(',').map(s => s.trim()).filter(Boolean);
    } else if (Array.isArray(subData)) {
        items = subData.map(s => {
            if (typeof s === 'object' && s !== null) {
                return `${s.name || s.prop || ''}: ${s.val || s.value || ''}`;
            }
            return String(s);
        }).filter(Boolean);
    }
    return items.map(str => {
        const sLower = str.toLowerCase();
        const isCrit = sLower.includes('crit') || sLower.includes('taxa') || sLower.includes('dano');
        return { text: str, isCrit, procs: 0 };
    });
}


// =========================================================================
// PARTE 6: ASSISTENTE ESTRATÉGICO & DIAGNÓSTICO DE LACUNAS DA CONTA (GAPS)
// =========================================================================

window.currentGapsGame = "hsr";
window.lastGapsAnalysis = null;

window.switchAuditSubView = function(viewName) {
    const viewTierlist = document.getElementById("audit-view-tierlist");
    const viewGaps = document.getElementById("audit-view-gaps");

    if (viewName === "tierlist") {
        if (viewTierlist) viewTierlist.style.display = "block";
        if (viewGaps) viewGaps.style.display = "none";
        const aTabs = document.getElementById("audit-game-tabs");
        const targetGame = window.currentAuditGameId || aTabs?.value || window.activeGlobalGame || "hsr";
        if (typeof window.loadAuditReport === "function") {
            window.loadAuditReport(targetGame, "tab-audit-report-body");
        }
    } else {
        if (viewTierlist) viewTierlist.style.display = "none";
        if (viewGaps) viewGaps.style.display = "block";
        const gTabs = document.getElementById("gaps-game-tabs");
        const targetGame = window.currentGapsGame || gTabs?.value || "hsr";
        window.loadAccountGapsAnalysis(targetGame);
    }
};

window.loadAccountGapsAnalysis = async function(gameId) {
    window.currentGapsGame = gameId;
    const bodyEl = document.getElementById("tab-gaps-content-body");
    if (!bodyEl) return;

    const gTabs = document.getElementById("gaps-game-tabs");
    if (gTabs) {
        const idx = Array.from(gTabs.children).findIndex(opt => opt.value === gameId);
        if (idx >= 0 && gTabs.selected !== idx) gTabs.selected = idx;
    }

    bodyEl.innerHTML = `
        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 280px), 1fr)); gap: 14px; margin-bottom: 20px;">
            <div class="skeleton-box" style="height: 120px; "></div>
            <div class="skeleton-box" style="height: 120px; "></div>
        </div>
        <div style="margin-bottom: 24px;">
            <div class="skeleton-line" style="width: 240px; height: 16px; margin-bottom: 12px;"></div>
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 240px), 1fr)); gap: 12px;">
                ${[1, 2, 3, 4].map(() => `<div class="skeleton-box" style="height: 140px; "></div>`).join("")}
            </div>
        </div>
    `;

    try {
        const res = await fetch(`/api/strategy/account-gaps/${gameId}`);
        if (!res.ok) {
            const errData = await res.json().catch(() => ({}));
            throw new Error(errData.detail || `Erro na API (${res.status})`);
        }
        const data = await res.json();
        window.lastGapsAnalysis = data;
        window.renderAccountGapsResult(data);
    } catch (err) {
        console.error("Erro ao carregar análise de lacunas:", err);
        bodyEl.innerHTML = `
            <div style="padding: 30px 20px; text-align: center; background: rgba(239, 68, 68, 0.08); border: 1px solid rgba(239, 68, 68, 0.3); border-radius: 12px; max-width: 480px; margin: 20px auto;">
                <i class="fa-solid fa-triangle-exclamation fa-2x" style="color: #ef4444; margin-bottom: 10px;"></i>
                <h4 style="color: #f87171; margin: 0 0 6px 0; font-size: var(--fs-title);">${isEn ? "Account Audit Failed" : "Falha na Auditoria da Conta"}</h4>
                <p style="color: var(--text-muted); font-size: var(--fs-body); margin: 0 0 14px 0;">${isEn ? "Could not check account coverage and archetypes." : "Não foi possível carregar a cobertura da conta."}</p>
                <sakuga-button onclick="window.loadAccountGapsAnalysis('${gameId}')" class="sk-sm sk-accent-danger">
                    <i class="fa-solid fa-arrow-rotate-right"></i> ${isEn ? "Try Again" : "Tentar de novo"}
                </sakuga-button>
            </div>
        `;
    }
};

// Status em que a conta está coberta: aparece em cinza, sem selo
const _isCovered = (status) => ["Forte", "Excelente", "Suficiente"].includes(status);

function _distributionBar({ label, count, built, max, color, icon, stamp }) {
    return `
        <li class="gaps-elem-cell">
            <span class="gaps-elem-head">${icon ? `<i class="fa-solid ${icon}" style="--elem:${color}"></i>` : ""}<strong>${escapeHtml(label)}</strong></span>
            <span class="gaps-elem-bar" style="--elem:${color};--all:${(count / max).toFixed(3)};--built:${((built ?? count) / max).toFixed(3)}" aria-hidden="true"></span>
            <span class="gaps-elem-count">${built === undefined ? count : `${built}<span>/${count}</span>`}</span>
            ${stamp || ""}
        </li>`;
}

// Elementos e raridade em barras ordenadas: parte cheia = prontos, parte apagada = resto do roster
function _renderRosterDistribution(data) {
    const roster = globalRoster[data.game_id] || [];
    const rows = new Map();
    (data.elemental_coverage || []).forEach((el) => rows.set(formatElementDisplayName(el.element), {
        count: el.count, built: el.built_count, color: el.color, icon: el.icon, status: el.status,
    }));
    // Elementos fora da cobertura do backend ainda contam no roster
    const extra = {};
    roster.forEach((c) => {
        const label = formatElementDisplayName(c.element || "");
        if (label && !rows.has(label)) (extra[label] ??= { count: 0, color: window.UiMotion?.getElementAccentColor(c.element) || "#9BA1AE" }).count++;
    });
    Object.entries(extra).forEach(([label, row]) => rows.set(label, row));
    const elements = [...rows].sort((a, b) => b[1].count - a[1].count);
    if (!elements.length) return "";
    const max = Math.max(1, ...elements.map(([, r]) => r.count));

    const top = roster.filter((c) => ["5", "S"].includes(String(c.rarity).toUpperCase())).length;
    const names = data.game_id === "zzz" ? [_say("Classe S", "S-Rank"), _say("Classe A", "A-Rank")] : ["5★", "4★"];
    const rarity = [[names[0], top, "#F5B82E"], [names[1], roster.length - top, "#A78BFA"]].sort((a, b) => b[1] - a[1]);
    return `
        <div class="gaps-section">
            <h4 class="gaps-section-title"><i class="fa-solid fa-chart-bar"></i> ${_say("Elementos: prontos e total do roster", "Elements: built and roster total")}</h4>
            <div class="gaps-distribution">
                <ul class="gaps-elem-matrix">${elements.map(([label, r]) => _distributionBar({
                    label, ...r, max,
                    stamp: r.built === undefined ? "" : r.built === 0
                        ? `<span class="rpg-stamp is-red"><span>${_say("Descoberto", "Uncovered")}</span></span>`
                        : (_isCovered(r.status) ? "" : `<span class="rpg-stamp is-amber"><span>${_say("Fraco", "Weak")}</span></span>`),
                })).join("")}</ul>
                ${roster.length ? `<ul class="gaps-elem-matrix" aria-label="${_say("Raridade", "Rarity")}">${rarity.map(([label, count, color]) => _distributionBar({ label, count, color, max: rarity[0][1] || 1 })).join("")}</ul>` : ""}
            </div>
        </div>`;
}

window.renderAccountGapsResult = function(data) {
    const bodyEl = document.getElementById("tab-gaps-content-body");
    if (!bodyEl || !data) return;

    if (!data.total_characters || data.total_characters === 0) {
        bodyEl.innerHTML = `
            <div class="overview-card" style="padding: 40px 20px; text-align: center; color: var(--text-secondary); max-width: 500px; margin: 20px auto;">
                <i class="fa-solid fa-chess-knight fa-3x" style="color: #38bdf8; margin-bottom: 14px;"></i>
                <h3 style="color: var(--text-primary); font-size: var(--fs-title); margin-bottom: 8px;">${isEn ? "No Characters Synced" : "Nenhum Personagem Sincronizado"}</h3>
                <p style="font-size: var(--fs-body); color: var(--text-muted); line-height: 1.5; margin-bottom: 18px;">
                    ${isEn ? "Checks elemental coverage, archetypes, and endgame readiness for your roster. Sync your characters first." : "Mostra cobertura elemental, arquétipos e prontidão de endgame do seu roster. Sincronize o jogo primeiro."}
                </p>
                <sakuga-button class="sk-sm" onclick="document.querySelector('.sync-game-btn[data-game=\\'${data?.game_id || 'hsr'}\\']')?.click() || (window.syncRoster && window.syncRoster('${data?.game_id || 'hsr'}'))">
                    <i class="fa-solid fa-arrows-rotate"></i> ${isEn ? "Sync Characters Now" : "Sincronizar Personagens Agora"}
                </sakuga-button>
            </div>
        `;
        return;
    }

    const score = data.overall_score || 0;
    const grade = data.score_grade || "B";
    const label = data.score_label || "";
    const color = data.score_color || "#38bdf8";

    // 1. Header KPI
    let html = `
        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 280px), 1fr)); gap: 14px; margin-bottom: 20px; font-variant-numeric: tabular-nums;">
            <!-- CARD DE PONTUAÇÃO DE SAÚDE DA CONTA -->
            <div style="background: #14161A; border: 1px solid #2B303B; border-left: 4px solid ${color}; border-radius: 0; clip-path: polygon(0 0, calc(100% - 14px) 0, 100% 14px, 100% 100%, 14px 100%, 0 calc(100% - 14px)); padding: 20px; display: flex; align-items: center; gap: 18px; position: relative; overflow: hidden; box-shadow: 4px 4px 0 rgba(0,0,0,0.45);">
                <div style="position: absolute; right: -10px; bottom: -15px; font-size: 86px; color: ${color}12; pointer-events: none; font-weight: 900;">${escapeHtml(grade)}</div>
                <div style="width: 72px; height: 72px; border-radius: 0; clip-path: polygon(0 0, calc(100% - 10px) 0, 100% 10px, 100% 100%, 10px 100%, 0 calc(100% - 10px)); border: 2px solid ${color}; display: flex; flex-direction: column; align-items: center; justify-content: center; background: #0D0E11; flex-shrink: 0;">
                    <span class="gaps-health-score-val" style="font-size: var(--fs-stage); font-weight: 900; color: ${color}; line-height: 1;">${score}</span>
                    <span style="font-size: var(--fs-label); color: #9BA1AE; text-transform: uppercase; font-weight: 800; margin-top: 2px;">/100</span>
                </div>
                <div>
                    <div style="display: flex; align-items: center; gap: 8px; margin-bottom: 4px;">
                        <span style="background: ${color}22; color: ${color}; border: 1px solid ${color}; padding: 2px 8px; border-radius: 0; font-size: var(--fs-label); font-weight: 800;">RANK ${escapeHtml(grade)}</span>
                        <h3 style="margin: 0; font-size: var(--fs-title); color: var(--text-primary); font-weight: 800;">${escapeHtml(window.t("gaps_health"))}</h3>
                    </div>
                    <p style="margin: 0; font-size: var(--fs-body); color: var(--text-secondary); line-height: 1.4;">${escapeHtml(tText(label))}</p>
                </div>
            </div>

            <!-- CARD PRONTIDÃO DE ENDGAME -->
            <div style="background: #14161A; border: 1px solid #2B303B; border-left: 4px solid var(--game-accent, #38D6FF); border-radius: 0; clip-path: polygon(0 0, calc(100% - 14px) 0, 100% 14px, 100% 100%, 14px 100%, 0 calc(100% - 14px)); padding: 20px; display: flex; flex-direction: column; justify-content: space-between; box-shadow: 4px 4px 0 rgba(0,0,0,0.45);">
                <div style="display: flex; justify-content: space-between; align-items: flex-start;">
                    <div>
                        <span style="font-size: var(--fs-label); color: #9BA1AE; text-transform: uppercase; font-weight: 700; display: block; margin-bottom: 4px;">${escapeHtml(window.t("gaps_readiness"))}</span>
                        <h4 style="margin: 0; font-size: var(--fs-title); color: var(--game-accent, #38D6FF); display: flex; align-items: center; gap: 8px;">
                            <i class="fa-solid fa-swords"></i> ${escapeHtml(window.t("gaps_teams_ready").replace("{n}", parseInt(data.endgame_readiness?.status, 10) || 0))}
                        </h4>
                    </div>
                    <span style="background: var(--game-accent-soft, rgba(56, 214, 255, 0.14)); color: var(--game-accent, #38D6FF); border: 1px solid var(--game-accent-border, rgba(56, 214, 255, 0.4)); padding: 3px 10px; border-radius: 0; font-size: var(--fs-label); font-weight: 800;">
                        ${data.built_characters} / ${data.total_characters} ${escapeHtml(window.t("gaps_ready_count"))}
                    </span>
                </div>
                <p style="margin: 8px 0 0 0; font-size: var(--fs-body); color: var(--text-secondary); line-height: 1.4;">${escapeHtml(tText(data.endgame_readiness?.summary || ''))}</p>
            </div>
        </div>
    `;

    // 2. Grid de Arquétipos
    html += `
        <div style="margin-bottom: 24px;">
            <h4 style="margin: 0 0 12px 0; font-size: var(--fs-body); text-transform: uppercase; letter-spacing: 0.06em; color: #F2F4F8; display: flex; align-items: center; gap: 8px; font-weight: 800;">
                <i class="fa-solid fa-shield-cat" style="color: var(--game-accent, #38D6FF);"></i> ${escapeHtml(window.t("gaps_arch_title"))}
            </h4>
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 240px), 1fr)); gap: 12px;">
    `;

    (data.archetypes_summary || []).forEach(arch => {
        const charListHtml = (arch.owned_characters && arch.owned_characters.length > 0)
            ? arch.owned_characters.map(c => `<span style="background: #1B1E24; border: 1px solid #2B303B; padding: 2px 7px; border-radius: 0; font-size: var(--fs-label); color: #F2F4F8;">${escapeHtml(formatCharacterName(c))}</span>`).join(" ")
            : `<span style="color: #fca5a5; font-size: var(--fs-label); font-style: italic;">${isEn ? "None identified" : "Nenhum identificado"}</span>`;

        html += `
            <div class="gaps-rpg-card" style="background: #14161A; border: 1px solid #2B303B; border-top: 2px solid ${_isCovered(arch.status) ? '#2B303B' : arch.status_color}; border-radius: 0; padding: 14px; display: flex; flex-direction: column; justify-content: space-between; font-variant-numeric: tabular-nums;">
                <div>
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
                        <span style="font-size: var(--fs-body); font-weight: 800; color: var(--text-primary); display: flex; align-items: center; gap: 6px;">
                            <i class="fa-solid ${arch.icon || 'fa-star'}" style="color: ${_isCovered(arch.status) ? '#9BA1AE' : arch.status_color};"></i> ${escapeHtml(tText(arch.title))}
                        </span>
                        ${_isCovered(arch.status) ? `<span class="gaps-arch-count">${arch.owned_count}/${arch.target_count}</span>` : `<span style="background: ${arch.status_color}22; color: ${arch.status_color}; border: 1px solid ${arch.status_color}; padding: 2px 7px; border-radius: 0; font-size: var(--fs-label); font-weight: 800;">
                            ${escapeHtml(tText(arch.status))} (${arch.owned_count}/${arch.target_count})
                        </span>`}
                    </div>
                    <p style="margin: 0 0 10px 0; font-size: var(--fs-label); color: var(--text-muted); line-height: 1.3;">${escapeHtml(tText(arch.description))}</p>
                </div>
                <div>
                    <div style="font-size: var(--fs-label); color: var(--text-muted); text-transform: uppercase; font-weight: 700; margin-bottom: 4px;">${escapeHtml(window.t("gaps_owned_in_role"))}</div>
                    <div style="display: flex; flex-wrap: wrap; gap: 4px;">${charListHtml}</div>
                </div>
            </div>
        `;
    });
    html += `</div></div>`;

    // 3. Distribuição do roster por elemento e raridade
    html += _renderRosterDistribution(data);

    // 4. Lacunas Críticas & Gargalos
    html += `
        <div class="gaps-section">
            <h4 class="gaps-section-title">
                <i class="fa-solid fa-triangle-exclamation" style="color: #EF4444;"></i> ${isEn ? "Account Bottlenecks" : "Gargalos da Conta"}
            </h4>
    `;

    if (!data.critical_gaps || data.critical_gaps.length === 0) {
        html += `
            <div class="rpg-op-row is-green" style="justify-content:center; text-align:center; padding:18px;">
                <div>
                    <i class="fa-solid fa-circle-check" style="color:#22C55E; font-size:var(--fs-stage); margin-bottom:6px;"></i>
                    <h4 style="margin:0 0 4px 0; color:#4ADE80;">${isEn ? "No Critical Bottlenecks" : "Sem Gargalos Críticos"}</h4>
                    <p style="margin:0; font-size:var(--fs-body); color:#9BA1AE;">${isEn ? "Core roles covered for endgame." : "Funções principais cobertas para endgame."}</p>
                </div>
            </div>
        `;
    } else {
        html += `<div class="gaps-op-stack">`;
        data.critical_gaps.forEach(gap => {
            const sevColor = gap.severity_color || "#EF4444";
            const recCharsHtml = (gap.recommended_characters || []).map(rc => `<span class="rpg-stamp is-cyan"><span>${escapeHtml(tText(formatCharacterName(rc)))}</span></span>`).join(" ");
            html += `
                <div class="rpg-op-row" style="border-left-color: ${sevColor};">
                    <div class="op-relic-body">
                        <div class="op-relic-head">
                            <strong>${escapeHtml(tText(gap.title))}</strong>
                            <span class="rpg-stamp is-red"><span>${escapeHtml(tText(gap.severity))}${gap.badge ? ' · ' + escapeHtml(tText(gap.badge)) : ''}</span></span>
                        </div>
                        <p class="gaps-row-desc">${escapeHtml(tText(gap.description))}</p>
                        <div class="gaps-impact-line">
                            <span style="color:#FCA5A5;"><strong>${isEn ? "Impact:" : "Impacto:"}</strong> ${escapeHtml(tText(gap.endgame_impact))}</span>
                            ${recCharsHtml ? `<div class="gaps-targets-row">${recCharsHtml}</div>` : ""}
                        </div>
                    </div>
                </div>
            `;
        });
        html += `</div>`;
    }
    html += `</div>`;

    // 5. Recomendações Ranqueadas de Puxadas (Gacha Strategy)
    if (data.pull_recommendations && data.pull_recommendations.length > 0) {
        html += `
            <div class="gaps-section">
                <h4 class="gaps-section-title">
                    <i class="fa-solid fa-wand-magic-sparkles" style="color: #F5B82E;"></i> ${isEn ? "Pull Priorities" : "Prioridades de Pull"}
                </h4>
                <div class="gaps-op-stack">
        `;
        data.pull_recommendations.forEach(rec => {
            const charTags = (rec.characters || []).map(c => `<span class="rpg-stamp is-gold"><span>${escapeHtml(formatCharacterName(c))}</span></span>`).join(" ");
            html += `
                <div class="rpg-op-row is-gold">
                    <div class="farm-op-side">
                        <span class="rpg-stamp is-gold-solid"><span>#${rec.priority_rank}</span></span>
                    </div>
                    <div class="op-relic-body">
                        <div class="op-relic-head">
                            <strong>${escapeHtml(tText(rec.archetype))}</strong>
                            ${rec.impact_score ? `<span class="rpg-stamp is-green"><span>${escapeHtml(tText(rec.impact_score))}</span></span>` : ""}
                        </div>
                        <div class="gaps-targets-row">${charTags}</div>
                        <p class="gaps-row-desc">${escapeHtml(tText(rec.reason))}</p>
                    </div>
                </div>
            `;
        });
        html += `</div></div>`;
    }

    // 6. Box de Parecer da IA & Ação Rápida
    html += `
        <div id="ai-strategic-verdict-box" style="display: none; background: #14161A; border: 1px solid #2B303B; border-left: 4px solid var(--game-accent); padding: 18px;">
            <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px; margin-bottom: 12px; border-bottom: 1px solid #2B303B; padding-bottom: 10px;">
                <div style="display: flex; align-items: center; gap: 10px;">
                    <div style="width: 34px; height: 34px; background: #0D0E11; border: 1px solid var(--game-accent); display: flex; align-items: center; justify-content: center; color: var(--game-accent);">
                        <i class="fa-solid fa-brain" style="font-size: var(--fs-title);"></i>
                    </div>
                    <div>
                        <h4 style="margin: 0; font-size: var(--fs-title); color: #F2F4F8;">${isEn ? "Strategic Account Verdict" : "Parecer Estratégico da Conta"}</h4>
                        <span style="font-size: var(--fs-label); color: #9BA1AE;">${isEn ? "Recommendations generated from your synced roster" : "Recomendações geradas a partir do seu Roster"}</span>
                    </div>
                </div>
                <sakuga-button id="btn-request-ai-verdict" onclick="window.consultAiAccountGaps()" class="sk-sm sk-accent-cyan">
                    <i class="fa-solid fa-wand-magic-sparkles"></i> Gerar Parecer Completo da IA
                </sakuga-button>
            </div>

            <div id="ai-verdict-content-area" style="font-size: var(--fs-body); color: #cbd5e1; line-height: 1.6;">
                <p style="margin: 0; color: var(--text-muted); font-style: italic;">
                    Clique no botão acima para que a inteligência artificial analise suas lacunas e formule o plano ideal de composições de times e banners prioritários.
                </p>
            </div>
        </div>
    `;

    bodyEl.innerHTML = html;
    const scoreEl = bodyEl.querySelector(".gaps-health-score-val");
    if (scoreEl && window.UiMotion?.animateCountUp && Number.isFinite(Number(score))) {
        window.UiMotion.animateCountUp(scoreEl, Number(score), { duration: 240, decimals: 0 });
    }
};

window.consultAiAccountGaps = async function(customQuestion) {
    const gameId = window.currentGapsGame || "hsr";
    const contentArea = document.getElementById("ai-verdict-content-area");
    const reqBtn = document.getElementById("btn-request-ai-verdict");
    const topBtn = document.getElementById("btn-ask-ai-gaps-action");

    if (contentArea) {
        contentArea.innerHTML = `
            <div style="display: flex; align-items: center; gap: 10px; padding: 16px 0; color: #38bdf8;">
                <i class="fa-solid fa-spinner fa-spin fa-lg"></i>
                <span>Avaliando combinações de times, Roster e metagame...</span>
            </div>
        `;
    }

    if (reqBtn) reqBtn.disabled = true;
    if (topBtn) topBtn.disabled = true;

    try {
        const res = await fetch("/api/strategy/ask-ai-gaps", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                game_id: gameId,
                custom_question: customQuestion || null
            })
        });

        if (!res.ok) {
            const errData = await res.json().catch(() => ({}));
            throw new Error(errData.detail || `Erro (${res.status})`);
        }

        const data = await res.json();
        if (reqBtn && typeof reqBtn.done === "function") reqBtn.done();
        if (topBtn && typeof topBtn.done === "function") topBtn.done();
        if (contentArea) {
            const parsedMd = renderMarkdown(data.ai_response);
            contentArea.innerHTML = `
                <div class="ai-rendered-response" style="line-height: 1.6; color: #e2e8f0;">
                    ${parsedMd}
                </div>
            `;
        }
    } catch (err) {
        console.error("Erro ao consultar IA sobre lacunas:", err);
        if (contentArea) {
            contentArea.innerHTML = `
                <div style="color: #fca5a5; padding: 10px 0;">
                    <i class="fa-solid fa-triangle-exclamation"></i> Não foi possível obter o parecer da IA: ${escapeHtml(err.message)}
                </div>
            `;
        }
    } finally {
        if (reqBtn) reqBtn.disabled = false;
        if (topBtn) topBtn.disabled = false;
    }
};

// Carrega o Morning Briefing automaticamente ao abrir a aplicação
// =========================================================================
// PARTE 7: MORNING BRIEFING & CONSELHEIRO DE SÍNTESE / RESINA AUTOMODELADORA
// =========================================================================

window.currentTrashSubView = "finder";
window.currentTrashGame = "hsr";

window.switchTrashSubView = function(viewName) {
    window.currentTrashSubView = viewName;
    const viewFinder = document.getElementById("trash-view-finder");
    const viewCraft = document.getElementById("trash-view-craft");

    if (viewName === "finder") {
        if (viewFinder) viewFinder.style.display = "block";
        if (viewCraft) viewCraft.style.display = "none";
        const targetGame = window.currentTrashGame || document.getElementById("trash-game-tabs")?.value || "hsr";
        window.loadTrashRelics(targetGame, "tab-trash-relics-body");
    } else {
        if (viewFinder) viewFinder.style.display = "none";
        if (viewCraft) viewCraft.style.display = "block";
        const targetGame = window.currentTrashGame || document.getElementById("trash-game-tabs")?.value || "hsr";
        window.loadCraftRecommendations(targetGame);
    }
};

// Exposição explícita para compatibilidade com handlers inline HTML e outros módulos
if (typeof buildRelicSlotPairs !== 'undefined') window.buildRelicSlotPairs = buildRelicSlotPairs;
if (typeof parseSubstats !== 'undefined') window.parseSubstats = parseSubstats;

window.addEventListener("app:languageChanged", () => {
    // Farm (só recarrega se a aba #tab-farm estiver ativa; senão atualiza ao abrir a aba)
    const tabFarm = document.getElementById("tab-farm");
    const farmGame = document.getElementById("farm-game-tabs")?.value || document.querySelector(".tab-farm-game-btn.active")?.dataset?.game;
    if (tabFarm?.classList.contains("active") && farmGame && typeof window.loadFarmData === "function") {
        window.loadFarmData(farmGame, "tab-farm-content-body");
    }

    // Trash & Craft (só recarrega se a aba #tab-trash estiver ativa)
    const tabTrash = document.getElementById("tab-trash");
    const trashGame = document.getElementById("trash-game-tabs")?.value || document.querySelector(".tab-trash-game-btn.active")?.dataset?.game || window.currentTrashGame || "hsr";
    if (tabTrash?.classList.contains("active")) {
        if (window.currentTrashSubView === "craft" && typeof window.loadCraftRecommendations === "function") {
            window.loadCraftRecommendations(trashGame);
        } else if (typeof window.loadTrashRelics === "function") {
            window.loadTrashRelics(trashGame, "tab-trash-relics-body");
        }
    }

    // Audit (só recarrega se a aba #tab-audit estiver ativa)
    const tabAudit = document.getElementById("tab-audit");
    if (tabAudit?.classList.contains("active")) {
        const auditGame = document.getElementById("audit-game-tabs")?.value || window.currentAuditGameId || "hsr";
        if (typeof window.loadAuditReport === "function") {
            window.loadAuditReport(auditGame, "tab-audit-report-body");
        }
        const gapsGame = window.currentGapsGame || "hsr";
        if (typeof window.loadAccountGapsAnalysis === "function") {
            window.loadAccountGapsAnalysis(gapsGame);
        }
    }
});

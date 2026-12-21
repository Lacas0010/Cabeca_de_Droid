// ==========================================================================
// Módulo: endgame_tools.js
// Cabeça de Droid - Vanilla ES6 Module (v1.0)
// Planejador Anti-Conflito (Draft de Lados) + Simulador AV / Speed Tuning (HSR)
// ==========================================================================

window._endgameToolsState = {
    hsr: { sidesCount: 2, draft: [[], [], []], activeSide: 0, search: "", avCycles: 1, avSlots: [], avResult: null },
    genshin: { sidesCount: 2, draft: [[], []], activeSide: 0, search: "", avCycles: 1, avSlots: [], avResult: null },
    zzz: { sidesCount: 2, draft: [[], []], activeSide: 0, search: "", avCycles: 1, avSlots: [], avResult: null },
};

const _AV_LANE_COLORS = ["#F5B82E", "#38D6FF", "#34D399", "#F472B6"];

function _egtEn() {
    return Boolean(window.isEn);
}

function _egtEsc(str) {
    return String(str ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
}

function _egtFb(gameId) {
    return `/assets/${gameId || "hsr"}_icon.png`;
}

function _egtProxy(url, w = 80) {
    const s = String(url || "").trim();
    if (!s) return "";
    if (s.startsWith("/assets/") || s.startsWith("data:")) return s;
    if (s.startsWith("http://") || s.startsWith("https://")) {
        return `/api/proxy_image?url=${encodeURIComponent(s)}&w=${w}&format=webp`;
    }
    if (s.includes("/api/proxy_image?") && !s.includes("w=")) {
        return `${s}&w=${w}&format=webp`;
    }
    return s;
}

function _egtMaxPerSide(gameId) {
    return gameId === "zzz" ? 3 : 4;
}

function _egtGradeFromScore(sc) {
    if (sc >= 90) return "SSS";
    if (sc >= 75) return "SS";
    if (sc >= 60) return "S";
    if (sc >= 45) return "A";
    if (sc >= 30) return "B";
    if (sc >= 15) return "C";
    return "D";
}

function _egtGradeClass(grade) {
    const g = String(grade || "").toUpperCase();
    if (g === "SSS" || g === "SS") return "is-top";
    if (g === "S") return "is-s";
    if (g === "A") return "is-a";
    if (g === "B") return "is-b";
    return "is-low";
}

function _egtReadStat(charObj, fragments) {
    const stats = (charObj && charObj.stats) || {};
    for (const [k, v] of Object.entries(stats)) {
        const kn = String(k || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
        if (fragments.some(f => kn.includes(f))) {
            const m = String(v || "").replace(",", ".").match(/(\d+(?:\.\d+)?)/);
            if (m) return parseFloat(m[1]);
        }
    }
    return 0;
}

function _egtFindCharCost(gameId, charObj) {
    // Usa cost_contribution calculado pelo backend quando disponível no cache de endgame
    const cachedEg = window.cachedEndgameData && window.cachedEndgameData[gameId];
    const targetLower = String(charObj?.name || "").toLowerCase();
    if (cachedEg && Array.isArray(cachedEg.modes)) {
        for (const mode of cachedEg.modes) {
            for (const team of mode.teams || []) {
                const hit = (team.characters || []).find(c => String(c.name || "").toLowerCase() === targetLower);
                if (hit && typeof hit.cost_contribution === "number") {
                    return hit.cost_contribution;
                }
            }
        }
    }
    // Estimativa local coerente para personagens ainda não escalados no clear
    const cid = String(charObj?.id || "");
    const cLow = targetLower;
    if (cid === "10000005" || cid === "10000007" || cid.startsWith("800") || cid.startsWith("801") || cLow.includes("traveler") || cLow.includes("viajante") || cLow.includes("desbravador") || cLow.includes("trailblazer")) {
        return 0;
    }
    const is5 = String(charObj?.rarity || "").startsWith("5") || String(charObj?.rarity || "").toUpperCase() === "S";
    if (!is5) return 0;
    const rankMatch = String(charObj?.rank_str || "").match(/(\d+)/);
    const rankNum = rankMatch ? Math.min(6, Math.max(0, parseInt(rankMatch[1], 10))) : 0;
    const wInfo = charObj?.weapon || {};
    const wRar = Number(wInfo.rarity || charObj?.weapon_rarity || 4);
    const wRank = wRar === 5 ? Math.min(5, Math.max(1, Number(wInfo.rank || 1))) : 0;
    return 1 + rankNum + wRank;
}

function _egtSideAlerts(gameId, sideChars, en) {
    const alerts = [];
    const maxSlots = gameId === "genshin" ? 5 : 6;
    sideChars.forEach(c => {
        const nm = typeof window.formatCharacterName === "function" ? window.formatCharacterName(c.name) : c.name;
        const eq = Number(c.equipped_pieces ?? maxSlots);
        if (eq < maxSlots) {
            alerts.push(`${nm}: ${eq}/${maxSlots} ${en ? "pieces" : "peças"}`);
        }
        if (gameId === "hsr") {
            const spd = _egtReadStat(c, ["vel", "spd", "speed"]);
            if (spd > 0 && spd < 134) {
                alerts.push(`${nm}: ${spd.toFixed(0)} ${en ? "SPD (<134)" : "VEL (<134)"}`);
            }
        } else if (gameId === "genshin") {
            const er = _egtReadStat(c, ["recarga", "energy recharge", "er"]);
            if (er > 0 && er < 140) {
                alerts.push(`${nm}: ${er.toFixed(0)}% ER`);
            }
        } else if (gameId === "zzz") {
            const ap = _egtReadStat(c, ["anomalia", "anomaly prof"]);
            if (String(c.specialty || "").toLowerCase().includes("anomaly") && ap > 0 && ap < 280) {
                alerts.push(`${nm}: ${ap.toFixed(0)} AP`);
            }
        }
    });
    return alerts.slice(0, 4);
}

function _egtGetActiveCycleElems(gameId) {
    const cachedEg = window.cachedEndgameData && window.cachedEndgameData[gameId];
    const elems = new Set();
    if (cachedEg && Array.isArray(cachedEg.modes)) {
        cachedEg.modes.forEach(m => {
            (m.teams || []).forEach(t => {
                (t.characters || []).forEach(c => {
                    if (c.element && c.element !== "bangboo") elems.add(String(c.element).toLowerCase());
                });
            });
        });
    }
    return elems;
}

function _egtEnsureDefaultAvSlots(gameId) {
    const st = window._endgameToolsState[gameId];
    if (gameId !== "hsr") return;
    if (st.avSlots && st.avSlots.length > 0) return;
    const roster = (window.globalRoster && window.globalRoster.hsr) || [];
    const draft0 = st.draft[0] || [];
    const source = draft0.length
        ? draft0.map(nm => roster.find(r => r.name === nm)).filter(Boolean)
        : roster.slice(0, 4);
    st.avSlots = source.slice(0, 4).map((c) => {
        const spd = _egtReadStat(c, ["vel", "spd", "speed"]);
        return {
            name: c.name,
            icon_url: _egtProxy(c.icon || "", 64),
            base_spd: spd > 0 ? Number(spd.toFixed(1)) : 134.0,
            vonwacq: false,
            eagle_4pc: false,
            ddd_level: 0,
            spd_buff_pct: 0,
            spd_buff_flat: 0,
            ult_every: 3,
        };
    });
}

function _egtBuildAvTimelineSvg(result, en) {
    if (!result || !Array.isArray(result.timeline) || !result.timeline.length) {
        return `<div class="ega-empty-mini">${en ? "Click Simulate AV to build the timeline." : "Clique em Simular AV para gerar a linha do tempo."}</div>`;
    }
    const maxAv = Math.max(150, Number(result.max_av || 250));
    const actors = result.characters || [];
    const W = 900;
    const laneH = 54;
    const padL = 118, padR = 26, padT = 36, padB = 34;
    const H = padT + padB + Math.max(1, actors.length) * laneH;
    const plotW = W - padL - padR;
    const xAt = (av) => padL + (Math.min(maxAv, Math.max(0, av)) / maxAv) * plotW;

    const bounds = result.cycle_boundaries || [];
    const bandsSvg = bounds.map((b, idx) => {
        const x1 = xAt(b.start_av);
        const x2 = xAt(b.end_av);
        const fill = idx % 2 === 0 ? "rgba(255,255,255,0.025)" : "rgba(56,214,255,0.04)";
        const lbl = `${en ? "Cycle" : "Ciclo"} ${b.cycle} (${b.start_av}–${b.end_av} AV)`;
        return `
            <rect x="${x1.toFixed(1)}" y="${padT}" width="${Math.max(0, x2 - x1).toFixed(1)}" height="${(actors.length * laneH).toFixed(1)}" fill="${fill}" />
            <line x1="${x2.toFixed(1)}" y1="${padT - 8}" x2="${x2.toFixed(1)}" y2="${(padT + actors.length * laneH + 6).toFixed(1)}" stroke="#3C4352" stroke-dasharray="5 4" stroke-width="1.5" />
            <text x="${((x1 + x2) / 2).toFixed(1)}" y="20" text-anchor="middle" fill="#CBD5E1" font-size="11.5" font-weight="700">${lbl}</text>
        `;
    }).join("");

    const lanesSvg = actors.map((a, idx) => {
        const cy = padT + idx * laneH + laneH / 2;
        const col = _AV_LANE_COLORS[idx % _AV_LANE_COLORS.length];
        const nm = typeof window.formatCharacterName === "function" ? window.formatCharacterName(a.actor) : a.actor;
        return `
            <line x1="${padL}" y1="${cy}" x2="${W - padR}" y2="${cy}" stroke="#242832" stroke-width="1.5" />
            <text x="${padL - 10}" y="${cy + 4}" text-anchor="end" fill="${col}" font-size="11.5" font-weight="800">${_egtEsc(nm.slice(0, 14))}</text>
        `;
    }).join("");

    const defsSvg = (result.timeline || []).map((ev, i) => {
        const cy = padT + ev.actor_index * laneH + laneH / 2;
        const cx = xAt(ev.av_timestamp);
        return `<clipPath id="av-clip-${i}"><circle cx="${cx.toFixed(1)}" cy="${cy}" r="13" /></clipPath>`;
    }).join("");

    const eventsSvg = (result.timeline || []).map((ev, i) => {
        const cx = xAt(ev.av_timestamp);
        const cy = padT + ev.actor_index * laneH + laneH / 2;
        const col = _AV_LANE_COLORS[ev.actor_index % _AV_LANE_COLORS.length];
        const imgUrl = ev.icon_url ? _egtProxy(ev.icon_url, 64) : "";
        const tip = _egtEsc(`${ev.actor} · #${ev.action_index} @ ${ev.av_timestamp} AV (${en ? "Cycle" : "Ciclo"} ${ev.cycle_number}${ev.advance_tags?.length ? " • " + ev.advance_tags.join(", ") : ""})`);
        return `
            <g class="egt-av-node">
                <title>${tip}</title>
                <circle cx="${cx.toFixed(1)}" cy="${cy}" r="14.5" fill="#0D0E11" stroke="${ev.triggered_ult ? "#F5B82E" : col}" stroke-width="${ev.triggered_ult ? "3" : "2"}" />
                ${imgUrl
                    ? `<image href="${imgUrl}" x="${(cx - 13).toFixed(1)}" y="${(cy - 13).toFixed(1)}" width="26" height="26" clip-path="url(#av-clip-${i})" preserveAspectRatio="xMidYMid slice" />`
                    : `<text x="${cx.toFixed(1)}" y="${cy + 4}" text-anchor="middle" fill="${col}" font-size="10" font-weight="800">#${ev.action_index}</text>`
                }
                <text x="${cx.toFixed(1)}" y="${cy + 24}" text-anchor="middle" fill="#9BA1AE" font-size="9.5" class="ega-svg-num">${ev.av_timestamp.toFixed(0)}</text>
            </g>
        `;
    }).join("");

    const ticks = [0, 50, 100, 150];
    if (maxAv >= 250) ticks.push(200, 250);
    if (maxAv >= 350) ticks.push(300, 350);
    const axisSvg = ticks.filter(t => t <= maxAv).map(t => `
        <text x="${xAt(t).toFixed(1)}" y="${H - 10}" text-anchor="middle" fill="#9BA1AE" font-size="10.5" class="ega-svg-num">${t}</text>
    `).join("");

    return `
        <svg class="egt-av-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet" role="img" aria-label="Action Value Timeline">
            <defs>${defsSvg}</defs>
            ${bandsSvg}
            ${lanesSvg}
            ${eventsSvg}
            ${axisSvg}
        </svg>
    `;
}

window.simulateEndgameAv = async function(gameId = "hsr") {
    const st = window._endgameToolsState[gameId];
    if (!st || gameId !== "hsr" || !st.avSlots.length) return;
    const en = _egtEn();
    try {
        const res = await fetch("/api/endgame/hsr/simulate-av", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                cycles: Number(st.avCycles ?? 1),
                lang: en ? "en" : "pt",
                characters: st.avSlots.map(s => ({
                    name: s.name,
                    base_spd: Math.max(1, Number(s.base_spd || 100)),
                    icon_url: s.icon_url || "",
                    vonwacq: Boolean(s.vonwacq),
                    eagle_4pc: Boolean(s.eagle_4pc),
                    ddd_level: Number(s.ddd_level || 0),
                    spd_buff_pct: Number(s.spd_buff_pct || 0),
                    spd_buff_flat: Number(s.spd_buff_flat || 0),
                    ult_every: Number(s.ult_every || 3),
                })),
            }),
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        st.avResult = await res.json();
        const root = document.getElementById(`endgame-tools-root-${gameId}`);
        if (root) renderEndgameTools(gameId, root);
    } catch (err) {
        console.error("[ENDGAME-AV] Erro:", err);
        if (typeof window.showToast === "function") {
            window.showToast(en ? "Failed to simulate Action Value." : "Falha ao simular Action Value.", "error");
        }
    }
};

window.renderEndgameTools = function(gameId, targetEl) {
    const target = targetEl || document.getElementById(`endgame-tools-root-${gameId}`);
    if (!target) return;
    const en = _egtEn();
    const st = window._endgameToolsState[gameId];
    const roster = (window.globalRoster && window.globalRoster[gameId]) || [];
    const maxPerSide = _egtMaxPerSide(gameId);
    const fb = _egtFb(gameId);
    const activeElems = _egtGetActiveCycleElems(gameId);

    // Garante tamanho do draft conforme sidesCount
    while (st.draft.length < st.sidesCount) st.draft.push([]);
    const visibleDraft = st.draft.slice(0, st.sidesCount);
    if (st.activeSide >= st.sidesCount) st.activeSide = 0;

    // Mapa personagem -> índice do lado onde está alocado (trava anti-conflito)
    const allocatedMap = {};
    visibleDraft.forEach((arr, sIdx) => {
        arr.forEach(nm => {
            allocatedMap[String(nm).toLowerCase()] = sIdx;
        });
    });

    const sidesHtml = visibleDraft.map((names, sIdx) => {
        const sideChars = names.map(nm => roster.find(r => r.name === nm)).filter(Boolean);
        const totalCost = sideChars.reduce((acc, c) => acc + _egtFindCharCost(gameId, c), 0);
        const rvList = sideChars.map(c => Number(c.overall_score || 0)).filter(v => v > 0);
        const avgRv = rvList.length ? (rvList.reduce((a, b) => a + b, 0) / rvList.length) : 0;
        const avgGrade = avgRv > 0 ? _egtGradeFromScore(avgRv) : "N/A";
        const alerts = _egtSideAlerts(gameId, sideChars, en);
        const sideElems = [...new Set(sideChars.map(c => String(c.element || "").toLowerCase()).filter(Boolean))];
        const elemMatchCnt = sideElems.filter(e => activeElems.has(e)).length;

        const slotsHtml = [];
        for (let i = 0; i < maxPerSide; i++) {
            const c = sideChars[i];
            if (c) {
                const av = _egtProxy(c.icon || "", 80) || fb;
                const nm = typeof window.formatCharacterName === "function" ? window.formatCharacterName(c.name) : c.name;
                slotsHtml.push(`
                    <div class="egt-draft-slot filled">
                        <img src="${av}" alt="${_egtEsc(nm)}" width="42" height="42" loading="lazy" decoding="async" onerror="this.onerror=null; this.src='${fb}';" />
                        <span class="egt-slot-name">${_egtEsc(nm)}</span>
                        <span class="egt-slot-rv">${_egtEsc(c.overall_grade || "N/A")}</span>
                        <button type="button" class="egt-slot-remove" data-remove-side="${sIdx}" data-remove-name="${_egtEsc(c.name)}" title="${en ? "Remove" : "Remover"}">×</button>
                    </div>
                `);
            } else {
                slotsHtml.push(`<div class="egt-draft-slot empty"><i class="fa-solid fa-plus"></i><span>${en ? "Empty" : "Vazio"}</span></div>`);
            }
        }

        return `
            <article class="egt-side-card ${st.activeSide === sIdx ? "is-active" : ""}" data-select-side="${sIdx}">
                <div class="egt-side-head">
                    <div class="egt-side-title">
                        <span class="egt-side-idx">${en ? "SIDE" : "LADO"} ${sIdx + 1}</span>
                        <span class="egt-side-count">${sideChars.length}/${maxPerSide}</span>
                    </div>
                    <div class="egt-side-badges">
                        <span class="eg-cost-badge">${totalCost}-COST</span>
                        <span class="ega-rv-badge ${_egtGradeClass(avgGrade)}">${avgGrade}${avgRv > 0 ? ` · ${avgRv.toFixed(0)}%` : ""}</span>
                    </div>
                </div>
                <div class="egt-slots-grid slots-${maxPerSide}">${slotsHtml.join("")}</div>
                <div class="egt-side-foot">
                    ${activeElems.size ? `<span class="egt-cov-tag">${en ? "Cycle Elem:" : "Cob. Elem:"} ${elemMatchCnt}/${sideElems.length || 1}</span>` : ""}
                    ${alerts.length ? `<div class="egt-alerts">${alerts.map(a => `<span class="egt-alert-chip"><i class="fa-solid fa-triangle-exclamation"></i> ${_egtEsc(a)}</span>`).join("")}</div>` : `<span class="egt-ok-tag"><i class="fa-solid fa-check"></i> ${en ? "Breakpoints ok" : "Breakpoints ok"}</span>`}
                </div>
            </article>
        `;
    }).join("");

    const q = String(st.search || "").toLowerCase().trim();
    const filteredRoster = roster.filter(c => {
        if (!q) return true;
        return String(c.name || "").toLowerCase().includes(q) || String(c.element || "").toLowerCase().includes(q);
    });

    const pickerHtml = filteredRoster.length
        ? filteredRoster.map(c => {
            const lockedSide = allocatedMap[String(c.name || "").toLowerCase()];
            const isLocked = lockedSide !== undefined;
            const av = _egtProxy(c.icon || "", 64) || fb;
            const nm = typeof window.formatCharacterName === "function" ? window.formatCharacterName(c.name) : c.name;
            return `
                <button type="button" class="egt-pick-card ${isLocked ? "is-locked" : ""}" data-pick-name="${_egtEsc(c.name)}" ${isLocked ? "disabled" : ""}>
                    <img src="${av}" alt="${_egtEsc(nm)}" width="34" height="34" loading="lazy" decoding="async" onerror="this.onerror=null; this.src='${fb}';" />
                    <span class="egt-pick-name">${_egtEsc(nm)}</span>
                    ${isLocked
                        ? `<span class="egt-lock-tag">${en ? "S" : "L"}${lockedSide + 1}</span>`
                        : `<span class="egt-pick-rv">${_egtEsc(c.overall_grade || "")}</span>`
                    }
                </button>
            `;
        }).join("")
        : `<div class="ega-empty-mini">${en ? "Sync your roster to unlock the planner." : "Sincronize seu roster para usar o planejador."}</div>`;

    let avSectionHtml = "";
    if (gameId === "hsr") {
        _egtEnsureDefaultAvSlots(gameId);
        const avControls = (st.avSlots || []).map((s, idx) => `
            <div class="egt-av-row" data-av-idx="${idx}">
                <div class="egt-av-actor">
                    <span class="egt-av-dot" style="background:${_AV_LANE_COLORS[idx % _AV_LANE_COLORS.length]}"></span>
                    <select class="egt-av-select" data-av-field="name">
                        ${roster.map(r => `<option value="${_egtEsc(r.name)}" ${r.name === s.name ? "selected" : ""}>${_egtEsc(r.name)}</option>`).join("")}
                    </select>
                </div>
                <label class="egt-av-field"><span>VEL</span><input type="number" step="0.1" min="50" max="400" value="${s.base_spd}" data-av-field="base_spd" /></label>
                <label class="egt-av-field"><span>+%</span><input type="number" step="1" min="-50" max="200" value="${s.spd_buff_pct}" data-av-field="spd_buff_pct" /></label>
                <label class="egt-av-field"><span>+Flat</span><input type="number" step="1" min="-50" max="200" value="${s.spd_buff_flat}" data-av-field="spd_buff_flat" /></label>
                <label class="egt-av-toggle"><input type="checkbox" ${s.vonwacq ? "checked" : ""} data-av-field="vonwacq" /><span>Vonwacq</span></label>
                <label class="egt-av-toggle"><input type="checkbox" ${s.eagle_4pc ? "checked" : ""} data-av-field="eagle_4pc" /><span>${en ? "Eagle 4pc" : "Águia 4p"}</span></label>
                <label class="egt-av-field"><span>DDD</span>
                    <select data-av-field="ddd_level">
                        ${[0, 1, 2, 3, 4, 5].map(lv => `<option value="${lv}" ${Number(s.ddd_level) === lv ? "selected" : ""}>${lv === 0 ? "Off" : `S${lv}`}</option>`).join("")}
                    </select>
                </label>
            </div>
        `).join("");

        const avSummaryRows = st.avResult && Array.isArray(st.avResult.characters)
            ? st.avResult.characters.map((c, idx) => `
                <div class="egt-bp-card">
                    <span class="egt-av-dot" style="background:${_AV_LANE_COLORS[idx % _AV_LANE_COLORS.length]}"></span>
                    <div class="egt-bp-body">
                        <div class="egt-bp-top">
                            <strong>${_egtEsc(c.actor)}</strong>
                            <span>${c.effective_spd} VEL (${c.base_av} AV)</span>
                        </div>
                        <div class="egt-bp-meta">
                            <span>C0: <b>${c.actions_cycle_0}</b></span>
                            <span>C1: <b>${c.actions_cycle_1}</b></span>
                            ${st.avCycles >= 2 ? `<span>C2: <b>${c.actions_cycle_2}</b></span>` : ""}
                            <span class="egt-bp-alert ${c.needed_spd_delta !== null && c.needed_spd_delta <= 8 ? "is-close" : ""}">${_egtEsc(c.breakpoint_alert)}</span>
                        </div>
                    </div>
                </div>
            `).join("")
            : "";

        avSectionHtml = `
            <section class="ega-panel egt-av-panel">
                <header class="ega-panel-head">
                    <h3><i class="fa-solid fa-gauge-high"></i> ${en ? "Action Value & Speed Tuning (HSR)" : "Simulador de Action Value & Speed Tuning (HSR)"}</h3>
                    <div class="egt-av-actions">
                        <button type="button" class="ega-mini-chip" data-av-import="0">${en ? "Import Side 1" : "Puxar Lado 1"}</button>
                        <button type="button" class="ega-mini-chip" data-av-import="1">${en ? "Import Side 2" : "Puxar Lado 2"}</button>
                        <select id="egt-av-cycles-${gameId}" class="team-matcher-select">
                            <option value="0" ${st.avCycles === 0 ? "selected" : ""}>${en ? "Cycle 0 (150 AV)" : "Ciclo 0 (150 AV)"}</option>
                            <option value="1" ${st.avCycles === 1 ? "selected" : ""}>${en ? "Cycles 0–1 (250 AV)" : "Ciclos 0–1 (250 AV)"}</option>
                            <option value="2" ${st.avCycles === 2 ? "selected" : ""}>${en ? "Cycles 0–2 (350 AV)" : "Ciclos 0–2 (350 AV)"}</option>
                        </select>
                        <button type="button" class="egt-sim-btn" id="egt-run-av-${gameId}"><i class="fa-solid fa-play"></i> ${en ? "Simulate AV" : "Simular AV"}</button>
                    </div>
                </header>
                <div class="egt-av-controls">${avControls}</div>
                <div class="egt-av-timeline-wrap">${_egtBuildAvTimelineSvg(st.avResult, en)}</div>
                ${avSummaryRows ? `<div class="egt-bp-grid">${avSummaryRows}</div>` : ""}
            </section>
        `;
    }

    target.innerHTML = `
        <div class="ega-shell">
            <section class="ega-panel">
                <header class="ega-panel-head">
                    <h3><i class="fa-solid fa-shield-halved"></i> ${en ? "Conflict-Free Draft Planner" : "Draft de Lados Anti-Conflito"}</h3>
                    <div class="egt-draft-actions">
                        ${gameId === "hsr" ? `
                            <button type="button" class="ega-mini-chip ${st.sidesCount === 2 ? "active" : ""}" data-sides-cnt="2">2 ${en ? "Sides" : "Lados"}</button>
                            <button type="button" class="ega-mini-chip ${st.sidesCount === 3 ? "active" : ""}" data-sides-cnt="3">3 ${en ? "Sides" : "Lados"}</button>
                        ` : ""}
                        <button type="button" class="ega-mini-chip" id="egt-import-current-${gameId}"><i class="fa-solid fa-download"></i> ${en ? "Import Current Cycle" : "Importar Times do Ciclo Atual"}</button>
                        <button type="button" class="ega-mini-chip" id="egt-clear-draft-${gameId}"><i class="fa-solid fa-trash-can"></i> ${en ? "Clear" : "Limpar"}</button>
                    </div>
                </header>
                <div class="egt-sides-grid sides-${st.sidesCount}">${sidesHtml}</div>
                <div class="egt-picker-bar">
                    <span class="egt-picker-hint">${en ? `Adding to Side ${st.activeSide + 1}` : `Alocando no Lado ${st.activeSide + 1}`}</span>
                    <input type="search" class="egt-search-input" id="egt-search-${gameId}" placeholder="${en ? "Filter roster..." : "Filtrar por nome ou elemento..."}" value="${_egtEsc(st.search)}" />
                </div>
                <div class="egt-picker-grid">${pickerHtml}</div>
            </section>
            ${avSectionHtml}
        </div>
    `;

    // Bindings Draft
    target.querySelectorAll("[data-select-side]").forEach(card => {
        card.addEventListener("click", (e) => {
            if (e.target.closest(".egt-slot-remove")) return;
            st.activeSide = parseInt(card.getAttribute("data-select-side"), 10);
            renderEndgameTools(gameId, target);
        });
    });
    target.querySelectorAll(".egt-slot-remove").forEach(btn => {
        btn.addEventListener("click", (e) => {
            e.stopPropagation();
            const sIdx = parseInt(btn.getAttribute("data-remove-side"), 10);
            const nm = btn.getAttribute("data-remove-name");
            st.draft[sIdx] = (st.draft[sIdx] || []).filter(x => x !== nm);
            renderEndgameTools(gameId, target);
        });
    });
    target.querySelectorAll(".egt-pick-card:not([disabled])").forEach(btn => {
        btn.addEventListener("click", () => {
            const nm = btn.getAttribute("data-pick-name");
            const curArr = st.draft[st.activeSide] || [];
            if (curArr.length >= maxPerSide) {
                if (typeof window.showToast === "function") {
                    window.showToast(en ? `Side ${st.activeSide + 1} is full.` : `Lado ${st.activeSide + 1} completo.`, "warning");
                }
                return;
            }
            curArr.push(nm);
            st.draft[st.activeSide] = curArr;
            renderEndgameTools(gameId, target);
        });
    });
    target.querySelectorAll("[data-sides-cnt]").forEach(btn => {
        btn.addEventListener("click", () => {
            st.sidesCount = parseInt(btn.getAttribute("data-sides-cnt"), 10);
            renderEndgameTools(gameId, target);
        });
    });
    const searchEl = target.querySelector(`#egt-search-${gameId}`);
    if (searchEl) {
        searchEl.addEventListener("input", () => {
            st.search = searchEl.value;
            renderEndgameTools(gameId, target);
            const ref = target.querySelector(`#egt-search-${gameId}`);
            if (ref) {
                ref.focus();
                ref.setSelectionRange(ref.value.length, ref.value.length);
            }
        });
    }
    const importBtn = target.querySelector(`#egt-import-current-${gameId}`);
    if (importBtn) {
        importBtn.addEventListener("click", () => {
            const cachedEg = window.cachedEndgameData && window.cachedEndgameData[gameId];
            const modes = (cachedEg && cachedEg.modes) || [];
            if (!modes.length) return;
            const modeIdx = Math.min(window.activeEndgameModeIdx?.[gameId] || 0, modes.length - 1);
            const teams = modes[modeIdx]?.teams || [];
            const used = new Set();
            st.draft = Array.from({ length: st.sidesCount }, (_, idx) => {
                const t = teams[idx];
                if (!t) return [];
                const picked = [];
                (t.characters || []).forEach(ch => {
                    const nm = ch.name;
                    if (!nm || String(ch.element || "").toLowerCase() === "bangboo") return;
                    const key = String(nm).toLowerCase();
                    if (used.has(key) || picked.length >= maxPerSide) return;
                    const matchR = roster.find(r => String(r.name || "").toLowerCase() === key);
                    const finalName = matchR ? matchR.name : nm;
                    used.add(key);
                    picked.push(finalName);
                });
                return picked;
            });
            renderEndgameTools(gameId, target);
        });
    }
    const clearBtn = target.querySelector(`#egt-clear-draft-${gameId}`);
    if (clearBtn) {
        clearBtn.addEventListener("click", () => {
            st.draft = Array.from({ length: st.sidesCount }, () => []);
            renderEndgameTools(gameId, target);
        });
    }

    // Bindings Simulador AV (HSR)
    if (gameId === "hsr") {
        target.querySelectorAll(".egt-av-row").forEach(row => {
            const idx = parseInt(row.getAttribute("data-av-idx"), 10);
            const slot = st.avSlots[idx];
            if (!slot) return;
            row.querySelectorAll("[data-av-field]").forEach(inp => {
                inp.addEventListener("change", () => {
                    const field = inp.getAttribute("data-av-field");
                    if (field === "vonwacq" || field === "eagle_4pc") {
                        slot[field] = Boolean(inp.checked);
                    } else if (field === "name") {
                        slot.name = inp.value;
                        const rc = roster.find(r => r.name === inp.value);
                        if (rc) {
                            const spd = _egtReadStat(rc, ["vel", "spd", "speed"]);
                            slot.base_spd = spd > 0 ? Number(spd.toFixed(1)) : 134.0;
                            slot.icon_url = _egtProxy(rc.icon || "", 64);
                            renderEndgameTools(gameId, target);
                        }
                    } else {
                        slot[field] = Number(inp.value || 0);
                    }
                });
            });
        });
        target.querySelectorAll("[data-av-import]").forEach(btn => {
            btn.addEventListener("click", () => {
                const sIdx = parseInt(btn.getAttribute("data-av-import"), 10);
                const sideNames = st.draft[sIdx] || [];
                if (!sideNames.length) return;
                st.avSlots = sideNames.slice(0, 4).map(nm => {
                    const rc = roster.find(r => r.name === nm);
                    const spd = rc ? _egtReadStat(rc, ["vel", "spd", "speed"]) : 134.0;
                    return {
                        name: nm,
                        icon_url: rc ? _egtProxy(rc.icon || "", 64) : "",
                        base_spd: spd > 0 ? Number(spd.toFixed(1)) : 134.0,
                        vonwacq: false,
                        eagle_4pc: false,
                        ddd_level: 0,
                        spd_buff_pct: 0,
                        spd_buff_flat: 0,
                        ult_every: 3,
                    };
                });
                window.simulateEndgameAv("hsr");
            });
        });
        const cycSel = target.querySelector(`#egt-av-cycles-${gameId}`);
        if (cycSel) {
            cycSel.addEventListener("change", () => {
                st.avCycles = parseInt(cycSel.value, 10);
                window.simulateEndgameAv("hsr");
            });
        }
        const runBtn = target.querySelector(`#egt-run-av-${gameId}`);
        if (runBtn) {
            runBtn.addEventListener("click", () => window.simulateEndgameAv("hsr"));
        }
    }
};

// ==========================================================================
// Módulo: endgame_tools.js
// Cabeça de Droid - Vanilla ES6 Module (v1.0)
// Montar times: lados, times do guia, roster livre e simulador de AV do lado (HSR)
// ==========================================================================

window._endgameToolsState = {
    hsr: { modeId: "", sidesCount: 2, draft: [[], [], []], activeSide: 0, search: "", avOpen: false, avSide: 0, avSource: "", avCycles: 1, avSlots: [], avResult: null },
    genshin: { modeId: "", sidesCount: 2, draft: [[], [], []], activeSide: 0, search: "", avOpen: false, avSide: 0, avSource: "", avCycles: 1, avSlots: [], avResult: null },
    zzz: { modeId: "", sidesCount: 2, draft: [[], [], []], activeSide: 0, search: "", avOpen: false, avSide: 0, avSource: "", avCycles: 1, avSlots: [], avResult: null },
};

const _AV_LANE_COLORS = ["#F5B82E", "#38D6FF", "#34D399", "#F472B6"];

function _egtEn() {
    return Boolean(window.isEn);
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

function _egtBuildAvTimelineSvg(result, en) {
    if (!result || !Array.isArray(result.timeline) || !result.timeline.length) {
        return `<div class="ega-empty-mini">${en ? "Simulating…" : "Simulando…"}</div>`;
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
            <text x="${((x1 + x2) / 2).toFixed(1)}" y="20" text-anchor="middle" fill="#CBD5E1" font-size="11.5" font-weight="700">${escapeHtml(lbl)}</text>
        `;
    }).join("");

    const lanesSvg = actors.map((a, idx) => {
        const cy = padT + idx * laneH + laneH / 2;
        const col = _AV_LANE_COLORS[idx % _AV_LANE_COLORS.length];
        const nm = typeof window.formatCharacterName === "function" ? window.formatCharacterName(a.actor) : a.actor;
        return `
            <line x1="${padL}" y1="${cy}" x2="${W - padR}" y2="${cy}" stroke="#242832" stroke-width="1.5" />
            <text x="${padL - 10}" y="${cy + 4}" text-anchor="end" fill="${col}" font-size="11.5" font-weight="800">${escapeHtml(nm.slice(0, 14))}</text>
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
        const tip = escapeHtml(`${ev.actor} · #${ev.action_index} @ ${ev.av_timestamp} AV (${en ? "Cycle" : "Ciclo"} ${ev.cycle_number}${ev.advance_tags?.length ? " • " + ev.advance_tags.join(", ") : ""})`);
        return `
            <g class="egt-av-node">
                <title>${tip}</title>
                <circle cx="${cx.toFixed(1)}" cy="${cy}" r="14.5" fill="#0D0E11" stroke="${ev.triggered_ult ? "#F5B82E" : col}" stroke-width="${ev.triggered_ult ? "3" : "2"}" />
                ${imgUrl
                    ? `<image href="${escapeHtml(imgUrl)}" x="${(cx - 13).toFixed(1)}" y="${(cy - 13).toFixed(1)}" width="26" height="26" clip-path="url(#av-clip-${i})" preserveAspectRatio="xMidYMid slice" />`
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

const _egtSuggestions = { hsr: null, genshin: null, zzz: null };

function _egtName(name) {
    return typeof window.formatCharacterName === "function" ? window.formatCharacterName(name) : name;
}

function _egtRoster(gameId) {
    return (window.globalRoster && window.globalRoster[gameId]) || [];
}

/** O guia pode usar o nome em inglês; o ícone é o mesmo do roster. */
function _egtFindRoster(gameId, member) {
    const name = String(member?.name || "").toLowerCase();
    const roster = _egtRoster(gameId);
    return roster.find(c => String(c.name || "").toLowerCase() === name)
        || (member?.icon ? roster.find(c => c.icon === member.icon) : null) || null;
}

/** Modos do ciclo: os salvos (com times) completados pelo calendário de resets. */
function _egtModes(gameId) {
    const cached = (window.cachedEndgameData && window.cachedEndgameData[gameId]) || {};
    const saved = cached.modes || [];
    const extra = (cached.reset_schedules || []).filter(s => !saved.some(m => m.id === s.id));
    return [...saved, ...extra].filter(m => m && m.id);
}

const _egtDraftPrefix = (gameId, modeId) => `eg_draft_${gameId}_${modeId}_`;
const _egtDraftKey = (gameId, mode) => _egtDraftPrefix(gameId, mode.id) + (String(mode.reset_at || "").slice(0, 10) || "atual");

function _egtLoadDraft(gameId, mode) {
    const st = window._endgameToolsState[gameId];
    let saved = null;
    try { saved = JSON.parse(localStorage.getItem(_egtDraftKey(gameId, mode)) || "null"); } catch (_) { /* rascunho ilegível: começa vazio */ }
    st.modeId = mode.id;
    st.sidesCount = [2, 3].includes(saved?.sidesCount) ? saved.sidesCount : ((mode.teams || []).length === 3 ? 3 : 2);
    st.draft = Array.from({ length: 3 }, (_, i) => (Array.isArray(saved?.draft?.[i]) ? saved.draft[i].filter(n => typeof n === "string") : []));
    st.activeSide = _egtNextOpenSide(gameId, 0);
    st.avOpen = false;
    st.avSource = "";
}

/** Um rascunho por jogo e modo: o do ciclo anterior sai quando o novo é salvo. */
function _egtSaveDraft(gameId) {
    const st = window._endgameToolsState[gameId];
    const mode = _egtModes(gameId).find(m => m.id === st.modeId);
    if (!mode) return;
    try {
        const key = _egtDraftKey(gameId, mode);
        Object.keys(localStorage)
            .filter(k => k.startsWith(_egtDraftPrefix(gameId, mode.id)) && k !== key)
            .forEach(k => localStorage.removeItem(k));
        localStorage.setItem(key, JSON.stringify({ sidesCount: st.sidesCount, draft: st.draft }));
    } catch (_) { /* sem armazenamento local: o rascunho vale só para esta sessão */ }
}

function _egtNextOpenSide(gameId, from) {
    const st = window._endgameToolsState[gameId];
    const max = _egtMaxPerSide(gameId);
    for (let i = 0; i < st.sidesCount; i++) {
        const side = (from + i) % st.sidesCount;
        if ((st.draft[side] || []).length < max) return side;
    }
    return Math.min(from, st.sidesCount - 1);
}

function _egtAllocated(gameId) {
    const st = window._endgameToolsState[gameId];
    const map = {};
    st.draft.slice(0, st.sidesCount).forEach((names, side) => names.forEach(n => { map[String(n).toLowerCase()] = side; }));
    return map;
}

/** Quem entra no lado ativo: membros livres e, no lugar dos que faltam, o primeiro substituto livre. */
function _egtResolveTeam(gameId, team) {
    const st = window._endgameToolsState[gameId];
    const allocated = _egtAllocated(gameId);
    const taken = (name) => allocated[String(name).toLowerCase()] !== undefined && allocated[String(name).toLowerCase()] !== st.activeSide;
    const names = [];
    const members = (team.members || []).map(m => {
        const own = m.is_owned ? _egtFindRoster(gameId, m) : null;
        const free = own && !taken(own.name) && !names.includes(own.name);
        const pick = free ? own : (m.substitutes || []).map(s => _egtFindRoster(gameId, s)).find(c => c && !taken(c.name) && !names.includes(c.name));
        if (pick) names.push(pick.name);
        return { member: m, pick: pick || null, isSub: Boolean(pick) && pick !== own, usedBy: own && !free ? allocated[String(own.name).toLowerCase()] : null };
    });
    return { names: names.slice(0, _egtMaxPerSide(gameId)), members };
}

async function _egtFetchSuggestions(gameId) {
    const lang = _egtEn() ? "en" : "pt";
    if (_egtSuggestions[gameId]?.lang === lang) return;
    _egtSuggestions[gameId] = { lang, data: null, error: false };
    try {
        const res = await fetch(`/api/endgame/team-match/${gameId}?min_match=0&lang=${lang}`);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        _egtSuggestions[gameId] = { lang, data: await res.json(), error: false };
    } catch (err) {
        console.error(`Erro ao buscar times do guia (${gameId}):`, err);
        _egtSuggestions[gameId] = { lang, data: null, error: true };
    }
    window.renderEndgameTools(gameId);
}

const _egtModeKey = (name) => String(window.formatEndgameModeName?.(name) || name || "").replace(/\s*\(.*?\)/g, "").trim().toLowerCase();

function _egtSuggestionsHtml(gameId, mode, en) {
    const state = _egtSuggestions[gameId];
    if (state?.error) {
        return `<div class="ega-empty-mini">${en ? "Could not load guide teams." : "Não deu para carregar os times do guia."} <button type="button" class="ega-mini-chip" data-egt-retry>${window.t("btn_try_again")}</button></div>`;
    }
    if (!state?.data) return Array(4).fill('<div class="skeleton-box egt-sug-sk"></div>').join("");
    const st = window._endgameToolsState[gameId];
    const wanted = _egtModeKey(mode?.name);
    const rows = (state.data.teams || []).map((team, idx) => ({ team, idx, own: _egtModeKey(team.mode) === wanted, ..._egtResolveTeam(gameId, team) }))
        .sort((a, b) => Number(b.own) - Number(a.own) || b.names.length - a.names.length || b.team.match_percentage - a.team.match_percentage);
    if (!rows.length) return `<div class="ega-empty-mini">${en ? "No guide teams for this game yet." : "Ainda não há times do guia para este jogo."}</div>`;
    const fb = _egtFb(gameId);
    return rows.map(({ team, idx, own, names, members }) => {
        const pct = Math.round(Number(team.match_percentage) || 0);
        const missing = members.filter(m => !m.pick).length;
        const conflict = members.find(m => m.usedBy !== null);
        const note = missing
            ? `${en ? "missing" : "falta"}${!en && missing > 1 ? "m" : ""} ${missing}`
            : (conflict ? `${_egtName(conflict.pick.name)} ${en ? "in for" : "no lugar de"} ${_egtName(conflict.member.name)}` : "");
        const faces = members.map(({ member, pick, isSub }) => {
            const src = _egtProxy(pick?.icon || member.icon || "", 64) || fb;
            const tip = pick ? (isSub ? `${_egtName(pick.name)} (${en ? "for" : "por"} ${_egtName(member.name)})` : _egtName(pick.name)) : `${_egtName(member.name)} · ${en ? "not owned" : "não possui"}`;
            return `<img class="${pick ? (isSub ? "is-sub" : "") : "is-missing"}" src="${escapeHtml(src)}" alt="${escapeHtml(tip)}" title="${escapeHtml(tip)}" width="32" height="32" loading="lazy" decoding="async" onerror="this.onerror=null; this.src='${fb}';">`;
        }).join("");
        const meta = [own ? "" : window.formatEndgameModeName?.(team.mode), team.avg_performance, team.usage_rate ? `${en ? "use" : "uso"} ${team.usage_rate}` : ""].filter(Boolean).join(" · ");
        return `<button type="button" class="egt-sug" data-egt-sug="${idx}" ${names.length ? "" : "disabled"} title="${escapeHtml(team.synergy_notes || "")}">
            <span class="egt-sug-pct ${pct === 100 ? "is-ready" : ""}">${pct}%</span>
            <span class="egt-sug-body"><strong>${escapeHtml(team.team_name)}</strong><small>${escapeHtml(meta)}</small>${note ? `<small class="egt-sug-note">${escapeHtml(note)}</small>` : ""}</span>
            <span class="egt-sug-faces">${faces}</span>
            <span class="egt-sug-use">${en ? "Side" : "Lado"} ${st.activeSide + 1} <i class="fa-solid fa-arrow-left" aria-hidden="true"></i></span>
        </button>`;
    }).join("");
}

function _egtPairingHtml(gameId, en) {
    const rp = _egtSuggestions[gameId]?.data?.recommended_pairing;
    if (!rp || !rp.conflict_free) return "";
    return `<button type="button" class="egt-pair" data-egt-pair>
        <span>${en ? "Conflict-free pair" : "Par sem conflito"}</span><strong>${escapeHtml(rp.side_1_name)}</strong><i>+</i><strong>${escapeHtml(rp.side_2_name)}</strong>
    </button>`;
}

function _egtSideHtml(gameId, side, en) {
    const st = window._endgameToolsState[gameId];
    const roster = _egtRoster(gameId);
    const max = _egtMaxPerSide(gameId);
    const fb = _egtFb(gameId);
    const names = st.draft[side] || [];
    const chars = names.map(n => roster.find(r => r.name === n) || { name: n });
    const cost = chars.reduce((acc, c) => acc + _egtFindCharCost(gameId, c), 0);
    const scores = chars.map(c => Number(c.overall_score || 0)).filter(v => v > 0);
    const avg = scores.length ? scores.reduce((a, b) => a + b, 0) / scores.length : 0;
    const grade = _egtGradeFromScore(avg);
    const alerts = _egtSideAlerts(gameId, chars, en);
    const slots = Array.from({ length: max }, (_, i) => {
        const c = chars[i];
        if (!c) return `<div class="egt-draft-slot empty" aria-hidden="true">+</div>`;
        const nm = _egtName(c.name);
        return `<button type="button" class="egt-draft-slot filled" data-remove-side="${side}" data-remove-name="${escapeHtml(c.name)}" title="${en ? "Remove" : "Remover"} ${escapeHtml(nm)}">
            <img src="${escapeHtml(_egtProxy(c.icon || "", 120) || fb)}" alt="" width="64" height="64" loading="lazy" decoding="async" onerror="this.onerror=null; this.src='${fb}';">
            <span class="egt-slot-name">${escapeHtml(nm)}</span>
            ${c.overall_grade && c.overall_grade !== "N/A" ? `<span class="egt-slot-rv">${escapeHtml(c.overall_grade)}</span>` : ""}
            <span class="egt-slot-remove" aria-hidden="true">×</span>
        </button>`;
    }).join("");
    const badges = chars.length
        ? `<span class="egt-side-cost">${cost}-cost</span>${avg ? `<span class="egt-side-rv">${grade} · ${avg.toFixed(0)}%</span>` : ""}`
        : "";
    const foot = [
        ...alerts.map(a => `<span class="egt-alert-chip">${escapeHtml(a)}</span>`),
        chars.length === max && !alerts.length ? `<span class="egt-ok-tag">${en ? "Breakpoints ok" : "Breakpoints ok"}</span>` : "",
        gameId === "hsr" && chars.length ? `<button type="button" class="ega-mini-chip egt-av-open" data-av-side="${side}">${en ? "Simulate AV" : "Simular AV"}</button>` : ""
    ].join("");
    return `<article class="egt-side-card ${st.activeSide === side ? "is-active" : ""}" data-select-side="${side}">
        <header class="egt-side-head">
            <button type="button" class="egt-side-idx" aria-pressed="${st.activeSide === side}">${en ? "Side" : "Lado"} ${side + 1}</button>
            <span class="egt-side-count">${chars.length}/${max}</span>${badges}
        </header>
        <div class="egt-slots-grid slots-${max}">${slots}</div>
        ${foot ? `<footer class="egt-side-foot">${foot}</footer>` : ""}
    </article>`;
}

function _egtAvPanelHtml(gameId, en) {
    const st = window._endgameToolsState[gameId];
    const roster = _egtRoster(gameId);
    const controls = (st.avSlots || []).map((s, idx) => `
        <div class="egt-av-row" data-av-idx="${idx}">
            <div class="egt-av-actor">
                <span class="egt-av-dot" style="background:${_AV_LANE_COLORS[idx % _AV_LANE_COLORS.length]}"></span>
                <strong>${escapeHtml(_egtName(s.name))}</strong>
            </div>
            <label class="egt-av-field"><span>${en ? "SPD" : "VEL"}</span><input type="number" step="0.1" min="50" max="400" value="${escapeHtml(s.base_spd)}" data-av-field="base_spd" /></label>
            <label class="egt-av-field"><span>+%</span><input type="number" step="1" min="-50" max="200" value="${s.spd_buff_pct}" data-av-field="spd_buff_pct" /></label>
            <label class="egt-av-field"><span>+Flat</span><input type="number" step="1" min="-50" max="200" value="${escapeHtml(s.spd_buff_flat)}" data-av-field="spd_buff_flat" /></label>
            <label class="egt-av-toggle"><input type="checkbox" ${s.vonwacq ? "checked" : ""} data-av-field="vonwacq" /><span>Vonwacq</span></label>
            <label class="egt-av-toggle"><input type="checkbox" ${s.eagle_4pc ? "checked" : ""} data-av-field="eagle_4pc" /><span>${en ? "Eagle 4pc" : "Águia 4p"}</span></label>
            <label class="egt-av-field"><span>DDD</span>
                <select data-av-field="ddd_level">
                    ${[0, 1, 2, 3, 4, 5].map(lv => `<option value="${lv}" ${Number(s.ddd_level) === lv ? "selected" : ""}>${lv === 0 ? "Off" : `S${lv}`}</option>`).join("")}
                </select>
            </label>
        </div>
    `).join("");
    const summary = (st.avResult?.characters || []).map((c, idx) => `
        <div class="egt-bp-card">
            <span class="egt-av-dot" style="background:${_AV_LANE_COLORS[idx % _AV_LANE_COLORS.length]}"></span>
            <strong>${escapeHtml(_egtName(c.actor))}</strong>
            <span>${c.effective_spd} ${en ? "SPD" : "VEL"} · ${c.base_av} AV</span>
            <span>C0 <b>${c.actions_cycle_0}</b> · C1 <b>${c.actions_cycle_1}</b>${st.avCycles >= 2 ? ` · C2 <b>${c.actions_cycle_2}</b>` : ""}</span>
            <span class="egt-bp-alert ${c.needed_spd_delta !== null && c.needed_spd_delta <= 8 ? "is-close" : ""}">${escapeHtml(c.breakpoint_alert)}</span>
        </div>
    `).join("");
    return `<section class="egt-av-panel" aria-label="Action Value">
        <header class="egt-av-head">
            <h3>AV · ${en ? "Side" : "Lado"} ${st.avSide + 1}</h3>
            <div class="egt-av-actions">
                ${[0, 1, 2].map(n => `<button type="button" class="ega-mini-chip ${st.avCycles === n ? "active" : ""}" data-av-cycles="${n}">${n === 0 ? (en ? "Cycle 0" : "Ciclo 0") : (en ? `Cycles 0–${n}` : `Ciclos 0–${n}`)}</button>`).join("")}
                <button type="button" class="ega-mini-chip" data-av-close>${en ? "Close" : "Fechar"}</button>
            </div>
        </header>
        <div class="egt-av-timeline-wrap">${_egtBuildAvTimelineSvg(st.avResult, en)}</div>
        ${summary ? `<div class="egt-bp-grid">${summary}</div>` : ""}
        <div class="egt-av-controls">${controls}</div>
    </section>`;
}

/** Copia as VEL do lado para o simulador; ajustes manuais valem enquanto o lado não muda. */
function _egtOpenAv(gameId, side) {
    const st = window._endgameToolsState[gameId];
    const names = (st.draft[side] || []).slice(0, 4);
    const source = `${side}:${names.join("|")}`;
    st.avOpen = names.length > 0;
    st.avSide = side;
    if (!st.avOpen || st.avSource === source) return;
    st.avSource = source;
    st.avResult = null;
    st.avSlots = names.map(nm => {
        const c = _egtRoster(gameId).find(r => r.name === nm);
        const spd = c ? _egtReadStat(c, ["vel", "spd", "speed"]) : 0;
        return {
            name: nm, icon_url: _egtProxy(c?.icon || "", 64), base_spd: spd > 0 ? Number(spd.toFixed(1)) : 134.0,
            vonwacq: false, eagle_4pc: false, ddd_level: 0, spd_buff_pct: 0, spd_buff_flat: 0, ult_every: 3
        };
    });
    window.simulateEndgameAv(gameId);
}

window.renderEndgameTools = function(gameId, targetEl) {
    const target = targetEl || document.getElementById(`endgame-tools-root-${gameId}`);
    if (!target) return;
    const en = _egtEn();
    const st = window._endgameToolsState[gameId];
    const modes = _egtModes(gameId);
    const mode = modes.find(m => m.id === st.modeId)
        || modes[Math.min(window.activeEndgameModeIdx?.[gameId] || 0, Math.max(0, modes.length - 1))]
        || { id: "livre", name: "" };
    if (st.modeId !== mode.id) _egtLoadDraft(gameId, mode);
    _egtFetchSuggestions(gameId);

    const render = () => window.renderEndgameTools(gameId, target);
    const commit = () => {
        _egtSaveDraft(gameId);
        if (st.avOpen) _egtOpenAv(gameId, st.avSide);
        render();
    };
    const max = _egtMaxPerSide(gameId);
    const allocated = _egtAllocated(gameId);
    const fb = _egtFb(gameId);
    const q = String(st.search || "").toLowerCase().trim();
    const roster = _egtRoster(gameId)
        .filter(c => !q || `${c.name || ""} ${_egtName(c.name || "")} ${c.element || ""}`.toLowerCase().includes(q))
        .sort((a, b) => (b.overall_score ?? 0) - (a.overall_score ?? 0));
    const freeCount = _egtRoster(gameId).length - Object.keys(allocated).length;
    const picker = roster.map(c => {
        const side = allocated[String(c.name || "").toLowerCase()];
        const locked = side !== undefined;
        return `<button type="button" class="egt-pick-card ${locked ? "is-locked" : ""}" data-pick-name="${escapeHtml(c.name)}" ${locked ? "disabled" : ""} title="${escapeHtml(_egtName(c.name))}">
            <img src="${escapeHtml(_egtProxy(c.icon || "", 80) || fb)}" alt="" width="44" height="44" loading="lazy" decoding="async" onerror="this.onerror=null; this.src='${fb}';">
            <span class="egt-pick-name">${escapeHtml(_egtName(c.name))}</span>
            ${locked ? `<span class="egt-lock-tag">${en ? "Side" : "Lado"} ${side + 1}</span>` : ""}
        </button>`;
    }).join("") || `<div class="ega-empty-mini">${q ? (en ? "Nobody matches this search." : "Ninguém bate com essa busca.") : (en ? "Sync your roster to pick characters." : "Sincronize o roster para escolher personagens.")}</div>`;
    const hasTeams = (mode.teams || []).length > 0;
    const hasDraft = st.draft.some(d => d.length);

    target.innerHTML = `
        <div class="egt-builder">
            <div class="egt-bar">
                <div class="egt-bar-group">${modes.map(m => `<button type="button" class="ega-filter-chip ${m.id === mode.id ? "active" : ""}" data-egt-mode="${escapeHtml(m.id)}">${escapeHtml(window.formatEndgameModeName?.(m.name) || m.name)}</button>`).join("")}</div>
                <div class="egt-bar-group">
                    ${[2, 3].map(n => `<button type="button" class="ega-mini-chip ${st.sidesCount === n ? "active" : ""}" data-sides-cnt="${n}">${n} ${en ? "sides" : "lados"}</button>`).join("")}
                    ${hasTeams ? `<button type="button" class="ega-mini-chip" data-egt-import>${en ? "Copy cycle teams" : "Copiar times do ciclo"}</button>` : ""}
                    ${hasDraft ? `<button type="button" class="ega-mini-chip" data-egt-clear>${en ? "Clear" : "Limpar"}</button>` : ""}
                </div>
            </div>
            <div class="egt-sides">
                ${Array.from({ length: st.sidesCount }, (_, i) => _egtSideHtml(gameId, i, en)).join("")}
                ${st.avOpen && gameId === "hsr" ? _egtAvPanelHtml(gameId, en) : ""}
            </div>
            <div class="egt-side-panel">
                <h3>${en ? `Guide teams for Side ${st.activeSide + 1}` : `Times do guia para o Lado ${st.activeSide + 1}`}</h3>
                ${_egtPairingHtml(gameId, en)}
                <div class="egt-sug-list">${_egtSuggestionsHtml(gameId, mode, en)}</div>
                <div class="egt-picker-bar">
                    <h3>${en ? `Free roster (${freeCount})` : `Roster livre (${freeCount})`}</h3>
                    <input type="search" class="egt-search-input" id="egt-search-${gameId}" aria-label="${en ? "Filter roster" : "Filtrar roster"}" placeholder="${en ? "Name or element" : "Nome ou elemento"}" value="${escapeHtml(st.search)}" />
                </div>
                <div class="egt-picker-grid">${picker}</div>
            </div>
        </div>
    `;

    const on = (selector, handler, type = "click") => target.querySelectorAll(selector).forEach(el => el.addEventListener(type, (e) => handler(el, e)));
    on("[data-egt-mode]", el => {
        const next = modes.find(m => m.id === el.dataset.egtMode);
        if (next && next.id !== st.modeId) { _egtLoadDraft(gameId, next); render(); }
    });
    on("[data-sides-cnt]", el => {
        st.sidesCount = Number(el.dataset.sidesCnt);
        st.activeSide = _egtNextOpenSide(gameId, Math.min(st.activeSide, st.sidesCount - 1));
        if (st.avSide >= st.sidesCount) st.avOpen = false;
        commit();
    });
    on("[data-egt-retry]", () => { _egtSuggestions[gameId] = null; render(); });
    on("[data-egt-clear]", () => { st.draft = [[], [], []]; st.activeSide = 0; st.avOpen = false; commit(); });
    on("[data-select-side]", (el, e) => {
        if (e.target.closest("[data-remove-name], [data-av-side]")) return;
        st.activeSide = Number(el.dataset.selectSide);
        if (st.avOpen) _egtOpenAv(gameId, st.activeSide);
        render();
    });
    on("[data-remove-name]", el => {
        const side = Number(el.dataset.removeSide);
        st.draft[side] = st.draft[side].filter(x => x !== el.dataset.removeName);
        st.activeSide = side;
        commit();
    });
    on(".egt-pick-card:not([disabled])", el => {
        const side = st.draft[st.activeSide];
        if (side.length >= max) {
            window.showToast?.(en ? `Side ${st.activeSide + 1} is full.` : `Lado ${st.activeSide + 1} completo.`, "warning");
            return;
        }
        side.push(el.dataset.pickName);
        if (side.length === max) st.activeSide = _egtNextOpenSide(gameId, st.activeSide);
        commit();
    });
    on("[data-egt-sug]", el => {
        const team = _egtSuggestions[gameId].data.teams[Number(el.dataset.egtSug)];
        st.draft[st.activeSide] = _egtResolveTeam(gameId, team).names;
        st.activeSide = _egtNextOpenSide(gameId, st.activeSide);
        commit();
    });
    on("[data-egt-pair]", () => {
        const { teams, recommended_pairing: rp } = _egtSuggestions[gameId].data;
        st.draft = [[], [], []];
        [rp.side_1_team_id, rp.side_2_team_id].forEach((id, side) => {
            st.activeSide = side;
            const team = teams.find(x => x.team_id === id);
            if (team) st.draft[side] = _egtResolveTeam(gameId, team).names;
        });
        st.activeSide = _egtNextOpenSide(gameId, 0);
        commit();
    });
    on("[data-egt-import]", () => {
        const used = new Set();
        st.draft = Array.from({ length: 3 }, (_, i) => {
            if (i >= st.sidesCount) return [];
            return (mode.teams[i]?.characters || [])
                .filter(ch => ch.name && String(ch.element || "").toLowerCase() !== "bangboo")
                .map(ch => _egtFindRoster(gameId, ch)?.name || ch.name)
                .filter(nm => !used.has(nm) && used.add(nm))
                .slice(0, max);
        });
        st.activeSide = _egtNextOpenSide(gameId, 0);
        commit();
    });
    on("[data-av-side]", el => { st.activeSide = Number(el.dataset.avSide); _egtOpenAv(gameId, st.activeSide); render(); });
    on("[data-av-close]", () => { st.avOpen = false; render(); });
    on("[data-av-cycles]", el => { st.avCycles = Number(el.dataset.avCycles); window.simulateEndgameAv(gameId); });
    on("[data-av-field]", el => {
        const slot = st.avSlots[Number(el.closest("[data-av-idx]").dataset.avIdx)];
        if (!slot) return;
        slot[el.dataset.avField] = el.type === "checkbox" ? el.checked : Number(el.value || 0);
        window.simulateEndgameAv(gameId);
    }, "change");
    on(`#egt-search-${gameId}`, el => {
        st.search = el.value;
        render();
        const again = target.querySelector(`#egt-search-${gameId}`);
        again?.focus();
        again?.setSelectionRange(again.value.length, again.value.length);
    }, "input");
};

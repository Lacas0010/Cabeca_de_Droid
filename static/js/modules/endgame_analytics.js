// ==========================================================================
// Módulo: endgame_analytics.js
// Cabeça de Droid - Vanilla ES6 Module (v1.0)
// Analytics de Endgame: Histórico & Diff, Curva SVG Offline, MVPs, Núcleos,
// Banco de Reservas e Mapa de Chefes
// ==========================================================================

window._endgameAnalyticsState = {
    hsr: { modeId: "all", metric: "auto", data: null },
    genshin: { modeId: "all", metric: "auto", data: null },
    zzz: { modeId: "all", metric: "auto", data: null },
};

const _egaAbortCtrls = { hsr: null, genshin: null, zzz: null };
const _egaReqSeq = { hsr: 0, genshin: 0, zzz: 0 };

function _egaEn() {
    return Boolean(window.isEn);
}

function _egaFallbackIcon(gameId) {
    return `/assets/${gameId || "hsr"}_icon.png`;
}

function _egaProxy(url, w = 80) {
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

function _egaGradeClass(grade) {
    const g = String(grade || "").toUpperCase().trim();
    if (g === "SSS" || g === "SS") return "is-top";
    if (g === "S") return "is-s";
    if (g === "A") return "is-a";
    if (g === "B") return "is-b";
    if (g === "C" || g === "D") return "is-low";
    return "is-na";
}

function _egaModeLabel(modeId, en) {
    const m = String(modeId || "").toLowerCase();
    const mapPt = {
        all: "Todos os Modos",
        moc: "MoC",
        pure_fiction: "Ficção Pura",
        apocalyptic_shadow: "Sombra Apocalíptica",
        spiral_abyss: "Abismo Espiral",
        imaginarium_theater: "Teatro Imaginário",
        shiyu_defense: "Defesa Shiyu",
        deadly_assault: "Assalto Mortal",
    };
    const mapEn = {
        all: "All Modes",
        moc: "MoC",
        pure_fiction: "Pure Fiction",
        apocalyptic_shadow: "Apocalyptic Shadow",
        spiral_abyss: "Spiral Abyss",
        imaginarium_theater: "Imaginarium Theater",
        shiyu_defense: "Shiyu Defense",
        deadly_assault: "Deadly Assault",
    };
    return (en ? mapEn : mapPt)[m] || modeId;
}

function _egaGameModes(gameId) {
    if (gameId === "hsr") return ["all", "moc", "pure_fiction", "apocalyptic_shadow"];
    if (gameId === "genshin") return ["all", "spiral_abyss", "imaginarium_theater"];
    return ["all", "shiyu_defense", "deadly_assault"];
}

function _egaGetTip() {
    let tip = document.getElementById("eg-floating-tooltip");
    if (!tip) {
        tip = document.createElement("div");
        tip.id = "eg-floating-tooltip";
        tip.className = "eg-floating-tooltip";
        tip.style.display = "none";
        document.body.appendChild(tip);
    }
    return tip;
}

function _egaShowTip(evt, html) {
    const tip = _egaGetTip();
    tip.innerHTML = html;
    tip.style.display = "block";
    const pad = 12;
    const tw = tip.offsetWidth || 220;
    const th = tip.offsetHeight || 72;
    let x = evt.clientX + pad;
    let y = evt.clientY + pad;
    if (x + tw + 8 > window.innerWidth) x = Math.max(8, evt.clientX - tw - pad);
    if (y + th + 8 > window.innerHeight) y = Math.max(8, evt.clientY - th - pad);
    tip.style.left = `${x}px`;
    tip.style.top = `${y}px`;
}

function _egaHideTip() {
    const tip = document.getElementById("eg-floating-tooltip");
    if (tip) tip.style.display = "none";
}

function _egaInspectChar(gameId, charName) {
    if (!charName || typeof window.inspectCharacter !== "function") return;
    const roster = (window.globalRoster && window.globalRoster[gameId]) || [];
    const found = roster.find(c => (c.name || "").toLowerCase() === String(charName).toLowerCase());
    if (found) {
        window.inspectCharacter(gameId, found);
    } else {
        window.inspectCharacter(gameId, {
            name: charName,
            level: gameId === "genshin" ? 90 : (gameId === "hsr" ? 80 : 60),
            rarity: 5,
            element: "physical",
            icon: _egaFallbackIcon(gameId),
            rank_str: gameId === "genshin" ? "C0" : (gameId === "hsr" ? "E0" : "M0"),
        });
    }
}

window.abortEndgameAnalyticsRequests = function(gameId) {
    const list = gameId ? [gameId] : ["hsr", "genshin", "zzz"];
    list.forEach(g => {
        if (_egaAbortCtrls[g]) {
            _egaAbortCtrls[g].abort();
            _egaAbortCtrls[g] = null;
        }
    });
};

window.loadEndgameAnalytics = async function(gameId, opts = {}) {
    const target = document.getElementById(`endgame-analytics-root-${gameId}`);
    if (!target) return;

    const st = window._endgameAnalyticsState[gameId] || { modeId: "all", metric: "auto", data: null };
    if (opts.modeId) st.modeId = opts.modeId;
    if (opts.metric) st.metric = opts.metric;
    window._endgameAnalyticsState[gameId] = st;

    const en = _egaEn();
    if (_egaAbortCtrls[gameId]) _egaAbortCtrls[gameId].abort();
    const ctrl = new AbortController();
    _egaAbortCtrls[gameId] = ctrl;
    const reqId = ++_egaReqSeq[gameId];

    target.innerHTML = `
        <div class="endgame-loading-spinner">
            <i class="fa-solid fa-spinner fa-spin"></i>
            ${en ? "Loading cycle analytics..." : "Carregando telemetria dos ciclos..."}
        </div>
    `;

    try {
        const qs = new URLSearchParams({
            mode_id: st.modeId || "all",
            limit: "30",
            offset: "0",
            lang: en ? "en" : "pt",
        });
        const res = await fetch(`/api/endgame/${encodeURIComponent(gameId)}/analytics?${qs.toString()}`, {
            signal: ctrl.signal,
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = await res.json();
        if (reqId !== _egaReqSeq[gameId]) return;
        st.data = data;
        renderEndgameAnalytics(gameId, data, target);
    } catch (err) {
        if (err && err.name === "AbortError") return;
        if (reqId !== _egaReqSeq[gameId]) return;
        console.error(`[ENDGAME-ANALYTICS] Falha (${gameId}):`, err);
        target.innerHTML = `
            <div class="endgame-empty-state">
                <i class="fa-solid fa-triangle-exclamation" style="color: #f87171;"></i>
                <p>${en ? "Failed to load endgame analytics." : "Falha ao carregar analytics de endgame."}</p>
                <span>${escapeHtml(err?.message || "")}</span>
            </div>
        `;
    }
};

function _pickCycleMetric(timeline, preferred) {
    if (!Array.isArray(timeline) || !timeline.length) return "stars";
    const hasCycles = timeline.some(p => p.cycles !== null && p.cycles !== undefined);
    const hasScore = timeline.some(p => p.score !== null && p.score !== undefined);
    const hasAv = timeline.some(p => p.av !== null && p.av !== undefined);
    if (preferred === "cycles" && hasCycles) return "cycles";
    if (preferred === "score" && hasScore) return "score";
    if (preferred === "av" && hasAv) return "av";
    if (preferred === "stars") return "stars";
    if (hasCycles) return "cycles";
    if (hasScore) return "score";
    if (hasAv) return "av";
    return "stars";
}

const _egaMetricUnit = (metric, en) => ({ cycles: en ? "cycles" : "ciclos", av: "AV", stars: "★", score: "pts" }[metric] || "");
const _egaMetricText = (v, metric) => (metric === "score" ? Number(v).toLocaleString(window.isEn ? "en-US" : "pt-BR") : String(v));

/** Menos de 4 ciclos (ou modos misturados) não formam curva: uma linha por modo, "11 → 9 ciclos". */
function _cycleSummaryLine(points, metric, en) {
    const byMode = new Map();
    points.forEach(p => byMode.set(p.mode_id, [...(byMode.get(p.mode_id) || []), p]));
    return `<div class="ega-cycle-line">${[...byMode].map(([modeId, list]) => {
        const last = list.slice(-6);
        const values = last.map((p, i) => `<${i === last.length - 1 ? "b" : "span"} title="${escapeHtml(window.ChartFrame.date(p.start_time || p.synced_at))}">${_egaMetricText(p[metric], metric)}</${i === last.length - 1 ? "b" : "span"}>`).join(" → ");
        return `<span class="ega-cycle-item"><small>${escapeHtml(_egaModeLabel(modeId, en))}</small>${values} ${_egaMetricUnit(metric, en)}</span>`;
    }).join("")}</div>`;
}

function _paintCycleEvolution(host, timeline, metric, en) {
    const pts = (timeline || []).filter(p => p && p[metric] !== null && p[metric] !== undefined);
    if (!pts.length) {
        host.innerHTML = `<div class="ega-empty-mini">${en ? "Archive more cycles by syncing each season." : "Sincronize mais ciclos para gerar a curva temporal."}</div>`;
        return;
    }
    if (pts.length < 4 || new Set(pts.map(p => p.mode_id)).size > 1) {
        host.innerHTML = _cycleSummaryLine(pts, metric, en);
        return;
    }
    window.ChartFrame.draw(host, (W, H) => _buildCycleEvolutionSvg(pts, metric, en, W, H), () => _bindCycleDots(host));
}

function _buildCycleEvolutionSvg(pts, metric, en, W, H) {
    const padL = metric === "score" ? 58 : 34, padR = 58, padT = 16, padB = 28;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;
    const vals = pts.map(p => Number(p[metric]));
    const minRaw = Math.min(...vals);
    const maxRaw = Math.max(...vals);
    const spread = Math.max(1, maxRaw - minRaw);
    const yMin = metric === "cycles" || metric === "stars" ? 0 : Math.max(0, minRaw - spread * 0.15);
    const yMax = maxRaw + (maxRaw === minRaw ? Math.max(1, maxRaw * 0.2) : spread * 0.18);
    const xAt = (i) => padL + (i / (pts.length - 1)) * plotW;
    const yAt = (v) => padT + plotH - ((v - yMin) / Math.max(0.001, yMax - yMin)) * plotH;
    const grid = [0, 0.5, 1].map(frac => {
        const val = yMin + (yMax - yMin) * frac;
        const y = yAt(val).toFixed(1);
        return `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="#242832"/><text x="${padL - 8}" y="${Number(y) + 4}" text-anchor="end">${_egaMetricText(Math.round(val), metric)}</text>`;
    }).join("");
    const path = pts.map((p, i) => `${i ? "L" : "M"}${xAt(i).toFixed(1)},${yAt(vals[i]).toFixed(1)}`).join(" ");
    const labels = window.ChartFrame.ticks(pts.length, plotW).map(i =>
        `<text x="${xAt(i).toFixed(1)}" y="${H - 8}" text-anchor="middle">${escapeHtml(window.ChartFrame.date(pts[i].start_time || pts[i].synced_at))}</text>`).join("");
    const dots = pts.map((p, i) => {
        const tip = escapeHtml(JSON.stringify({
            title: `${_egaModeLabel(p.mode_id, en)} · ${window.formatEndgameStage?.(p.season_name) || p.season_name || ""}`,
            date: window.ChartFrame.date(p.start_time || p.synced_at),
            val: `${_egaMetricText(p[metric], metric)} ${_egaMetricUnit(metric, en)}`,
            cost: p.team_cost_avg !== null && p.team_cost_avg !== undefined ? `${p.team_cost_avg}-COST` : ""
        }));
        return `<circle class="ega-chart-dot" cx="${xAt(i).toFixed(1)}" cy="${yAt(vals[i]).toFixed(1)}" r="4.5" fill="#0D0E11" stroke="var(--game-accent)" stroke-width="2" data-tip="${tip}"/>`;
    }).join("");
    const last = pts.length - 1;
    return `<svg class="chart-svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="${en ? "Cycle evolution" : "Evolução por ciclo"}">
        ${grid}<path d="${path}" fill="none" stroke="var(--game-accent)" stroke-width="2" stroke-linejoin="round"/>${dots}${labels}
        <text class="chart-last" x="${(xAt(last) + 10).toFixed(1)}" y="${(yAt(vals[last]) + 4).toFixed(1)}">${_egaMetricText(vals[last], metric)}</text>
    </svg>`;
}

function _formatDiffChip(diff, en) {
    if (!diff || !diff.has_previous) {
        return `<span class="ega-diff-pill is-neutral">${en ? "1st archived cycle" : "1º ciclo arquivado"}</span>`;
    }
    const parts = [];
    if (diff.delta_cycles !== null && diff.delta_cycles !== undefined) {
        const d = Number(diff.delta_cycles);
        const cls = d < 0 ? "is-good" : (d > 0 ? "is-bad" : "is-neutral");
        const sign = d > 0 ? "+" : "";
        parts.push(`<span class="ega-diff-pill ${cls}">${sign}${d} ${en ? "cycles" : "ciclos"}</span>`);
    }
    if (diff.delta_score !== null && diff.delta_score !== undefined) {
        const d = Number(diff.delta_score);
        const cls = d > 0 ? "is-good" : (d < 0 ? "is-bad" : "is-neutral");
        const sign = d > 0 ? "+" : "";
        parts.push(`<span class="ega-diff-pill ${cls}">${sign}${d.toLocaleString("pt-BR")} pts</span>`);
    }
    if (diff.delta_av !== null && diff.delta_av !== undefined) {
        const d = Number(diff.delta_av);
        const cls = d < 0 ? "is-good" : (d > 0 ? "is-bad" : "is-neutral");
        const sign = d > 0 ? "+" : "";
        parts.push(`<span class="ega-diff-pill ${cls}">${sign}${d} AV</span>`);
    }
    if (diff.delta_stars !== null && diff.delta_stars !== undefined && diff.delta_stars !== 0) {
        const d = Number(diff.delta_stars);
        const cls = d > 0 ? "is-good" : "is-bad";
        const sign = d > 0 ? "+" : "";
        parts.push(`<span class="ega-diff-pill ${cls}">${sign}${d}★</span>`);
    }
    if (!parts.length) {
        parts.push(`<span class="ega-diff-pill is-neutral">${diff.teams_changed > 0 ? `${diff.teams_changed} ${en ? "teams changed" : "times alt."}` : (en ? "No delta" : "Sem delta")}</span>`);
    }
    return parts.join(" ");
}

function renderEndgameAnalytics(gameId, data, target) {
    const en = _egaEn();
    const st = window._endgameAnalyticsState[gameId] || { modeId: "all", metric: "auto" };
    const summary = data.summary || {};
    const timeline = Array.isArray(data.cycle_timeline) ? data.cycle_timeline : [];
    const activeMetric = _pickCycleMetric(timeline, st.metric);
    const fb = _egaFallbackIcon(gameId);

    const modePillsHtml = _egaGameModes(gameId).map(mid => `
        <button type="button" class="ega-filter-chip ${st.modeId === mid ? "active" : ""}" data-ega-mode="${mid}">
            ${escapeHtml(_egaModeLabel(mid, en))}
        </button>
    `).join("");

    const metricOpts = [
        { id: "cycles", lbl: en ? "Cycles" : "Ciclos" },
        { id: "score", lbl: en ? "Score" : "Pontos" },
        { id: "av", lbl: "AV" },
        { id: "stars", lbl: en ? "Stars" : "Estrelas" },
    ];
    const metricPillsHtml = metricOpts.map(o => `
        <button type="button" class="ega-mini-chip ${activeMetric === o.id ? "active" : ""}" data-ega-metric="${o.id}">
            ${o.lbl}
        </button>
    `).join("");

    const starStr = summary.current_max_stars > 0
        ? `${summary.current_stars}/${summary.current_max_stars}★`
        : `${summary.current_stars || 0}★`;
    const noResetStr = summary.no_reset_rate !== null && summary.no_reset_rate !== undefined
        ? `${summary.no_reset_rate}%`
        : "—";

    const mvpsHtml = (data.character_usage || []).length
        ? (data.character_usage || []).slice(0, 12).map((m, idx) => {
            const avatar = _egaProxy(m.icon_url, 80) || fb;
            const cName = typeof window.formatCharacterName === "function" ? window.formatCharacterName(m.name) : m.name;
            const perf = m.avg_cycles !== null && m.avg_cycles !== undefined
                ? `${m.avg_cycles} ${en ? "cyc" : "ciclos"}`
                : (m.avg_score !== null && m.avg_score !== undefined ? `${Math.round(m.avg_score).toLocaleString("pt-BR")} pts` : (m.avg_av ? `${m.avg_av} AV` : "—"));
            return `
                <button type="button" class="ega-mvp-card" data-inspect-char="${escapeHtml(m.name)}">
                    <span class="ega-mvp-rank">#${idx + 1}</span>
                    <img class="ega-mvp-avatar" src="${escapeHtml(avatar)}" alt="${escapeHtml(cName)}" width="44" height="44" loading="lazy" decoding="async" onerror="this.onerror=null; this.src='${fb}';" />
                    <div class="ega-mvp-body">
                        <div class="ega-mvp-top">
                            <span class="ega-mvp-name">${escapeHtml(cName)}</span>
                            <span class="ega-rv-badge ${_egaGradeClass(m.rv_grade)}">${escapeHtml(m.rv_grade || "N/A")}</span>
                        </div>
                        <div class="ega-usage-track">
                            <div class="ega-usage-fill" style="transform: scaleX(${Math.min(1, (Number(m.usage_rate_pct) || 0) / 100).toFixed(3)})"></div>
                        </div>
                        <div class="ega-mvp-meta">
                            <span>${m.usage_rate_pct}% (${m.appearances}×)</span>
                            <span>${escapeHtml(perf)}</span>
                        </div>
                    </div>
                </button>
            `;
        }).join("")
        : `<div class="ega-empty-mini">${en ? "No archived clears yet." : "Sem clears arquivados ainda."}</div>`;

    const coresHtml = (data.synergy_cores || []).length
        ? (data.synergy_cores || []).slice(0, 8).map(core => {
            const members = (core.members || []).map(cm => {
                const av = _egaProxy(cm.icon_url, 64) || fb;
                const nm = typeof window.formatCharacterName === "function" ? window.formatCharacterName(cm.name) : cm.name;
                return `<span class="ega-core-member" title="${escapeHtml(nm)}"><img src="${escapeHtml(av)}" alt="${escapeHtml(nm)}" width="30" height="30" loading="lazy" decoding="async" onerror="this.onerror=null; this.src='${fb}';" /></span>`;
            }).join("");
            const names = (core.members || []).map(cm => typeof window.formatCharacterName === "function" ? window.formatCharacterName(cm.name) : cm.name).join(" + ");
            const perf = core.avg_cycles !== null && core.avg_cycles !== undefined
                ? `${core.avg_cycles} ${en ? "cyc" : "ciclos"}`
                : (core.avg_score !== null && core.avg_score !== undefined ? `${Math.round(core.avg_score).toLocaleString("pt-BR")} pts` : "—");
            return `
                <div class="ega-core-card">
                    <div class="ega-core-avatars">${members}</div>
                    <div class="ega-core-info">
                        <span class="ega-core-names">${escapeHtml(names)}</span>
                        <span class="ega-core-meta">${core.size}-core · ${core.appearances}× · ${escapeHtml(perf)}</span>
                    </div>
                </div>
            `;
        }).join("")
        : `<div class="ega-empty-mini">${en ? "Repeated pairs/trios appear after 2+ clears." : "Duplas e trios aparecem após 2+ lados/ciclos salvos."}</div>`;

    const benchedHtml = (data.benched_report || []).length
        ? (data.benched_report || []).slice(0, 10).map(b => {
            const av = _egaProxy(b.icon_url, 64) || fb;
            const nm = typeof window.formatCharacterName === "function" ? window.formatCharacterName(b.name) : b.name;
            return `
                <button type="button" class="ega-bench-row" data-inspect-char="${escapeHtml(b.name)}">
                    <img src="${escapeHtml(av)}" alt="${escapeHtml(nm)}" width="34" height="34" loading="lazy" decoding="async" onerror="this.onerror=null; this.src='${fb}';" />
                    <div class="ega-bench-info">
                        <span class="ega-bench-name">${escapeHtml(nm)} ${b.rank_str ? `<small>${escapeHtml(b.rank_str)}</small>` : ""}</span>
                        <span class="ega-bench-reason">${escapeHtml(b.reason || "")}</span>
                    </div>
                    <span class="ega-rv-badge ${_egaGradeClass(b.rv_grade)}">${escapeHtml(b.rv_grade)}</span>
                </button>
            `;
        }).join("")
        : `<div class="ega-empty-mini">${en ? "No strong 5★ benched right now." : "Nenhum 5★ forte/caro fora dos clears recentes."}</div>`;

    const bossesHtml = (data.boss_history || []).length
        ? (data.boss_history || []).slice(0, 10).map(boss => {
            const bIcon = _egaProxy(boss.icon_url, 64);
            const perf = boss.avg_cycles !== null && boss.avg_cycles !== undefined
                ? `${boss.avg_cycles} ${en ? "cyc avg" : "ciclos méd."}`
                : (boss.avg_score !== null && boss.avg_score !== undefined ? `${Math.round(boss.avg_score).toLocaleString("pt-BR")} pts` : (boss.avg_av ? `${boss.avg_av} AV` : "—"));
            return `
                <div class="ega-boss-card">
                    <span class="ega-boss-thumb">
                        ${bIcon
                            ? `<img src="${escapeHtml(bIcon)}" alt="${escapeHtml(boss.name)}" width="34" height="34" loading="lazy" decoding="async" onerror="this.style.display='none'; if (this.nextElementSibling) this.nextElementSibling.style.display='inline-flex';" /><i class="fa-solid fa-skull" style="display:none;"></i>`
                            : `<i class="fa-solid fa-skull"></i>`
                        }
                    </span>
                    <div class="ega-boss-info">
                        <span class="ega-boss-title">${escapeHtml(boss.name)}</span>
                        <span class="ega-boss-sub">${boss.appearances}× · ${escapeHtml(perf)}</span>
                    </div>
                </div>
            `;
        }).join("")
        : `<div class="ega-empty-mini">${en ? "No boss records saved yet." : "Sem chefes arquivados ainda."}</div>`;

    target.innerHTML = `
        <div class="ega-shell">
            <div class="ega-toolbar">
                <div class="ega-mode-filters">${modePillsHtml}</div>
                <span class="ega-archived-tag">${summary.archived_cycles || 0} ${en ? "archived cycle(s)" : "ciclo(s) arquivado(s)"}</span>
            </div>

            <div class="ega-kpi-grid">
                <div class="ega-kpi-card is-gold">
                    <span class="ega-kpi-lbl">${en ? "Cycle Stars" : "Estrelas do Ciclo"}</span>
                    <strong class="ega-kpi-val">${starStr}</strong>
                </div>
                <div class="ega-kpi-card is-cyan">
                    <span class="ega-kpi-lbl">${en ? "Diff vs Previous" : "Diff vs. Anterior"}</span>
                    <div class="ega-diff-row">${_formatDiffChip(data.cycle_diff, en)}</div>
                </div>
                <div class="ega-kpi-card is-green">
                    <span class="ega-kpi-lbl">${en ? "No-Reset Rate" : "Taxa sem Reset"}</span>
                    <strong class="ega-kpi-val">${noResetStr}</strong>
                </div>
                <div class="ega-kpi-card is-accent">
                    <span class="ega-kpi-lbl">${en ? "Avg Team Cost" : "Cost Médio / Lado"}</span>
                    <strong class="ega-kpi-val">${Number(summary.avg_team_cost || 0).toFixed(1)}-COST</strong>
                </div>
                <div class="ega-kpi-card">
                    <span class="ega-kpi-lbl">${en ? "Avg Build RV" : "RV Médio"}</span>
                    <strong class="ega-kpi-val">${summary.avg_rv_grade && summary.avg_rv_grade !== "N/A" ? `${escapeHtml(summary.avg_rv_grade)} · ${Number(summary.avg_rv_score || 0).toFixed(0)}%` : "—"}</strong>
                </div>
            </div>

            <section class="ega-panel">
                <header class="ega-panel-head">
                    <h3><i class="fa-solid fa-chart-line"></i> ${en ? "Cycle Evolution" : "Evolução por Ciclo"}</h3>
                    <div class="ega-metric-switch">${metricPillsHtml}</div>
                </header>
                <div class="ega-chart-wrap" data-ega-evolution></div>
            </section>

            <div class="ega-two-col">
                <section class="ega-panel">
                    <header class="ega-panel-head">
                        <h3><i class="fa-solid fa-crown"></i> ${en ? "MVP Usage Ranking" : "Ranking de MVPs"}</h3>
                        <span class="ega-panel-meta">${(data.character_usage || []).length}</span>
                    </header>
                    <div class="ega-mvp-grid">${mvpsHtml}</div>
                </section>

                <section class="ega-panel">
                    <header class="ega-panel-head">
                        <h3><i class="fa-solid fa-link"></i> ${en ? "Most Used Cores" : "Núcleos Mais Usados"}</h3>
                        <span class="ega-panel-meta">${(data.synergy_cores || []).length}</span>
                    </header>
                    <div class="ega-cores-list">${coresHtml}</div>
                </section>
            </div>

            <div class="ega-two-col">
                <section class="ega-panel">
                    <header class="ega-panel-head">
                        <h3><i class="fa-solid fa-chair"></i> ${en ? "Bench Report (5★)" : "Banco de Reservas (5★)"}</h3>
                        <span class="ega-panel-meta">${(data.benched_report || []).length}</span>
                    </header>
                    <div class="ega-bench-list">${benchedHtml}</div>
                </section>

                <section class="ega-panel">
                    <header class="ega-panel-head">
                        <h3><i class="fa-solid fa-skull"></i> ${en ? "Boss History" : "Mapa de Chefes"}</h3>
                        <span class="ega-panel-meta">${(data.boss_history || []).length}</span>
                    </header>
                    <div class="ega-boss-grid">${bossesHtml}</div>
                </section>
            </div>
        </div>
    `;

    // Bindings
    target.querySelectorAll("[data-ega-mode]").forEach(btn => {
        btn.addEventListener("click", () => {
            window.loadEndgameAnalytics(gameId, { modeId: btn.getAttribute("data-ega-mode") });
        });
    });
    target.querySelectorAll("[data-ega-metric]").forEach(btn => {
        btn.addEventListener("click", () => {
            st.metric = btn.getAttribute("data-ega-metric");
            renderEndgameAnalytics(gameId, data, target);
        });
    });
    target.querySelectorAll("[data-inspect-char]").forEach(btn => {
        btn.addEventListener("click", () => {
            _egaInspectChar(gameId, btn.getAttribute("data-inspect-char"));
        });
    });
    _paintCycleEvolution(target.querySelector("[data-ega-evolution]"), timeline, activeMetric, en);
}

function _bindCycleDots(host) {
    host.querySelectorAll(".ega-chart-dot").forEach(dot => {
        dot.addEventListener("mouseenter", (evt) => {
            try {
                const info = JSON.parse(dot.getAttribute("data-tip") || "{}");
                _egaShowTip(evt, `
                    <div class="eg-tip-title">${escapeHtml(info.title)}</div>
                    <div class="eg-tip-row"><span>${escapeHtml(info.date)}</span><strong>${escapeHtml(info.val)}</strong></div>
                    ${info.cost ? `<div class="eg-tip-sub">${escapeHtml(info.cost)}</div>` : ""}
                `);
            } catch (_) {}
        });
        dot.addEventListener("mousemove", (evt) => {
            const tip = document.getElementById("eg-floating-tooltip");
            if (tip && tip.style.display === "block") {
                _egaShowTip(evt, tip.innerHTML);
            }
        });
        dot.addEventListener("mouseleave", _egaHideTip);
    });
}

window.renderEndgameAnalytics = renderEndgameAnalytics;

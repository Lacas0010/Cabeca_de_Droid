// ==========================================================================
// Módulo: gacha_analytics.js
// Cabeça de Droid - Vanilla ES6 Module (v1.0)
// Telemetria Profunda (SVG Offline) & Cruzamento Gacha × RV × Endgame
// ==========================================================================

window._gachaAnalyticsState = {
    gameId: "hsr",
    gachaType: "all",
    year: null,
    scatterMode: "true", // "true" | "direct"
    lastAnalytics: null,
    lastCross: null,
};

function _gaEn() {
    return Boolean(window.isEn);
}

function _gaFallbackSvg(rarity = 5) {
    const col = rarity === 5 ? "#F5B82E" : rarity === 4 ? "#A855F7" : "#38BDF8";
    const bg = rarity === 5 ? "#2B2210" : rarity === 4 ? "#231730" : "#102430";
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" fill="${bg}"/><circle cx="32" cy="25" r="10" fill="none" stroke="${col}" stroke-width="3"/><path d="M16 52c2-11 9-16 16-16s14 5 16 16" fill="none" stroke="${col}" stroke-width="3"/></svg>`;
    return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}

function _gaGetTooltipEl() {
    let tip = document.getElementById("ga-floating-tooltip");
    if (!tip) {
        tip = document.createElement("div");
        tip.id = "ga-floating-tooltip";
        tip.className = "ga-floating-tooltip";
        tip.style.display = "none";
        document.body.appendChild(tip);
    }
    return tip;
}

let _gaAbortCtrl = null;
let _gaReqSeq = 0;

window.abortGachaAnalyticsRequests = function() {
    if (_gaAbortCtrl) {
        _gaAbortCtrl.abort();
        _gaAbortCtrl = null;
    }
};

function _gaShowTip(evt, html) {
    const tip = _gaGetTooltipEl();
    tip.innerHTML = html;
    tip.style.display = "block";
    const pad = 14;
    const tw = tip.offsetWidth || 240;
    const th = tip.offsetHeight || 96;
    let x = evt.clientX + pad;
    let y = evt.clientY + pad;
    if (x + tw + 8 > window.innerWidth) x = Math.max(8, evt.clientX - tw - pad);
    if (y + th + 8 > window.innerHeight) y = Math.max(8, evt.clientY - th - pad);
    tip.style.left = `${x}px`;
    tip.style.top = `${y}px`;
}

function _gaHideTip() {
    const tip = document.getElementById("ga-floating-tooltip");
    if (tip) tip.style.display = "none";
}

function _updateAnalyticsScopeOptions(gid) {
    const scopeSel = document.getElementById("ga-scope-select");
    if (!scopeSel) return;
    const en = _gaEn();
    const prev = window._gachaAnalyticsState.gachaType || "all";
    let html = en
        ? `<option value="all">All Banners</option>
           <option value="character">Character / Agent</option>
           <option value="weapon">Weapon / Cone / W-Engine</option>
           <option value="standard">Standard</option>`
        : `<option value="all">Todos os Banners</option>
           <option value="character">Personagem / Agente</option>
           <option value="weapon">Arma / Cone / Motor-W</option>
           <option value="standard">Padrão / Mochileiro</option>`;
    if (gid === "genshin") {
        html += en
            ? `<option value="chronicled">Chronicled Wish</option><option value="beginner">Beginners' Wish</option>`
            : `<option value="chronicled">Oração das Crônicas</option><option value="beginner">Desejo dos Novatos</option>`;
    } else if (gid === "hsr") {
        html += en
            ? `<option value="collab_character">Collab: Character</option><option value="collab_weapon">Collab: Light Cone</option><option value="beginner">Departure Warp</option>`
            : `<option value="collab_character">Collab: Personagem</option><option value="collab_weapon">Collab: Cone de Luz</option><option value="beginner">Salto de Partida</option>`;
    } else if (gid === "zzz") {
        html += en
            ? `<option value="bangboo">Bangboo Channel</option>`
            : `<option value="bangboo">Canal de Bangboos</option>`;
    }
    scopeSel.innerHTML = html;
    scopeSel.value = Array.from(scopeSel.options).some(o => o.value === prev) ? prev : "all";
    window._gachaAnalyticsState.gachaType = scopeSel.value;
}

window.loadGachaAnalytics = async function(gameId, opts = {}) {
    window.abortGachaAnalyticsRequests();
    _gaAbortCtrl = new AbortController();
    const { signal } = _gaAbortCtrl;
    const reqSeq = ++_gaReqSeq;

    const st = window._gachaAnalyticsState;
    const prevGid = st.gameId;
    const gid = (gameId || window.currentTrackerGame || window.activeGlobalGame || "hsr").toLowerCase();
    const gameChanged = prevGid !== gid;
    st.gameId = gid;

    if (gameChanged && opts.gachaType === undefined) st.gachaType = "all";
    if (gameChanged && opts.year === undefined) st.year = null;
    if (opts.gachaType !== undefined) st.gachaType = opts.gachaType || "all";
    if (opts.year !== undefined) st.year = opts.year ? Number(opts.year) : null;

    const root = document.getElementById("gacha-analytics-body");
    if (!root) return;

    _updateAnalyticsScopeOptions(gid);

    const uid = (window.currentTrackerGame === gid && window.currentTrackerUid) ? window.currentTrackerUid : "";
    const qsA = new URLSearchParams({ gacha_type: st.gachaType || "all" });
    if (uid) qsA.set("uid", uid);
    if (st.year) qsA.set("year", String(st.year));
    const qsC = new URLSearchParams();
    if (uid) qsC.set("uid", uid);

    try {
        const [aRes, cRes] = await Promise.all([
            fetch(`/api/gacha/tracker/${gid}/analytics?${qsA.toString()}`, { signal }),
            fetch(`/api/gacha/tracker/${gid}/cross-analysis?${qsC.toString()}`, { signal }),
        ]);
        if (!aRes.ok) throw new Error("Falha ao carregar analytics");
        const analytics = await aRes.json();
        const cross = cRes.ok ? await cRes.json() : { character_roi: [], best_deals: [], costliest_pulls: [], goals_gap_alignment: [] };
        if (signal.aborted || reqSeq !== _gaReqSeq || window._gachaAnalyticsState.gameId !== gid) return;

        st.lastAnalytics = analytics;
        st.lastCross = cross;

        // Atualiza seletor de anos do heatmap
        const yrSel = document.getElementById("ga-heatmap-year");
        if (yrSel) {
            const years = analytics.available_years || [];
            yrSel.innerHTML = `<option value="">${_gaEn() ? "Last 365d" : "Últimos 365d"}</option>` +
                years.map(y => `<option value="${y}" ${st.year === y ? "selected" : ""}>${y}</option>`).join("");
        }

        _renderHallOfFame(analytics.records || {});
        _renderPityTimelineSvg(analytics);
        _renderLuckRadarAndTable(analytics.luck_benchmark || {});
        _renderSaboteursWall(analytics.fifty_fifty_breakdown || {});
        _renderHeatmapAndWeekdays(analytics.calendar_heatmap || [], analytics.weekday_distribution || []);
        _renderEconomyAndFourStars(analytics.economy_by_month || [], analytics.four_star_stats || {}, analytics.total_cashback_pulls || 0);
        _renderCrossAnalysisSection(cross, gid);
    } catch (err) {
        if (err.name === "AbortError" || reqSeq !== _gaReqSeq) return;
        console.error("Erro em loadGachaAnalytics:", err);
        const hof = document.getElementById("ga-hall-of-fame");
        if (hof) {
            hof.innerHTML = `<div class="tracker-error-box" style="grid-column:1/-1;">${_gaEn() ? "Failed to load analytics." : "Falha ao carregar analytics."}</div>`;
        }
    }
};

window.changeAnalyticsScope = function(val) {
    window.loadGachaAnalytics(window._gachaAnalyticsState.gameId, { gachaType: val || "all" });
};

window.changeHeatmapYear = function(val) {
    window.loadGachaAnalytics(window._gachaAnalyticsState.gameId, { year: val ? Number(val) : null });
};

window.setRoiScatterMode = function(mode) {
    window._gachaAnalyticsState.scatterMode = mode === "direct" ? "direct" : "true";
    document.querySelectorAll(".ga-scatter-mode-btn").forEach(btn => {
        btn.classList.toggle("active", btn.dataset.mode === window._gachaAnalyticsState.scatterMode);
    });
    if (window._gachaAnalyticsState.lastCross) {
        _renderCrossAnalysisSection(window._gachaAnalyticsState.lastCross, window._gachaAnalyticsState.gameId);
    }
};

window.toggleMultiSessionsList = function() {
    const el = document.getElementById("ga-multi-sessions-list");
    if (!el) return;
    el.style.display = el.style.display === "none" ? "block" : "none";
};

function _renderHallOfFame(rec) {
    const host = document.getElementById("ga-hall-of-fame");
    if (!host) return;
    const en = _gaEn();
    const multiCount = (rec.multi_5star_sessions || []).length;
    const fastVal = rec.fastest_5star_pity ? `P${rec.fastest_5star_pity}` : "--";
    const fastSub = rec.fastest_5star_name ? escapeHtml(rec.fastest_5star_name) : "";
    const bigDayVal = rec.biggest_single_day_pulls ? `${rec.biggest_single_day_pulls}` : "--";
    const bigDaySub = rec.biggest_single_day_date || "";

    host.innerHTML = `
        <div class="rpg-telemetry-cell is-green">
            <span class="rpg-telemetry-lbl">${en ? "Fastest 5★" : "5★ Mais Rápido"}</span>
            <strong class="rpg-telemetry-val">${escapeHtml(fastVal)}</strong>
            <span class="tracker-kpi-sub-pill">${fastSub}</span>
        </div>
        <div class="rpg-telemetry-cell is-red">
            <span class="rpg-telemetry-lbl">${en ? "Longest Dry" : "Maior Seca"}</span>
            <strong class="rpg-telemetry-val">${rec.longest_dry_streak || 0}</strong>
            <span class="tracker-kpi-sub-pill">${en ? "pulls w/o 5★" : "tiros sem 5★"}</span>
        </div>
        <div class="rpg-telemetry-cell is-gold">
            <span class="rpg-telemetry-lbl">${en ? "Avg / Limited" : "Custo / 5★ UP"}</span>
            <strong class="rpg-telemetry-val">${rec.avg_cost_per_limited_5star || "--"}</strong>
            <span class="tracker-kpi-sub-pill">${en ? "pulls avg" : "tiros méd."}</span>
        </div>
        <div class="rpg-telemetry-cell is-accent">
            <span class="rpg-telemetry-lbl">${en ? "Best 50/50" : "Melhor Streak"}</span>
            <strong class="rpg-telemetry-val">${rec.best_win_streak || 0}W</strong>
            <span class="tracker-kpi-sub-pill">${en ? "Worst" : "Pior"}: ${rec.worst_loss_streak || 0}L</span>
        </div>
        <div class="rpg-telemetry-cell is-cyan">
            <span class="rpg-telemetry-lbl">${en ? "Record Day" : "Dia Recorde"}</span>
            <strong class="rpg-telemetry-val">${escapeHtml(bigDayVal)}</strong>
            <span class="tracker-kpi-sub-pill">${escapeHtml(bigDaySub)}</span>
        </div>
        <div class="rpg-telemetry-cell is-gold ga-multi-cell" onclick="window.toggleMultiSessionsList && window.toggleMultiSessionsList()" role="button" tabindex="0">
            <span class="rpg-telemetry-lbl">${en ? "Multi-5★" : "Doubles / Triples"}</span>
            <strong class="rpg-telemetry-val">${multiCount}</strong>
            <span class="tracker-kpi-sub-pill">${multiCount ? (en ? "Click to inspect" : "Ver lista") : "—"}</span>
        </div>
    `;

    const multiBox = document.getElementById("ga-multi-sessions-list");
    if (multiBox) {
        const list = rec.multi_5star_sessions || [];
        if (!list.length) {
            multiBox.innerHTML = `<div class="tracker-chart-empty">${en ? "No multi-5★ sessions detected (≤10 pulls)." : "Nenhum Double/Triple 5★ detectado (≤10 tiros)."}</div>`;
        } else {
            multiBox.innerHTML = list.map(s => `
                <div class="ga-multi-row">
                    <span class="tracker-outcome-tag is-radiance">${s.count}× 5★</span>
                    <strong>${s.items.map(escapeHtml).join(" + ")}</strong>
                    <span class="ga-muted">${(s.pities || []).map(p => `P${p}`).join(" / ")} · ${escapeHtml(String(s.time || "").slice(0, 10))}</span>
                </div>
            `).join("");
        }
    }
}

function _renderPityTimelineSvg(analytics) {
    const host = document.getElementById("ga-pity-timeline-svg");
    if (!host) return;
    const pts = analytics.pity_timeline || [];
    if (!pts.length) {
        host.innerHTML = `<div class="tracker-chart-empty">${_gaEn() ? "No 5★ drops to plot." : "Sem 5★ registrados neste filtro."}</div>`;
        return;
    }

    window.ChartFrame.draw(host, (W, H) => {
        const padL = 58, padR = 34, padT = 14, padB = 26;
        const cw = W - padL - padR;
        const ch = H - padT - padB;
        const cap = Math.max(80, Number(analytics.hard_pity_cap || 90));
        const soft = Number(analytics.soft_pity_start || 74);
        const xAt = (i) => pts.length === 1 ? padL + cw / 2 : padL + (i / (pts.length - 1)) * cw;
        const yAt = (v) => padT + ch - (Math.min(cap, Math.max(0, v)) / cap) * ch;

        const ySoft = yAt(soft);
        const maPath = pts.map((pt, i) => `${i === 0 ? "M" : "L"}${xAt(i).toFixed(1)},${yAt(pt.moving_avg_5).toFixed(1)}`).join(" ");
        const pityLine = pts.map((pt, i) => `${i === 0 ? "M" : "L"}${xAt(i).toFixed(1)},${yAt(pt.pity).toFixed(1)}`).join(" ");
        const colorOf = (o) => o === "win" || o === "capturing_radiance" ? "#22C55E" : o === "loss" ? "#EF4444" : o === "guaranteed" ? "#38BDF8" : "#9BA1AE";

        const dots = pts.map((pt, i) => {
            const cx = xAt(i).toFixed(1);
            const cy = yAt(pt.pity).toFixed(1);
            const col = colorOf(pt.outcome);
            return `<circle class="ga-pt-dot" cx="${cx}" cy="${cy}" r="4" fill="${col}" stroke="#0D0E11" stroke-width="1.5" data-idx="${i}" style="cursor:pointer;"/>`;
        }).join("");

        const last = pts.length - 1;
        const labels = window.ChartFrame.ticks(pts.length, cw).map(i =>
            `<text x="${xAt(i).toFixed(1)}" y="${H - 6}" text-anchor="middle">${escapeHtml(window.ChartFrame.month(pts[i].time))}</text>`).join("");

        return `
            <svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" class="chart-svg" role="img" aria-label="5-star pity timeline">
                <rect x="${padL}" y="${padT}" width="${cw}" height="${Math.max(0, ySoft - padT).toFixed(1)}" fill="rgba(239,68,68,0.08)"/>
                <line x1="${padL}" y1="${ySoft.toFixed(1)}" x2="${W - padR}" y2="${ySoft.toFixed(1)}" stroke="#F59E0B" stroke-dasharray="5,4" stroke-width="1"/>
                <text x="${padL - 6}" y="${(ySoft + 3).toFixed(1)}" text-anchor="end" fill="#F59E0B">SOFT ${soft}</text>
                <line x1="${padL}" y1="${padT + ch}" x2="${W - padR}" y2="${padT + ch}" stroke="#2B303B"/>
                <text x="${padL - 6}" y="${padT + 4}" text-anchor="end">${cap}</text>
                <text x="${padL - 6}" y="${padT + ch}" text-anchor="end">0</text>
                <path d="${pityLine}" fill="none" stroke="rgba(242,244,248,0.32)" stroke-width="1.5"/>
                <path d="${maPath}" fill="none" stroke="var(--game-accent, #F5B82E)" stroke-width="2"/>
                ${dots}
                ${labels}
                <text class="chart-last" x="${(xAt(last) + 8).toFixed(1)}" y="${(yAt(pts[last].pity) + 4).toFixed(1)}">${pts[last].pity}</text>
            </svg>
        `;
    }, () => host.querySelectorAll(".ga-pt-dot").forEach(dot => {
        dot.addEventListener("mousemove", evt => {
            const pt = pts[Number(dot.dataset.idx)];
            if (!pt) return;
            _gaShowTip(evt, `
                <div class="ga-tip-row">
                    <img src="${escapeHtml(pt.icon_url || _gaFallbackSvg(5))}" width="32" height="32" loading="lazy" onerror="this.src='${_gaFallbackSvg(5)}'"/>
                    <div>
                        <strong>${escapeHtml(gameName(pt.name))}</strong>
                        <div>Pity <b>${pt.pity}</b> · MA5: ${pt.moving_avg_5}</div>
                        <div class="ga-muted">${escapeHtml(String(pt.time || "").slice(0, 10))} · ${escapeHtml(pt.outcome.toUpperCase())}</div>
                    </div>
                </div>
            `);
        });
        dot.addEventListener("mouseleave", _gaHideTip);
    }));
}

function _renderLuckRadarAndTable(bench) {
    const radarHost = document.getElementById("ga-luck-radar-svg");
    const tableHost = document.getElementById("ga-bench-table");
    const verdictEl = document.getElementById("ga-bench-verdict");
    const en = _gaEn();
    if (verdictEl) verdictEl.textContent = en ? (bench.verdict_en || "") : (bench.verdict_pt || "");

    const axes = bench.radar_axes || [];
    if (radarHost && axes.length >= 3) {
        const S = 250, cx = S / 2, cy = S / 2 + 4, R = 82;
        const n = axes.length;
        const pt = (idx, pct) => {
            const ang = (Math.PI * 2 * idx) / n - Math.PI / 2;
            return [cx + Math.cos(ang) * R * (pct / 100), cy + Math.sin(ang) * R * (pct / 100)];
        };
        const ring = (pct) => axes.map((_, i) => pt(i, pct).map(v => v.toFixed(1)).join(",")).join(" ");
        const expectedPoly = ring(50);
        const actualPoly = axes.map((a, i) => pt(i, Math.max(8, Math.min(100, a.score))).map(v => v.toFixed(1)).join(",")).join(" ");
        const spokes = axes.map((a, i) => {
            const [ox, oy] = pt(i, 100);
            const [lx, ly] = pt(i, 121);
            return `
                <line x1="${cx}" y1="${cy}" x2="${ox.toFixed(1)}" y2="${oy.toFixed(1)}" stroke="#2B303B" stroke-width="1"/>
                <text x="${lx.toFixed(1)}" y="${(ly + 3).toFixed(1)}" text-anchor="middle" fill="#CBD5E1" font-size="11">${escapeHtml(en ? a.label_en : a.label_pt)}</text>
            `;
        }).join("");
        radarHost.innerHTML = `
            <svg viewBox="0 0 ${S} ${S}" class="tracker-svg-chart ga-radar-svg" role="img" aria-label="Luck radar">
                <polygon points="${ring(100)}" fill="#14161A" stroke="#2B303B" stroke-width="1"/>
                <polygon points="${ring(75)}" fill="none" stroke="#242832" stroke-width="1"/>
                <polygon points="${expectedPoly}" fill="none" stroke="#9BA1AE" stroke-dasharray="4,3" stroke-width="1.2"/>
                <polygon points="${ring(25)}" fill="none" stroke="#242832" stroke-width="1"/>
                ${spokes}
                <polygon points="${actualPoly}" fill="var(--game-accent-soft, rgba(245,184,46,0.22))" stroke="var(--game-accent, #F5B82E)" stroke-width="2"/>
            </svg>
        `;
    }

    if (tableHost) {
        const rows = bench.rows || [];
        tableHost.innerHTML = `
            <table class="ga-bench-tbl">
                <thead>
                    <tr>
                        <th>${en ? "Metric" : "Métrica"}</th>
                        <th style="text-align:right;">${en ? "Actual" : "Real"}</th>
                        <th style="text-align:right;">${en ? "Expected" : "Esperado"}</th>
                        <th style="text-align:right;">Delta</th>
                    </tr>
                </thead>
                <tbody>
                    ${rows.map(r => {
                        const sign = r.delta > 0 ? "+" : "";
                        const cls = r.is_good ? "is-good" : "is-bad";
                        return `
                            <tr>
                                <td>${escapeHtml(en ? r.label_en : r.label_pt)}</td>
                                <td style="text-align:right; font-variant-numeric:tabular-nums;"><strong>${r.actual}${escapeHtml(r.unit)}</strong></td>
                                <td style="text-align:right; color:#9BA1AE; font-variant-numeric:tabular-nums;">${r.expected}${escapeHtml(r.unit)}</td>
                                <td style="text-align:right;" class="ga-delta ${cls}">${sign}${r.delta}${escapeHtml(r.unit)}</td>
                            </tr>
                        `;
                    }).join("")}
                </tbody>
            </table>
        `;
    }
}

function _renderSaboteursWall(ff) {
    const barHost = document.getElementById("ga-5050-split-bar");
    const wallHost = document.getElementById("ga-saboteurs-wall");
    const en = _gaEn();
    const w = Number(ff.wins || 0), l = Number(ff.losses || 0), g = Number(ff.guaranteed || 0), cr = Number(ff.capturing_radiance || 0);
    const total = Math.max(1, w + l + g + cr);
    if (barHost) {
        barHost.innerHTML = `
            <div class="ga-split-track">
                ${w ? `<div class="ga-seg is-win" style="width:${(w / total * 100).toFixed(1)}%" title="Win: ${w}"></div>` : ""}
                ${cr ? `<div class="ga-seg is-rad" style="width:${(cr / total * 100).toFixed(1)}%" title="Radiance: ${cr}"></div>` : ""}
                ${g ? `<div class="ga-seg is-guar" style="width:${(g / total * 100).toFixed(1)}%" title="Guar.: ${g}"></div>` : ""}
                ${l ? `<div class="ga-seg is-loss" style="width:${(l / total * 100).toFixed(1)}%" title="Loss: ${l}"></div>` : ""}
            </div>
            <div class="ga-split-legend">
                <span class="is-win">Win: <b>${w}</b></span>
                ${cr ? `<span class="is-rad">${en ? "Radiance" : "Captura"}: <b>${cr}</b></span>` : ""}
                <span class="is-guar">${en ? "Guar." : "Garant."}: <b>${g}</b></span>
                <span class="is-loss">Loss: <b>${l}</b></span>
            </div>
        `;
    }
    if (wallHost) {
        const list = ff.saboteurs || [];
        if (!list.length) {
            wallHost.innerHTML = `<div class="tracker-chart-empty">${en ? "No 50/50 losses yet." : "Nenhuma derrota de 50/50 registrada."}</div>`;
        } else {
            wallHost.innerHTML = list.map(s => `
                <div class="ga-sab-card">
                    <img src="${escapeHtml(s.icon_url || _gaFallbackSvg(5))}" alt="${escapeHtml(gameName(s.name))}" width="40" height="40" loading="lazy" onerror="this.src='${_gaFallbackSvg(5)}'"/>
                    <div class="ga-sab-meta">
                        <strong>${escapeHtml(gameName(s.name))}</strong>
                        <span>${s.pulls_drained} ${en ? "pulls drained" : "tiros drenados"} · avg P${s.avg_pity}</span>
                    </div>
                    <span class="tracker-outcome-tag is-loss">×${s.loss_count}</span>
                </div>
            `).join("");
        }
    }
}

function _renderHeatmapAndWeekdays(days, weekdays) {
    const heatHost = document.getElementById("ga-heatmap-svg");
    const wkHost = document.getElementById("ga-weekday-svg");
    const en = _gaEn();

    if (heatHost) {
        if (!days.length) {
            heatHost.innerHTML = `<div class="tracker-chart-empty">${en ? "No calendar data." : "Sem datas registradas."}</div>`;
        } else {
            const cell = 16, gap = 3, step = cell + gap;
            const padL = 34, padT = 22, padR = 8, padB = 8;
            const maxP = Math.max(1, ...days.map(d => d.pulls || 0));
            const monthNames = en
                ? ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
                : ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"];
            const wkLabels = en
                ? [[0, "Mon"], [2, "Wed"], [4, "Fri"]]
                : [[0, "Seg"], [2, "Qua"], [4, "Sex"]];

            let startOffset = 0;
            try {
                startOffset = (new Date(days[0].date + "T12:00:00").getDay() + 6) % 7;
            } catch (_) {}
            const totalCols = Math.max(53, Math.ceil((days.length + startOffset) / 7));
            const W = padL + totalCols * step + padR;
            const H = padT + 7 * step + padB;

            // Rótulos de meses no topo da primeira coluna de cada mês
            let lastMonth = -1;
            let lastLabelCol = -10;
            const monthTexts = [];
            days.forEach((d, i) => {
                const mIdx = Number(String(d.date || "").slice(5, 7)) - 1;
                if (mIdx < 0 || mIdx > 11 || mIdx === lastMonth) return;
                const col = Math.floor((i + startOffset) / 7);
                if (col - lastLabelCol >= 2) {
                    monthTexts.push(`<text x="${(padL + col * step).toFixed(1)}" y="14" fill="#9BA1AE" font-size="10.5" font-weight="700">${monthNames[mIdx]}</text>`);
                    lastLabelCol = col;
                }
                lastMonth = mIdx;
            });

            const wkTexts = wkLabels.map(([row, lbl]) =>
                `<text x="${padL - 6}" y="${(padT + row * step + cell * 0.72).toFixed(1)}" text-anchor="end" fill="#68707E" font-size="10" font-weight="600">${lbl}</text>`
            ).join("");

            const rects = days.map((d, i) => {
                const slot = i + startOffset;
                const col = Math.floor(slot / 7);
                const row = slot % 7;
                const ratio = (d.pulls || 0) / maxP;
                const fill = d.pulls === 0 ? "#1B1E24" : ratio < 0.25 ? "#1E3A5F" : ratio < 0.55 ? "#0284C7" : ratio < 0.85 ? "#38BDF8" : "#F5B82E";
                const stroke = d.count_5 > 0 ? "#F5B82E" : "rgba(255,255,255,0.03)";
                const sw = d.count_5 > 0 ? 1.8 : 0.6;
                return `<rect class="ga-hm-cell" x="${padL + col * step}" y="${padT + row * step}" width="${cell}" height="${cell}" rx="2" fill="${fill}" stroke="${stroke}" stroke-width="${sw}" data-i="${i}"/>`;
            }).join("");

            heatHost.innerHTML = `
                <div class="ga-hm-scroll">
                    <svg viewBox="0 0 ${W} ${H}" class="ga-hm-svg" preserveAspectRatio="xMidYMid meet" role="img" aria-label="Annual pulls heatmap">
                        ${monthTexts.join("")}
                        ${wkTexts}
                        ${rects}
                    </svg>
                </div>
                <div class="ga-hm-legend">
                    <span class="ga-hm-legend-lbl">${en ? "Less" : "Menos"}</span>
                    <span class="ga-hm-swatch" style="background:#1B1E24;"></span>
                    <span class="ga-hm-swatch" style="background:#1E3A5F;"></span>
                    <span class="ga-hm-swatch" style="background:#0284C7;"></span>
                    <span class="ga-hm-swatch" style="background:#38BDF8;"></span>
                    <span class="ga-hm-swatch" style="background:#F5B82E;"></span>
                    <span class="ga-hm-legend-lbl">${en ? "More" : "Mais"}</span>
                    <span class="ga-hm-legend-sep"></span>
                    <span class="ga-hm-swatch is-five-star"></span>
                    <span class="ga-hm-legend-lbl">${en ? "5★ Day" : "Dia com 5★"}</span>
                </div>
            `;
            const heatSvg = heatHost.querySelector(".ga-hm-svg");
            if (heatSvg) {
                heatSvg.addEventListener("mousemove", evt => {
                    const el = evt.target.closest?.(".ga-hm-cell");
                    if (!el) {
                        _gaHideTip();
                        return;
                    }
                    const d = days[Number(el.dataset.i)];
                    if (!d) return;
                    const s5 = d.items_5?.length ? `<div>5★: <b>${d.items_5.map(escapeHtml).join(", ")}</b></div>` : "";
                    _gaShowTip(evt, `<strong>${escapeHtml(d.date)}</strong><div>${d.pulls} pulls · ${d.count_4}× 4★ · ${d.count_5}× 5★</div>${s5}`);
                });
                heatSvg.addEventListener("mouseleave", _gaHideTip);
            }
        }
    }

    if (wkHost && weekdays.length) {
        const maxP = Math.max(1, ...weekdays.map(w => w.pulls || 0));
        window.ChartFrame.draw(wkHost, (W, H) => {
            const slot = W / 7, bw = Math.min(64, slot - 8), ch = H - 44;
            return `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" class="chart-svg" role="img" aria-label="${en ? "Pulls by weekday" : "Tiros por dia da semana"}">${weekdays.map((w, i) => {
                const label = escapeHtml(en ? w.label_en : w.label_pt);
                const h = Math.max(2, ((w.pulls || 0) / maxP) * ch);
                const x = i * slot + (slot - bw) / 2, y = 18 + ch - h, mid = (x + bw / 2).toFixed(1);
                return `<g><title>${label}: ${w.pulls} pulls (${w.five_star_rate}% 5★)</title>
                    <rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${bw.toFixed(1)}" height="${h.toFixed(1)}" fill="${w.pulls === maxP ? "var(--game-accent)" : "#3C4352"}"/>
                    ${w.pulls > 0 ? `<text x="${mid}" y="${(y - 5).toFixed(1)}" text-anchor="middle">${w.pulls}</text>` : ""}
                    <text x="${mid}" y="${H - 7}" text-anchor="middle">${label}</text></g>`;
            }).join("")}</svg>`;
        });
    }
}

function _renderEconomyAndFourStars(months, fs, totalCb) {
    const ecoHost = document.getElementById("ga-economy-svg");
    const cbLbl = document.getElementById("ga-cashback-total-lbl");
    const fsHost = document.getElementById("ga-4star-stats");
    const en = _gaEn();
    if (cbLbl) cbLbl.textContent = en ? `Est. Cashback: +${totalCb} pulls` : `Cashback est.: +${totalCb} tiros`;

    if (ecoHost) {
        const recent = months.slice(-12);
        if (!recent.length) {
            ecoHost.innerHTML = `<div class="tracker-chart-empty">${en ? "No monthly data." : "Sem dados mensais."}</div>`;
        } else {
            const maxP = Math.max(1, ...recent.map(m => m.pulls));
            window.ChartFrame.draw(ecoHost, (W, H) => {
                const slot = W / recent.length, bw = Math.min(56, slot - 6), ch = H - 44;
                const step = Math.ceil(44 / slot);
                return `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" class="chart-svg" role="img" aria-label="${en ? "Pulls by month" : "Tiros por mês"}">${recent.map((m, i) => {
                    const h = Math.max(2, (m.pulls / maxP) * ch), hCb = Math.max(2, (m.cashback_pulls / maxP) * ch);
                    const x = i * slot + (slot - bw) / 2, base = 18 + ch, mid = (x + bw / 2).toFixed(1);
                    const [yy, mm] = m.month.slice(2).split("-");
                    return `<g><title>${escapeHtml(m.month)} · ${m.pulls} pulls (${(m.currency_spent || 0).toLocaleString()}) · +${m.cashback_pulls} cashback</title>
                        <rect x="${x.toFixed(1)}" y="${(base - h).toFixed(1)}" width="${bw.toFixed(1)}" height="${h.toFixed(1)}" fill="#3C4352"/>
                        ${m.cashback_pulls > 0 ? `<rect x="${x.toFixed(1)}" y="${(base - hCb).toFixed(1)}" width="${bw.toFixed(1)}" height="${hCb.toFixed(1)}" fill="#22C55E"/>` : ""}
                        ${slot >= 30 ? `<text x="${mid}" y="${(base - h - 5).toFixed(1)}" text-anchor="middle">${m.pulls}</text>` : ""}
                        ${i % step === 0 ? `<text x="${mid}" y="${H - 7}" text-anchor="middle">${mm}/${yy}</text>` : ""}</g>`;
                }).join("")}</svg>`;
            });
        }
    }

    if (fsHost) {
        const tot = Math.max(1, Number(fs.char_count || 0) + Number(fs.weapon_count || 0));
        const charPct = Math.round(((fs.char_count || 0) / tot) * 100);
        const top = (fs.top_items || []).slice(0, 8);
        fsHost.innerHTML = `
            <div class="ga-4s-kpis">
                <div class="rpg-telemetry-cell"><span class="rpg-telemetry-lbl">${en ? "Avg 4★ Pity" : "Média Pity 4★"}</span><strong class="rpg-telemetry-val">${fs.avg_pity || "--"}</strong></div>
                <div class="rpg-telemetry-cell"><span class="rpg-telemetry-lbl">${en ? "4★ Rate" : "Taxa 4★"}</span><strong class="rpg-telemetry-val">${fs.rate_pct || 0}%</strong></div>
                <div class="rpg-telemetry-cell"><span class="rpg-telemetry-lbl">${en ? "Char / Wpn" : "Pers. / Arma"}</span><strong class="rpg-telemetry-val">${charPct}% / ${100 - charPct}%</strong></div>
            </div>
            <div class="ga-4s-top-list">
                ${top.map(it => `
                    <div class="ga-4s-chip">
                        <img src="${escapeHtml(it.icon_url || _gaFallbackSvg(4))}" width="24" height="24" loading="lazy" onerror="this.src='${_gaFallbackSvg(4)}'"/>
                        <span class="ga-4s-name">${escapeHtml(gameName(it.name))}</span>
                        <b>×${it.count}</b>
                    </div>
                `).join("")}
            </div>
        `;
    }
}

function _roiTagMeta(tag) {
    const en = _gaEn();
    const map = {
        gold_carry: { label: en ? "Gold Carry" : "Carry de Ouro", cls: "is-gold" },
        heavy_investment: { label: en ? "Heavy Invest" : "Invest. Pesado", cls: "is-cyan" },
        benched_sink: { label: en ? "Benched" : "Banco", cls: "is-red" },
        unbuilt_new: { label: en ? "Unbuilt / New" : "Sem Build", cls: "is-muted" },
    };
    return map[tag] || map.unbuilt_new;
}

function _renderCrossAnalysisSection(cross, gid) {
    const scatterHost = document.getElementById("ga-roi-scatter-svg");
    const dealsHost = document.getElementById("ga-roi-highlights");
    const tblHost = document.getElementById("ga-roi-table");
    const en = _gaEn();
    const items = cross.character_roi || [];
    const mode = window._gachaAnalyticsState.scatterMode || "true";

    if (scatterHost) {
        if (!items.length) {
            scatterHost.innerHTML = `<div class="tracker-chart-empty">${en ? "No 5★ characters to cross-analyze." : "Sem personagens 5★ no histórico para cruzar."}</div>`;
        } else {
            const W = 760, H = 340, padL = 52, padR = 30, padT = 26, padB = 44;
            const cw = W - padL - padR, ch = H - padT - padB;
            const R = 15;
            const xVal = (it) => mode === "direct" ? Number(it.direct_pulls || 0) : Number(it.true_cost_pulls || 0);
            const rawMaxX = Math.max(160, ...items.map(xVal));
            const tickMaxX = Math.ceil(rawMaxX / 20) * 20;

            // Padding interno de domínio (margem de segurança + raio do nó)
            const innerX0 = padL + R + 12;
            const innerX1 = padL + cw - R - 12;
            const innerY0 = padT + R + 8;
            const innerY1 = padT + ch - R - 8;
            const xAt = (v) => innerX0 + (Math.min(tickMaxX, Math.max(0, v)) / tickMaxX) * (innerX1 - innerX0);
            const yAt = (rv) => innerY1 - (Math.min(100, Math.max(0, rv)) / 100) * (innerY1 - innerY0);
            const xMid = xAt(Math.min(tickMaxX, 110));
            const yMid = yAt(60);

            // Ticks numéricos nos eixos X e Y
            const xTicks = [0, 0.25, 0.5, 0.75, 1].map(frac => {
                const v = Math.round(tickMaxX * frac);
                const tx = xAt(v);
                return `
                    <line x1="${tx.toFixed(1)}" y1="${padT}" x2="${tx.toFixed(1)}" y2="${padT + ch}" stroke="rgba(255,255,255,0.04)" stroke-width="1"/>
                    <text x="${tx.toFixed(1)}" y="${(padT + ch + 15).toFixed(1)}" text-anchor="middle" fill="#68707E" font-size="9.5" style="font-variant-numeric:tabular-nums;">${v}</text>
                `;
            }).join("");
            const yTicks = [0, 25, 50, 75, 100].map(v => {
                const ty = yAt(v);
                return `
                    <line x1="${padL}" y1="${ty.toFixed(1)}" x2="${padL + cw}" y2="${ty.toFixed(1)}" stroke="rgba(255,255,255,0.04)" stroke-width="1"/>
                    <text x="${(padL - 8).toFixed(1)}" y="${(ty + 3.5).toFixed(1)}" text-anchor="end" fill="#68707E" font-size="9.5" style="font-variant-numeric:tabular-nums;">${v}%</text>
                `;
            }).join("");

            // Repulsão / anti-colisão determinística em pixels
            const nodes = items.map((it, i) => {
                const ox = xAt(xVal(it));
                const oy = yAt(it.build_rv_score || 0);
                return { it, i, origX: ox, origY: oy, px: ox, py: oy };
            });
            const minXBound = padL + R + 2;
            const maxXBound = padL + cw - R - 2;
            const minYBound = padT + R + 2;
            const maxYBound = padT + ch - R - 2;
            const minDist = R * 2 + 4;
            for (let iter = 0; iter < 20; iter++) {
                for (let a = 0; a < nodes.length; a++) {
                    for (let b = a + 1; b < nodes.length; b++) {
                        let dx = nodes[b].px - nodes[a].px;
                        let dy = nodes[b].py - nodes[a].py;
                        let dist = Math.hypot(dx, dy);
                        if (dist < minDist) {
                            if (dist < 0.01) {
                                const ang = ((a * 2.39996 + b * 1.17) % (Math.PI * 2));
                                dx = Math.cos(ang);
                                dy = Math.sin(ang);
                                dist = 1;
                            }
                            const push = (minDist - dist) * 0.5;
                            const nx = dx / dist;
                            const ny = dy / dist;
                            nodes[a].px -= nx * push;
                            nodes[a].py -= ny * push;
                            nodes[b].px += nx * push;
                            nodes[b].py += ny * push;
                        }
                    }
                }
                for (const nd of nodes) {
                    nd.px += (nd.origX - nd.px) * 0.08;
                    nd.py += (nd.origY - nd.py) * 0.08;
                    nd.px = Math.max(minXBound, Math.min(maxXBound, nd.px));
                    nd.py = Math.max(minYBound, Math.min(maxYBound, nd.py));
                }
            }

            const clips = nodes.map(n =>
                `<clipPath id="ga-sc-clip-${n.i}"><circle cx="0" cy="0" r="${R - 2}"/></clipPath>`
            ).join("");

            const leaderLines = nodes
                .filter(n => Math.hypot(n.px - n.origX, n.py - n.origY) > 6)
                .map(n => `<line x1="${n.origX.toFixed(1)}" y1="${n.origY.toFixed(1)}" x2="${n.px.toFixed(1)}" y2="${n.py.toFixed(1)}" stroke="rgba(155,161,174,0.35)" stroke-width="1" stroke-dasharray="2,2"/>`)
                .join("");

            const dots = nodes.map(n => {
                const it = n.it;
                const stroke = it.roi_tag === "gold_carry" ? "#F5B82E" : it.roi_tag === "heavy_investment" ? "#38BDF8" : it.roi_tag === "benched_sink" ? "#EF4444" : "#68707E";
                const initials = escapeHtml(String(it.name || "?").slice(0, 2).toUpperCase());
                const rawUrl = String(it.icon_url || "").trim();
                const hasRealIcon = rawUrl && !rawUrl.startsWith("data:image/svg+xml");
                const imgEl = hasRealIcon
                    ? `<image href="${escapeHtml(rawUrl)}" x="${-(R - 2)}" y="${-(R - 2)}" width="${(R - 2) * 2}" height="${(R - 2) * 2}" clip-path="url(#ga-sc-clip-${n.i})" preserveAspectRatio="xMidYMid slice" onerror="this.style.display='none'"/>`
                    : "";
                return `
                    <g class="ga-sc-node" data-i="${n.i}" transform="translate(${n.px.toFixed(1)}, ${n.py.toFixed(1)})" style="cursor:pointer;">
                        <g class="ga-sc-inner">
                            <circle cx="0" cy="0" r="${R}" fill="#14161A"/>
                            <text x="0" y="3.5" text-anchor="middle" fill="#F2F4F8" font-size="9" font-weight="800">${initials}</text>
                            ${imgEl}
                            <circle cx="0" cy="0" r="${R}" fill="none" stroke="${stroke}" stroke-width="2.4"/>
                        </g>
                    </g>
                `;
            }).join("");

            scatterHost.innerHTML = `
                <svg viewBox="0 0 ${W} ${H}" class="tracker-svg-chart ga-sc-svg" role="img" aria-label="ROI scatter plot">
                    <defs>${clips}</defs>
                    <rect x="${padL}" y="${padT}" width="${Math.max(0, xMid - padL).toFixed(1)}" height="${Math.max(0, yMid - padT).toFixed(1)}" fill="rgba(245,184,46,0.06)"/>
                    <rect x="${xMid.toFixed(1)}" y="${padT}" width="${Math.max(0, padL + cw - xMid).toFixed(1)}" height="${Math.max(0, yMid - padT).toFixed(1)}" fill="rgba(56,189,248,0.05)"/>
                    <rect x="${xMid.toFixed(1)}" y="${yMid.toFixed(1)}" width="${Math.max(0, padL + cw - xMid).toFixed(1)}" height="${Math.max(0, padT + ch - yMid).toFixed(1)}" fill="rgba(239,68,68,0.06)"/>
                    <rect x="${padL}" y="${padT}" width="${cw}" height="${ch}" fill="none" stroke="#242832" stroke-width="1"/>
                    ${xTicks}
                    ${yTicks}
                    <line x1="${xMid.toFixed(1)}" y1="${padT}" x2="${xMid.toFixed(1)}" y2="${padT + ch}" stroke="#3C4352" stroke-dasharray="4,4"/>
                    <line x1="${padL}" y1="${yMid.toFixed(1)}" x2="${padL + cw}" y2="${yMid.toFixed(1)}" stroke="#3C4352" stroke-dasharray="4,4"/>
                    <text x="${padL + 8}" y="${padT + 14}" fill="#F5B82E" font-size="9" font-weight="800">${en ? "GOLD CARRY" : "CARRY DE OURO"}</text>
                    <text x="${padL + cw - 8}" y="${padT + 14}" text-anchor="end" fill="#38BDF8" font-size="9" font-weight="800">${en ? "HEAVY INVEST" : "INVEST. PESADO"}</text>
                    <text x="${padL + 8}" y="${padT + ch - 7}" fill="#9BA1AE" font-size="9" font-weight="800">${en ? "UNBUILT / NEW" : "SEM BUILD"}</text>
                    <text x="${padL + cw - 8}" y="${padT + ch - 7}" text-anchor="end" fill="#F87171" font-size="9" font-weight="800">${en ? "BENCHED" : "BANCO"}</text>
                    <text x="${padL + cw / 2}" y="${H - 8}" text-anchor="middle" fill="#9BA1AE" font-size="10">${mode === "direct" ? (en ? "Direct Pulls" : "Tiros Diretos") : (en ? "True Cost (w/ 50/50)" : "Custo Real (c/ 50/50)")}</text>
                    <text x="14" y="${padT + ch / 2}" transform="rotate(-90 14 ${padT + ch / 2})" text-anchor="middle" fill="#9BA1AE" font-size="10">RV Score</text>
                    ${leaderLines}
                    ${dots}
                </svg>
            `;
            scatterHost.querySelectorAll(".ga-sc-node").forEach(el => {
                const it = items[Number(el.dataset.i)];
                if (!it) return;
                el.addEventListener("mouseenter", () => {
                    el.parentNode?.appendChild(el);
                });
                el.addEventListener("mousemove", evt => {
                    _gaShowTip(evt, `
                        <div class="ga-tip-row">
                            <img src="${escapeHtml(it.icon_url || _gaFallbackSvg(5))}" width="34" height="34" loading="lazy" onerror="this.src='${_gaFallbackSvg(5)}'"/>
                            <div>
                                <strong>${escapeHtml(gameName(it.name))}</strong> (${escapeHtml(it.current_rank_str || `×${it.copies_pulled}`)})
                                <div>${en ? "True cost" : "Custo real"}: <b>${it.true_cost_pulls}</b> · ${en ? "Direct" : "Direto"}: ${it.direct_pulls}</div>
                                <div>RV: <b>${it.build_rv_score}</b> (${escapeHtml(it.build_grade)}) · ${it.used_in_endgame ? "Endgame ✓" : (en ? "Benched" : "Banco")}</div>
                            </div>
                        </div>
                    `);
                });
                el.addEventListener("mouseleave", _gaHideTip);
                el.addEventListener("click", () => {
                    window.openGachaCharacterInInspector?.(gid, it.name);
                });
            });
        }
    }

    if (dealsHost) {
        const best = cross.best_deals || [];
        const worst = cross.costliest_pulls || [];
        const dealsTip = en
            ? "The 3 five-star drops with the best return per pull spent and the 3 that cost the most pulls on the account."
            : "Os 3 drops 5★ de maior retorno por tiro gasto e os 3 que mais consumiram tiros na conta.";
        const dealsTipLbl = en ? "About Top 3 Best Deals & Costliest" : "Sobre Top 3 Melhores Negócios e Mais Caros";
        dealsHost.innerHTML = `
            <div class="ga-deal-col">
                <h4 class="ga-deal-head is-good"><span>${en ? "Top 3 Best Deals" : "Top 3 Melhores Negócios"}</span><sakuga-tooltip class="sk-inline-tip" data-i18n-tip="ga_tip_deals" label="${escapeHtml(dealsTipLbl)}" text="${escapeHtml(dealsTip)}">?</sakuga-tooltip></h4>
                ${best.length ? best.map(i => `<div class="ga-deal-row" onclick="window.openGachaCharacterInInspector?.('${gid}', ${jsArg(i.name)})"><img src="${escapeHtml(i.icon_url || _gaFallbackSvg(5))}" width="28" height="28" loading="lazy" onerror="this.src='${_gaFallbackSvg(5)}'"/><strong>${escapeHtml(gameName(i.name))}</strong><span>${i.true_cost_pulls}p · ${escapeHtml(i.build_grade)}</span></div>`).join("") : `<span class="ga-muted">—</span>`}
            </div>
            <div class="ga-deal-col">
                <h4 class="ga-deal-head is-bad"><span>${en ? "Top 3 Costliest" : "Top 3 Mais Caros"}</span><sakuga-tooltip class="sk-inline-tip" data-i18n-tip="ga_tip_deals" label="${escapeHtml(dealsTipLbl)}" text="${escapeHtml(dealsTip)}">?</sakuga-tooltip></h4>
                ${worst.length ? worst.map(i => `<div class="ga-deal-row" onclick="window.openGachaCharacterInInspector?.('${gid}', ${jsArg(i.name)})"><img src="${escapeHtml(i.icon_url || _gaFallbackSvg(5))}" width="28" height="28" loading="lazy" onerror="this.src='${_gaFallbackSvg(5)}'"/><strong>${escapeHtml(gameName(i.name))}</strong><span>${i.true_cost_pulls}p · ${escapeHtml(i.build_grade)}</span></div>`).join("") : `<span class="ga-muted">—</span>`}
            </div>
        `;
    }

    if (tblHost) {
        if (!items.length) {
            tblHost.innerHTML = "";
        } else {
            tblHost.innerHTML = `
                <div class="tracker-table-scroll">
                    <table class="ga-bench-tbl">
                        <thead>
                            <tr>
                                <th>5★</th>
                                <th style="text-align:right;">${en ? "Direct" : "Direto"}</th>
                                <th style="text-align:right;">${en ? "True Cost" : "Custo Real"}</th>
                                <th style="text-align:center;">RV</th>
                                <th style="text-align:center;">Endgame</th>
                                <th style="text-align:center;">ROI</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${items.map(i => {
                                const rm = _roiTagMeta(i.roi_tag);
                                return `
                                    <tr class="is-clickable" onclick="window.openGachaCharacterInInspector?.('${gid}', ${jsArg(i.name)})">
                                        <td><strong>${escapeHtml(gameName(i.name))}</strong> <small class="ga-muted">×${i.copies_pulled}</small></td>
                                        <td style="text-align:right; font-variant-numeric:tabular-nums;">${i.direct_pulls}</td>
                                        <td style="text-align:right; font-variant-numeric:tabular-nums;"><strong>${i.true_cost_pulls}</strong></td>
                                        <td style="text-align:center;">${i.build_grade !== "N/A" ? `${i.build_rv_score} (${escapeHtml(i.build_grade)})` : "N/A"}</td>
                                        <td style="text-align:center;">${i.used_in_endgame ? escapeHtml(i.endgame_modes.join(", ")) : (en ? "No" : "—")}</td>
                                        <td style="text-align:center;"><span class="rpg-stamp ${rm.cls}">${escapeHtml(rm.label)}</span></td>
                                    </tr>
                                `;
                            }).join("")}
                        </tbody>
                    </table>
                </div>
            `;
        }
    }
}

window.addEventListener("app:languageChanged", () => {
    const view = document.getElementById("gacha-view-analytics");
    if (document.getElementById("tab-gacha")?.classList.contains("active") && view?.classList.contains("active")) {
        window.loadGachaAnalytics(window._gachaAnalyticsState.gameId);
    }
});

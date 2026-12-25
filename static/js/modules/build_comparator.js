// ==========================================================================
// Módulo: build_comparator.js
// Cabeça de Droid - Vanilla ES6 Module
// ==========================================================================

// ==========================================================================
// ABAS E COMPARADOR DO BUILD INSPECTOR
// ==========================================================================
function setupInspectorTabs() {
    const btnBuild = document.getElementById("ins-tab-build");
    const btnCompare = document.getElementById("ins-tab-compare");
    const panelBuild = document.getElementById("panel-build");
    const panelCompare = document.getElementById("panel-compare");
    const tabsWrap = document.querySelector(".inspector-tabs-segmented");

    if (!btnBuild || !btnCompare) return;

    const syncInk = (activeBtn) => {
        if (tabsWrap && window.UiMotion?.updateInkBar) {
            window.UiMotion.updateInkBar(tabsWrap, activeBtn);
            requestAnimationFrame(() => window.UiMotion?.updateInkBar(tabsWrap, activeBtn));
        }
    };

    btnBuild.addEventListener("click", () => {
        const wasActive = btnBuild.classList.contains("active");
        btnBuild.classList.add("active");
        btnCompare.classList.remove("active");

        panelBuild.style.display = "block";
        panelCompare.style.display = "none";
        syncInk(btnBuild);
        if (!wasActive) {
            window.UiMotion?.animateSubview(panelBuild, -1);
        }
    });

    btnCompare.addEventListener("click", () => {
        const wasActive = btnCompare.classList.contains("active");
        btnCompare.classList.add("active");
        btnBuild.classList.remove("active");

        panelBuild.style.display = "none";
        panelCompare.style.display = "block";
        syncInk(btnCompare);
        if (!wasActive) {
            window.UiMotion?.animateSubview(panelCompare, 1);
        }

        loadBuildComparison();
    });

    syncInk(btnCompare.classList.contains("active") ? btnCompare : btnBuild);
}

// ==========================================================================
// GRÁFICO RADAR: MINHA BUILD VS. BENCHMARK META (SVG INTERATIVO)
// ==========================================================================
function _getRadarStatusColor(status) {
    if (status === "ok" || status === "flex") return "var(--radar-status-ok)";
    if (status === "close") return "var(--radar-status-warn, #fbbf24)";
    if (status === "low") return "var(--radar-status-low, #f87171)";
    return "var(--text-muted, #94a3b8)";
}

function _renderRadarTagChips(tags, t) {
    if (!Array.isArray(tags) || tags.length === 0) return "";
    const tagMap = {
        in_combat: t("radar_tag_in_combat", "Em combate"),
        pre_combat: t("radar_tag_pre_combat", "Fora de combate"),
        base_ok: t("radar_tag_base_ok", "VEL Base OK"),
        optional: t("radar_tag_optional", "Opcional"),
        flex: t("radar_tag_flex", "Flexível"),
        relative: t("radar_tag_relative", "Relativo"),
        range: t("radar_tag_range", "Faixa"),
        cap: t("radar_tag_cap", "Cap Ideal"),
        overcap: t("radar_tag_overcap", "Overcap"),
        baseline: t("radar_tag_baseline", "Média Ref."),
    };
    const seen = new Set();
    return tags
        .filter(tag => tagMap[tag] && !seen.has(tag) && seen.add(tag))
        .map(tag => `<span class="meta-radar-tag tag-${escapeHtml(tag)}">${escapeHtml(tagMap[tag])}</span>`)
        .join("");
}

function _formatRadarActualValue(axis, isEn) {
    const raw = String(axis?.actual_display || "").trim();
    if (!raw || raw === "—") return "—";
    if (axis?.is_percent || raw.includes("%")) return raw;
    if (axis?.actual_num !== null && axis?.actual_num !== undefined && !Number.isNaN(Number(axis.actual_num))) {
        const num = Number(axis.actual_num);
        if (Math.abs(num) >= 1000) {
            return Math.round(num).toLocaleString(isEn ? "en-US" : "pt-BR");
        }
    }
    return raw;
}

function renderMetaRadarChart(metaRadar, gameId) {
    const card = document.getElementById("ins-meta-radar-card");
    const svgWrap = document.getElementById("ins-radar-svg-wrap");
    const readoutEl = document.getElementById("ins-radar-readout");
    const breakdownEl = document.getElementById("ins-radar-breakdown");
    const summaryPill = document.getElementById("ins-radar-summary-pill");
    const flexNotesEl = document.getElementById("ins-radar-flex-notes");

    if (!card || !svgWrap || !breakdownEl) return;

    const axes = Array.isArray(metaRadar?.axes) ? metaRadar.axes : [];
    const flexNotes = Array.isArray(metaRadar?.flex_notes) ? metaRadar.flex_notes : [];
    const summary = metaRadar?.summary || {};

    if (axes.length === 0 && flexNotes.length === 0) {
        card.style.display = "none";
        return;
    }

    const isEn = Boolean(window.isEn || (window.getCurrentLanguage && window.getCurrentLanguage() === "en") || window.currentLang === "en");
    const t = (k, fb) => (window.t ? window.t(k) : fb);

    card.style.display = "block";
    card.classList.remove("is-radar-animate");
    if (!window.isFullMotion || window.isFullMotion()) {
        void card.offsetWidth;
        card.classList.add("is-radar-animate");
    }

    // Pill de resumo no cabeçalho do Radar (apenas contagem real de metas atingidas, sem %)
    if (summaryPill) {
        const met = (summary.met_count || 0) + (summary.flex_count || 0);
        const total = summary.total_scored || axes.filter(a => !a.is_baseline).length + flexNotes.length;
        summaryPill.textContent = `${met}/${total} ${isEn ? "Targets OK" : "Metas OK"}`;
    }

    const plottedAxes = axes.filter(a => a.plot_on_radar);
    const defaultHint = t("radar_hint_hover", isEn ? "Hover an axis or stat row for exact delta details." : "Passe o mouse em um eixo ou atributo para ver detalhes.");

    const setReadout = (axis) => {
        if (!readoutEl) return;
        if (!axis) {
            readoutEl.innerHTML = `<span><i class="fa-solid fa-crosshairs" style="color:#38bdf8; margin-right:5px;"></i>${escapeHtml(defaultHint)}</span>`;
            return;
        }
        const lbl = isEn ? (axis.label_en || axis.label_pt) : (axis.label_pt || axis.label_en);
        const actualDisp = _formatRadarActualValue(axis, isEn);
        const targetDisp = isEn ? (axis.target_display_en || axis.target_display) : (axis.target_display_pt || axis.target_display);
        const col = _getRadarStatusColor(axis.status);
        const diffTxt = axis.diff_display ? axis.diff_display : "";
        const noteHtml = axis.tooltip_note
            ? `<span style="width:100%; font-size:var(--fs-label); color:var(--text-muted); line-height:1.35;">${escapeHtml(axis.tooltip_note)}</span>`
            : "";
        readoutEl.innerHTML = `
            <strong style="color:${col};">${escapeHtml(lbl)}</strong>
            <span>${escapeHtml(actualDisp)} / ${escapeHtml(targetDisp)}</span>
            ${diffTxt ? `<span style="color:${col}; font-weight:700;">${escapeHtml(diffTxt)}</span>` : ""}
            ${noteHtml}
        `;
    };
    setReadout(null);

    // 1. RENDERIZA VISUAL ESQUERDO: POLÍGONO RADAR SVG (>= 3 EIXOS) OU MEDIDORES DE ALVO (1–2 EIXOS)
    if (plottedAxes.length >= 3) {
        const W = 330;
        const H = 276;
        const cx = W / 2;
        const cy = H / 2;
        const maxScale = 1.20;
        const maxR = 86;
        const n = plottedAxes.length;

        const ptFor = (idx, ratioVal) => {
            const angle = -Math.PI / 2 + (idx * 2 * Math.PI) / n;
            const r = (Math.min(maxScale, Math.max(0.05, ratioVal)) / maxScale) * maxR;
            return {
                x: cx + r * Math.cos(angle),
                y: cy + r * Math.sin(angle),
                angle,
            };
        };

        const ringLevels = [0.40, 0.70, 1.00, 1.20];
        const ringsSvg = ringLevels.map(lvl => {
            const pts = Array.from({ length: n }, (_, i) => {
                const p = ptFor(i, lvl);
                return `${p.x.toFixed(1)},${p.y.toFixed(1)}`;
            }).join(" ");
            const isMeta = lvl === 1.00;
            return `<polygon points="${pts}" fill="${isMeta ? "rgba(245, 158, 11, 0.08)" : "none"}" stroke="${isMeta ? "var(--radar-target-stroke, #f59e0b)" : "var(--radar-grid-stroke, rgba(148, 163, 184, 0.22))"}" stroke-width="${isMeta ? "1.6" : "1"}" ${isMeta ? 'stroke-dasharray="5 3"' : ""}></polygon>`;
        }).join("");

        const spokesSvg = Array.from({ length: n }, (_, i) => {
            const p = ptFor(i, maxScale);
            return `<line x1="${cx}" y1="${cy}" x2="${p.x.toFixed(1)}" y2="${p.y.toFixed(1)}" stroke="var(--radar-grid-stroke, rgba(148, 163, 184, 0.2))" stroke-width="1"></line>`;
        }).join("");

        const playerPts = plottedAxes.map((ax, i) => {
            const p = ptFor(i, ax.radar_ratio || 0.1);
            return `${p.x.toFixed(1)},${p.y.toFixed(1)}`;
        }).join(" ");

        // Sempre usa ciano/tema em alto contraste contra o anel Meta âmbar (evita sobreposição laranja-no-laranja no ZZZ)
        const gradColor = gameId === "genshin" ? "var(--color-genshin, #10b981)" : (gameId === "hsr" ? "var(--color-hsr, #F5B82E)" : "var(--radar-player-stroke, #38bdf8)");
        const strokeColor = "var(--radar-player-stroke, #38bdf8)";

        const verticesSvg = plottedAxes.map((ax, i) => {
            const p = ptFor(i, ax.radar_ratio || 0.1);
            const col = _getRadarStatusColor(ax.status);
            return `
                <g class="meta-radar-vertex-group" data-radar-idx="${i}">
                    <circle class="meta-radar-vertex" data-radar-idx="${i}" cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="4.8" fill="${col}" stroke="var(--bg-main, #050507)" stroke-width="1.8" style="color:${col};"></circle>
                    <circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="15" fill="transparent" style="cursor:pointer;" data-radar-idx="${i}"></circle>
                </g>
            `;
        }).join("");

        const labelsSvg = plottedAxes.map((ax, i) => {
            const angle = -Math.PI / 2 + (i * 2 * Math.PI) / n;
            const labelR = maxR + 22;
            const lx = cx + labelR * Math.cos(angle);
            const ly = cy + labelR * Math.sin(angle);
            const cosA = Math.cos(angle);
            const sinA = Math.sin(angle);
            const anchor = Math.abs(cosA) < 0.22 ? "middle" : (cosA > 0 ? "start" : "end");
            const dyName = sinA < -0.5 ? -3 : (sinA > 0.5 ? 6 : 0);
            const shortLbl = isEn ? (ax.short_en || ax.label_en) : (ax.short_pt || ax.label_pt);
            const col = _getRadarStatusColor(ax.status);
            const valStr = _formatRadarActualValue(ax, isEn);
            return `
                <g class="meta-radar-label-group" data-radar-idx="${i}">
                    <text class="meta-radar-axis-label" data-radar-idx="${i}" x="${lx.toFixed(1)}" y="${(ly + dyName).toFixed(1)}" text-anchor="${anchor}">${escapeHtml(shortLbl)}</text>
                    <text class="meta-radar-axis-pct" data-radar-idx="${i}" x="${lx.toFixed(1)}" y="${(ly + dyName + 12).toFixed(1)}" text-anchor="${anchor}" fill="${col}">${escapeHtml(valStr)}</text>
                </g>
            `;
        }).join("");

        // Rótulo discreto "Meta" deslocado à direita do eixo superior para nunca colidir com o vértice do topo
        const metaTagX = cx + 16;
        const metaTagY = cy - (1.00 / maxScale) * maxR + 15;

        svgWrap.innerHTML = `
            <svg class="meta-radar-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="${escapeHtml(t("radar_meta_title", "Radar Meta"))}">
                <defs>
                    <radialGradient id="insRadarPlayerGrad" cx="50%" cy="50%" r="60%">
                        <stop offset="0%" style="stop-color:${gradColor}; stop-opacity:0.42;"></stop>
                        <stop offset="100%" style="stop-color:var(--radar-player-stroke, #38bdf8); stop-opacity:0.16;"></stop>
                    </radialGradient>
                </defs>
                ${ringsSvg}
                ${spokesSvg}
                <text x="${metaTagX.toFixed(1)}" y="${metaTagY.toFixed(1)}" font-size="8.5" font-weight="700" fill="var(--radar-target-stroke, #f59e0b)" opacity="0.9">Meta</text>
                <polygon class="meta-radar-player-poly" points="${playerPts}" fill="url(#insRadarPlayerGrad)" stroke="${strokeColor}" stroke-width="2.2" stroke-linejoin="round"></polygon>
                ${verticesSvg}
                ${labelsSvg}
            </svg>
        `;
    } else if (plottedAxes.length > 0) {
        // Fallback elegante para personagens com 1 ou 2 benchmarks numéricos (valores reais)
        svgWrap.innerHTML = `
            <div class="meta-radar-gauge-list">
                ${plottedAxes.map((ax, i) => {
                    const lbl = isEn ? (ax.label_en || ax.label_pt) : (ax.label_pt || ax.label_en);
                    const actualDisp = _formatRadarActualValue(ax, isEn);
                    const targetDisp = isEn ? (ax.target_display_en || ax.target_display) : (ax.target_display_pt || ax.target_display);
                    const col = _getRadarStatusColor(ax.status);
                    const barPct = Math.min(100, Math.max(4, ((ax.radar_ratio || 0) / 1.20) * 100));
                    const metaTickPct = (1.00 / 1.20) * 100;
                    return `
                        <div class="meta-radar-gauge-item" data-radar-idx="${i}">
                            <div class="meta-radar-gauge-head">
                                <span>${escapeHtml(lbl)}</span>
                                <span style="color:${col};">${escapeHtml(actualDisp)} / ${escapeHtml(targetDisp)}</span>
                            </div>
                            <div class="meta-radar-gauge-bar">
                                <div class="meta-radar-gauge-fill" style="width:${barPct.toFixed(1)}%; background:${col};"></div>
                                <div class="meta-radar-gauge-marker" style="left:${metaTickPct.toFixed(1)}%;" title="Meta"></div>
                            </div>
                        </div>
                    `;
                }).join("")}
            </div>
        `;
    } else {
        svgWrap.innerHTML = "";
    }

    // 2. RENDERIZA BREAKDOWN DETALHADO (COLUNA DIREITA)
    let plotIdxCounter = 0;
    const axisPlotIndexMap = new Map();
    axes.forEach((ax, idx) => {
        if (ax.plot_on_radar) {
            axisPlotIndexMap.set(idx, plotIdxCounter++);
        }
    });

    breakdownEl.innerHTML = axes.map((ax, idx) => {
        const lbl = isEn ? (ax.label_en || ax.label_pt) : (ax.label_pt || ax.label_en);
        const actualDisp = _formatRadarActualValue(ax, isEn);
        const targetDisp = isEn ? (ax.target_display_en || ax.target_display) : (ax.target_display_pt || ax.target_display);
        const col = _getRadarStatusColor(ax.status);
        const barPct = Math.min(100, Math.max(0, ((ax.radar_ratio || 0) / 1.20) * 100));
        const metaTickPct = (1.00 / 1.20) * 100;
        const plotIdx = axisPlotIndexMap.has(idx) ? axisPlotIndexMap.get(idx) : -1;

        let badgeClass = "neutral";
        let badgeIcon = "fa-circle-info";
        let badgeText = "";
        const isInCombatCloseRow = ax.status === "close" && (ax.tags || []).includes("in_combat");
        const isBaselineRow = Boolean(ax.is_baseline || (ax.tags || []).includes("baseline"));

        const isWithinMeta = ax.status === "ok" || ax.status === "flex";
        if (isBaselineRow) {
            badgeIcon = "fa-chart-simple";
            badgeText = isEn ? "Avg Ref." : "Ref. Base";
        } else if (isInCombatCloseRow) {
            badgeClass = "warning";
            badgeIcon = "fa-bolt";
            badgeText = isEn ? `Combat buffs apply (${actualDisp})` : `Conta buffs em batalha`;
        } else if (ax.status === "close") {
            badgeClass = "warning";
            badgeIcon = "fa-triangle-exclamation";
            badgeText = `${t("comp_badge_meta_close", "Próximo")}${ax.diff_display ? ` (${ax.diff_display})` : ""}`;
        } else if (ax.status === "missing") {
            badgeClass = "neutral";
            badgeIcon = "fa-circle-question";
            badgeText = t("comp_badge_not_found", "Não encontrado");
        } else {
            badgeClass = "mismatch";
            badgeIcon = "fa-arrow-down";
            badgeText = ax.diff_display || actualDisp;
        }

        // Evita duplicar pill de tag quando o badge principal já exibe o mesmo rótulo (ex.: VEL Base OK / Média Ref.)
        const visibleTags = (ax.tags || []).filter(tg => {
            if (tg === "range") return false;
            if (tg === "baseline" && isBaselineRow) return false;
            return true;
        });
        // Dentro da meta: só número e barra. Selo e tags ficam para o que está fora dela
        const badgesHtml = isWithinMeta ? "" : `
                        ${_renderRadarTagChips(visibleTags, t)}
                        <span class="comparison-badge ${badgeClass}"><i class="fa-solid ${badgeIcon}"></i> ${escapeHtml(badgeText)}</span>`;
        const titleAttr = ax.tooltip_note ? ` title="${escapeHtml(ax.tooltip_note)}"` : "";

        return `
            <div class="meta-radar-row${isBaselineRow ? " is-baseline-row" : ""}" data-axis-idx="${idx}" data-radar-idx="${plotIdx}"${titleAttr}>
                <div class="meta-radar-row-top">
                    <span class="meta-radar-row-name">
                        <span class="meta-radar-status-dot status-${escapeHtml(ax.status)}"></span>
                        ${escapeHtml(lbl)}
                    </span>
                    <span class="meta-radar-row-values">
                        <span class="meta-radar-val-actual" style="color:${col};">${escapeHtml(actualDisp)}</span>
                        <span class="meta-radar-val-sep">/</span>
                        <span class="meta-radar-val-target">${escapeHtml(targetDisp)}</span>
                    </span>
                </div>
                <div class="meta-radar-row-bottom">
                    <div class="meta-radar-mini-track">
                        <div class="meta-radar-mini-fill" style="width:${barPct.toFixed(1)}%; background:${col};"></div>
                        <div class="meta-radar-mini-tick" style="left:${metaTickPct.toFixed(1)}%;"></div>
                    </div>
                    <div class="meta-radar-tags-wrap">${badgesHtml}</div>
                </div>
            </div>
        `;
    }).join("");

    // 3. CHIPS DE REGRAS FLEXÍVEIS / RELATIVAS (EX.: ANYTHING, BASE, 1-2 SPD SLOWER)
    if (flexNotesEl) {
        if (flexNotes.length > 0) {
            flexNotesEl.style.display = "flex";
            const hdr = t("radar_flex_header", isEn ? "Flexible / Contextual Rules:" : "Regras Flexíveis / Contextuais:");
            flexNotesEl.innerHTML = `
                <span style="font-weight:600; color:var(--text-muted);">${escapeHtml(hdr)}</span>
                ${flexNotes.map(fn => {
                    const lbl = isEn ? (fn.label_en || fn.label_pt) : (fn.label_pt || fn.label_en);
                    const tgt = isEn ? (fn.target_display_en || fn.target_display) : (fn.target_display_pt || fn.target_display);
                    const actualPart = fn.actual_display ? `${escapeHtml(fn.actual_display)} <span style="opacity:0.7;">•</span> ` : "";
                    return `<span class="meta-radar-flex-chip"><i class="fa-solid fa-sliders"></i><strong>${escapeHtml(lbl)}:</strong> ${actualPart}${escapeHtml(tgt)}</span>`;
                }).join("")}
            `;
        } else {
            flexNotesEl.style.display = "none";
            flexNotesEl.innerHTML = "";
        }
    }

    // 4. SINCRONIZAÇÃO DE HOVER ENTRE VÉRTICES SVG E LINHAS DO BREAKDOWN
    const highlightPlotIdx = (pIdx) => {
        svgWrap.querySelectorAll(".is-highlighted").forEach(el => el.classList.remove("is-highlighted"));
        breakdownEl.querySelectorAll(".is-highlighted").forEach(el => el.classList.remove("is-highlighted"));
        if (pIdx === null || pIdx < 0 || !plottedAxes[pIdx]) {
            setReadout(null);
            return;
        }
        svgWrap.querySelectorAll(`[data-radar-idx="${pIdx}"]`).forEach(el => el.classList.add("is-highlighted"));
        breakdownEl.querySelectorAll(`[data-radar-idx="${pIdx}"]`).forEach(el => el.classList.add("is-highlighted"));
        setReadout(plottedAxes[pIdx]);
    };

    svgWrap.querySelectorAll("[data-radar-idx]").forEach(el => {
        const pIdx = Number(el.getAttribute("data-radar-idx"));
        if (Number.isNaN(pIdx) || pIdx < 0) return;
        el.addEventListener("mouseenter", () => highlightPlotIdx(pIdx));
        el.addEventListener("mouseleave", () => highlightPlotIdx(null));
    });

    breakdownEl.querySelectorAll(".meta-radar-row").forEach(row => {
        const pIdx = Number(row.getAttribute("data-radar-idx"));
        const aIdx = Number(row.getAttribute("data-axis-idx"));
        row.addEventListener("mouseenter", () => {
            if (pIdx >= 0) {
                highlightPlotIdx(pIdx);
            } else if (axes[aIdx]) {
                row.classList.add("is-highlighted");
                setReadout(axes[aIdx]);
            }
        });
        row.addEventListener("mouseleave", () => {
            row.classList.remove("is-highlighted");
            highlightPlotIdx(null);
        });
    });
}
window.renderMetaRadarChart = renderMetaRadarChart;

let _compareController = null;
let _compareReqId = 0;

async function loadBuildComparison() {
    const rowsContainer = document.getElementById("ins-comparison-rows");
    const scoreCard = document.getElementById("ins-meta-score-card");
    const tierBadge = document.getElementById("ins-meta-tier-badge");
    const scorePctEl = document.getElementById("ins-meta-score-pct");
    const scoreBar = document.getElementById("ins-meta-score-bar");
    const feedbackList = document.getElementById("ins-meta-feedback");
    const gameTag = document.getElementById("ins-compare-game-tag");
    
    if (!rowsContainer || !activeInspectChar) return;

    if (_compareController) {
        _compareController.abort();
    }
    _compareController = new AbortController();
    const reqId = ++_compareReqId;
    const { signal } = _compareController;

    const t = (k, fb) => (window.t ? window.t(k) : fb);
    const isEn = Boolean(window.isEn || (window.getCurrentLanguage && window.getCurrentLanguage() === "en") || window.currentLang === "en");
    
    if (gameTag) {
        gameTag.textContent = `${activeInspectGame.toUpperCase()} • METAGAME BENCHMARK`;
    }
    
    rowsContainer.innerHTML = Array(5).fill(0).map((_, i) => `
        <tr class="skeleton-table-row">
            <td class="comparison-row-title">
                <div class="skeleton-line" style="width: ${i % 2 === 0 ? '70%' : '55%'}; height: 14px;"></div>
            </td>
            <td class="comparison-val-current">
                <div style="display: flex; flex-direction: column; gap: 4px;">
                    <div class="skeleton-line" style="width: 80%; height: 14px;"></div>
                    <div class="skeleton-line" style="width: 45%; height: 10px;"></div>
                </div>
            </td>
            <td class="comparison-val-target">
                <div style="display: flex; justify-content: flex-end;">
                    <div class="skeleton-line" style="width: 75%; height: 14px;"></div>
                </div>
            </td>
        </tr>
    `).join("");
    if (scoreCard) scoreCard.style.display = "none";
    const radarCardEl = document.getElementById("ins-meta-radar-card");
    if (radarCardEl) radarCardEl.style.display = "none";
    
    try {
        const res = await fetch(`/api/compare/${activeInspectGame}/${encodeURIComponent(activeInspectChar.name)}`, { signal });
        const data = await res.json();
        if (reqId !== _compareReqId || signal.aborted) return;
        
        const build = data.player_build || {};
        const target = data.meta_target || {};
        const metaRadar = data.meta_radar || null;

        if ((!build.weapon || build.weapon === "Não informado") && (!build.sets || build.sets.length === 0) && (!target.weapon || target.weapon === "Não informado")) {
            rowsContainer.innerHTML = `
                <tr>
                    <td colspan="3" style="padding: 30px 15px; text-align: center;">
                        <div style="max-width: 440px; margin: 0 auto; color: var(--text-secondary);">
                            <i class="fa-solid fa-code-compare fa-2x" style="color: #38bdf8; margin-bottom: 10px;"></i>
                            <h4 style="margin: 0 0 6px 0; font-size: var(--fs-body); color: var(--text-primary);">${isEn ? "No Build Data Found" : "Nenhum Dado de Build Encontrado"}</h4>
                            <p style="font-size: var(--fs-body); color: var(--text-muted); line-height: 1.4; margin-bottom: 14px;">
                                ${isEn ? "The Metagame Comparator matches your character's weapons, sets, and benchmarks against community guidelines. Sync your roster to populate your build." : "O Comparador de Metagame avalia armas, relíquias e atributos contra referências oficiais do meta. Sincronize seu roster com o HoYoLAB para carregar as builds da sua conta."}
                            </p>
                            <sakuga-button class="sk-sm" onclick="const b=document.querySelector('.sync-game-btn[data-game=\\'${activeInspectGame}\\']'); if(b) b.click(); else window.triggerSync?.('${activeInspectGame}', true, true, true);">
                                <i class="fa-solid fa-arrows-rotate"></i> ${isEn ? "Sync Characters Now" : "Sincronizar Personagens Agora"}
                            </sakuga-button>
                        </div>
                    </td>
                </tr>
            `;
            if (scoreCard) scoreCard.style.display = "none";
            return;
        }
        
        const compEval = data.comparison_eval || null;

        function normalizeStrForMatch(str) {
            if (!str) return "";
            return str.toLowerCase()
                .normalize("NFD").replace(/[\u0300-\u036f]/g, "")
                .replace(/\([^)]*\)/g, "")
                .replace(/•/g, "")
                .replace(/[^a-z0-9\s]/g, " ")
                .replace(/\s+/g, " ")
                .trim();
        }
        
        function checkFuzzyMatch(name1, name2) {
            if (!name1 || !name2) return false;
            const norm1 = normalizeStrForMatch(name1);
            const norm2 = normalizeStrForMatch(name2);
            if (!norm1 || !norm2) return false;
            if (norm1 === norm2 || (norm1.length >= 5 && norm2.length >= 5 && (norm1.includes(norm2) || norm2.includes(norm1)))) {
                return true;
            }
            const words1 = norm1.split(" ").filter(w => w.length > 3);
            const words2 = norm2.split(" ").filter(w => w.length > 3);
            const overlap = words1.filter(w => words2.includes(w));
            return overlap.length >= 2 || (words1.length === 1 && words2.length === 1 && overlap.length === 1);
        }

        function getUnifiedSlotKey(slotStr, gameId) {
            if (!slotStr) return "";
            const s = String(slotStr).toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9]/g, "").trim();
            const g = (gameId || activeInspectGame || "").toLowerCase();
            
            if (g === "genshin") {
                if (s === "1" || s.includes("flor") || s.includes("flower")) return "flower";
                if (s === "2" || s.includes("pena") || s.includes("plume") || s.includes("pluma") || s.includes("feather")) return "plume";
                if (s === "3" || s.includes("areia") || s.includes("relogio") || s.includes("ampulheta") || s.includes("sands")) return "sands";
                if (s === "4" || s.includes("copo") || s.includes("calice") || s.includes("goblet")) return "goblet";
                if (s === "5" || s.includes("tiara") || s.includes("coroa") || s.includes("circlet")) return "circlet";
            } else if (g === "hsr") {
                if (s === "1" || s.includes("cabeca") || s.includes("head")) return "head";
                if (s === "2" || s.includes("mao") || s.includes("maos") || s.includes("hands")) return "hands";
                if (s === "3" || s.includes("corpo") || s.includes("body")) return "body";
                if (s === "4" || s.includes("pe") || s.includes("pes") || s.includes("bota") || s.includes("feet")) return "feet";
                if (s === "5" || s.includes("esfera") || s.includes("sphere")) return "planar_sphere";
                if (s === "6" || s.includes("corda") || s.includes("rope")) return "link_rope";
            } else if (g === "zzz") {
                for (let i = 1; i <= 6; i++) {
                    if (s === String(i) || s.includes(`disco${i}`) || s.includes(`disk${i}`) || s.includes(`slot${i}`)) {
                        return `slot_${i}`;
                    }
                }
            }

            // Mapeamento genérico
            if (s.includes("corpo") || s.includes("body")) return "body";
            if (s.includes("bota") || s.includes("pes") || s.includes("feet")) return "feet";
            if (s.includes("esfera") || s.includes("sphere")) return "planar_sphere";
            if (s.includes("corda") || s.includes("rope")) return "link_rope";
            if (s.includes("areia") || s.includes("ampulheta") || s.includes("sands")) return "sands";
            if (s.includes("copo") || s.includes("calice") || s.includes("goblet")) return "goblet";
            if (s.includes("tiara") || s.includes("circlet")) return "circlet";
            if (s.includes("flor") || s.includes("flower")) return "flower";
            if (s.includes("pena") || s.includes("plume")) return "plume";

            return s;
        }

        function normalizeStatTerm(str) {
            if (!str) return "";
            let s = String(str).toLowerCase()
                .normalize("NFD").replace(/[\u0300-\u036f]/g, "")
                .replace(/\([^)]*\)/g, "") // Remove números entre parênteses ex: (46.6%)
                .replace(/[0-9.,%+]/g, "")
                .replace(/[\.\-_/]+/g, " ")
                .replace(/\s+/g, " ")
                .trim();

            if (s === "anything" || s === "any" || s.includes("qualquer") || s === "flex" || s === "flexible") return "anything";
            // Ordem estrita: Energia / EHR / RES / Perfuração ANTES de 'taxa'/'rate' (evita colisão com crit_rate!)
            if (s.includes("recarga") || s.includes("recharge") || s.includes("regen") || s.includes("recup") || s.includes("energia") || s.includes("energy") || s === "er" || s === "err") return "er";
            if (s.includes("acerto de efeito") || s.includes("acerto efeito") || s.includes("effect hit") || s === "ehr") return "ehr";
            if (s.includes("resistencia") || s.includes("res efeito") || s.includes("res a efeito") || s.includes("effect res") || s === "res") return "res";
            if (s.includes("perfura") || s.includes("pen ratio") || s.includes("pen rate") || /\bpen\b/.test(s)) return "pen";
            if (s.includes("quebra") || s.includes("break") || s === "be") return "break";
            if (s.includes("proficiencia de anomalia") || s.includes("prof anomalia") || s.includes("anomaly prof") || s === "ap") return "anomaly_prof";
            if (s.includes("maestria de anomalia") || s.includes("maest anomalia") || s.includes("controle de anomalia") || s.includes("anomaly mastery") || s === "am") return "anomaly_mastery";
            if (s.includes("prof") || s.includes("elemental mastery") || s.includes("maestria elemental") || s === "em") return "em";
            if (s.includes("taxa crit") || s.includes("crit rate") || s.includes("chance de crit") || s.includes("chance crit") || s === "cr") return "crit_rate";
            if (s.includes("dano crit") || s.includes("crit dmg") || s.includes("crit damage") || s.includes("dano crt") || s === "cd" || s === "cdmg") return "crit_dmg";
            if (s.includes("crit")) return "crit";
            if (s.includes("cura") || s.includes("healing")) return "healing";
            if (s.includes("impact") || s.includes("impacto")) return "impact";
            if (s.includes("vel") || s.includes("spd") || s.includes("speed")) return "speed";
            if (s.includes("dano") || s.includes("bonus") || s.includes("dmg")) return "elemental_dmg";
            if (s.includes("atq") || s.includes("atk") || s.includes("ataque")) return "atk";
            if (s.includes("pv") || s.includes("hp") || s.includes("vida")) return "hp";
            if (s.includes("def") || s.includes("defesa")) return "def";

            return s;
        }
        
        let scoreTotal = 0;
        let scoreMax = 100;
        let feedbackBullets = [];
        
        let html = "";
        
        // ==========================================
        // 1. AVALIAÇÃO DE ARMA / CONE / W-ENGINE (25 pts)
        // ==========================================
        const rawPlayerWeapon = build.weapon || "Não informado";
        const cleanPlayerWeapon = (build.weapon_clean || rawPlayerWeapon).replace(/\(Nv\..*?\)/gi, "").replace(/\(R[1-5]\)/gi, "").replace(/\(Sobreposição \d\)/gi, "").trim();
        const weaponEval = compEval?.weapon || null;
        const recommendedWeapons = weaponEval
            ? (isEn ? (weaponEval.weapons_en || []) : (weaponEval.weapons_pt || []))
            : (target.weapons && target.weapons.length > 0 ? target.weapons : (target.weapon !== "Não informado" ? [target.weapon] : []));
        
        let weaponMatchTier = 0; // 0: None, 1: Bis (1st), 2: Alternate, 3: Viable
        let weaponScore = 0;
        if (weaponEval) {
            weaponMatchTier = Number(weaponEval.tier || 0);
            weaponScore = Number(weaponEval.score || 0);
        } else if (recommendedWeapons.length > 0 && cleanPlayerWeapon && cleanPlayerWeapon !== "Não informado") {
            if (checkFuzzyMatch(cleanPlayerWeapon, recommendedWeapons[0])) {
                weaponMatchTier = 1;
                weaponScore = 25;
            } else if (recommendedWeapons.slice(1).some(w => checkFuzzyMatch(cleanPlayerWeapon, w))) {
                weaponMatchTier = 2;
                weaponScore = 20;
            } else if (cleanPlayerWeapon.length > 3) {
                weaponMatchTier = 3;
                weaponScore = 12;
            }
        }
        
        const displayTargetWeapon = weaponEval
            ? (isEn ? weaponEval.bis_name_en : weaponEval.bis_name_pt)
            : (target.weapon || (isEn ? "Not available" : "Não informado"));

        // Arma, conjunto e main stat dentro do meta não ganham selo nem linha de diagnóstico
        let weaponBadgeHtml = "";
        if (weaponMatchTier === 3) {
            weaponBadgeHtml = `<span class="comparison-badge warning"><i class="fa-solid fa-triangle-exclamation"></i> ${t("comp_badge_alt", "Alternativa")}</span>`;
            feedbackBullets.push(isEn 
                ? `<strong>Weapon:</strong> Viable alternative. BiS: <em>${escapeHtml(displayTargetWeapon || 'BiS weapon')}</em>.`
                : `<strong>Arma:</strong> Alternativa viável. BiS: <em>${escapeHtml(displayTargetWeapon || 'arma BiS')}</em>.`);
        } else if (weaponMatchTier === 0) {
            weaponBadgeHtml = `<span class="comparison-badge mismatch"><i class="fa-solid fa-xmark"></i> ${t("comp_badge_sub", "Subótimo")}</span>`;
            feedbackBullets.push(isEn 
                ? `<strong>Weapon:</strong> Off-meta. Target: <em>${escapeHtml(displayTargetWeapon || 'recommended weapon')}</em>.`
                : `<strong>Arma:</strong> Fora do meta. Alvo: <em>${escapeHtml(displayTargetWeapon || 'arma recomendada')}</em>.`);
        }
        scoreTotal += weaponScore;
        
        html += `
            <tr class="comparison-section-header"><td colspan="3"><i class="fa-solid fa-shield-halved" style="margin-right: 6px; color: var(--color-hsr);"></i> ${t("comp_sec_equip", "Equipamentos e Conjuntos")}</td></tr>
            <tr>
                <td class="comparison-row-title"><i class="fa-solid fa-wand-magic-sparkles" style="margin-right: 6px; opacity: 0.7;"></i> ${t("comp_weapon", "Arma / Cone")}</td>
                <td>
                    <div style="display: flex; flex-direction: column; gap: 3px;">
                        <span style="font-weight: 600; color: var(--text-primary);">${escapeHtml(rawPlayerWeapon)}</span>
                        ${weaponBadgeHtml}
                    </div>
                </td>
                <td class="comparison-val-target">
                    <strong style="color: var(--text-primary);">${escapeHtml(displayTargetWeapon)}</strong>
                    ${recommendedWeapons.length > 1 ? `<div style="font-size: var(--fs-label); color: var(--text-muted); margin-top: 2px;">+ ${recommendedWeapons.length - 1} ${isEn ? "viable options" : "opções viáveis"}</div>` : ''}
                </td>
            </tr>
        `;
        
        // ==========================================
        // 2. AVALIAÇÃO DE CONJUNTOS / SETS (25 pts)
        // ==========================================
        const playerSets = build.sets || [];
        const setEval = compEval?.sets || null;

        const currentSetsStr = playerSets.join(" + ") || (isEn ? "No active set bonus" : "Nenhum conjunto ativo");
        const recommendedSets = setEval
            ? (isEn ? (setEval.sets_en || []) : (setEval.sets_pt || []))
            : (target.all_sets && target.all_sets.length > 0 ? target.all_sets : (target.sets && target.sets[0] !== "Não informado" ? target.sets : []));
        const bisSetDisplay = setEval
            ? (isEn ? setEval.bis_set_en : setEval.bis_set_pt)
            : (target.sets && target.sets[0] !== "Não informado" ? target.sets.join(" / ") : "Não informado");
        const bisPlanarDisplay = setEval
            ? (isEn ? setEval.bis_planar_en : setEval.bis_planar_pt)
            : "";
        const targetSetsStr = bisPlanarDisplay && bisPlanarDisplay !== bisSetDisplay
            ? `${bisSetDisplay} <span style="opacity:0.6;">+</span> ${escapeHtml(bisPlanarDisplay)}`
            : bisSetDisplay;
        
        let setMatchTier = 0; // 0: None, 1: 4p Bis, 2: 2p+2p / Sub, 3: Active
        let setScore = 0;
        if (setEval) {
            setMatchTier = Number(setEval.tier || 0);
            setScore = Number(setEval.score || 0);
        } else if (playerSets.length > 0 && recommendedSets.length > 0) {
            const hasBisMatch = playerSets.some(pS => checkFuzzyMatch(pS, recommendedSets[0]));
            const hasAnyRecMatch = playerSets.some(pS => recommendedSets.some(rS => checkFuzzyMatch(pS, rS)));
            const has4p = playerSets.some(pS => /4\s*(?:peças|pecas|p\b|-pc)/i.test(pS));
            const has2p = playerSets.some(pS => /2\s*(?:peças|pecas|p\b|-pc)/i.test(pS));
            
            if (hasBisMatch && has4p) {
                setMatchTier = 1;
                setScore = 25;
            } else if (hasAnyRecMatch) {
                setMatchTier = 2;
                setScore = 20;
            } else if (has4p || has2p) {
                setMatchTier = 3;
                setScore = 12;
            }
        }
        
        let setBadgeHtml = "";
        if (setMatchTier === 3) {
            setBadgeHtml = `<span class="comparison-badge warning"><i class="fa-solid fa-triangle-exclamation"></i> ${t("comp_badge_set_alt", "Alternativo")}</span>`;
            feedbackBullets.push(isEn 
                ? `<strong>Set:</strong> Alternative active. BiS: <em>${escapeHtml(bisSetDisplay || 'meta 4p')}</em>.`
                : `<strong>Conjunto:</strong> Alternativo ativo. BiS: <em>${escapeHtml(bisSetDisplay || 'set 4p BiS')}</em>.`);
        } else if (setMatchTier === 0) {
            setBadgeHtml = `<span class="comparison-badge mismatch"><i class="fa-solid fa-xmark"></i> ${t("comp_badge_set_inc", "Incompleto")}</span>`;
            feedbackBullets.push(isEn 
                ? `<strong>Set:</strong> No meta set bonus active.`
                : `<strong>Conjunto:</strong> Sem bônus de set meta ativo.`);
        }
        scoreTotal += setScore;
        
        html += `
            <tr>
                <td class="comparison-row-title"><i class="fa-solid fa-gem" style="margin-right: 6px; opacity: 0.7;"></i> ${t("comp_sets", "Conjuntos")}</td>
                <td>
                    <div style="display: flex; flex-direction: column; gap: 3px;">
                        <span style="font-weight: 500; color: var(--text-primary);">${currentSetsStr}</span>
                        ${setBadgeHtml}
                    </div>
                </td>
                <td class="comparison-val-target">
                    <strong style="color: var(--text-primary);">${targetSetsStr}</strong>
                    ${recommendedSets.length > 1 ? `<div style="font-size: var(--fs-label); color: var(--text-muted); margin-top: 2px;">+ ${isEn ? "viable 2p/planar options" : "combinações 2p/planares"}</div>` : ''}
                </td>
            </tr>
        `;
        
        // ==========================================
        // 3. ATRIBUTOS PRINCIPAIS POR SLOT (30 pts)
        // ==========================================
        const backendSlots = Array.isArray(compEval?.slots) && compEval.slots.length > 0 ? compEval.slots : null;
        const targetStatsKeys = backendSlots ? backendSlots.map(s => s.slot) : Object.keys(target.stats || {});
        
        if (targetStatsKeys.length > 0) {
            html += `
                <tr class="comparison-section-header"><td colspan="3"><i class="fa-solid fa-bullseye" style="margin-right: 6px; color: #f59e0b;"></i> ${t("comp_sec_main", "Atributos Principais por Slot (Main Stats)")}</td></tr>
            `;
            
            const pointsPerSlot = 30 / targetStatsKeys.length;
            let slotIssues = [];
            
            if (backendSlots) {
                scoreTotal += Number(compEval.slots_score || 0);
                slotIssues = Array.isArray(compEval.slot_issues) ? [...compEval.slot_issues] : [];
                backendSlots.forEach(sl => {
                    const playerVal = sl.player_main || (isEn ? "Not equipped" : "Não equipado");
                    const displaySlotTarget = isEn ? (sl.target_en || sl.target_pt) : (sl.target_pt || sl.target_en);
                    let statClass = "comparison-mismatch";
                    let slotBadgeHtml = "";
                    if (sl.status === "flex" || sl.status === "ideal") {
                        statClass = "comparison-match";
                    } else if (sl.status === "valid") {
                        statClass = "comparison-warning";
                        slotBadgeHtml = `<span class="comparison-badge warning" style="margin-left: 6px;"><i class="fa-solid fa-check-double"></i> ${t("comp_badge_slot_valid", "Válido")}</span>`;
                    } else if (sl.status === "empty") {
                        slotBadgeHtml = `<span class="comparison-badge mismatch" style="margin-left: 6px;"><i class="fa-solid fa-circle-question"></i> ${t("comp_badge_slot_empty", "Vazio")}</span>`;
                    } else {
                        slotBadgeHtml = `<span class="comparison-badge mismatch" style="margin-left: 6px;"><i class="fa-solid fa-xmark"></i> ${t("comp_badge_slot_mismatch", "Incompatível")}</span>`;
                    }
                    html += `
                        <tr>
                            <td class="comparison-row-title">• ${escapeHtml(sl.slot)}</td>
                            <td class="${statClass}">
                                <div style="display: flex; align-items: center; justify-content: space-between;">
                                    <span>${escapeHtml(playerVal)}</span>
                                    ${slotBadgeHtml}
                                </div>
                            </td>
                            <td class="comparison-val-target">${displaySlotTarget}</td>
                        </tr>
                    `;
                });
            } else {
                targetStatsKeys.forEach(key => {
                    let playerVal = isEn ? "Not equipped" : "Não equipado";
                    let statClass = "comparison-mismatch";
                    let slotBadgeHtml = "";
                    
                    const matchedPiece = (build.pieces || []).find(p => {
                        const pKey = getUnifiedSlotKey(p.slot, activeInspectGame);
                        const tKey = getUnifiedSlotKey(key, activeInspectGame);
                        return (pKey && tKey && pKey === tKey) || p.slot.toLowerCase().trim().includes(key.toLowerCase().trim()) || key.toLowerCase().trim().includes(p.slot.toLowerCase().trim());
                    });
                    
                    if (matchedPiece && matchedPiece.main) {
                        playerVal = matchedPiece.main;
                        const rawTargetSlot = String(target.stats[key] || "");
                        const targetValLower = rawTargetSlot.toLowerCase();
                        const options = targetValLower.split(/[=/>|]|\bou\b/).map(s => s.trim()).filter(Boolean);
                        
                        const mainNorm = normalizeStatTerm(matchedPiece.main);
                        const hasFlexMarker = /\b(?:anything|any|qualquer|flex(?:ible|ivel)?)\b/i.test(
                            rawTargetSlot.normalize("NFD").replace(/[\u0300-\u036f]/g, "")
                        );
                        const isWildcardTarget = hasFlexMarker || options.some(opt => normalizeStatTerm(opt) === "anything");

                        const firstOptNorm = normalizeStatTerm(options[0] || "");
                        const isFirstMatch = isWildcardTarget || (firstOptNorm && (mainNorm === firstOptNorm || (firstOptNorm === "crit" && mainNorm.startsWith("crit"))));
                        const isAnyMatch = isFirstMatch || options.slice(1).some(opt => {
                            const optNorm = normalizeStatTerm(opt);
                            return optNorm && (mainNorm === optNorm || (optNorm === "crit" && mainNorm.startsWith("crit")));
                        });
                        
                        if (isFirstMatch) {
                            scoreTotal += pointsPerSlot;
                            statClass = "comparison-match";
                        } else if (isAnyMatch) {
                            scoreTotal += pointsPerSlot * 0.75;
                            statClass = "comparison-warning";
                            slotBadgeHtml = `<span class="comparison-badge warning" style="margin-left: 6px;"><i class="fa-solid fa-check-double"></i> ${t("comp_badge_slot_valid", "Válido")}</span>`;
                        } else {
                            statClass = "comparison-mismatch";
                            slotBadgeHtml = `<span class="comparison-badge mismatch" style="margin-left: 6px;"><i class="fa-solid fa-xmark"></i> ${t("comp_badge_slot_mismatch", "Incompatível")}</span>`;
                            slotIssues.push(`${key} (${rawTargetSlot})`);
                        }
                    } else {
                        slotBadgeHtml = `<span class="comparison-badge mismatch" style="margin-left: 6px;"><i class="fa-solid fa-circle-question"></i> ${t("comp_badge_slot_empty", "Vazio")}</span>`;
                        slotIssues.push(key);
                    }
                    
                    const displaySlotTarget = isEn
                        ? String(target.stats[key] || "").replace(/Qualquer\s*\(Flex\)/gi, "Any (Flex)")
                        : String(target.stats[key] || "");
                    html += `
                        <tr>
                            <td class="comparison-row-title">• ${key}</td>
                            <td class="${statClass}">
                                <div style="display: flex; align-items: center; justify-content: space-between;">
                                    <span>${escapeHtml(playerVal)}</span>
                                    ${slotBadgeHtml}
                                </div>
                            </td>
                            <td class="comparison-val-target">${displaySlotTarget}</td>
                        </tr>
                    `;
                });
            }
            
            if (slotIssues.length > 0) {
                feedbackBullets.push(isEn ? `<strong>Main Stats:</strong> Replace: <em>${slotIssues.map(escapeHtml).join(", ")}</em>.` : `<strong>Main Stats:</strong> Trocar: <em>${slotIssues.map(escapeHtml).join(", ")}</em>.`);
            }
        }
        
        // ==========================================
        // 4. GRÁFICO RADAR DE BENCHMARKS META (20 pts — substitui linhas planas na tabela)
        // ==========================================
        if (metaRadar && ((metaRadar.axes && metaRadar.axes.length > 0) || (metaRadar.flex_notes && metaRadar.flex_notes.length > 0))) {
            renderMetaRadarChart(metaRadar, activeInspectGame);
            const radarSummary = metaRadar.summary || {};
            scoreTotal += Number(radarSummary.benchmark_score_20 || 0);

            const lagging = (metaRadar.axes || []).filter(ax => ax.status === "low" || ax.status === "close");
            if (lagging.length > 0) {
                const lagNames = lagging.slice(0, 3).map(ax => {
                    const lbl = isEn ? (ax.label_en || ax.label_pt) : (ax.label_pt || ax.label_en);
                    if ((ax.tags || []).includes("in_combat")) {
                        return isEn
                            ? `${lbl} (${ax.actual_display} OOC / in-combat target)`
                            : `${lbl} (${ax.actual_display} na tela — meta em combate)`;
                    }
                    return ax.diff_display ? `${lbl} (${ax.diff_display})` : lbl;
                });
                feedbackBullets.push(
                    isEn
                        ? `<strong>Radar:</strong> Needs more: <em>${lagNames.map(escapeHtml).join(", ")}</em>.`
                        : `<strong>Radar:</strong> Subir: <em>${lagNames.map(escapeHtml).join(", ")}</em>.`
                );
            }
        } else {
            renderMetaRadarChart(null, activeInspectGame);
        }
        
        rowsContainer.innerHTML = html;
        
        // ==========================================
        // 5. RENDERIZA CARD DE SCORE EXECUTIVO
        // ==========================================
        const finalScorePct = Math.min(100, Math.max(0, Math.round(scoreTotal)));
        
        if (scoreCard && tierBadge && scorePctEl && scoreBar && feedbackList) {
            scoreCard.style.display = "block";
            if (window.UiMotion?.animateCountUp) {
                window.UiMotion.animateCountUp(scorePctEl, finalScorePct, { duration: 240, decimals: 0, suffix: "%" });
            } else {
                scorePctEl.textContent = `${finalScorePct}%`;
            }
            scoreBar.style.width = `${finalScorePct}%`;
            const panelCompare = document.getElementById("panel-compare");
            if (panelCompare) {
                panelCompare.classList.remove("is-radar-reveal");
                void panelCompare.offsetWidth;
                panelCompare.classList.add("is-radar-reveal");
            }
            
            if (finalScorePct >= 85) {
                tierBadge.textContent = "S-Tier";
                tierBadge.style.background = "rgba(16, 185, 129, 0.2)";
                tierBadge.style.color = "#10b981";
                tierBadge.style.borderColor = "#10b981";
                scorePctEl.style.color = "#10b981";
                scoreBar.style.background = "linear-gradient(90deg, #10b981, #059669)";
            } else if (finalScorePct >= 70) {
                tierBadge.textContent = "A-Tier";
                tierBadge.style.background = "rgba(56, 189, 248, 0.2)";
                tierBadge.style.color = "#38bdf8";
                tierBadge.style.borderColor = "#38bdf8";
                scorePctEl.style.color = "#38bdf8";
                scoreBar.style.background = "linear-gradient(90deg, #38bdf8, #0284c7)";
            } else if (finalScorePct >= 50) {
                tierBadge.textContent = "B-Tier";
                tierBadge.style.background = "rgba(245, 158, 11, 0.2)";
                tierBadge.style.color = "#f59e0b";
                tierBadge.style.borderColor = "#f59e0b";
                scorePctEl.style.color = "#f59e0b";
                scoreBar.style.background = "linear-gradient(90deg, #f59e0b, #d97706)";
            } else {
                tierBadge.textContent = "C-Tier";
                tierBadge.style.background = "rgba(239, 68, 68, 0.2)";
                tierBadge.style.color = "#ef4444";
                tierBadge.style.borderColor = "#ef4444";
                scorePctEl.style.color = "#ef4444";
                scoreBar.style.background = "linear-gradient(90deg, #ef4444, #b91c1c)";
            }
            
            if (!feedbackBullets.length) feedbackBullets.push(isEn ? "Nothing off target." : "Nada fora da meta.");
            feedbackList.innerHTML = feedbackBullets.map(b => `<div style="display: flex; gap: 6px; align-items: flex-start;"><span style="color: var(--color-hsr);">•</span> <span>${b}</span></div>`).join("");
        }
        
    } catch(err) {
        if (err?.name === "AbortError" || reqId !== _compareReqId) return;
        console.error("Erro ao carregar comparação de builds:", err);
        const safeCharName = (activeInspectChar?.name || "").replace(/'/g, "\\'");
        rowsContainer.innerHTML = `
            <tr>
                <td colspan="3" style="padding: 30px 15px; text-align: center;">
                    <div style="max-width: 420px; margin: 0 auto; color: var(--text-secondary);">
                        <i class="fa-solid fa-circle-exclamation fa-2x" style="color: #ef4444; margin-bottom: 10px;"></i>
                        <h4 style="margin: 0 0 6px 0; font-size: var(--fs-body); color: #f87171;">${isEn ? "Failed to Load Metagame Comparison" : "Não foi possível carregar o comparativo de metagame"}</h4>
                        <p style="font-size: var(--fs-body); color: var(--text-muted); line-height: 1.4; margin-bottom: 14px;">
                            ${isEn ? "Could not retrieve meta targets or player build. Please check your connection." : "Não foi possível consultar os alvos do meta ou os dados do personagem. Verifique sua conexão e tente novamente."}
                        </p>
                        <sakuga-button class="sk-sm sk-accent-danger" onclick="loadBuildComparison()">
                            <i class="fa-solid fa-arrow-rotate-right"></i> ${isEn ? "Try Again" : "Tentar de novo"}
                        </sakuga-button>
                    </div>
                </td>
            </tr>
        `;
    }
}


// ==========================================
// GERADOR DE CARD DE COMPARATIVO DE BUILD (PNG)
// ==========================================

window.generateAndOpenDiffCardModal = async function() {
    const cData = window.currentDiffDataCache;
    if (!cData) {

    showToast(isEn ? "No comparison selected to generate card." : "Nenhum comparativo selecionado para gerar card.");
        return;
    }

    const modal = document.getElementById("modal-export-diff-card");
    const container = document.getElementById("diff-card-preview-container");
    const downloadBtn = document.getElementById("btn-download-diff-card-png");
    const copyBtn = document.getElementById("btn-copy-diff-card-png");

    if (!modal || !container) return;

    modal.style.display = "flex";
    container.innerHTML = `<p style="color: var(--text-muted); padding: 40px; font-size: var(--fs-body);"><i class="fa-solid fa-spinner fa-spin fa-2x" style="color: var(--game-accent); margin-bottom: 12px; display: block;"></i> ${window.isEn ? "Rendering card..." : "Gerando card..."}</p>`;

    try {
        const canvas = await generateDiffCardCanvas(cData);
        container.innerHTML = "";
        
        const img = document.createElement("img");
        img.src = canvas.toDataURL("image/png");
        img.style.maxWidth = "100%";
        img.style.maxHeight = "60vh";
        container.appendChild(img);

        if (downloadBtn) {
            downloadBtn.href = img.src;

        downloadBtn.download = `comparison_${(cData.name || (isEn ? 'character' : 'personagem')).toLowerCase().replace(/\s+/g, '_')}.png`;
        }

        if (copyBtn) {
            copyBtn.onclick = async () => {
                try {
                    canvas.toBlob(async (blob) => {
                        if (!blob) throw new Error("Falha ao criar blob.");
                        await navigator.clipboard.write([new ClipboardItem({ 'image/png': blob })]);
                        if (typeof copyBtn.done === "function") copyBtn.done();
                        showToast("Card de comparativo copiado para a área de transferência!", "success");
                    });
                } catch (err) {
                    showToast("Erro ao copiar imagem: " + err.message, "error");
                }
            };
        }
    } catch (err) {
        console.error("Erro ao gerar card:", err);
        container.innerHTML = `<p style="color: #ef4444; padding: 20px;"><i class="fa-solid fa-triangle-exclamation"></i> ${window.isEn ? "An error occurred while generating the comparison card:" : "Ocorreu um erro ao gerar o card da comparação:"} ${escapeHtml(err.message)}</p>`;
    }
};

// Comparativo em Canvas 2400×1350: arma, habilidades e atributos à esquerda; peças (antes ➔ depois) à direita
async function generateDiffCardCanvas(cData) {
    const kit = window.CanvasKit;
    const { INK, font, drawText } = kit;
    const en = Boolean(window.isEn);
    const say = (pt, enText) => (en ? enText : pt);
    const lvl = window.t("lvl_short", say("Nv.", "Lv."));
    const { accent, name: brandName } = kit.brand(window.currentGameIdHistory);
    const base = cData.base || {};
    const target = cData.target || {};
    const weaponOf = (side) => side.weapon || { name: side.weapon_name, level: side.weapon_level, icon: side.weapon_icon };
    const weapons = [weaponOf(base), weaponOf(target)];
    const skillOf = (side, key) => (side.skills || []).find((x) => (x.name || x.skill_name) === key) || null;
    const skills = listUniqueSkillKeys(base.skills, target.skills).slice(0, 6)
        .map((key) => ({ key, before: skillOf(base, key), after: skillOf(target, key) }));
    const statKeys = listUniqueDictKeys(base.stats, target.stats).slice(0, 10);
    const pairs = buildRelicSlotPairs(base.relics, target.relics).slice(0, 6);
    const [{ canvas, ctx }, portrait, weaponIcons, skillIcons, relicIcons] = await Promise.all([
        kit.createCard(),
        kit.loadImage(cData.icon),
        Promise.all(weapons.map((w) => kit.loadImage(w.icon))),
        Promise.all(skills.map((s) => kit.loadImage((s.after || s.before).icon))),
        Promise.all(pairs.map((p) => Promise.all([kit.loadImage(p.base?.icon), kit.loadImage(p.target?.icon)]))),
    ]);

    kit.drawPortrait(ctx, portrait, kit.MARGIN, 42, 120, 120, accent);
    kit.drawHeader(ctx, {
        accent,
        kicker: `${brandName}  ·  ${say("COMPARATIVO DE BUILD", "BUILD COMPARISON")}`,
        title: formatCharacterName(cData.name || say("Personagem", "Character")),
        subtitle: [`${cData.rarity || 5}★`, cData.element ? formatElementDisplayName(cData.element) : ""].filter(Boolean).join("  ·  "),
        maxWidth: 1300,
        x: 198,
    });
    const scoreBefore = Number(base.score) || 0;
    const scoreAfter = Number(target.score) || 0;
    const scoreDiff = Number(cData.diffs?.score_diff ?? scoreAfter - scoreBefore) || 0;
    const kpiColor = scoreDiff > 0 ? INK.green : scoreDiff < 0 ? INK.red : accent;
    kit.drawKpi(ctx, 1800, 44, 540, 118, { label: "ROLL VALUE", value: `${scoreBefore ? `${scoreBefore}% ➔ ` : ""}${scoreAfter}%`, color: kpiColor });
    if (scoreDiff) kit.drawStamp(ctx, `${scoreDiff > 0 ? "+" : ""}${scoreDiff.toFixed(1)}%`, 2324, 54, { color: kpiColor, align: "right", size: 18 });

    const colW = 1128;
    const leftX = kit.MARGIN;
    const panel = (x, y, h, title) => {
        kit.drawChamferRect(ctx, x, y, colW, h, { cut: 16 });
        drawText(ctx, title.toUpperCase(), x + 24, y + 38, { font: font(800, 20), color: accent });
    };

    // Arma
    panel(leftX, 194, 166, say("Arma", "Weapon"));
    weapons.forEach((w, i) => {
        const x = leftX + 24 + i * 560;
        kit.drawPortrait(ctx, weaponIcons[i], x, 252, 88, 88);
        drawText(ctx, w.name ? gameName(w.name) : say("Nenhuma", "None"), x + 106, 292, { font: font(800, 24), color: i ? INK.text : INK.muted, maxWidth: 380 });
        if (w.name) drawText(ctx, `${lvl} ${w.level || 1}`, x + 106, 326, { font: font(600, 20), color: i ? INK.green : INK.muted });
    });
    drawText(ctx, "➔", leftX + 544, 306, { font: font(900, 32), color: accent, align: "center" });

    // Habilidades
    panel(leftX, 376, 236, say("Habilidades", "Skills"));
    if (!skills.length) drawText(ctx, say("Sem dados de habilidades.", "No skill data."), leftX + 24, 480, { font: font(600, 22), color: INK.muted });
    skills.forEach((skill, i) => {
        const x = leftX + 24 + (i % 2) * 546;
        const y = 428 + Math.floor(i / 2) * 58;
        const before = Number(skill.before?.level ?? skill.before?.lvl) || 0;
        const after = Number(skill.after?.level ?? skill.after?.lvl) || 0;
        ctx.fillStyle = INK.surface2;
        ctx.fillRect(x, y, 534, 50);
        if (skillIcons[i]) ctx.drawImage(skillIcons[i], x + 8, y + 7, 36, 36);
        const changed = before && before !== after;
        const w = drawText(ctx, `${changed ? `${before} ➔ ` : ""}${lvl} ${after}`, x + 520, y + 33, { font: font(800, 20), color: changed ? (after > before ? INK.green : INK.red) : INK.text, align: "right" });
        drawText(ctx, skill.key, x + 56, y + 33, { font: font(600, 20), color: INK.muted, maxWidth: 440 - w });
    });

    // Atributos
    panel(leftX, 628, 656, say("Atributos finais", "Final stats"));
    if (!statKeys.length) drawText(ctx, say("Sem atributos registrados.", "No stats recorded."), leftX + 24, 740, { font: font(600, 22), color: INK.muted });
    const statH = Math.min(76, 588 / Math.max(1, statKeys.length));
    statKeys.forEach((key, i) => {
        const y = 682 + i * statH;
        const mid = y + (statH - 8) / 2 + 8;
        const before = base.stats?.[key] === undefined ? "" : String(base.stats[key]);
        const after = target.stats?.[key] === undefined ? "—" : String(target.stats[key]);
        const delta = parseFloat(after.replace(/[^0-9.-]/g, "")) - parseFloat(before.replace(/[^0-9.-]/g, ""));
        ctx.fillStyle = INK.surface2;
        ctx.fillRect(leftX + 24, y, colW - 48, statH - 8);
        drawText(ctx, statLabel(key), leftX + 42, mid, { font: font(600, 22), color: INK.muted, maxWidth: 440 });
        drawText(ctx, before && before !== after ? `${before} ➔ ${after}` : after, leftX + 900, mid, { font: font(800, 22), align: "right", maxWidth: 400 });
        const text = delta ? `${delta > 0 ? "+" : ""}${Number(delta.toFixed(1))}${after.includes("%") ? "%" : ""}` : "=";
        drawText(ctx, text, leftX + colW - 42, mid, { font: font(800, 22), color: delta > 0 ? INK.green : delta < 0 ? INK.red : INK.muted, align: "right" });
    });

    // Peças
    const rightX = leftX + colW + 24;
    panel(rightX, 194, 1090, `${say("Peças", "Gear")}  ·  ${say("antes ➔ depois", "before ➔ after")}`);
    if (!pairs.length) drawText(ctx, say("Sem peças registradas.", "No gear recorded."), rightX + 24, 300, { font: font(600, 22), color: INK.muted });
    const pieceH = Math.min(200, 1032 / Math.max(1, pairs.length));
    const drawPiece = (piece, icon, x, y, w, color) => {
        kit.drawPortrait(ctx, icon, x, y, 76, 76);
        drawText(ctx, piece?.name ? gameName(piece.name) : say("Vazio", "Empty"), x + 90, y + 22, { font: font(700, 19), color, maxWidth: w - 90 });
        drawText(ctx, statLabel(piece?.main || ""), x + 90, y + 50, { font: font(800, 19), color: INK.gold, maxWidth: w - 90 });
        const subW = (w - 90) / 2;
        parseSubstats(piece?.sub, piece?.substats_detail).slice(0, 4).forEach((sub, i) => {
            const text = `${statLabel(sub.text)}${sub.procs >= 1 ? ` (+${sub.procs})` : ""}`;
            drawText(ctx, text, x + 90 + (i % 2) * subW, y + 76 + Math.floor(i / 2) * 25, { font: font(600, 16), color: sub.isCrit ? INK.gold : INK.muted, maxWidth: subW - 4 });
        });
    };
    pairs.forEach((pair, i) => {
        const y = 244 + i * pieceH;
        const swapped = Boolean(pair.base?.name && pair.target?.name && (pair.base.name !== pair.target.name || pair.base.main !== pair.target.main));
        const w = colW - 48;
        kit.drawChamferRect(ctx, rightX + 24, y, w, pieceH - 10, { cut: 10, fill: INK.surface2, stroke: swapped ? accent : INK.border });
        drawText(ctx, (/^\d+$/.test(pair.slot) ? `Slot ${pair.slot}` : window.translateSlotText(pair.slot)).toUpperCase(), rightX + 40, y + 28, { font: font(800, 17), color: INK.muted, maxWidth: 600 });
        drawText(ctx, swapped ? say("TROCADA", "SWAPPED") : say("MANTIDA", "KEPT"), rightX + w + 8, y + 28, { font: font(800, 17), color: swapped ? accent : INK.muted, align: "right" });
        if (swapped) {
            const half = (w - 80) / 2;
            drawPiece(pair.base, relicIcons[i][0], rightX + 40, y + 42, half, INK.muted);
            drawText(ctx, "➔", rightX + 24 + w / 2, y + 90, { font: font(900, 28), color: accent, align: "center" });
            drawPiece(pair.target, relicIcons[i][1], rightX + 24 + w / 2 + 24, y + 42, half, INK.text);
        } else {
            drawPiece(pair.target?.name ? pair.target : pair.base, relicIcons[i][1] || relicIcons[i][0], rightX + 40, y + 42, w - 32, INK.text);
        }
    });
    kit.drawFooter(ctx);
    return canvas;
}

function listUniqueSkillKeys(arrA, arrB) {
    const set = new Set();
    (arrA || []).forEach(x => { if (x && (x.name || x.skill_name)) set.add(x.name || x.skill_name); });
    (arrB || []).forEach(x => { if (x && (x.name || x.skill_name)) set.add(x.name || x.skill_name); });
    return Array.from(set);
}

function listUniqueDictKeys(dictA, dictB) {
    const set = new Set();
    Object.keys(dictA || {}).forEach(k => set.add(k));
    Object.keys(dictB || {}).forEach(k => set.add(k));
    return Array.from(set);
}

window.loadPromoCodes = async (gameId = "hsr") => {
    const container = document.getElementById("tab-codes-body");
    if (!container) return;
    container.innerHTML = `
        <div style="margin-bottom: 24px;">
            <div style="display: flex; align-items: center; gap: 8px; margin-bottom: 12px;">
                <div class="skeleton-line" style="width: 220px; height: 16px;"></div>
            </div>
            <div style="display: flex; flex-direction: column; gap: 12px;">
                ${[1, 2, 3].map(() => `
                    <div class="skeleton-code-card">
                        <div>
                            <div style="display: flex; align-items: center; gap: 10px;">
                                <div class="skeleton-box" style="width: 140px; height: 28px; "></div>
                                <div class="skeleton-box" style="width: 75px; height: 22px; "></div>
                            </div>
                            <div class="skeleton-line" style="width: 200px; height: 12px; margin-top: 8px;"></div>
                            <div class="skeleton-line" style="width: 100px; height: 10px; margin-top: 4px;"></div>
                        </div>
                        <div class="skeleton-box" style="width: 110px; height: 34px; "></div>
                    </div>
                `).join("")}
            </div>
        </div>
    `;

    try {
        const [resCodes, resHistory] = await Promise.all([
            fetch(`/api/codes/${gameId}`).then(r => r.json()).catch(() => ({ codes: [] })),
            fetch(`/api/codes/history/${gameId}`).then(r => r.json()).catch(() => ({ history: [] }))
        ]);

        const codes = resCodes.codes || [];
        const history = resHistory.history || [];
        const historyMap = {};
        history.forEach(h => {
            historyMap[h.code.toUpperCase()] = h;
        });

        const pendingCount = codes.filter(c => c && c.code && !historyMap[String(c.code).toUpperCase()]).length;
        const codesBadge = document.getElementById("hud-codes-badge");
        if (codesBadge) {
            if (pendingCount > 0) {
                codesBadge.textContent = String(pendingCount);
                codesBadge.style.display = "inline-flex";
            } else {
                codesBadge.style.display = "none";
            }
        }

        if (!codes.length && !history.length) {
            container.innerHTML = `
                <div class="rpg-empty-state">
                    <i class="fa-solid fa-gift"></i>
                    <h3>${window.t ? window.t("codes_empty_title") : "Nenhum Código Ativo no Momento"}</h3>
                    <p>
                        ${window.t ? window.t("codes_empty_desc") : `A Central de Códigos monitora cupons promocionais oficiais de Gemas, Jades Estelares e Polycromes para resgate direto. Não foram encontrados novos códigos ativos para ${gameId.toUpperCase()}.`}
                    </p>
                    <sakuga-button class="sk-sm sk-accent-amber" onclick="window.loadPromoCodes && window.loadPromoCodes('${gameId}')">
                        <i class="fa-solid fa-arrow-rotate-right"></i> ${isEn ? "Check for New Codes" : "Verificar Novos Códigos"}
                    </sakuga-button>
                </div>
            `;
            return;
        }

        let html = `
            <!-- CÓDIGOS ATIVOS -->
            <div style="margin-bottom: 24px;">
                <h4 class="promo-code-title">
                    <i class="fa-solid fa-fire"></i> ${window.t ? window.t("codes_available_title") : "Códigos Promocionais Disponíveis"} (${codes.length})
                </h4>
                <div style="display: flex; flex-direction: column; gap: 12px;">
                    ${codes.map(c => {
                        const hEntry = historyMap[c.code.toUpperCase()];
                        const isClaimed = hEntry && (hEntry.status === "claimed" || hEntry.status === "success");
                        const isInvalid = hEntry && hEntry.status === "invalid";

                        let badgeHtml = "";
                        if (isClaimed) {
                            badgeHtml = `<span class="rpg-stamp is-green"><span>${window.t ? window.t("codes_status_claimed") : "Resgatado"}</span></span>`;
                        } else if (isInvalid) {
                            badgeHtml = `<span class="rpg-stamp is-red"><span>${window.t ? window.t("codes_status_expired") : "Expirado"}</span></span>`;
                        }

                        return `
                            <article class="rpg-op-row promo-code-row ${isClaimed ? 'is-green' : (isInvalid ? 'is-red' : 'is-amber')}">
                                <div class="promo-code-main">
                                    <div class="promo-code-head">
                                        <code>${escapeHtml(c.code)}</code>
                                        ${badgeHtml}
                                        <span class="rpg-stamp is-muted"><span>${escapeHtml(tText(c.status))}</span></span>
                                    </div>
                                    <span>${window.t ? window.t("codes_rewards_label") : "Recompensas:"} ${escapeHtml(c.rewards)}</span>
                                </div>
                                <sakuga-button variant="${isClaimed ? 'secondary' : 'primary'}" class="btn-redeem-single sk-xs ${isClaimed ? '' : 'sk-accent-amber'}" data-game="${gameId}" data-code="${escapeHtml(c.code)}">
                                    <i class="fa-solid fa-gift"></i> ${isClaimed ? (window.t ? window.t('codes_btn_redeem_again') : 'Resgatar Novamente') : (window.t ? window.t('codes_btn_redeem') : 'Resgatar Este')}
                                </sakuga-button>
                            </article>
                        `;
                    }).join('')}
                </div>
                <div id="codes-redeem-status" style="margin-top: 16px; font-size: var(--fs-body);"></div>
            </div>

            <!-- HISTÓRICO DE RESGATES AUTO-REDEEM -->
            ${history.length > 0 ? `
                <details class="rpg-collapsible-log">
                    <summary>
                        <span>${window.t ? window.t("codes_history_title") : "Histórico de Resgates Registrados"} (${history.length})</span>
                        <i class="fa-solid fa-chevron-down rpg-log-chevron"></i>
                    </summary>
                    <div class="promo-code-history">
                        ${history.map(h => {
                            const isOk = h.status === 'success' || h.status === 'claimed';
                            return `
                                <div style="display: flex; justify-content: space-between; align-items: center; padding: 8px 12px; background: var(--rpg-surface-2); border-left: 3px solid ${isOk ? '#10b981' : '#ef4444'}; font-size: var(--fs-body); flex-wrap: wrap; gap: 6px;">
                                    <div style="display: flex; align-items: center; gap: 8px;">
                                        <strong style="color: #fff; font-family: monospace;">${escapeHtml(h.code)}</strong>
                                        <span style="color: var(--text-muted); font-size: var(--fs-label);">(UID: ${escapeHtml(h.uid)})</span>
                                    </div>
                                    <div style="display: flex; align-items: center; gap: 10px;">
                                        <span style="color: ${isOk ? '#34d399' : '#f87171'}; font-size: var(--fs-label);">${escapeHtml(tText(h.message))}</span>
                                        <span style="color: var(--text-muted); font-size: var(--fs-label);">${h.redeemed_at.replace('T', ' ').substring(0, 19)}</span>
                                    </div>
                                </div>
                            `;
                        }).join('')}
                    </div>
                </details>
            ` : ''}
        `;
        container.innerHTML = html;

        document.querySelectorAll(".btn-redeem-single").forEach(btn => {
            btn.addEventListener("click", async () => {
                const code = btn.getAttribute("data-code");
                const game = btn.getAttribute("data-game");
                const origBtnHtml = btn.innerHTML;
                btn.disabled = true;
                btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> ${window.isEn ? "Redeeming..." : "Resgatando..."}`;
                try {
                    const r = await fetch("/api/codes/redeem", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ game_id: game, code: code })
                    });
                    const resData = await r.json();
                    const statusBox = document.getElementById("codes-redeem-status");
                    if (resData.results && resData.results.length) {
                        const item = resData.results[0];
                        if (r.ok && typeof btn.done === "function") btn.done();
                        statusBox.innerHTML = `<div style="padding: 10px; border-radius: 6px; background: rgba(16,185,129,0.1); border: 1px solid #10b981; color: #4ade80;">${escapeHtml(tText(item.message))}</div>`;
                        // Recarrega lista para atualizar badges
                        setTimeout(() => window.loadPromoCodes(game), 1500);
                    }
                } catch (e) {
                    showToast(window.isEn ? "Error redeeming code." : "Erro ao resgatar código.", "error");
                } finally {
                    btn.disabled = false;
                    btn.innerHTML = origBtnHtml;
                }
            });
        });

    } catch (err) {
        console.error("Erro ao carregar códigos:", err);
        container.innerHTML = `
            <div style="padding: 30px 20px; text-align: center; background: rgba(239, 68, 68, 0.08); border: 1px solid rgba(239, 68, 68, 0.3); border-radius: 12px; max-width: 460px; margin: 20px auto;">
                <i class="fa-solid fa-circle-exclamation fa-2x" style="color: #ef4444; margin-bottom: 10px;"></i>
                <h4 style="color: #f87171; margin: 0 0 6px 0; font-size: var(--fs-title);">${isEn ? "Failed to Load Promo Codes" : "Falha ao carregar códigos promocionais"}</h4>
                <p style="color: var(--text-muted); font-size: var(--fs-body); margin: 0 0 14px 0;">${isEn ? "Could not connect to server to fetch promo codes." : "Não foi possível conectar ao servidor para buscar os códigos promocionais ativos."}</p>
                <sakuga-button class="sk-sm sk-accent-danger" onclick="window.loadPromoCodes && window.loadPromoCodes('${gameId}')">
                    <i class="fa-solid fa-arrow-rotate-right"></i> ${isEn ? "Try Again" : "Tentar de novo"}
                </sakuga-button>
            </div>
        `;
    }
};

window.loadAppConfiguration = async () => {
    try {
        const res = await fetch("/api/config");
        const data = await res.json();

        const cookiesInput = document.getElementById("cfg-hoyolab-cookies");
        if (cookiesInput && data.cookies_raw) {
            cookiesInput.value = data.cookies_raw;
        }

        const cbEnabled = document.getElementById("cfg-auto-sync-enabled");
        if (cbEnabled) {
            cbEnabled.checked = data.auto_sync_enabled !== false;
        }

        const inputTime = document.getElementById("cfg-auto-sync-time");
        if (inputTime) {
            inputTime.value = data.auto_sync_time || "04:00";
        }

        const cbRoster = document.getElementById("cfg-auto-sync-roster");
        if (cbRoster) {
            cbRoster.checked = data.auto_sync_roster !== false;
        }

        const cbGuides = document.getElementById("cfg-auto-sync-guides");
        if (cbGuides) {
            cbGuides.checked = data.auto_sync_guides !== false;
        }

        const statusEl = document.getElementById("cfg-auto-sync-status");
        if (statusEl) {
            const lastDate = data.last_auto_sync_date;
            statusEl.innerHTML = `<i class="fa-solid fa-circle-info" style="color: #38bdf8;"></i> Agendado diariamente para o horário <strong>${escapeHtml(data.auto_sync_time || "04:00")}</strong>. ${lastDate ? `Última atualização executada em: <strong>${escapeHtml(lastDate)}</strong>.` : 'Ainda não executado hoje.'}`;
        }

        // Carregamento das Notificações Proativas
        const notifEnabled = document.getElementById("cfg-notif-enabled");
        if (notifEnabled) notifEnabled.checked = !!data.notifications_enabled;

        const discordUrl = document.getElementById("cfg-notif-discord-url");
        if (discordUrl && data.discord_webhook_url) discordUrl.value = data.discord_webhook_url;

        const tgToken = document.getElementById("cfg-notif-telegram-token");
        if (tgToken && data.telegram_bot_token) tgToken.value = data.telegram_bot_token;

        const tgChat = document.getElementById("cfg-notif-telegram-chat-id");
        if (tgChat && data.telegram_chat_id) tgChat.value = data.telegram_chat_id;

        const notifCheckin = document.getElementById("cfg-notif-checkin");
        if (notifCheckin) notifCheckin.checked = data.notify_on_checkin !== false;

        const notifEnergy = document.getElementById("cfg-notif-energy");
        if (notifEnergy) notifEnergy.checked = data.notify_on_energy_cap !== false;

        const notifThreshold = document.getElementById("cfg-notif-energy-threshold");
        if (notifThreshold && data.energy_cap_threshold_pct) notifThreshold.value = String(data.energy_cap_threshold_pct);

        const notifEndgame = document.getElementById("cfg-notif-endgame");
        if (notifEndgame) notifEndgame.checked = data.notify_on_endgame !== false;

        const notifCodes = document.getElementById("cfg-notif-codes");
        if (notifCodes) notifCodes.checked = data.notify_on_codes !== false;

        const notifQuietHours = document.getElementById("cfg-notif-quiet-hours-enabled");
        if (notifQuietHours) notifQuietHours.checked = !!data.quiet_hours_enabled;

        const notifQuietStart = document.getElementById("cfg-notif-quiet-hours-start");
        if (notifQuietStart && data.quiet_hours_start) notifQuietStart.value = data.quiet_hours_start;

        const notifQuietEnd = document.getElementById("cfg-notif-quiet-hours-end");
        if (notifQuietEnd && data.quiet_hours_end) notifQuietEnd.value = data.quiet_hours_end;

        const notifWinToast = document.getElementById("cfg-notif-windows-toast");
        if (notifWinToast) notifWinToast.checked = data.notify_windows_toast !== false;

        if (typeof window.updateWebNotificationBadge === "function") {
            window.updateWebNotificationBadge();
        }

    } catch (err) {
        console.error("Erro ao carregar configurações:", err);
    }
};

window.saveAppConfiguration = async () => {
        const cookiesRaw = document.getElementById("cfg-hoyolab-cookies")?.value || "";
    const autoSyncEnabled = document.getElementById("cfg-auto-sync-enabled")?.checked ?? true;
    const autoSyncTime = document.getElementById("cfg-auto-sync-time")?.value || "04:00";
    const autoSyncRoster = document.getElementById("cfg-auto-sync-roster")?.checked ?? true;
    const autoSyncGuides = document.getElementById("cfg-auto-sync-guides")?.checked ?? true;

    const notifEnabled = document.getElementById("cfg-notif-enabled")?.checked ?? false;
    const discordUrl = document.getElementById("cfg-notif-discord-url")?.value || "";
    const tgToken = document.getElementById("cfg-notif-telegram-token")?.value || "";
    const tgChat = document.getElementById("cfg-notif-telegram-chat-id")?.value || "";
    const notifCheckin = document.getElementById("cfg-notif-checkin")?.checked ?? true;
    const notifEnergy = document.getElementById("cfg-notif-energy")?.checked ?? true;
    const energyThreshold = parseInt(document.getElementById("cfg-notif-energy-threshold")?.value || "90", 10);
    const notifEndgame = document.getElementById("cfg-notif-endgame")?.checked ?? true;
    const notifCodes = document.getElementById("cfg-notif-codes")?.checked ?? true;
    const quietHoursEnabled = document.getElementById("cfg-notif-quiet-hours-enabled")?.checked ?? false;
    const quietHoursStart = document.getElementById("cfg-notif-quiet-hours-start")?.value || "23:00";
    const quietHoursEnd = document.getElementById("cfg-notif-quiet-hours-end")?.value || "07:00";
    const notifyWinToast = document.getElementById("cfg-notif-windows-toast")?.checked ?? true;

    try {
        const res = await fetch("/api/config", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                                cookies_raw: cookiesRaw,
                auto_sync_enabled: autoSyncEnabled,
                auto_sync_time: autoSyncTime,
                auto_sync_roster: autoSyncRoster,
                auto_sync_guides: autoSyncGuides,
                notifications_enabled: notifEnabled,
                discord_webhook_url: discordUrl,
                telegram_bot_token: tgToken,
                telegram_chat_id: tgChat,
                notify_on_checkin: notifCheckin,
                notify_on_energy_cap: notifEnergy,
                energy_cap_threshold_pct: energyThreshold,
                notify_on_endgame: notifEndgame,
                notify_on_codes: notifCodes,
                quiet_hours_enabled: quietHoursEnabled,
                quiet_hours_start: quietHoursStart,
                quiet_hours_end: quietHoursEnd,
                notify_windows_toast: notifyWinToast
            })
        });
        const data = await res.json();
        showToast("Configurações atualizadas!", "success");
    } catch (e) {

        showToast(isEn ? "Error saving settings." : "Erro ao salvar configurações.", "error");
    }
};


// ==========================================================================
// SANDBOX: SIMULADOR DE TROCA DE RELÍQUIAS / "E SE EU TROCASSE A PEÇA?" (ETAPA 7)
// ==========================================================================

let sandboxCurrentMode = "inventory"; // "inventory" | "custom"
let sandboxInventoryPool = [];

window.openRelicSandboxModal = async function() {
    const modal = document.getElementById("modal-relic-sandbox");
    if (!modal) return;

    // Obtém o personagem inspecionado ou fallback
    const char = window.currentInspectorChar || activeInspectChar;
    const gameId = activeInspectGame || window.currentInspectorGame || "hsr";

    if (!char) {
        if (typeof showToast === "function") {

    showToast(isEn ? "Select a character in the gallery to open the Swap Sandbox." : "Selecione um personagem na galeria para abrir o Sandbox de Troca.", "warning");
        }
        return;
    }

    const subtitleEl = document.getElementById("sandbox-char-subtitle");
    if (subtitleEl) {
        subtitleEl.innerHTML = isEn ? `Simulating for <strong>${escapeHtml(char.name)}</strong> (${gameId.toUpperCase()} • Lv. ${char.level || 80}) — Test relic swaps without spending in-game resources.` : `Simulando para <strong>${escapeHtml(char.name)}</strong> (${gameId.toUpperCase()} • Nv. ${char.level || 80}) — Teste substituições de relíquias sem gastar recursos in-game.`;
    }

    // Popula o seletor de Slots
    const slotSelect = document.getElementById("sandbox-slot-select");
    if (slotSelect) {
        slotSelect.innerHTML = "";
        const relics = char.relics || [];
        if (relics.length > 0) {
            relics.forEach((r, idx) => {
                const opt = document.createElement("option");
                opt.value = r.slot || `Slot ${idx + 1}`;
                opt.textContent = `${r.slot || 'Slot'}: ${r.name || 'Peça'} (${r.main || r.main_stat || 'Main Stat'})`;
                slotSelect.appendChild(opt);
            });
        } else {
            // Fallbacks padrão de slots por jogo
            const isEn = Boolean(window.isEn || (window.getCurrentLanguage && window.getCurrentLanguage() === 'en') || window.currentLang === 'en');
            const defaultSlots = gameId === "genshin" 
                ? (isEn ? ["Flower", "Plume", "Sands", "Goblet", "Circlet"] : ["Flor", "Pena", "Areia", "Cálice", "Tiara"])
                : (gameId === "zzz" 
                    ? (isEn ? ["Disc 1", "Disc 2", "Disc 3", "Disc 4", "Disc 5", "Disc 6"] : ["Disco 1", "Disco 2", "Disco 3", "Disco 4", "Disco 5", "Disco 6"])
                    : (isEn ? ["Head", "Hands", "Body", "Feet", "Planar Sphere", "Link Rope"] : ["Cabeça", "Mãos", "Corpo", "Pés", "Esfera", "Corda"]));
            defaultSlots.forEach(s => {
                const opt = document.createElement("option");
                opt.value = s;
                opt.textContent = s;
                slotSelect.appendChild(opt);
            });
        }
    }

    // Carrega peças do inventário para o jogo em questão
    sandboxInventoryPool = [];
    try {
        const roster = (globalRoster && globalRoster[gameId]) || [];
        roster.forEach(c => {
            (c.relics || []).forEach(r => {
                sandboxInventoryPool.push({
                    character_name: c.name,
                    slot: r.slot,
                    name: r.name,
                    main_stat: r.main || r.main_stat || "",
                    sub_stats: r.sub || r.sub_stats || "",
                    icon: r.icon || "",
                    set_name: r.set_name || ""
                });
            });
        });
    } catch (e) {
        console.warn("Aviso ao carregar inventário para o Sandbox:", e);
    }

    window.setSandboxCandidateMode("inventory");
    window.onSandboxSlotChanged();

    modal.style.display = "flex";
};

window.closeRelicSandboxModal = function() {
    const modal = document.getElementById("modal-relic-sandbox");
    if (modal) modal.style.display = "none";
};

window.setSandboxCandidateMode = function(mode) {
    sandboxCurrentMode = mode;
    const invBtn = document.getElementById("sandbox-mode-btn-inv");
    const customBtn = document.getElementById("sandbox-mode-btn-custom");
    const invBox = document.getElementById("sandbox-candidate-inv-box");
    const customBox = document.getElementById("sandbox-candidate-custom-box");

    if (mode === "inventory") {
        if (invBtn) {
            invBtn.style.border = "1px solid #38bdf8";
            invBtn.style.background = "rgba(56, 189, 248, 0.2)";
            invBtn.style.color = "#38bdf8";
        }
        if (customBtn) {
            customBtn.style.border = "1px solid rgba(255,255,255,0.15)";
            customBtn.style.background = "transparent";
            customBtn.style.color = "#94a3b8";
        }
        if (invBox) invBox.style.display = "block";
        if (customBox) customBox.style.display = "none";
    } else {
        if (customBtn) {
            customBtn.style.border = "1px solid var(--game-accent)";
            customBtn.style.background = "var(--game-accent-border)";
            customBtn.style.color = "var(--game-accent)";
        }
        if (invBtn) {
            invBtn.style.border = "1px solid rgba(255,255,255,0.15)";
            invBtn.style.background = "transparent";
            invBtn.style.color = "#94a3b8";
        }
        if (invBox) invBox.style.display = "none";
        if (customBox) customBox.style.display = "block";
    }
};

window.onSandboxSlotChanged = function() {
    const char = window.currentInspectorChar || activeInspectChar;
    const slotSelect = document.getElementById("sandbox-slot-select");
    const currentBox = document.getElementById("sandbox-current-piece-box");
    if (!slotSelect || !char || !currentBox) return;

    const selectedSlot = slotSelect.value;
    const currentRelic = (char.relics || []).find(r => 
        (r.slot || "").toLowerCase().includes(selectedSlot.toLowerCase()) || 
        selectedSlot.toLowerCase().includes((r.slot || "").toLowerCase())
    );

    if (currentRelic) {
        currentBox.innerHTML = `
            <div style="font-weight: 700; color: #fff; font-size: var(--fs-body);">${escapeHtml(currentRelic.name || 'Peça Atual')}</div>
            <div style="color: #fbbf24; font-size: var(--fs-label); margin-top: 2px;">Main: <strong>${escapeHtml(currentRelic.main || currentRelic.main_stat || 'N/A')}</strong></div>
            <div style="color: var(--text-muted); font-size: var(--fs-label); margin-top: 2px;">${isEn ? "Substats:" : "Substatus:"} ${escapeHtml(currentRelic.sub || currentRelic.sub_stats || (isEn ? "None" : "Nenhum"))}</div>
        `;
    } else {
        currentBox.innerHTML = `<span style="color: #9BA1AE; font-style: italic;">${isEn ? "No relic currently equipped in this slot." : "Nenhuma relíquia equipada neste slot atualmente."}</span>`;
    }

    // Filtra o select de inventário para o slot selecionado
    const invSelect = document.getElementById("sandbox-inventory-select");
    if (invSelect) {
        invSelect.innerHTML = "";
        const matchingPieces = sandboxInventoryPool.filter(p => 
            (p.slot || "").toLowerCase().includes(selectedSlot.toLowerCase()) ||
            selectedSlot.toLowerCase().includes((p.slot || "").toLowerCase())
        );

        if (matchingPieces.length === 0) {
            invSelect.innerHTML = `<option value="">${isEn ? `No other piece found for ${escapeHtml(selectedSlot)}` : `Nenhuma outra peça encontrada para ${escapeHtml(selectedSlot)}`}</option>`;
        } else {
            matchingPieces.forEach((p, idx) => {
                const opt = document.createElement("option");
                opt.value = idx;
                opt.textContent = `[${p.character_name}] ${p.name || 'Peça'} • ${p.main_stat} (${p.sub_stats})`;
                invSelect.appendChild(opt);
            });
        }
    }
};

window.onSandboxInventoryPieceSelected = function() {
    // Pronto para simular
};

window.executeRelicSwapSimulation = async function() {
    const char = window.currentInspectorChar || activeInspectChar;
    const gameId = activeInspectGame || window.currentInspectorGame || "hsr";
    const slotSelect = document.getElementById("sandbox-slot-select");

    if (!char || !slotSelect) {
        if (typeof showToast === "function") {

        showToast(isEn ? "Insufficient character data for simulation." : "Dados do personagem insuficientes para simulação.", "error");
        }
        return;
    }

    const targetSlot = slotSelect.value;
    let replacementPiece = null;

    if (sandboxCurrentMode === "inventory") {
        const invSelect = document.getElementById("sandbox-inventory-select");
        const idx = invSelect ? parseInt(invSelect.value) : -1;
        const matchingPieces = sandboxInventoryPool.filter(p => 
            (p.slot || "").toLowerCase().includes(targetSlot.toLowerCase()) ||
            targetSlot.toLowerCase().includes((p.slot || "").toLowerCase())
        );

        if (isNaN(idx) || !matchingPieces[idx]) {
            if (typeof showToast === "function") {
                showToast("Selecione uma peça válida do inventário ou use o modo customizado.", "warning");
            }
            return;
        }

        const picked = matchingPieces[idx];
        replacementPiece = {
            slot: targetSlot,
            name: picked.name || "Peça do Inventário",
            main_stat: picked.main_stat,
            sub_stats: picked.sub_stats,
            icon: picked.icon || "",
            set_name: picked.set_name || ""
        };
    } else {
        const mainInput = document.getElementById("sandbox-custom-main");
        const sub1 = document.getElementById("sandbox-custom-sub1");
        const sub2 = document.getElementById("sandbox-custom-sub2");
        const sub3 = document.getElementById("sandbox-custom-sub3");
        const sub4 = document.getElementById("sandbox-custom-sub4");

        const mainVal = (mainInput ? mainInput.value : "").trim();
        if (!mainVal) {
            if (typeof showToast === "function") {
                showToast("Preencha o Main Stat da peça teórica customizada (ex: VEL (25) ou Taxa CRIT (32.4%)).", "warning");
            }
            return;
        }

        const subs = [
            sub1 ? sub1.value.trim() : "",
            sub2 ? sub2.value.trim() : "",
            sub3 ? sub3.value.trim() : "",
            sub4 ? sub4.value.trim() : ""
        ].filter(Boolean).join(", ");

        replacementPiece = {
            slot: targetSlot,
            name: "Peça Teórica Customizada",
            main_stat: mainVal,
            sub_stats: subs
        };
    }

    const btnSim = document.getElementById("btn-run-sandbox-simulation");
    const origHtml = btnSim ? btnSim.innerHTML : "";
    if (btnSim) {
        btnSim.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Simulando...`;
        btnSim.disabled = true;
    }

    try {
        const payload = {
            game_id: gameId,
            char_name: char.name,
            target_slot: targetSlot,
            replacement_relic: replacementPiece,
            current_relics: (char.relics || []).map(r => ({
                slot: r.slot || "",
                name: r.name || "Relíquia",
                main_stat: r.main || r.main_stat || "",
                sub_stats: r.sub || r.sub_stats || "",
                icon: r.icon || "",
                set_name: r.set_name || ""
            })),
            current_stats: char.stats || {},
            base_stats: char.base_stats || {}
        };

        const res = await fetch("/api/relics/simulate-swap", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });

        if (!res.ok) {
            const err = await res.json();
            throw new Error(err.detail || "Erro ao processar simulação");
        }

        const data = await res.json();

        // 1. Renderiza Notas da Peça e da Build
        const oldPieceGradeEl = document.getElementById("sandbox-old-piece-grade");
        const newPieceGradeEl = document.getElementById("sandbox-new-piece-grade");
        const pieceScoreLbl = document.getElementById("sandbox-piece-score-lbl");

        if (oldPieceGradeEl) oldPieceGradeEl.textContent = data.old_piece_grade;
        if (newPieceGradeEl) newPieceGradeEl.textContent = data.new_piece_grade;
        if (pieceScoreLbl) pieceScoreLbl.textContent = `Score: ${data.old_piece_score}% ➔ ${data.new_piece_score}%`;

        const oldBuildGradeEl = document.getElementById("sandbox-old-build-grade");
        const newBuildGradeEl = document.getElementById("sandbox-new-build-grade");
        const buildScoreLbl = document.getElementById("sandbox-build-score-lbl");

        if (oldBuildGradeEl) oldBuildGradeEl.textContent = data.old_build_grade;
        if (newBuildGradeEl) newBuildGradeEl.textContent = data.new_build_grade;
        if (buildScoreLbl) buildScoreLbl.textContent = `Média: ${data.old_build_score}% ➔ ${data.new_build_score}%`;

        // 2. Badge de Delta
        const deltaBadge = document.getElementById("sandbox-delta-badge");
        if (deltaBadge) {
            deltaBadge.style.display = "inline-block";
            const diff = data.score_diff;
            if (diff > 0) {
                deltaBadge.style.background = "rgba(52, 211, 153, 0.2)";
                deltaBadge.style.color = "#34d399";
                deltaBadge.style.border = "1px solid rgba(52, 211, 153, 0.4)";
                deltaBadge.innerHTML = `<i class="fa-solid fa-arrow-trend-up"></i> +${diff}% Upgrade`;
            } else if (diff < 0) {
                deltaBadge.style.background = "rgba(239, 68, 68, 0.2)";
                deltaBadge.style.color = "#f87171";
                deltaBadge.style.border = "1px solid rgba(239, 68, 68, 0.4)";
                deltaBadge.innerHTML = `<i class="fa-solid fa-arrow-trend-down"></i> ${diff}% Downgrade`;
            } else {
                deltaBadge.style.background = "rgba(148, 163, 184, 0.2)";
                deltaBadge.style.color = "#94a3b8";
                deltaBadge.style.border = "1px solid rgba(148, 163, 184, 0.4)";
                deltaBadge.innerHTML = `Neutro (0%)`;
            }
        }

        // 3. Deltas de Atributos
        const statContainer = document.getElementById("sandbox-stat-diffs-container");
        if (statContainer) {
            if (!data.stat_diffs || data.stat_diffs.length === 0) {
                statContainer.innerHTML = `<span style="font-size: var(--fs-label); color: var(--text-muted);">Sem variação numérica nos atributos mapeados.</span>`;
            } else {
                statContainer.innerHTML = data.stat_diffs.map(d => {
                    const isPositive = d.diff > 0;
                    const isZero = d.diff === 0;
                    const color = isZero ? "#94a3b8" : (isPositive ? "#34d399" : "#f87171");
                    const bg = isZero ? "rgba(255,255,255,0.05)" : (isPositive ? "rgba(52, 211, 153, 0.15)" : "rgba(239, 68, 68, 0.15)");
                    return `
                        <div style="background: ${bg}; border: 1px solid ${color}40; padding: 3px 8px; border-radius: 6px; font-size: var(--fs-label); color: #fff; display: inline-flex; align-items: center; gap: 4px;">
                            <span>${escapeHtml(d.stat_name)}:</span>
                            <strong style="color: ${color};">${escapeHtml(d.formatted_diff)}</strong>
                        </div>
                    `;
                }).join("");
            }
        }

        // Conjuntos quebrados ou fechados e status finais projetados
        const buildBox = document.getElementById("sandbox-build-changes");
        if (buildBox) {
            const isEn = window.isEnglish ? window.isEnglish() : window.currentLang === "en";
            const sets = (data.set_changes || []).map(c => `
                <li class="${c.change === "lost" ? "is-lost" : "is-gained"}">
                    <b>${c.change === "lost" ? (isEn ? "Breaks" : "Quebra") : (isEn ? "Closes" : "Fecha")} ${c.pieces}p ${escapeHtml(c.set_name)}</b>
                    <span>${escapeHtml(c.effect)}${c.counted ? "" : ` <em>${isEn ? "(not in the totals below)" : "(fora da soma abaixo)"}</em>`}</span>
                </li>`).join("");
            const finals = (data.final_stats || []).map(s => `
                <li class="${s.after < s.before ? "is-lost" : "is-gained"}"><span>${escapeHtml(s.stat_name)}</span>
                    <b>${s.before.toLocaleString()}${s.unit} → ${s.after.toLocaleString()}${s.unit}</b></li>`).join("");
            const note = data.base_stats_estimated
                ? `<p>${isEn ? "Base stats estimated from equipped pieces. Sync the account to use HoYoLAB values." : "Base estimada pelas peças equipadas. Sincronize a conta para usar a do HoYoLAB."}</p>` : "";
            buildBox.innerHTML = `${sets ? `<ul class="sandbox-sets">${sets}</ul>` : ""}${finals ? `<ul class="sandbox-finals">${finals}</ul>` : ""}${finals ? note : ""}`;
        }

        // 4. Breakpoints & Speed Tuning
        const bpContainer = document.getElementById("sandbox-breakpoints-container");
        if (bpContainer) {
            if (!data.breakpoint_feedback || data.breakpoint_feedback.length === 0) {

    bpContainer.innerHTML = `<span style="color: var(--text-muted);">${isEn ? "No breakpoints affected." : "Nenhum breakpoint afetado."}</span>`;
            } else {
                bpContainer.innerHTML = data.breakpoint_feedback.map(fb => {
                    const isSuccess = fb.startsWith("✓") || fb.includes("AV/turno");
                    const iconColor = isSuccess ? "#34d399" : "#fbbf24";
                    return `<div style="display: flex; align-items: flex-start; gap: 6px; line-height: 1.3;"><i class="fa-solid fa-circle-check" style="color: ${iconColor}; font-size: var(--fs-label); margin-top: 3px;"></i><span>${fb}</span></div>`;
                }).join("");
            }
        }

        // 5. Veredito Executivo
        const verdictText = document.getElementById("sandbox-verdict-text");
        if (verdictText) {
            verdictText.textContent = data.verdict_summary || (isEn ? "Simulation done." : "Simulação concluída.");
        }

        if (btnSim && typeof btnSim.done === "function") {
            btnSim.done();
        }
        if (typeof showToast === "function") {
            showToast(isEn ? "Swap simulation updated." : "Simulação calculada.", "success");
        }
    } catch (err) {
        console.error("Erro na simulação do Sandbox:", err);
        if (typeof showToast === "function") {
            showToast("Falha ao simular troca: " + err.message, "error");
        }
    } finally {
        if (btnSim) {
            btnSim.innerHTML = origHtml;
            btnSim.disabled = false;
        }
    }
};



// Exposição explícita para compatibilidade com handlers inline HTML e outros módulos
if (typeof generateDiffCardCanvas !== 'undefined') window.generateDiffCardCanvas = generateDiffCardCanvas;
if (typeof listUniqueDictKeys !== 'undefined') window.listUniqueDictKeys = listUniqueDictKeys;
if (typeof listUniqueSkillKeys !== 'undefined') window.listUniqueSkillKeys = listUniqueSkillKeys;
if (typeof loadBuildComparison !== 'undefined') window.loadBuildComparison = loadBuildComparison;
if (typeof sandboxCurrentMode !== 'undefined') window.sandboxCurrentMode = sandboxCurrentMode;
if (typeof sandboxInventoryPool !== 'undefined') window.sandboxInventoryPool = sandboxInventoryPool;
if (typeof setupInspectorTabs !== 'undefined') window.setupInspectorTabs = setupInspectorTabs;

window.addEventListener("app:languageChanged", () => {
    const inspector = document.getElementById("build-inspector");
    const panelCompare = document.getElementById("panel-compare");
    if (inspector && inspector.classList.contains("open") && panelCompare && panelCompare.style.display !== "none") {
        if (typeof loadBuildComparison === "function") {
            loadBuildComparison();
        }
    }
    const tabHistory = document.getElementById("tab-history");
    if (tabHistory && tabHistory.classList.contains("active") && typeof window.loadAccountHistory === "function") {
        const historyGame = document.getElementById("history-game-tabs")?.value || document.querySelector(".tab-history-game-btn.active")?.dataset?.game || "hsr";
        window.loadAccountHistory(historyGame);
    }
    const tabCodes = document.getElementById("tab-codes");
    if (tabCodes && tabCodes.classList.contains("active") && typeof window.loadPromoCodes === "function") {
        const codeGame = document.getElementById("codes-game-tabs")?.value || document.querySelector(".tab-codes-game-btn.active")?.dataset?.game || "hsr";
        window.loadPromoCodes(codeGame);
    }
});

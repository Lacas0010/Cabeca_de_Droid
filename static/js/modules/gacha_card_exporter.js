// ==========================================================================
// Módulo: gacha_card_exporter.js
// Cabeça de Droid - Exportador Canvas 2D HD (2400 × 1350 px) Action-Cut
// 100% local via /api/proxy_image com fallback vetorial sem erro CORS
// ==========================================================================

const _GAME_ACCENTS = {
    hsr: { accent: "#F5B82E", name: "HONKAI: STAR RAIL" },
    genshin: { accent: "#38D6FF", name: "GENSHIN IMPACT" },
    zzz: { accent: "#FF7A1A", name: "ZENLESS ZONE ZERO" },
};

function _gcLoadImg(url) {
    return new Promise((resolve) => {
        if (!url) return resolve(null);
        let targetUrl = String(url).trim();
        if (targetUrl.startsWith("http://") || targetUrl.startsWith("https://")) {
            try {
                const parsed = new URL(targetUrl, window.location.href);
                if (parsed.origin !== window.location.origin) {
                    targetUrl = `/api/proxy_image?url=${encodeURIComponent(targetUrl)}`;
                }
            } catch (_) {
                targetUrl = `/api/proxy_image?url=${encodeURIComponent(targetUrl)}`;
            }
        }
        const img = new Image();
        img.crossOrigin = "anonymous";
        const timer = setTimeout(() => resolve(null), 5000);
        img.onload = () => {
            clearTimeout(timer);
            resolve(img);
        };
        img.onerror = () => {
            clearTimeout(timer);
            resolve(null);
        };
        img.src = targetUrl;
    });
}

function _gcChamferPath(ctx, x, y, w, h, cut) {
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.lineTo(x + w - cut, y);
    ctx.lineTo(x + w, y + cut);
    ctx.lineTo(x + w, y + h);
    ctx.lineTo(x + cut, y + h);
    ctx.lineTo(x, y + h - cut);
    ctx.closePath();
}

window._activeGachaExportMode = "summary";

function _gcBindEscClose() {
    if (!document.body.dataset.gachaExportEscBound) {
        document.body.dataset.gachaExportEscBound = "true";
        document.addEventListener("keydown", (e) => {
            if (e.key === "Escape") {
                const m = document.getElementById("modal-gacha-card-export");
                if (m && m.style.display !== "none") {
                    window.closeGachaCardExportModal?.();
                }
            }
        });
    }
}

window.openGachaCardExportModal = async function() {
    const modal = document.getElementById("modal-gacha-card-export");
    const canvas = document.getElementById("gacha-export-canvas");
    const status = document.getElementById("gacha-export-status");
    const titleEl = document.getElementById("ga-card-modal-title-el");
    if (!modal || !canvas) return;
    window._activeGachaExportMode = "summary";
    if (titleEl) titleEl.textContent = window.isEn ? "HD Gacha Card (2400×1350)" : "Gacha Card HD (2400×1350)";
    modal.style.display = "flex";
    _gcBindEscClose();
    if (status) status.textContent = window.isEn ? "Rendering 2400×1350 card..." : "Renderizando card 2400×1350...";
    try {
        await window.renderGachaCardCanvas(canvas);
        if (status) status.textContent = window.isEn ? "Ready to download or copy." : "Pronto para baixar ou copiar.";
    } catch (err) {
        console.error("Erro ao renderizar Gacha Card HD:", err);
        if (status) status.textContent = (window.isEn ? "Failed to render card: " : "Falha ao renderizar card: ") + (err?.message || "erro");
    }
};

window.openCollectionCardExportModal = async function() {
    const modal = document.getElementById("modal-gacha-card-export");
    const canvas = document.getElementById("gacha-export-canvas");
    const status = document.getElementById("gacha-export-status");
    const titleEl = document.getElementById("ga-card-modal-title-el");
    if (!modal || !canvas) return;
    window._activeGachaExportMode = "collection";
    if (titleEl) titleEl.textContent = window.isEn ? "Drops Collection HD (PNG)" : "Coleção de Drops HD (PNG)";
    modal.style.display = "flex";
    _gcBindEscClose();
    if (status) status.textContent = window.isEn ? "Rendering collection card..." : "Renderizando card da coleção...";
    try {
        await window.renderCollectionCardCanvas(canvas);
        if (status) status.textContent = window.isEn ? "Ready to download or copy." : "Pronto para baixar ou copiar.";
    } catch (err) {
        console.error("Erro ao renderizar card da coleção:", err);
        if (status) status.textContent = (window.isEn ? "Failed to render collection: " : "Falha ao renderizar coleção: ") + (err?.message || "erro");
    }
};

window.closeGachaCardExportModal = function() {
    const modal = document.getElementById("modal-gacha-card-export");
    if (modal) modal.style.display = "none";
};

function _gcDrawPanel(ctx, x, y, w, h, cut = 18, accent = null) {
    _gcChamferPath(ctx, x, y, w, h, cut);
    ctx.fillStyle = "#14161A";
    ctx.fill();
    ctx.strokeStyle = "#2B303B";
    ctx.lineWidth = 2.5;
    ctx.stroke();
    if (accent) {
        ctx.fillStyle = accent;
        ctx.fillRect(x, y + 18, 6, Math.max(20, h - 36));
    }
}

function _gcOutcomeMeta(outcome, isWinFallback, en) {
    const o = String(outcome || "").toLowerCase();
    if (o === "capturing_radiance") return { label: en ? "RADIANCE" : "CAPTURA", col: "#F5B82E", bg: "rgba(245,184,46,0.18)" };
    if (o === "win") return { label: "WIN", col: "#34D399", bg: "rgba(34,197,94,0.18)" };
    if (o === "loss") return { label: "LOSS", col: "#F87171", bg: "rgba(239,68,68,0.18)" };
    if (o === "guaranteed") return { label: en ? "GUAR." : "GARANT.", col: "#38BDF8", bg: "rgba(56,189,248,0.18)" };
    if (o === "standard") return { label: "STD", col: "#9BA1AE", bg: "rgba(155,161,174,0.18)" };
    return isWinFallback
        ? { label: "WIN", col: "#34D399", bg: "rgba(34,197,94,0.18)" }
        : { label: "LOSS", col: "#F87171", bg: "rgba(239,68,68,0.18)" };
}

function _gcTruncate(ctx, text, maxW) {
    let s = String(text || "");
    if (ctx.measureText(s).width <= maxW) return s;
    while (s.length > 2 && ctx.measureText(s + "…").width > maxW) {
        s = s.slice(0, -1);
    }
    return s + "…";
}

window.renderGachaCardCanvas = async function(canvas) {
    const gid = (window.activeGlobalGame || window.currentTrackerGame || "hsr").toLowerCase();
    const gMeta = _GAME_ACCENTS[gid] || _GAME_ACCENTS.hsr;
    const en = Boolean(window.isEn);
    const W = 2400, H = 1350;
    canvas.width = W;
    canvas.height = H;
    const ctx = canvas.getContext("2d");

    const activeUid = (window.currentTrackerGame === gid && window.currentTrackerUid) ? window.currentTrackerUid : "";
    const gachaType = (window._gachaAnalyticsState?.gameId === gid ? window._gachaAnalyticsState.gachaType : "all") || "all";
    const year = window._gachaAnalyticsState?.gameId === gid ? window._gachaAnalyticsState.year : null;

    let summary = (window._lastGachaSummaryData && window._lastGachaSummaryData.game_id === gid)
        ? window._lastGachaSummaryData
        : null;
    let analytics = (window._gachaAnalyticsState?.lastAnalytics && window._gachaAnalyticsState.lastAnalytics.game_id === gid)
        ? window._gachaAnalyticsState.lastAnalytics
        : null;

    const tasks = [];
    if (!summary) {
        const qsS = activeUid ? `?uid=${encodeURIComponent(activeUid)}` : "";
        tasks.push(
            fetch(`/api/gacha/tracker/${encodeURIComponent(gid)}/summary${qsS}`)
                .then(r => (r.ok ? r.json() : null))
                .then(d => { summary = d; })
                .catch(() => {})
        );
    }
    if (!analytics) {
        const qsA = new URLSearchParams({ gacha_type: gachaType });
        if (activeUid) qsA.set("uid", activeUid);
        if (year) qsA.set("year", String(year));
        tasks.push(
            fetch(`/api/gacha/tracker/${encodeURIComponent(gid)}/analytics?${qsA.toString()}`)
                .then(r => (r.ok ? r.json() : null))
                .then(d => { analytics = d; })
                .catch(() => {})
        );
    }
    if (tasks.length) await Promise.all(tasks);

    summary = summary || {
        game_id: gid,
        uid: activeUid || "—",
        total_pulls: 0,
        total_currency_spent: 0,
        five_stars_count: 0,
        five_star_rate: 0,
        avg_five_star_pity: 0,
        win_5050_count: 0,
        loss_5050_count: 0,
        win_5050_rate: 0,
        pity_histogram: [],
        banners: [],
    };
    analytics = analytics || {
        soft_pity_start: 74,
        hard_pity_cap: 90,
        pity_timeline: [],
        luck_benchmark: { radar_axes: [], verdict_pt: "", verdict_en: "" },
        fifty_fifty_breakdown: { wins: 0, losses: 0, guaranteed: 0, capturing_radiance: 0, saboteurs: [] },
        calendar_heatmap: [],
        economy_by_month: [],
        total_cashback_pulls: 0,
        records: {},
    };

    // 3 últimos 5★ (do mais recente para o mais antigo)
    let latestThree = [];
    if (Array.isArray(analytics.pity_timeline) && analytics.pity_timeline.length) {
        latestThree = analytics.pity_timeline.slice(-3).reverse().map(pt => ({
            name: pt.name,
            pity: pt.pity,
            time: pt.time,
            outcome: pt.outcome,
            is_win_5050: pt.outcome !== "loss",
            icon: pt.icon_url || "",
        }));
    } else {
        latestThree = (summary.banners || [])
            .flatMap(b => b.recent_five_stars || [])
            .sort((a, b) => String(b.time || "").localeCompare(String(a.time || "")))
            .slice(0, 3);
    }

    const saboteurs = (analytics.fifty_fifty_breakdown?.saboteurs || []).slice(0, 3);
    const [latestImgs, sabImgs] = await Promise.all([
        Promise.all(latestThree.map(it => (it.icon ? _gcLoadImg(it.icon) : Promise.resolve(null)))),
        Promise.all(saboteurs.map(s => (s.icon_url ? _gcLoadImg(s.icon_url) : Promise.resolve(null)))),
    ]);

    // Fundo grafite fosco Action-Cut
    ctx.fillStyle = "#0D0E11";
    ctx.fillRect(0, 0, W, H);
    ctx.strokeStyle = "rgba(255,255,255,0.03)";
    ctx.lineWidth = 2;
    for (let x = -H; x < W + H; x += 68) {
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x + H * 0.42, H);
        ctx.stroke();
    }

    // ================= CABEÇALHO (y: 36..168) =================
    ctx.fillStyle = gMeta.accent;
    ctx.fillRect(60, 42, 10, 120);
    ctx.fillStyle = gMeta.accent;
    ctx.font = "800 24px sans-serif";
    ctx.fillText(`${gMeta.name} · GACHA TELEMETRY REPORT`, 88, 72);

    ctx.fillStyle = "#F2F4F8";
    ctx.font = "900 54px sans-serif";
    ctx.fillText(`UID ${summary.uid || activeUid || "—"}`, 88, 128);

    const bench = analytics.luck_benchmark || {};
    const luckText = (en ? bench.verdict_en : bench.verdict_pt)
        || (summary.pity_luck ? (en ? summary.pity_luck.label_en : summary.pity_luck.label_pt) : (summary.overall_luck_rating || "—"));
    ctx.fillStyle = "#34D399";
    ctx.font = "700 22px sans-serif";
    ctx.fillText(_gcTruncate(ctx, luckText, 920), 88, 160);

    // 4 KPI Cards no topo direito (x: 1120..2340)
    const totalPulls = Number(summary.total_pulls || 0);
    const totalGems = Number(summary.total_currency_spent || totalPulls * 160);
    const cf = Number(summary.win_5050_count || 0) + Number(summary.loss_5050_count || 0);
    const kpis = [
        { lbl: en ? "TOTAL PULLS" : "TOTAL DE TIROS", val: totalPulls.toLocaleString(), sub: `${totalGems.toLocaleString()} ★`, col: gMeta.accent },
        { lbl: en ? "5★ OBTAINED" : "5★ OBTIDOS", val: String(summary.five_stars_count || 0), sub: summary.five_star_rate ? `${summary.five_star_rate}%` : "—", col: "#F5B82E" },
        { lbl: en ? "AVG 5★ PITY" : "MÉDIA PITY 5★", val: summary.avg_five_star_pity > 0 ? String(summary.avg_five_star_pity) : "—", sub: `SOFT ${analytics.soft_pity_start || 74}+`, col: "#38BDF8" },
        { lbl: en ? "50/50 WIN RATE" : "TAXA 50/50", val: cf > 0 ? `${summary.win_5050_rate}%` : "—", sub: cf > 0 ? `${summary.win_5050_count}W / ${summary.loss_5050_count}L` : "—", col: "#34D399" },
    ];
    kpis.forEach((k, i) => {
        const bx = 1120 + i * 310;
        _gcDrawPanel(ctx, bx, 44, 290, 118, 14, k.col);
        ctx.fillStyle = "#9BA1AE";
        ctx.font = "700 17px sans-serif";
        ctx.fillText(k.lbl, bx + 22, 74);
        ctx.fillStyle = "#F2F4F8";
        ctx.font = "900 46px sans-serif";
        ctx.fillText(k.val, bx + 22, 124);
        ctx.fillStyle = k.col;
        ctx.font = "700 16px sans-serif";
        ctx.textAlign = "right";
        ctx.fillText(k.sub, bx + 272, 148);
        ctx.textAlign = "left";
    });

    // ================= BLOCO A: 3 ÚLTIMOS 5★ (x:60..810, y:196..626) =================
    _gcDrawPanel(ctx, 60, 196, 750, 430, 18, "#F5B82E");
    ctx.fillStyle = "#F2F4F8";
    ctx.font = "800 22px sans-serif";
    ctx.fillText(en ? "LAST 3 × 5★ DROPS" : "3 ÚLTIMOS 5★ OBTIDOS", 86, 232);
    ctx.fillStyle = "#9BA1AE";
    ctx.font = "700 16px sans-serif";
    ctx.textAlign = "right";
    ctx.fillText(en ? "MOST RECENT FIRST" : "MAIS RECENTES PRIMEIRO", 784, 230);
    ctx.textAlign = "left";

    const softStart = Number(analytics.soft_pity_start || 74);
    for (let i = 0; i < 3; i++) {
        const cx = 84 + i * 240;
        const cy = 258;
        const cw = 222;
        const ch = 342;
        const item = latestThree[i];
        if (!item) {
            _gcChamferPath(ctx, cx, cy, cw, ch, 14);
            ctx.fillStyle = "#1B1E24";
            ctx.fill();
            ctx.strokeStyle = "#2B303B";
            ctx.lineWidth = 2;
            ctx.stroke();
            ctx.fillStyle = "#68707E";
            ctx.font = "800 30px sans-serif";
            ctx.textAlign = "center";
            ctx.fillText("—", cx + cw / 2, cy + ch / 2 + 10);
            ctx.textAlign = "left";
            continue;
        }
        const pVal = Number(item.pity || 0);
        const pCol = pVal <= 30 ? "#34D399" : (pVal >= softStart ? "#F87171" : "#F5B82E");
        const oMeta = _gcOutcomeMeta(item.outcome, item.is_win_5050, en);
        const artH = 228;

        ctx.save();
        _gcChamferPath(ctx, cx, cy, cw, ch, 14);
        ctx.clip();
        const bgG = ctx.createLinearGradient(cx, cy, cx, cy + artH);
        bgG.addColorStop(0, "#2B2210");
        bgG.addColorStop(1, "#14161A");
        ctx.fillStyle = bgG;
        ctx.fillRect(cx, cy, cw, artH);

        const img = latestImgs[i];
        if (img && img.width > 0 && img.height > 0) {
            const sc = Math.max(cw / img.width, artH / img.height);
            const dw = img.width * sc;
            const dh = img.height * sc;
            ctx.drawImage(img, cx + (cw - dw) / 2, cy + (artH - dh) / 2, dw, dh);
        } else {
            ctx.fillStyle = "#F5B82E";
            ctx.globalAlpha = 0.28;
            ctx.font = "900 66px sans-serif";
            ctx.textAlign = "center";
            ctx.fillText(String(item.name || "5★").slice(0, 2).toUpperCase(), cx + cw / 2, cy + artH / 2 + 22);
            ctx.textAlign = "left";
            ctx.globalAlpha = 1;
        }

        // Tag #1/#2/#3 canto superior esquerdo
        ctx.fillStyle = "rgba(13,14,17,0.88)";
        ctx.fillRect(cx + 10, cy + 10, 44, 30);
        ctx.fillStyle = "#F2F4F8";
        ctx.font = "800 18px sans-serif";
        ctx.textAlign = "center";
        ctx.fillText(`#${i + 1}`, cx + 32, cy + 31);

        // Badge P{pity} canto superior direito
        const pTxt = `P${pVal}`;
        ctx.font = "900 20px sans-serif";
        const pW = Math.max(54, ctx.measureText(pTxt).width + 20);
        ctx.fillStyle = "rgba(13,14,17,0.92)";
        ctx.fillRect(cx + cw - pW - 10, cy + 10, pW, 32);
        ctx.strokeStyle = pCol;
        ctx.lineWidth = 2;
        ctx.strokeRect(cx + cw - pW - 10, cy + 10, pW, 32);
        ctx.fillStyle = pCol;
        ctx.fillText(pTxt, cx + cw - 10 - pW / 2, cy + 33);
        ctx.textAlign = "left";

        // Rodapé do card
        ctx.fillStyle = "#1B1E24";
        ctx.fillRect(cx, cy + artH, cw, ch - artH);
        ctx.fillStyle = "#F5B82E";
        ctx.fillRect(cx, cy + artH, cw, 3);

        ctx.fillStyle = "#F2F4F8";
        ctx.font = "800 20px sans-serif";
        ctx.fillText(_gcTruncate(ctx, item.name || "5★", cw - 24), cx + 12, cy + artH + 34);

        ctx.fillStyle = "#9BA1AE";
        ctx.font = "700 16px sans-serif";
        ctx.fillText(String(item.time || "").slice(0, 10) || "—", cx + 12, cy + artH + 62);

        // Tag outcome
        ctx.fillStyle = oMeta.bg;
        ctx.fillRect(cx + 12, cy + artH + 76, cw - 24, 28);
        ctx.strokeStyle = oMeta.col;
        ctx.lineWidth = 1.5;
        ctx.strokeRect(cx + 12, cy + artH + 76, cw - 24, 28);
        ctx.fillStyle = oMeta.col;
        ctx.font = "800 15px sans-serif";
        ctx.textAlign = "center";
        ctx.fillText(oMeta.label, cx + cw / 2, cy + artH + 96);
        ctx.textAlign = "left";
        ctx.restore();

        _gcChamferPath(ctx, cx, cy, cw, ch, 14);
        ctx.strokeStyle = "#F5B82E";
        ctx.lineWidth = 2.5;
        ctx.stroke();
    }

    // ================= BLOCO B: RADAR 5 EIXOS & RECORDES (x:60..810, y:652..1056) =================
    _gcDrawPanel(ctx, 60, 652, 750, 404, 18, gMeta.accent);
    ctx.fillStyle = "#F2F4F8";
    ctx.font = "800 22px sans-serif";
    ctx.fillText(en ? "LUCK RADAR & HALL OF FAME" : "RADAR DE SORTE & RECORDES", 86, 688);

    const axes = bench.radar_axes || [];
    const rCx = 248, rCy = 875, rRad = 104;
    if (axes.length >= 3) {
        const n = axes.length;
        const rPt = (idx, pct) => {
            const ang = (Math.PI * 2 * idx) / n - Math.PI / 2;
            return [rCx + Math.cos(ang) * rRad * (pct / 100), rCy + Math.sin(ang) * rRad * (pct / 100)];
        };
        const drawPoly = (pcts, fill, stroke, dash = [], lw = 1.5) => {
            ctx.save();
            ctx.beginPath();
            pcts.forEach((p, idx) => {
                const [px, py] = rPt(idx, p);
                if (idx === 0) ctx.moveTo(px, py);
                else ctx.lineTo(px, py);
            });
            ctx.closePath();
            if (fill) { ctx.fillStyle = fill; ctx.fill(); }
            if (stroke) {
                ctx.setLineDash(dash);
                ctx.strokeStyle = stroke;
                ctx.lineWidth = lw;
                ctx.stroke();
            }
            ctx.restore();
        };
        drawPoly(axes.map(() => 100), "#1B1E24", "#3C4352", [], 1.5);
        drawPoly(axes.map(() => 75), null, "#2B303B", [], 1);
        drawPoly(axes.map(() => 50), null, "#9BA1AE", [6, 5], 1.8);
        drawPoly(axes.map(() => 25), null, "#242832", [], 1);

        axes.forEach((a, idx) => {
            const [ox, oy] = rPt(idx, 100);
            ctx.beginPath();
            ctx.moveTo(rCx, rCy);
            ctx.lineTo(ox, oy);
            ctx.strokeStyle = "#2B303B";
            ctx.lineWidth = 1.2;
            ctx.stroke();

            const [lx, ly] = rPt(idx, 128);
            ctx.fillStyle = "#CBD5E1";
            ctx.font = "700 15px sans-serif";
            ctx.textAlign = "center";
            ctx.fillText(_gcTruncate(ctx, en ? a.label_en : a.label_pt, 100), lx, ly + 5);
        });
        ctx.textAlign = "left";

        ctx.save();
        ctx.globalAlpha = 0.28;
        drawPoly(axes.map(a => Math.max(8, Math.min(100, Number(a.score || 50)))), gMeta.accent, null);
        ctx.globalAlpha = 1;
        drawPoly(axes.map(a => Math.max(8, Math.min(100, Number(a.score || 50)))), null, gMeta.accent, [], 3);
        ctx.restore();
    } else {
        ctx.fillStyle = "#68707E";
        ctx.font = "700 18px sans-serif";
        ctx.textAlign = "center";
        ctx.fillText(en ? "Insufficient data" : "Dados insuficientes", rCx, rCy);
        ctx.textAlign = "left";
    }

    const rec = analytics.records || {};
    const hofItems = [
        { lbl: en ? "FASTEST 5★" : "5★ MAIS RÁPIDO", val: rec.fastest_5star_pity ? `P${rec.fastest_5star_pity}` : "—", sub: rec.fastest_5star_name || "", col: "#34D399" },
        { lbl: en ? "LONGEST DRY" : "MAIOR SECA", val: String(rec.longest_dry_streak || 0), sub: en ? "pulls w/o 5★" : "tiros sem 5★", col: "#F87171" },
        { lbl: en ? "AVG / 5★ UP" : "CUSTO / 5★ UP", val: rec.avg_cost_per_limited_5star ? String(rec.avg_cost_per_limited_5star) : "—", sub: en ? "pulls avg" : "tiros méd.", col: "#F5B82E" },
        { lbl: en ? "BEST STREAK" : "MELHOR STREAK", val: `${rec.best_win_streak || 0}W`, sub: `${en ? "Worst" : "Pior"}: ${rec.worst_loss_streak || 0}L`, col: "#38BDF8" },
    ];
    hofItems.forEach((h, idx) => {
        const col = idx % 2, row = Math.floor(idx / 2);
        const hx = 440 + col * 181;
        const hy = 720 + row * 156;
        _gcChamferPath(ctx, hx, hy, 165, 140, 12);
        ctx.fillStyle = "#1B1E24";
        ctx.fill();
        ctx.strokeStyle = "#2B303B";
        ctx.lineWidth = 2;
        ctx.stroke();
        ctx.fillStyle = h.col;
        ctx.fillRect(hx, hy + 14, 5, 112);
        ctx.fillStyle = "#9BA1AE";
        ctx.font = "700 14px sans-serif";
        ctx.fillText(h.lbl, hx + 16, hy + 34);
        ctx.fillStyle = "#F2F4F8";
        ctx.font = "900 38px sans-serif";
        ctx.fillText(h.val, hx + 16, hy + 88);
        ctx.fillStyle = "#9BA1AE";
        ctx.font = "700 14px sans-serif";
        ctx.fillText(_gcTruncate(ctx, h.sub, 138), hx + 16, hy + 120);
    });

    // ================= BLOCO C: SPLIT 50/50 & SABOTADORES (x:60..810, y:1082..1268) =================
    _gcDrawPanel(ctx, 60, 1082, 750, 186, 16, "#EF4444");
    ctx.fillStyle = "#F2F4F8";
    ctx.font = "800 20px sans-serif";
    ctx.fillText(en ? "50/50 SPLIT & SABOTEURS" : "SPLIT 50/50 & SABOTADORES", 86, 1114);

    const ff = analytics.fifty_fifty_breakdown || {};
    const wN = Number(ff.wins || 0), crN = Number(ff.capturing_radiance || 0), gN = Number(ff.guaranteed || 0), lN = Number(ff.losses || 0);
    const ffTot = Math.max(1, wN + crN + gN + lN);
    const barX = 86, barY = 1128, barW = 698, barH = 20;
    ctx.fillStyle = "#1B1E24";
    ctx.fillRect(barX, barY, barW, barH);
    let sxSeg = barX;
    [[wN, "#22C55E"], [crN, "#F5B82E"], [gN, "#38BDF8"], [lN, "#EF4444"]].forEach(([cnt, col]) => {
        if (!cnt) return;
        const sw = (cnt / ffTot) * barW;
        ctx.fillStyle = col;
        ctx.fillRect(sxSeg, barY, sw, barH);
        sxSeg += sw;
    });
    ctx.fillStyle = "#CBD5E1";
    ctx.font = "700 15px sans-serif";
    ctx.fillText(`WIN: ${wN}   ${en ? "RAD" : "CAP"}: ${crN}   ${en ? "GUAR" : "GAR"}: ${gN}   LOSS: ${lN}`, barX, 1172);

    if (saboteurs.length) {
        saboteurs.forEach((s, idx) => {
            const cx = 86 + idx * 238;
            const cy = 1190;
            ctx.fillStyle = "#1B1E24";
            ctx.fillRect(cx, cy, 224, 58);
            ctx.strokeStyle = "#EF4444";
            ctx.lineWidth = 1.5;
            ctx.strokeRect(cx, cy, 224, 58);
            const si = sabImgs[idx];
            if (si && si.width > 0) {
                ctx.save();
                ctx.beginPath();
                ctx.rect(cx + 6, cy + 7, 44, 44);
                ctx.clip();
                const sc = Math.max(44 / si.width, 44 / si.height);
                ctx.drawImage(si, cx + 6 + (44 - si.width * sc) / 2, cy + 7 + (44 - si.height * sc) / 2, si.width * sc, si.height * sc);
                ctx.restore();
            } else {
                ctx.fillStyle = "#2B303B";
                ctx.fillRect(cx + 6, cy + 7, 44, 44);
            }
            ctx.fillStyle = "#F2F4F8";
            ctx.font = "800 15px sans-serif";
            ctx.fillText(_gcTruncate(ctx, s.name, 118), cx + 58, cy + 28);
            ctx.fillStyle = "#9BA1AE";
            ctx.font = "700 13px sans-serif";
            ctx.fillText(`avg P${s.avg_pity}`, cx + 58, cy + 48);
            ctx.fillStyle = "#F87171";
            ctx.font = "900 20px sans-serif";
            ctx.textAlign = "right";
            ctx.fillText(`×${s.loss_count}`, cx + 214, cy + 36);
            ctx.textAlign = "left";
        });
    } else {
        ctx.fillStyle = "#68707E";
        ctx.font = "700 16px sans-serif";
        ctx.fillText(en ? "No 50/50 losses recorded yet." : "Nenhuma derrota de 50/50 registrada.", 86, 1226);
    }

    // ================= BLOCO D: EVOLUÇÃO PITY 5★ & MA5 (x:840..2340, y:196..556) =================
    _gcDrawPanel(ctx, 840, 196, 1500, 360, 18, gMeta.accent);
    ctx.fillStyle = "#F2F4F8";
    ctx.font = "800 22px sans-serif";
    ctx.fillText(en ? "5★ PITY EVOLUTION & MOVING AVG (MA5)" : "EVOLUÇÃO DO PITY 5★ & MÉDIA MÓVEL (MA5)", 868, 232);
    ctx.fillStyle = "#9BA1AE";
    ctx.font = "700 15px sans-serif";
    ctx.textAlign = "right";
    ctx.fillText("● WIN   ● LOSS   ● GUAR.   ● STD   — MA5", 2310, 230);
    ctx.textAlign = "left";

    const pts = analytics.pity_timeline || [];
    const tlX = 900, tlY = 262, tlW = 1405, tlH = 250;
    const cap = Math.max(80, Number(analytics.hard_pity_cap || 90));
    if (pts.length) {
        const yAt = (v) => tlY + tlH - (Math.min(cap, Math.max(0, v)) / cap) * tlH;
        const xAt = (i) => (pts.length === 1 ? tlX + tlW / 2 : tlX + (i / (pts.length - 1)) * tlW);
        const ySoft = yAt(softStart);

        // Faixa soft pity
        ctx.fillStyle = "rgba(239,68,68,0.10)";
        ctx.fillRect(tlX, tlY, tlW, Math.max(0, ySoft - tlY));
        ctx.save();
        ctx.setLineDash([8, 6]);
        ctx.strokeStyle = "#F59E0B";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(tlX, ySoft);
        ctx.lineTo(tlX + tlW, ySoft);
        ctx.stroke();
        ctx.restore();
        ctx.fillStyle = "#F59E0B";
        ctx.font = "800 14px sans-serif";
        ctx.textAlign = "right";
        ctx.fillText(`SOFT ${softStart}+`, tlX + tlW - 6, Math.max(tlY + 14, ySoft - 6));

        // Eixos e ticks Y
        ctx.fillStyle = "#68707E";
        ctx.font = "700 14px sans-serif";
        [0, 30, 60, cap].forEach(v => {
            const yy = yAt(v);
            ctx.strokeStyle = "rgba(255,255,255,0.05)";
            ctx.lineWidth = 1;
            ctx.beginPath();
            ctx.moveTo(tlX, yy);
            ctx.lineTo(tlX + tlW, yy);
            ctx.stroke();
            ctx.fillText(String(v), tlX - 10, yy + 5);
        });
        ctx.textAlign = "left";

        // Polilinha de pity bruto
        ctx.strokeStyle = "rgba(242,244,248,0.34)";
        ctx.lineWidth = 2;
        ctx.beginPath();
        pts.forEach((pt, i) => {
            if (i === 0) ctx.moveTo(xAt(i), yAt(pt.pity));
            else ctx.lineTo(xAt(i), yAt(pt.pity));
        });
        ctx.stroke();

        // Curva MA5
        ctx.strokeStyle = gMeta.accent;
        ctx.lineWidth = 4;
        ctx.beginPath();
        pts.forEach((pt, i) => {
            if (i === 0) ctx.moveTo(xAt(i), yAt(pt.moving_avg_5));
            else ctx.lineTo(xAt(i), yAt(pt.moving_avg_5));
        });
        ctx.stroke();

        // Pontos coloridos por outcome
        const dotR = pts.length > 40 ? 5.5 : 8;
        pts.forEach((pt, i) => {
            const oCol = pt.outcome === "win" || pt.outcome === "capturing_radiance"
                ? "#22C55E" : pt.outcome === "loss" ? "#EF4444" : pt.outcome === "guaranteed" ? "#38BDF8" : "#9BA1AE";
            ctx.beginPath();
            ctx.arc(xAt(i), yAt(pt.pity), dotR, 0, Math.PI * 2);
            ctx.fillStyle = oCol;
            ctx.fill();
            ctx.strokeStyle = "#0D0E11";
            ctx.lineWidth = 2;
            ctx.stroke();
        });

        ctx.fillStyle = "#9BA1AE";
        ctx.font = "700 13px sans-serif";
        ctx.fillText(String(pts[0].time || "").slice(0, 10), tlX, tlY + tlH + 24);
        ctx.textAlign = "right";
        ctx.fillText(String(pts[pts.length - 1].time || "").slice(0, 10), tlX + tlW, tlY + tlH + 24);
        ctx.textAlign = "left";
    } else {
        ctx.fillStyle = "#68707E";
        ctx.font = "700 22px sans-serif";
        ctx.textAlign = "center";
        ctx.fillText(en ? "No 5★ drops to plot" : "Sem 5★ registrados neste filtro", tlX + tlW / 2, tlY + tlH / 2);
        ctx.textAlign = "left";
    }

    // ================= BLOCO E: HISTOGRAMA DE PITY 5★ (x:840..1578, y:582..916) =================
    _gcDrawPanel(ctx, 840, 582, 738, 334, 18, "#38BDF8");
    ctx.fillStyle = "#F2F4F8";
    ctx.font = "800 21px sans-serif";
    ctx.fillText(en ? "5★ PITY DISTRIBUTION" : "DISTRIBUIÇÃO DE PITY 5★", 868, 618);

    const bins = summary.pity_histogram || [];
    if (bins.length) {
        const hx = 876, hy = 654, hw = 668, hh = 210;
        const maxB = Math.max(1, ...bins.map(b => Number(b.count || 0)));
        const gapB = 18;
        const bw = (hw - gapB * (bins.length - 1)) / bins.length;
        ctx.strokeStyle = "#2B303B";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(hx, hy + hh);
        ctx.lineTo(hx + hw, hy + hh);
        ctx.stroke();

        bins.forEach((b, i) => {
            const val = Number(b.count || 0);
            const bh = (val / maxB) * (hh - 28);
            const bx = hx + i * (bw + gapB);
            const by = hy + hh - bh;
            ctx.fillStyle = b.min >= 74 ? "#EF4444" : b.min >= 61 ? "#F59E0B" : b.min <= 40 ? "#22C55E" : gMeta.accent;
            ctx.globalAlpha = val > 0 ? 0.92 : 0.22;
            ctx.fillRect(bx, val > 0 ? by : hy + hh - 4, bw, val > 0 ? Math.max(4, bh) : 4);
            ctx.globalAlpha = 1;
            ctx.textAlign = "center";
            if (val > 0) {
                ctx.fillStyle = "#F2F4F8";
                ctx.font = "800 20px sans-serif";
                ctx.fillText(String(val), bx + bw / 2, by - 10);
            }
            ctx.fillStyle = "#9BA1AE";
            ctx.font = "700 16px sans-serif";
            ctx.fillText(String(b.label), bx + bw / 2, hy + hh + 28);
        });
        ctx.textAlign = "left";
    }

    // ================= BLOCO F: ECONOMIA & CASHBACK MENSAL (x:1602..2340, y:582..916) =================
    _gcDrawPanel(ctx, 1602, 582, 738, 334, 18, "#22C55E");
    ctx.fillStyle = "#F2F4F8";
    ctx.font = "800 21px sans-serif";
    ctx.fillText(en ? "ECONOMY & CASHBACK" : "ECONOMIA & CASHBACK", 1630, 618);
    ctx.fillStyle = "#34D399";
    ctx.font = "800 17px sans-serif";
    ctx.textAlign = "right";
    ctx.fillText(`+${Number(analytics.total_cashback_pulls || 0)} ${en ? "pulls est." : "tiros est."}`, 2310, 616);
    ctx.textAlign = "left";

    const months = (analytics.economy_by_month || []).slice(-12);
    if (months.length) {
        const ex = 1636, ey = 654, ew = 670, eh = 210;
        const maxM = Math.max(1, ...months.map(m => Number(m.pulls || 0)));
        const gapM = 10;
        const bwM = Math.max(14, (ew - gapM * (months.length - 1)) / months.length);
        ctx.strokeStyle = "#2B303B";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(ex, ey + eh);
        ctx.lineTo(ex + ew, ey + eh);
        ctx.stroke();

        months.forEach((m, i) => {
            const p = Number(m.pulls || 0);
            const cb = Number(m.cashback_pulls || 0);
            const hP = (p / maxM) * (eh - 22);
            const hCb = (cb / maxM) * (eh - 22);
            const bx = ex + i * (bwM + gapM);
            ctx.fillStyle = "#242832";
            ctx.fillRect(bx, ey + eh - Math.max(3, hP), bwM, Math.max(3, hP));
            ctx.strokeStyle = "#3C4352";
            ctx.lineWidth = 1;
            ctx.strokeRect(bx, ey + eh - Math.max(3, hP), bwM, Math.max(3, hP));
            if (cb > 0) {
                ctx.fillStyle = "#22C55E";
                ctx.fillRect(bx, ey + eh - Math.max(3, hCb), bwM, Math.max(3, hCb));
            }
            ctx.textAlign = "center";
            ctx.fillStyle = "#9BA1AE";
            ctx.font = "700 13px sans-serif";
            ctx.fillText(String(m.month || "").slice(2), bx + bwM / 2, ey + eh + 24);
        });
        ctx.textAlign = "left";
    } else {
        ctx.fillStyle = "#68707E";
        ctx.font = "700 20px sans-serif";
        ctx.textAlign = "center";
        ctx.fillText(en ? "No monthly data" : "Sem dados mensais", 1971, 764);
        ctx.textAlign = "left";
    }

    // ================= BLOCO G: HEATMAP ANUAL 53×7 (x:840..2340, y:942..1268) =================
    _gcDrawPanel(ctx, 840, 942, 1500, 326, 18, "#F5B82E");
    ctx.fillStyle = "#F2F4F8";
    ctx.font = "800 21px sans-serif";
    ctx.fillText(en ? "ANNUAL PULLS HEATMAP (53×7)" : "HEATMAP ANUAL DE INVOCAÇÕES (53×7)", 868, 978);

    const days = analytics.calendar_heatmap || [];
    if (days.length) {
        const cell = 23, gap = 3, step = cell + gap;
        const hmX = 922, hmY = 1028;
        const maxD = Math.max(1, ...days.map(d => Number(d.pulls || 0)));
        let startOffset = 0;
        try {
            startOffset = (new Date(days[0].date + "T12:00:00").getDay() + 6) % 7;
        } catch (_) {}

        const monthNames = en
            ? ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
            : ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"];
        let lastM = -1, lastCol = -10;
        ctx.fillStyle = "#9BA1AE";
        ctx.font = "700 14px sans-serif";
        days.forEach((d, i) => {
            const mIdx = Number(String(d.date || "").slice(5, 7)) - 1;
            if (mIdx < 0 || mIdx > 11 || mIdx === lastM) return;
            const col = Math.floor((i + startOffset) / 7);
            if (col < 53 && col - lastCol >= 2) {
                ctx.fillText(monthNames[mIdx], hmX + col * step, hmY - 12);
                lastCol = col;
            }
            lastM = mIdx;
        });

        ctx.fillStyle = "#68707E";
        ctx.font = "700 13px sans-serif";
        ctx.textAlign = "right";
        (en ? [[0, "Mon"], [2, "Wed"], [4, "Fri"]] : [[0, "Seg"], [2, "Qua"], [4, "Sex"]]).forEach(([rIdx, lbl]) => {
            ctx.fillText(lbl, hmX - 10, hmY + rIdx * step + 16);
        });
        ctx.textAlign = "left";

        days.forEach((d, i) => {
            const slot = i + startOffset;
            const col = Math.floor(slot / 7);
            const row = slot % 7;
            if (col >= 53) return;
            const ratio = Number(d.pulls || 0) / maxD;
            const fill = d.pulls === 0 ? "#1B1E24" : ratio < 0.25 ? "#1E3A5F" : ratio < 0.55 ? "#0284C7" : ratio < 0.85 ? "#38BDF8" : "#F5B82E";
            const rx = hmX + col * step;
            const ry = hmY + row * step;
            ctx.fillStyle = fill;
            ctx.fillRect(rx, ry, cell, cell);
            if (d.count_5 > 0) {
                ctx.strokeStyle = "#F5B82E";
                ctx.lineWidth = 2.5;
                ctx.strokeRect(rx + 1, ry + 1, cell - 2, cell - 2);
            }
        });

        // Legenda inferior do Heatmap
        const lgY = 1236;
        ctx.fillStyle = "#9BA1AE";
        ctx.font = "700 14px sans-serif";
        ctx.textAlign = "right";
        ctx.fillText(en ? "Less" : "Menos", 1986, lgY + 13);
        ctx.textAlign = "left";
        ["#1B1E24", "#1E3A5F", "#0284C7", "#38BDF8", "#F5B82E"].forEach((col, i) => {
            ctx.fillStyle = col;
            ctx.fillRect(1996 + i * 22, lgY, 16, 16);
        });
        ctx.fillStyle = "#9BA1AE";
        ctx.fillText(en ? "More" : "Mais", 2112, lgY + 13);
        ctx.fillStyle = "#1B1E24";
        ctx.fillRect(2182, lgY, 16, 16);
        ctx.strokeStyle = "#F5B82E";
        ctx.lineWidth = 2.5;
        ctx.strokeRect(2183, lgY + 1, 14, 14);
        ctx.fillStyle = "#F5B82E";
        ctx.fillText(en ? "5★ Day" : "Dia com 5★", 2206, lgY + 13);
    } else {
        ctx.fillStyle = "#68707E";
        ctx.font = "700 20px sans-serif";
        ctx.textAlign = "center";
        ctx.fillText(en ? "No calendar data" : "Sem datas registradas", 1590, 1120);
        ctx.textAlign = "left";
    }

    // ================= RODAPÉ =================
    ctx.fillStyle = "#68707E";
    ctx.font = "700 20px sans-serif";
    ctx.fillText("LOCAL OFFLINE EXPORT · CABEÇA DE DROID", 60, 1316);
    ctx.textAlign = "right";
    const scopeTxt = gachaType === "all" ? (en ? "ALL BANNERS" : "TODOS OS BANNERS") : gachaType.toUpperCase();
    ctx.fillText(`${new Date().toISOString().slice(0, 10)} · ${scopeTxt}`, 2340, 1316);
    ctx.textAlign = "left";
};

window.renderCollectionCardCanvas = async function(canvas) {
    const gid = (window.activeGlobalGame || window.currentTrackerGame || "hsr").toLowerCase();
    const gMeta = _GAME_ACCENTS[gid] || _GAME_ACCENTS.hsr;
    const en = Boolean(window.isEn);

    const uid = (window.currentTrackerGame === gid && window.currentTrackerUid) ? window.currentTrackerUid : "";
    const rars = window.collectionRaritySet ? Array.from(window.collectionRaritySet).sort().join(",") : "3,4,5";
    const tVal = document.getElementById("collection-filter-type")?.value || "all";
    const qVal = (document.getElementById("collection-search-input")?.value || "").trim();

    let colData = null;
    const cached = window._lastGachaCollectionData;
    if (
        cached &&
        cached.gameId === gid &&
        cached.uid === uid &&
        cached.rarities === rars &&
        cached.item_type === tVal &&
        cached.q === qVal &&
        cached.data
    ) {
        colData = cached.data;
    } else {
        const params = new URLSearchParams();
        if (uid) params.set("uid", uid);
        if (rars) params.set("rarities", rars);
        if (tVal !== "all") params.set("item_type", tVal);
        if (qVal) params.set("q", qVal);
        const res = await fetch(`/api/gacha/tracker/${encodeURIComponent(gid)}/collection?${params.toString()}`);
        if (!res.ok) throw new Error("Falha ao buscar coleção");
        colData = await res.json();
    }

    const allItems = Array.isArray(colData?.items) ? colData.items : [];
    const maxItems = 64;
    const visibleItems = allItems.slice(0, maxItems);
    const hiddenCount = Math.max(0, allItems.length - visibleItems.length);

    const W = 2400;
    const padX = 85;
    const cols = 8;
    const cardW = 256;
    const cardH = 336;
    const gap = 26;
    const gridStartY = 300;
    const rows = Math.max(1, Math.ceil(visibleItems.length / cols));
    const H = visibleItems.length
        ? gridStartY + rows * cardH + Math.max(0, rows - 1) * gap + 115
        : 920;

    canvas.width = W;
    canvas.height = H;
    const ctx = canvas.getContext("2d");

    // Fundo grafite fosco Action-Cut
    ctx.fillStyle = "#0D0E11";
    ctx.fillRect(0, 0, W, H);
    ctx.strokeStyle = "rgba(255,255,255,0.03)";
    ctx.lineWidth = 2;
    for (let x = -H; x < W + H; x += 68) {
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x + H * 0.4, H);
        ctx.stroke();
    }

    // Faixa vertical de acento do cabeçalho
    ctx.fillStyle = gMeta.accent;
    ctx.fillRect(padX, 68, 12, 178);

    // Cabeçalho
    ctx.fillStyle = gMeta.accent;
    ctx.font = "800 26px sans-serif";
    ctx.fillText(`${gMeta.name} · UID ${colData?.uid || uid || "—"}`, padX + 34, 108);

    ctx.fillStyle = "#F2F4F8";
    ctx.font = "900 66px sans-serif";
    ctx.fillText(en ? "DROPS COLLECTION" : "COLEÇÃO DE DROPS", padX + 34, 182);

    const rarLabel = rars ? rars.split(",").map(r => `${r}★`).join(" · ") : "3★ · 4★ · 5★";
    const typeLabels = en
        ? { all: "All Types", character: "Characters", weapon: "Weapons/Cones", bangboo: "Bangboos" }
        : { all: "Todos os Tipos", character: "Personagens", weapon: "Armas/Cones/Motores", bangboo: "Bangboos" };
    const filterInfo = `${rarLabel}  |  ${typeLabels[tVal] || tVal}` + (qVal ? `  |  "${qVal}"` : "");
    ctx.fillStyle = "#9BA1AE";
    ctx.font = "700 24px sans-serif";
    ctx.fillText(filterInfo, padX + 34, 232);

    // Chips KPI no canto direito do cabeçalho
    const chips = [
        { lbl: en ? "UNIQUE" : "ÚNICOS", val: String(colData?.total_unique_items ?? allItems.length), col: gMeta.accent },
        { lbl: en ? "CHARACTERS" : "PERSONAGENS", val: String(colData?.unique_characters ?? 0), col: "#F5B82E" },
        { lbl: en ? "WEAPONS" : "ARMAS/CONES", val: String(colData?.unique_weapons ?? 0), col: "#38BDF8" },
    ];
    if (Number(colData?.unique_bangboos || 0) > 0) {
        chips.push({ lbl: "BANGBOOS", val: String(colData.unique_bangboos), col: "#34D399" });
    }
    const chipW = 215;
    const chipGap = 18;
    const totalChipsW = chips.length * chipW + (chips.length - 1) * chipGap;
    let cxChip = W - padX - totalChipsW;
    chips.forEach((c) => {
        _gcChamferPath(ctx, cxChip, 98, chipW, 126, 16);
        ctx.fillStyle = "#14161A";
        ctx.fill();
        ctx.strokeStyle = "#2B303B";
        ctx.lineWidth = 2.5;
        ctx.stroke();
        ctx.fillStyle = c.col;
        ctx.fillRect(cxChip, 114, 7, 94);
        ctx.fillStyle = "#9BA1AE";
        ctx.font = "700 18px sans-serif";
        ctx.fillText(c.lbl, cxChip + 24, 144);
        ctx.fillStyle = "#F2F4F8";
        ctx.font = "900 46px sans-serif";
        ctx.fillText(c.val, cxChip + 24, 200);
        cxChip += chipW + chipGap;
    });

    // Linha divisória
    ctx.fillStyle = "#2B303B";
    ctx.fillRect(padX, 268, W - padX * 2, 2);

    if (!visibleItems.length) {
        _gcChamferPath(ctx, padX, gridStartY + 80, W - padX * 2, 340, 22);
        ctx.fillStyle = "#14161A";
        ctx.fill();
        ctx.strokeStyle = "#2B303B";
        ctx.lineWidth = 3;
        ctx.stroke();
        ctx.fillStyle = "#9BA1AE";
        ctx.font = "700 36px sans-serif";
        ctx.textAlign = "center";
        ctx.fillText(en ? "No items match the active collection filters." : "Nenhum item na coleção com os filtros ativos.", W / 2, gridStartY + 260);
        ctx.textAlign = "left";
    } else {
        // Carrega artes em lotes de 8 para evitar excesso de conexões simultâneas
        const loadedImgs = new Array(visibleItems.length).fill(null);
        for (let i = 0; i < visibleItems.length; i += 8) {
            const slice = visibleItems.slice(i, i + 8);
            const batch = await Promise.all(
                slice.map(async (it) => {
                    const primary = await _gcLoadImg(it.splash_url || it.icon_url);
                    if (primary) return primary;
                    if (it.icon_url && it.icon_url !== it.splash_url) {
                        return _gcLoadImg(it.icon_url);
                    }
                    return null;
                })
            );
            batch.forEach((img, idx) => { loadedImgs[i + idx] = img; });
        }

        const rarityColors = { 5: "#F5B82E", 4: "#C084FC", 3: "#38BDF8" };
        const rarityBg = { 5: "#2B2210", 4: "#231730", 3: "#102430" };

        visibleItems.forEach((it, idx) => {
            const r = Number(it.rarity || 3);
            const accent = rarityColors[r] || "#38BDF8";
            const bgTone = rarityBg[r] || "#102430";
            const col = idx % cols;
            const row = Math.floor(idx / cols);
            const x = padX + col * (cardW + gap);
            const y = gridStartY + row * (cardH + gap);
            const artH = 244;

            ctx.save();
            _gcChamferPath(ctx, x, y, cardW, cardH, 16);
            ctx.clip();

            // Fundo do card
            const bgGrad = ctx.createLinearGradient(x, y, x, y + artH);
            bgGrad.addColorStop(0, bgTone);
            bgGrad.addColorStop(1, "#14161A");
            ctx.fillStyle = bgGrad;
            ctx.fillRect(x, y, cardW, artH);

            // Arte com cover-crop
            const img = loadedImgs[idx];
            if (img && img.width > 0 && img.height > 0) {
                const scale = Math.max(cardW / img.width, artH / img.height);
                const dw = img.width * scale;
                const dh = img.height * scale;
                ctx.drawImage(img, x + (cardW - dw) / 2, y + (artH - dh) / 2, dw, dh);
            } else {
                ctx.fillStyle = accent;
                ctx.globalAlpha = 0.28;
                ctx.font = "900 72px sans-serif";
                ctx.textAlign = "center";
                ctx.fillText(gameName(it.item_name || "?").slice(0, 2).toUpperCase(), x + cardW / 2, y + artH / 2 + 24);
                ctx.textAlign = "left";
                ctx.globalAlpha = 1;
            }

            // Rodapé fosco do card
            ctx.fillStyle = "#14161A";
            ctx.fillRect(x, y + artH, cardW, cardH - artH);
            ctx.fillStyle = accent;
            ctx.fillRect(x, y + artH, cardW, 3);

            // Badge rank_label no canto superior direito
            const rankLbl = String(it.rank_label || `×${it.count || 1}`);
            ctx.font = "800 22px sans-serif";
            const badgeW = Math.max(58, ctx.measureText(rankLbl).width + 24);
            ctx.fillStyle = "rgba(13,14,17,0.9)";
            ctx.fillRect(x + cardW - badgeW - 10, y + 10, badgeW, 36);
            ctx.strokeStyle = accent;
            ctx.lineWidth = 2;
            ctx.strokeRect(x + cardW - badgeW - 10, y + 10, badgeW, 36);
            ctx.fillStyle = accent;
            ctx.textAlign = "center";
            ctx.fillText(rankLbl, x + cardW - 10 - badgeW / 2, y + 36);
            ctx.textAlign = "left";

            // Nome truncado
            let label = gameName(it.item_name || "Item");
            ctx.font = "800 22px sans-serif";
            while (label.length > 3 && ctx.measureText(label).width > cardW - 24) {
                label = label.slice(0, -2) + "…";
            }
            ctx.fillStyle = accent;
            ctx.fillText(label, x + 12, y + artH + 38);

            // Estrelas e contagem
            ctx.fillStyle = "#9BA1AE";
            ctx.font = "700 20px sans-serif";
            ctx.fillText("★".repeat(Math.max(1, Math.min(5, r))), x + 12, y + artH + 72);
            ctx.textAlign = "right";
            ctx.fillStyle = "#F2F4F8";
            ctx.fillText(`×${it.count || 1}`, x + cardW - 12, y + artH + 72);
            ctx.textAlign = "left";

            ctx.restore();

            // Borda externa chanfrada
            _gcChamferPath(ctx, x, y, cardW, cardH, 16);
            ctx.strokeStyle = accent;
            ctx.lineWidth = 2.5;
            ctx.stroke();
        });
    }

    // Rodapé final
    const footY = H - 44;
    ctx.fillStyle = "#68707E";
    ctx.font = "700 22px sans-serif";
    ctx.fillText("LOCAL OFFLINE EXPORT · CABEÇA DE DROID", padX, footY);
    if (hiddenCount > 0) {
        ctx.textAlign = "right";
        ctx.fillStyle = gMeta.accent;
        ctx.fillText(
            en ? `+${hiddenCount} more items hidden (apply filters)` : `+${hiddenCount} itens ocultos (use os filtros)`,
            W - padX,
            footY
        );
        ctx.textAlign = "left";
    }
};

window.downloadGachaCardPng = function() {
    const canvas = document.getElementById("gacha-export-canvas");
    if (!canvas) return;
    canvas.toBlob(blob => {
        if (!blob) return;
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        const gid = window.activeGlobalGame || window.currentTrackerGame || "hsr";
        const prefix = window._activeGachaExportMode === "collection" ? "gacha_collection" : "gacha_card";
        a.download = `${prefix}_${gid}.png`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
        window.showToast?.(window.isEn ? "PNG downloaded." : "PNG baixado.", "success");
    }, "image/png");
};

window.copyGachaCardToClipboard = function() {
    const canvas = document.getElementById("gacha-export-canvas");
    if (!canvas) return;
    canvas.toBlob(async blob => {
        if (!blob) return;
        try {
            if (typeof ClipboardItem !== "undefined" && navigator.clipboard?.write) {
                await navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]);
                window.showToast?.(window.isEn ? "Card copied for Discord." : "Card copiado para o Discord.", "success");
                return;
            }
        } catch (_) {}
        window.downloadGachaCardPng();
    }, "image/png");
};

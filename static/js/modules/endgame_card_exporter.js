// ==========================================================================
// Módulo: endgame_card_exporter.js
// Cabeça de Droid - Exportador Canvas 2D HD (2400 × 1350 px) Action-Cut
// 100% local via /api/proxy_image com fallback vetorial sem erro CORS
// ==========================================================================

window._activeEndgameExportMode = "single";
window._activeEndgameExportGame = "hsr";

function _egBindModalEsc() {
    if (document.body.dataset.egExportEscBound) return;
    document.body.dataset.egExportEscBound = "true";
    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape") {
            const m = document.getElementById("modal-endgame-card-export");
            if (m && m.style.display !== "none") window.closeEndgameCardExportModal?.();
        }
    });
}

window.openEndgameCardExportModal = async function(gameId, mode = "single") {
    const gid = (gameId || window.activeGlobalGame || "hsr").toLowerCase();
    const modal = document.getElementById("modal-endgame-card-export");
    const canvas = document.getElementById("endgame-export-canvas");
    const status = document.getElementById("endgame-export-status");
    const titleEl = document.getElementById("eg-card-modal-title-el");
    if (!modal || !canvas) return;
    window._activeEndgameExportGame = gid;
    window._activeEndgameExportMode = mode === "dossier" ? "dossier" : "single";
    if (titleEl) {
        titleEl.textContent = window.isEn
            ? "Endgame Clear Card HD (2400×1350)"
            : "Endgame Clear Card HD (2400×1350)";
    }
    document.querySelectorAll("[data-eg-export-mode]").forEach(btn => {
        btn.classList.toggle("active", btn.getAttribute("data-eg-export-mode") === window._activeEndgameExportMode);
    });
    modal.style.display = "flex";
    _egBindModalEsc();
    if (status) status.textContent = window.isEn ? "Rendering 2400×1350 card..." : "Renderizando card 2400×1350...";
    try {
        await window.renderEndgameCardCanvas(canvas, gid, window._activeEndgameExportMode);
        if (status) status.textContent = window.isEn ? "Ready to download or copy." : "Pronto para baixar ou copiar.";
    } catch (err) {
        console.error("[ENDGAME-CARD] Erro ao renderizar:", err);
        if (status) status.textContent = (window.isEn ? "Failed: " : "Falha: ") + (err?.message || "erro");
    }
};

window.switchEndgameExportMode = async function(mode) {
    const gid = window._activeEndgameExportGame || window.activeGlobalGame || "hsr";
    await window.openEndgameCardExportModal(gid, mode);
};

window.closeEndgameCardExportModal = function() {
    const modal = document.getElementById("modal-endgame-card-export");
    if (modal) modal.style.display = "none";
};

function _egFindMvpChar(teams, roster) {
    let best = null;
    let bestScore = -1;
    (teams || []).forEach(t => {
        (t.characters || []).forEach(c => {
            if (!c || String(c.element || "").toLowerCase() === "bangboo") return;
            const sc = Number(c.rv_score || 0) + (String(c.rarity) === "5" ? 5 : 0);
            if (sc > bestScore) {
                bestScore = sc;
                best = c;
            }
        });
    });
    if (best && Array.isArray(roster)) {
        const rm = roster.find(r => String(r.name || "").toLowerCase() === String(best.name || "").toLowerCase());
        if (rm) return { ...rm, ...best, gacha_art: rm.gacha_art || best.gacha_art };
    }
    return best;
}

// Escolhe a disposição (colunas e posição do texto) que dá o maior retrato para o espaço livre
function _egCharLayout(count, w, h) {
    const gap = 14;
    let best = { size: 0 };
    [count, Math.ceil(count / 2)].forEach((cols) => {
        const rows = Math.ceil(count / cols);
        const slotW = (w - gap * (cols - 1)) / cols;
        const slotH = (h - gap * (rows - 1)) / rows;
        const beside = Math.min(slotH, slotW - 132);
        const below = Math.min(slotH - 62, slotW);
        const size = Math.max(beside, below);
        if (size > best.size) best = { size, cols, slotW: slotW + gap, beside: beside >= below, used: rows * (size + (beside >= below ? 0 : 62) + gap) - gap };
    });
    if (best.size >= 64) return best;
    // Dossiê com muitos lados: uma linha só, com nome e RV ao lado do retrato
    const slotW = (w - gap * (count - 1)) / count;
    const size = Math.max(40, Math.min(h, slotW - 84));
    return { size, cols: count, slotW: slotW + gap, beside: true, compact: true, used: size };
}

async function _egDrawSide(ctx, team, x, y, w, h, accent, fallbackName) {
    const kit = window.CanvasKit;
    const { INK, font, drawText } = kit;
    const en = Boolean(window.isEn);
    const lvl = en ? "Lv." : "Nv.";
    kit.drawChamferRect(ctx, x, y, w, h, { cut: 16, fill: INK.surface2 });
    const cost = team.team_cost === null || team.team_cost === undefined ? "" : `${en ? "COST" : "CUSTO"} ${team.team_cost}  ·  `;
    const costW = drawText(ctx, `${cost}RV ${team.avg_rv_grade || "—"}`, x + w - 22, y + 38, { font: font(800, 19), color: accent, align: "right" });
    drawText(ctx, team.name || fallbackName, x + 22, y + 38, { font: font(800, 23), maxWidth: w - costW - 64 });
    const info = [
        team.boss?.name ? `${en ? "Boss" : "Chefe"}: ${team.boss.name}` : "",
        team.buffs?.[0]?.name ? `Buff: ${team.buffs[0].name}` : "",
    ].filter(Boolean).join("   |   ");
    const showInfo = info && h >= 170;
    if (showInfo) drawText(ctx, info, x + 22, y + 68, { font: font(600, 18), color: INK.muted, maxWidth: w - 44 });

    const chars = (team.characters || []).slice(0, 4);
    if (!chars.length) {
        drawText(ctx, en ? "No team recorded." : "Sem time registrado.", x + 22, y + h / 2 + 20, { font: font(600, 22), color: INK.muted });
        return;
    }
    const areaY = y + (showInfo ? 86 : 54);
    const areaH = y + h - 16 - areaY;
    const box = _egCharLayout(chars.length, w - 44, areaH);
    const top = areaY + (areaH - box.used) / 2;
    const icons = await Promise.all(chars.map((c) => kit.loadImage(c.icon)));
    chars.forEach((c, i) => {
        const cx = x + 22 + (i % box.cols) * box.slotW;
        const cy = top + Math.floor(i / box.cols) * (box.size + (box.beside ? 0 : 62) + 14);
        const color = kit.gradeColor(c.rv_grade);
        kit.drawPortrait(ctx, icons[i], cx, cy, box.size, box.size, c.rv_grade && c.rv_grade !== "N/A" ? color : INK.border);
        const textX = box.beside ? cx + box.size + 14 : cx;
        const textW = box.beside ? box.slotW - box.size - 26 : box.size;
        const textY = box.beside ? cy + Math.max(26, box.size / 2 - 22) : cy + box.size + 26;
        const details = [c.rank_str, c.level ? `${lvl} ${c.level}` : ""].filter(Boolean).join(" · ");
        const rv = c.rv_grade && c.rv_grade !== "N/A" ? `RV ${c.rv_grade}` : "";
        if (box.compact) {
            drawText(ctx, formatCharacterName(c.name || ""), textX - 4, cy + box.size / 2 - 4, { font: font(700, 17), maxWidth: textW + 14 });
            drawText(ctx, rv || details, textX - 4, cy + box.size / 2 + 20, { font: font(800, 16), color: rv ? color : INK.muted, maxWidth: textW + 14 });
        } else if (box.beside) {
            const lines = kit.drawTextBlock(ctx, formatCharacterName(c.name || ""), textX, textY, { font: font(800, 21), maxWidth: textW, lineHeight: 25, maxLines: box.size > 110 ? 2 : 1 });
            drawText(ctx, details, textX, textY + lines * 25 + 2, { font: font(600, 18), color: INK.muted, maxWidth: textW });
            drawText(ctx, rv, textX, textY + lines * 25 + 28, { font: font(800, 18), color });
        } else {
            drawText(ctx, formatCharacterName(c.name || ""), textX, textY, { font: font(800, 20), maxWidth: textW });
            const rvW = drawText(ctx, rv, textX + textW, textY + 26, { font: font(800, 17), color, align: "right" });
            drawText(ctx, details, textX, textY + 26, { font: font(600, 17), color: INK.muted, maxWidth: textW - rvW - 8 });
        }
    });
}

function _egModeMetrics(mode, accent) {
    const en = Boolean(window.isEn);
    const { INK } = window.CanvasKit;
    const has = (v) => v !== null && v !== undefined;
    return [
        has(mode.stars) && { label: en ? "STARS" : "ESTRELAS", value: `${mode.stars}${mode.max_stars ? `/${mode.max_stars}` : ""} ★`, color: INK.gold },
        has(mode.cycles_used) && { label: en ? "CYCLES" : "CICLOS", value: String(mode.cycles_used), color: INK.blue },
        mode.metric_value && String(mode.metric_label || "").toLowerCase().includes("pontua") && { label: en ? "SCORE" : "PONTOS", value: String(mode.metric_value), color: accent },
        mode.action_value_used && { label: "ACTION VALUE", value: `${mode.action_value_used} AV`, color: INK.green },
    ].filter(Boolean);
}

async function _egDrawDossier(ctx, data, modes, gid) {
    const kit = window.CanvasKit;
    const { INK, font, drawText } = kit;
    const en = Boolean(window.isEn);
    const { accent, name } = kit.brand(gid);
    kit.drawHeader(ctx, { accent, kicker: `${name}  ·  ${en ? "ENDGAME DOSSIER" : "DOSSIÊ DO CICLO"}`, title: `UID ${data.uid || "—"}` });
    const stars = modes.reduce((sum, m) => sum + (m.cycle_ended ? 0 : Number(m.stars) || 0), 0);
    const maxStars = modes.reduce((sum, m) => sum + (Number(m.max_stars) || 0), 0);
    kit.drawKpi(ctx, 1980, 44, 360, 118, { label: en ? "CYCLE STARS" : "ESTRELAS DO CICLO", value: `${stars}${maxStars ? `/${maxStars}` : ""} ★`, color: INK.gold });

    const shown = modes.slice(0, 3);
    const gap = 24;
    const w = (kit.CARD_W - kit.MARGIN * 2 - gap * (shown.length - 1)) / Math.max(1, shown.length);
    await Promise.all(shown.map(async (m, i) => {
        const x = kit.MARGIN + i * (w + gap);
        kit.drawChamferRect(ctx, x, 194, w, 1090, { cut: 20 });
        ctx.fillStyle = accent;
        ctx.fillRect(x, 194, w - 20, 6);
        drawText(ctx, m.name || m.id, x + 24, 246, { font: font(900, 32, "Outfit"), maxWidth: w - 48 });
        drawText(ctx, m.stage || "", x + 24, 278, { font: font(600, 20), color: INK.muted, maxWidth: w - 48 });
        const metrics = _egModeMetrics(m, accent).map((k) => (k.label === "ACTION VALUE" ? k.value : k.value.includes("★") ? k.value : `${k.value} ${k.label}`)).join("  ·  ");
        drawText(ctx, metrics || "—", x + 24, 316, { font: font(800, 24), color: accent, maxWidth: w - 48 });
        const sides = (m.teams || []).slice(0, 6);
        if (!sides.length) drawText(ctx, en ? "No run recorded." : "Sem registro neste ciclo.", x + 24, 380, { font: font(600, 22), color: INK.muted });
        const sideH = (932 - 14 * (sides.length - 1)) / Math.max(1, sides.length);
        await Promise.all(sides.map((side, s) => _egDrawSide(ctx, side, x + 16, 336 + s * (sideH + 14), w - 32, sideH, accent, `${en ? "Side" : "Lado"} ${s + 1}`)));
    }));
}

async function _egDrawSingle(ctx, data, mode, gid) {
    const kit = window.CanvasKit;
    const { INK, font, drawText, CARD_H: H } = kit;
    const en = Boolean(window.isEn);
    const { accent, name } = kit.brand(gid);
    const teams = (mode.teams || []).slice(0, 6);
    const mvp = _egFindMvpChar(mode.teams, window.globalRoster?.[gid]);
    const splash = mvp && await kit.loadFirstImage([...(window.resolveCharacterSplashCandidates?.(mvp, gid)?.splashCandidates || []), mvp.icon]);

    // Splash diagonal à esquerda
    ctx.save();
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.lineTo(790, 0);
    ctx.lineTo(650, H);
    ctx.lineTo(0, H);
    ctx.closePath();
    ctx.clip();
    ctx.fillStyle = INK.surface;
    ctx.fillRect(0, 0, 820, H);
    kit.drawCover(ctx, splash, 0, 0, 790, H);
    const fade = ctx.createLinearGradient(0, H * 0.55, 0, H);
    fade.addColorStop(0, "rgba(13,14,17,0)");
    fade.addColorStop(1, "rgba(13,14,17,0.94)");
    ctx.fillStyle = fade;
    ctx.fillRect(0, 0, 820, H);
    ctx.restore();
    ctx.strokeStyle = accent;
    ctx.lineWidth = 6;
    ctx.beginPath();
    ctx.moveTo(790, 0);
    ctx.lineTo(650, H);
    ctx.stroke();
    if (mvp) {
        const grade = mvp.rv_grade || mvp.overall_grade;
        kit.drawStamp(ctx, en ? "Run MVP" : "MVP da run", kit.MARGIN, 1130, { color: accent, solid: true });
        drawText(ctx, formatCharacterName(mvp.name), kit.MARGIN, 1222, { font: font(900, 48, "Outfit"), maxWidth: 560 });
        drawText(ctx, [mvp.rank_str, grade && `RV ${grade}`].filter(Boolean).join("  ·  "), kit.MARGIN, 1262, { font: font(800, 24), color: kit.gradeColor(grade) });
    }

    const left = 840;
    const width = 1500;
    kit.drawHeader(ctx, { accent, kicker: `${name}  ·  UID ${data.uid || "—"}`, title: mode.name || "Endgame", subtitle: mode.stage || "", maxWidth: width - 40, x: left });
    const kpis = _egModeMetrics(mode, accent);
    const kpiW = (width - 20 * (kpis.length - 1)) / Math.max(1, kpis.length);
    kpis.forEach((kpi, i) => kit.drawKpi(ctx, left + i * (kpiW + 20), 194, kpiW, 118, kpi));

    // Os lados ocupam toda a altura útil, seja 1 ou 6
    const top = kpis.length ? 334 : 194;
    const gap = 20;
    const cols = teams.length <= 3 ? 1 : 2;
    const rows = Math.max(1, Math.ceil(teams.length / cols));
    const sideW = (width - gap * (cols - 1)) / cols;
    const sideH = (1284 - top - gap * (rows - 1)) / rows;
    if (!teams.length) drawText(ctx, en ? "No run recorded for this cycle." : "Sem registro neste ciclo.", left, top + 60, { font: font(600, 26), color: INK.muted });
    await Promise.all(teams.map((team, i) => _egDrawSide(
        ctx, team, left + (i % cols) * (sideW + gap), top + Math.floor(i / cols) * (sideH + gap), sideW, sideH, accent, `${en ? "Side" : "Lado"} ${i + 1}`,
    )));
}

window.renderEndgameCardCanvas = async function(canvas, gameId = "hsr", exportMode = "single") {
    const gid = String(gameId || "hsr").toLowerCase();
    let data = window.cachedEndgameData?.[gid];
    if (!Array.isArray(data?.modes)) {
        data = await fetch(`/api/endgame/${encodeURIComponent(gid)}?lang=${window.isEn ? "en" : "pt"}`)
            .then((res) => (res.ok ? res.json() : null))
            .catch(() => null);
    }
    const modes = Array.isArray(data?.modes) ? data.modes : [];
    const { ctx } = await window.CanvasKit.createCard(canvas);
    if (exportMode === "dossier") await _egDrawDossier(ctx, data || {}, modes, gid);
    else await _egDrawSingle(ctx, data || {}, modes[window.activeEndgameModeIdx?.[gid] || 0] || modes[0] || {}, gid);
    window.CanvasKit.drawFooter(ctx);
};

window.downloadEndgameCardPng = function() {
    const canvas = document.getElementById("endgame-export-canvas");
    if (!canvas) return;
    const gid = window._activeEndgameExportGame || "hsr";
    const mode = window._activeEndgameExportMode || "single";
    const link = document.createElement("a");
    link.download = `cabeca-de-droid-endgame-${gid}-${mode}.png`;
    link.href = canvas.toDataURL("image/png");
    link.click();
};

window.copyEndgameCardToClipboard = async function() {
    const canvas = document.getElementById("endgame-export-canvas");
    const status = document.getElementById("endgame-export-status");
    if (!canvas) return;
    try {
        const blob = await new Promise(resolve => canvas.toBlob(resolve, "image/png"));
        if (!blob || !navigator.clipboard || typeof ClipboardItem === "undefined") {
            throw new Error("Clipboard API unavailable");
        }
        await navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]);
        if (status) status.textContent = window.isEn ? "Copied to clipboard!" : "Copiado para o Discord!";
    } catch (err) {
        if (status) status.textContent = window.isEn ? "Use Download PNG in this browser." : "Use Baixar PNG neste navegador.";
    }
};

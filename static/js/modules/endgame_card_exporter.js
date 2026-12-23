// ==========================================================================
// Módulo: endgame_card_exporter.js
// Cabeça de Droid - Exportador Canvas 2D HD (2400 × 1350 px) Action-Cut
// 100% local via /api/proxy_image com fallback vetorial sem erro CORS
// ==========================================================================

const _EG_GAME_META = {
    hsr: { accent: "#F5B82E", name: "HONKAI: STAR RAIL" },
    genshin: { accent: "#38D6FF", name: "GENSHIN IMPACT" },
    zzz: { accent: "#FF7A1A", name: "ZENLESS ZONE ZERO" },
};

window._activeEndgameExportMode = "single";
window._activeEndgameExportGame = "hsr";

function _egLoadImg(url) {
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

async function _egLoadFirstImg(candidates) {
    for (const u of candidates || []) {
        const img = await _egLoadImg(u);
        if (img && img.width > 0) return img;
    }
    return null;
}

function _egChamfer(ctx, x, y, w, h, cut) {
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.lineTo(x + w - cut, y);
    ctx.lineTo(x + w, y + cut);
    ctx.lineTo(x + w, y + h);
    ctx.lineTo(x + cut, y + h);
    ctx.lineTo(x, y + h - cut);
    ctx.closePath();
}

function _egTrunc(ctx, text, maxW) {
    let s = String(text || "");
    if (ctx.measureText(s).width <= maxW) return s;
    while (s.length > 2 && ctx.measureText(s + "…").width > maxW) s = s.slice(0, -1);
    return s + "…";
}

function _egRvColor(grade) {
    const g = String(grade || "").toUpperCase();
    if (g === "SSS" || g === "SS") return "#F5B82E";
    if (g === "S") return "#38BDF8";
    if (g === "A") return "#34D399";
    if (g === "B") return "#9BA1AE";
    return "#F87171";
}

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

window.renderEndgameCardCanvas = async function(canvas, gameId = "hsr", exportMode = "single") {
    const gid = String(gameId || "hsr").toLowerCase();
    const gMeta = _EG_GAME_META[gid] || _EG_GAME_META.hsr;
    const en = Boolean(window.isEn);
    const W = 2400, H = 1350;
    canvas.width = W;
    canvas.height = H;
    const ctx = canvas.getContext("2d");

    let data = window.cachedEndgameData && window.cachedEndgameData[gid];
    if (!data || !Array.isArray(data.modes)) {
        try {
            const res = await fetch(`/api/endgame/${encodeURIComponent(gid)}?lang=${en ? "en" : "pt"}`);
            if (res.ok) data = await res.json();
        } catch (_) {}
    }
    data = data || { uid: "—", modes: [] };
    const modes = Array.isArray(data.modes) ? data.modes : [];
    const roster = (window.globalRoster && window.globalRoster[gid]) || [];
    const modeIdx = Math.min(window.activeEndgameModeIdx?.[gid] || 0, Math.max(0, modes.length - 1));
    const activeMode = modes[modeIdx] || modes[0] || { name: "Endgame", stage: "", stars: 0, max_stars: 0, teams: [] };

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

    if (exportMode === "dossier") {
        // ===== DOSSIÊ COMPLETO DO CICLO =====
        ctx.fillStyle = gMeta.accent;
        ctx.fillRect(60, 44, 10, 118);
        ctx.font = "800 24px sans-serif";
        ctx.fillText(`${gMeta.name} · ${en ? "ENDGAME DOSSIER" : "DOSSIÊ DO CICLO"}`, 88, 76);
        ctx.fillStyle = "#F2F4F8";
        ctx.font = "900 54px sans-serif";
        ctx.fillText(`UID ${data.uid || "—"}`, 88, 134);

        const totStars = modes.reduce((a, m) => a + (m.cycle_ended ? 0 : Number(m.stars) || 0), 0);
        const maxStars = modes.reduce((a, m) => a + (Number(m.max_stars) || 0), 0);
        _egChamfer(ctx, 1860, 48, 480, 110, 16);
        ctx.fillStyle = "#14161A";
        ctx.fill();
        ctx.strokeStyle = gMeta.accent;
        ctx.lineWidth = 2.5;
        ctx.stroke();
        ctx.fillStyle = "#F5B82E";
        ctx.font = "900 52px sans-serif";
        ctx.textAlign = "right";
        ctx.fillText(maxStars > 0 ? `${totStars}/${maxStars} ★` : `${totStars} ★`, 2310, 122);
        ctx.textAlign = "left";

        const visibleModes = modes.slice(0, 3);
        const colGap = 28;
        const cardW = visibleModes.length ? (2280 - colGap * (visibleModes.length - 1)) / visibleModes.length : 2280;
        for (let i = 0; i < visibleModes.length; i++) {
            const m = visibleModes[i];
            const cx = 60 + i * (cardW + colGap);
            const cy = 210;
            const ch = 1040;
            _egChamfer(ctx, cx, cy, cardW, ch, 20);
            ctx.fillStyle = "#14161A";
            ctx.fill();
            ctx.strokeStyle = "#2B303B";
            ctx.lineWidth = 2.5;
            ctx.stroke();
            ctx.fillStyle = gMeta.accent;
            ctx.fillRect(cx, cy, cardW, 6);

            ctx.fillStyle = "#F2F4F8";
            ctx.font = "900 32px sans-serif";
            ctx.fillText(_egTrunc(ctx, m.name || m.id, cardW - 48), cx + 24, cy + 56);
            ctx.fillStyle = "#9BA1AE";
            ctx.font = "700 20px sans-serif";
            ctx.fillText(_egTrunc(ctx, m.stage || "", cardW - 48), cx + 24, cy + 90);

            const mMetric = [
                m.stars !== null && m.stars !== undefined ? `${m.stars}${m.max_stars ? `/${m.max_stars}` : ""}★` : "",
                m.cycles_used !== null && m.cycles_used !== undefined ? `${m.cycles_used} ${en ? "CYC" : "CICLOS"}` : "",
                m.action_value_used ? `${m.action_value_used} AV` : "",
                m.metric_value && String(m.metric_label || "").toLowerCase().includes("pontua") ? `${m.metric_value} PTS` : "",
            ].filter(Boolean).join("  ·  ");
            ctx.fillStyle = gMeta.accent;
            ctx.font = "800 24px sans-serif";
            ctx.fillText(_egTrunc(ctx, mMetric || "—", cardW - 48), cx + 24, cy + 132);

            const sides = (m.teams || []).slice(0, 4);
            let sy = cy + 170;
            const sideH = Math.min(200, Math.floor((ch - 200) / Math.max(1, sides.length)) - 14);
            for (const s of sides) {
                _egChamfer(ctx, cx + 22, sy, cardW - 44, sideH, 12);
                ctx.fillStyle = "#1B1E24";
                ctx.fill();
                ctx.strokeStyle = "#2B303B";
                ctx.lineWidth = 1.5;
                ctx.stroke();

                ctx.fillStyle = "#CBD5E1";
                ctx.font = "800 18px sans-serif";
                ctx.fillText(_egTrunc(ctx, s.name || "Lado", cardW - 210), cx + 38, sy + 32);
                ctx.fillStyle = gMeta.accent;
                ctx.font = "800 17px sans-serif";
                ctx.textAlign = "right";
                ctx.fillText(`${s.team_cost ?? 0}-COST · ${s.avg_rv_grade || "N/A"}`, cx + cardW - 38, sy + 32);
                ctx.textAlign = "left";

                const chars = (s.characters || []).slice(0, 4);
                const imgs = await Promise.all(chars.map(c => _egLoadImg(c.icon)));
                chars.forEach((c, idxC) => {
                    const ax = cx + 38 + idxC * Math.min(120, Math.floor((cardW - 88) / 4));
                    const ay = sy + 48;
                    const aw = 88;
                    const ah = Math.min(88, sideH - 70);
                    ctx.save();
                    ctx.beginPath();
                    ctx.rect(ax, ay, aw, ah);
                    ctx.clip();
                    ctx.fillStyle = "#0D0E11";
                    ctx.fillRect(ax, ay, aw, ah);
                    if (imgs[idxC]) {
                        const sc = Math.max(aw / imgs[idxC].width, ah / imgs[idxC].height);
                        ctx.drawImage(imgs[idxC], ax + (aw - imgs[idxC].width * sc) / 2, ay, imgs[idxC].width * sc, imgs[idxC].height * sc);
                    }
                    ctx.restore();
                    ctx.strokeStyle = _egRvColor(c.rv_grade);
                    ctx.lineWidth = 2;
                    ctx.strokeRect(ax, ay, aw, ah);
                    if (c.rv_grade && c.rv_grade !== "N/A") {
                        ctx.fillStyle = "rgba(13,14,17,0.9)";
                        ctx.fillRect(ax, ay, 36, 20);
                        ctx.fillStyle = _egRvColor(c.rv_grade);
                        ctx.font = "900 13px sans-serif";
                        ctx.fillText(c.rv_grade, ax + 5, ay + 15);
                    }
                });
                sy += sideH + 14;
            }
        }
    } else {
        // ===== MODO ÚNICO COM SPLASH ART DIAGONAL DO MVP =====
        const teams = activeMode.teams || [];
        const mvpChar = _egFindMvpChar(teams, roster);
        let splashImg = null;
        if (mvpChar && typeof window.resolveCharacterSplashCandidates === "function") {
            const cands = window.resolveCharacterSplashCandidates(mvpChar, gid);
            splashImg = await _egLoadFirstImg([...(cands.splashCandidates || []), mvpChar.icon]);
        } else if (mvpChar && mvpChar.icon) {
            splashImg = await _egLoadImg(mvpChar.icon);
        }

        // Splash diagonal à esquerda (0..780)
        ctx.save();
        ctx.beginPath();
        ctx.moveTo(0, 0);
        ctx.lineTo(790, 0);
        ctx.lineTo(650, H);
        ctx.lineTo(0, H);
        ctx.closePath();
        ctx.clip();
        ctx.fillStyle = "#14161A";
        ctx.fillRect(0, 0, 820, H);
        if (splashImg) {
            const sc = Math.max(820 / splashImg.width, H / splashImg.height);
            const dw = splashImg.width * sc;
            const dh = splashImg.height * sc;
            ctx.drawImage(splashImg, (760 - dw) / 2, (H - dh) / 2, dw, dh);
        }
        const grad = ctx.createLinearGradient(0, H * 0.55, 0, H);
        grad.addColorStop(0, "rgba(13,14,17,0)");
        grad.addColorStop(1, "rgba(13,14,17,0.92)");
        ctx.fillStyle = grad;
        ctx.fillRect(0, 0, 820, H);
        ctx.restore();

        // Linha diagonal de destaque
        ctx.strokeStyle = gMeta.accent;
        ctx.lineWidth = 6;
        ctx.beginPath();
        ctx.moveTo(790, 0);
        ctx.lineTo(650, H);
        ctx.stroke();

        // Selo MVP
        if (mvpChar) {
            ctx.fillStyle = gMeta.accent;
            ctx.font = "800 20px sans-serif";
            ctx.fillText(en ? "RUN MVP" : "MVP DA RUN", 48, 1170);
            ctx.fillStyle = "#F2F4F8";
            ctx.font = "900 44px sans-serif";
            ctx.fillText(_egTrunc(ctx, mvpChar.name, 560), 48, 1222);
            ctx.fillStyle = _egRvColor(mvpChar.overall_grade || mvpChar.rv_grade);
            ctx.font = "800 24px sans-serif";
            ctx.fillText(`${mvpChar.rank_str || ""} · RV ${mvpChar.rv_grade || mvpChar.overall_grade || "N/A"}`, 48, 1260);
        }

        // Cabeçalho direito (x: 820..2340)
        ctx.fillStyle = gMeta.accent;
        ctx.font = "800 24px sans-serif";
        ctx.fillText(`${gMeta.name} · UID ${data.uid || "—"}`, 840, 82);
        ctx.fillStyle = "#F2F4F8";
        ctx.font = "900 54px sans-serif";
        ctx.fillText(_egTrunc(ctx, activeMode.name || "Endgame", 1480), 840, 146);
        ctx.fillStyle = "#9BA1AE";
        ctx.font = "700 24px sans-serif";
        ctx.fillText(_egTrunc(ctx, activeMode.stage || "", 1480), 840, 184);

        // Faixa de KPIs gigantes
        const kpis = [];
        if (activeMode.stars !== null && activeMode.stars !== undefined) {
            kpis.push({ lbl: en ? "STARS" : "ESTRELAS", val: `${activeMode.stars}${activeMode.max_stars ? `/${activeMode.max_stars}` : ""} ★`, col: "#F5B82E" });
        }
        if (activeMode.cycles_used !== null && activeMode.cycles_used !== undefined) {
            kpis.push({ lbl: en ? "CYCLES" : "CICLOS", val: String(activeMode.cycles_used), col: "#38D6FF" });
        }
        if (activeMode.metric_value && String(activeMode.metric_label || "").toLowerCase().includes("pontua")) {
            kpis.push({ lbl: en ? "SCORE" : "PONTOS", val: String(activeMode.metric_value), col: gMeta.accent });
        }
        if (activeMode.action_value_used) {
            kpis.push({ lbl: "ACTION VALUE", val: `${activeMode.action_value_used} AV`, col: "#34D399" });
        }
        if (!kpis.length) {
            kpis.push({ lbl: en ? "STATUS" : "STATUS", val: "CLEARED", col: gMeta.accent });
        }
        const kw = Math.min(350, Math.floor((1500 - (kpis.length - 1) * 20) / kpis.length));
        kpis.slice(0, 4).forEach((k, i) => {
            const kx = 840 + i * (kw + 20);
            _egChamfer(ctx, kx, 214, kw, 118, 14);
            ctx.fillStyle = "#14161A";
            ctx.fill();
            ctx.fillStyle = k.col;
            ctx.fillRect(kx, 228, 6, 90);
            ctx.fillStyle = "#9BA1AE";
            ctx.font = "700 18px sans-serif";
            ctx.fillText(k.lbl, kx + 22, 250);
            ctx.fillStyle = "#F2F4F8";
            ctx.font = "900 46px sans-serif";
            ctx.fillText(k.val, kx + 22, 306);
        });

        // Grade dos lados
        const visibleTeams = teams.slice(0, 6);
        const cols = visibleTeams.length <= 2 ? 1 : 2;
        const rows = Math.ceil(visibleTeams.length / cols);
        const gridY = 368;
        const gridH = 910;
        const gap = 22;
        const sideW = (1500 - gap * (cols - 1)) / cols;
        const sideH = Math.min(280, Math.floor((gridH - gap * (rows - 1)) / Math.max(1, rows)));

        for (let i = 0; i < visibleTeams.length; i++) {
            const t = visibleTeams[i];
            const col = i % cols;
            const row = Math.floor(i / cols);
            const sx = 840 + col * (sideW + gap);
            const sy = gridY + row * (sideH + gap);

            _egChamfer(ctx, sx, sy, sideW, sideH, 16);
            ctx.fillStyle = "#14161A";
            ctx.fill();
            ctx.strokeStyle = "#2B303B";
            ctx.lineWidth = 2;
            ctx.stroke();

            ctx.fillStyle = "#F2F4F8";
            ctx.font = "800 24px sans-serif";
            ctx.fillText(_egTrunc(ctx, t.name || `Lado ${i + 1}`, sideW - 280), sx + 22, sy + 40);

            ctx.textAlign = "right";
            ctx.fillStyle = gMeta.accent;
            ctx.font = "800 20px sans-serif";
            ctx.fillText(`${t.team_cost ?? 0}-COST  ·  RV ${t.avg_rv_grade || "N/A"}`, sx + sideW - 22, sy + 40);
            ctx.textAlign = "left";

            // Chefe e buff
            const bossName = t.boss?.name ? `${en ? "Boss" : "Chefe"}: ${t.boss.name}` : "";
            const buffName = Array.isArray(t.buffs) && t.buffs[0]?.name ? `Buff: ${t.buffs[0].name}` : "";
            const subInfo = [bossName, buffName].filter(Boolean).join("   |   ");
            if (subInfo) {
                ctx.fillStyle = "#9BA1AE";
                ctx.font = "600 16px sans-serif";
                ctx.fillText(_egTrunc(ctx, subInfo, sideW - 44), sx + 22, sy + 68);
            }

            const chars = (t.characters || []).slice(0, 4);
            const imgs = await Promise.all(chars.map(c => _egLoadImg(c.icon)));
            const cardGap = 14;
            const aw = Math.min(132, Math.floor((sideW - 44 - cardGap * 3) / Math.max(1, chars.length)));
            const ah = Math.min(132, sideH - 110);
            chars.forEach((c, idxC) => {
                const ax = sx + 22 + idxC * (aw + cardGap);
                const ay = sy + 86;
                ctx.save();
                ctx.beginPath();
                ctx.rect(ax, ay, aw, ah);
                ctx.clip();
                ctx.fillStyle = "#0D0E11";
                ctx.fillRect(ax, ay, aw, ah);
                if (imgs[idxC]) {
                    const sc = Math.max(aw / imgs[idxC].width, ah / imgs[idxC].height);
                    ctx.drawImage(imgs[idxC], ax + (aw - imgs[idxC].width * sc) / 2, ay, imgs[idxC].width * sc, imgs[idxC].height * sc);
                }
                ctx.restore();
                ctx.strokeStyle = _egRvColor(c.rv_grade);
                ctx.lineWidth = 2.5;
                ctx.strokeRect(ax, ay, aw, ah);

                if (c.rv_grade && c.rv_grade !== "N/A") {
                    ctx.fillStyle = "rgba(13,14,17,0.9)";
                    ctx.fillRect(ax, ay, 42, 24);
                    ctx.fillStyle = _egRvColor(c.rv_grade);
                    ctx.font = "900 14px sans-serif";
                    ctx.fillText(c.rv_grade, ax + 6, ay + 17);
                }
                if (c.rank_str) {
                    ctx.fillStyle = "rgba(13,14,17,0.9)";
                    ctx.fillRect(ax + aw - 40, ay, 40, 24);
                    ctx.fillStyle = "#F2F4F8";
                    ctx.font = "800 14px sans-serif";
                    ctx.textAlign = "center";
                    ctx.fillText(c.rank_str, ax + aw - 20, ay + 17);
                    ctx.textAlign = "left";
                }
                ctx.fillStyle = "#E5E7EB";
                ctx.font = "700 14px sans-serif";
                ctx.fillText(_egTrunc(ctx, c.name || "", aw), ax, ay + ah + 18);
            });
        }
    }

    // Rodapé institucional
    ctx.fillStyle = "#68707E";
    ctx.font = "700 18px sans-serif";
    ctx.fillText("CABEÇA DE DROID  ·  LOCAL TELEMETRY  ·  2400×1350", 60, 1320);
    ctx.textAlign = "right";
    ctx.fillText(new Date().toLocaleDateString(en ? "en-US" : "pt-BR"), 2340, 1320);
    ctx.textAlign = "left";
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

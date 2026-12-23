// ==========================================================================
// Módulo: canvas_kit.js — base comum dos cards exportados (Canvas 2D, 2400×1350)
// Cabeça de Droid - Vanilla ES6 Module
// ==========================================================================

const CARD_W = 2400;
const CARD_H = 1350;
const MARGIN = 60;

const INK = {
    bg: "#0D0E11",
    surface: "#14161A",
    surface2: "#1B1E24",
    surface3: "#242832",
    border: "#2B303B",
    text: "#F2F4F8",
    muted: "#9BA1AE",
    gold: "#F5B82E",
    green: "#34D399",
    blue: "#38BDF8",
    red: "#F87171",
};

const BRANDS = {
    hsr: { accent: "#F5B82E", name: "HONKAI: STAR RAIL" },
    genshin: { accent: "#38D6FF", name: "GENSHIN IMPACT" },
    zzz: { accent: "#FF7A1A", name: "ZENLESS ZONE ZERO" },
};

function brand(gameId) {
    return BRANDS[String(gameId || "").toLowerCase()] || BRANDS.hsr;
}

function font(weight, size, family = "Inter") {
    return `${weight} ${size}px '${family}', sans-serif`;
}

// Imagens externas passam pelo proxy local para não contaminar o canvas (CORS)
const _imageCache = new Map();
function loadImage(url) {
    const raw = String(url || "").trim();
    if (!raw) return Promise.resolve(null);
    const external = /^https?:\/\//.test(raw) && new URL(raw).origin !== window.location.origin;
    const src = external ? `/api/proxy_image?url=${encodeURIComponent(raw)}` : raw;
    if (_imageCache.has(src)) return _imageCache.get(src);
    const pending = new Promise((resolve) => {
        const img = new Image();
        img.crossOrigin = "anonymous";
        const finish = (result) => {
            clearTimeout(timer);
            if (!result) _imageCache.delete(src);
            resolve(result);
        };
        const timer = setTimeout(() => finish(null), 5000);
        img.onload = () => finish(img.naturalWidth > 0 ? img : null);
        img.onerror = () => finish(null);
        img.src = src;
    });
    _imageCache.set(src, pending);
    if (_imageCache.size > 240) _imageCache.delete(_imageCache.keys().next().value);
    return pending;
}

async function loadFirstImage(candidates) {
    for (const url of candidates || []) {
        const img = await loadImage(url);
        if (img) return img;
    }
    return null;
}

function chamferPath(ctx, x, y, w, h, cut = 18) {
    const c = Math.max(0, Math.min(cut, Math.min(w, h) / 3));
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.lineTo(x + w - c, y);
    ctx.lineTo(x + w, y + c);
    ctx.lineTo(x + w, y + h);
    ctx.lineTo(x + c, y + h);
    ctx.lineTo(x, y + h - c);
    ctx.closePath();
}

function drawChamferRect(ctx, x, y, w, h, { cut = 18, fill = INK.surface, stroke = INK.border, lineWidth = 2, accent = null } = {}) {
    chamferPath(ctx, x, y, w, h, cut);
    if (fill) {
        ctx.fillStyle = fill;
        ctx.fill();
    }
    if (stroke) {
        ctx.strokeStyle = stroke;
        ctx.lineWidth = lineWidth;
        ctx.stroke();
    }
    if (accent) {
        ctx.fillStyle = accent;
        ctx.fillRect(x, y, 6, h - Math.min(cut, h / 3));
    }
}

function truncate(ctx, text, maxWidth) {
    let out = String(text ?? "");
    if (!maxWidth || ctx.measureText(out).width <= maxWidth) return out;
    while (out.length > 1 && ctx.measureText(`${out}…`).width > maxWidth) out = out.slice(0, -1);
    return `${out.trimEnd()}…`;
}

// Escreve uma linha e devolve a largura usada
function drawText(ctx, text, x, y, { font: f = font(700, 20), color = INK.text, align = "left", maxWidth = 0 } = {}) {
    ctx.font = f;
    ctx.fillStyle = color;
    ctx.textAlign = align;
    const shown = truncate(ctx, text, maxWidth);
    ctx.fillText(shown, x, y);
    const width = ctx.measureText(shown).width;
    ctx.textAlign = "left";
    return width;
}

// Quebra em até `maxLines` linhas; a última recebe reticências. Devolve a quantidade de linhas.
function drawTextBlock(ctx, text, x, y, { lineHeight, maxLines = 2, maxWidth, ...style }) {
    ctx.font = style.font;
    const lines = [];
    String(text ?? "").split(/\s+/).filter(Boolean).forEach((word) => {
        const candidate = lines.length ? `${lines[lines.length - 1]} ${word}` : word;
        const fits = lines.length && ctx.measureText(candidate).width <= maxWidth;
        if (fits || lines.length === maxLines) lines[lines.length - 1] = candidate;
        else lines.push(word);
    });
    lines.forEach((line, i) => drawText(ctx, line, x, y + i * lineHeight, { ...style, maxWidth }));
    return lines.length;
}

// Selo inclinado (-9°), igual ao .rpg-stamp. `align: "right"` ancora a borda direita em x.
function drawStamp(ctx, text, x, y, { color = INK.gold, solid = false, size = 20, height = 0, align = "left", icon = null } = {}) {
    const label = String(text ?? "").toUpperCase();
    const h = height || Math.round(size * 1.8);
    const skew = Math.round(h * 0.16);
    ctx.font = font(800, size);
    const iconW = icon ? size + 8 : 0;
    const w = Math.ceil(ctx.measureText(label).width) + size * 1.2 + skew + iconW;
    const left = align === "right" ? x - w : x;
    ctx.beginPath();
    ctx.moveTo(left + skew, y);
    ctx.lineTo(left + w, y);
    ctx.lineTo(left + w - skew, y + h);
    ctx.lineTo(left, y + h);
    ctx.closePath();
    ctx.fillStyle = solid ? color : INK.bg;
    ctx.fill();
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    ctx.stroke();
    if (icon) ctx.drawImage(icon, left + skew / 2 + size * 0.6, y + (h - size) / 2, size, size);
    ctx.fillStyle = solid ? INK.bg : color;
    ctx.fillText(label, left + skew / 2 + size * 0.6 + iconW, y + h / 2 + size * 0.36);
    return w;
}

// Recorte "cover" dentro de um retângulo; focusY 0 = topo, 1 = base
function drawCover(ctx, img, x, y, w, h, { focusY = 0.5, zoom = 1 } = {}) {
    if (!img) return;
    const scale = Math.max(w / img.width, h / img.height) * zoom;
    const dw = img.width * scale;
    const dh = img.height * scale;
    ctx.save();
    ctx.beginPath();
    ctx.rect(x, y, w, h);
    ctx.clip();
    ctx.drawImage(img, x + (w - dw) / 2, y + (h - dh) * focusY, dw, dh);
    ctx.restore();
}

function drawPortrait(ctx, img, x, y, w, h, color = INK.border) {
    ctx.fillStyle = INK.bg;
    ctx.fillRect(x, y, w, h);
    drawCover(ctx, img, x, y, w, h, { focusY: 0 });
    ctx.strokeStyle = color;
    ctx.lineWidth = 3;
    ctx.strokeRect(x, y, w, h);
}

function drawKpi(ctx, x, y, w, h, { label, value, color = INK.text }) {
    drawChamferRect(ctx, x, y, w, h, { cut: 14, accent: color });
    drawText(ctx, label, x + 24, y + 36, { font: font(700, 18), color: INK.muted, maxWidth: w - 40 });
    drawText(ctx, value, x + 24, y + h - 24, { font: font(900, 44, "Outfit"), maxWidth: w - 40 });
}

function drawBackdrop(ctx, width = CARD_W, height = CARD_H) {
    ctx.fillStyle = INK.bg;
    ctx.fillRect(0, 0, width, height);
    ctx.strokeStyle = "rgba(255,255,255,0.03)";
    ctx.lineWidth = 2;
    for (let x = -height; x < width + height; x += 68) {
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x + height * 0.42, height);
        ctx.stroke();
    }
}

function drawHeader(ctx, { accent, kicker, title, subtitle = "", maxWidth = 1300, x = MARGIN }) {
    ctx.fillStyle = accent;
    ctx.fillRect(x, 42, 10, 120);
    drawText(ctx, kicker, x + 28, 72, { font: font(800, 24), color: accent, maxWidth });
    drawText(ctx, title, x + 28, 128, { font: font(900, 54, "Outfit"), maxWidth });
    if (subtitle) drawText(ctx, subtitle, x + 28, 162, { font: font(600, 22), color: INK.muted, maxWidth });
}

function drawFooter(ctx, note = "", width = CARD_W, height = CARD_H) {
    const style = { font: font(700, 18), color: INK.muted };
    drawText(ctx, note ? `CABEÇA DE DROID  ·  ${note}` : "CABEÇA DE DROID", MARGIN, height - 30, style);
    drawText(ctx, new Date().toLocaleDateString(window.isEn ? "en-US" : "pt-BR"), width - MARGIN, height - 30, { ...style, align: "right" });
}

// Canvas em branco já no padrão; espera as fontes para não medir texto com a fonte reserva
async function createCard(canvas = document.createElement("canvas")) {
    await Promise.all([document.fonts?.load(font(900, 54, "Outfit")), document.fonts?.load(font(700, 20))]).catch(() => {});
    canvas.width = CARD_W;
    canvas.height = CARD_H;
    const ctx = canvas.getContext("2d");
    drawBackdrop(ctx);
    return { canvas, ctx };
}

function gradeColor(grade) {
    const g = String(grade || "").toUpperCase();
    if (g === "SSS" || g === "SS" || g === "S+") return INK.gold;
    if (g === "S") return INK.blue;
    if (g === "A") return INK.green;
    if (g === "B") return INK.muted;
    return INK.red;
}

function elementColor(element, fallback = INK.muted) {
    const color = window.UiMotion?.getElementAccentColor(element) || "";
    return color.startsWith("#") ? color : fallback;
}

window.CanvasKit = {
    CARD_W, CARD_H, MARGIN, INK, brand, font, loadImage, loadFirstImage, chamferPath, drawChamferRect, truncate, drawText,
    drawTextBlock, drawStamp, drawCover, drawPortrait, drawKpi, drawBackdrop, drawHeader, drawFooter, createCard,
    gradeColor, elementColor,
};

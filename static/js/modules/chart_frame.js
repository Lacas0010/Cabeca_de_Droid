// Gráficos SVG em pixels reais: altura fixa e viewBox na largura do contêiner, sem esticar o texto (UX-06).

const CHART_HEIGHT = 220;
const _observers = new WeakMap();

/** Desenha com a largura real do host e redesenha quando ela muda. `paint(width, height)` devolve o HTML. */
function drawChart(host, paint, onDraw) {
    if (!host) return;
    let last = 0;
    const draw = () => {
        const width = Math.round(host.clientWidth);
        if (width < 40 || width === last) return;
        last = width;
        host.innerHTML = paint(width, CHART_HEIGHT);
        onDraw?.();
    };
    _observers.get(host)?.disconnect();
    draw();
    const observer = new ResizeObserver(() => requestAnimationFrame(draw));
    observer.observe(host);
    _observers.set(host, observer);
}

/** Índices do eixo X que cabem sem encostar um no outro; sempre inclui o primeiro e o último. */
function chartTicks(count, width, minGap = 70) {
    if (count <= 1) return count ? [0] : [];
    const slots = Math.max(1, Math.min(count - 1, Math.floor(width / minGap)));
    return [...new Set(Array.from({ length: slots + 1 }, (_, i) => Math.round((i * (count - 1)) / slots)))];
}

/** 2026-12-14T… → 14/12 (PT) ou Dec 14 (EN). */
function chartDate(iso) {
    const [, m, d] = String(iso || "").match(/^\d{4}-(\d{2})-(\d{2})/) || [];
    if (!d) return "";
    if (!window.isEn) return `${d}/${m}`;
    return `${["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][Number(m) - 1]} ${Number(d)}`;
}

/** Séries que passam do ano: 2026-12-14 → 12/2026. */
function chartMonth(iso) {
    const [, y, m] = String(iso || "").match(/^(\d{4})-(\d{2})/) || [];
    return y ? `${m}/${y}` : "";
}

window.ChartFrame = { draw: drawChart, ticks: chartTicks, date: chartDate, month: chartMonth };

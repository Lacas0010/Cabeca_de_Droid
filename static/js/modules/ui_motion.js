// ==========================================================================
// Módulo: ui_motion.js
// Controlador Central de Coreografia GPU 60fps & Micro-interações RPG
// Cabeça de Droid - Vanilla ES6 Module
// ==========================================================================

const WIPE_ACCENTS = {
    hsr: "#F5B82E",
    genshin: "#38D6FF",
    zzz: "#FF7A1A",
};

const ELEMENT_COLORS = {
    pyro: "#EF4444",
    fire: "#EF4444",
    hydro: "#38BDF8",
    ice: "#38BDF8",
    cryo: "#67E8F9",
    electro: "#A855F7",
    lightning: "#A855F7",
    electric: "#FACC15",
    anemo: "#34D399",
    wind: "#34D399",
    dendro: "#22C55E",
    geo: "#F59E0B",
    imaginary: "#F5B82E",
    physical: "#CBD5E1",
    quantum: "#818CF8",
    ether: "#EC4899",
};

let _wipeSeq = 0;
let _wipeMidTimer = null;
let _wipeEndTimer = null;
let _slashTimer = null;
const _inkBarRegistry = new Set();
let _resizeBound = false;

function isReducedMotion() {
    if (document.documentElement.getAttribute("data-motion") === "reduced") {
        return true;
    }
    return typeof window.matchMedia === "function"
        && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function isFullMotion() {
    return !isReducedMotion();
}

/**
 * Executa a cortina diagonal dupla ao trocar de jogo no HUD.
 * Cancela qualquer animação em andamento de forma segura caso o usuário clique rápido.
 */
function runGameWipe(nextGame, onMidpoint) {
    const seq = ++_wipeSeq;
    if (_wipeMidTimer) {
        clearTimeout(_wipeMidTimer);
        _wipeMidTimer = null;
    }
    if (_wipeEndTimer) {
        clearTimeout(_wipeEndTimer);
        _wipeEndTimer = null;
    }

    const wipe = document.getElementById("rpg-game-wipe");
    if (isReducedMotion() || !wipe) {
        if (wipe) wipe.classList.remove("is-wiping");
        if (typeof onMidpoint === "function") onMidpoint();
        return;
    }

    const accentHex = WIPE_ACCENTS[String(nextGame || "hsr").toLowerCase()] || "#F5B82E";
    wipe.style.setProperty("--wipe-accent", accentHex);
    wipe.classList.remove("is-wiping");
    void wipe.offsetWidth;
    wipe.classList.add("is-wiping");

    _wipeMidTimer = setTimeout(() => {
        _wipeMidTimer = null;
        if (seq !== _wipeSeq) return;
        if (typeof onMidpoint === "function") onMidpoint();
    }, 125);

    _wipeEndTimer = setTimeout(() => {
        _wipeEndTimer = null;
        if (seq !== _wipeSeq) return;
        wipe.classList.remove("is-wiping");
    }, 270);
}

/**
 * Slide direcional de aba principal + Stage Banner kinetic clip + parallax da marca d'água.
 */
function animateTabTransition(paneEl, direction = 1, stageIdx = 0) {
    const shiftPx = (Number(stageIdx || 0) - 2) * -14;
    document.documentElement.style.setProperty("--bg-parallax-x", `${shiftPx}px`);

    if (!paneEl || isReducedMotion()) return;

    paneEl.classList.remove("is-tab-enter-right", "is-tab-enter-left");
    void paneEl.offsetWidth;
    paneEl.classList.add(direction < 0 ? "is-tab-enter-left" : "is-tab-enter-right");

    const art = document.getElementById("stage-art");
    if (art) {
        art.classList.remove("is-banner-reveal");
        void art.offsetWidth;
        art.classList.add("is-banner-reveal");
    }
}

/**
 * Atualiza um Ink Bar deslizante GPU (`translate3d + scaleX`) sob o item ativo.
 */
function updateInkBar(containerEl, activeEl) {
    if (!containerEl) return;
    _inkBarRegistry.add(containerEl);

    if (!_resizeBound) {
        _resizeBound = true;
        let rafId = 0;
        window.addEventListener("resize", () => {
            if (rafId) cancelAnimationFrame(rafId);
            rafId = requestAnimationFrame(() => {
                _inkBarRegistry.forEach(cont => {
                    if (!document.body.contains(cont)) return;
                    const active = cont.querySelector(".active");
                    if (active) updateInkBar(cont, active);
                });
            });
        });
    }

    if (!containerEl.style.position) {
        containerEl.style.position = "relative";
    }
    let bar = containerEl.querySelector(":scope > .rpg-ink-bar");
    if (!bar) {
        bar = document.createElement("div");
        bar.className = "rpg-ink-bar";
        bar.setAttribute("aria-hidden", "true");
        containerEl.appendChild(bar);
    }

    if (!activeEl || !activeEl.offsetWidth) {
        bar.style.opacity = "0";
        return;
    }

    const left = activeEl.offsetLeft;
    const width = activeEl.offsetWidth;
    // bar fica em bottom: 0; se a lista quebrar linha, sobe até a base do item ativo
    const dy = Math.min(0, activeEl.offsetTop + activeEl.offsetHeight - containerEl.clientHeight);
    bar.style.transform = `translate3d(${left}px, ${dy}px, 0) scaleX(${width})`;
    bar.style.opacity = "1";
    revealActiveTab(containerEl, activeEl);
}

/**
 * Centraliza o item ativo em barras roláveis e marca as bordas com conteúdo escondido
 * (.is-overflow-start / .is-overflow-end, em css/rpg_motion.css). hostEl recebe as classes quando a
 * barra rolável está em shadow DOM.
 */
function revealActiveTab(scrollerEl, activeEl, hostEl = scrollerEl) {
    if (!scrollerEl) return;
    const syncHints = () => {
        const max = scrollerEl.scrollWidth - scrollerEl.clientWidth;
        hostEl.classList.toggle("is-overflow-start", max > 4 && scrollerEl.scrollLeft > 4);
        hostEl.classList.toggle("is-overflow-end", max > 4 && scrollerEl.scrollLeft < max - 4);
    };
    if (!scrollerEl._overflowHintsBound) {
        scrollerEl._overflowHintsBound = true;
        scrollerEl.addEventListener("scroll", syncHints, { passive: true });
        new ResizeObserver(syncHints).observe(scrollerEl);
    }
    if (activeEl && scrollerEl.scrollWidth > scrollerEl.clientWidth + 4) {
        activeEl.scrollIntoView({ inline: "center", block: "nearest" });
    }
    syncHints();
}

function bindSakugaTabsOverflow() {
    document.querySelectorAll("sakuga-tabs").forEach(host => {
        const scroller = host.shadowRoot?.querySelector(".tabs");
        if (!scroller) return;
        const reveal = () => {
            if (host.offsetParent) revealActiveTab(scroller, scroller.querySelector('[aria-selected="true"]'), host);
        };
        // aria-selected cobre clique e troca por código (el.selected = n), que não dispara change
        new MutationObserver(reveal).observe(scroller, { subtree: true, attributeFilter: ["aria-selected"] });
        new ResizeObserver(reveal).observe(host);
        reveal();
    });
}
if (document.readyState === "complete") bindSakugaTabsOverflow();
else window.addEventListener("load", bindSakugaTabsOverflow, { once: true });

/**
 * Cross-slide direcional para painéis de sub-abas.
 */
function animateSubview(panelEl, direction = 1) {
    if (!panelEl || isReducedMotion()) return;
    panelEl.classList.remove("is-subview-enter-right", "is-subview-enter-left");
    void panelEl.offsetWidth;
    panelEl.classList.add(direction < 0 ? "is-subview-enter-left" : "is-subview-enter-right");
}

/**
 * Cascata inteligente (22ms/item) com teto máximo (12 itens / ~260ms).
 */
function applyStagger(containerEl, selector, maxItems = 12) {
    if (!containerEl || !selector) return;
    const items = containerEl.querySelectorAll(selector);
    const full = isFullMotion();
    items.forEach((item, idx) => {
        item.classList.remove("rpg-stagger-item");
        item.style.removeProperty("--stagger-i");
        if (full && idx < maxItems) {
            item.style.setProperty("--stagger-i", String(idx));
            item.classList.add("rpg-stagger-item");
        }
    });
}

/**
 * Count-up rápido (240ms) para métricas chave. Respeita Reduced Motion instantaneamente.
 */
function animateCountUp(el, targetValue, opts = {}) {
    if (!el) return;
    if (el._countUpRaf) {
        cancelAnimationFrame(el._countUpRaf);
        el._countUpRaf = null;
    }

    const target = Number(targetValue);
    const decimals = Number.isInteger(opts.decimals) ? opts.decimals : 0;
    const prefix = opts.prefix || "";
    const suffix = opts.suffix || "";
    const duration = Math.max(80, Number(opts.duration) || 240);

    if (!Number.isFinite(target)) return;

    const formatVal = (val) => `${prefix}${decimals > 0 ? val.toFixed(decimals) : Math.round(val)}${suffix}`;

    if (isReducedMotion()) {
        el.textContent = formatVal(target);
        return;
    }

    const startTime = performance.now();
    const step = (now) => {
        const elapsed = now - startTime;
        const t = Math.min(1, elapsed / duration);
        const eased = 1 - Math.pow(1 - t, 3);
        const current = target * eased;
        el.textContent = formatVal(t >= 1 ? target : current);
        if (t < 1) {
            el._countUpRaf = requestAnimationFrame(step);
        } else {
            el._countUpRaf = null;
        }
    };
    el._countUpRaf = requestAnimationFrame(step);
}

function getElementAccentColor(elementName) {
    const key = String(elementName || "").trim().toLowerCase();
    return ELEMENT_COLORS[key] || "var(--game-accent)";
}

function setInspectorElementColor(elementName) {
    const color = getElementAccentColor(elementName);
    const inspector = document.getElementById("build-inspector");
    if (inspector) {
        inspector.style.setProperty("--ins-el-color", color);
        inspector.style.setProperty("--char-element-accent", color);
    }
    const slash = document.getElementById("ins-element-slash");
    if (slash) {
        slash.style.setProperty("--ins-el-color", color);
    }
    return color;
}

/**
 * Dispara faixa diagonal na cor do elemento ao abrir o Build Inspector em tela cheia.
 */
function triggerElementSlash(elementName) {
    const color = setInspectorElementColor(elementName);
    const slash = document.getElementById("ins-element-slash");
    if (!slash || isReducedMotion()) return;
    if (_slashTimer) {
        clearTimeout(_slashTimer);
        _slashTimer = null;
    }
    slash.style.setProperty("--ins-el-color", color);
    slash.classList.remove("is-slashing");
    void slash.offsetWidth;
    slash.classList.add("is-slashing");
    _slashTimer = setTimeout(() => {
        slash.classList.remove("is-slashing");
        _slashTimer = null;
    }, 290);
}

let _morphSeq = 0;

function _isOnScreen(el) {
    const rect = el?.getBoundingClientRect();
    if (!rect?.width) return false;
    const view = el.closest(".main-content")?.getBoundingClientRect() || { top: 0, bottom: window.innerHeight };
    return rect.top >= view.top - 1 && rect.bottom <= Math.min(view.bottom, window.innerHeight) + 1;
}

/**
 * Transforma fromEl em getToEl() enquanto update() troca a tela. O nome da transição só existe nesses dois
 * elementos e só durante a troca. Sem suporte, com movimento reduzido ou com a origem fora da vista,
 * chama update() direto e devolve false.
 */
function morphElement(fromEl, getToEl, color, update) {
    if (isReducedMotion() || typeof document.startViewTransition !== "function" || !_isOnScreen(fromEl)) {
        update();
        return false;
    }
    const root = document.documentElement;
    const seq = ++_morphSeq;
    let toEl = null;
    root.style.setProperty("--morph-color", color);
    root.classList.add("is-morphing");
    fromEl.style.viewTransitionName = "char-portrait";
    const transition = document.startViewTransition(() => {
        fromEl.style.viewTransitionName = "";
        update();
        toEl = getToEl();
        const rect = toEl?.getBoundingClientRect();
        const centerY = rect ? rect.top + rect.height / 2 : -1;
        if (!rect?.width || centerY < 0 || centerY > window.innerHeight) toEl = null;
        if (toEl) toEl.style.viewTransitionName = "char-portrait";
    });
    transition.ready.catch(() => {});
    transition.finished.catch(() => {}).then(() => {
        if (toEl) toEl.style.viewTransitionName = "";
        if (seq === _morphSeq) root.classList.remove("is-morphing");
    });
    return true;
}

/**
 * Atualiza a tarja de destaque animada no Ctrl+K acompanhando o item ativo.
 */
function syncQuickSearchHighlight(listEl, activeEl) {
    if (!listEl) return;
    let hl = listEl.querySelector("#qs-active-highlight");
    if (!hl) {
        hl = document.createElement("div");
        hl.id = "qs-active-highlight";
        hl.className = "qs-active-highlight";
        hl.setAttribute("aria-hidden", "true");
        listEl.prepend(hl);
    }
    if (!activeEl) {
        hl.style.opacity = "0";
        return;
    }
    const top = activeEl.offsetTop;
    const height = activeEl.offsetHeight;
    hl.style.height = `${Math.max(32, height)}px`;
    hl.style.transform = `translate3d(0, ${top}px, 0)`;
    hl.style.opacity = "1";
}

window.UiMotion = {
    isReducedMotion,
    isFullMotion,
    runGameWipe,
    animateTabTransition,
    updateInkBar,
    revealActiveTab,
    animateSubview,
    applyStagger,
    animateCountUp,
    getElementAccentColor,
    setInspectorElementColor,
    triggerElementSlash,
    morphElement,
    syncQuickSearchHighlight,
};

export {
    isReducedMotion,
    isFullMotion,
    runGameWipe,
    animateTabTransition,
    updateInkBar,
    revealActiveTab,
    animateSubview,
    applyStagger,
    animateCountUp,
    getElementAccentColor,
    setInspectorElementColor,
    triggerElementSlash,
    morphElement,
    syncQuickSearchHighlight,
};

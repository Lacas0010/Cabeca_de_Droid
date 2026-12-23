// ==========================================================================
// Módulo: gacha_sim.js
// Cabeça de Droid - Vanilla ES6 Module
// ==========================================================================

// ==========================================
// SIMULADOR DE GACHA ULTRA PREMIUM LOGIC
// ==========================================

window.GACHA_TERMS = {
    genshin: {
        gameName: "Genshin Impact",
        currency: "Gemas",
        gemCostPerPull: 160,
        term: "Constelação",
        termPlural: "Constelações",
        prefix: "C",
        unownedLabel: "Não possui (0 cópias)",
        ranks: [
            { val: 0, label: "C0 (Personagem Base)" },
            { val: 1, label: "C1 (1ª Constelação)" },
            { val: 2, label: "C2 (2ª Constelação)" },
            { val: 3, label: "C3 (3ª Constelação)" },
            { val: 4, label: "C4 (4ª Constelação)" },
            { val: 5, label: "C5 (5ª Constelação)" },
            { val: 6, label: "C6 (Constelação Máxima)" }
        ],
        character: {
            term: "Constelação",
            termPlural: "Constelações",
            prefix: "C",
            unownedLabel: "Não possui (0 cópias)",
            maxPity: 89,
            pityTitle: "Pity de Personagem (0-89):",
            guaranteedNormal: "50/50 Ativo (Normal)",
            guaranteedWon: "Garantido (Perdeu 50/50 anterior)",
            ranks: [
                { val: 0, label: "C0 (Personagem Base)" },
                { val: 1, label: "C1 (1ª Constelação)" },
                { val: 2, label: "C2 (2ª Constelação)" },
                { val: 3, label: "C3 (3ª Constelação)" },
                { val: 4, label: "C4 (4ª Constelação)" },
                { val: 5, label: "C5 (5ª Constelação)" },
                { val: 6, label: "C6 (Constelação Máxima)" }
            ]
        },
        weapon: {
            term: "Refinamento",
            termPlural: "Refinamentos",
            prefix: "R",
            unownedLabel: "Não possui a arma (0 cópias)",
            maxPity: 79,
            pityTitle: "Pity de Arma (0-79):",
            guaranteedNormal: "Caminho Divino / 75/25 Ativo",
            guaranteedWon: "Garantido (Destino / 100%)",
            ranks: [
                { val: 0, label: "R1 (Arma Base)" },
                { val: 1, label: "R2 (Refinamento 2)" },
                { val: 2, label: "R3 (Refinamento 3)" },
                { val: 3, label: "R4 (Refinamento 4)" },
                { val: 4, label: "R5 (Refinamento Máximo)" }
            ]
        }
    },
    hsr: {
        gameName: "Honkai: Star Rail",
        currency: "Jades",
        gemCostPerPull: 160,
        term: "Eidolon",
        termPlural: "Eidolons",
        prefix: "E",
        unownedLabel: "Não possui (0 cópias)",
        ranks: [
            { val: 0, label: "E0 (Personagem Base)" },
            { val: 1, label: "E1 (1º Eidolon)" },
            { val: 2, label: "E2 (2º Eidolon)" },
            { val: 3, label: "E3 (3º Eidolon)" },
            { val: 4, label: "E4 (4º Eidolon)" },
            { val: 5, label: "E5 (5º Eidolon)" },
            { val: 6, label: "E6 (Eidolon Máximo)" }
        ],
        character: {
            term: "Eidolon",
            termPlural: "Eidolons",
            prefix: "E",
            unownedLabel: "Não possui (0 cópias)",
            maxPity: 89,
            pityTitle: "Pity de Personagem (0-89):",
            guaranteedNormal: "50/50 Ativo (Normal)",
            guaranteedWon: "Garantido (Perdeu 50/50 anterior)",
            ranks: [
                { val: 0, label: "E0 (Personagem Base)" },
                { val: 1, label: "E1 (1º Eidolon)" },
                { val: 2, label: "E2 (2º Eidolon)" },
                { val: 3, label: "E3 (3º Eidolon)" },
                { val: 4, label: "E4 (4º Eidolon)" },
                { val: 5, label: "E5 (5º Eidolon)" },
                { val: 6, label: "E6 (Eidolon Máximo)" }
            ]
        },
        weapon: {
            term: "Sobreposição",
            termPlural: "Sobreposições",
            prefix: "S",
            unownedLabel: "Não possui o Cone de Luz (0 cópias)",
            maxPity: 79,
            pityTitle: "Pity de Cone de Luz (0-79):",
            guaranteedNormal: "75/25 Ativo (Normal)",
            guaranteedWon: "Garantido (Perdeu 75/25 anterior)",
            ranks: [
                { val: 0, label: "S1 (Cone de Luz Base)" },
                { val: 1, label: "S2 (Sobreposição 2)" },
                { val: 2, label: "S3 (Sobreposição 3)" },
                { val: 3, label: "S4 (Sobreposição 4)" },
                { val: 4, label: "S5 (Sobreposição Máxima)" }
            ]
        }
    },
    zzz: {
        gameName: "Zenless Zone Zero",
        currency: "Policromos",
        gemCostPerPull: 160,
        term: "Mindscape Cinema",
        termPlural: "Mindscapes",
        prefix: "M",
        unownedLabel: "Não possui (0 cópias)",
        ranks: [
            { val: 0, label: "M0 (Agente Base)" },
            { val: 1, label: "M1 (1º Cinema)" },
            { val: 2, label: "M2 (2º Cinema)" },
            { val: 3, label: "M3 (3º Cinema)" },
            { val: 4, label: "M4 (4º Cinema)" },
            { val: 5, label: "M5 (5º Cinema)" },
            { val: 6, label: "M6 (Mindscape Máximo)" }
        ],
        character: {
            term: "Mindscape Cinema",
            termPlural: "Mindscapes",
            prefix: "M",
            unownedLabel: "Não possui (0 cópias)",
            maxPity: 89,
            pityTitle: "Pity de Agente (0-89):",
            guaranteedNormal: "50/50 Ativo (Normal)",
            guaranteedWon: "Garantido (Perdeu 50/50 anterior)",
            ranks: [
                { val: 0, label: "M0 (Agente Base)" },
                { val: 1, label: "M1 (1º Cinema)" },
                { val: 2, label: "M2 (2º Cinema)" },
                { val: 3, label: "M3 (3º Cinema)" },
                { val: 4, label: "M4 (4º Cinema)" },
                { val: 5, label: "M5 (5º Cinema)" },
                { val: 6, label: "M6 (Mindscape Máximo)" }
            ]
        },
        weapon: {
            term: "Modificação de Motor",
            termPlural: "Modificações",
            prefix: "★",
            unownedLabel: "Não possui o Motor-W (0 cópias)",
            maxPity: 79,
            pityTitle: "Pity de Motor-W (0-79):",
            guaranteedNormal: "75/25 Ativo (Normal)",
            guaranteedWon: "Garantido (Perdeu 75/25 anterior)",
            ranks: [
                { val: 0, label: "★1 (Motor-W Base)" },
                { val: 1, label: "★2 (Modificação 2)" },
                { val: 2, label: "★3 (Modificação 3)" },
                { val: 3, label: "★4 (Modificação 4)" },
                { val: 4, label: "★5 (Modificação Máxima)" }
            ]
        }
    }
};

window.getGachaTerms = function(gameId, bannerType = "character") {

    const g = window.GACHA_TERMS[gameId] || window.GACHA_TERMS.genshin;
    const bType = (bannerType || "character").toLowerCase();
    const typeTerms = g[bType] || g.character || g;

    if (!isEn) {
        return {
            gameName: g.gameName,
            currency: g.currency,
            gemCostPerPull: g.gemCostPerPull,
            term: typeTerms.term,
            termPlural: typeTerms.termPlural,
            prefix: typeTerms.prefix,
            unownedLabel: typeTerms.unownedLabel,
            maxPity: typeTerms.maxPity || 89,
            pityTitle: typeTerms.pityTitle || "Pity Atual (0-89):",
            guaranteedNormal: typeTerms.guaranteedNormal || "50/50 Ativo (Normal)",
            guaranteedWon: typeTerms.guaranteedWon || "Garantido",
            ranks: typeTerms.ranks || []
        };
    }

    // English Terms
    let currencyEn = "Primogems";
    if (gameId === "hsr") currencyEn = "Stellar Jades";
    else if (gameId === "zzz") currencyEn = "Polychromes";

    let termEn = "Constellation";
    let termPluralEn = "Constellations";
    let unownedEn = "Not owned (0 copies)";
    let pityTitleEn = "Character Pity (0-89):";
    let guarNormEn = "50/50 Active (Normal)";
    let guarWonEn = "Guaranteed (Lost previous 50/50)";
    let ranksEn = [];

    if (bType === "weapon") {
        if (gameId === "genshin") {
            termEn = "Refinement";
            termPluralEn = "Refinements";
            unownedEn = "Weapon not owned (0 copies)";
            pityTitleEn = "Weapon Pity (0-79):";
            guarNormEn = "Epitomized Path / 75/25 Active";
            guarWonEn = "Guaranteed (Fate / 100%)";
            ranksEn = [
                { val: 0, label: "R1 (Base Weapon)" },
                { val: 1, label: "R2 (Refinement 2)" },
                { val: 2, label: "R3 (Refinement 3)" },
                { val: 3, label: "R4 (Refinement 4)" },
                { val: 4, label: "R5 (Max Refinement)" }
            ];
        } else if (gameId === "hsr") {
            termEn = "Superimposition";
            termPluralEn = "Superimpositions";
            unownedEn = "Light Cone not owned (0 copies)";
            pityTitleEn = "Light Cone Pity (0-79):";
            guarNormEn = "75/25 Active (Normal)";
            guarWonEn = "Guaranteed (Lost previous 75/25)";
            ranksEn = [
                { val: 0, label: "S1 (Base Light Cone)" },
                { val: 1, label: "S2 (Superimposition 2)" },
                { val: 2, label: "S3 (Superimposition 3)" },
                { val: 3, label: "S4 (Superimposition 4)" },
                { val: 4, label: "S5 (Max Superimposition)" }
            ];
        } else if (gameId === "zzz") {
            termEn = "Modification";
            termPluralEn = "Modifications";
            unownedEn = "W-Engine not owned (0 copies)";
            pityTitleEn = "W-Engine Pity (0-79):";
            guarNormEn = "75/25 Active (Normal)";
            guarWonEn = "Guaranteed (Lost previous 75/25)";
            ranksEn = [
                { val: 0, label: "W1 (Base W-Engine)" },
                { val: 1, label: "W2 (Modification 2)" },
                { val: 2, label: "W3 (Modification 3)" },
                { val: 3, label: "W4 (Modification 4)" },
                { val: 4, label: "W5 (Max Modification)" }
            ];
        }
    } else {
        if (gameId === "genshin") {
            ranksEn = [
                { val: 0, label: "C0 (Base Character)" },
                { val: 1, label: "C1 (1st Constellation)" },
                { val: 2, label: "C2 (2nd Constellation)" },
                { val: 3, label: "C3 (3rd Constellation)" },
                { val: 4, label: "C4 (4th Constellation)" },
                { val: 5, label: "C5 (5th Constellation)" },
                { val: 6, label: "C6 (Max Constellation)" }
            ];
        } else if (gameId === "hsr") {
            termEn = "Eidolon";
            termPluralEn = "Eidolons";
            pityTitleEn = "Character Pity (0-89):";
            ranksEn = [
                { val: 0, label: "E0 (Base Character)" },
                { val: 1, label: "E1 (1st Eidolon)" },
                { val: 2, label: "E2 (2nd Eidolon)" },
                { val: 3, label: "E3 (3rd Eidolon)" },
                { val: 4, label: "E4 (4th Eidolon)" },
                { val: 5, label: "E5 (5th Eidolon)" },
                { val: 6, label: "E6 (Max Eidolon)" }
            ];
        } else if (gameId === "zzz") {
            termEn = "Mindscape Cinema";
            termPluralEn = "Mindscapes";
            pityTitleEn = "Agent Pity (0-89):";
            ranksEn = [
                { val: 0, label: "M0 (Base Agent)" },
                { val: 1, label: "M1 (1st Cinema)" },
                { val: 2, label: "M2 (2nd Cinema)" },
                { val: 3, label: "M3 (3rd Cinema)" },
                { val: 4, label: "M4 (4th Cinema)" },
                { val: 5, label: "M5 (5th Cinema)" },
                { val: 6, label: "M6 (Max Cinema)" }
            ];
        }
    }

    return {
        gameName: g.gameName,
        currency: currencyEn,
        gemCostPerPull: g.gemCostPerPull,
        term: termEn,
        termPlural: termPluralEn,
        prefix: typeTerms.prefix,
        unownedLabel: unownedEn,
        maxPity: typeTerms.maxPity || 89,
        pityTitle: pityTitleEn,
        guaranteedNormal: guarNormEn,
        guaranteedWon: guarWonEn,
        ranks: ranksEn
    };
};

window.gachaState = {
    gameId: "genshin",
    bannerType: "character",
    charList: [],
    selectedChar: null
};

window.addGachaPulls = function(amount) {
    const pullInput = document.getElementById("tab-gacha-pulls");
    if (!pullInput) return;
    const current = parseInt(pullInput.value) || 0;
    pullInput.value = current + amount;
    window.updateGachaGemConversion();
};

window.syncGachaResourceIcons = function(gameId) {
    const gid = (gameId || document.getElementById("tab-gacha-game-select")?.value || "genshin").toLowerCase();
    const ticketUrl = typeof window.getResourceIconUrl === "function"
        ? window.getResourceIconUrl(gid, "ticket")
        : `/assets/resources/${gid}_ticket.png?v=1`;
    const ticketWrap = document.getElementById("gacha-pulls-ticket-icon");
    if (ticketWrap && typeof window.renderResourceIcon === "function") {
        ticketWrap.innerHTML = window.renderResourceIcon(gid, "ticket", { size: 16 });
    }
    document.querySelectorAll("#gacha-view-sim .gacha-btn-ticket-icon").forEach(img => {
        img.style.display = "";
        img.src = ticketUrl;
    });
};

window.updateGachaGemConversion = function() {
    const gameId = document.getElementById("tab-gacha-game-select")?.value || "genshin";
    const terms = (typeof window.getGachaTerms === "function") ? window.getGachaTerms(gameId) : (window.GACHA_TERMS[gameId] || window.GACHA_TERMS.genshin);
    const pulls = parseInt(document.getElementById("tab-gacha-pulls")?.value) || 0;
    const gems = pulls * (terms.gemCostPerPull || 160);
    const convertLbl = document.getElementById("gacha-gems-convert-lbl");
    if (convertLbl) {
        const iconHtml = typeof window.renderResourceIcon === "function"
            ? window.renderResourceIcon(gameId, "currency", { size: 15, title: terms.currency })
            : "";
        const text = window.isEn
            ? `(Equivalent to ${gems.toLocaleString()} ${terms.currency})`
            : `(Equivale a ${gems.toLocaleString()} ${terms.currency})`;
        convertLbl.innerHTML = `${iconHtml}<span>${escapeHtml(text)}</span>`;
    }
    window.syncGachaResourceIcons(gameId);
};

window.initGachaSimulator = async function() {
    if (typeof window.initGachaNavigation === "function") {
        window.initGachaNavigation();
    }
    if (window._gachaSimulatorInitialized) {
        return;
    }
    window._gachaSimulatorInitialized = true;

    const gamePills = document.querySelectorAll("#gacha-game-pills .gacha-game-pill");
    const gameSelectHidden = document.getElementById("tab-gacha-game-select");
    const simTypePills = document.querySelectorAll("#gacha-sim-type-pills .sim-type-btn");
    const bannerTypeHidden = document.getElementById("tab-gacha-banner-type");
    const charSelect = document.getElementById("tab-gacha-char-select");
    const currentRankSelect = document.getElementById("tab-gacha-current-rank");
    const pullsInput = document.getElementById("tab-gacha-pulls");
    const runBtn = document.getElementById("tab-btn-run-gacha-sim");

    if (pullsInput && !pullsInput.dataset.bound) {
        pullsInput.dataset.bound = "true";
        pullsInput.addEventListener("input", window.updateGachaGemConversion);
    }

    // Usabilidade por teclado (Enter para simular no Simulador e Forecast)
    ["tab-gacha-pulls", "tab-gacha-pity"].forEach(id => {
        const el = document.getElementById(id);
        if (el && !el.dataset.enterBound) {
            el.dataset.enterBound = "true";
            el.addEventListener("keydown", (e) => {
                if (e.key === "Enter") {
                    e.preventDefault();
                    document.getElementById("tab-btn-run-gacha-sim")?.click();
                }
            });
        }
    });
    ["forecast-pulls-cur", "forecast-pity-cur"].forEach(id => {
        const el = document.getElementById(id);
        if (el && !el.dataset.enterBound) {
            el.dataset.enterBound = "true";
            el.addEventListener("keydown", (e) => {
                if (e.key === "Enter") {
                    e.preventDefault();
                    document.getElementById("btn-run-forecast-calc")?.click();
                }
            });
        }
    });

    // Toggle de Jogos (Genshin, HSR, ZZZ)
    gamePills.forEach(pill => {
        if (pill.dataset.bound) return;
        pill.dataset.bound = "true";
        pill.addEventListener("click", async () => {
            gamePills.forEach(p => p.classList.remove("active"));
            pill.classList.add("active");
            const gameId = pill.dataset.game;
            if (gameSelectHidden) gameSelectHidden.value = gameId;
            window.gachaState.gameId = gameId;
            const bType = bannerTypeHidden ? bannerTypeHidden.value : "character";
            window.updateGachaLabels(gameId, bType);
            await window.loadGachaCharacters(gameId, bType);
            window.updateGachaGemConversion();
        });
    });

    // Toggle de Categoria de Banner (Personagens vs Armas/Cones/Motores-W)
    simTypePills.forEach(pill => {
        if (pill.dataset.bound) return;
        pill.dataset.bound = "true";
        pill.addEventListener("click", async () => {
            simTypePills.forEach(p => p.classList.remove("active"));
            pill.classList.add("active");
            const bType = pill.dataset.type || "character";
            if (bannerTypeHidden) bannerTypeHidden.value = bType;
            window.gachaState.bannerType = bType;
            const gameId = gameSelectHidden ? gameSelectHidden.value : "genshin";
            window.updateGachaLabels(gameId, bType);
            await window.loadGachaCharacters(gameId, bType);
        });
    });

    if (charSelect && !charSelect.dataset.bound) {
        charSelect.dataset.bound = "true";
        charSelect.addEventListener("change", () => {
            const charName = charSelect.value;
            window.updateGachaCharPreview(charName);
        });
    }

    if (currentRankSelect && !currentRankSelect.dataset.bound) {
        currentRankSelect.dataset.bound = "true";
        currentRankSelect.addEventListener("change", () => {
            window.updateTargetRankOptions();
        });
    }

    if (runBtn) {
        runBtn.onclick = window.runGachaSimulation;
    }

    const initGame = gameSelectHidden?.value || window.gachaState?.gameId || "genshin";
    const initType = bannerTypeHidden?.value || window.gachaState?.bannerType || "character";
    window.gachaState.gameId = initGame;
    window.gachaState.bannerType = initType;
    window.updateGachaLabels(initGame, initType);
    await window.loadGachaCharacters(initGame, initType);
    window.updateGachaGemConversion();
};

window.updateGachaLabels = function(gameId, bannerType = "character") {
    const terms = window.getGachaTerms(gameId, bannerType);
    
    const lblCurrent = document.getElementById("lbl-gacha-current-rank");
    const lblTarget = document.getElementById("lbl-gacha-target-rank");
    if (lblCurrent) lblCurrent.innerText = `${terms.term} Atual:`;
    if (lblTarget) lblTarget.innerText = `Meta de ${terms.term}:`;

    const lblPity = document.getElementById("lbl-gacha-pity-title");
    if (lblPity) lblPity.innerText = terms.pityTitle;

    const lblGuaranteed = document.getElementById("lbl-gacha-guaranteed-title");
    if (lblGuaranteed) {
        lblGuaranteed.innerText = bannerType === "weapon" ? "Garantido / Caminho Divino:" : "Estado do 50/50:";
    }

    const pityInput = document.getElementById("tab-gacha-pity");
    if (pityInput) {
        pityInput.max = String(terms.maxPity);
    }

    const guaranteedSelect = document.getElementById("tab-gacha-guaranteed");
    if (guaranteedSelect) {
        const curVal = guaranteedSelect.value;
        guaranteedSelect.innerHTML = `
            <option value="false">${escapeHtml(terms.guaranteedNormal)}</option>
            <option value="true">${terms.guaranteedWon}</option>
        `;
        guaranteedSelect.value = curVal;
    }

    const currentRankSelect = document.getElementById("tab-gacha-current-rank");
    if (currentRankSelect) {
        currentRankSelect.innerHTML = `<option value="-1">${escapeHtml(terms.unownedLabel)}</option>`;
        terms.ranks.forEach(r => {
            const opt = document.createElement("option");
            opt.value = r.val;
            opt.innerText = r.label;
            currentRankSelect.appendChild(opt);
        });
    }

    window.updateTargetRankOptions();
};

window.updateTargetRankOptions = function() {
    const gameId = document.getElementById("tab-gacha-game-select")?.value || "genshin";
    const bannerType = document.getElementById("tab-gacha-banner-type")?.value || "character";
    const terms = window.getGachaTerms(gameId, bannerType);
    const currentRank = parseInt(document.getElementById("tab-gacha-current-rank")?.value ?? -1);
    const targetRankSelect = document.getElementById("tab-gacha-target-rank");

    if (!targetRankSelect) return;
    const prevTargetVal = parseInt(targetRankSelect.value ?? (bannerType === "weapon" ? 4 : 6));

    targetRankSelect.innerHTML = "";
    terms.ranks.forEach(r => {
        if (r.val > currentRank || (currentRank === -1 && r.val >= 0)) {
            const opt = document.createElement("option");
            opt.value = r.val;

            let extraStr = "";
            if (currentRank < 0) {
                extraStr = r.val === 0 
                    ? (bannerType === "weapon" ? (isEn ? " (Obtain 1st Weapon/Cone)" : " (Garantir 1ª Arma/Cone)") : (isEn ? " (Obtain 1st Character)" : " (Garantir 1º Personagem)")) 
                    : (isEn ? ` (+${r.val + 1} copies)` : ` (+${r.val + 1} cópias)`);
            } else {
                const needed = r.val - currentRank;
                extraStr = needed === 1 
                    ? (isEn ? " (+1 additional copy)" : " (+1 cópia adicional)") 
                    : (isEn ? ` (+${needed} additional copies)` : ` (+${needed} cópias adicionais)`);
            }
            opt.innerText = `${terms.prefix}${bannerType === "weapon" ? r.val + 1 : r.val}${extraStr}`;
            targetRankSelect.appendChild(opt);
        }
    });

    if (prevTargetVal > currentRank) {
        targetRankSelect.value = prevTargetVal;
    } else {
        const lastOpt = targetRankSelect.options[targetRankSelect.options.length - 1];
        if (lastOpt) targetRankSelect.value = lastOpt.value;
    }
};

let _gachaCharController = null;
let _gachaCharReqId = 0;
let _pendingBannerPrefill = null;

window.prefillGachaBannerTarget = async function(gameId, characterName = "", bannerType = "character") {
    const cleanGame = String(gameId || "genshin").toLowerCase().trim();
    const cleanType = bannerType === "weapon" ? "weapon" : "character";
    const cleanChar = String(characterName || "").trim();

    _pendingBannerPrefill = cleanChar ? { gameId: cleanGame, bannerType: cleanType, characterName: cleanChar } : null;

    // 1. Garante que a subview do Simulador (#gacha-view-sim) esteja ativa no sakuga-tabs
    const gachaTabs = document.getElementById("gacha-subnav-tabs");
    if (gachaTabs) {
        const opts = Array.from(gachaTabs.querySelectorAll("option"));
        const simIdx = opts.findIndex(o => o.value === "sim");
        if (simIdx >= 0) {
            gachaTabs.selected = simIdx;
        }
    }
    const simView = document.getElementById("gacha-view-sim");
    if (simView && !simView.classList.contains("active")) {
        document.querySelectorAll("#tab-gacha .gacha-subview").forEach(v => v.classList.remove("active"));
        simView.classList.add("active");
    }

    // 2. Atualiza estado e controles de jogo + categoria
    const gameSelectHidden = document.getElementById("tab-gacha-game-select");
    const bannerTypeHidden = document.getElementById("tab-gacha-banner-type");
    if (gameSelectHidden) gameSelectHidden.value = cleanGame;
    if (bannerTypeHidden) bannerTypeHidden.value = cleanType;

    document.querySelectorAll("#gacha-game-pills .gacha-game-pill").forEach(p => {
        p.classList.toggle("active", p.dataset.game === cleanGame);
    });
    document.querySelectorAll("#gacha-sim-type-pills .sim-type-btn").forEach(p => {
        p.classList.toggle("active", (p.dataset.type || "character") === cleanType);
    });

    window.gachaState.gameId = cleanGame;
    window.gachaState.bannerType = cleanType;
    window.updateGachaLabels(cleanGame, cleanType);
    await window.loadGachaCharacters(cleanGame, cleanType);
    window.updateGachaGemConversion();
};

window.loadGachaCharacters = async function(gameId, requestedBannerType = null) {
    const charSelect = document.getElementById("tab-gacha-char-select");
    const lblTargetItem = document.getElementById("lbl-gacha-target-item");
    if (!charSelect) return;

    if (_gachaCharController) {
        _gachaCharController.abort();
    }
    _gachaCharController = new AbortController();
    const reqId = ++_gachaCharReqId;
    const { signal } = _gachaCharController;

    const bannerType = requestedBannerType || document.getElementById("tab-gacha-banner-type")?.value || "character";
    if (lblTargetItem) {
        lblTargetItem.innerText = bannerType === "weapon" ? (isEn ? "Target Weapon / Light Cone / W-Engine:" : "Arma / Cone de Luz / Motor-W Alvo:") : (isEn ? "Target Character:" : "Personagem Alvo:");
    }
    charSelect.innerHTML = `<option value="">${isEn ? `Loading simulator data and current banner (${bannerType === 'weapon' ? 'Weapons' : 'Characters'})...` : `Carregando dados do simulador e banner atual (${bannerType === 'weapon' ? 'Armas' : 'Personagens'})...`}</option>`;

    try {
        const [charsRes, defaultsRes] = await Promise.allSettled([
            fetch(`/api/gacha/characters/${gameId}`, { signal }).then(r => r.json()),
            fetch(`/api/gacha/defaults/${gameId}?banner_type=${bannerType}`, { signal }).then(r => r.json())
        ]);

        if (reqId !== _gachaCharReqId || signal.aborted) return;

        const charsData = charsRes.status === "fulfilled" ? charsRes.value : {};
        const defaultsData = defaultsRes.status === "fulfilled" ? defaultsRes.value : {};
        window.gachaState.currentBannerData = defaultsData;
        window.gachaState.bannerType = bannerType;

        // 1. Atualiza Pity Atual e Status 50/50 ou 75/25 com dados reais da conta
        const pityInput = document.getElementById("tab-gacha-pity");
        const guaranteedSelect = document.getElementById("tab-gacha-guaranteed");
        const pityBadge = document.getElementById("gacha-pity-source-badge");

        const curPity = bannerType === "weapon" ? (defaultsData.weapon_pity ?? defaultsData.current_pity ?? 0) : (defaultsData.character_pity ?? defaultsData.current_pity ?? 0);
        const curGuaranteed = bannerType === "weapon" ? !!(defaultsData.weapon_guaranteed ?? defaultsData.is_guaranteed) : !!(defaultsData.character_guaranteed ?? defaultsData.is_guaranteed);

        if (pityInput) {
            pityInput.value = curPity;
            pityInput.max = bannerType === "weapon" ? "79" : "89";
        }
        if (guaranteedSelect) {
            guaranteedSelect.value = curGuaranteed ? "true" : "false";
        }
        if (pityBadge) {
            pityBadge.textContent = curPity > 0 
                ? (isEn ? `Synced: ${curPity} pulls (${bannerType === 'weapon' ? 'Weapon/Cone' : 'Character'})` : `Sincronizado: ${curPity} tiros (${bannerType === 'weapon' ? 'Arma/Cone' : 'Personagem'})`)
                : (isEn ? `Synced (0 Pulls • ${bannerType === 'weapon' ? 'Weapon/Cone' : 'Character'})` : `Sincronizado (0 Tiros • ${bannerType === 'weapon' ? 'Arma/Cone' : 'Personagem'})`);
        }

        // 2. Atualiza Card Visual do Banner Oficial Promocional In-Game (respeitando alvo pré-selecionado da Home)
        let targetBannerIdx = 0;
        const prefillMatch = _pendingBannerPrefill && _pendingBannerPrefill.gameId === gameId && _pendingBannerPrefill.bannerType === bannerType
            ? _pendingBannerPrefill.characterName
            : "";
        if (prefillMatch) {
            const availList = bannerType === "weapon" ? (defaultsData.available_weapon_banners || []) : (defaultsData.available_banners || []);
            const foundIdx = availList.findIndex(b => (b.character_name || "").toLowerCase() === prefillMatch.toLowerCase());
            if (foundIdx >= 0) targetBannerIdx = foundIdx;
        }
        window.renderActiveBannerCard(defaultsData, targetBannerIdx, bannerType);

        // 3. Monta Opções do Select de Itens
        charSelect.innerHTML = "";

        if (bannerType === "weapon") {
            const genericOpt = document.createElement("option");
            genericOpt.value = "";
            genericOpt.innerText = isEn ? "⚔️ Generic 5★ Weapon / Light Cone / W-Engine" : "⚔️ Arma / Cone de Luz / Motor-W 5★ Genérico";
            charSelect.appendChild(genericOpt);

            const weaponBanners = defaultsData.available_weapon_banners || [];
            if (weaponBanners.length > 0) {
                const grpWeapon = document.createElement("optgroup");
                grpWeapon.label = isEn ? "⚔️ Featured Weapon / Cone Banners" : "⚔️ Banners de Armas/Cones em Destaque";
                weaponBanners.forEach(b => {
                    const opt = document.createElement("option");
                    opt.value = b.character_name;
                    opt.innerText = `⚔️ ${b.character_name}${b.banner_title ? ` (${b.banner_title})` : ''} ${isEn ? "(In-Game Banner)" : "(Banner In-Game)"}`;
                    grpWeapon.appendChild(opt);
                });
                charSelect.appendChild(grpWeapon);
            }

            const defaultWeapon = weaponBanners[0]?.character_name || "";
            charSelect.value = defaultWeapon;
            window.updateGachaCharPreview(defaultWeapon);

        } else {
            const chars = charsData.characters || [];
            const activeCharName = defaultsData.active_banner_character;

            const bannerChars = defaultsData.available_banners || [];
            bannerChars.forEach(b => {
                const bName = b.character_name;
                if (!bName) return;
                const exists = chars.some(c => c.name.toLowerCase() === bName.toLowerCase());
                if (!exists) {
                    chars.push({
                        name: bName,
                        rarity: 5,
                        element: b.character_info?.element || "",
                        icon: b.character_info?.icon || b.banner_image || "",
                        gacha_art: b.banner_image || "",
                        owned: false,
                        current_rank: -1,
                        rank_str: null,
                        level: 0,
                        is_current_banner: true
                    });
                } else {
                    const existing = chars.find(c => c.name.toLowerCase() === bName.toLowerCase());
                    if (existing) {
                        existing.is_current_banner = true;
                        if (!existing.gacha_art) existing.gacha_art = b.banner_image;
                    }
                }
            });
            window.gachaState.charList = chars;

            const genericOpt = document.createElement("option");
            genericOpt.value = "";
            genericOpt.innerText = isEn ? "✨ Generic 5★ Character / Any Banner" : "✨ Personagem 5★ Genérico / Qualquer Banner";
            charSelect.appendChild(genericOpt);

            if (bannerChars.length > 0) {
                const grpBanner = document.createElement("optgroup");
                grpBanner.label = isEn ? "⭐ Active Official Banners (Current Featured)" : "⭐ Banners Oficiais Ativos (Destaque Atual)";
                bannerChars.forEach(b => {
                    const opt = document.createElement("option");
                    opt.value = b.character_name;
                    opt.innerText = `⭐ ${b.character_name}${b.banner_title ? ` (${b.banner_title})` : ''} ${isEn ? "(In-Game Banner)" : "(Banner In-Game)"}`;
                    grpBanner.appendChild(opt);
                });
                charSelect.appendChild(grpBanner);
            }

            const ownedChars = chars.filter(c => c.owned);
            const unownedChars = chars.filter(c => !c.owned);

            if (ownedChars.length > 0) {
                const grpOwned = document.createElement("optgroup");
                grpOwned.label = isEn ? "🟢 Your 5★ Characters (in Roster)" : "🟢 Seus Personagens 5★ (no Roster)";
                ownedChars.forEach(c => {
                    const opt = document.createElement("option");
                    opt.value = c.name;
                    opt.innerText = `✓ ${c.name} (${isEn ? "Lv." : "Nv."} ${c.level} • ${c.rank_str || 'C0'})`;
                    grpOwned.appendChild(opt);
                });
                charSelect.appendChild(grpOwned);
            }

            if (unownedChars.length > 0) {
                const grpUnowned = document.createElement("optgroup");
                grpUnowned.label = isEn ? "⚪ Other 5★ Characters in the Game" : "⚪ Outros Personagens 5★ do Jogo";
                unownedChars.forEach(c => {
                    const opt = document.createElement("option");
                    opt.value = c.name;
                    opt.innerText = `${c.name} ${isEn ? "(Unowned)" : "(Não Obtido)"}`;
                    grpUnowned.appendChild(opt);
                });
                charSelect.appendChild(grpUnowned);
            }

            let selectedDefault = "";
            if (prefillMatch && chars.some(c => c.name.toLowerCase() === prefillMatch.toLowerCase())) {
                const found = chars.find(c => c.name.toLowerCase() === prefillMatch.toLowerCase());
                selectedDefault = found ? found.name : prefillMatch;
            } else if (activeCharName && chars.some(c => c.name.toLowerCase() === activeCharName.toLowerCase())) {
                const found = chars.find(c => c.name.toLowerCase() === activeCharName.toLowerCase());
                selectedDefault = found ? found.name : activeCharName;
            } else if (ownedChars.length > 0) {
                selectedDefault = ownedChars[0].name;
            }
            if (prefillMatch) _pendingBannerPrefill = null;

            charSelect.value = selectedDefault;
            window.updateGachaCharPreview(selectedDefault);
        }

    } catch (e) {
        if (e?.name === "AbortError" || reqId !== _gachaCharReqId) return;
        console.error("Erro ao carregar lista de itens gacha:", e);
        charSelect.innerHTML = `<option value="">Erro ao carregar itens</option>`;
    }
};

function formatShortBannerDate(isoDate, isEn) {
    if (!isoDate || typeof isoDate !== "string") return "";
    const m = isoDate.match(/^(\d{4})-(\d{2})-(\d{2})/);
    if (!m) return isoDate;
    return isEn ? `${m[2]}/${m[3]}` : `${m[3]}/${m[2]}`;
}

function getBannerDurationBadgeText(banner, isEn) {
    const dt = String(banner?.duration_type || "").toLowerCase();
    if (dt === "full_patch" || banner?.is_full_patch) {
        return isEn ? "Full Patch" : "Patch Inteiro";
    }
    if (dt === "collab") {
        return "Collab";
    }
    if (dt === "phase_2" || Number(banner?.phase) === 2) {
        return isEn ? "Phase 2" : "2ª Fase";
    }
    if (dt === "phase_1" || Number(banner?.phase) === 1) {
        return isEn ? "Phase 1" : "1ª Fase";
    }
    return isEn ? "Active" : "Ativo";
}

function formatBannerScheduleBadge(banner, defaultsData) {
    const isEn = Boolean(window.isEn);
    const durationText = getBannerDurationBadgeText(banner, isEn);
    const patchMatch = String(banner?.patch_label || defaultsData?.patch_info || "").match(/Patch\s+\d+(?:\.\d+)?/i);
    const patchPrefix = patchMatch ? patchMatch[0] : "";

    let dateText = "";
    if (banner?.start_date && banner?.end_date) {
        dateText = `${formatShortBannerDate(banner.start_date, isEn)} – ${formatShortBannerDate(banner.end_date, isEn)}`;
    } else if (banner?.start_date && banner?.duration_type === "collab") {
        dateText = isEn ? `Since ${banner.start_date}` : `Desde ${formatShortBannerDate(banner.start_date, false)}`;
    } else if (banner?.date_range) {
        dateText = banner.date_range;
    }

    const parts = [];
    if (patchPrefix) parts.push(patchPrefix);
    parts.push(durationText);
    if (dateText) parts.push(dateText);

    if (banner?.duration_type !== "collab") {
        const isPhase1Turnover = banner?.duration_type === "phase_1" || (Number(banner?.phase) === 1 && !banner?.is_full_patch);
        const fallbackTime = isPhase1Turnover
            ? (defaultsData?.game_id === "genshin" ? "20:00" : "14:00")
            : "23:30";
        const schedTime = banner?.banner_time || fallbackTime;
        const turnPrefix = isPhase1Turnover
            ? (isEn ? "Ends" : "Virada")
            : (isEn ? "Patch Ends" : "Virada Att");
        parts.push(`${turnPrefix} ${schedTime}`);
    }
    return parts.join(" • ");
}

function formatBannerCountdown(endAtIso, isEn, compact = false) {
    if (!endAtIso) {
        return { text: isEn ? "Long-term" : "Sem fim fixo", state: "collab" };
    }
    const targetMs = Date.parse(endAtIso);
    if (Number.isNaN(targetMs)) {
        return { text: isEn ? "Unavailable" : "Indisponível", state: "collab" };
    }
    const diffMs = targetMs - Date.now();
    if (diffMs <= 0) {
        return { text: isEn ? "Ended" : "Encerrado", state: "expired" };
    }
    const totalSec = Math.floor(diffMs / 1000);
    const days = Math.floor(totalSec / 86400);
    const hours = Math.floor((totalSec % 86400) / 3600);
    const mins = Math.floor((totalSec % 3600) / 60);
    const secs = totalSec % 60;
    const pad = (n) => String(n).padStart(2, "0");

    if (days >= 1) {
        const state = days < 2 ? "soon" : "normal";
        return {
            text: compact ? `${days}d ${pad(hours)}h` : `${days}d ${pad(hours)}h ${pad(mins)}m`,
            state,
        };
    }
    return {
        text: compact ? `${pad(hours)}h ${pad(mins)}m` : `${pad(hours)}h ${pad(mins)}m ${pad(secs)}s`,
        state: "urgent",
    };
}

function formatBannerEndTooltip(endAtIso, isPhase1Turnover, isEn) {
    if (!endAtIso) {
        return isEn ? "Special collaboration banner with no fixed end date" : "Banner especial de colaboração sem data fixa de término";
    }
    const dt = new Date(endAtIso);
    if (Number.isNaN(dt.getTime())) return "";
    try {
        const formatted = new Intl.DateTimeFormat(isEn ? "en-US" : "pt-BR", {
            day: "2-digit",
            month: "2-digit",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit",
        }).format(dt);
        if (isEn) {
            return isPhase1Turnover ? `Phase 1 ends on ${formatted}` : `Ends with patch maintenance on ${formatted}`;
        }
        return isPhase1Turnover ? `Virada da 1ª Fase em ${formatted}` : `Virada de atualização em ${formatted}`;
    } catch (_) {
        return endAtIso;
    }
}

let _activeBannerCdTimer = null;
let _activeBannerCdVisBound = false;

function tickActiveBannerCountdowns() {
    if (document.hidden) return;
    const nodes = document.querySelectorAll(".gacha-banner-cd-value[data-banner-end-at]");
    if (!nodes.length) return;
    const isEn = Boolean(window.isEn);
    nodes.forEach((el) => {
        const iso = el.getAttribute("data-banner-end-at");
        if (!iso) return;
        const compact = el.getAttribute("data-compact") === "1";
        const cd = formatBannerCountdown(iso, isEn, compact);
        el.textContent = cd.text;
        const host = el.closest(".gacha-banner-countdown-badge, .gacha-banner-tab-cd");
        if (host) {
            host.classList.remove("banner-cd-normal", "banner-cd-soon", "banner-cd-urgent", "banner-cd-expired", "banner-cd-collab");
            host.classList.add(`banner-cd-${cd.state}`);
        }
    });
}

function ensureActiveBannerCountdownTicker() {
    if (!_activeBannerCdTimer) {
        _activeBannerCdTimer = setInterval(tickActiveBannerCountdowns, 1000);
    }
    if (!_activeBannerCdVisBound) {
        _activeBannerCdVisBound = true;
        document.addEventListener("visibilitychange", () => {
            if (!document.hidden) tickActiveBannerCountdowns();
        });
    }
}

window.renderActiveBannerCard = function(defaultsData, selectedIndex = 0, bannerTypeOverride = null) {
    if (!defaultsData) return;
    window.gachaState.currentBannerData = defaultsData;
    window.gachaState.activeBannerIndex = selectedIndex;

    const bannerType = bannerTypeOverride || document.getElementById("tab-gacha-banner-type")?.value || "character";
    const availableBanners = bannerType === "weapon"
        ? (defaultsData.available_weapon_banners || [])
        : (defaultsData.available_banners || []);

    const currentBanner = availableBanners[selectedIndex] || (availableBanners.length > 0 ? availableBanners[0] : (defaultsData.active_banner_character ? {
        character_name: defaultsData.active_banner_character,
        banner_title: defaultsData.active_banner_title,
        banner_image: defaultsData.active_banner_image,
        character_info: defaultsData.active_character_info,
        featured_4stars: defaultsData.featured_4stars,
        featured_4stars_info: defaultsData.featured_4stars_info
    } : null));

    if (!currentBanner) return;

    // 1. Badge de Patch/Fase e Datas Individuais do Banner Selecionado
    window.lastDefaultsData = defaultsData;
    const isEnNow = Boolean(window.isEn);
    const patchBadge = document.getElementById("gacha-banner-patch-badge");
    if (patchBadge) {
        patchBadge.textContent = formatBannerScheduleBadge(currentBanner, defaultsData);
        patchBadge.classList.remove("phase-full", "phase-collab", "phase-2");
        if (currentBanner.duration_type === "full_patch" || currentBanner.is_full_patch) {
            patchBadge.classList.add("phase-full");
        } else if (currentBanner.duration_type === "collab") {
            patchBadge.classList.add("phase-collab");
        } else if (currentBanner.duration_type === "phase_2" || Number(currentBanner.phase) === 2) {
            patchBadge.classList.add("phase-2");
        }
    }

    // 1b. Countdown Ao Vivo de Virada do Banner Selecionado
    const cdBadge = document.getElementById("gacha-banner-countdown-badge");
    const cdPrefix = document.getElementById("gacha-banner-countdown-prefix");
    const cdVal = document.getElementById("gacha-banner-countdown-val");
    if (cdBadge && cdVal) {
        const isPhase1Turn = currentBanner.duration_type === "phase_1" || (Number(currentBanner.phase) === 1 && !currentBanner.is_full_patch);
        const endIso = currentBanner.end_at || "";
        const cd = formatBannerCountdown(endIso, isEnNow, false);
        cdBadge.style.display = "inline-flex";
        cdBadge.classList.remove("banner-cd-normal", "banner-cd-soon", "banner-cd-urgent", "banner-cd-expired", "banner-cd-collab");
        cdBadge.classList.add(`banner-cd-${cd.state}`);
        cdBadge.title = formatBannerEndTooltip(endIso, isPhase1Turn, isEnNow);
        if (cdPrefix) {
            if (!endIso) {
                cdPrefix.textContent = isEnNow ? "Collab:" : "Collab:";
            } else {
                cdPrefix.textContent = isPhase1Turn
                    ? (isEnNow ? "Phase ends in" : "Vira em")
                    : (isEnNow ? "Patch ends in" : "Att vira em");
            }
        }
        cdVal.setAttribute("data-banner-end-at", endIso);
        cdVal.textContent = cd.text;
        ensureActiveBannerCountdownTicker();
    }

    // 2. Seletor de Banners da Fase (Tabs/Pills com fase + mini-timer quando há durações diferentes)
    const switcherEl = document.getElementById("gacha-banner-switcher");
    if (switcherEl) {
        if (availableBanners.length > 1) {
            const distinctDurations = new Set(availableBanners.map(b => `${b.duration_type || ""}:${b.end_date || ""}`));
            const showDurationTag = distinctDurations.size > 1;
            switcherEl.style.display = "flex";
            switcherEl.innerHTML = "";
            availableBanners.forEach((b, idx) => {
                const btn = document.createElement("button");
                btn.type = "button";
                btn.className = `gacha-banner-tab-btn ${idx === selectedIndex ? "active" : ""}`;
                const iconClass = bannerType === "weapon" ? "fa-shield-halved" : "fa-star";
                const durLabel = getBannerDurationBadgeText(b, isEnNow);
                const durPill = showDurationTag
                    ? `<span class="gacha-banner-phase-pill type-${b.duration_type || "phase_1"}">${escapeHtml(durLabel)}</span>`
                    : "";
                let tabCdHtml = "";
                if (b.end_at) {
                    const tabCd = formatBannerCountdown(b.end_at, isEnNow, true);
                    tabCdHtml = `<span class="gacha-banner-tab-cd banner-cd-${tabCd.state}"><i class="fa-regular fa-clock"></i> <span class="gacha-banner-cd-value" data-compact="1" data-banner-end-at="${escapeHtml(b.end_at)}">${escapeHtml(tabCd.text)}</span></span>`;
                }
                btn.title = `${b.banner_title || b.character_name} — ${formatBannerScheduleBadge(b, defaultsData)}`;
                btn.innerHTML = `<i class="fa-solid ${iconClass}"></i> <span>${escapeHtml(b.character_name)}</span>${durPill}${tabCdHtml}`;
                btn.onclick = () => {
                    window.renderActiveBannerCard(defaultsData, idx, bannerType);
                    const charSelect = document.getElementById("tab-gacha-char-select");
                    if (charSelect) {
                        charSelect.value = b.character_name;
                        window.updateGachaCharPreview(b.character_name);
                    }
                };
                switcherEl.appendChild(btn);
            });
            ensureActiveBannerCountdownTicker();
        } else {
            switcherEl.style.display = "none";
        }
    }

    // 3. Imagem Oficial In-Game e Títulos
    const bannerArtImg = document.getElementById("gacha-banner-art-img");
    const bannerTitle = document.getElementById("gacha-banner-char-title");
    const bannerSubtitle = document.getElementById("gacha-banner-subtitle");
    const bannerTypeBadge = document.getElementById("gacha-banner-type-badge");

    if (bannerTitle) {
        bannerTitle.textContent = currentBanner.banner_title || currentBanner.character_name;
    }
    if (bannerSubtitle) {
        bannerSubtitle.textContent = bannerType === "weapon"
            ? (isEn ? `Increased 5★ Weapon / Cone Rate • ${currentBanner.character_name}` : `Taxa Aumentada de Arma / Cone 5★ • ${currentBanner.character_name}`)
            : `Taxa Aumentada de 5★ • ${currentBanner.character_name}`;
    }
    if (bannerTypeBadge) {
        if (bannerType === "weapon") {
            if (window.isEn) {
                bannerTypeBadge.textContent = defaultsData.game_id === "hsr" ? "Brilliant Fixation (Light Cones)" : (defaultsData.game_id === "zzz" ? "Dissonant Sonata (W-Engines)" : "Epitome Invocation (Weapons)");
            } else {
                bannerTypeBadge.textContent = defaultsData.game_id === "hsr" ? "Fixação Brilhante (Cones)" : (defaultsData.game_id === "zzz" ? "Sonata Dissonante (Motores-W)" : "Invocação do Epítome (Armas)");
            }
        } else {
            if (window.isEn) {
                bannerTypeBadge.textContent = defaultsData.game_id === "hsr" ? "Character Event Warp" : (defaultsData.game_id === "zzz" ? "Signal Search" : "Character Event Wish");
            } else {
                bannerTypeBadge.textContent = defaultsData.game_id === "hsr" ? "Salto de Evento" : (defaultsData.game_id === "zzz" ? "Busca de Sinal" : "Oração de Evento");
            }
        }
    }
    if (currentBanner.banner_image && bannerArtImg) {
        bannerArtImg.src = currentBanner.banner_image;
        bannerArtImg.style.display = "block";
        bannerArtImg.onerror = () => { bannerArtImg.style.display = "none"; };
    } else if (bannerArtImg) {
        bannerArtImg.style.display = "none";
    }

    // 4. Avatar e Detalhes do Item 5★ Promocional
    const avatar5Star = document.getElementById("gacha-banner-5star-avatar");
    const name5Star = document.getElementById("gacha-banner-5star-name");

    if (name5Star) {
        name5Star.textContent = currentBanner.character_name;
    }
    const charIcon = currentBanner.character_info?.icon || "";
    if (avatar5Star && charIcon) {
        avatar5Star.src = charIcon;
        avatar5Star.style.display = "block";
        avatar5Star.onerror = () => { avatar5Star.style.display = "none"; };
    } else if (avatar5Star) {
        avatar5Star.style.display = "none";
    }

    // 5. Grid de Itens 4★ Ativos
    const fourStarsGrid = document.getElementById("gacha-banner-4stars-grid");
    if (fourStarsGrid) {
        fourStarsGrid.innerHTML = "";
        const f4List = currentBanner.featured_4stars_info || [];
        if (f4List.length > 0) {
            f4List.forEach(f4 => {
                const pill = document.createElement("div");
                pill.className = "gacha-banner-4star-pill";
                pill.title = `${f4.name} (Taxa Aumentada de 4★)`;
                pill.innerHTML = `
                    <div class="gacha-banner-4star-img-box">
                        <img src="${escapeHtml(f4.icon)}" width="32" height="32" loading="lazy" decoding="async" alt="${escapeHtml(f4.name)}" onerror="this.src='/assets/unknown_avatar.png';">
                    </div>
                    <div class="gacha-banner-4star-info">
                        <span class="gacha-banner-4star-name">${escapeHtml(f4.name)}</span>
                        <span class="gacha-banner-4star-stars">★★★★</span>
                    </div>
                `;
                fourStarsGrid.appendChild(pill);
            });
        } else if (currentBanner.featured_4stars && currentBanner.featured_4stars.length > 0) {
            currentBanner.featured_4stars.forEach(name => {
                const pill = document.createElement("div");
                pill.className = "gacha-banner-4star-pill";
                pill.innerHTML = `
                    <div class="gacha-banner-4star-info" style="padding: 2px 6px;">
                        <span class="gacha-banner-4star-name">${escapeHtml(name)}</span>
                        <span class="gacha-banner-4star-stars">★★★★</span>
                    </div>
                `;
                fourStarsGrid.appendChild(pill);
            });
        } else {
            fourStarsGrid.innerHTML = `<span style="font-size: 11px; color: var(--text-muted); font-style: italic;">Pool oficial da fase</span>`;
        }
    }
};

window.selectActiveBannerChar = function() {
    const data = window.gachaState.currentBannerData;
    if (!data) return;
    const bannerType = document.getElementById("tab-gacha-banner-type")?.value || "character";
    const availableBanners = bannerType === "weapon" ? (data.available_weapon_banners || []) : (data.available_banners || []);
    const idx = window.gachaState.activeBannerIndex || 0;
    const b = availableBanners[idx] || availableBanners[0] || { character_name: data.active_banner_character };
    const charName = b.character_name;
    if (charName) {
        const charSelect = document.getElementById("tab-gacha-char-select");
        if (charSelect) {
            charSelect.value = charName;
            window.updateGachaCharPreview(charName);
        }
    }
};

window.updateGachaCharPreview = function(charName) {
    const gameId = document.getElementById("tab-gacha-game-select")?.value || "genshin";
    const bannerType = document.getElementById("tab-gacha-banner-type")?.value || "character";
    const terms = window.getGachaTerms(gameId, bannerType);
    const chars = window.gachaState.charList || [];
    const char = chars.find(c => c.name === charName);

    const nameLbl = document.getElementById("gacha-hero-name");
    const starsLbl = document.getElementById("gacha-hero-stars");
    const badgeEl = document.getElementById("gacha-hero-badge");
    const bgEl = document.getElementById("gacha-hero-bg");
    const avatarImg = document.getElementById("gacha-hero-avatar-img");
    const avatarFallback = document.getElementById("gacha-hero-avatar-fallback");
    const currentRankSelect = document.getElementById("tab-gacha-current-rank");

    if (bannerType === "weapon") {

    if (nameLbl) nameLbl.innerText = charName || (isEn ? "Generic 5★ Weapon / Cone" : "Arma / Cone 5★ Genérico");
        if (starsLbl) starsLbl.innerText = "★★★★★";
        if (badgeEl) {
            badgeEl.className = "gacha-char-badge-unowned";
            badgeEl.innerHTML = `<i class="fa-solid fa-shield-halved"></i> Banner de Armas / Cones de Luz`;
        }
        if (bgEl) bgEl.style.backgroundImage = "none";
        if (avatarImg) avatarImg.style.display = "none";
        if (avatarFallback) {
            avatarFallback.style.display = "flex";
            avatarFallback.innerHTML = `<i class="fa-solid fa-shield-halved"></i>`;
        }
        if (currentRankSelect) currentRankSelect.value = "-1";
        
        // Sincroniza arte do banner se corresponder
        const availableWeapons = window.gachaState.currentBannerData?.available_weapon_banners || [];
        const matchedBanner = availableWeapons.find(b => b.character_name.toLowerCase() === (charName || "").toLowerCase());
        const bannerArtImg = document.getElementById("gacha-banner-art-img");
        const bannerTitle = document.getElementById("gacha-banner-char-title");

        if (matchedBanner && matchedBanner.banner_image && bannerArtImg) {
            bannerArtImg.src = matchedBanner.banner_image;
            bannerArtImg.style.display = "block";
            if (bannerTitle) bannerTitle.textContent = `Banner: ${matchedBanner.character_name}`;
        }

        window.updateTargetRankOptions();
        return;
    }

    if (!char && charName) {
        const availableBanners = window.gachaState.currentBannerData?.available_banners || [];
        const matched = availableBanners.find(b => b.character_name.toLowerCase() === charName.toLowerCase());
        if (matched) {
            char = {
                name: matched.character_name,
                rarity: 5,
                element: matched.character_info?.element || "",
                icon: matched.character_info?.icon || matched.banner_image || "",
                gacha_art: matched.banner_image || "",
                owned: false,
                current_rank: -1,
                rank_str: null,
                level: 0
            };
        }
    }

    if (!char) {

    if (nameLbl) nameLbl.innerText = isEn ? "Generic 5★ Character" : "Personagem 5★ Genérico";
        if (starsLbl) starsLbl.innerText = "★★★★★";
        if (badgeEl) {
            badgeEl.className = "gacha-char-badge-unowned";
            badgeEl.innerHTML = isEn ? `<i class="fa-solid fa-circle-plus"></i> Unowned (0 copies)` : `<i class="fa-solid fa-circle-plus"></i> Não possui (0 cópias)`;
        }
        if (bgEl) bgEl.style.backgroundImage = "none";
        if (avatarImg) avatarImg.style.display = "none";
        if (avatarFallback) avatarFallback.style.display = "flex";
        if (currentRankSelect) currentRankSelect.value = "-1";
        window.updateTargetRankOptions();
        return;
    }

    if (nameLbl) nameLbl.innerText = char.name;
    if (starsLbl) starsLbl.innerText = "★".repeat(char.rarity || 5);

    const splash = char.gacha_art || char.icon || "";
    const avatar = char.icon || char.gacha_art || "";

    if (bgEl && splash) {
        bgEl.style.backgroundImage = `url('${splash}')`;
    } else if (bgEl) {
        bgEl.style.backgroundImage = "none";
    }

    if (avatarImg && avatar) {
        avatarImg.onerror = () => {
            avatarImg.style.display = "none";
            if (avatarFallback) avatarFallback.style.display = "flex";
        };
        avatarImg.src = avatar;
        avatarImg.style.display = "block";
        if (avatarFallback) avatarFallback.style.display = "none";
    } else {
        if (avatarImg) avatarImg.style.display = "none";
        if (avatarFallback) avatarFallback.style.display = "flex";
    }

    if (char.owned) {
        const rankNum = char.current_rank >= 0 ? char.current_rank : 0;
        const rankStr = char.rank_str || `${terms.prefix}${rankNum}`;
        if (badgeEl) {
            badgeEl.className = "gacha-char-badge-owned";
            badgeEl.innerHTML = isEn ? `<i class="fa-solid fa-circle-check"></i> In your Roster: ${escapeHtml(rankStr)} (Level ${char.level})` : `<i class="fa-solid fa-circle-check"></i> No seu Roster: ${escapeHtml(rankStr)} (Nível ${char.level})`;
        }
        if (currentRankSelect) currentRankSelect.value = String(rankNum);
    } else {
        if (badgeEl) {
            badgeEl.className = "gacha-char-badge-unowned";
            badgeEl.innerHTML = isEn ? `<i class="fa-solid fa-circle-plus"></i> Unowned (0 copies)` : `<i class="fa-solid fa-circle-plus"></i> Não possui (0 cópias)`;
        }
        if (currentRankSelect) currentRankSelect.value = "-1";
    }

    window.updateTargetRankOptions();
};

window.runGachaSimulation = async function() {
    const gameId = document.getElementById("tab-gacha-game-select")?.value || "genshin";
    const bannerType = document.getElementById("tab-gacha-banner-type")?.value || "character";
    const charSelect = document.getElementById("tab-gacha-char-select");
    const charName = charSelect ? charSelect.value : "";
    const currentRank = parseInt(document.getElementById("tab-gacha-current-rank")?.value ?? -1);
    const targetRank = parseInt(document.getElementById("tab-gacha-target-rank")?.value ?? (bannerType === "weapon" ? 4 : 6));
    const currentPity = parseInt(document.getElementById("tab-gacha-pity")?.value) || 0;
    const isGuaranteed = document.getElementById("tab-gacha-guaranteed")?.value === "true";
    const pullsAvailable = parseInt(document.getElementById("tab-gacha-pulls")?.value) || 0;

    const runBtn = document.getElementById("tab-btn-run-gacha-sim");
    if (runBtn) {

        runBtn.innerHTML = isEn ? `<i class="fa-solid fa-spinner fa-spin"></i> Simulating 10,000 iterations...` : `<i class="fa-solid fa-spinner fa-spin"></i> Simulando 10.000 iterações...`;
        runBtn.disabled = true;
    }

    try {
        const res = await fetch("/api/gacha/calculate", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                game_id: gameId,
                banner_type: bannerType,
                current_pity: currentPity,
                is_guaranteed: isGuaranteed,
                pulls_available: pullsAvailable,
                current_rank: currentRank,
                target_rank: targetRank,
                char_name: charName
            })
        });
        const data = await res.json();
        
        const resultsBox = document.getElementById("tab-gacha-results-box");
        if (resultsBox) resultsBox.style.display = "block";

        const chanceLbl = document.getElementById("tab-gacha-chance-lbl");
        if (chanceLbl) {
            const rateNum = Number(data.success_rate);
            if (window.UiMotion?.animateCountUp && Number.isFinite(rateNum)) {
                const dec = Number.isInteger(rateNum) ? 0 : 1;
                window.UiMotion.animateCountUp(chanceLbl, rateNum, { duration: 240, decimals: dec, suffix: "%" });
            } else {
                chanceLbl.innerText = `${data.success_rate}%`;
            }
            chanceLbl.className = "gacha-gauge-val " + (
                data.success_rate >= 80 ? "success-high" :
                (data.success_rate >= 50 ? "success-med" : "success-low")
            );
        }

        const verdictStamp = document.getElementById("tab-gacha-verdict-stamp");
        if (verdictStamp) {
            const sr = Number(data.success_rate) || 0;
            let vCls = "is-red";
            let vTxt = isEn ? "RISKY" : "ARRISCADO";
            if (sr >= 95) { vCls = "is-green"; vTxt = isEn ? "LOCKED" : "SEGURO"; }
            else if (sr >= 75) { vCls = "is-accent"; vTxt = isEn ? "FAVORED" : "FAVORÁVEL"; }
            else if (sr >= 45) { vCls = "is-amber"; vTxt = "50/50"; }
            verdictStamp.className = `rpg-stamp ${vCls}`;
            verdictStamp.innerHTML = `<span>${vTxt}</span>`;
        }

        const pctMap = data.percentiles || null;
        [["tab-gacha-p25", "p25"], ["tab-gacha-p50", "p50"], ["tab-gacha-p75", "p75"], ["tab-gacha-p90", "p90"]].forEach(([elId, key]) => {
            const el = document.getElementById(elId);
            if (!el) return;
            el.innerText = pctMap && pctMap[key] !== undefined && pctMap[key] !== null ? `${pctMap[key]}` : "—";
        });

        const summaryEl = document.getElementById("tab-gacha-target-summary");
        const terms = window.getGachaTerms(gameId, bannerType);

        const charTitle = charName ? `<b>${escapeHtml(charName)}</b>` : (bannerType === "weapon" ? (isEn ? "Target Weapon/Cone" : "Arma/Cone Alvo") : (isEn ? "Target Character" : "Personagem Alvo"));
        if (summaryEl) {
            if (data.needed_new_copies === 0) {
                summaryEl.innerHTML = isEn ? `🎉 You already own the target <b>${escapeHtml(data.target_rank_str)}</b>!` : `🎉 Você já possui a meta <b>${escapeHtml(data.target_rank_str)}</b>!`;
            } else {
                summaryEl.innerHTML = isEn ? `Probability of evolving ${charTitle} from <b>${escapeHtml(data.current_rank_str)}</b> to <b>${escapeHtml(data.target_rank_str)}</b> (+${data.needed_new_copies} copies) with <b>${pullsAvailable} pulls</b>.` : `Probabilidade de evoluir ${charTitle} de <b>${escapeHtml(data.current_rank_str)}</b> até <b>${escapeHtml(data.target_rank_str)}</b> (+${data.needed_new_copies} cópias) com <b>${pullsAvailable} tiros</b>.`;
            }
        }

        const avgLbl = document.getElementById("tab-gacha-avg-lbl");
        if (avgLbl) {
            if (data.avg_pulls_spent) {
                const ticketIcon = typeof window.renderResourceIcon === "function"
                    ? window.renderResourceIcon(gameId, "ticket", { size: 16 })
                    : "";
                avgLbl.innerHTML = `<span class="gacha-metric-with-icon">${ticketIcon}<span>${isEn ? `${data.avg_pulls_spent} pulls` : `${data.avg_pulls_spent} tiros`}</span></span>`;
            } else {
                avgLbl.innerText = isEn ? "Insufficient pulls" : "Tiros insuficientes";
            }
        }

        const gemsSpentLbl = document.getElementById("tab-gacha-gems-spent-lbl");
        if (gemsSpentLbl) {
            if (data.avg_pulls_spent) {
                const gemsAvg = Math.round(data.avg_pulls_spent * terms.gemCostPerPull);
                const currIcon = typeof window.renderResourceIcon === "function"
                    ? window.renderResourceIcon(gameId, "currency", { size: 16, title: terms.currency })
                    : "";
                gemsSpentLbl.innerHTML = `<span class="gacha-metric-with-icon">${currIcon}<span>~${gemsAvg.toLocaleString()} ${terms.currency}</span></span>`;
            } else {
                gemsSpentLbl.innerText = "N/A";
            }
        }

        const distList = document.getElementById("tab-gacha-dist-list");
        if (distList) {
            distList.innerHTML = "";
            let barIdx = 0;
            for (const [k, v] of Object.entries(data.distribution || {})) {
                const item = document.createElement("div");
                item.className = "gacha-dist-item";
                
                const isGoal = k.includes("Meta") || k.includes("Batida") || k.includes("alcançada");
                
                item.innerHTML = `
                    <div class="gacha-dist-header">
                        <span>${escapeHtml(k)}</span>
                        <strong style="color: ${isGoal ? '#34d399' : '#fbbf24'};">${v}%</strong>
                    </div>
                    <div class="gacha-dist-bar-track">
                        <div class="gacha-dist-bar-fill is-bar-anim ${isGoal ? 'target-reached' : ''}" style="--bar-i: ${barIdx}; width: ${v}%;"></div>
                    </div>
                `;
                barIdx++;
                distList.appendChild(item);
            }
        }
        if (res.ok && runBtn && typeof runBtn.done === "function") {
            runBtn.done();
        }
    } catch (err) {
        console.error(err);
        if (typeof showToast === "function") showToast("Erro ao executar simulação de Gacha.");
    } finally {
        if (runBtn) {
            runBtn.innerHTML = `<i class="fa-solid fa-dice"></i> ${typeof window.t === "function" ? window.t("gacha_btn_monte_carlo", "Simular (10 mil)") : "Simular (10 mil)"}`;
            runBtn.disabled = false;
        }
    }
};

// ==========================================================================
// GACHA FORECAST & PLANEJADOR DE BANNERS FUTUROS FRONTEND LOGIC
// ==========================================================================

window.getBannerScheduleTime = function(gameId, phase = 1) {
    const g = String(gameId || "genshin").toLowerCase().trim();
    const p = parseInt(phase) || 1;
    if (p === 2) {
        if (g === "genshin") {
            return { hour: 20, minute: 0, str: "20:00", label: "2ª Fase (20h)" };
        }
        return { hour: 14, minute: 0, str: "14:00", label: "2ª Fase (14h)" };
    }
    return { hour: 23, minute: 30, str: "23:30", label: "1ª Fase (23:30)" };
};

window.lastForecastResult = null;
window.forecastState = {
    gameId: "genshin",
    bannerType: "character",
    bannerPhase: 1,
    charList: []
};

window.initGachaNavigation = function() {
    const GACHA_SUB_ORDER = { tracker: 0, analytics: 1, collection: 2, import: 3, sim: 4, forecast: 5 };
    let lastGachaSub = "tracker";

    const activateGachaSubView = (rawTarget) => {
        const scrollToGoals = rawTarget === "goals";
        const viewTarget = scrollToGoals ? "forecast" : (rawTarget || "tracker");
        const prevOrd = GACHA_SUB_ORDER[lastGachaSub] ?? 0;
        const nextOrd = GACHA_SUB_ORDER[viewTarget] ?? 0;
        const dir = nextOrd >= prevOrd ? 1 : -1;
        const changed = lastGachaSub !== viewTarget;
        lastGachaSub = viewTarget;

        document.querySelectorAll(".gacha-subview").forEach(sv => {
            sv.style.display = "none";
            sv.classList.remove("active", "is-subview-enter-right", "is-subview-enter-left");
        });

        const activeView = document.getElementById(`gacha-view-${viewTarget}`);
        if (activeView) {
            activeView.style.display = "block";
            activeView.classList.add("active");
            if (changed) {
                window.UiMotion?.animateSubview(activeView, dir);
            }
        }

        if (viewTarget === "tracker") {
            window.stopGoalsLiveCountdown?.();
            window.loadGachaTracker?.(window.currentTrackerGame || window.activeGlobalGame || "hsr");
        } else if (viewTarget === "analytics") {
            window.stopGoalsLiveCountdown?.();
            window.loadGachaAnalytics?.(window.currentTrackerGame || window.activeGlobalGame || "hsr");
        } else if (viewTarget === "import") {
            window.stopGoalsLiveCountdown?.();
            window.initGachaImportHub?.();
        } else if (viewTarget === "collection") {
            window.stopGoalsLiveCountdown?.();
            window.loadGachaCollection?.(window.currentTrackerGame || window.activeGlobalGame || "hsr");
        } else if (viewTarget === "forecast") {
            window.initGachaForecast();
            window.loadGachaGoals("all");
            window.recalcQuickResources?.();
            if (scrollToGoals) {
                setTimeout(() => {
                    document.getElementById("gacha-view-goals")?.scrollIntoView({ behavior: "smooth", block: "start" });
                }, 120);
            }
        } else {
            window.stopGoalsLiveCountdown?.();
        }
    };

    window.switchGachaTab = function(viewTarget) {
        const mapped = viewTarget === "goals" ? "forecast" : viewTarget;
        const tabs = document.getElementById("gacha-subnav-tabs");
        if (tabs) {
            const idx = Array.from(tabs.children).findIndex(o => o.value === mapped);
            if (idx >= 0) tabs.selected = idx;
        }
        activateGachaSubView(viewTarget);
    };

    const gachaTabs = document.getElementById("gacha-subnav-tabs");
    if (gachaTabs && !gachaTabs.dataset.bound) {
        gachaTabs.dataset.bound = "true";
        gachaTabs.addEventListener("change", (e) => {
            const viewTarget = e.detail?.value || gachaTabs.value || "tracker";
            activateGachaSubView(viewTarget);
        });
    }

    const viewBtns = document.querySelectorAll(".gacha-view-btn");
    viewBtns.forEach(btn => {
        btn.onclick = () => {
            viewBtns.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");
            activateGachaSubView(btn.dataset.view);
        };
    });
};

window.applySyncedPityToSimulator = async function() {
    const gameId = window.activeGlobalGame || document.getElementById("tab-gacha-game-select")?.value || window.gachaState?.gameId || "hsr";
    const bannerType = document.getElementById("tab-gacha-banner-type")?.value || "character";
    try {
        const res = await fetch(`/api/gacha/defaults/${gameId}?banner_type=${encodeURIComponent(bannerType)}`);
        if (!res.ok) throw new Error("Falha ao consultar pity");
        const data = await res.json();
        const pityInput = document.getElementById("tab-gacha-pity");
        const guaranteedSelect = document.getElementById("tab-gacha-guaranteed");
        const pityBadge = document.getElementById("gacha-pity-source-badge");
        const curPity = bannerType === "weapon"
            ? (data.weapon_pity ?? data.current_pity ?? 0)
            : (data.character_pity ?? data.current_pity ?? 0);
        const curGuar = bannerType === "weapon"
            ? Boolean(data.weapon_guaranteed ?? data.is_guaranteed)
            : Boolean(data.character_guaranteed ?? data.is_guaranteed);
        if (pityInput) pityInput.value = String(curPity);
        if (guaranteedSelect) guaranteedSelect.value = curGuar ? "true" : "false";
        const crNote = (gameId === "genshin" && bannerType === "character" && data.capturing_radiance_count > 0)
            ? ` · Captura Brilhante: ${data.capturing_radiance_count}/3`
            : "";
        if (pityBadge) {
            pityBadge.textContent = (window.isEn ? `Applied: ${curPity} pulls` : `Aplicado: ${curPity} tiros`) + (curGuar ? (window.isEn ? " (Guaranteed)" : " (Garantido)") : " (50/50)") + crNote;
        }
        window.showToast?.(window.isEn ? `Pity ${curPity} loaded from history.` : `Pity ${curPity} carregado do histórico.`, "success");
    } catch (err) {
        window.showToast?.(window.isEn ? "Could not load synced pity." : "Não foi possível carregar o pity sincronizado.", "error");
    }
};

window.recalcQuickResources = function() {
    const curr = Math.max(0, parseInt(document.getElementById("qcalc-currency")?.value || "0", 10) || 0);
    const tickets = Math.max(0, parseInt(document.getElementById("qcalc-tickets")?.value || "0", 10) || 0);
    const cashback = Math.max(0, parseInt(document.getElementById("qcalc-cashback")?.value || "0", 10) || 0);
    const passDays = Math.max(0, parseInt(document.getElementById("qcalc-pass-days")?.value || "0", 10) || 0);
    const gameId = window.forecastState?.gameId || window.activeGlobalGame || "hsr";
    const cashbackDiv = gameId === "genshin" ? 5 : 20;
    const total = Math.floor(curr / 160) + tickets + Math.floor(cashback / cashbackDiv) + Math.floor((passDays * 90) / 160);
    const out = document.getElementById("qcalc-total-pulls");
    if (out) out.textContent = total.toLocaleString();
    const cbEst = document.getElementById("qcalc-cb-est");
    if (cbEst) {
        const extra = Math.round(total * 0.085);
        cbEst.textContent = total >= 10 ? (window.isEn ? `(+~${extra} cashback)` : `(+~${extra} retorno)`) : "";
    }
    return total;
};

// ==========================================================================
// SIMULADOR MULTI-ALVO / ROADMAP (FILA DE 2 A 4 BANNERS)
// ==========================================================================
window._roadmapTargets = [
    { name: "Alvo 1 (5★)", banner_type: "character", copies: 1, days_until: 0 },
    { name: "Arma / Cone", banner_type: "weapon", copies: 1, days_until: 21 },
];

window.setSimMode = function(mode) {
    const isRoadmap = mode === "roadmap";
    document.querySelectorAll(".ga-sim-mode-btn").forEach(b => {
        b.classList.toggle("active", b.dataset.mode === (isRoadmap ? "roadmap" : "single"));
    });
    const rm = document.getElementById("gacha-roadmap-panel");
    const sg = document.getElementById("gacha-single-sim-grid");
    if (rm) rm.style.display = isRoadmap ? "block" : "none";
    if (sg) sg.style.display = isRoadmap ? "none" : "grid";
    if (isRoadmap) window.renderRoadmapTargets();
};

window.renderRoadmapTargets = function() {
    const host = document.getElementById("rm-targets-list");
    if (!host) return;
    const en = Boolean(window.isEn);
    host.innerHTML = window._roadmapTargets.map((t, i) => `
        <div class="ga-rm-row">
            <span class="rpg-stamp is-accent">#${i + 1}</span>
            <input class="search-input" value="${escapeHtml(t.name)}" oninput="window._roadmapTargets[${i}].name=this.value" placeholder="Nome"/>
            <select class="tracker-select" onchange="window._roadmapTargets[${i}].banner_type=this.value">
                <option value="character" ${t.banner_type === 'character' ? 'selected' : ''}>${en ? 'Character' : 'Personagem'}</option>
                <option value="weapon" ${t.banner_type === 'weapon' ? 'selected' : ''}>${en ? 'Weapon/Cone' : 'Arma/Cone'}</option>
            </select>
            <input class="search-input ga-rm-num" type="number" min="1" max="7" value="${escapeHtml(t.copies)}" oninput="window._roadmapTargets[${i}].copies=Math.max(1,parseInt(this.value)||1)" title="${en ? 'Copies' : 'Cópias'}"/>
            <input class="search-input ga-rm-num" type="number" min="0" max="365" value="${escapeHtml(t.days_until)}" oninput="window._roadmapTargets[${i}].days_until=Math.max(0,parseInt(this.value)||0)" title="${en ? 'Days' : 'Dias'}"/>
            ${window._roadmapTargets.length > 1 ? `<sakuga-button class="sk-xs sk-accent-danger" onclick="window.removeRoadmapTarget(${i})" variant="secondary"><i class="fa-solid fa-xmark"></i></sakuga-button>` : ''}
        </div>
    `).join("");
};

window.addRoadmapTarget = function() {
    if (window._roadmapTargets.length >= 4) return;
    const lastDays = window._roadmapTargets[window._roadmapTargets.length - 1]?.days_until || 0;
    window._roadmapTargets.push({ name: `Alvo ${window._roadmapTargets.length + 1}`, banner_type: "character", copies: 1, days_until: lastDays + 21 });
    window.renderRoadmapTargets();
};

window.removeRoadmapTarget = function(idx) {
    if (window._roadmapTargets.length <= 1) return;
    window._roadmapTargets.splice(idx, 1);
    window.renderRoadmapTargets();
};

window.runRoadmapSimulation = async function() {
    const out = document.getElementById("rm-results-box");
    if (!out) return;
    const gid = window.gachaState?.gameId || window.activeGlobalGame || "hsr";
    const payload = {
        game_id: gid,
        initial_pulls: Math.max(0, parseInt(document.getElementById("rm-initial-pulls")?.value || "0", 10) || 0),
        monthly_income_pulls: Math.max(0, parseFloat(document.getElementById("rm-monthly-income")?.value || "0") || 0),
        char_pity: Math.max(0, parseInt(document.getElementById("rm-char-pity")?.value || "0", 10) || 0),
        weapon_pity: Math.max(0, parseInt(document.getElementById("rm-weap-pity")?.value || "0", 10) || 0),
        char_guaranteed: Boolean(document.getElementById("rm-char-guar")?.checked),
        weapon_guaranteed: Boolean(document.getElementById("rm-weap-guar")?.checked),
        include_cashback: Boolean(document.getElementById("rm-include-cb")?.checked),
        targets: window._roadmapTargets,
    };
    out.innerHTML = `<div class="tracker-chart-empty"><i class="fa-solid fa-spinner fa-spin"></i></div>`;
    try {
        const res = await fetch("/api/gacha/simulate-roadmap", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
        });
        const d = await res.json();
        if (!res.ok) throw new Error(d.detail || "Falha na simulação");
        const en = Boolean(window.isEn);
        const pct = d.remaining_pulls_percentiles || {};
        out.innerHTML = `
            <div class="ga-rm-funnel">
                ${(d.stages || []).map(s => `
                    <div class="ga-rm-stage">
                        <span class="ga-muted">#${s.index} ${escapeHtml(s.name)} (×${s.copies})</span>
                        <strong style="color:${s.cumulative_success_rate >= 75 ? '#34D399' : s.cumulative_success_rate >= 45 ? '#FBBF24' : '#F87171'};">${s.cumulative_success_rate}%</strong>
                        <small>${en ? 'avg used' : 'média'}: ${s.avg_pulls_used}p</small>
                    </div>
                `).join("")}
                <div class="ga-rm-stage is-total">
                    <span class="ga-muted">${en ? 'ALL TARGETS' : 'TUDO'}</span>
                    <strong style="color:var(--game-accent,#F5B82E);">${d.combined_success_rate}%</strong>
                    <small>+${d.cashback_extra_pulls_avg}p cashback (+${d.cashback_rate_boost_pct}%)</small>
                </div>
            </div>
            <div class="ga-rm-pcts">
                <span>P50 ${en ? 'remaining' : 'sobra'}: <b>${pct.p50 ?? 0}</b></span>
                <span>P75: <b>${pct.p75 ?? 0}</b></span>
                <span>P90: <b>${pct.p90 ?? 0}</b></span>
            </div>
        `;
    } catch (err) {
        out.innerHTML = `<div class="tracker-error-box">${escapeHtml(err.message)}</div>`;
    }
};

window.sendQuickResourcesToSim = function() {
    const total = window.recalcQuickResources();
    const pullInput = document.getElementById("tab-gacha-pulls");
    if (pullInput) pullInput.value = String(total);
    window.switchGachaTab?.("sim");
    window.updateGachaGemConversion?.();
    window.showToast?.(window.isEn ? `${total} pulls sent to Simulator.` : `${total} tiros enviados ao Simulador.`, "success");
};

window.applyQuickResourcesToForecast = function() {
    const total = window.recalcQuickResources();
    const fcInput = document.getElementById("forecast-pulls-cur");
    if (fcInput) fcInput.value = String(total);
    window.runGachaForecastCalculation?.();
    window.showToast?.(window.isEn ? `${total} pulls applied to Goal.` : `${total} tiros aplicados na Meta.`, "success");
};

window.initGachaForecast = async function() {
    const gameBtns = document.querySelectorAll(".forecast-game-btn");
    const typeBtns = document.querySelectorAll("#forecast-type-pills .forecast-type-btn");
    const phaseBtns = document.querySelectorAll(".forecast-phase-btn");
    const hiddenType = document.getElementById("forecast-banner-type");
    const slider = document.getElementById("forecast-days-slider");
    const sliderVal = document.getElementById("forecast-days-val");
    const quickDayBtns = document.querySelectorAll(".forecast-quick-day-btn");
    const curRankSelect = document.getElementById("forecast-current-rank");
    const runBtn = document.getElementById("btn-run-forecast-calc");
    const saveGoalBtn = document.getElementById("btn-save-forecast-goal");

    gameBtns.forEach(btn => {
        btn.onclick = async () => {
            gameBtns.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");
            const gId = btn.dataset.game;
            window.forecastState.gameId = gId;
            const bType = hiddenType ? hiddenType.value : "character";
            window.updateForecastRankLabels(gId, bType);
            window.syncForecastDaysAndDate(slider ? slider.value : 21);
            await window.loadForecastCharacters(gId, bType);
            window.runGachaForecastCalculation();
        };
    });

    typeBtns.forEach(btn => {
        btn.onclick = async () => {
            typeBtns.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");
            const bType = btn.dataset.type || "character";
            if (hiddenType) hiddenType.value = bType;
            window.forecastState.bannerType = bType;
            const gId = window.forecastState.gameId || "genshin";
            window.updateForecastRankLabels(gId, bType);
            await window.loadForecastCharacters(gId, bType);
            window.runGachaForecastCalculation();
        };
    });

    phaseBtns.forEach(btn => {
        btn.onclick = () => {
            phaseBtns.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");
            window.forecastState.bannerPhase = parseInt(btn.dataset.phase) || 1;
            window.syncForecastDaysAndDate(slider ? slider.value : 21);
            window.runGachaForecastCalculation();
        };
    });

    const dateInput = document.getElementById("forecast-target-date-input");

    window.syncForecastDaysAndDate = function(daysVal) {
        const d = Math.max(1, parseInt(daysVal) || 21);
        if (slider && Math.round(Number(slider.value)) !== d) {
            slider.value = d;
            slider.setAttribute("value", String(d));
        }
        if (sliderVal) sliderVal.innerText = `${d} ${d === 1 ? 'dia' : 'dias'}`;

        const gId = window.forecastState.gameId || "genshin";
        const curPhase = window.forecastState.bannerPhase || 1;
        const sched = window.getBannerScheduleTime(gId, curPhase);

        const targetDt = new Date(Date.now() + d * 86400000);
        targetDt.setHours(sched.hour, sched.minute, 0, 0);

        const dd = String(targetDt.getDate()).padStart(2, '0');
        const mm = String(targetDt.getMonth() + 1).padStart(2, '0');
        const yyyy = targetDt.getFullYear();
        const hh = String(targetDt.getHours()).padStart(2, '0');
        const min = String(targetDt.getMinutes()).padStart(2, '0');

        const dateLbl = document.getElementById("forecast-target-date-lbl");
        if (dateLbl) {
            dateLbl.innerText = `Chegada: ${dd}/${mm}/${yyyy} às ${hh}:${min}`;
        }
        if (dateInput) {
            dateInput.value = `${yyyy}-${mm}-${dd}`;
            const tomorrow = new Date(Date.now() + 86400000);
            const tY = tomorrow.getFullYear();
            const tM = String(tomorrow.getMonth() + 1).padStart(2, '0');
            const tD = String(tomorrow.getDate()).padStart(2, '0');
            dateInput.min = `${tY}-${tM}-${tD}`;
        }

        quickDayBtns.forEach(b => {
            if (parseInt(b.dataset.days) === d) {
                b.classList.add("active");
            } else {
                b.classList.remove("active");
            }
        });
    };

    if (slider && sliderVal && !slider.dataset.bound) {
        slider.dataset.bound = "true";
        const onSliderChange = (e) => {
            const val = e.detail?.value ?? slider.value;
            window.syncForecastDaysAndDate(val);
        };
        slider.addEventListener("input", onSliderChange);
        slider.addEventListener("change", onSliderChange);
    }

    if (dateInput) {
        dateInput.onchange = () => {
            if (!dateInput.value) return;
            const [y, m, day] = dateInput.value.split("-").map(Number);
            const gId = window.forecastState.gameId || "genshin";
            const curPhase = window.forecastState.bannerPhase || 1;
            const sched = window.getBannerScheduleTime(gId, curPhase);
            const picked = new Date(y, m - 1, day, sched.hour, sched.minute, 0);
            const diffDays = Math.max(1, Math.min(180, Math.ceil((picked.getTime() - Date.now()) / 86400000)));
            window.syncForecastDaysAndDate(diffDays);
            window.runGachaForecastCalculation();
        };
    }

    quickDayBtns.forEach(btn => {
        btn.onclick = () => {
            const days = parseInt(btn.dataset.days);
            window.syncForecastDaysAndDate(days);
            window.runGachaForecastCalculation();
        };
    });

    window.syncForecastDaysAndDate(slider ? slider.value : 21);

    if (curRankSelect) {
        curRankSelect.onchange = () => {
            window.updateForecastTargetRankOptions();
        };
    }

    if (runBtn) {
        runBtn.onclick = window.runGachaForecastCalculation;
    }

    if (saveGoalBtn) {
        saveGoalBtn.onclick = window.saveCurrentGachaGoal;
    }

    // Inicialização do Jogo e Tipo do Forecast
    const activeBtn = document.querySelector(".forecast-game-btn.active");
    const curGame = activeBtn ? activeBtn.dataset.game : "genshin";
    const curType = hiddenType ? hiddenType.value : "character";
    window.forecastState.gameId = curGame;
    window.forecastState.bannerType = curType;
    window.updateForecastRankLabels(curGame, curType);
    await window.loadForecastCharacters(curGame, curType);
    window.updateGoalsCountBadge();
    window.runGachaForecastCalculation();
};

window.updateForecastRankLabels = function(gameId, bannerType = "character") {
    const terms = window.getGachaTerms(gameId, bannerType);
    const lblCur = document.getElementById("lbl-forecast-current-rank");
    const lblTgt = document.getElementById("lbl-forecast-target-rank");
    if (lblCur) lblCur.innerText = `${terms.term} Atual:`;
    if (lblTgt) lblTgt.innerText = `Meta de ${terms.term}:`;

    // Atualiza o texto do botão da 2ª Fase conforme o jogo (Genshin: 20h; HSR/ZZZ: 14h)
    const phase2Label = document.getElementById("forecast-phase-2-label");
    if (phase2Label) {
        const schedPhase2 = window.getBannerScheduleTime(gameId, 2);
        phase2Label.innerText = schedPhase2.label;
    }

    const curSelect = document.getElementById("forecast-current-rank");
    if (curSelect) {
        curSelect.innerHTML = `<option value="-1">${escapeHtml(terms.unownedLabel)}</option>`;
        terms.ranks.forEach(r => {
            const opt = document.createElement("option");
            opt.value = r.val;
            opt.innerText = r.label;
            curSelect.appendChild(opt);
        });
    }

    window.updateForecastTargetRankOptions();
};

window.updateForecastTargetRankOptions = function() {
    const gameId = window.forecastState.gameId || "genshin";
    const bannerType = document.getElementById("forecast-banner-type")?.value || window.forecastState.bannerType || "character";
    const terms = window.getGachaTerms(gameId, bannerType);
    const curRank = parseInt(document.getElementById("forecast-current-rank")?.value ?? -1);
    const tgtSelect = document.getElementById("forecast-target-rank");
    if (!tgtSelect) return;

    const prevTgt = parseInt(tgtSelect.value ?? (bannerType === "weapon" ? 0 : 0));
    tgtSelect.innerHTML = "";

    terms.ranks.forEach(r => {
        if (r.val > curRank || (curRank === -1 && r.val >= 0)) {
            const opt = document.createElement("option");
            opt.value = r.val;

            const extra = curRank < 0
                ? (r.val === 0 
                    ? (bannerType === "weapon" ? (isEn ? " (Obtain Base Weapon/Cone)" : " (Obter Arma/Cone Base)") : (isEn ? " (Obtain Base Character)" : " (Obter Personagem Base)")) 
                    : (isEn ? ` (+${r.val + 1} copies)` : ` (+${r.val + 1} cópias)`))
                : (isEn ? ` (+${r.val - curRank} copies)` : ` (+${r.val - curRank} cópias)`);
            opt.innerText = `${terms.prefix}${bannerType === "weapon" ? r.val + 1 : r.val}${extra}`;
            tgtSelect.appendChild(opt);
        }
    });

    if (prevTgt > curRank) {
        tgtSelect.value = prevTgt;
    } else if (tgtSelect.options.length > 0) {
        tgtSelect.value = tgtSelect.options[0].value;
    }
};

window.loadForecastCharacters = async function(gameId, bannerType = "character") {
    const select = document.getElementById("forecast-char-select");
    const lblTargetItem = document.getElementById("lbl-forecast-target-item");
    if (!select) return;
    
    if (lblTargetItem) {

    lblTargetItem.innerText = bannerType === "weapon" ? (isEn ? "Target Weapon / Light Cone / W-Engine:" : "Arma / Cone de Luz / Motor-W Alvo:") : (isEn ? "Target Character:" : "Personagem Alvo:");
    }
    select.innerHTML = `<option value="">${isEn ? `Fetching catalog of ${bannerType === 'weapon' ? 'weapons' : 'characters'}...` : `Buscando catálogo de ${bannerType === 'weapon' ? 'armas' : 'personagens'}...`}</option>`;

    try {
        const [charsRes, defaultsRes] = await Promise.allSettled([
            fetch(`/api/gacha/characters/${gameId}`).then(r => r.json()),
            fetch(`/api/gacha/defaults/${gameId}?banner_type=${bannerType}`).then(r => r.json())
        ]);
        const data = charsRes.status === "fulfilled" ? charsRes.value : {};
        const defaultsData = defaultsRes.status === "fulfilled" ? defaultsRes.value : {};

        // Sincroniza Pity do Forecast de acordo com a categoria selecionada
        const pityInput = document.getElementById("forecast-pity-cur");
        const guaranteedSelect = document.getElementById("forecast-guaranteed-cur");
        if (pityInput && defaultsData.current_pity !== undefined) {
            pityInput.value = bannerType === "weapon" ? (defaultsData.weapon_pity ?? defaultsData.current_pity) : (defaultsData.character_pity ?? defaultsData.current_pity);
            pityInput.max = bannerType === "weapon" ? "79" : "89";
        }
        if (guaranteedSelect) {
            const isG = bannerType === "weapon" ? !!defaultsData.weapon_guaranteed : !!defaultsData.is_guaranteed;
            guaranteedSelect.value = isG ? "true" : "false";
        }

        select.innerHTML = "";

        if (bannerType === "weapon") {
            const optGeneric = document.createElement("option");
            optGeneric.value = isEn ? "Next Limited 5★ Weapon / Cone" : "Próxima Arma / Cone 5★ Limitado";
            optGeneric.innerText = "⚔️ Próximo Banner de Armas / Cones Limitado";
            select.appendChild(optGeneric);

            const weaponBanners = defaultsData.available_weapon_banners || [];
            if (weaponBanners.length > 0) {
                const grpWeapons = document.createElement("optgroup");
                grpWeapons.label = "⚔️ Armas / Cones em Destaque no Banner";
                weaponBanners.forEach(b => {
                    const opt = document.createElement("option");
                    opt.value = b.character_name;
                    opt.innerText = `⚔️ ${b.character_name}${b.banner_title ? ` (${b.banner_title})` : ''}`;
                    grpWeapons.appendChild(opt);
                });
                select.appendChild(grpWeapons);
            }

            select.onchange = () => {
                const curRankSel = document.getElementById("forecast-current-rank");
                if (curRankSel) curRankSel.value = "-1";
                window.updateForecastTargetRankOptions();
            };

        } else {
            const chars = data.characters || [];
            window.forecastState.charList = chars;

            const optGeneric = document.createElement("option");
            optGeneric.value = isEn ? "Next Limited 5★ Character" : "Próximo Personagem 5★ Limitado";
            optGeneric.innerText = isEn ? "✨ Next Limited Banner / New Character" : "✨ Próximo Banner Limitado / Novo Personagem";
            select.appendChild(optGeneric);

            const owned = chars.filter(c => c.owned);
            const unowned = chars.filter(c => !c.owned);

            if (unowned.length > 0) {
                const grpUnowned = document.createElement("optgroup");
                grpUnowned.label = isEn ? "⚪ Unowned 5★ Characters" : "⚪ Personagens 5★ Não Obtidos";
                unowned.forEach(c => {
                    const opt = document.createElement("option");
                    opt.value = c.name;
                    opt.innerText = `${c.name} (Banner / Rerun)`;
                    grpUnowned.appendChild(opt);
                });
                select.appendChild(grpUnowned);
            }

            if (owned.length > 0) {
                const grpOwned = document.createElement("optgroup");
                grpOwned.label = isEn ? "🟢 5★ Characters in Roster (Constellations/Eidolons)" : "🟢 Personagens 5★ no Roster (Constelações/Eidolons)";
                owned.forEach(c => {
                    const opt = document.createElement("option");
                    opt.value = c.name;
                    opt.innerText = `✓ ${c.name} (${c.rank_str || 'C0'})`;
                    grpOwned.appendChild(opt);
                });
                select.appendChild(grpOwned);
            }

            select.onchange = () => {
                const cName = select.value;
                const cObj = chars.find(c => c.name === cName);
                const curRankSel = document.getElementById("forecast-current-rank");
                if (cObj && cObj.owned && curRankSel) {
                    curRankSel.value = String(cObj.current_rank >= 0 ? cObj.current_rank : 0);
                } else if (curRankSel) {
                    curRankSel.value = "-1";
                }
                window.updateForecastTargetRankOptions();
            };
        }

    } catch (e) {
        console.error("Erro ao carregar itens para forecast:", e);
        select.innerHTML = `<option value="Próximo Banner 5★">Próximo Banner 5★</option>`;
    }
};

window.runGachaForecastCalculation = async function() {
    const gameId = window.forecastState.gameId || "genshin";
    const bannerType = document.getElementById("forecast-banner-type")?.value || window.forecastState.bannerType || "character";
    const charSelect = document.getElementById("forecast-char-select");

    const charName = charSelect?.value || (bannerType === "weapon" ? (isEn ? "Target 5★ Weapon" : "Arma 5★ Alvo") : (isEn ? "Target 5★ Character" : "Personagem 5★ Alvo"));
    const currentPulls = parseInt(document.getElementById("forecast-pulls-cur")?.value) || 0;
    const currentPity = parseInt(document.getElementById("forecast-pity-cur")?.value) || 0;
    const isGuaranteed = document.getElementById("forecast-guaranteed-cur")?.value === "true";
    const currentRank = parseInt(document.getElementById("forecast-current-rank")?.value ?? -1);
    const targetRank = parseInt(document.getElementById("forecast-target-rank")?.value ?? 0);
    const targetDays = parseInt(document.getElementById("forecast-days-slider")?.value) || 21;

    const hasDailyPass = document.getElementById("forecast-inc-pass")?.checked ?? false;
    const hasBattlePass = document.getElementById("forecast-inc-bp")?.checked ?? false;
    const incShop = document.getElementById("forecast-inc-shop")?.checked ?? true;
    const incEvents = document.getElementById("forecast-inc-events")?.checked ?? true;

    const runBtn = document.getElementById("btn-run-forecast-calc");
    if (runBtn) {

    runBtn.innerHTML = isEn ? `<i class="fa-solid fa-spinner fa-spin"></i> Running 10k simulation...` : `<i class="fa-solid fa-spinner fa-spin"></i> Simulando projeção (10 mil)...`;
        runBtn.disabled = true;
    }

    try {
        const res = await fetch("/api/gacha/forecast/calculate", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                game_id: gameId,
                banner_type: bannerType,
                character_name: charName,
                current_pulls: currentPulls,
                current_pity: currentPity,
                is_guaranteed: isGuaranteed,
                current_rank: currentRank,
                target_rank: targetRank,
                target_days: targetDays,
                has_daily_pass: hasDailyPass,
                has_battle_pass: hasBattlePass,
                include_shop_resets: incShop,
                include_events_estimate: incEvents,
                include_endgame_resets: incEvents
            })
        });

        if (!res.ok) {
            const errData = await res.json().catch(() => ({}));
            throw new Error(errData.detail || `Erro na API (${res.status})`);
        }

        const data = await res.json();
        window.lastForecastResult = data;
        window.renderGachaForecastResult(data);
        if (runBtn && typeof runBtn.done === "function") {
            runBtn.done();
        }

    } catch (err) {
        console.error("Erro no Gacha Forecast:", err);
        if (typeof showToast === "function") showToast("Erro ao calcular o Gacha Forecast: " + err.message);
    } finally {
        if (runBtn) {
            runBtn.innerHTML = `<i class="fa-solid fa-wand-magic-sparkles"></i> ${typeof window.t === "function" ? window.t("forecast_btn_calc", "Calcular Projeção") : "Calcular Projeção"}`;
            runBtn.disabled = false;
        }
    }
};

window.renderGachaForecastResult = function(data) {
    if (!data) return;

    // 1. Parecer Estratégico
    const verdict = data.verdict || {};
    const badgeEl = document.getElementById("forecast-verdict-badge");
    const textEl = document.getElementById("forecast-verdict-text");
    const boxEl = document.getElementById("forecast-verdict-box");

    if (badgeEl) {
        badgeEl.innerText = verdict.badge || "Análise Concluída";
        badgeEl.style.color = verdict.color || "#34d399";
        badgeEl.style.background = `${verdict.color || '#34d399'}22`;
    }
    if (textEl) {
        textEl.innerHTML = `<strong>${escapeHtml(data.character_name)} (${escapeHtml(data.target_rank_str)}):</strong> ${escapeHtml(verdict.text)}`;
    }
    if (boxEl) {
        boxEl.style.borderColor = `${verdict.color || '#34d399'}44`;
        boxEl.style.background = `${verdict.color || '#34d399'}11`;
    }

    // 2. KPIs Principais
    const kpiChance = document.getElementById("forecast-kpi-chance");
    const kpiF2P = document.getElementById("forecast-kpi-f2p-comp");
    const kpiTotal = document.getElementById("forecast-kpi-total-pulls");
    const kpiFuture = document.getElementById("forecast-kpi-future-add");
    const kpiWorst = document.getElementById("forecast-kpi-worst-case");
    const kpiMissing = document.getElementById("forecast-kpi-missing-pulls");

    if (kpiChance) {
        kpiChance.innerText = `${data.success_rate}%`;
        kpiChance.style.color = data.success_rate >= 75 ? "#34d399" : (data.success_rate >= 50 ? "#fbbf24" : "#f87171");
    }
    if (kpiF2P) {
        kpiF2P.innerText = `(F2P Puro: ${data.f2p_pure_success_rate}%)`;
    }
    if (kpiTotal) {

    kpiTotal.innerText = isEn ? `${data.total_projected_pulls} pulls` : `${data.total_projected_pulls} tiros`;
    }
    if (kpiFuture) {
        kpiFuture.innerText = `+${Math.round(data.income_breakdown?.total_future_pulls || 0)} novos no período`;
    }
    if (kpiWorst) {
        kpiWorst.innerText = isEn ? `${data.worst_case_pulls} pulls` : `${data.worst_case_pulls} tiros`;
    }
    if (kpiMissing) {
        if (data.pulls_needed_for_guarantee === 0) {
            kpiMissing.innerText = "✓ Garantido matematicamente!";
            kpiMissing.style.color = "#34d399";
        } else {
            kpiMissing.innerText = isEn ? `${data.pulls_needed_for_guarantee} pulls needed for 100%` : `Faltam ${data.pulls_needed_for_guarantee} tiros p/ 100%`;
            kpiMissing.style.color = "#fca5a5";
        }
    }

    // 3. Breakdown de Renda
    const inc = data.income_breakdown || {};
    const totalLbl = document.getElementById("forecast-breakdown-total-lbl");
    const listEl = document.getElementById("forecast-income-breakdown-list");

    if (totalLbl) {
        totalLbl.innerText = isEn ? `${inc.total_projected_pulls} pulls (~${(inc.total_projected_gems_equiv || 0).toLocaleString()} gems)` : `${inc.total_projected_pulls} tiros (~${(inc.total_projected_gems_equiv || 0).toLocaleString()} gemas)`;
    }

    if (listEl) {
        const items = [
            { icon: "fa-solid fa-wallet", color: "var(--game-accent, #F5B82E)", label: isEn ? "Current Saved Pulls" : "Saldo Atual Guardado", pulls: inc.current_pulls, gems: inc.current_gems_equiv },
            { icon: "fa-solid fa-calendar-check", color: "#38bdf8", label: inc.daily_f2p?.label, pulls: inc.daily_f2p?.pulls, gems: inc.daily_f2p?.gems },
            ...(inc.daily_pass?.active ? [{ icon: "fa-solid fa-moon", color: "#fbbf24", label: inc.daily_pass?.label, pulls: inc.daily_pass?.pulls, gems: inc.daily_pass?.gems }] : []),
            ...(inc.battle_pass?.active ? [{ icon: "fa-solid fa-award", color: "#ec4899", label: inc.battle_pass?.label, pulls: inc.battle_pass?.pulls, gems: Math.round(inc.battle_pass?.pulls * 160) }] : []),
            ...(inc.shop_resets?.pulls > 0 ? [{ icon: "fa-solid fa-shop", color: "#10b981", label: inc.shop_resets?.label, pulls: inc.shop_resets?.pulls, gems: inc.shop_resets?.pulls * 160 }] : []),
            ...(inc.events?.gems > 0 ? [{ icon: "fa-solid fa-star", color: "#f59e0b", label: inc.events?.label, pulls: inc.events?.pulls, gems: inc.events?.gems }] : []),
            ...(inc.endgame?.gems > 0 ? [{ icon: "fa-solid fa-trophy", color: "#34d399", label: inc.endgame?.label, pulls: inc.endgame?.pulls, gems: inc.endgame?.gems }] : [])
        ];

        listEl.innerHTML = items.map(item => `
            <div class="rpg-op-row forecast-income-row" style="border-left-color: ${item.color};">
                <div class="forecast-income-left">
                    <i class="${item.icon}" style="color: ${item.color}; font-size: 13px;"></i>
                    <span>${escapeHtml(item.label)}</span>
                </div>
                <div class="forecast-income-right">
                    <strong>+${item.pulls} ${isEn ? "pulls" : "tiros"}</strong>
                    <span>(${item.gems?.toLocaleString()} ${isEn ? "gems" : "gemas"})</span>
                </div>
            </div>
        `).join('');
    }
};

window.saveCurrentGachaGoal = async function() {
    const data = window.lastForecastResult;
    if (!data) {

    if (typeof showToast === "function") showToast(isEn ? "Calculate projection before saving goal." : "Calcule a projeção antes de salvar a meta.");
        return;
    }

    const saveBtn = document.getElementById("btn-save-forecast-goal");
    if (saveBtn) {
        saveBtn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Salvando no SQLite...`;
        saveBtn.disabled = true;
    }

    const nowDt = new Date();
    const daysPlanned = Math.max(1, parseInt(data.target_days) || 21);
    const curPhase = window.forecastState.bannerPhase || 1;
    const sched = window.getBannerScheduleTime(data.game_id, curPhase);
    const targetDt = new Date(nowDt.getTime() + daysPlanned * 86400000);
    targetDt.setHours(sched.hour, sched.minute, 0, 0);

    try {
        const res = await fetch("/api/gacha/goals", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                game_id: data.game_id,
                character_name: data.character_name,
                target_rank_str: data.target_rank_str,
                current_pulls: data.current_pulls,
                current_pity: data.current_pity,
                is_guaranteed: data.is_guaranteed,
                target_days: daysPlanned,
                has_daily_pass: Boolean(data.income_breakdown?.daily_pass?.active),
                success_rate: data.success_rate,
                projected_pulls: data.total_projected_pulls,
                notes: `Meta de banner planejada para ${daysPlanned} dias (${curPhase}ª Fase - chegada em ${window.formatGoalDateTimeBR(targetDt.toISOString(), true)}).`,
                created_at: nowDt.toISOString(),
                target_date: targetDt.toISOString(),
                banner_phase: curPhase
            })
        });

        if (res.ok) {
            if (typeof showToast === "function") {
                showToast(`Meta de ${data.character_name} salva! Contagem regressiva iniciada ⏳`);
            }
            window.updateGoalsCountBadge();
            if (saveBtn) {
                if (typeof saveBtn.done === "function") saveBtn.done();
                saveBtn.innerHTML = `<i class="fa-solid fa-check" style="color: #4ade80;"></i> Meta Salva & Tempo Correndo!`;
                setTimeout(() => {

    saveBtn.innerHTML = isEn ? `<i class="fa-solid fa-bookmark"></i> Save This Banner Goal` : `<i class="fa-solid fa-bookmark"></i> Salvar Esta Meta de Banner`;
                    saveBtn.disabled = false;
                }, 2200);
            }
        }
    } catch (e) {
        console.error("Erro ao salvar meta:", e);
        if (typeof showToast === "function") showToast("Erro ao salvar a meta no banco de dados.");
        if (saveBtn) {

    saveBtn.innerHTML = isEn ? `<i class="fa-solid fa-bookmark"></i> Save This Banner Goal` : `<i class="fa-solid fa-bookmark"></i> Salvar Esta Meta de Banner`;
            saveBtn.disabled = false;
        }
    }
};

window.updateGoalsCountBadge = async function() {
    try {
        const res = await fetch("/api/gacha/goals/all");
        if (res.ok) {
            const data = await res.json();
            const count = (data.goals || []).length;
            const badge = document.getElementById("gacha-goals-count-badge");
            if (badge) badge.innerText = String(count);
        }
    } catch (e) {}
};

window.goalsCountdownTimerId = null;

window.formatGoalDateTimeBR = function(isoStr, includeTime = true) {
    if (!isoStr) return "N/A";
    const dt = new Date(isoStr);
    if (isNaN(dt.getTime())) return String(isoStr);
    const dd = String(dt.getDate()).padStart(2, '0');
    const mm = String(dt.getMonth() + 1).padStart(2, '0');
    const yyyy = dt.getFullYear();
    if (!includeTime) return `${dd}/${mm}/${yyyy}`;
    const hh = String(dt.getHours()).padStart(2, '0');
    const min = String(dt.getMinutes()).padStart(2, '0');
    return `${dd}/${mm}/${yyyy} às ${hh}:${min}`;
};

window.formatGoalLiveCountdown = function(remainingSeconds) {
    const sec = Math.max(0, Math.floor(remainingSeconds));
    const days = Math.floor(sec / 86400);
    const hours = Math.floor((sec % 86400) / 3600);
    const mins = Math.floor((sec % 3600) / 60);
    const secs = sec % 60;
    const pad = n => String(n).padStart(2, '0');
    return `${days}d ${pad(hours)}h ${pad(mins)}m ${pad(secs)}s`;
};

window.tickGachaGoalsCountdown = function() {
    const cards = document.querySelectorAll(".gacha-goal-live-card");
    if (!cards.length) return;

    const nowMs = Date.now();
    cards.forEach(card => {
        const createdMs = parseFloat(card.dataset.createdMs || "0");
        const targetMs = parseFloat(card.dataset.targetMs || "0");
        const totalDays = Math.max(1, parseInt(card.dataset.targetDays || "21"));
        const curPulls = parseInt(card.dataset.curPulls || "0");
        const projPulls = parseInt(card.dataset.projPulls || "0");

        if (!createdMs || !targetMs) return;

        const totalSec = Math.max(1, (targetMs - createdMs) / 1000);
        const elapsedSec = Math.max(0, (nowMs - createdMs) / 1000);
        const remainingSec = Math.max(0, (targetMs - nowMs) / 1000);
        const ratio = Math.min(1, Math.max(0, elapsedSec / totalSec));
        const pct = (ratio * 100).toFixed(1);

        const daysElapsed = Math.min(totalDays, Math.floor(elapsedSec / 86400));
        const daysRemaining = remainingSec > 0 ? Math.max(0, Math.ceil(remainingSec / 86400)) : 0;
        const isArrived = remainingSec <= 0;
        const pullsNow = curPulls + Math.round(Math.max(0, projPulls - curPulls) * ratio);

        const timerEl = card.querySelector(".goal-live-countdown-val");
        const statusBadgeEl = card.querySelector(".goal-live-status-badge");
        const progressBarEl = card.querySelector(".goal-live-time-bar");
        const progressPctEl = card.querySelector(".goal-live-time-pct");
        const daysSummaryEl = card.querySelector(".goal-live-days-summary");
        const pullsNowEl = card.querySelector(".goal-live-pulls-now");

        if (isArrived) {
            if (timerEl) {
                timerEl.innerHTML = `<i class="fa-solid fa-champagne-glasses"></i> O DIA DA ATUALIZAÇÃO CHEGOU!`;
                timerEl.style.color = "#4ade80";
            }
            if (statusBadgeEl) {
                statusBadgeEl.innerHTML = `<i class="fa-solid fa-circle-check"></i> Banner Disponível!`;
                statusBadgeEl.style.background = "rgba(16, 185, 129, 0.22)";
                statusBadgeEl.style.color = "#4ade80";
                statusBadgeEl.style.borderColor = "rgba(16, 185, 129, 0.5)";
            }
            if (daysSummaryEl) {
                daysSummaryEl.innerText = `${totalDays}/${totalDays} dias concluídos • Atualização / Banner no ar!`;
            }
        } else {
            if (timerEl) {
                timerEl.innerText = window.formatGoalLiveCountdown(remainingSec);
            }
            if (daysSummaryEl) {
                daysSummaryEl.innerText = `${daysElapsed} de ${totalDays} dias decorridos • Faltam ${daysRemaining} ${daysRemaining === 1 ? 'dia' : 'dias'}`;
            }
        }

        if (progressBarEl) {
            progressBarEl.style.width = `${pct}%`;
        }
        if (progressPctEl) {
            progressPctEl.innerText = `${pct}%`;
        }
        if (pullsNowEl) {

    pullsNowEl.innerText = isEn ? `~${pullsNow} pulls today` : `~${pullsNow} tiros hoje`;
        }
    });
};

window.isGoalsViewVisible = function() {
    if (typeof document === "undefined" || document.hidden) return false;
    const tabGacha = document.getElementById("tab-gacha");
    const goalsView = document.getElementById("gacha-view-goals");
    return Boolean(tabGacha?.classList.contains("active") && goalsView?.classList.contains("active"));
};

window.stopGoalsLiveCountdown = function() {
    if (window.goalsCountdownTimerId) {
        clearInterval(window.goalsCountdownTimerId);
        window.goalsCountdownTimerId = null;
    }
};

window.startGoalsLiveCountdown = function() {
    window.stopGoalsLiveCountdown();
    if (!window.isGoalsViewVisible()) return;
    window.tickGachaGoalsCountdown();
    window.goalsCountdownTimerId = setInterval(() => {
        if (!window.isGoalsViewVisible()) {
            window.stopGoalsLiveCountdown();
            return;
        }
        window.tickGachaGoalsCountdown();
    }, 1000);
};

window.loadGachaGoals = async function(gameFilter = "all") {
    const grid = document.getElementById("gacha-saved-goals-grid");
    if (!grid) return;

    grid.innerHTML = [1, 2].map(() => `
        <div class="skeleton-box" style="height: 270px; border-radius: 14px; padding: 16px; box-sizing: border-box; display: flex; flex-direction: column; justify-content: space-between;">
            <div>
                <div style="display: flex; gap: 10px; align-items: center; margin-bottom: 14px;">
                    <div class="skeleton-box" style="width: 42px; height: 42px; border-radius: 10px;"></div>
                    <div style="flex: 1;">
                        <div class="skeleton-line" style="width: 70px; height: 10px; margin-bottom: 6px;"></div>
                        <div class="skeleton-line" style="width: 130px; height: 16px;"></div>
                    </div>
                </div>
                <div class="skeleton-box" style="height: 50px; border-radius: 8px; margin-bottom: 12px;"></div>
                <div class="skeleton-box" style="height: 60px; border-radius: 8px;"></div>
            </div>
            <div class="skeleton-box" style="height: 30px; border-radius: 6px;"></div>
        </div>
    `).join("");

    const goalFilterBtns = document.querySelectorAll(".goals-game-btn");
    goalFilterBtns.forEach(btn => {
        btn.onclick = () => {
            goalFilterBtns.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");
            window.loadGachaGoals(btn.dataset.game);
        };
    });

    try {
        const res = await fetch(`/api/gacha/goals/${encodeURIComponent(gameFilter || 'all')}`);
        const data = await res.json();
        const goals = data.goals || [];
        const gapMap = {};
        const uniqGames = Array.from(new Set(goals.map(x => x.game_id).filter(Boolean)));
        await Promise.all(uniqGames.map(async gid => {
            try {
                const cr = await fetch(`/api/gacha/tracker/${gid}/cross-analysis`);
                if (cr.ok) {
                    const cd = await cr.json();
                    (cd.goals_gap_alignment || []).forEach(al => { gapMap[al.goal_id] = al; });
                }
            } catch (_) {}
        }));

        window.updateGoalsCountBadge();

        if (goals.length === 0) {
            if (window.goalsCountdownTimerId) {
                clearInterval(window.goalsCountdownTimerId);
                window.goalsCountdownTimerId = null;
            }
            grid.innerHTML = `
                <div style="text-align: center; color: var(--text-muted); padding: 45px 20px; grid-column: 1 / -1; background: rgba(0,0,0,0.2); border-radius: 14px; border: 1px dashed rgba(255,255,255,0.1); max-width: 520px; margin: 0 auto;">
                    <i class="fa-solid fa-bullseye" style="font-size: 36px; color: #64748b; margin-bottom: 12px;"></i>
                    <h4 style="margin: 0 0 6px 0; color: #e2e8f0; font-size: 15px;">${isEn ? "No Saved Gacha Goals" : "Nenhuma Meta Salva no Momento"}</h4>
                    <p style="margin: 0 0 16px 0; font-size: 12px; color: #94a3b8; line-height: 1.5;">
                        ${isEn ? "The Gacha Goal Tracker calculates pulls needed, countdown, and success probability for future banners. Plan a banner to track it here." : "O Rastreador de Metas acompanha a economia de Gemas/Jades, contagem regressiva e chance de sucesso dos seus próximos banners planejados."}
                    </p>
                    <sakuga-button class="sk-sm" onclick="window.switchGachaTab && window.switchGachaTab('forecast')">
                        <i class="fa-solid fa-calculator"></i> ${isEn ? "Open Gacha Forecast" : "Planejar Nova Meta no Forecast"}
                    </sakuga-button>
                </div>
            `;
            return;
        }

        grid.innerHTML = goals.map(g => {
            const chance = g.success_rate;
            const col = chance >= 75 ? '#34d399' : (chance >= 50 ? '#fbbf24' : '#ef4444');
            const gameTitle = g.game_id === 'genshin' ? 'Genshin Impact' : (g.game_id === 'hsr' ? 'Honkai: Star Rail' : 'Zenless Zone Zero');

            const createdDt = g.created_at ? new Date(g.created_at) : new Date();
            const createdMs = isNaN(createdDt.getTime()) ? Date.now() : createdDt.getTime();
            const targetDays = Math.max(1, parseInt(g.target_days) || 21);
            const targetDt = g.target_date ? new Date(g.target_date) : new Date(createdMs + targetDays * 86400000);
            const targetMs = isNaN(targetDt.getTime()) ? (createdMs + targetDays * 86400000) : targetDt.getTime();

            const phaseNum = parseInt(g.banner_phase) || 1;
            const phaseSched = window.getBannerScheduleTime(g.game_id, phaseNum);
            const bannerTimeStr = g.banner_time || phaseSched.str;

            const createdFormatted = window.formatGoalDateTimeBR(createdDt.toISOString(), true);
            const targetFormatted = window.formatGoalDateTimeBR(targetDt.toISOString(), true);
            const isArrived = Boolean(g.is_arrived) || (targetMs <= Date.now());
            const timePct = g.time_progress_pct !== undefined ? g.time_progress_pct : 0;
            const pullsNow = g.accumulated_pulls_now !== undefined ? g.accumulated_pulls_now : g.current_pulls;
            const charIconHtml = g.character_icon
                ? `<img src="${escapeHtml(g.character_icon)}" width="42" height="42" loading="lazy" decoding="async" alt="${escapeHtml(g.character_name)}" style="width: 42px; height: 42px; border-radius: 0; object-fit: cover; border: 1px solid ${col}; background: #0D0E11;" onerror="this.style.display='none'">`
                : `<div style="width: 42px; height: 42px; border-radius: 0; background: #1B1E24; border: 1px solid ${col}; display: flex; align-items: center; justify-content: center; color: ${col};"><i class="fa-solid fa-star"></i></div>`;

            return `
                <div class="gacha-goal-live-card"
                     data-goal-id="${g.id}"
                     data-created-ms="${createdMs}"
                     data-target-ms="${targetMs}"
                     data-target-days="${targetDays}"
                     data-cur-pulls="${g.current_pulls || 0}"
                     data-proj-pulls="${g.projected_pulls || 0}"
                     style="border-left-color: ${col};">
                    <div class="goal-strip-main">
                        <!-- Cabeçalho com Ícone e Meta -->
                        <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; margin-bottom: 12px;">
                            <div style="display: flex; align-items: center; gap: 10px;">
                                ${charIconHtml}
                                <div>
                                    <span style="font-size: 10px; font-weight: 800; color: #9BA1AE; text-transform: uppercase; letter-spacing: 0.08em; display: block;">${escapeHtml(gameTitle)}</span>
                                    <h4 style="margin: 2px 0 0 0; color: #F2F4F8; font-size: 16px; font-weight: 800; line-height: 1.2;">${escapeHtml(g.character_name)}</h4>
                                </div>
                            </div>
                            <div class="goal-strip-badges">
                                <span class="rpg-stamp" style="border-color: ${col}; color: ${col}; background: ${col}1f;"><span>${isEn ? "Goal" : "Meta"} ${escapeHtml(g.target_rank_str)}</span></span>
                                <span class="rpg-stamp is-gold"><span><i class="fa-solid fa-clock"></i> ${phaseNum}${isEn ? "P" : "ªF"} ${bannerTimeStr}</span></span>
                                ${gapMap[g.id] ? `<span class="rpg-stamp ${gapMap[g.id].fills_gap ? 'is-green' : 'is-muted'}"><span>${gapMap[g.id].reason}</span></span>` : ''}
                            </div>
                        </div>

                        <!-- Cronômetro em Tempo Real + Progresso (Mission Strip) -->
                        <div class="goal-strip-timer-box">
                            <div class="goal-strip-timer-head">
                                <span class="goal-strip-timer-kicker"><i class="fa-solid fa-stopwatch"></i> ${isEn ? "Time to Banner" : "Tempo até o Banner"}</span>
                                <span class="goal-live-status-badge rpg-stamp is-accent"><span>${isEn ? "LIVE" : "AO VIVO"}</span></span>
                            </div>
                            <div class="goal-live-countdown-val">
                                ${isArrived ? (isEn ? 'UPDATE ARRIVED!' : 'ATUALIZAÇÃO CHEGOU!') : '--d --h --m --s'}
                            </div>
                            <div class="goal-live-days-summary">${isEn ? "Calculating progress..." : "Calculando progresso..."}</div>
                            <div class="goal-strip-progress-row">
                                <div class="goal-strip-progress-lbl">
                                    <span>${isEn ? "Timeline" : "Progresso Temporal"}</span>
                                    <strong class="goal-live-time-pct">${timePct}%</strong>
                                </div>
                                <div class="gacha-dist-bar-track">
                                    <div class="gacha-dist-bar-fill goal-live-time-bar" style="width: ${timePct}%; background: var(--game-accent, #38D6FF);"></div>
                                </div>
                            </div>
                        </div>

                        <!-- Telemetria da Meta (Chance / Tiros / Pity / Datas) -->
                        <div class="goal-strip-metrics">
                            <div class="rpg-telemetry-cell" style="border-top-color: ${col};">
                                <span class="rpg-telemetry-lbl">${isEn ? "Chance" : "Chance"}</span>
                                <span class="rpg-telemetry-val" style="color: ${col};">${chance}%</span>
                                <div class="gacha-dist-bar-track" style="height: 5px; margin-top: 2px;">
                                    <div class="gacha-dist-bar-fill target-reached" style="width: ${chance}%; background: ${col};"></div>
                                </div>
                            </div>
                            <div class="rpg-telemetry-cell is-gold">
                                <span class="rpg-telemetry-lbl">${isEn ? "Pulls Plan" : "Tiros (Plano)"}</span>
                                <span class="rpg-telemetry-val">${g.current_pulls} ➔ ${g.projected_pulls}</span>
                                <span class="goal-live-pulls-now rpg-telemetry-sub">~${pullsNow} ${isEn ? "today" : "hoje"}</span>
                            </div>
                            <div class="rpg-telemetry-cell is-cyan">
                                <span class="rpg-telemetry-lbl">${isEn ? "Initial Pity" : "Pity Inicial"}</span>
                                <span class="rpg-telemetry-val">${g.current_pity}</span>
                                <span class="rpg-telemetry-sub">${g.is_guaranteed ? (isEn ? 'Guaranteed' : 'Garantido') : '50/50'}</span>
                            </div>
                            <div class="rpg-telemetry-cell is-muted">
                                <span class="rpg-telemetry-lbl">${isEn ? "Arrival" : "Chegada"}</span>
                                <span class="rpg-telemetry-val" style="font-size: 12px;">${escapeHtml(targetFormatted)}</span>
                                <span class="rpg-telemetry-sub">${targetDays}${isEn ? "d plan" : "d plano"} · ${escapeHtml(createdFormatted)}</span>
                            </div>
                        </div>
                    </div>

                    <!-- Ação de Excluir -->
                    <div class="goal-strip-actions">
                        <sakuga-button onclick="window.deleteGachaGoal(${g.id})" variant="secondary" class="sk-xs sk-accent-danger" title="${isEn ? "Delete Goal" : "Excluir Meta"}">
                            <i class="fa-solid fa-trash-can"></i> <span>${isEn ? "Delete" : "Excluir"}</span>
                        </sakuga-button>
                    </div>
                </div>
            `;
        }).join('');

        window.startGoalsLiveCountdown();

    } catch (e) {
        console.error("Erro ao carregar metas:", e);
        grid.innerHTML = `
            <div style="text-align: center; padding: 30px 20px; background: rgba(239, 68, 68, 0.08); border: 1px solid rgba(239, 68, 68, 0.3); border-radius: 12px; grid-column: 1 / -1; max-width: 480px; margin: 20px auto;">
                <i class="fa-solid fa-triangle-exclamation fa-2x" style="color: #ef4444; margin-bottom: 10px;"></i>
                <h4 style="color: #f87171; margin: 0 0 6px 0; font-size: 15px;">${isEn ? "Failed to Load Goals" : "Falha ao carregar metas de gacha"}</h4>
                <p style="color: var(--text-muted); font-size: 12px; margin: 0 0 14px 0;">${isEn ? "Could not retrieve saved goals. Please try again." : "Não foi possível consultar as metas de gacha salvas."}</p>
                <sakuga-button class="sk-sm" onclick="window.loadGachaGoals && window.loadGachaGoals('${gameFilter}')">
                    <i class="fa-solid fa-arrow-rotate-right"></i> ${isEn ? "Try Again" : "Tentar de novo"}
                </sakuga-button>
            </div>
        `;
    }
};

window.deleteGachaGoal = async function(goalId) {
    if (!(await window.showSakugaConfirm("Deseja realmente excluir esta meta de banner?", "Excluir Meta"))) return;
    try {
        const res = await fetch(`/api/gacha/goals/${goalId}`, { method: "DELETE" });
        if (res.ok) {

    if (typeof showToast === "function") showToast(isEn ? "Goal deleted successfully." : "Meta excluída com sucesso.");
            const activeBtn = document.querySelector(".goals-game-btn.active");
            window.loadGachaGoals(activeBtn ? activeBtn.dataset.game : "all");
        }
    } catch (e) {
        console.error("Erro ao excluir meta:", e);
    }
};


// ==========================================================================
// CONTROLADOR DO ÍNDICE DE SORTE & EFICIÊNCIA DE ROLAGENS (LUCK DASHBOARD)
// ==========================================================================
window.initLuckDashboard = function() {
    const luckTabs = document.getElementById("luck-game-tabs");
    if (luckTabs && !luckTabs.dataset.bound) {
        luckTabs.dataset.bound = "true";
        luckTabs.addEventListener("change", (e) => {
            const gameId = e.detail?.value || luckTabs.value || "genshin";
            window.loadLuckDashboard(gameId);
        });
    }

    const btns = document.querySelectorAll(".tab-luck-game-btn");
    btns.forEach(btn => {
        btn.onclick = () => {
            btns.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");
            const gameId = btn.getAttribute("data-game");
            window.loadLuckDashboard(gameId);
        };
    });

    const activeBtn = document.querySelector(".tab-luck-game-btn.active");
    const gameId = luckTabs?.value || (activeBtn ? activeBtn.getAttribute("data-game") : "genshin");
    window.loadLuckDashboard(gameId);
};

window.loadLuckDashboard = async function(gameId) {
    const bodyEl = document.getElementById("tab-luck-body");
    if (!bodyEl) return;

    bodyEl.innerHTML = `
        <div class="luck-hero-grid">
            <!-- SKELETON CARD 1: SORTE GERAL -->
            <div class="skeleton-luck-hero">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <div class="skeleton-line" style="width: 140px; height: 14px;"></div>
                    <div class="skeleton-box" style="width: 20px; height: 20px; border-radius: 50%;"></div>
                </div>
                <div class="luck-gauge-box">
                    <div class="skeleton-line" style="width: 90px; height: 44px; margin-bottom: 8px;"></div>
                    <div class="skeleton-line" style="width: 110px; height: 16px; margin-bottom: 8px;"></div>
                    <div class="skeleton-box" style="width: 80px; height: 22px; border-radius: 12px;"></div>
                </div>
                <div style="display: flex; justify-content: center;">
                    <div class="skeleton-line" style="width: 180px; height: 12px;"></div>
                </div>
            </div>

            <!-- SKELETON CARD 2: GOD ROLL -->
            <div class="skeleton-luck-hero">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <div class="skeleton-line" style="width: 160px; height: 14px;"></div>
                    <div class="skeleton-box" style="width: 50px; height: 18px; border-radius: 10px;"></div>
                </div>
                <div style="display: flex; gap: 12px; align-items: center; padding: 12px 0;">
                    <div class="skeleton-box" style="width: 56px; height: 56px; border-radius: 10px;"></div>
                    <div style="flex: 1;">
                        <div class="skeleton-line" style="width: 70%; height: 15px; margin-bottom: 6px;"></div>
                        <div class="skeleton-line" style="width: 45%; height: 12px;"></div>
                    </div>
                </div>
                <div style="display: flex; flex-wrap: wrap; gap: 6px;">
                    <div class="skeleton-box" style="width: 80px; height: 22px; border-radius: 6px;"></div>
                    <div class="skeleton-box" style="width: 90px; height: 22px; border-radius: 6px;"></div>
                    <div class="skeleton-box" style="width: 75px; height: 22px; border-radius: 6px;"></div>
                </div>
            </div>

            <!-- SKELETON CARD 3: CURSED ROLL -->
            <div class="skeleton-luck-hero">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <div class="skeleton-line" style="width: 160px; height: 14px;"></div>
                    <div class="skeleton-box" style="width: 50px; height: 18px; border-radius: 10px;"></div>
                </div>
                <div style="display: flex; gap: 12px; align-items: center; padding: 12px 0;">
                    <div class="skeleton-box" style="width: 56px; height: 56px; border-radius: 10px;"></div>
                    <div style="flex: 1;">
                        <div class="skeleton-line" style="width: 70%; height: 15px; margin-bottom: 6px;"></div>
                        <div class="skeleton-line" style="width: 45%; height: 12px;"></div>
                    </div>
                </div>
                <div style="display: flex; flex-wrap: wrap; gap: 6px;">
                    <div class="skeleton-box" style="width: 80px; height: 22px; border-radius: 6px;"></div>
                    <div class="skeleton-box" style="width: 90px; height: 22px; border-radius: 6px;"></div>
                    <div class="skeleton-box" style="width: 75px; height: 22px; border-radius: 6px;"></div>
                </div>
            </div>
        </div>
    `;

    try {
        const res = await fetch(`/api/luck-index/${gameId}`);
        const data = await res.json();
        window.renderLuckDashboard(data);
    } catch (e) {
        console.error("Erro ao carregar dashboard de sorte:", e);
        bodyEl.innerHTML = `
            <div style="text-align: center; padding: 40px 20px; background: rgba(239, 68, 68, 0.08); border: 1px solid rgba(239, 68, 68, 0.3); border-radius: 12px; max-width: 480px; margin: 20px auto;">
                <i class="fa-solid fa-triangle-exclamation fa-2x" style="color: #ef4444; margin-bottom: 12px;"></i>
                <h4 style="color: #f87171; margin: 0 0 6px 0; font-size: 15px;">${isEn ? "Failed to Load Luck Index" : "Falha ao carregar o Índice de Sorte"}</h4>
                <p style="color: var(--text-muted); font-size: 12px; margin: 0 0 16px 0;">${isEn ? "Could not calculate relic roll efficiency. Please try again." : "Não foi possível calcular a eficiência das rolagens das relíquias. Verifique a conexão com a API."}</p>
                <sakuga-button class="sk-sm sk-accent-emerald" onclick="window.loadLuckDashboard && window.loadLuckDashboard('${gameId}')">
                    <i class="fa-solid fa-arrow-rotate-right"></i> ${isEn ? "Try Again" : "Tentar de novo"}
                </sakuga-button>
            </div>
        `;
    }
};

function renderSubstatsPillList(substatsAnalyzed, rawFallbackStr) {
    if (substatsAnalyzed && substatsAnalyzed.length > 0) {
        return `
            <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px;">
                ${substatsAnalyzed.map(sub => `
                    <div style="background: #14161A; border: 1px solid #2B303B; border-left: 2px solid ${sub.status_color}; border-radius: 0; padding: 4px 8px; font-size: 11px; display: inline-flex; align-items: center; gap: 6px; font-variant-numeric: tabular-nums;">
                        <span style="color: #F2F4F8; font-weight: 700;">${escapeHtml(sub.raw_text)}</span>
                        <span style="color: ${sub.status_color}; font-weight: 800; background: #0D0E11; padding: 2px 6px; border-radius: 0; font-size: 10px; border: 1px solid ${sub.status_color}; font-variant-numeric: tabular-nums;">
                            ${escapeHtml(window.translateLuckBadgeText(sub.status_badge))}
                        </span>
                    </div>
                `).join('')}
            </div>
        `;
    }
    return `<div style="font-size: 11px; color: #cbd5e1; margin-top: 4px;">${rawFallbackStr}</div>`;
}


window.RELIC_NAME_EN_MAP = {
    "Afiação que Cessou na Criação Maravilhosa": "Finale of the Deep Galleries",
    "Canção da Vida": "Song of Days Past",
    "Cálice do Estudioso Viajante": "Traveling Doctor's Medicine Pot",
    "Determinação do Caçador Verde": "Viridescent Venerer's Determination",
    "Flor Altruísta": "Ay-Khanoum's Myriad",
    "Flor de Metal Onírica": "Dreaming Steelbloom",
    "Inscrição da Flor da Brisa": "Windblume's Ode Plume",
    "Pena Caída do Pássaro Dourado": "Golden Troupe's Feather",
    "Pena Pristina dos Abençoados": "Marechaussee Hunter's Feather",
    "Pena de Flecha do Caçador Verde": "Viridescent Arrow Feather",
    "Plumas da Opulência": "Plume of Luxury",
    "Raiz da Medula do Espírito": "Root of the Spirit Medulla",
    "Rapsódia da Chuva de Icor": "Nymph's Constancy",
    "Reflexão Noturna do Mar Antigo": "Nighttime Whispers in the Harmonic Gloom",
    "Variação da Composição Dourada": "Golden Troupe's Variety",
    "Suposição do Forjador": "Forging Guess",
    "Observação do Forjador": "Forging Observation",
    "Ambição do Forjador": "Forging Ambition",
    "Contagem do Forjador": "Forging Tally",
    "Magnanimidade do Forjador": "Forging Magnanimity"
};

window.translateRelicName = function(name, fallbackSlot = "") {
    if (!name || !window.isEn) return name;
    if (window.RELIC_NAME_EN_MAP[name]) return window.RELIC_NAME_EN_MAP[name];
    for (const [pt, en] of Object.entries(window.RELIC_NAME_EN_MAP)) {
        if (name.includes(pt)) return en;
    }
    // Fallback if Portuguese accents remain
    if (/[áéíóúâêîôûãõç]/i.test(name)) {
        return fallbackSlot ? `${fallbackSlot}` : "Equipped Artifact";
    }
    return name;
};

window.translateLuckBadgeText = function(badge) {
    if (!badge || !window.isEn) return badge;
    return badge
        .replace("Deus do RNG", "RNG God")
        .replace("Abençoado pelo RNG", "Blessed by RNG")
        .replace("Abençoado", "Blessed")
        .replace("Sortudo", "Lucky")
        .replace("Boa Peça", "Good Piece")
        .replace("Mediana", "Average")
        .replace("Azarado", "Unlucky")
        .replace("Amaldiçoada pela HoYoverse", "Cursed by HoYoverse")
        .replace("Amaldiçoado", "Cursed")
        .replace("Ótimo", "Great")
        .replace("Perfeito", "Perfect")
        .replace("Útil", "Useful")
        .replace("Desperdício", "Wasted")
        .replace("Lixo", "Trash");
};

window.translateSlotText = function(slot) {
    if (!slot || !window.isEn) return slot;
    return slot
        .replace("Flor da Vida", "Flower of Life")
        .replace("Pluma da Morte", "Plume of Death")
        .replace("Ampulheta", "Sands of Eon")
        .replace("Cálice", "Goblet")
        .replace("Tiara", "Circlet of Logos")
        .replace("Cabeça", "Head")
        .replace("Mãos", "Hands")
        .replace("Corpo", "Body")
        .replace("Botas", "Boots")
        .replace("Esfera Plana", "Planar Sphere")
        .replace("Corda de Ligação", "Link Rope")
        .replace("Disco Slot", "Disc Slot");
};

window.renderLuckDashboard = function(data) {
    const bodyEl = document.getElementById("tab-luck-body");
    if (!bodyEl) return;

    if (!data || data.total_relics_analyzed === 0) {
        bodyEl.innerHTML = `
            <div style="text-align: center; padding: 60px 20px;" class="overview-card">
                <i class="fa-solid fa-shield-halved" style="font-size: 40px; color: #10b981; margin-bottom: 16px;"></i>
                <h3 style="color: #f8fafc; margin-bottom: 8px;">${isEn ? "No Relics Found" : "Nenhuma Relíquia Encontrada"}</h3>
                <p style="color: #94a3b8; max-width: 520px; margin: 0 auto 20px auto; line-height: 1.5;">
                    ${isEn ? "The Luck Index analyzes the statistical efficiency of every relic roll on your characters. Sync your Roster with HoYoLAB to calculate your account luck ranking." : "O Índice de Sorte analisa a eficiência matemática das rolagens de cada relíquia equipada nos seus personagens. Sincronize seu Roster com o HoYoLAB para calcular o ranking de sorte da sua conta."}
                </p>
                <sakuga-button class="sk-sm sk-accent-emerald" onclick="document.querySelector('.sync-game-btn[data-game=\\'${data?.game_id || 'genshin'}\\']')?.click() || (window.syncRoster && window.syncRoster('${data?.game_id || 'genshin'}'))">
                    <i class="fa-solid fa-arrows-rotate"></i> ${isEn ? "Sync Relics Now" : "Sincronizar Relíquias da Conta"}
                </sakuga-button>
            </div>
        `;
        return;
    }

    const god = data.god_roll;
    const cursed = data.cursed_roll;
    const luckGameId = String(data.game_id || "genshin").toLowerCase();
    const luckResourceIcons = typeof window.renderResourceIcon === "function"
        ? `<span class="luck-resource-strip">${window.renderResourceIcon(luckGameId, "energy", { size: 18, title: isEn ? "Energy" : "Energia" })}${window.renderResourceIcon(luckGameId, "currency", { size: 18, title: isEn ? "Gacha Currency" : "Moeda" })}${window.renderResourceIcon(luckGameId, "ticket", { size: 18, title: isEn ? "Summon Pass" : "Passe" })}</span>`
        : `<i class="fa-solid fa-clover" style="color: #10b981;"></i>`;

    let html = `
        <!-- PÔSTER SPLIT-SCREEN 50/50: GOD ROLL // CURSED ROLL -->
        <section class="rpg-split-poster luck-split-poster">
            <!-- METADE ESQUERDA: GOD ROLL #1 -->
            <div class="rpg-split-half is-left luck-overview-card god-roll-card">
                <span class="rpg-split-wm" aria-hidden="true">${god ? `${god.luck_score}%` : '--'}</span>
                <div class="luck-poster-head">
                    <span class="rpg-stamp is-gold-solid"><span><i class="fa-solid fa-crown"></i> ${isEn ? "GOD ROLL #1" : "GOD ROLL #1"}</span></span>
                    ${god ? `<span class="rpg-stamp is-green"><span>RV ${god.total_rv}</span></span>` : ''}
                </div>
                ${god ? `
                <div class="luck-poster-piece">
                    <img src="${escapeHtml(god.character_icon || '/assets/logo.png')}" class="luck-poster-char-img is-gold" width="56" height="56" loading="lazy" decoding="async" alt="${escapeHtml(god.character_name)}">
                    <div class="luck-poster-piece-info">
                        <strong>${escapeHtml(god.character_name)}</strong>
                        <div class="luck-poster-relic-line">
                            ${god.relic_icon ? `<img src="${escapeHtml(god.relic_icon)}" class="luck-poster-relic-img is-gold" width="28" height="28" loading="lazy" decoding="async" alt="">` : ''}
                            <span class="rpg-stamp is-gold"><span>${escapeHtml(window.translateSlotText(god.slot_display || god.slot))}</span></span>
                            <span>${escapeHtml(window.translateRelicName(god.relic_name, window.translateSlotText(god.slot_display)))}</span>
                        </div>
                        <div class="luck-poster-mainstat">${isEn ? "Main:" : "Principal:"} <strong style="color: var(--game-accent, #38D6FF);">${escapeHtml(god.main_stat)}</strong></div>
                    </div>
                </div>
                <div class="luck-poster-subs">
                    ${renderSubstatsPillList(god.substats_analyzed, god.substats_str)}
                </div>
                <div class="luck-poster-foot">
                    <span class="luck-poster-score is-gold">${god.luck_score}%</span>
                    <span class="rpg-stamp is-green"><span>${escapeHtml(window.translateLuckBadgeText(god.luck_badge))}</span></span>
                </div>
                ` : `<div style="color:#9BA1AE;">${isEn ? "No piece found" : "Nenhuma peça encontrada"}</div>`}
            </div>

            <div class="rpg-split-slash" aria-hidden="true"></div>

            <!-- METADE DIREITA: CURSED ROLL -->
            <div class="rpg-split-half is-right luck-overview-card cursed-roll-card">
                <span class="rpg-split-wm" aria-hidden="true">${cursed ? `${cursed.luck_score}%` : '--'}</span>
                <div class="luck-poster-head">
                    <span class="rpg-stamp is-red-solid"><span><i class="fa-solid fa-skull"></i> ${isEn ? "CURSED ROLL" : "CURSED ROLL"}</span></span>
                    ${cursed ? `<span class="rpg-stamp is-red"><span>RV ${cursed.total_rv}</span></span>` : ''}
                </div>
                ${cursed ? `
                <div class="luck-poster-piece">
                    <img src="${escapeHtml(cursed.character_icon || '/assets/logo.png')}" class="luck-poster-char-img is-red" width="56" height="56" loading="lazy" decoding="async" alt="${escapeHtml(cursed.character_name)}">
                    <div class="luck-poster-piece-info">
                        <strong>${escapeHtml(cursed.character_name)}</strong>
                        <div class="luck-poster-relic-line">
                            ${cursed.relic_icon ? `<img src="${escapeHtml(cursed.relic_icon)}" class="luck-poster-relic-img is-red" width="28" height="28" loading="lazy" decoding="async" alt="">` : ''}
                            <span class="rpg-stamp is-red"><span>${escapeHtml(window.translateSlotText(cursed.slot_display || cursed.slot))}</span></span>
                            <span>${escapeHtml(window.translateRelicName(cursed.relic_name, window.translateSlotText(cursed.slot_display)))}</span>
                        </div>
                        <div class="luck-poster-mainstat">${isEn ? "Main:" : "Principal:"} <strong style="color: #F87171;">${escapeHtml(cursed.main_stat)}</strong></div>
                    </div>
                </div>
                <div class="luck-poster-subs">
                    ${renderSubstatsPillList(cursed.substats_analyzed, cursed.substats_str)}
                </div>
                <div class="luck-poster-foot">
                    <span class="luck-poster-score is-red">${cursed.luck_score}%</span>
                    <span class="rpg-stamp is-red"><span>${escapeHtml(window.translateLuckBadgeText(cursed.luck_badge))}</span></span>
                </div>
                ` : `<div style="color:#9BA1AE;">${isEn ? "No piece found" : "Nenhuma peça encontrada"}</div>`}
            </div>
        </section>

        <!-- STRIP DE TELEMETRIA GLOBAL DA CONTA -->
        <div class="luck-telemetry-strip">
            <div class="rpg-telemetry-cell is-green">
                <span class="rpg-telemetry-lbl">${isEn ? "Account Luck Score" : "Sorte Geral da Conta"}</span>
                <div class="luck-telemetry-val-row">
                    <span class="luck-gauge-value" id="luck-gauge-overall-val">${data.overall_account_luck}%</span>
                    ${luckResourceIcons}
                </div>
                <span class="rpg-telemetry-sub">${escapeHtml(window.translateLuckBadgeText(data.luck_title))} · ${escapeHtml(window.translateLuckBadgeText(data.luck_badge))}</span>
            </div>
            <div class="rpg-telemetry-cell is-accent">
                <span class="rpg-telemetry-lbl">${isEn ? "Relics Analyzed" : "Peças Analisadas"}</span>
                <span class="rpg-telemetry-val" style="font-size: 26px;">${data.total_relics_analyzed}</span>
                <span class="rpg-telemetry-sub">${(data.character_breakdown || []).length} ${isEn ? "characters" : "personagens"}</span>
            </div>
            ${data.luckiest_character ? `
            <div class="rpg-telemetry-cell is-gold luck-char-mini-cell">
                <img src="${escapeHtml(data.luckiest_character.character_icon || '/assets/logo.png')}" width="42" height="42" loading="lazy" decoding="async" style="width:42px;height:42px;border-radius:0;border:2px solid #22C55E;object-fit:cover;background:#0D0E11;" alt="${escapeHtml(data.luckiest_character.character_name)}">
                <div>
                    <span class="rpg-telemetry-lbl">${isEn ? "Luckiest Character" : "Mais Sortudo"}</span>
                    <strong class="rpg-telemetry-val" style="font-size:14px;">${escapeHtml(data.luckiest_character.character_name)}</strong>
                    <span class="rpg-telemetry-sub" style="color:#4ADE80;">${data.luckiest_character.avg_luck}% (${data.luckiest_character.relic_count})</span>
                </div>
            </div>
            ` : ''}
            ${data.cursed_character ? `
            <div class="rpg-telemetry-cell is-red luck-char-mini-cell">
                <img src="${escapeHtml(data.cursed_character.character_icon || '/assets/logo.png')}" width="42" height="42" loading="lazy" decoding="async" style="width:42px;height:42px;border-radius:0;border:2px solid #EF4444;object-fit:cover;background:#0D0E11;" alt="${escapeHtml(data.cursed_character.character_name)}">
                <div>
                    <span class="rpg-telemetry-lbl">${isEn ? "Most Cursed" : "Mais Azarado"}</span>
                    <strong class="rpg-telemetry-val" style="font-size:14px;">${escapeHtml(data.cursed_character.character_name)}</strong>
                    <span class="rpg-telemetry-sub" style="color:#F87171;">${data.cursed_character.avg_luck}% (${data.cursed_character.relic_count})</span>
                </div>
            </div>
            ` : ''}
        </div>

        <!-- LISTA DE SORTE POR PERSONAGEM -->
        <div class="overview-card" style="margin-bottom: 18px;">
            <h3 style="margin: 0 0 14px 0; font-size: 14px; text-transform: uppercase; letter-spacing: 0.06em; color: #F2F4F8; display: flex; align-items: center; gap: 8px;">
                <i class="fa-solid fa-users-gear" style="color: var(--game-accent);"></i> ${isEn ? "Roster Character Luck Ranking" : "Ranking de Sorte dos Personagens do Roster"}
            </h3>
            <div style="display: flex; flex-direction: column; gap: 8px;">
                ${(data.character_breakdown || []).map(c => {
                    const luckClass = c.avg_luck >= 75 ? 'high' : (c.avg_luck >= 50 ? 'mid' : 'low');
                    const color = c.avg_luck >= 75 ? '#34d399' : (c.avg_luck >= 50 ? '#fbbf24' : '#f87171');
                    return `
                    <div class="luck-char-row" style="border-radius: 0;">
                        <img src="${escapeHtml(c.character_icon || '/assets/logo.png')}" width="40" height="40" loading="lazy" decoding="async" style="width: 40px; height: 40px; border-radius: 0; object-fit: cover; border: 2px solid ${color}; background: #0D0E11;" alt="${escapeHtml(c.character_name)}">
                        <div style="flex: 1;">
                            <div style="display: flex; justify-content: space-between; margin-bottom: 4px; font-variant-numeric: tabular-nums;">
                                <span style="font-weight: 700; color: #F2F4F8; font-size: 13.5px;">${escapeHtml(c.character_name)} <small style="color: #9BA1AE; font-weight: normal;">(${isEn ? "Lv." : "Nv."} ${c.level} · ${escapeHtml(c.rank_str)})</small></span>
                                <strong style="color: ${color}; font-size: 14px;">${c.avg_luck}%</strong>
                            </div>
                            <div class="luck-bar-bg">
                                <div class="luck-bar-fill ${luckClass}" style="width: ${c.avg_luck}%;"></div>
                            </div>
                        </div>
                    </div>
                    `;
                }).join('')}
            </div>
        </div>

        <!-- TABELA DAS MELHORES RELÍQUIAS DO INVENTÁRIO -->
        <div class="overview-card">
            <h3 style="margin: 0 0 14px 0; font-size: 14px; text-transform: uppercase; letter-spacing: 0.06em; color: #F2F4F8; display: flex; align-items: center; gap: 8px;">
                <i class="fa-solid fa-gem" style="color: #F5B82E;"></i> ${isEn ? "Top Luckiest Inventory Relics (Roll Value)" : "Top Relíquias mais Sortudas do Inventário (Roll Value)"}
            </h3>
            <div style="display: flex; flex-direction: column; gap: 8px;">
                ${(data.all_relics || []).map((r, idx) => `
                <div class="rpg-op-row ${idx < 3 ? 'is-gold' : 'is-cyan'}">
                    <div class="luck-rank-num ${idx < 3 ? 'is-top' : ''}">#${idx + 1}</div>
                    <img src="${escapeHtml(r.character_icon || '/assets/logo.png')}" width="42" height="42" loading="lazy" decoding="async" style="width: 42px; height: 42px; border-radius: 0; border: 1px solid #2B303B; object-fit: cover; flex-shrink: 0; background: #0D0E11;" alt="${escapeHtml(r.character_name)}">
                    <div class="op-relic-body">
                        <div class="op-relic-head">
                            <div class="op-relic-title">
                                ${r.relic_icon ? `<img src="${escapeHtml(r.relic_icon)}" width="26" height="26" loading="lazy" decoding="async" style="width: 26px; height: 26px; object-fit: contain; background: #0D0E11; border-radius: 0; border: 1px solid rgba(245, 184, 46, 0.35); padding: 2px;" alt="">` : ''}
                                <span class="rpg-stamp is-gold"><span>${escapeHtml(window.translateSlotText(r.slot_display || r.slot))}</span></span>
                                <strong>${escapeHtml(window.translateRelicName(r.relic_name, window.translateSlotText(r.slot_display)))}</strong>
                                <span class="op-relic-slot">(${escapeHtml(r.character_name)})</span>
                            </div>
                        </div>
                        ${renderSubstatsPillList(r.substats_analyzed, r.substats_str)}
                    </div>
                    <div class="op-verdict-col">
                        <span class="luck-poster-score" style="font-size: 18px; color: ${r.luck_score >= 75 ? '#4ADE80' : '#F5B82E'};">${r.luck_score}%</span>
                        <span class="rpg-stamp is-muted"><span>${escapeHtml(window.translateLuckBadgeText(r.luck_badge))}</span></span>
                    </div>
                </div>
                `).join('')}
            </div>
        </div>
    `;

    bodyEl.innerHTML = html;
    window.UiMotion?.applyStagger?.(bodyEl, ".luck-char-row", 12);
    const luckValEl = document.getElementById("luck-gauge-overall-val");
    const luckNum = Number(data.overall_account_luck);
    if (luckValEl && window.UiMotion?.animateCountUp && Number.isFinite(luckNum)) {
        const dec = Number.isInteger(luckNum) ? 0 : 1;
        window.UiMotion.animateCountUp(luckValEl, luckNum, { duration: 240, decimals: dec, suffix: "%" });
    }
};

// ==========================================================================
// MOTOR DE ANIMAÇÃO INTERATIVA E SINTETIZADOR DE WISH / GACHA
// ==========================================================================

let wishAudioCtx = null;
let wishAnimId = null;
let wishAnimRunning = false;
let wishAnimTimeout = null;

// 1. Sintetizador de Áudio da Web Audio API
function playWishSound(type, rarity) {
    try {
        if (!wishAudioCtx) {
            wishAudioCtx = new (window.AudioContext || window.webkitAudioContext)();
        }
        if (wishAudioCtx.state === 'suspended') {
            wishAudioCtx.resume();
        }

        const now = wishAudioCtx.currentTime;
        if (type === 'launch') {
            const osc = wishAudioCtx.createOscillator();
            const gain = wishAudioCtx.createGain();
            osc.connect(gain);
            gain.connect(wishAudioCtx.destination);
            osc.type = 'sine';
            osc.frequency.setValueAtTime(150, now);
            osc.frequency.exponentialRampToValueAtTime(800, now + 1.2);
            gain.gain.setValueAtTime(0.05, now);
            gain.gain.linearRampToValueAtTime(0.2, now + 0.8);
            gain.gain.exponentialRampToValueAtTime(0.001, now + 1.5);
            osc.start(now);
            osc.stop(now + 1.5);
        } else if (type === 'reveal') {
            const freqMap = {
                5: [523.25, 659.25, 783.99, 1046.50],
                4: [440.00, 554.37, 659.25],
                3: [329.63, 392.00]
            };
            const freqs = freqMap[rarity] || freqMap[3];
            
            freqs.forEach((f, idx) => {
                const subOsc = wishAudioCtx.createOscillator();
                const subGain = wishAudioCtx.createGain();
                subOsc.type = rarity === 5 ? 'triangle' : 'sine';
                subOsc.frequency.setValueAtTime(f, now + idx * 0.08);
                subGain.connect(wishAudioCtx.destination);
                subOsc.connect(subGain);

                subGain.gain.setValueAtTime(0.01, now + idx * 0.08);
                subGain.gain.linearRampToValueAtTime(rarity === 5 ? 0.25 : 0.15, now + idx * 0.08 + 0.1);
                subGain.gain.exponentialRampToValueAtTime(0.001, now + idx * 0.08 + 1.8);

                subOsc.start(now + idx * 0.08);
                subOsc.stop(now + idx * 0.08 + 1.8);
            });
        }
    } catch (e) {
        console.warn("[Wish Sound] AudioContext não disponível:", e);
    }
}

// Helper para gerar URL de Splash Art / Card do Personagem via Proxy
function getWishCharacterSplash(gameId, charName) {
    if (!charName) return "/assets/logo.png";
    let clean = charName.replace(/\s*\(.*?\)/g, '').trim();
    
    let slug = clean.toLowerCase()
        .normalize("NFD").replace(/[\u0300-\u036f]/g, "")
        .replace(/[^a-z0-9]+/g, "-")
        .replace(/^-+|-+$/g, "");
        
    const slugFixes = {
        "yumemizuki-mizuki": "mizuki",
        "yumemizukimizuki": "mizuki",
        "mizuki": "mizuki",
        "dan-heng-imbibitor-lunae": "imbibitor-lunae",
        "march-7th": "march-7th",
        "trailblazer": "trailblazer-physical",
        "nekoma": "nekomata",
        "nekomata": "nekomata",
        "soldier-11": "soldier-11",
        "soldier11": "soldier-11",
        "lycaon": "von-lycaon",
        "von-lycaon": "von-lycaon"
    };
    if (slugFixes[slug]) slug = slugFixes[slug];
    if (slug.startsWith("aeon-")) slug = slug.replace(/^aeon-/, "");

    if (gameId === "genshin") {
        return `/api/proxy_image?url=${encodeURIComponent('https://cdn.prydwen.gg/images/genshin-impact/characters/' + slug + '_card.webp')}`;
    } else if (gameId === "hsr") {
        return `/api/proxy_image?url=${encodeURIComponent('https://cdn.prydwen.gg/images/star-rail/characters/' + slug + '_card.webp')}`;
    } else if (gameId === "zzz") {
        return `/api/proxy_image?url=${encodeURIComponent('https://cdn.prydwen.gg/images/zenless-zone-zero/characters/' + slug + '_full.webp')}`;
    }
    return "/assets/logo.png";
}

// 2. Lógica do Sorteio Individual com Soft Pity e 50/50 Real
function rollSingleWishItem(gameId, pity, isGuaranteed, targetCharName) {
    pity = parseInt(pity) || 0;
    pity += 1;

    let base5StarChance = 0.006;
    if (pity >= 74) {
        base5StarChance += (pity - 73) * 0.06;
    }
    base5StarChance = Math.min(1.0, base5StarChance);

    const rand5Star = Math.random();
    if (rand5Star <= base5StarChance) {
        let won5050 = true;

    let cleanTarget = (targetCharName || (isEn ? "Limited 5★ Character" : "Personagem 5★ Limitado")).replace(/\s*\(.*?\)/g, '').trim();
        let charName = cleanTarget;

        if (!isGuaranteed && Math.random() > 0.5) {
            won5050 = false;
            const standards = {
                genshin: ["Jean", "Keqing", "Qiqi", "Dehya", "Diluc", "Mona", "Tighnari", "Yumemizuki Mizuki"],
                hsr: ["Himeko", "Welt", "Bronya", "Gepard", "Clara", "Yanqing", "Bailu"],
                zzz: ["Nekomata", "Lycaon", "Soldier 11", "Koleda", "Grace", "Rina"]
            };
            const stdList = standards[gameId] || standards.genshin;
            charName = stdList[Math.floor(Math.random() * stdList.length)];
        } else {
            charName = cleanTarget;
        }

        return {
            rarity: 5,
            name: charName,
            pitySpent: pity,
            won5050: won5050,
            isGuaranteedNext: !won5050,
            newPity: 0,
            splashArt: getWishCharacterSplash(gameId, charName)
        };
    }

    const rand4Star = Math.random();
    if (rand4Star <= 0.051 || pity % 10 === 0) {
        const pool4Star = {
            genshin: [
                "Bennett", "Xingqiu", "Xiangling", "Fischl", "Sucrose", "Noelle", "Barbara", "Razor", 
                "Beidou", "Ningguang", "Chongyun", "Diona", "Xinyan", "Rosaria", "Yanfei", "Sayu", 
                "Kujou Sara", "Thoma", "Gorou", "Yunjin", "Kuki Shinobu", "Heizou", "Collei", "Dori", 
                "Candace", "Layla", "Faruzan", "Yaoyao", "Mika", "Kaveh", "Kirara", "Freminet", 
                "Charlotte", "Chevreuse", "Gaming", "Sethos", "Kachina", "Ororun", "Lanyan"
            ],
            hsr: [
                "March 7th", "Dan Heng", "Arlan", "Asta", "Herta", "Serval", "Natasha", "Pela", 
                "Sampo", "Hook", "Qingque", "Tingyun", "Sushang", "Yukong", "Luka", "Lynx", 
                "Guinaifen", "Hanya", "Xueyi", "Misha", "Gallagher", "Moze"
            ],
            zzz: [
                "Anby", "Billy", "Nicole", "Corin", "Anton", "Ben", "Soukaku", "Seth", "Lucy", "Piper", "Pulchra"
            ]
        };
        const list4 = pool4Star[gameId] || pool4Star.genshin;
        const char4Name = list4[Math.floor(Math.random() * list4.length)];

        return {
            rarity: 4,
            name: char4Name,
            pitySpent: pity,
            won5050: true,
            isGuaranteedNext: isGuaranteed,
            newPity: pity,
            splashArt: getWishCharacterSplash(gameId, char4Name)
        };
    }

    return {
        rarity: 3,
        name: isEn ? "3★ Weapon (Wanderlust)" : "Arma 3★ (Mochileiro)",
        pitySpent: pity,
        won5050: true,
        isGuaranteedNext: isGuaranteed,
        newPity: pity,
        splashArt: "/assets/logo.png"
    };
}

// 3. Controlador da Animação Pure CSS FX por Jogo (Genshin Meteoro, HSR Warp, ZZZ Signal Glitch)
function animateWishCSS(gameId, maxRarity, onComplete) {
    if (window.wishAnimTimeout) {
        clearTimeout(window.wishAnimTimeout);
        window.wishAnimTimeout = null;
    }

    const modal = document.getElementById("wish-animation-modal");
    const revealContainer = document.getElementById("wish-reveal-container");

    const fxGenshin = document.getElementById("wish-fx-genshin");
    const fxHsr = document.getElementById("wish-fx-hsr");
    const fxZzz = document.getElementById("wish-fx-zzz");

    if (modal) {
        modal.style.display = "flex";
        modal.style.opacity = "1";
        modal.style.visibility = "visible";
        modal.style.zIndex = "var(--z-wish)";
    }

    if (revealContainer) revealContainer.style.display = "none";

    if (fxGenshin) fxGenshin.style.display = "none";
    if (fxHsr) fxHsr.style.display = "none";
    if (fxZzz) fxZzz.style.display = "none";

    const rarityClass = maxRarity === 5 ? "gold" : (maxRarity === 4 ? "purple" : "blue");

    if (gameId === "genshin") {
        if (fxGenshin) fxGenshin.style.display = "block";
        const meteor = document.getElementById("wish-fx-meteor");
        const shockwave = document.getElementById("wish-fx-shockwave");
        if (meteor && shockwave) {
            meteor.className = "wish-fx-meteor";
            shockwave.className = "wish-fx-shockwave";
            void meteor.offsetWidth;
            meteor.className = `wish-fx-meteor animating ${rarityClass}`;
            shockwave.className = `wish-fx-shockwave animating ${rarityClass}`;
        }
    } else if (gameId === "hsr") {
        if (fxHsr) fxHsr.style.display = "block";
        const warpStar = document.getElementById("hsr-warp-star");
        if (warpStar) {
            warpStar.className = "hsr-warp-star-trail";
            void warpStar.offsetWidth;
            warpStar.className = `hsr-warp-star-trail animating ${rarityClass}`;
        }
    } else {
        if (fxZzz) fxZzz.style.display = "block";
        const signalBox = document.getElementById("zzz-signal-box");
        if (signalBox) {
            signalBox.className = "zzz-signal-box";
            void signalBox.offsetWidth;
            signalBox.className = `zzz-signal-box animating ${rarityClass}`;
        }
    }

    try { playWishSound('launch', maxRarity); } catch (e) {}

    window.wishAnimTimeout = setTimeout(() => {
        if (fxGenshin) fxGenshin.style.display = "none";
        if (fxHsr) fxHsr.style.display = "none";
        if (fxZzz) fxZzz.style.display = "none";

        if (onComplete) onComplete();
    }, 1200);
}

let wishCurrentResults = [];
window.wishCurrentIndex = 0;
let wishIsMultiPull = false;
let wishGameId = "genshin";

// 4. Controlador Principal da Animação do Wish
window.startWishAnimation = function(pullsCount = 1) {
    try {
        const activePill = document.querySelector("#gacha-game-pills .gacha-game-pill.active");
        const gameIdHidden = document.getElementById("tab-gacha-game-select")?.value;
        wishGameId = (activePill ? activePill.dataset.game : (gameIdHidden || "genshin")).toLowerCase();

        const pityInput = document.getElementById("tab-gacha-pity");
        const guatSelect = document.getElementById("tab-gacha-guaranteed");
        const charSelect = document.getElementById("tab-gacha-char-select");

        const currentPity = parseInt(pityInput?.value || 35);
        const isGuaranteed = guatSelect?.value === "true";

    let selectedCharName = isEn ? "Limited 5★ Character" : "Personagem 5★ Limitado";
        if (charSelect && charSelect.selectedIndex >= 0 && charSelect.options[charSelect.selectedIndex]) {
            selectedCharName = charSelect.options[charSelect.selectedIndex].text;
        }

        wishCurrentResults = [];
        let curPity = currentPity;
        let curGuat = isGuaranteed;

        for (let i = 0; i < pullsCount; i++) {
            const item = rollSingleWishItem(wishGameId, curPity, curGuat, selectedCharName);
            wishCurrentResults.push(item);
            curPity = item.newPity;
            curGuat = item.isGuaranteedNext;
        }

        if (pityInput) pityInput.value = curPity;
        if (guatSelect) guatSelect.value = curGuat ? "true" : "false";

        window.wishCurrentIndex = 0;
        wishIsMultiPull = pullsCount > 1;
        const maxRarity = Math.max(...wishCurrentResults.map(r => r.rarity));

        animateWishCSS(wishGameId, maxRarity, () => {
            showWishItemAtIndex(0);
        });
    } catch (err) {
        console.error("[Wish Animation Error]", err);
    }
};

// 5. Exibe Item Individual por Índice (Sequência Item por Item)
window.showWishItemAtIndex = function(index) {
    if (index >= wishCurrentResults.length) {
        showWishSummaryGrid();
        return;
    }

    window.wishCurrentIndex = index;
    const item = wishCurrentResults[index];
    const maxRarity = item.rarity;

    const revealContainer = document.getElementById("wish-reveal-container");
    const summaryContainer = document.getElementById("wish-summary-container");

    if (summaryContainer) summaryContainer.style.display = "none";

    if (revealContainer) {
        revealContainer.style.display = "flex";
        revealContainer.style.animation = 'none';
        void revealContainer.offsetWidth;
        revealContainer.style.animation = 'wishCardPop 0.4s cubic-bezier(0.175, 0.885, 0.32, 1.275) forwards';
    }

    try { playWishSound('reveal', maxRarity); } catch (e) {}

    const glow = document.getElementById("wish-card-glow");
    if (glow) {
        if (maxRarity === 5) {
            glow.style.background = "radial-gradient(circle, #f59e0b 0%, #fbbf24 45%, rgba(245, 158, 11, 0) 75%)";
        } else if (maxRarity === 4) {
            glow.style.background = "radial-gradient(circle, #a855f7 0%, #c084fc 45%, rgba(168, 85, 247, 0) 75%)";
        } else {
            glow.style.background = "radial-gradient(circle, #0284c7 0%, #38bdf8 45%, rgba(56, 189, 248, 0) 75%)";
        }
    }

    const gameBadge = document.getElementById("wish-card-game-badge");
    if (gameBadge) {
        const titles = { genshin: "Genshin Impact", hsr: "Honkai: Star Rail", zzz: "Zenless Zone Zero" };
        gameBadge.innerText = titles[wishGameId] || "Gacha Wish";
        if (maxRarity === 5) {
            gameBadge.style.color = "#fbbf24";
            gameBadge.style.borderColor = "rgba(245, 158, 11, 0.4)";
            gameBadge.style.background = "rgba(245, 158, 11, 0.2)";
        } else if (maxRarity === 4) {
            gameBadge.style.color = "#c084fc";
            gameBadge.style.borderColor = "rgba(168, 85, 247, 0.4)";
            gameBadge.style.background = "rgba(168, 85, 247, 0.2)";
        } else {
            gameBadge.style.color = "#38bdf8";
            gameBadge.style.borderColor = "rgba(56, 189, 248, 0.4)";
            gameBadge.style.background = "rgba(56, 189, 248, 0.2)";
        }
    }

    const cardArt = document.getElementById("wish-card-art");
    if (cardArt) {
        if (item.rarity >= 4) {
            cardArt.src = item.splashArt || getWishCharacterSplash(wishGameId, item.name);
        } else {
            cardArt.src = "/assets/logo.png";
        }
    }

    const cardName = document.getElementById("wish-card-name");
    if (cardName) cardName.innerText = item.name;

    const cardStars = document.getElementById("wish-card-stars");
    if (cardStars) {
        cardStars.innerText = "★".repeat(item.rarity);
        cardStars.style.color = maxRarity === 5 ? "#fbbf24" : (maxRarity === 4 ? "#c084fc" : "#38bdf8");
    }

    const cardBadge = document.getElementById("wish-card-status-badge");
    if (cardBadge) {
        if (maxRarity === 5) {
            cardBadge.style.color = "#34d399";
            cardBadge.style.borderColor = "rgba(52, 211, 153, 0.35)";
            cardBadge.style.background = "rgba(52, 211, 153, 0.15)";
            cardBadge.innerHTML = `<i class="fa-solid fa-trophy" style="color: #fbbf24;"></i> ${item.won5050 ? '5★ LIMITADO ADQUIRIDO!' : '5★ MOCHILEIRO (Perdeu 50/50)'}`;
        } else if (maxRarity === 4) {
            cardBadge.style.color = "#c084fc";
            cardBadge.style.borderColor = "rgba(168, 85, 247, 0.35)";
            cardBadge.style.background = "rgba(168, 85, 247, 0.15)";

        cardBadge.innerHTML = isEn ? `<i class="fa-solid fa-sparkles" style="color: #c084fc;"></i> 4★ CHARACTER ACQUIRED!` : `<i class="fa-solid fa-sparkles" style="color: #c084fc;"></i> PERSONAGEM 4★ ADQUIRIDO!`;
        } else {
            cardBadge.style.color = "#38bdf8";
            cardBadge.style.borderColor = "rgba(56, 189, 248, 0.35)";
            cardBadge.style.background = "rgba(56, 189, 248, 0.15)";
            cardBadge.innerHTML = `<i class="fa-solid fa-shield" style="color: #38bdf8;"></i> Item 3★ Adquirido`;
        }
    }

    const cardPity = document.getElementById("wish-card-pity-text");
    if (cardPity) {
        if (wishIsMultiPull) {
            cardPity.innerText = `Item ${index + 1} de ${wishCurrentResults.length} • Tiro nº ${item.pitySpent}`;
        } else {
            cardPity.innerText = `Tiro nº ${item.pitySpent} • ${item.pitySpent >= 74 ? 'Soft Pity Ativo' : 'Pity Normal'}`;
        }
    }

    const nextBtn = document.getElementById("wish-next-item-btn");
    const normalActions = document.getElementById("wish-single-actions-bar");

    if (wishIsMultiPull && wishCurrentResults.length > 1) {
        if (nextBtn) nextBtn.style.display = "flex";
        if (normalActions) normalActions.style.display = "none";
        
        const nextBtnLabel = document.getElementById("wish-next-btn-label");
        if (nextBtnLabel) {

    nextBtnLabel.innerText = index === wishCurrentResults.length - 1 ? (isEn ? "View 10-Pull Summary ➔" : "Ver Resumo dos 10 Tiros ➔") : (isEn ? `Next Item (${index + 1}/${wishCurrentResults.length}) ➔` : `Próximo Item (${index + 1}/${wishCurrentResults.length}) ➔`);
        }
    } else {
        if (nextBtn) nextBtn.style.display = "none";
        if (normalActions) normalActions.style.display = "flex";
    }
};

// 6. Exibe a Tela de Resumo Final dos 10 Tiros (Lado a Lado)
window.showWishSummaryGrid = function() {
    const revealContainer = document.getElementById("wish-reveal-container");
    const summaryContainer = document.getElementById("wish-summary-container");
    const gridBox = document.getElementById("wish-summary-grid-box");

    if (revealContainer) revealContainer.style.display = "none";
    if (summaryContainer) {
        summaryContainer.style.display = "flex";
        summaryContainer.style.animation = 'none';
        void summaryContainer.offsetWidth;
        summaryContainer.style.animation = 'wishCardPop 0.4s ease-out forwards';
    }

    if (gridBox) {
        gridBox.innerHTML = wishCurrentResults.map((r, idx) => {
            const borderCol = r.rarity === 5 ? '#fbbf24' : (r.rarity === 4 ? '#a855f7' : '#38bdf8');
            const bgGradient = r.rarity === 5 
                ? 'linear-gradient(180deg, rgba(251, 191, 36, 0.3) 0%, rgba(15, 23, 42, 0.95) 100%)' 
                : (r.rarity === 4 
                    ? 'linear-gradient(180deg, rgba(168, 85, 247, 0.3) 0%, rgba(15, 23, 42, 0.95) 100%)' 
                    : 'linear-gradient(180deg, rgba(56, 189, 248, 0.2) 0%, rgba(15, 23, 42, 0.95) 100%)');

            const artUrl = r.rarity >= 4 ? (r.splashArt || getWishCharacterSplash(wishGameId, r.name)) : '/assets/logo.png';

            return `
                <div style="position: relative; background: ${bgGradient}; border: 2px solid ${borderCol}; border-radius: 16px; padding: 14px 8px; display: flex; flex-direction: column; align-items: center; justify-content: space-between; text-align: center; box-shadow: 0 8px 20px rgba(0,0,0,0.6); transition: transform 0.2s;">
                    <div style="width: 72px; height: 92px; border-radius: 10px; overflow: hidden; margin-bottom: 8px; border: 1px solid rgba(255,255,255,0.2);">
                        <img src="${escapeHtml(artUrl)}" width="72" height="92" loading="lazy" decoding="async" style="width: 100%; height: 100%; object-fit: cover;" onerror="this.src='/assets/logo.png'">
                    </div>
                    <span style="font-size: 11px; font-weight: 800; color: #ffffff; line-height: 1.2; margin-bottom: 4px; max-width: 95px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">${escapeHtml(r.name)}</span>
                    <div style="font-size: 12px; color: ${borderCol}; font-weight: bold;">${'★'.repeat(r.rarity)}</div>
                </div>
            `;
        }).join('');
    }
};

window.skipWishAnimation = function() {
    if (window.wishAnimTimeout) {
        clearTimeout(window.wishAnimTimeout);
        window.wishAnimTimeout = null;
    }

    const fxGenshin = document.getElementById("wish-fx-genshin");
    const fxHsr = document.getElementById("wish-fx-hsr");
    const fxZzz = document.getElementById("wish-fx-zzz");
    if (fxGenshin) fxGenshin.style.display = "none";
    if (fxHsr) fxHsr.style.display = "none";
    if (fxZzz) fxZzz.style.display = "none";

    if (wishIsMultiPull && wishCurrentResults.length > 1) {
        showWishSummaryGrid();
    } else {
        showWishItemAtIndex(0);
    }
};

window.closeWishModal = function() {
    if (window.wishAnimTimeout) {
        clearTimeout(window.wishAnimTimeout);
        window.wishAnimTimeout = null;
    }
    const modal = document.getElementById("wish-animation-modal");
    if (modal) modal.style.display = "none";
};

/* ==========================================================================
   ROAST MY ACCOUNT FUNCTIONALITY (HERTA & NOUS IA)
   ========================================================================== */
window.lastRoastMarkdown = "";

window.openRoastModal = async function(gameId) {
    const auditTabs = document.getElementById("audit-game-tabs");
    const activeTabBtn = document.querySelector(".tab-audit-game-btn.active");
    const selectedGame = gameId || auditTabs?.value || (activeTabBtn ? activeTabBtn.dataset.game : null) || window.currentAuditGameId || "hsr";
    
    const modal = document.getElementById("modal-roast");
    const bodyEl = document.getElementById("roast-content-body");
    
    if (!modal || !bodyEl) return;
    
    modal.style.display = "flex";
    window.lastRoastMarkdown = "";
    
    bodyEl.innerHTML = `
        <div class="roast-loading-box">
            <div class="roast-flame-spinner">
                <i class="fa-solid fa-fire-flame-curved"></i>
            </div>
            <h3 style="color: #ff4b2b; margin: 0; font-size: 18px;">Consultando a Herta e o Aeon Nous...</h3>
            <p style="color: #94a3b8; font-size: 13px; margin: 0;">Analisando suas relíquias lixo e rindo dos seus atributos flat...</p>
        </div>
    `;
    
    try {
        const res = await fetch(`/api/roast/${selectedGame}`);
        if (!res.ok) {

    bodyEl.innerHTML = `<p style="color: var(--color-danger); padding: 20px;">${isEn ? `HTTP request failed: Status ${escapeHtml(res.status)}` : `Falha na requisição HTTP: Status ${escapeHtml(res.status)}`}</p>`;
            return;
        }
        
        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let rawText = "";
        let buffer = "";
        let isFirstToken = true;
        
        while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            
            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split("\n");
            buffer = lines.pop();
            
            for (const line of lines) {
                if (line.startsWith("data: ")) {
                    try {
                        const parsed = JSON.parse(line.substring(6));
                        if (parsed.token) {
                            if (isFirstToken) {
                                bodyEl.innerHTML = "";
                                isFirstToken = false;
                            }
                            rawText += parsed.token;
                            window.lastRoastMarkdown = rawText;
                            bodyEl.innerHTML = renderMarkdown(rawText);
                            bodyEl.scrollTop = bodyEl.scrollHeight;
                        } else if (parsed.error) {
                            if (isFirstToken) bodyEl.innerHTML = "";
                            rawText += `\n\n⚠️ Erro: ${parsed.error}`;
                            bodyEl.innerHTML = renderMarkdown(rawText);
                        }
                    } catch (e) {
                        // Ignora JSONs parciais em fatias de streaming
                    }
                }
            }
        }
        
        if (!rawText.trim()) {

    bodyEl.innerHTML = `<p style="color: var(--color-danger); padding: 20px;">${isEn ? "AI Roast module is temporarily disabled." : "O módulo de Roast IA está temporariamente desabilitado."}</p>`;
        }
    } catch (err) {
        console.error("Erro no Roast:", err);
        bodyEl.innerHTML = `<p style="color: var(--color-danger); padding: 20px;">Ocorreu um erro ao gerar o Roast: ${escapeHtml(err.message)}</p>`;
    }
};

window.copyRoastToClipboard = function() {
    if (!window.lastRoastMarkdown) {
        if (typeof showToast === "function") {
            showToast(window.isEn ? "No Roast to copy yet!" : "Nenhum Roast para copiar ainda!", "info");
        }
        return;
    }
    navigator.clipboard.writeText(window.lastRoastMarkdown).then(() => {
        const btn = document.getElementById("btn-copy-roast");
        if (btn) {
            if (typeof btn.done === "function") btn.done();
            if (!btn.dataset.origHtml) {
                btn.dataset.origHtml = btn.innerHTML;
            }
            if (btn._copyTimeoutId) {
                clearTimeout(btn._copyTimeoutId);
            }
            btn.innerHTML = `<i class="fa-solid fa-check" style="color: #4ade80;"></i> ${window.isEn ? "Copied!" : "Copiado!"}`;
            btn._copyTimeoutId = setTimeout(() => {
                if (btn.dataset.origHtml !== undefined) {
                    btn.innerHTML = btn.dataset.origHtml;
                    delete btn.dataset.origHtml;
                }
                btn._copyTimeoutId = null;
            }, 2000);
        }
        if (typeof showToast === "function") {
            showToast(window.isEn ? "Roast copied to clipboard!" : "Roast copiado!", "success");
        }
    }).catch(err => {
        console.error("Erro ao copiar:", err);
    });
};



// Exposição explícita para compatibilidade com handlers inline HTML e outros módulos
if (typeof animateWishCSS !== 'undefined') window.animateWishCSS = animateWishCSS;
if (typeof getWishCharacterSplash !== 'undefined') window.getWishCharacterSplash = getWishCharacterSplash;
if (typeof playWishSound !== 'undefined') window.playWishSound = playWishSound;
if (typeof renderSubstatsPillList !== 'undefined') window.renderSubstatsPillList = renderSubstatsPillList;
if (typeof rollSingleWishItem !== 'undefined') window.rollSingleWishItem = rollSingleWishItem;
if (typeof wishAnimId !== 'undefined') window.wishAnimId = wishAnimId;
if (typeof wishAnimRunning !== 'undefined') window.wishAnimRunning = wishAnimRunning;
if (typeof wishAnimTimeout !== 'undefined') window.wishAnimTimeout = wishAnimTimeout;
if (typeof wishAudioCtx !== 'undefined') window.wishAudioCtx = wishAudioCtx;
if (typeof wishCurrentResults !== 'undefined') window.wishCurrentResults = wishCurrentResults;
if (typeof wishGameId !== 'undefined') window.wishGameId = wishGameId;
if (typeof wishIsMultiPull !== 'undefined') window.wishIsMultiPull = wishIsMultiPull;

window.syncGachaGameFromHud = async function(gameId, opts = {}) {
    if (!["genshin", "hsr", "zzz"].includes(gameId)) return;
    const tabGacha = document.getElementById("tab-gacha");
    const isGachaActive = Boolean(tabGacha && tabGacha.classList.contains("active"));
    const force = Boolean(opts?.force);

    // Captura estado anterior ANTES de sobrescrever
    const prevTrackerGame = window.currentTrackerGame;
    const trackerChanged = prevTrackerGame !== gameId;
    const shouldResetTracker = trackerChanged || force;

    if (shouldResetTracker) {
        window.abortGachaTrackerRequests?.();
        window.abortGachaAnalyticsRequests?.();
        if (window._gachaSyncPollTimer) {
            clearInterval(window._gachaSyncPollTimer);
            window._gachaSyncPollTimer = null;
        }
        window._lastGachaSummaryData = null;
        window._lastGachaCollectionData = null;
        window.currentTrackerUid = null;
        window.currentHistoryPage = 1;
        window.cancelPendingGachaImport?.();

        const resetIds = {
            "tracker-history-filter-banner": "all",
            "tracker-history-filter-type": "all",
            "tracker-history-filter-outcome": "all",
            "tracker-history-filter-pity": "all",
            "tracker-history-search": "",
            "collection-filter-type": "all",
            "collection-search-input": "",
            "ga-scope-select": "all",
        };
        Object.entries(resetIds).forEach(([id, val]) => {
            const el = document.getElementById(id);
            if (el) el.value = val;
        });

        if (window._gachaAnalyticsState) {
            window._gachaAnalyticsState.gameId = gameId;
            window._gachaAnalyticsState.gachaType = "all";
            window._gachaAnalyticsState.year = null;
            window._gachaAnalyticsState.lastAnalytics = null;
            window._gachaAnalyticsState.lastCross = null;
        }
    }

    // 1. Simulador
    const gameSelectHidden = document.getElementById("tab-gacha-game-select");
    const simChanged = (gameSelectHidden?.value !== gameId) || (window.gachaState?.gameId !== gameId);
    document.querySelectorAll("#gacha-game-pills .gacha-game-pill").forEach(p => {
        p.classList.toggle("active", p.dataset.game === gameId);
    });
    if (gameSelectHidden) gameSelectHidden.value = gameId;
    if (window.gachaState) window.gachaState.gameId = gameId;
    if (simChanged || force) {
        const pityBadge = document.getElementById("gacha-pity-source-badge");
        if (pityBadge) pityBadge.textContent = "";
    }

    const simView = document.getElementById("gacha-view-sim");
    const isSimVisible = Boolean(simView && simView.classList.contains("active"));
    const charSelect = document.getElementById("tab-gacha-char-select");
    const needsSimLoad = simChanged || force || !charSelect || charSelect.options.length <= 1;

    // 2. Forecast & Metas
    const fcChanged = window.forecastState?.gameId !== gameId;
    document.querySelectorAll(".forecast-game-btn").forEach(b => {
        b.classList.toggle("active", b.dataset.game === gameId);
    });
    if (window.forecastState) window.forecastState.gameId = gameId;

    // 3. Tracker, Analytics, Import & Coleção — dispara imediatamente sem bloquear pelo Simulador
    document.querySelectorAll(".tracker-game-btn").forEach(b => {
        b.classList.toggle("active", b.getAttribute("data-game") === gameId);
    });
    window.currentTrackerGame = gameId;
    const trackerView = document.getElementById("gacha-view-tracker");
    const analyticsView = document.getElementById("gacha-view-analytics");
    const collectionView = document.getElementById("gacha-view-collection");
    const importView = document.getElementById("gacha-view-import");
    const forecastView = document.getElementById("gacha-view-forecast");

    if (isGachaActive && trackerView?.classList.contains("active") && (shouldResetTracker || !trackerView.dataset.loadedOnce)) {
        trackerView.dataset.loadedOnce = "true";
        window.switchGachaTrackerGame?.(gameId);
    }
    if (isGachaActive && analyticsView?.classList.contains("active") && shouldResetTracker) {
        window.loadGachaAnalytics?.(gameId, { gachaType: "all", year: null });
    }
    if (isGachaActive && collectionView?.classList.contains("active") && shouldResetTracker) {
        window.loadGachaCollection?.(gameId);
    }
    if (isGachaActive && importView?.classList.contains("active")) {
        window.initGachaImportHub?.();
        window.renderActiveGachaScript?.();
    }
    if (isGachaActive && forecastView?.classList.contains("active") && (fcChanged || force)) {
        const fcType = document.getElementById("forecast-banner-type")?.value || "character";
        window.updateForecastRankLabels?.(gameId, fcType);
        window.loadForecastCharacters?.(gameId, fcType).then(() => window.runGachaForecastCalculation?.()).catch(() => {});
        window.recalcQuickResources?.();
        window.loadGachaGoals?.("all");
    }

    if (isGachaActive && needsSimLoad && typeof window.loadGachaCharacters === "function") {
        const bType = document.getElementById("tab-gacha-banner-type")?.value || window.gachaState?.bannerType || "character";
        window.updateGachaLabels?.(gameId, bType);
        if (isSimVisible) {
            await window.loadGachaCharacters(gameId, bType);
            window.updateGachaGemConversion?.();
        } else {
            window.loadGachaCharacters(gameId, bType).then(() => window.updateGachaGemConversion?.()).catch(() => {});
        }
    }
};

window.addEventListener("app:languageChanged", () => {
    const curGame = document.getElementById("tab-gacha-game-select")?.value || "genshin";
    const curType = document.getElementById("tab-gacha-banner-type")?.value || "character";
    if (typeof window.updateGachaLabels === "function") {
        window.updateGachaLabels(curGame, curType);
    }
    const fcGame = window.forecastState?.gameId || "genshin";
    const fcType = document.getElementById("forecast-banner-type")?.value || "character";
    if (typeof window.updateForecastRankLabels === "function") {
        window.updateForecastRankLabels(fcGame, fcType);
    }
    const tabGacha = document.getElementById("tab-gacha");
    const goalsView = document.getElementById("gacha-view-goals");
    if (tabGacha?.classList.contains("active") && goalsView?.classList.contains("active")) {
        if (typeof window.loadGachaGoals === "function") {
            window.loadGachaGoals();
        }
    } else {
        window._dirtyLangTabs = window._dirtyLangTabs || {};
        window._dirtyLangTabs.gachaGoals = true;
    }
    const tabLuck = document.getElementById("tab-luck");
    const luckGame = document.getElementById("luck-game-tabs")?.value || document.querySelector(".tab-luck-game-btn.active")?.dataset?.game || "genshin";
    if (tabLuck?.classList.contains("active")) {
        if (typeof window.loadLuckDashboard === "function") {
            window.loadLuckDashboard(luckGame);
        }
    } else {
        window._dirtyLangTabs = window._dirtyLangTabs || {};
        window._dirtyLangTabs.luck = true;
    }
    if (typeof window.updateGachaGemConversion === "function") {
        window.updateGachaGemConversion();
    }
    if (window.lastDefaultsData && typeof window.renderActiveBannerCard === "function") {
        window.renderActiveBannerCard(window.lastDefaultsData, window.gachaState?.activeBannerIndex || 0);
    }
});

if (typeof document !== "undefined" && !window._goalsVisibilityBound) {
    window._goalsVisibilityBound = true;
    document.addEventListener("visibilitychange", () => {
        if (document.hidden) {
            window.stopGoalsLiveCountdown?.();
        } else if (window.isGoalsViewVisible?.() && document.querySelector(".gacha-goal-live-card")) {
            window.startGoalsLiveCountdown?.();
        }
    });
}

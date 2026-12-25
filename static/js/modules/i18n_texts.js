// ==========================================================================
// Módulo: i18n_texts.js — frases do backend e nomes oficiais no idioma ativo
// Cabeça de Droid - Vanilla ES6 Module
// ==========================================================================

function _en() {
    return typeof window.getLanguage === "function" ? window.getLanguage() === "en" : Boolean(window.isEn);
}

const _plainKey = (v) => String(v ?? "").trim().toLowerCase();

// Pares PT/EN por ID oficial (services/translation_service.py → /api/i18n/glossary)
const _names = { toEn: new Map(), toPt: new Map() };
let _statsPt = {};

export function hydrateOfficialNames(glossary) {
    (glossary?.item_names || []).forEach(([pt, en]) => {
        _names.toEn.set(_plainKey(pt), en);
        _names.toPt.set(_plainKey(en), pt);
    });
    _statsPt = glossary?.stats_pt || {};
}

// Nome de arma, set, peça ou personagem no idioma ativo. Sem par oficial, devolve o nome original.
export function gameName(raw) {
    const text = String(raw ?? "").trim();
    if (!text) return "";
    const map = _en() ? _names.toEn : _names.toPt;
    const exact = map.get(_plainKey(text));
    if (exact) return exact;
    const suffix = text.match(/\s*(\[\d\]|\(\d★\)|\(\d(?:-?PC|pc|p)\))$/)?.[0] || "";
    const base = suffix ? map.get(_plainKey(text.slice(0, -suffix.length))) : null;
    return base ? base + suffix : text;
}

// "Energy Regen Rate / Break Effect" ou "Taxa CRIT: 9,3%" → rótulo do atributo no idioma ativo, preservando o valor.
export function statLabel(raw) {
    const text = String(raw ?? "").trim();
    if (!text) return "";
    const value = text.match(/\s*(?::\s*[\d.,]+%?|\([\d.,]+%?\))$/)?.[0] || "";
    const joiner = _en() ? " or " : " ou ";
    return text.slice(0, text.length - value.length)
        .split(/(\s*\/\s*|\s+(?:or|ou)\s+)/i)
        .map((part) => {
            if (/^\s+(or|ou)\s+$/i.test(part)) return joiner;
            if (/^\s*\/\s*$/.test(part)) return " / ";
            const pct = part.endsWith("%") ? "%" : "";
            const name = part.slice(0, part.length - pct.length).trim();
            const pt = _en() ? null : _statsPt[_plainKey(name)] || _statsPt[_plainKey(name + " Bonus")];
            return (window.sanitizeStatName ? window.sanitizeStatName(pt || name) : pt || name) + pct;
        })
        .join("") + value;
}

// Nome do slot de relíquia, artefato ou disco
export function translateSlotText(slot) {
    if (!slot || !_en()) return slot;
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
        .replace("Pés", "Feet")
        .replace(/\bCopo\b/, "Goblet")
        .replace(/\bAreia\b/, "Sands of Eon")
        .replace(/\bBota\b/, "Boots")
        .replace(/\bEsfera\b/, "Planar Sphere")
        .replace(/\bCorda\b/, "Link Rope")
        .replace(/^Disco (?:Slot )?/, "Disc ");
}

const PARAM_FORMAT = {
    main: statLabel,
    stat: statLabel,
    slot: translateSlotText,
    set: gameName,
    item: gameName,
    char: (v) => (window.formatCharacterName ? window.formatCharacterName(v) : v),
};

// Monta a mensagem {key, params} do backend com o texto de i18n.js: "CV {cv} — {use}"
export function tMsg(message, fallback = "") {
    if (!message?.key) return tText(fallback);
    const template = window.t(message.key, fallback);
    return template.replace(/\{(\w+)\}/g, (_, name) => {
        const value = message.params?.[name];
        if (value && typeof value === "object") return tMsg(value);
        if (typeof value === "number") return value.toLocaleString(_en() ? "en-US" : "pt-BR");
        return PARAM_FORMAT[name] ? PARAM_FORMAT[name](value) : String(value ?? "");
    });
}

// Frases curtas (lacunas, status de códigos, toasts): o texto PT é a própria chave e "{}" guarda um trecho variável.
const TEXT_EN = {
    "Cobertura fechada para endgame": "Endgame coverage complete",
    "Conta equilibrada, poucos ajustes": "Balanced account, few adjustments",
    "Faltam peças em arquétipos-base": "Missing pieces in core archetypes",
    "Faltam suportes e sustain de base": "Missing core supports and sustain",
    "Os 2 times fecham endgame com folga.": "Both teams clear endgame comfortably.",
    "1 time fechado; falta reforçar o segundo nos arquétipos abaixo.": "One team done; the second needs the archetypes below.",
    "Foque resina em fechar o primeiro time completo antes de abrir novos bonecos.": "Finish your first full team before building new characters.",
    "Prioridade Máxima": "Top priority",
    "Alta Prioridade": "High priority",
    "CRÍTICA": "CRITICAL",
    "ALTA": "HIGH",
    "MODERADA": "MODERATE",
    "MÉDIA": "MEDIUM",
    "Forte": "Strong",
    "Moderado": "Moderate",
    "DPS Principal (todos os Caminhos)": "Main DPS (every Path)",
    "Um carry montado para cada lado do MoC.": "One built carry for each side of MoC.",
    "Falta um DPS montado para cada lado do MoC.": "Missing a built DPS for each side of MoC.",
    "Um dos lados não fecha dentro do limite de ciclos.": "One side won't clear within the cycle limit.",
    "Falta Suporte": "Missing support",
    "Menos de 2 Suportes ou Defensores": "Fewer than 2 Supports or Defenders",
    "Cada lado da Shiyu precisa de um Suporte ou Defensor montado.": "Each side of Shiyu needs a built Support or Defense agent.",
    "DPS sem buff no segundo lado da Shiyu.": "Unbuffed DPS on the second side of Shiyu.",
    "Ataque, Ruptura e Armeiro (Dano Direto)": "Attack, Rupture and Armorer (Direct DMG)",
    "Elemento Descoberto": "Element uncovered",
    "Elementos sem ninguém montado": "Elements with nobody built",
    "Sem personagem pronto de: {}.": "No built character for: {}.",
    "Ciclos com essas fraquezas ficam mais caros.": "Cycles with those weaknesses cost you more.",
    "Lacuna": "Gap",
    "Coberto": "Covered",
    "Excelente": "Excellent",
    "Bom": "Good",
    "Parcial": "Partial",
    "Atenção": "Warning",
    "Crítico": "Critical",
    "Deficitário": "Lacking",
    "Completo": "Complete",
    "Sustentação (Shield / Healer)": "Sustain (Shield / Healer)",
    "Sustain pros 2 lados do Abismo 12.": "Sustain for both halves of Abyss 12.",
    "Aplicadores Hydro Off-Field": "Off-field Hydro appliers",
    "Base para Vaporize, Hyperbloom, Taser e Freeze.": "Core of Vaporize, Hyperbloom, Taser and Freeze.",
    "Buffers & RES Shred (VV / Suportes)": "Buffers & RES Shred (VV / Supports)",
    "Buffs globais, 4p VV e amplificação de reação.": "Global buffs, 4p VV and reaction amping.",
    "DPS Principal (Hypercarry / Driver)": "Main DPS (Hypercarry / Driver)",
    "Carries para fechar os dois lados do Abismo.": "Carries for both halves of the Abyss.",
    "Sustain em Falta": "Missing sustain",
    "Sem Sustain T0": "No T0 sustain",
    "Nenhum healer/shielder T0 no roster ({}).": "No T0 healer/shielder on the roster ({}).",
    "Interrupções e perda de rotação no Abismo 12.": "Interruptions and lost rotations in Abyss 12.",
    "Shielder ou Healer com buff": "Shielder or Healer with buffs",
    "Falta Hydro Off-Field": "Missing off-field Hydro",
    "Menos de 2 Aplicadores Hydro Off-Field": "Fewer than 2 off-field Hydro appliers",
    "Menos de 2 aplicadores Hydro off-field ({}).": "Fewer than 2 off-field Hydro appliers ({}).",
    "Trava times simultâneos de Vaporize, Hyperbloom ou Freeze.": "Blocks running Vaporize, Hyperbloom or Freeze on both halves.",
    "Sub-DPS / Buffer Hydro Off-Field": "Off-field Hydro Sub-DPS / Buffer",
    "Sem 4p VV": "No 4p VV",
    "Sem Anemo de Sombra Verde (VV)": "No Viridescent Venerer Anemo (VV)",
    "Sem buffer Anemo para aplicar 40% RES shred de 4p VV.": "No Anemo buffer to apply the 40% RES shred from 4p VV.",
    "Perda de ~25–30% de DPS em times de reação.": "Loses ~25–30% DPS on reaction teams.",
    "Buffer / Agrupador Anemo": "Anemo Buffer / Grouper",
    "Falta DPS": "Missing DPS",
    "Falta Carry": "Missing carry",
    "Menos de 2 Hypercarries/Drivers": "Fewer than 2 hypercarries/drivers",
    "Menos de 2 Main DPS": "Fewer than 2 Main DPS",
    "Falta DPS principal buildado pros dois lados do Abismo 12.": "No built Main DPS for both halves of Abyss 12.",
    "Fecha 1 lado do Abismo 12": "Clears one half of Abyss 12",
    "Hypercarry On-Field": "On-field hypercarry",
    "Sustentador / Shielder T0": "T0 Sustain / Shielder",
    "Fecha sobrevivência e resistência a interrupção no Abismo 12.": "Covers survival and interruption resistance in Abyss 12.",
    "Estabiliza os 2 lados do Abismo": "Stabilizes both halves of the Abyss",
    "Buffer Universal (DMG% / RES Shred)": "Universal buffer (DMG% / RES Shred)",
    "Buff Global": "Global buff",
    "Entra em quase todo time com DMG% alto e 40% RES shred.": "Fits almost any team with high DMG% and 40% RES shred.",
    "+30–40% DPS no time": "+30–40% team DPS",
    "Carries flexíveis com scaling alto que fecham um lado sem depender de suportes travados.": "Flexible high-scaling carries that clear a half without locked supports.",
    "Harmonia & Manipulação de Ação (Tier 0)": "Harmony & Action Manipulation (Tier 0)",
    "Avanço de ação, RES PEN e buffs de CRIT.": "Action advance, RES PEN and CRIT buffs.",
    "Sustain Limitado (Preservação / Abundância)": "Limited sustain (Preservation / Abundance)",
    "Cleanse/RES a CC, escudos e cura reativa para MoC 12 e AS 4.": "Cleanse/CC RES, shields and reactive healing for MoC 12 and AS 4.",
    "Núcleo de Quebra / Super Break": "Break / Super Break core",
    "Quebra de tenacidade rápida para Sombra Apocalíptica e MoC.": "Fast toughness break for Apocalyptic Shadow and MoC.",
    "AoE / Pura Ficção": "AoE / Pure Fiction",
    "Erudição e AoE contínuo para bater 60.000+ pts na Pura Ficção.": "Erudition and constant AoE to reach 60,000+ pts in Pure Fiction.",
    "Déficit de Harmonia T0": "T0 Harmony shortage",
    "Menos de 2 Suportes Harmonia T0": "Fewer than 2 T0 Harmony supports",
    "Menos de 2 buffers Harmonia T0 no roster ({}).": "Fewer than 2 T0 Harmony buffers on the roster ({}).",
    "Mais ciclos gastos no MoC e teto baixo na Pura Ficção.": "More cycles in MoC and a low ceiling in Pure Fiction.",
    "Harmonia Limitada (Action Advance / RES PEN / DMG%)": "Limited Harmony (Action Advance / RES PEN / DMG%)",
    "Falta Sustain 5★": "Missing 5★ sustain",
    "Menos de 2 Sustains Limitados 5★": "Fewer than 2 limited 5★ sustains",
    "Faltam 2 sustains 5★ ({}).": "Missing 2 5★ sustains ({}).",
    "Risco de CC e one-shot nos andares 11 e 12.": "CC and one-shot risk on stages 11 and 12.",
    "Preservação / Abundância 5★": "5★ Preservation / Abundance",
    "Falta Núcleo de PF": "Missing PF core",
    "Sem Especialista em AoE para PF": "No AoE specialist for PF",
    "Nenhum personagem de Erudição / AoE buildado.": "No built Erudition / AoE character.",
    "Dificuldade para bater 60.000 pts na Pura Ficção.": "Hard to reach 60,000 pts in Pure Fiction.",
    "Erudição / FuA em AoE": "Erudition / AoE FuA",
    "Falta teto de DPS para fechar 36★.": "Not enough DPS ceiling to clear 36★.",
    "Harmonia Universal (Action Advance / RES PEN)": "Universal Harmony (Action Advance / RES PEN)",
    "Buffer de Conta": "Account-wide buffer",
    "Maior ganho de dano por pull no HSR — corta ciclos em praticamente qualquer time.": "Biggest damage gain per pull in HSR — cuts cycles on almost any team.",
    "-2 a 4 ciclos no MoC": "-2 to 4 cycles in MoC",
    "Sustain 5★ (Preservação / Abundância)": "5★ sustain (Preservation / Abundance)",
    "Sustain & Utilidade": "Sustain & Utility",
    "Fecha sobrevivência, cleanse e utilidade ofensiva para o MoC 12.": "Covers survival, cleanse and offensive utility for MoC 12.",
    "Sustain seguro no MoC 12": "Safe sustain in MoC 12",
    "Carry de Endgame": "Endgame carry",
    "Carries de alto teto com ignore de fraqueza ou burst consistente.": "High-ceiling carries with weakness ignore or consistent burst.",
    "Fecha 36★ MoC / 12★ AS": "Clears 36★ MoC / 12★ AS",
    "Atordoadores (Stun / Daze)": "Stunners (Stun / Daze)",
    "Multiplicador de 150%+ na janela de Stun.": "150%+ multiplier in the Stun window.",
    "Suporte & Defesa (ATK / DEF Shred)": "Support & Defense (ATK / DEF Shred)",
    "Quick Assist, buff de ATK flat e DEF shred.": "Quick Assist, flat ATK buff and DEF shred.",
    "Ataque (Burst / Dano Direto)": "Attack (Burst / Direct DMG)",
    "Burst concentrado em janela de Stun e Chain Attack.": "Burst focused on the Stun window and Chain Attack.",
    "Anomalia (DoT / Desordem)": "Anomaly (DoT / Disorder)",
    "Procs de Anomalia e Desordem sem depender de janela de Stun.": "Anomaly and Disorder procs without relying on the Stun window.",
    "Stun Lento": "Slow stun",
    "Sem Stunner Rank S": "No S-Rank stunner",
    "Sem atordoador Rank S para os dois lados da Shiyu.": "No S-Rank stunner for both halves of Shiyu.",
    "Barra de Daze lenta nos chefes da Shiyu Crítica 5–7.": "Slow Daze build-up on Critical Shiyu 5–7 bosses.",
    "Stunner Rank S de alto Impacto": "High-Impact S-Rank stunner",
    "Menos de 2 agentes de Ataque ou Anomalia buildados.": "Fewer than 2 built Attack or Anomaly agents.",
    "Falta DPS para Rank S nos dois lados da Shiyu.": "Not enough DPS for S-Rank on both halves of Shiyu.",
    "DPS Rank S (Ataque ou Anomalia)": "S-Rank DPS (Attack or Anomaly)",
    "Acelera a barra de Daze e sobe o multiplicador de Stun nos chefes da Shiyu 7.": "Speeds up Daze and raises the Stun multiplier on Shiyu 7 bosses.",
    "-40s no clear da Shiyu 7": "-40s on the Shiyu 7 clear",
    "Anomalia / Desordem": "Anomaly / Disorder",
    "Ignora janela de Stun e fecha DPS alto via Desordem em chefes de Daze resistente.": "Skips the Stun window and deals high Disorder DPS on Daze-resistant bosses.",
    "Alternativa contra chefes anti-Stun": "Answer to anti-Stun bosses",
    "Main DPS T0 (Endgame Carry)": "T0 Main DPS (Endgame carry)",
    "Stunner Rank S": "S-Rank stunner",
    "Ativo até {}": "Active until {}",
    "Ativo (Ao vivo)": "Active (livestream)",
    "Ativo Permanente": "Active, no expiry",
    "Set do guia": "Guide set",
    "Ornamento do guia": "Guide ornament",
    "Disco do guia": "Guide disc",
    "Já resgatado.": "Already redeemed.",
    "Resgatado com sucesso!": "Redeemed.",
    "O código {} já foi resgatado anteriormente nesta conta.": "Code {} was already redeemed on this account.",
    "O código {} é inválido ou expirou.": "Code {} is invalid or expired.",
    "Código {} resgatado com sucesso!": "Code {} redeemed.",
    "Cobre elemento ausente: {}": "Covers missing element: {}",
    "Cobre lacuna: {}": "Covers gap: {}",
    "Função já coberta": "Role already covered",
    "Sem dados de lacunas": "No gap data",
    "Nenhum código para resgatar.": "No codes to redeem.",
    "Card de comparativo copiado para a área de transferência!": "Comparison card copied to clipboard.",
    "Erro ao copiar imagem: {}": "Could not copy image: {}",
    "Erro ao criar snapshot: {}": "Could not create snapshot: {}",
    "Erro de rede ao criar snapshot.": "Network error while creating snapshot.",
    "Configurações atualizadas!": "Settings updated.",
    "Selecione uma peça válida do inventário ou use o modo customizado.": "Pick a valid inventory piece or use custom mode.",
    "Preencha o Main Stat da peça teórica customizada (ex: VEL (25) ou Taxa CRIT (32.4%)).": "Fill in the custom piece main stat (e.g. SPD (25) or CRIT Rate (32.4%)).",
    "Falha ao simular troca: {}": "Swap simulation failed: {}",
    "Download da imagem iniciado!": "Image download started.",
    "Imagem copiada para a área de transferência! (Pressione Ctrl+V no Discord/WhatsApp)": "Image copied to clipboard. Paste it with Ctrl+V.",
    "Navegadores em conexões HTTP de celular/rede local bloqueiam a cópia direta. Baixando PNG...": "Browsers block direct copy over local HTTP. Downloading the PNG...",
    "Erro ao limpar credenciais.": "Could not clear credentials.",
    "Erro ao conectar com o servidor.": "Could not reach the server.",
    "O PIN deve conter entre 4 e 6 dígitos numéricos.": "The PIN must have 4 to 6 digits.",
    "Erro ao gravar PIN: {}": "Could not save PIN: {}",
    "Bloqueio por PIN desativado.": "PIN lock disabled.",
    "Erro ao alterar configuração de LAN.": "Could not change the LAN setting.",
    "Erro ao carregar lista de perfis: {}": "Could not load profiles: {}",
    "Alternando para perfil UID {}...": "Switching to profile UID {}...",
    "Falha ao alternar perfil: {}": "Could not switch profile: {}",
    "Falha ao excluir perfil: {}": "Could not delete profile: {}",
    "Roteiro copiado para a área de transferência!": "Farm order copied to clipboard.",
    "Ordem do Dia enviada!": "Daily order sent.",
    "Notificações desativadas ou Webhooks não configurados.": "Notifications are off or webhooks are not set.",
    "Erro ao apagar dados: {}": "Could not delete data: {}",
    "Falha na comunicação com o servidor ao tentar apagar os dados.": "Lost contact with the server while deleting data.",
    "Erro ao resgatar lote de códigos.": "Could not redeem the code batch.",
    "Erro ao enviar webhook: {}": "Could not send webhook: {}",
    "Erro ao executar simulação de Gacha.": "Gacha simulation failed.",
    "Erro ao calcular o Gacha Forecast: {}": "Forecast failed: {}",
    "Meta de {} salva! Contagem regressiva iniciada ⏳": "{} goal saved. Countdown started.",
    "Erro ao salvar a meta no banco de dados.": "Could not save the goal.",
    "Acesso desbloqueado com sucesso!": "Unlocked.",
    "Seu navegador não suporta a Web Notification API.": "This browser does not support notifications.",
    "Permissão de notificações bloqueada no navegador.": "Notifications are blocked in this browser.",
    "Erro ao exportar card: {}": "Could not export card: {}",
    "Imagem do time copiada para a área de transferência! Cole no Discord ou WhatsApp.": "Team image copied to clipboard. Paste it anywhere.",
    "Atualização concluída! Reiniciando o aplicativo...": "Update done. Restarting the app...",
    "Falha ao iniciar atualização: {}": "Could not start the update: {}",
    "Não foi possível checar o GitHub: {}": "Could not check GitHub: {}",
    "Não foi possível checar atualizações agora.": "Could not check for updates right now.",
    // Inspetor: metas gerais e breakpoints
    "Sua {} ({}) atende o ramo VEL Base! Próximo patamar rápido: {}.": "Your {} ({}) fits the base SPD route! Next fast tier: {}.",
    "Sua {} fora de combate é {}; a meta é {} (considerando buffs em batalha).": "Your out-of-combat {} is {}; the goal is {} (counting in-battle buffs).",
    "Sua {} ({}) atingiu a meta recomendada ({})!": "Your {} ({}) meets the recommended goal ({})!",
    "Aumente sua {} ({}), a meta recomendada é {}.": "Raise your {} ({}), the recommended goal is {}.",
    "{} AV/turno • Ciclo 0: {} ação(ões)": "{} AV/turn • Cycle 0: {} action(s)",
    "Velocidade & Ciclos MoC (SPD)": "Speed & MoC Cycles (SPD)",
    "Efetividade de Acerto (EHR)": "Effect Hit Rate (EHR)",
    "Recarga de Energia (ER)": "Energy Recharge (ER)",
    "Proc de Favonius": "Favonius proc",
    "Proficiência em Anomalia (AP)": "Anomaly Proficiency (AP)",
    "Impacto (Stun)": "Impact (Stun)",
    "Proporção CRIT (1:2)": "CRIT ratio (1:2)",
    "Fechou a meta do guia ({})": "Guide goal met ({})",
    "Fechou a meta de referência ({})": "Reference goal met ({})",
    "Abaixo da meta do guia ({})": "Below the guide goal ({})",
    "Abaixo da meta de referência ({})": "Below the reference goal ({})",
    "Dentro do teto do guia ({})": "Within the guide cap ({})",
    "Acima do teto do guia ({})": "Above the guide cap ({})",
    "Guia aceita VEL base ou {}": "Guide accepts base SPD or {}",
    "Guia aceita 1–2 SPD abaixo do carry ou {}": "Guide accepts 1–2 SPD below the carry or {}",
    "{} SPD: Ativa Planares (Frota, Penacony, Vonwacq)": "{} SPD: Activates Planar sets (Fleet, Penacony, Vonwacq)",
    "{} SPD: 2 ações no Ciclo 0 (150 AV) do MoC": "{} SPD: 2 actions in MoC Cycle 0 (150 AV)",
    "{} SPD: 5 ações nos 3 primeiros ciclos": "{} SPD: 5 actions in the first 3 cycles",
    "{} SPD: 4 ações em 2 ciclos (suportes hyperspeed)": "{} SPD: 4 actions in 2 cycles (hyperspeed supports)",
    "{} SPD: 2 ações por ciclo (50 AV)": "{} SPD: 2 actions per cycle (50 AV)",
    "{} SPD para {} SPD (Ativa Planares (Frota, Penacony, Vonwacq))": "{} SPD to {} SPD (activates Planar sets: Fleet, Penacony, Vonwacq)",
    "{} SPD para {} SPD (2 ações no Ciclo 0 (150 AV) do MoC)": "{} SPD to {} SPD (2 actions in MoC Cycle 0, 150 AV)",
    "{} SPD para {} SPD (5 ações nos 3 primeiros ciclos)": "{} SPD to {} SPD (5 actions in the first 3 cycles)",
    "{} SPD para {} SPD (4 ações em 2 ciclos (suportes hyperspeed))": "{} SPD to {} SPD (4 actions in 2 cycles, hyperspeed supports)",
    "{} SPD para {} SPD (2 ações por ciclo (50 AV))": "{} SPD to {} SPD (2 actions per cycle, 50 AV)",
    "{} SPD para {}": "{} SPD to {}",
    "Meta fechada": "Goal met",
    "Não precisa de VEL": "No SPD needed",
    "Breakpoint máximo atingido": "Top breakpoint reached",
    "Proporção 1:{} (metas de CRIT do guia fechadas)": "Ratio 1:{} (guide CRIT goals met)",
    "Proporção 1:{} (dentro da faixa 1:2)": "Ratio 1:{} (within the 1:2 range)",
    "Proporção 1:{} (fora da faixa 1:2)": "Ratio 1:{} (outside the 1:2 range)",
    "CRIT equilibrado": "Balanced CRIT",
    "Falta Taxa CRIT": "Needs CRIT Rate",
    "Falta Dano CRIT": "Needs CRIT DMG",
    "Taxa CRIT baixa para procar Favonius (alvo: 40–50%)": "CRIT Rate too low to proc Favonius (goal: 40–50%)",
    "{} Taxa CRIT para proc estável": "{} CRIT Rate for a stable proc",
    "Favonius só proca em CRIT em campo.": "Favonius only procs on on-field CRITs.",
    "Kit de VEL baixa: rolls de VEL são desperdício.": "Low-SPD kit: SPD rolls are wasted.",
    "Setup -1 SPD: deixe 1–2 SPD abaixo do carry para dobrar turnos logo após o DPS.": "-1 SPD setup: stay 1–2 SPD below the carry to act right after the DPS.",
    "Hyperspeed (160.1+ SPD): libera Bota de ATQ% no DPS sem perder turnos.": "Hyperspeed (160.1+ SPD): lets the DPS run ATK% Boots without losing turns.",
    "120–125 SPD + Vonwacq para puxar o primeiro turno e abrir o buff de equipe cedo.": "120–125 SPD + Vonwacq to take the first turn and open the team buff early.",
    "134 SPD fecha 2 ações no Ciclo 0. Buffers e debuffers agem antes do carry.": "134 SPD gives 2 actions in Cycle 0. Buffers and debuffers act before the carry.",
    "Sem o cap de EHR, debuffs podem falhar em chefes com 40% Effect RES.": "Below the EHR cap, debuffs can miss on bosses with 40% Effect RES.",
    "Falta de ER estende a rotação e derruba mais DPS que perder rolls de CRIT.": "Low ER stretches the rotation and costs more DPS than losing CRIT rolls.",
    "AP escala o dano de Anomalia e de Desordem.": "AP scales Anomaly and Disorder DMG.",
    "Disco 6 de Impacto% acelera a janela de Stun e Chain Attack.": "An Impact% Disc 6 speeds up the Stun and Chain Attack window.",
    "Conte os buffs de CRIT em combate (sets e passivas) antes de fechar 1:2.": "Count in-combat CRIT buffs (sets and passives) before settling on 1:2.",
};

const TEXT_PATTERNS = Object.keys(TEXT_EN)
    .filter((key) => key.includes("{}"))
    .map((key) => [new RegExp(`^${key.split("{}").map((part) => part.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("(.*?)")}$`), TEXT_EN[key]]);

export function tText(raw) {
    const text = String(raw ?? "");
    if (!_en() || !text) return text;
    if (TEXT_EN[text]) return TEXT_EN[text];
    for (const [pattern, template] of TEXT_PATTERNS) {
        const match = text.match(pattern);
        if (!match) continue;
        const values = match.slice(1).map((value) => value.split(", ")
            .map((part) => (window.formatCharacterName ? window.formatCharacterName(part) : part)).join(", "));
        return template.replace(/\{\}/g, () => values.shift() ?? "");
    }
    return text;
}

Object.assign(window, { hydrateOfficialNames, gameName, statLabel, translateSlotText, tMsg, tText });

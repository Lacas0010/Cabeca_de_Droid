# Cabeça de Droid

<p align="center">
  <b>Idioma / Language:</b> <a href="README.md">🇧🇷 Português (Brasil)</a> | <a href="README.en.md">🇺🇸 English</a>
</p>

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109+-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![UI: Sakuga VFX](https://img.shields.io/badge/UI-Sakuga%20VFX%20(Offline)-ff477e.svg)](static/vendor/sakuga-vfx/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Testes: 776 Aprovados](https://img.shields.io/badge/testes-776%20aprovados-success.svg?logo=python&logoColor=white)](tests/)
[![Segurança: Cofre Local](https://img.shields.io/badge/Seguran%C3%A7a-Cofre%20Local-green.svg)](SECURITY.md)

O **Cabeça de Droid** é um app local feito para analisar builds, acompanhar gacha e organizar o farm diário de **Honkai: Star Rail**, **Genshin Impact** e **Zenless Zone Zero**. Ele junta coleta automática de guias e tier lists, cálculo de Roll Value (RV) das peças, simulador de gacha (10 mil simulações), interface web **Sakuga VFX** 100% offline e executável para Windows com atualização automática via GitHub Releases.

> [!NOTE]
> **Origem do nome:** "Cabeça de Droid" faz referência à lore de *Honkai: Star Rail*: o apelido dado por Herta a **Nous**, o Aeon da Erudição.

<p align="center">
  <img src="docs/screenshots/01_home.webp" alt="Tela inicial do Cabeça de Droid com Monitor de Energia, Daily Notes e Radar Unificado de Resets" width="100%">
</p>

---

## Capturas de tela

| Build Inspector (Tela Cheia) | `03 Endgame` — Ciclo Atual (`Cost` & `RV`) |
| :---: | :---: |
| ![Build Inspector em tela cheia com Splash Art diagonal, Eidolons e Rastros](docs/screenshots/02_build_inspector.webp) | ![Endgame MoC com 3 lados, selos de Cost, média RV e retratos com badges nos 4 cantos](docs/screenshots/03_endgame_cycle.webp) |
| **`03 Endgame` — Analytics, MVPs & Núcleos** | **`03 Endgame` — Simulador de Action Value (HSR)** |
| ![Analytics de Endgame com KPIs, evolução por ciclo em SVG, MVPs e núcleos mais usados](docs/screenshots/04_endgame_analytics.webp) | ![Timeline SVG de Action Value (Ciclo 0 e Ciclo 1) e alertas de breakpoint de VEL](docs/screenshots/05_endgame_av_planner.webp) |

<p align="center">
  <b><code>04 Gacha</code> — Analytics, Hall da Fama & Evolução do Pity 5★ (MA5)</b><br>
  <img src="docs/screenshots/06_gacha_hub.webp" alt="Hub de Gacha com Hall da Fama e gráfico SVG de evolução do Pity 5 estrelas com média móvel" width="90%">
</p>

---

## Como baixar e rodar no Windows (`.exe`)

Se você só quer usar o app no Windows sem configurar ambiente de desenvolvimento:

1. Baixe **`Cabeca_de_Droid-Windows-x64.zip`** na aba de **[Releases no GitHub](https://github.com/Lacas0010/Cabeca_de_Droid/releases)**.
2. Extraia o `.zip` em qualquer pasta (ex.: `C:\Jogos\Cabeca_de_Droid`).
3. Abra **`Cabeca_de_Droid.exe`**.
   - O app sobe em `http://127.0.0.1:8000`, cria um ícone na bandeja do Windows e abre no seu navegador.
   - Banco SQLite, cookies criptografados, cache e logs ficam salvos em `%APPDATA%\Cabeca_de_Droid`.
   - Ao fechar todas as abas do navegador no modo `.exe`, o servidor fecha sozinho. Quando sair versão nova no GitHub, o modal de atualização baixa o `.zip`, preserva seus dados locais e reinicia o executável.
   - *(Opcional)* Renomeie `.env.example` para `.env` na pasta do `.exe` para mudar `HOST`, `PORT` ou `ALLOW_LAN`.

> [!IMPORTANT]
> **Aviso do Windows SmartScreen:** Como o `.exe` não tem certificado pago da Microsoft, o Windows pode mostrar *"O Windows protegeu o computador"*. Clique em **"Mais informações"** e depois em **"Executar assim mesmo"**.

*(Para rodar direto pelo Python/Git ou subir em servidor Linux/Docker, veja as seções [4](#4-instalação-para-desenvolvedores) e [5](#5-hospedagem-própria-self-hosted).)*

---

## 1. O que o app faz

- **Coleta automática de guias, banners e ícones oficiais:** Busca guias, tier lists e builds recomendadas no Prydwen, Enka Network e HoYoLAB (usando `curl_cffi` para evitar bloqueios 403), ícones oficiais de Caminhos, Armas, Especialidades, Modos Endgame e Recursos (Resina, Poder de Desbravamento, Bateria, moedas e passes) via APIs oficiais (**StarRailRes**, **HoYoWiki**, **Prydwen**), além dos banners ativos com fase individual (`1ª Fase`, `2ª Fase`, `Patch Inteiro`) e timer ao vivo salvos em `static_data/*.json`. Se você ficar sem internet, usa o cache local em JSON.
- **Monitor de Energia & Daily Notes completo na Home:** Exibe barras segmentadas estilo HP/SP com ícones oficiais, **horário exato de lotação** no fuso local (`Lota hoje/amanhã às HH:MM`) e micro-tags por jogo: Comissões, Expedições com timer, Chefes Semanais, Transformador Paramétrico e Bule (Genshin); Poder de Reserva, Treino Diário, SU/DU, Eco da Guerra e Expedições (HSR); Engajamento, Raspadinha, Café, Locadora e Cavidade Zero (ZZZ).
- **Radar Unificado de Resets & Virada de Banners na Home:** Strip ordenado por urgência com todos os **7 modos de endgame**, timers ao vivo de reset **Diário (04:00)** e **Semanal (Segunda 04:00)**, destaque âmbar para pendências próximas do reset (`<= 72h`), subseção de **Virada de Banners Ativos** com alerta `< 48h` e clique direto para o desafio ou para o Simulador de Gacha pré-preenchido.
- **Cálculo de Roll Value (RV) v2 e procs (`+1` a `+5`):** Avalia Relíquias e Ornamentos Planos (HSR), Artefatos — Flor, Pluma, Areia, Cálice e Tiara (Genshin) e Discos de Drive 1–6 (ZZZ) comparando substatus e atributo principal com as builds da comunidade usando `RV_FORMULA_VERSION = 2` (passos fixos exatos do ZZZ, teto fiel aos subs do guia e escala única de letras `score_to_grade`), além de exibir a contagem de upgrades (`+1` a `+5`) no Build Inspector, nos Build Cards exportados, nos tooltips do Roster e no comparador de snapshots.
- **Comparador Meta (Radar) e tooltips de equipamento:** Compara a build real com metas dinâmicas da comunidade via pareamento canônico por ID em `static_data/{game}_equipment_effects.json`, exibindo valores reais (`2.450 / 2.200+`) no Gráfico Radar SVG e hover tooltips com passivas de Armas/Cones/Motores-W (R1–R5/S1–S5/W1–W5) e efeitos de conjuntos (2p/4p).
- **Hub de Gacha, Analytics & Roadmap 10k:** Concentra `Histórico`, `Planejar` (frase editável com recálculo automático unificando Simulador e Forecast), `Coleção` e `Analytics`. Roda 10 mil simulações individuais ou em **fila (Roadmap de 2–4 alvos)** com cashback estimado, percentis (`P25`/`P50`/`P75`/`P90`) e metas com prioridade. Mantém catálogo dinâmico `3★/4★/5★` + Bangboos (`static_data/*_gacha_catalog.json`), motor único de regras (`calculators/gacha_rules.py`), sync oficial anti-SSRF, import/export UIGF v4/v3/v2, SRGF v1, Paimon.moe, StarDB/SRS, RNG.moe e CSV, 5 gráficos SVG offline (Pity Timeline + MA5, Radar 5 eixos, Mural de Sabotadores 50/50, Heatmap 53×7, Economia/Cashback + Top 4★), Hall da Fama, Scatter Plot ROI (`Gacha × RV × Endgame`) e exportação **`Gacha Card HD (2400 × 1350 px)`**.
- **Farm diário com custos oficiais e resumo dos 3 jogos:** Mapeia domínios abertos no dia com rotação real e materiais oficiais por ID (`static_data/progression_*.json`, sem chute por elemento), estima corridas pelo que realmente falta com carimbo de conclusão, monta a prioridade de gasto de Resina, Poder de Desbravamento e Bateria, e gera um resumo diário dos 3 jogos com envio opcional para Discord e Telegram.
- **Descarte seguro e síntese por ganho esperado:** Compara peças com todos os guias do slot e nunca marca peça equipada como lixo, além de sugerir onde gastar *Resina Automodeladora* (HSR), *Elixir Santificador* (Genshin) e *Sintetizador* (ZZZ) priorizando o maior ganho esperado.
- **Índice de sorte e Kit Canvas 2D HD:** Compara apenas peças equivalentes para medir eficiência real, destaca seu **God Roll** e **Cursed Roll** em ranking denso e exporta Build Card, Team Card (sem `html2canvas`), Tier List, Comparativo, Endgame Card e Gacha Card em PNG `2400 × 1350 px` via Canvas 2D unificado.
- **Central `03 Endgame` (Histórico, Montar times & Analytics):** Arquiva cada temporada em histórico permanente SQLite (`endgame_cycle_history`), organizada em 3 sub-abas (`Ciclo Atual`, `Montar times` reunindo Team Matcher pelas fraquezas do ciclo, Draft Anti-Conflito e Simulador de Action Value / Speed Tuning HSR, e `Analytics`), com `team_cost` automático (5★ limitados), média RV por lado, retratos de `88px` com badges nos 4 cantos, evolução por ciclo em SVG offline, MVPs, núcleos frequentes, banco de reservas 5★, mapa de chefes e exportação **`Endgame Clear Card HD (2400 × 1350 px)`**.
- **Aba `06 Conta`, códigos e login automático:** Reúne `Tier List`, `Lacunas` (por função real) e `Linha do Tempo` (filtrando apenas mudanças reais por padrão), checa e resgata códigos promocionais a cada 3h e captura cookies do HoYoLAB via Playwright (com fallback para Chrome/Edge instalados).
- **Proteção local, backup SQLite & Auto-Updater SHA-256:** Criptografa `ltuid_v2`, `ltoken_v2`, `cookie_token_v2` e configurações sensíveis (`cookies.enc` / `config.enc`) com escrita atômica e entropia estável (`MachineGuid` no Windows DPAPI ou AES-256-GCM no Linux), mascara tokens e `discord_webhook_url` (`mask_token`), roda só em `127.0.0.1` por padrão, permite trancar com PIN (PBKDF2), cria backup automático do SQLite antes de migrações/reset e valida o SHA-256 das releases antes de extrair.
- **Interface Action-Cut offline (PT-BR / EN-US) + atalhos de teclado:** Cabeçalho único de `56px` em 6 abas (`01 Início`, `02 Personagens`, `03 Endgame`, `04 Gacha`, `05 Farm`, `06 Conta`) com energia viva no seletor `ZZZ` | `Genshin` | `HSR`, acento sólido único por tela, escala tipográfica em 5 níveis, selos somente em exceções, Build Inspector abrindo no veredito com peças em `3×2`, busca rápida **`Ctrl+K` / `Cmd+K`**, atalhos (`1–6`, `Q`/`E`, `Z`/`G`/`H`, `/`, `←`/`→`, `Alt`), 11 Web Components **Sakuga VFX** locais, **DOMPurify** offline, fontes WOFF2 locais e troca de idioma em tempo real.

---

## 2. Como funciona o cálculo de Roll Value (RV)

### 2.1 Conta básica e pesos (`RV_FORMULA_VERSION = 2`)

A fórmula **v2** (`calculators/grading.py`) calcula o teto de substatus considerando apenas os atributos pedidos pelo guia, sem forçar peso máximo de CRIT em suportes, e usa uma única função de nota (`score_to_grade`) em todas as telas. Para cada substatus, o Roll Value divide o valor obtido na peça pela rolagem máxima de um item 5★ / Rank S:

```text
RV_substatus = valor_obtido / rolagem_maxima_5_estrelas
Nota_da_peca = soma(RV_substatus * peso_W)
```

Pesos `W` de acordo com a prioridade da build:
- **Prioridade 1:** `1.00`
- **Prioridade 2:** `0.85`
- **Prioridade 3:** `0.70`
- **Prioridade 4:** `0.55`
- **Prioridade 5:** `0.40`
- **Outros substatus:** `0.30`
- **Atributos planos (Flat):** ATQ, Vida e DEF planos recebem `50%` do peso do respectivo atributo percentual se ele estiver na lista de prioridade.

### 2.2 Atributo principal

- **Recomendado pela build:** `+40%` de bônus base na nota da peça.
- **Alternativa viável:** `+24%` de bônus base.
- **Incompatível:** `0%` de bônus.
- **Peças de atributo fixo (Flor/Pluma no Genshin, Cabeça/Mãos no HSR, Discos 1/2/3 no ZZZ):** `30%` fixo + `70%` vindo dos substatus.

### 2.3 Nota geral da build e escala

```text
Nota_geral = soma(Nota_das_pecas_equipadas) / total_de_espacos
```
*(6 espaços em HSR e ZZZ; 5 espaços em Genshin Impact.)*

| Nota | Pontuação | Resumo |
| :---: | :---: | :--- |
| **SSS** | `>= 90.0%` | Rolagens quase perfeitas nos substatus certos |
| **SS** | `75.0% - 89.9%` | Muito bem investido, quase sem desperdício |
| **S** | `60.0% - 74.9%` | Pronto para endgame |
| **A** | `45.0% - 59.9%` | Funciona bem, dá para melhorar aos poucos |
| **B** | `30.0% - 44.9%` | Peças de transição |
| **C** | `15.0% - 29.9%` | Atributos principais ou substatus errados |
| **D** | `< 15.0%` | Vale trocar assim que possível |

### 2.4 Tabela de rolagens máximas 5★ / Rank S

#### Honkai: Star Rail (Relíquias e Ornamentos Planos 5★)

| Substatus | Mínima | Média | Máxima (1.0 RV) |
| :--- | :---: | :---: | :---: |
| **Taxa Crítica** | 2.59% | 2.91% | 3.24% |
| **Dano Crítico** | 5.18% | 5.83% | 6.48% |
| **VEL** | 2.00 | 2.30 | 2.60 |
| **Efeito de Quebra** | 5.18% | 5.83% | 6.48% |
| **Taxa de Acerto de Efeito (EHR)** | 3.45% | 3.88% | 4.32% |
| **Resistência a Efeito (RES)** | 3.45% | 3.88% | 4.32% |
| **ATQ% / Vida%** | 3.45% | 3.88% | 4.32% |
| **DEF%** | 4.32% | 4.86% | 5.40% |
| **ATQ Plano / DEF Plano** | 17.00 | 19.15 | 21.30 |
| **Vida Plana** | 33.80 | 38.05 | 42.30 |

#### Genshin Impact (Artefatos 5★)

| Substatus | Mínima | Média | Máxima (1.0 RV) |
| :--- | :---: | :---: | :---: |
| **Taxa Crítica** | 2.72% | 3.30% | 3.89% |
| **Dano Crítico** | 5.44% | 6.61% | 7.77% |
| **Recarga de Energia** | 4.53% | 5.51% | 6.48% |
| **Proficiência Elemental** | 16.32 | 19.82 | 23.31 |
| **ATQ% / Vida%** | 4.08% | 4.96% | 5.83% |
| **DEF%** | 5.10% | 6.20% | 7.29% |
| **ATQ Plano** | 13.62 | 16.54 | 19.45 |
| **Vida Plana** | 209.13 | 253.94 | 298.75 |
| **DEF Plana** | 16.20 | 19.68 | 23.15 |

#### Zenless Zone Zero (Discos de Drive Rank S)

*(No ZZZ os passos de roll são fixos — sem variância aleatória entre mínimo, médio e máximo.)*

| Substatus | Mínima | Média | Máxima (1.0 RV) |
| :--- | :---: | :---: | :---: |
| **Taxa Crítica** | 2.40% | 2.40% | 2.40% |
| **Dano Crítico** | 4.80% | 4.80% | 4.80% |
| **ATQ% / Vida%** | 3.00% | 3.00% | 3.00% |
| **DEF%** | 4.80% | 4.80% | 4.80% |
| **Proficiência de Anomalia** | 9.00 | 9.00 | 9.00 |
| **Perfuração Plana (PEN)** | 9.00 | 9.00 | 9.00 |
| **ATQ Plano** | 19.00 | 19.00 | 19.00 |
| **Vida Plana** | 112.00 | 112.00 | 112.00 |
| **DEF Plana** | 15.00 | 15.00 | 15.00 |

### 2.5 Contagem de procs de substatus (`+1` a `+5`)

Cada substatus exibe quantos upgrades extras recebeu além da rolagem inicial (`+0` não mostra badge para evitar ruído visual):

| Procs | Cor da Tag | Significado |
| :---: | :--- | :--- |
| **`+1`** | Cinza | 1 upgrade após o valor inicial |
| **`+2`** | Azul | 2 upgrades |
| **`+3`** | Roxo | 3 upgrades |
| **`+4` / `+5`** | Dourado | 4 ou 5 upgrades no mesmo substatus |

- **Genshin Impact & Honkai: Star Rail:** Ao sincronizar com o HoYoLAB, a contagem exata vem do campo oficial `times` da API (normalizado para 0-based no Genshin e 1-based no HSR) e fica salva em `character_relics.sub_stats_procs`. Peças já existentes antes do re-sync usam estimativa determinística limitada pelos intervalos `[min, max]` da raridade e pelo teto de upgrades da peça (`+5` em 5★, `+4` em 4★, `+3` em 3★).
- **Zenless Zone Zero:** Como os Discos de Drive não têm variância aleatória por rolagem, os procs são calculados de forma exata pelos passos fixos do jogo — ex. Rank S: `2.4%` Taxa CRIT, `4.8%` Dano CRIT/DEF%, `3.0%` ATQ%/PV%, `9` Prof. Anomalia/Perfuração, `19` ATQ Plano, `112` PV Plano e `15` DEF Plana (escalados para Rank A e Rank B).

---

## 3. Arquitetura

```mermaid
graph TD
    UI["Frontend Vanilla (HTML5 / CSS3 / ES6+ + Sakuga VFX)"] -->|REST / SSE| API["FastAPI (server.py)"]
    API --> Routers["routers/"]
    Routers -.-> Schemas["schemas/ (Pydantic v2)"]
    Routers --> Services["services/"]
    Routers --> Updater["updater.py & version.py"]
    Services --> DB[("SQLite (hoyo_app.db)")]
    Services --> Static["Cache offline (static_data/)"]
    Services --> Vault["Cofre local (core/security.py)"]
    Services --> Scrapers["scrapers/ (curl_cffi / Playwright)"]
    Scrapers --> Ext["HoYoLAB / Prydwen / Enka"]
```

- **Backend:** Python 3.10+, FastAPI, Pydantic v2, Uvicorn, `httpx`, `packaging`, cálculos separados em `calculators/`.
- **Scrapers:** `curl_cffi`, BeautifulSoup4, `genshin`, `rapidfuzz`, Playwright.
- **Banco e arquivos:** SQLite (16 tabelas em [docs/db_schema.md](docs/db_schema.md), schema v11 com migrações numeradas e backup automático pré-migração, `sync_runs`, chaves compostas com `game_id`, `endgame_cycle_history` e `base_stats_json`) + JSONs em `static_data/`.
- **Build Windows:** `pyinstaller`, `pystray`, `Pillow`, pipeline em [.github/workflows/release.yml](.github/workflows/release.yml).
- **Frontend:** HTML5, CSS3 (`:root` + `static/css/`), módulos ES6 em `static/js/modules/` e Web Components **Sakuga VFX** em `static/vendor/sakuga-vfx/`.

---

## 4. Instalação para desenvolvedores

Requisitos: Python 3.10+, Git e Chromium (via Playwright).

```bash
git clone https://github.com/Lacas0010/Cabeca_de_Droid.git
cd Cabeca_de_Droid

python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux / macOS:      source .venv/bin/activate

pip install -r requirements-desktop.txt
playwright install chromium

python main.py
```

Abra `http://127.0.0.1:8000` no navegador.

Para gerar o executável Windows localmente em `dist/Cabeca_de_Droid-Windows-x64.zip`:

```bash
python build.py
```

---

## 5. Hospedagem própria (Self-Hosted)

### 5.1 Systemd (Linux)

O script cria o `venv`, instala `requirements.txt` e registra o serviço a partir de [scripts/cabeca-de-droid.service](scripts/cabeca-de-droid.service). Ele espera o projeto em `~/Cabeca_de_Droid`:

```bash
cd ~/Cabeca_de_Droid
bash scripts/setup_service.sh --print-unit   # mostra o serviço sem instalar
bash scripts/setup_service.sh
```

`HOST=tailscale` escuta em `127.0.0.1` e no IP do Tailscale. Outros aparelhos só alteram dados com PIN; defina o primeiro no terminal do servidor com `venv/bin/python scripts/set_pin.py` e reinicie o serviço.

Para HTTPS, use `sudo tailscale serve --bg 8000`. Com domínio próprio, há um modelo de proxy em [scripts/nginx-cabeca-de-droid.conf](scripts/nginx-cabeca-de-droid.conf).

`GET /healthz` informa o estado do banco e a idade do último sync de cada jogo. Ele responde `503` quando o banco não abre e `"status": "degraded"` quando um sync falhou ou tem mais de 36 horas.

O servidor não instala navegador. Cole os cookies do HoYoLAB na aba Configurações.

### 5.2 Docker

```dockerfile
FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl git && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000
CMD ["python", "main.py", "--host", "0.0.0.0", "--port", "8000", "--no-browser"]
```

```bash
docker build -t cabeca-de-droid .
docker run -d -p 8000:8000 -v $(pwd)/hoyo_app.db:/app/hoyo_app.db cabeca-de-droid
```

---

## 6. Parâmetros de linha de comando (CLI)

| Parâmetro | Tipo | Padrão | O que faz |
| :--- | :---: | :---: | :--- |
| `--host` | `str` | `127.0.0.1` | Endereço de escuta (`0.0.0.0` libera na rede local). |
| `--port` | `int` | `8000` | Porta HTTP. |
| `--lan` | `flag` | `False` | Atalho para `--host 0.0.0.0`. |
| `--no-browser` | `flag` | `False` | Não abre o navegador ao iniciar. |
| `--no-tray` | `flag` | `False` | Desativa o ícone na bandeja do Windows. |

---

## 7. Principais rotas da API

| Método | Rota | O que retorna / faz |
| :--- | :--- | :--- |
| `GET` | `/api/overview` | Resumo de contas, energia e elenco dos 3 jogos. |
| `GET` | `/api/roster/{game_id}` | Lista de personagens com notas de build, RV e `substats_detail` (procs `+1..+5`). |
| `GET` | `/api/build/{game_id}/{char_name}` | Peças com procs (`substats_detail`), `weapon_info`, `sets_detail` e rastros/talentos do personagem. |
| `GET` | `/api/compare/{game_id}/{char_name}` | Comparação canônica da build com o guia recomendado e valores reais do Gráfico Radar. |
| `POST` | `/api/sync/{game_id}` / `/api/sync/all` | Sincroniza elenco e dados locais em segundo plano. |
| `GET` | `/api/endgame/reset-radar` | Radar Unificado de Resets (7 modos endgame por urgência, Diário/Semanal e Virada de Banners Ativos). |
| `GET` | `/api/endgame/{game_id}` | Progresso, todas as câmaras do Abismo Piso 12, ciclos, AV, `Cost`/RV por lado, tempo oficial, chefes/buffs e cronograma. |
| `GET` | `/api/endgame/{game_id}/analytics` | Histórico paginado, diff entre ciclos, `team_cost`/RV, MVPs, núcleos, banco de reservas 5★ e mapa de chefes. |
| `POST` | `/api/endgame/hsr/simulate-av` | Simulador de Action Value / Speed Tuning HSR (`Vonwacq`, `Águia 4p`, `DDD S1–S5` e alertas de breakpoint). |
| `GET` | `/api/endgame/team-match/{game_id}` | Sugestões de times, substitutos, afinidade com ciclo ativo e pareamento sem conflito (`Lado 1 + Lado 2`). |
| `GET` | `/api/strategy/account-gaps/{game_id}` | Pontos fracos de elementos e funções na conta. |
| `GET` / `POST` | `/api/gacha/current-banners` & `/sync` | Consulta ou atualiza os banners ativos do Prydwen. |
| `GET` | `/api/gacha/defaults/{game_id}` | Pity atual, garantido e defaults do simulador. |
| `POST` | `/api/gacha/calculate` | Simulação de gacha (10 mil execuções). |
| `POST` | `/api/gacha/simulate-roadmap` | Simulação Monte Carlo 10k em fila (2–4 alvos com carryover e cashback). |
| `POST` | `/api/gacha/forecast/calculate` | Projeção de tiros até banners futuros. |
| `GET` / `POST` | `/api/gacha/goals` | Lista e salva metas de banners no SQLite. |
| `GET` / `POST` | `/api/gacha/tracker/{game_id}` & `/import` | Histórico paginado de Saltos/Orações/Sinais e importação multi-formato (UIGF/SRGF/CSV). |
| `GET` | `/api/gacha/tracker/{game_id}/analytics`, `/cross-analysis` & `/collection` | Telemetria SVG profunda, cruzamento ROI `Gacha × RV × Endgame` e coleção agregada. |
| `GET` | `/api/farming/today` | Domínios abertos hoje e prioridade de farm. |
| `GET` | `/api/trash/{game_id}` | Peças candidatas a descarte. |
| `GET` | `/api/relics/craft-recommendations/{game_id}` | Recomendações para Resina Automodeladora, Elixir e Sintetizador. |
| `GET` | `/api/luck/{game_id}` | Índice de sorte, God Roll e Cursed Roll da conta. |
| `GET` | `/api/notes` | Daily Notes completo (energia, horário exato de lotação, comissões, expedições, bule, SU/DU, locadora, etc.). |
| `GET` | `/assets/{icons,resources,endgame}/{file}` | Cache local automático de ícones oficiais (Caminhos, Armas, Especialidades, Recursos e Modos Endgame). |
| `POST` | `/api/checkin/run` | Roda o check-in diário do HoYoLAB. |
| `GET` | `/api/briefing/today` | Resumo diário dos 3 jogos. |
| `GET` | `/healthz` | Estado do SQLite e idade do último sync de cada jogo (`503` se banco indisponível; `degraded` se falha ou > 36h). |
| `GET` / `POST` | `/api/history/{game_id}`, `/snapshots/{snapshot_id}` & `/snapshot` | Timeline paginada, detalhes por snapshot e criação manual de snapshot. |
| `GET` | `/api/codes` & `/history/{game_id}` | Códigos ativos e histórico de resgates. |
| `GET` | `/api/proxy_image` | Proxy local com cache e redimensionamento WebP. |
| `GET` / `POST` | `/api/static-data/status` & `/sync` | Status e atualização dos JSONs de `static_data/`. |
| `GET` / `POST` | `/api/updater/check`, `/start`, `/status` | Checagem, download e progresso do auto-updater. |
| `POST` | `/api/system/heartbeat` & `/disconnect` | Controle de abas abertas para fechar o `.exe` ao encerrar. |

---

## 8. Bibliotecas usadas no frontend

Todas ficam empacotadas em `static/vendor/` para rodar sem depender de CDN:
- **[Sakuga VFX](https://github.com/finktheartist/sakuga-vfx)**: Web Components animados.
- **DOMPurify** (`static/vendor/dompurify/`): sanitização de HTML no cliente.
- **FontAwesome**, **Marked.js** e fontes **Inter** e **Outfit**.

---

## 9. Licença, testes e segurança

- **Licença:** [MIT](LICENSE).
- **Testes:** Pull requests para `main` devem passar em `python -m unittest discover tests`. Lint/tipagem opcionais estão em [pyproject.toml](pyproject.toml). Veja [CONTRIBUTING.md](CONTRIBUTING.md).
- **Segurança:** Detalhes sobre DPAPI, AES-256 e reporte de falhas estão em [SECURITY.md](SECURITY.md).

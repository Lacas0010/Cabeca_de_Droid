# Auditoria das ferramentas de cálculo — Cabeça de Droid

Data: 23/12/2026 · Branch: `ux/overhaul-2026-12` · Modo: somente leitura (este arquivo é a única escrita no projeto)

**Base testada:** Genshin 92 personagens / 305 peças, HSR 68 / 321, ZZZ 39 / 139, mais 293 guias `.md`, os `meta_data_*.json` e o `static_data/`.

**Método:** os scripts rodaram numa cópia do código, dos guias e do banco (backup em modo `ro`), com a rede bloqueada. O banco real só foi aberto com `mode=ro`.

**Marcação:** `[D]` = comprovado rodando nos dados da conta. `[L]` = identificado por leitura de código.

**Ressalva sobre o HSR:** o UID ativo de HSR no banco está errado (CALC-P0-01). Para medir Team Matcher e consistência entre telas, usei na cópia o UID que tem os 68 personagens.

## 0. Progresso da execução

- [x] B0 · Isolar testes e reparar o banco real — `2f0651a`
- [x] B1 · Descarte seguro — `dea4d72`
- [x] B2 · Leitura única de status — `d3bf483`
- [x] B3 · Guia por ID e catálogos — `c3308c0`
- [x] B4 · Nota RV, letra única e versão da fórmula — `3ca0f77`
- [x] B5 · Breakpoints por função e AV exato — `efee053` + complemento `ce197c0`
- [x] B6 · Custos e materiais em static_data — `e9739c2`
- [x] B7 · Farm e Síntese — `c2c14a8`
- [x] B8 · Lacunas, Team Matcher e Luck Index — `ca9e6c7`
- [x] B9 · Guias, metas e banners — `b11d451`

## Resumo

1. **A suíte de testes grava no banco real.** O UID ativo de HSR virou um UID de teste, sem nenhum personagem. No estado atual, o Team Matcher de HSR vê 0 de 68 personagens.
2. **O Descarte manda reciclar peça com o main stat do guia.** Das 6 peças marcadas como LIXO, pelo menos 3 são falso positivo. Todas estão equipadas.
3. **O Desbravador (Euforia) é avaliado com o guia de Harmonia.** A Taxa CRIT de 32,4% no Corpo, main que o guia certo pede, recebe 5,6.
4. **Os Breakpoints leem 0 de Proficiência e 0% de Acerto de Efeito** em todo personagem de ZZZ e HSR. Jane tem 377 AP e a tela mostra "0 AP".
5. **O Sandbox lê errado 56% das linhas de status** (2.143 de 3.801).
6. **O Farm preenche material desconhecido com um chute por elemento.** Varesa (Natlan) aparece no domínio de Inazuma.

O que está sólido: contagem de procs, resolução das suas armas e conjuntos, timeline de Action Value e nota numérica igual entre as telas.

---

## 1. Painel de saúde das ferramentas

| Ferramenta | Genshin | HSR | ZZZ | Status | Principal gargalo |
|---|---|---|---|---|---|
| Guias `.md` raspados | 67 de 132 sem seção de subs | 651 `( de eficácia)` vazios em 71 guias | Texto híbrido PT/EN | Parcial | Parser e tradução deixam buracos |
| Extração `meta_data` | Subs inferidos em 67 guias | 8009 com guia errado; `EFF RES%` perdido em 12 guias | OK na amostra | Parcial | Colisão de ID e tokens não reconhecidos |
| Comparador de Equipamentos | Armas e sets da conta 100% | 100% | 100% | Confiável | Só 10 nomes de guia sem ID em 1.681 |
| Benchmark Radar | Sem benchmark próprio do guia | Corda de ERR nunca fecha 119,44% | OK | Parcial | Alvos genéricos e arredondamento |
| Breakpoints | CRIT 1:2 reprova 51 de 56 | EHR sempre 0%; SPD cobra 134 de todos | AP sempre 0; Impacto cobrado de DPS | Quebrado | Rótulos abreviados não reconhecidos |
| Nota RV | Viés contra lista curta de subs | Viés de CRIT em suporte | Passo de roll errado | Enviesado | Peso de CRIT forçado e tabela do ZZZ |
| Procs `+1..+5` | OK | OK | OK | Confiável | Fallback difere em 5 peças de 765 |
| Consistência entre telas | Número igual, letra diferente | Idem | Idem | Parcial | 3 escalas de letra no código |
| Luck Index | Peça sem upar vira Cursed | Idem | Idem | Enviesado | Não considera nível nem raridade |
| Farm diário | Livro errado e "aberto hoje" falso | Sombra Estagnada igual para todos | Passiva no máximo vira pendência | Quebrado | Material preenchido por default |
| Descarte | 5 marcadas, 3 falsos positivos | 1 marcada; lixo real passa | 0 marcadas; lixo real passa | Quebrado | Regra só olha main de HP%/DEF% |
| Síntese | Ordem ignora ganho real | Idem | Idem | Enviesado | Foco de endgame vence tudo |
| Ascensão | XP 31% abaixo | XP acima até o Nv. 40 | XP 2× acima | Quebrado | Tabelas estimadas e livro de 20.000 para todos |
| Team Matcher | Funciona, 5 arquétipos | 0% hoje por causa do UID | Afinidade sempre 0 | Parcial | Poucos arquétipos, só 2 lados |
| Simulador de AV | — | Timeline correta | — | Parcial | Buff `%` aplicado sobre VEL total |
| Lacunas da conta | Sempre 100 | Sempre 100 | Sempre 100 | Quebrado | Faltam caminhos, especialidades e elementos novos |
| Sandbox de troca | Vida% vira flat | ATQ, PV e Quebra ignorados | ATQ e PV ignorados; PEN vira Recarga | Quebrado | Parser de linha próprio e incompleto |
| Catálogos `static_data` | Columbina como Pyro | OK para o roster | Anby duplicada | Parcial | Entradas de teste e IDs repetidos |

---

## 2. Prova de mesa (3 personagens por jogo)

| Personagem | Guia pede | `meta_data` extraiu | Nota | Comparador | Farm / Descarte / Síntese |
|---|---|---|---|---|---|
| **Clorinde** (GI, DPS CRIT) | ATQ% / Electro / CRIT | Igual | 71,3 S | Mains corretos; arma tier 2; set tier 1 | Talentos / não / não |
| **Kokomi** (GI, suporte) | HP% / Hydro / Cura; subs ER, HP% | Igual, só 2 subs | 41,0 B | 3 mains fora: Recarga, Vida, Vida | Talentos e build / **Cálice como LIXO** / 1ª da fila |
| **Nefer** (GI, recente) | EM / EM / CRIT | Igual | 72,7 S | Tudo certo; set tier 1 | Talentos / não / não |
| **Acheron** (HSR, DPS CRIT) | Corpo de Taxa CRIT, ATQ% | Igual | 65,8 S | Corpo de Dano CRIT fora do guia. Breakpoint cobra **67% de EHR** de uma DPS | não / não / não |
| **Ruan Mei** (HSR, suporte) | HP/DEF, VEL, ERR ou Quebra | Igual | 67,7 S | Mains válidos; ERR 100% contra 119,44%, alerta correto | Rastros / não / não |
| **Desbravador** (HSR, Euforia) | Corpo CRIT, VEL 160+, CRIT 80–100% | **Guia de Harmonia:** HP/DEF, Quebra 150–250% | 43,7 B | Corpo CRIT é `ideal` no Comparador e vale 5,6 na nota | Build / não / 1º da fila pedindo **Quebra** |
| **Ye Shunguang** (ZZZ, DPS CRIT) | ATQ% ou Dano CRIT / PEN% / ATQ% | Igual | 70,0 S (75,1 SS com roll correto) | Tudo certo. Breakpoint pede Disco 6 de Impacto | Habilidades / não / não |
| **Astra Yao** (ZZZ, suporte) | ATQ% / ATQ% / Recup. ou ATQ%; ATQ% > ATQ flat | Perdeu o ATQ flat | 49,5 A | Mains certos | Habilidades e build / não / 3ª da fila |
| **Jane** (ZZZ, Anomalia) | AP / PEN% / Maestria | Igual | 71,0 S | Radar lê 377 AP e aprova. **Breakpoint lê 0 AP** | Habilidades / não / não |

---

## 3. Achados priorizados

### CALC-P0 — erro matemático ou risco real

#### CALC-P0-01 `[D]` Testes gravam no banco real e trocaram a conta ativa de HSR
- **Onde:** `tests/test_auto_redeem_suite.py` (`setUp` e `test_codes_rest_endpoints`), `database.py:19`, `tests/__init__.py`.
- **Exemplo:** `active_accounts` de HSR aponta para `70***88`, UID que só existe nesse teste. A gravação é de hoje, 14:33:51, antes do primeiro script desta auditoria (14:37). Os 68 personagens e as 321 peças estão em `60***77`.
- **Efeito:** `get_roster_data("hsr")` volta vazio. O Team Matcher mostra 7 times com 0%; com o UID certo seriam 7 times entre 75% e 100%. A Galeria disfarça o problema porque cai no `roster_data_hsr.json`. O histórico de códigos tem 8 registros desse UID: `AUTOTEST1` e `AUTOTEST2`, da suíte, e 6 códigos reais com status `error`.
- **Risco extra:** o `setUp` apaga do histórico real todo código que comece com `STARRAIL`, `TEST`, `AUTO`, `EXPIRED` ou `MANUAL`. `STARRAILGIFT` é um código de verdade.
- **Causa raiz:** `DATABASE_NAME` aponta para o banco do projeto e nada isola a suíte. Outros 5 arquivos usam o banco sem isolamento visível: `test_daily_farm_order`, `test_daily_notes`, `test_endgame_boss_buff`, `test_gacha_forecast`, `test_pagination`.
- **Correção:** em `tests/__init__.py`, definir `CABECA_DE_DROID_DATA_DIR` para um diretório temporário antes de importar `database`, e falhar se o caminho for o real. Tratar UID ativo que não existe em `game_accounts` como inválido e usar `_resolve_fallback_active_uid`. Reparar o UID e os 8 registros desse UID depende da sua autorização, com backup antes.
- **Até corrigir:** não rode `unittest discover` nesta pasta.

#### CALC-P0-02 `[D]` Descarte marca como LIXO peça com o main do guia
- **Onde:** `build_calculator.py:4040-4063`.
- **Resultado sobre as 765 peças:**

| Jogo | LIXO | Coringa | Neutra |
|---|---|---|---|
| Genshin | 5 | 187 | 113 |
| HSR | 1 | 156 | 164 |
| ZZZ | 0 | 54 | 85 |

- **Todas as marcadas como LIXO:**

| Peça | Nota | Avaliação |
|---|---|---|
| Nilou, Cálice Vida 46,6% | 53,6 A | **Falso positivo:** main pedido pelo guia |
| Nilou, Tiara Vida 46,6% | 61,1 S | **Falso positivo:** main pedido pelo guia |
| Dehya, Cálice Vida 46,6% | 49,8 A | **Falso positivo:** guia aceita HP%. A justificativa diz "sem recarga", mas a peça tem Recarga 5,2% |
| Kokomi, Cálice Vida 46,6% | 37,9 B | Duvidoso: fora do guia, mas é peça 5★ em uso |
| Diona, Areia 4★ | 41,9 B | Aceitável: 4★ |
| Lynx, Botas PV 43,2% | 37,9 B | Duvidoso: em uso numa curandeira |

- **Lixo real que passou:**

| Peça | Nota |
|---|---|
| Lucy, Disco 5 Nv. 0 Éter 7,5% | 4,4 |
| Anby, Disco 5 DEF 12% | 10,9 |
| Soukaku, Disco 6 DEF 48% | 18,5 |
| Yanqing e Serval, Cordas Nv. 0 | 0,0 |
| Peças 4★ de Asta e Grace | — |

- **Causa raiz:** só um main `hp_pct` ou `def_pct` com até 1 sub útil vira lixo, o que mira justamente quem escala em HP/DEF. A regra ignora usuário, slot, guia, nota, raridade e nível. `all_useful_mains` é calculado e não é usado. O teste `"er" in main_stat` protege qualquer chave que contenha "er", como `anomaly_mastery`.
- **Correção:** calcular a melhor nota da peça entre os guias do mesmo jogo e slot. Marcar LIXO só se ela não servir a ninguém. Peça equipada recebe "Trocar", nunca "Converter em EXP". Gerar o motivo a partir dos subs reais.

#### CALC-P0-03 `[D]` Desbravador Euforia (8009) usa o guia de Harmonia
- **Onde:** `build_calculator.py:187-194`, `597` e `773`; `_resolve_guide_id` em `generate_meta_json_from_markdown` (~2767); `meta_comparator.py:131-174`.
- **Exemplo:** `trailblazer • elation` e `trailblazer • harmony` resolvem para o ID 8009, e o segundo sobrescreve o primeiro. Corpo de Taxa CRIT 32,4% recebe 5,6; Botas de ATQ, 11,4. A Síntese manda fazer Corda de Quebra.
- **Contradição entre telas:** com o roster lido do SQLite, Comparador e Radar usam o guia de Euforia e marcam o Corpo como `ideal`. Nota, Farm e Síntese usam Harmonia.
- **Mesma classe de erro:** os dois guias de 7 de Março resolvem para o ID 1224.
- **Correção:** resolver Desbravador e 7 de Março por ID e Caminho. Gravar as formas sem ID próprio com chave separada. A geração do JSON deve falhar quando dois guias não preliminares disputarem o mesmo ID.

#### CALC-P0-04 `[D]` Breakpoints leem 0 de AP e 0% de EHR para todos
- **Onde:** `calculators/stat_breakpoints.py`, blocos `ehr = _parse_val` e `ap = _parse_val`.
- **Exemplo ZZZ:** Jane tem 377 AP e aparece "0 AP, faltam 420". Miyabi tem 274, também 0. São 6 falsos alertas em 6 agentes checados.
- **Exemplo HSR:** Cisne Negro tem 146,3% de EHR, acima da meta de 120%, e aparece com 0%. Kafka tem 79,3% para meta de 28%. São 12 alertas com valor zerado.
- **Causa raiz:** a tela envia `Prof. Anomalia` e `Acerto Efeito`. A lista só aceita a forma por extenso.
- **Correção:** usar `normalize_stat_name`, que já reconhece essas formas, em vez de lista própria. Status ausente deve sumir da tela, não virar 0.

#### CALC-P0-05 `[D]` Sandbox lê errado 2.143 de 3.801 linhas de status
- **Onde:** `services/simulation_service.py`, `parse_stat_line` (~95).
- **Exemplos:**

| Linha real | O Sandbox entende |
|---|---|
| `ATQ: 14.6%`, `PV: 8.2%`, `Quebra: 5.8%` | nada |
| `Vida: 4.1%` | 4,1 de HP flat |
| `DEF: 5.4%` | 5,4 de DEF flat |
| `Acerto Efeito: 4.3%` | Recarga |
| `Perfuração: 9` | +9% de Recarga |
| `Dano Éter (30%)` | 30% de Recarga |

- **Na prática:** ao trocar o Cálice da Furina, saiu Vida flat 508 e entrou Vida 5,8%. O delta mostrado foi "HP −502,2".
- **Também não faz:** não converte `%` usando o status base e não recalcula o bônus ao quebrar 4p ou fechar 2p. A resposta não avisa isso.
- **Correção:** trocar `parse_stat_line` pelo normalizador canônico. Aplicar `%` sobre a base do personagem, incluindo a arma. Recontar conjuntos antes e depois e mostrar os bônus perdidos e ganhos.

#### CALC-P0-06 `[D]` Tabelas de ascensão não batem com o jogo
- **Onde:** `build_calculator.py:2845-2872`, `2919` e fórmula de talentos em ~3600-3652.

| Item | App | Referência |
|---|---|---|
| Genshin 1→90, XP | 5.800.000 (290 livros) | 8.362.650 (≈ 415 livros + 11 menores) |
| Genshin 1→90, Mora | 2.090.000 | 2.093.400 — OK |
| Genshin, talento 1→10, livros roxos | 24 | 38 |
| Genshin, talento 1→10, Mora | 1.350.000 | 1.652.500 |
| Genshin, talento 1→10, material semanal | 8 | 6 |
| ZZZ 1→60, XP | 1.800.000 (90 livros) | 900.000 (300 registros de 3.000) |
| ZZZ 1→60, Dennys | 600.000 | 800.000 |
| HSR 1→40, XP | 600.000 | 502.000 |

- **Fontes:** [Gameranx](https://gameranx.com/features/id/324008/article/genshin-impact-everything-you-need-to-get-to-level-90/), [Icy Veins ZZZ](https://www.icy-veins.com/zenless-zone-zero/agent-leveling), [ONE Esports](https://www.oneesports.gg/zenless-zone-zero/exp-level-60-investigator-log/), [GameWith HSR](https://gamewith.net/honkai-starrail/article/show/38406), [Game8](https://game8.co/games/Genshin-Impact/archives/301699).
- **Não verificado:** o total de HSR 1→80 e o material semanal de 6 vieram do meu conhecimento, sem tabela aberta que confirme.
- **Causa raiz:** números estimados escritos no código. `xp / 20000` vale para os 3 jogos, mas o registro do ZZZ dá 3.000. A energia considera só chefe, então Genshin 80→90 mostra 0 de energia.
- **Correção:** extrair as tabelas por scraper para `static_data/`, com valor de livro por jogo e custo por raridade. Os limites 90, 80 e 60 estão corretos.

#### CALC-P0-07 `[D]` Farm preenche material desconhecido com chute
- **Onde:** `static_data_manager.py:253` (livro por elemento), `337` (chefe semanal), `393` (Sombra Estagnada), `449` e `472` (ZZZ).
- **Genshin:** 22 dos seus 92 personagens não têm livro no manifesto. Varesa recebe "Luz Celeste" (Inazuma); o livro dela é [Conflito](https://www.destructoid.com/genshin-impact-varesa-ascension-and-talent-materials/), de Natlan. Escoffier e Skirk recebem "Resistência", de Mondstadt, só por serem Cryo.
- **Columbina:** está como Pyro no manifesto e Hydro no banco. O chute sai do elemento errado e aponta livro, chefe e especialidade de Pyro.
- **HSR:** 63 dos 68 não têm chave de Sombra Estagnada nem de Eco da Guerra. Todos caem em "Relâmpago Primitivo" e "Monstro dos Sonhos". Desbravador, Aha e Gilgamesh também recebem o Cálice da Destruição.
- **ZZZ:** 19 dos 39 usam o emblema da Seção 6 por default ou ficam sem nome. Velina (Vento) recebe chip Físico.
- **Correção:** extrair os materiais por ID via scraper. Sem dado, mostrar "material não identificado" e deixar fora do plano de energia.

### CALC-P1 — diagnóstico distorcido

#### CALC-P1-01 `[D]` Nota do ZZZ usa faixa de roll que não existe
- **Onde:** `build_calculator.py:1018-1027`. A tabela correta já está em `ZZZ_EXACT_ROLL_STEPS`, linha 1034.
- **Exemplo:** o cálculo divide Taxa CRIT por 3,0 e Dano CRIT por 6,0, mas o jogo dá 2,4 e 4,8 fixos. Cada roll de CRIT vale 0,8. ATQ flat usa 15 em vez de 19 e vale 1,27. A melhor peça de slot fixo possível chega a 88,1, então SSS não existe no ZZZ.
- **Medido com o passo certo:** Miyabi 68,2 → 75,5; Ye Shunguang 70,0 → 75,1; Yixuan 59,5 → 66,3; Dialyn 63,8 → 70,0. Quem escala em AP quase não muda (Jane 71,0 → 69,9). Hoje nenhum agente chega a SS; com a correção, 2 chegam.
- **Correção:** gerar `GAME_ROLL_SPECS["zzz"]` a partir de `ZZZ_EXACT_ROLL_STEPS`.

#### CALC-P1-02 `[D]` Suporte com lista curta de subs perde nota
- **Onde:** `build_calculator.py:1800-1840`.
- **Exemplo:** o guia da Mona e o da Faruzan extraem só `er`. Uma Areia de Recarga perfeita da Mona tem teto de 40,0, porque ER não pode repetir como sub e nada mais pontua. Mona fica com 36,0 B, Kokomi 41,0, Faruzan 43,0.
- **Causa raiz:** o divisor assume 3,5 rolls úteis mesmo sem sub válido, e os demais subs têm peso 0.
- **Correção:** calcular o teto real da peça para aquele guia e normalizar por ele. Sem sub útil possível, avaliar só main, nível e raridade.

#### CALC-P1-03 `[D]` Qualquer menção a CRIT vira prioridade máxima
- **Onde:** `build_calculator.py:1646-1649`.
- **Exemplo:** Bronya e Sparkle pedem VEL e Dano CRIT; a Taxa CRIT, que o guia não cita, recebe peso 1,0. Jean, Kazuha, Shenhe e Charlotte têm Taxa CRIT em último e ela vale tanto quanto o primeiro sub. Afeta 26 personagens de Genshin, 26 de HSR e 5 de ZZZ.
- **Correção:** respeitar a ordem do guia. Igualar os dois CRIT só quando o guia trouxer empate ou os dois lado a lado. Preservar `=` e `>=` na extração.

#### CALC-P1-04 `[D]` Metade dos guias de Genshin tem subs deduzidos do main
- **Onde:** `_infer_genshin_substats`, dentro de `generate_meta_json_from_markdown` (`build_calculator.py:2504`).
- **Medição:** 67 guias não têm a seção de subs, e 25 desses personagens têm peças na sua conta (Ganyu, Ayaka, Navia, Yelan, Xingqiu, entre outros). Testei a dedução nos 65 guias que têm a seção: ela acerta o primeiro sub em 36 e o conjunto completo em 16. Para Furina, Escoffier e Columbina, coloca CRIT na frente de Recarga.
- **Correção:** raspar os subs que faltam. Enquanto não houver, exibir "subs estimados" ao lado da nota.

#### CALC-P1-05 `[D]` Breakpoints cobram meta de função errada
- **Onde:** `calculators/stat_breakpoints.py`.
- **CRIT 1:2:** reprova 51 de 56 builds em Genshin, 40 de 52 em HSR e 18 de 22 em ZZZ. Inclui Vaga-lume e Rappa (Quebra), Velina (Anomalia) e Dan Heng Permansor Terrae (sustain). A Alvorada aparece com "Falta Dano CRIT", mas o guia pede 200% de Taxa CRIT em combate.
- **Impacto:** 19 de 22 agentes recebem "falta Disco 6 de Impacto%". Miyabi, Ellen e Ye Shunguang são DPS; Dialyn, que é stunner, tem 129 para meta de 130.
- **EHR:** Acheron recebe meta de 67% só por ser da Inexistência.
- **SPD:** Castorice tem 87 e o guia pede menos de 95. O Radar aprova e o Breakpoint cobra +33.
- **Favonius:** cobra 40% de Taxa CRIT de 20 personagens quando a arma é só uma opção do guia, sem checar se está equipada.
- **Correção:** só criar breakpoint com meta no guia. CRIT 1:2 só para quem tem Taxa e Dano CRIT entre os três primeiros subs. Favonius só com a arma equipada.

#### CALC-P1-06 `[D]` "Aberto hoje" falso no Farm de Genshin
- **Onde:** `build_calculator.py:3736-3741` e `3152`; `services/farming_service.py:117`.
- **Exemplo:** hoje é quarta. Tartaglia, Aloy, Sucrose, Amber, Barbara e Diona aparecem no domínio Liberdade como aberto, mas ele abre segunda e quinta. São 32 personagens nessa situação.
- **Causa raiz:** se falta nível ou arma, `farmable_today` vira verdadeiro para tudo, inclusive talento.
- **Listas fixas:** uma segunda fonte diverge do manifesto para Citlali, Xianyun, Kachina (abertos segunda e quinta) e Ifa (terça e sexta).
- **Correção:** separar `talent_open_today` de `world_open_today`. Remover as listas de `is_genshin_farmable_today` e usar só `domain_days`.

#### CALC-P1-07 `[D]` Farm recomenda quase todo o roster, sem prioridade real
- **Onde:** `build_calculator.py:3570` (nível máximo) e `4274+` (ordem do dia); `farm_energy_config` em `4201`; `services/farming_service.py:134-147`.
- **Alvos:** 91 de 92 em Genshin, 40 de 68 em HSR e 39 de 39 em ZZZ.
- **ZZZ:** a Passiva Principal vai até o nível 7, mas o app usa máximo 12. Todo agente fica pendente para sempre.
- **Ordem do dia:** segue a ordem do roster. Citlali (S) e Linnea (SS) vêm primeiro em Genshin; Kokomi (B) não aparece.
- **Energia:** as corridas são fixas por tipo (2×20, 2×30, 1×40), sem relação com o material que falta. A conta de "quantas cabem" está certa para esses custos. O plano mistura 12 personagens de HSR numa única "Sombra Estagnada".
- **"Nv. 80 ➔ Nv. 80":** não encontrei nenhum caso; o texto só aparece com nível pendente.
- **Correção:** ordenar por foco de endgame, nota e quanto falta. Calcular corridas pela quantidade faltante dividida pelo drop médio. Usar o máximo por tipo de habilidade.

#### CALC-P1-08 `[D]` Síntese não busca o maior ganho
- **Onde:** `calculators/account_strategy.py:1302-1306`.
- **Exemplo HSR:** entram Sparxie (Corda, 46,1) e Vaga-lume (Corda 65,2, já com o main certo). Ficam de fora Pela (Esfera 8,9), 7 de Março (Corda 21,6) e Bailu (Corda 24,0).
- **Exemplo ZZZ:** o texto manda guardar o item para Disco 6 de Impacto, mas nenhuma das 5 recomendações é essa. Em Genshin, sugere refazer a Areia de ATQ% da Nicole, que já é ATQ% com 65,0.
- **Causa raiz:** a ordenação põe o foco de endgame, depois raridade e só no fim a nota. O ganho em si não entra na conta.
- **Correção:** para cada peça, calcular nota esperada menos nota atual, com peso pela raridade do main. Foco vira multiplicador, não filtro. Não recomendar slot com main certo e nota acima de 60.

#### CALC-P1-09 `[D]` Luck Index confunde peça sem upar com azar
- **Onde:** `build_calculator.py:2150-2420`.
- **Exemplo:** os três "Cursed Roll" são peças 4★ quase sem uso: Diona, Cálice 4★ Vida 6,3% (9,5); Asta, Corda 4★ DEF 6,9% (19,5); Grace, Disco 6 ATQ 5% (9,4). A mais sortuda de Genshin é a Prune, com uma única peça.
- **Métrica saturada:** `rv_pct` marca 100% em 295 de 305 peças de Genshin, 303 de 321 de HSR e 125 de 139 de ZZZ.
- **Correção:** só avaliar 5★ com todos os upgrades. Comparar com o esperado pelos rolls da peça. Exigir ao menos 3 peças para o ranking de personagem.

#### CALC-P1-10 `[D]` Lacunas da conta dá nota 100 para os 3 jogos
- **Onde:** `calculators/account_strategy.py:329` (`_ELEMENT_META`) e `_load_dynamic_archetype_catalog`.
- **Fora da cobertura:** Remielle (Lumiflux, gravada como `ELEMENT_300`) e Velina (Vento) não contam em elemento nenhum. Armeiro fica fora de todos os grupos. Em HSR, 42 personagens do manifesto não entram em grupo nenhum, incluindo Hyacine e Noite Eterna (Recordação) e Sparxie (Euforia). Não há grupo de Recordação, Euforia nem Ruptura.
- **Falsos positivos:** Nilou aparece como sustain; Fischl e Xiangling, como DPS principal.
- **Correção:** criar grupos a partir do Caminho ou especialidade do manifesto. Normalizar `ELEMENT_300` antes de contar. Contar como montado só com nível e nota mínima, não só nível.

#### CALC-P1-11 `[D]` Team Matcher cobre pouco e mede afinidade errada
- **Onde:** `services/team_matcher_service.py:303` (afinidade), `344` (pares), `402` e ~509 (prontidão).
- **Afinidade:** soma pontos quando o elemento do time coincide com o dos personagens que você já usou no ciclo, não com a fraqueza do inimigo. No ZZZ dá 0 nos 5 times.
- **Prontidão:** com o UID certo, os 7 times de HSR aparecem prontos, mas o contador diz 2. `is_ready` não olha nível.
- **Substitutos:** para Trailblazer Harmonia no time de Super Break, sugere Yukong primeiro, mesmo você tendo Fugue Nv. 80. Todo o roster de Genshin é classificado como DPS.
- **Pares:** sempre 2 lados, sem formato de 3. O par de HSR sugerido junta um time de Memory of Chaos com um de Pure Fiction. A troca sem conflito funciona.
- **Correção:** usar fraquezas do ciclo, parear dentro do mesmo modo, aceitar N lados e escolher substituto por função e arquétipo.

#### CALC-P1-12 `[D]` Simulador de AV infla buff de VEL%
- **Onde:** `calculators/action_value.py:63` e `196`.
- **Exemplo:** VEL base 102 com +32 de flat e buff de 30% deveria dar 164,6. O app calcula 174,2, porque aplica o `%` sobre o total.
- **Vonwacq:** adianta 40% mesmo com 95 de VEL. O efeito exige 120.
- **O que bate:** 133,3 → 1 ação e 133,4 → 2 ações no Ciclo 0; 142,9 → 5 ações em 3 ciclos; 160 → 4 em 2 ciclos; 200 → 3 no Ciclo 0. Vonwacq 40%, Águia 25% e DDD S5 24% estão corretos.
- **Correção:** receber VEL base e flat separadas e condicionar o Vonwacq a 120 de VEL.

### CALC-P2 — inconsistência e higiene

#### CALC-P2-01 `[D]` Mesma nota, letra diferente
- **Onde:** `build_calculator.py:1870-1885` (oficial), `3036-3050` (otimizador), `services/simulation_service.py` `map_score_to_grade`, `database.py:1060-1066` (snapshot).
- **Exemplo:** Furina 78,1 é SS na Galeria e S no Sandbox. Ellen 46,3 é A e C. Cyrene 79,9 é SS e vira S+ no histórico. O Sandbox diverge em 45 de 65 personagens de Genshin, 49 de 57 de HSR e 22 de 24 de ZZZ.
- **O número é igual** entre Galeria, Inspector e snapshot, sem nenhuma diferença nos 3 jogos.
- **Correção:** uma função única `score_to_grade`.

#### CALC-P2-02 `[D]` Corda de ERR nunca atinge a meta
- **Onde:** `calculators/benchmark_radar.py:1100-1127`.
- **Exemplo:** Robin, Robin Summeretto, Sparkle, Gepard e Pela têm 119,4%, valor já arredondado pelo HoYoLAB. A meta é 119,44% e o status fica em "perto".
- **Correção:** tolerância de 0,1 em status percentual.

#### CALC-P2-03 `[D]` Texto quebrado nos guias
- **Onde:** `scrapers/scraper_prydwen.py:959`, `971` e `983`.
- **Exemplos:** `( de eficácia)` vazio 651 vezes em 71 guias de HSR (Gallagher 19, Welt 18). "Ataque Básicoers" 3 vezes em `hsr/guias/astra_yao.md`. "Ataque DMG" em Robin e Burnice, "Ataque Boost" em Caesar.
- **Genshin:** a seção Observações traz texto da aba de estatísticas do Enka. Não achei "Regen. Energia Rate" nem seção vazia.
- **Correção:** omitir o parêntese sem porcentagem e proteger os termos de jogo antes de traduzir.

#### CALC-P2-04 `[D]` Tokens de status perdidos na extração
- **Onde:** `build_calculator.py`, aliases em ~1398-1406.
- **Exemplo:** `EFF RES%` não é reconhecido em 12 guias de HSR (Huohuo, Fu Xuan, Sunday, Tingyun, Sparkle). `CRIT` sozinho some no guia da Loba Prateada. Astra Yao (ZZZ) perde o ATQ flat.
- **Correção:** adicionar os aliases e registrar em log todo token não reconhecido.

#### CALC-P2-05 `[D]` Lixo e duplicatas nos catálogos
- **ZZZ:** 15 entradas sem ID no manifesto (`phoenix3.x`, `roxynew`, `kafkahsr`, `robinhsr`...). `anby` e `anby_soldier_0` dividem o ID 1011, e `hoyolab_mappings.json:226` liga 1011 à Soldier 0. O guia da Anby na conta está correto.
- **Genshin:** três personagens "(Teste)", 12 IDs duplicados por apelido, Columbina como Pyro e Aloy como 4★. `character_elements.json` tem Nefer como Hydro; ela é Dendro.
- **Guias:** `zzz/guias/anby` é um arquivo vazio, sem extensão e fora do Git. `alvorada.md` é preliminar, cita Velocidade num guia de ZZZ e convive com o oficial `sunbringer.md`. O JSON usa o oficial.
- **Cobertura:** nenhum personagem da conta está sem `meta_data` ou mapeamento. Faltam no manifesto por ID apenas Viajante e Manequina. Falta a arma "Travessuras à Luz de Vela" em `weapon_rarities.json`.
- **Correção:** validar o manifesto no sync: ID único, sem sufixo de versão ou teste, elemento conferido com o HoYoLAB.

#### CALC-P2-06 `[D]` Ícones 404
- **Onde:** `static_data/current_banners.json:110` e seguintes.
- **Exemplo:** 8 imagens de banner não existem em `assets/` (Gilgamesh, Rin, Archer, Saber e cones). Ícones de manifestos, efeitos, elementos, funções e recursos existem todos.
- **Correção:** baixar no sync e só gravar o caminho se o arquivo existir. Os ícones externos (Enka, GitHub) não foram testados, porque a rede estava bloqueada.

#### CALC-P2-07 `[D]` Radar de Genshin não usa metas do guia
- **Onde:** `meta_comparator.py:443`.
- **Exemplo:** as 132 entradas de Genshin não têm benchmarks extraídos. As metas vêm de `character_benchmarks.json` e de faixas por função, e a tela não diz isso.
- **Correção:** extrair as metas do guia e rotular as derivadas como "referência".

#### CALC-P2-08 `[L]` Dados voláteis fixos no código
- **Onde:** `build_calculator.py:2845` (ascensão), `3079` (`FARM_CALENDAR`), `3136` (dias de livro), `187-214` (Desbravador).
- **Causa raiz:** contraria a regra 5 do projeto e explica parte dos P0 e P1.
- **Correção:** mover para `static_data/` alimentado por scraper.

### CALC-P3 — evolução

- **P3-01 `[L]` Nível da peça:** guardar o nível da relíquia. Hoje uma Corda de ERR Nv. 0 (3,1%, Yanqing) recebe crédito cheio de main.
- **P3-02 `[L]` Ganho esperado:** usar uma única métrica de "ganho provável" em Farm, Síntese e Descarte.
- **P3-03 `[L]` Status em combate:** somar passivas e conjuntos conhecidos antes de comparar com metas `in combat`.
- **P3-04 `[L]` Times dinâmicos:** montar times pelas sinergias dos guias em vez dos 17 arquétipos atuais.
- **P3-05 `[L]` Listas do Descarte:** mostrar mais que 15 itens. Hoje aparecem 15 de 187 coringas em Genshin.

---

## 4. Plano de correção em blocos

Um commit por bloco. Os testes usam `unittest`, mocks de rede e banco temporário.

| Bloco | Cobre | Entrega | Testes principais |
|---|---|---|---|
| **B0 · Isolar testes** | P0-01 | Banco temporário na suíte; UID órfão ignorado | Suíte não altera o hash do banco real; UID inexistente cai no fallback |
| **B1 · Descarte seguro** | P0-02, P3-05 | Regra por melhor nota entre guias; equipada nunca vira EXP | Nilou e Dehya fora do LIXO; Disco 5 da Lucy e Disco 6 da Soukaku sinalizados |
| **B2 · Leitura única de status** | P0-04, P0-05, P2-02, P2-04 | Um normalizador para Breakpoints, Sandbox e extração | Jane 377 AP; Cisne Negro 146,3%; `Vida: 4.1%` como `hp_pct`; 119,4% aprova |
| **B3 · Guia por ID** | P0-03, P2-05 | Desbravador e 7 de Março por Caminho; manifesto validado | 8009 usa Euforia; dois guias no mesmo ID falham |
| **B4 · Nota RV** | P1-01, P1-02, P1-03, P2-01 | Rolls do ZZZ, teto por guia, pesos do guia, letra única | Miyabi 75,5; Areia de ER perfeita da Mona acima de 90; Furina igual em toda tela |
| **B5 · Breakpoints por função** | P1-05, P1-12 | Metas só do guia; VEL base e flat separadas | Acheron sem EHR; Castorice sem +33; 102 base, 32 flat e 30% = 164,6 |
| **B6 · Custos e materiais** | P0-06, P0-07, P2-08 | Scraper de custos e materiais em `static_data/` | Genshin 8.362.650 XP; ZZZ 300 registros; Varesa em Conflito; sem dado, sem chute |
| **B7 · Farm e Síntese** | P1-06, P1-07, P1-08 | Rotação real, corridas por falta, ordem por ganho | Liberdade fechado na quarta; Passiva 7 completa; Pela antes de Vaga-lume |
| **B8 · Estratégia e sorte** | P1-09, P1-10, P1-11 | Grupos novos, N lados, Luck só com peça completa | Remielle em Lumiflux; peça 4★ não vira Cursed; pares do mesmo modo |
| **B9 · Guias e ícones** | P1-04, P2-03, P2-06, P2-07 | Scraper sem buracos, subs reais em Genshin, banners baixados | Sem `( de eficácia)`; guia válido não é sobrescrito por retorno vazio |

**Ordem:** B0 primeiro, porque os outros blocos exigem rodar a suíte. B1 e B2 em seguida, pelo risco e pelo alcance. B3 vem antes de B4, para a nota ser recalibrada com o guia certo. B6 vem antes de B7.

**Impacto visível:** B4 muda as notas da conta inteira. O histórico guarda notas da fórmula antiga, então a Linha do Tempo vai mostrar um salto sem mudança de peça. É preciso marcar a versão da fórmula ou recalcular os snapshots.

**Decisões pendentes:**
1. Aprovar os blocos e a ordem.
2. Autorizar o reparo do banco real no B0, com backup: UID ativo de HSR e os 8 registros ligados a ele no histórico de códigos (2 de teste, 6 códigos reais com erro).
3. Escolher entre marcar a versão da fórmula ou recalcular o histórico no B4.

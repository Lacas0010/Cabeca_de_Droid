# Propostas de UX: Cabeça de Droid

Data: 2026-12-23 · Branch `audit/fixes-2026-12` (`1cd0a9d`) · Nenhum arquivo do app foi alterado.

**Como foi avaliado.** Playwright em 1920×1080, 1366×768 e 390×844, só com requisições GET. HSR foi percorrido em todas as abas. O inspetor foi visto com Acheron (HSR) e Anastasya (Genshin). Alturas e contagens foram medidas em 1366×768, salvo indicação, e mudam conforme os dados da conta.

**Escalas.** Impacto: ●○○ a ●●●. Esforço: **P** (CSS e pouco JS), **M** (um módulo), **G** (vários módulos ou backend).

---

## 0. Progresso da execução

Branch `ux/overhaul-2026-12`. O hash de cada bloco entra no commit do bloco seguinte.

- [x] **X1** Cabeçalho único, orçamento de dourado e escala tipográfica (UX-11, UX-01, UX-02) · `ceea4cb`
- [x] **X2** Só a exceção ganha selo e carregando não é zero (UX-05, UX-08) · `7c1d8bc`
- [x] **X3** Início por jogo e HUD vivo (UX-12, UX-19) · `2d03928`
- [x] **X4** Filtros em uma linha e card com peça fraca (UX-03, UX-04) · `1140230`
- [x] **X5** Inspetor por diagnóstico (UX-13) · `85917d4`
- [x] **X6** Endgame: retrato, Montar times e gráficos (UX-10, UX-14, UX-06) · `c5732cc`
- [x] **X7** Gacha: Planejar em uma tela (UX-15) · `2098147`
- [x] **X8** Farm, Descarte, Linha do Tempo, Luck Index e Conta (UX-16, UX-17, UX-07, UX-09, UX-18) · `8c3c03b`
- [x] **X9** Assinatura Action-Cut (UX-20, UX-21, UX-22, UX-23) · `5c834bb`

---

## 1. Raio-X honesto

1. **Cada aba monta o topo em uma ordem.** Personagens usa banner, ferramentas, sub-abas e filtros. Gacha usa banner e sub-abas. Farm e Tier List põem as sub-abas antes do banner. Endgame não tem banner. O olho precisa reaprender onde ficam os controles a cada troca.
2. **O topo custa caro e informa pouco.** Na Galeria, o primeiro personagem começa em y=453 de 768: 59% da tela são controles. O banner diz "Honkai: Star Rail", que o HUD já mostra.
3. **O dourado virou cor de fundo.** No Início do HSR, ele marca jogo ativo, aba ativa, Sincronizar, idioma, barras laterais, selos, títulos e contadores. Quando tudo é acento, a ação principal não se destaca.
4. **O estado normal grita tanto quanto o problema.** "Meta OK" aparece em 5 de 6 atributos, "FORTE" em 7 de 7 elementos e "Sem alterações" em todos os cards visíveis da Linha do Tempo. A exceção, que é o que você procura, disputa atenção com a confirmação.
5. **As telas mostram o inventário antes da resposta.** Descarte abre com peças marcadas "MANTER". No inspetor, as peças começam a 999px dentro de uma área visível de 654px, depois de 18 traços.
6. **A resposta está repartida entre abas irmãs.** O Comparador diz qual slot está errado, mas a peça está em "Sua Build". O Team Matcher sugere o time, mas não o envia ao Planejador. Pity, recursos e chance ficam em três sub-abas do Gacha.
7. **Não há escala tipográfica.** O código tem 27 valores de `font-size` em px. Em Lacunas, 12 tamanhos aparecem na mesma dobra, e entre 11 e 14px existem seis degraus que o olho não separa.

---

## 2. Cardápio

### Prateleira A: alto impacto, baixo esforço

#### UX-01 · Orçamento de dourado
- **Tela/Fluxo:** global, começando pelo HUD e pelo Início.
- **O que incomoda hoje:** `PT`, `Sincronizar`, `HSR` e `01 Início` têm o mesmo preenchimento sólido. Idioma pesa tanto quanto a navegação.
- **Proposta concreta:** preenchimento sólido só para a aba ativa e para **uma** ação principal por tela. Jogo ativo passa a texto claro com filete inferior de 2px. Idioma e Sincronizar ficam em grafite com borda; Sincronizar só acende enquanto roda ou se os dados estiverem velhos. Barra lateral de 3px só em item que pede ação.
- **Base/Padrão:** regra 60-30-10; efeito Von Restorff (o item isolado é o lembrado).
- **Impacto × Esforço:** ●●● × P

#### UX-02 · Cinco tamanhos de texto
- **Tela/Fluxo:** global.
- **O que incomoda hoje:** 11, 11.5, 12, 12.5, 13, 13.5 e 14px convivem no mesmo bloco. Parece desalinho, não hierarquia.
- **Proposta concreta:** tokens `--fs-label: 11px`, `--fs-body: 13px`, `--fs-title: 16px`, `--fs-stage: 22px`, `--fs-hero: 40px`. Cada bloco pode ter um único `hero`. Números usam `tabular-nums` e alinham à direita. Marca-d'água fica fora da escala. Migrar uma aba por vez.
- **Base/Padrão:** escala modular; densidade do Linear, que separa níveis por peso e cor antes de tamanho.
- **Impacto × Esforço:** ●●● × M

#### UX-03 · Filtros da Galeria em uma linha
- **Tela/Fluxo:** `02 Personagens → Galeria`.
- **O que incomoda hoje:** elemento, Caminho e raridade ocupam três caixas empilhadas (cerca de 140px), com três botões "Todos" acesos dizendo que nada está filtrado.
- **Proposta concreta:** uma linha só com ícones de elemento e Caminho, sem texto, com o nome no tooltip e no `aria-label`. "Todos" some; clicar de novo desmarca. Raridade vai para o botão `Filtros`. "Baixar ZIP" e "Escopo" vão para um menu `⋯`. No mobile, a linha rola na horizontal.

```
ANTES  [Todos os Elementos][Fogo][Gelo][Físico]...
       [Todos os Caminhos][Destruição][A Caça]...
       [Todas as Raridades][5★][4★]
DEPOIS (♨ ❄ ◆ ≋ ϟ ◉ ✦) │ (9 ícones de Caminho) │ [Filtros] [Ordem ▾]   68
```
- **Base/Padrão:** Lei de Hick; filtros por ícone já usados nos próprios jogos e no Fribbels.
- **Impacto × Esforço:** ●●● × P

#### UX-04 · Card da Galeria que aponta a peça fraca
- **Tela/Fluxo:** `02 Personagens → Galeria`.
- **O que incomoda hoje:** "Nível 80" quebra em duas linhas e se repete em quase todos. O Caminho aparece cortado ("Inexi…", "Reco…"). Falta o dado que faria você abrir o card.
- **Proposta concreta:** nível só aparece quando está abaixo do cap. Caminho vira só ícone. O rodapé recebe 6 traços, um por slot (5 no Genshin), coloridos pela nota da peça, com a pior mais baixa. `getWorstPieceScore` já faz esse cálculo para a ordenação "Pior Peça".

```
ANTES                 DEPOIS
┌───────────┐         ┌───────────┐
│S       E1 │         │S       E1 │
│  retrato  │         │  retrato  │
│ ϟ Acheron │         │ ϟ◎Acheron │
│Nível  Ine…│         │ ▆ ▆ ▂ ▆ ▆ ▅ │ ← Corpo é o elo fraco
└───────────┘         └───────────┘
```
- **Base/Padrão:** sparkline e data-ink ratio (Tufte); reconhecimento em vez de memorização (Nielsen #6).
- **Impacto × Esforço:** ●●● × M

#### UX-05 · Só a exceção ganha selo
- **Tela/Fluxo:** Comparador Meta, Lacunas, Linha do Tempo, Farm.
- **O que incomoda hoje:** selos verdes repetidos escondem o vermelho. No Farm, os 10 primeiros itens têm "P1" e "~160".
- **Proposta concreta:** atributo dentro da meta mostra número e barra em cinza-claro, sem selo. Fora da meta mantém vermelho com o delta. Em Lacunas, "FORTE" sai e só "Fraco" ou "Descoberto" ganha selo. No Farm, valor igual em toda a lista sobe para o cabeçalho do grupo.
- **Base/Padrão:** gestão por exceção; processamento pré-atentivo de cor.
- **Impacto × Esforço:** ●●● × P

#### UX-06 · Gráficos com leitura própria
- **Tela/Fluxo:** `03 Analytics` e `04 Analytics`.
- **O que incomoda hoje:** o SVG estica junto com a tela, e o texto dos eixos cresce até ficar maior que os títulos. No Endgame, 3 pontos ocupam cerca de 560px de altura em 1920, com rótulos crus como `h_67c4841a` e `2028`. No pity, a legenda "WIN · LOSS · GARANT." não mostra as cores.
- **Proposta concreta:** altura fixa de 220px e texto de 11px reais, com o `viewBox` calculado pela largura do contêiner. Eixo X com data ou nome curto da temporada. Valor escrito no último ponto. Legenda com amostra de cor. Com menos de 4 ciclos, trocar o gráfico por uma linha: `11 → 9 → 9 ciclos`.
- **Base/Padrão:** Tufte (data-ink, rótulo direto); small multiples.
- **Impacto × Esforço:** ●●○ × P

#### UX-07 · Linha do Tempo sem "Sem alterações"
- **Tela/Fluxo:** `06 → Linha do Tempo`.
- **O que incomoda hoje:** a tela compara os dois últimos snapshots, feitos com 15 minutos de diferença, e lista 68 personagens sem mudança. São 15.607px de altura. O seletor diz "#72 e #73"; o título, "#204 → #207".
- **Proposta concreta:** ligar "Apenas com alterações" por padrão. Comparar o mais recente com o último snapshot **diferente**. Se nada mudou: `Nada mudou desde 23/12 09:03 · [Comparar com 7 dias atrás]`. Usar uma numeração só.
- **Base/Padrão:** defaults úteis; relação sinal/ruído (Nielsen #8).
- **Impacto × Esforço:** ●●● × P

#### UX-08 · Carregando não é zero
- **Tela/Fluxo:** Histórico do Gacha, Simulador e skeletons em geral.
- **O que incomoda hoje:** durante a carga, o Histórico mostra "0 invocações", "0 conquistados" e "SEM DADOS", como se o histórico tivesse sumido. O Simulador exibe "0.0%" em verde antes de rodar. Os skeletons são arredondados e viram cards chanfrados.
- **Proposta concreta:** barra de skeleton no lugar do número até a resposta chegar. "SEM DADOS" só após confirmação de conta vazia. Simulador mostra `—`. Skeleton herda o `clip-path` e a altura do card final. Toast de erro sai do ícone de "check" (`showToast` é chamado sem `"error"` em `gacha_sim.js:2095`) e oferece "Tentar de novo".
- **Base/Padrão:** visibilidade do estado do sistema (Nielsen #1).
- **Impacto × Esforço:** ●●○ × P

#### UX-09 · Linha densa para rankings
- **Tela/Fluxo:** `05 → Luck Index` e `02 → Estatísticas`.
- **O que incomoda hoje:** o ranking gasta cerca de 78px por pessoa e a tela chega a 8.441px. Barras de 1.190px para comparar 83% com 81% não ajudam. Em Estatísticas, dois donuts pequenos ficam longe das legendas.
- **Proposta concreta:** linha de 36px em duas colunas, com barra de 160px e marca na média da conta. Mostrar os 10 primeiros e os 5 últimos, com expansão. Donuts viram barras horizontais ordenadas.

```
 1 Cyrene    ██████████████┊█  83,1   │  53 …
 2 Cipher    █████████████▉┊   81,7   │  57 Asta  █████     ┊  35,2
                           ┊ média 62,7
```
- **Base/Padrão:** Cleveland & McGill (comprimento alinhado é lido melhor que ângulo); tabelas do Akasha.
- **Impacto × Esforço:** ●●○ × P

#### UX-10 · Retrato limpo no Endgame
- **Tela/Fluxo:** `03 → Ciclo Atual`.
- **O que incomoda hoje:** retrato de cerca de 48px com quatro selos por cima, dentro de um card com três vezes a largura. O rosto fica coberto e sobra vazio dos lados. Estrelas e reset aparecem na aba do modo e de novo no hero.
- **Proposta concreta:** retrato de 88px preenchendo a largura do card. Nota no canto superior, eidolon no inferior. Cone vira miniatura ao lado do nome. "Nv. 80" sai. O hero fica com ciclos como dado principal; estrelas e reset continuam só na aba do modo. Com 3 lados, usar 3 colunas em 1920.
- **Base/Padrão:** Gestalt (figura e fundo); cards do Enka.
- **Impacto × Esforço:** ●●○ × P

---

### Prateleira B: evoluções estruturais

#### UX-11 · Cabeçalho único para as 6 abas
- **Tela/Fluxo:** global.
- **O que incomoda hoje:** pontos 1 e 2 do Raio-X. Banner e sub-abas somam cerca de 135 a 150px antes do conteúdo.
- **Proposta concreta:** uma faixa de 56px com número da aba, sub-abas e ações da tela, sempre nessa ordem. Título e descrição saem; a sub-aba ativa já é o título. A tarja diagonal e o número gigante permanecem, atrás das ações. A faixa fica fixa ao rolar. As etiquetas "UIGF v4" e "10k sim." saem do Gacha.

```
ANTES (Farm)                              DEPOIS (todas as abas)
┌ [Farm][Descarte][Síntese][Luck]  HSR ┐  ┌──────────────────────────────────────┐
└──────────────────────────────────────┘  │05 [Farm][Descarte][Síntese][Luck] ⋯ ╱╱│ 56px
┌ PROGRAMAÇÃO DE FARM DIÁRIO      ╱ 05 ┐  └──────────────────────────────────────┘
│ Calendário de rotação de domínios... │  conteúdo começa em y≈128, não em y≈233
└──────────────────────────────────────┘
```
- **Base/Padrão:** consistência (Nielsen #4); Lei de Jakob; memória espacial dos menus de jogo.
- **Impacto × Esforço:** ●●● × M

#### UX-12 · Início como quadro do dia
- **Tela/Fluxo:** `01 Início`, check-in de 10 segundos.
- **O que incomoda hoje:** a faixa "O que fazer agora" acerta, mas cada jogo ainda aparece em mais quatro blocos: energia, resumo diário, conta e farm. O Radar começa em y=1027 e o Farm do Dia em y=1119, fora da primeira dobra. No mobile são cerca de 6.000px.
- **Proposta concreta:** agrupar por **jogo**, não por tipo de dado. Três colunas com energia, pendências, farm e próximo reset. Tarefa concluída some do primeiro nível. Colunas ordenadas por urgência. Abaixo, uma linha do tempo única com resets e viradas de banner. Perfil, envio ao Discord e nível da conta vão para `⋯`.

```
ANTES                              DEPOIS (cabe em 1366×768)
┌ banner ──────────────────────┐   ┌ ZZZ ── 2 ──┐┌ GENSHIN ─ 3 ┐┌ HSR ── 1 ──┐
├ o que fazer agora ───────────┤   │ 240/240    ││ 200/200     ││ 69/300     │
├ energia (3) ─┬ perfil ───────┤   │ ██████████ ││ ██████████  ││ ███        │
│              ├ resumo (5) ───┤   │ CHEIA      ││ CHEIA       ││ lota 11:45 │
├ contas (3) ──┤               │   │ □ Shiyu 1d ││ □ 5 exped.  ││ □ exped.   │
├ farm do dia ─┼ radar (7) ────┤   │ □ Cavidade ││ □ comissões ││            │
│  (6 passos)  ├ banners (3) ──┤   │ ▸ Alvorada ││ ▸ Citlali   ││ ▸ Bailu    │
└──────────────┴───────────────┘   └────────────┘└─────────────┘└────────────┘
                                   hoje ─┬─ 1d ──── 4d ──── 8d ──── 13d ── 21d →
                                       Shiyu     AS    DA/Teatro  banner  banner
```
- **Base/Padrão:** Gestalt (região comum por jogo); progressive disclosure; visão geral primeiro (Shneiderman).
- **Impacto × Esforço:** ●●● × G

#### UX-13 · Inspetor que começa pelo diagnóstico
- **Tela/Fluxo:** `#build-inspector`, "Sua Build" e "Comparador Meta".
- **O que incomoda hoje:** a primeira dobra mostra arma, 11 status do mesmo tamanho, eidolons e traços já no máximo. As peças ficam 1,5 tela abaixo. "Corpo: Incompatível" e "Taxa CRIT -38,3%" só aparecem na outra aba.
- **Proposta concreta:** faixa de veredito no topo e as 6 peças logo abaixo, em grade 3×2. A peça pior ganha contorno vermelho e o motivo escrito. Substat útil em texto claro, morto em cinza. Status viram lista de 2 colunas, com os da meta primeiro. Traços e eidolons ficam recolhidos em uma linha, abertos por padrão só se houver nível faltando. O Comparador completo continua na segunda aba.

```
ANTES (1ª dobra)                    DEPOIS (1ª dobra)
┌ Arma ─────┐┌ Eidolons ──────┐     ┌ S 65,8 · 82% meta · ▼ Corpo: trocar p/ Taxa CRIT ┐
├ 11 status ┤│ E1 E2 E3 E4 E5 │     ├ Cabeça SS ──┬ Mãos S ─────┬ Corpo A ◄ PIOR ─────┤
│ ATQ  VEL  │├ Traços (18) ───┤     │ CRIT 8,4 ++ │ DCRT 18,7 ++│ main errado: DCRIT  │
│ TXC  DCR  ││ ▪ ▪            │     │ DCRT 11,6 + │ CRIT 3,2    │ ATQ 12,0 ++         │
│ ...       ││ ▪ ▪            │     ├ Bota S ─────┼ Esfera S ───┼ Corda S ────────────┤
└───────────┘└────────────────┘     ├ Status: CRIT 41,7 (80) ▼ · DCRT 240,8 · ATQ ... ┤
   peças: 1,5 tela abaixo           └ ▸ Arma BiS S1   ▸ Eidolons 1/6   ▸ Traços máx. ─┘
```
- **Base/Padrão:** pirâmide invertida; carga cognitiva; Fribbels e Enka mantêm peças e status na mesma vista.
- **Impacto × Esforço:** ●●● × G

#### UX-14 · Do Team Matcher ao Planejador em um clique
- **Tela/Fluxo:** `03 Endgame`.
- **O que incomoda hoje:** o Matcher encontra um par sem conflito, mas só como texto. Você decora 8 nomes e remonta tudo no Planejador, que abre vazio e já exibe "Breakpoints ok". O rascunho não é salvo entre sessões. O par cobre 2 lados, e o ciclo atual do MoC tem 3.
- **Proposta concreta:** uma tela "Montar times" com lados à esquerda e sugestões à direita. Clicar em uma sugestão preenche o lado ativo. Personagem já usado fica apagado com "Lado 1". Rascunho salvo no `localStorage`, por jogo e ciclo. Lado vazio não mostra selo. O simulador de AV abre como painel do lado escolhido.

```
ANTES  [Ciclo][Analytics][Planejador & AV][Team Matcher]
DEPOIS [Ciclo][Montar times][Analytics]
┌ LADO 1  6-cost · S ──────────┬ SUGESTÕES p/ Lado 1 ─────┐
│ Kafka  Cisne  Ruan  Huohuo   │ 100% DoT        [usar]   │
├ LADO 2  ◄ ativo ─────────────┤ 100% Himeko     [usar]   │
│ +      +      +      +       │  75% Acheron    falta 1  │
├ LADO 3 ──────────────────────┤ ── roster livre (64) ──  │
│ +      +      +      +       │ ▪ ▪ ▪ ▪ ▪ ▪ ▪ ▪ ▪ ▪      │
└──────────────────────────────┴──────────────────────────┘
```
- **Base/Padrão:** Lei de Tesler (a complexidade vai para o sistema); reconhecimento em vez de memorização.
- **Impacto × Esforço:** ●●● × G

#### UX-15 · "Dá pra pegar?" em uma tela
- **Tela/Fluxo:** `04 Gacha`, decisão de tiro.
- **O que incomoda hoje:** pity no Histórico, chance no Simulador, recursos e metas no Forecast. O pity já é preenchido sozinho, mas "Invocações Acumuladas" abre em 30 e a calculadora em 0, sem ligação automática nem memória do último valor. "Calcular Projeção" fica a mais de 1.300px do topo.
- **Proposta concreta:** juntar Simulador e Forecast em "Planejar". No topo, uma frase editável com o alvo do banner atual, pity e garantia reais, e saldo lembrado por jogo. O resultado recalcula sozinho 400ms após parar de editar. Distribuição, Roadmap e fontes de renda ficam recolhidos. O padrão é 10 mil simulações, como hoje.

```
ANTES  [Histórico][Analytics][Coleção][Importar][Simulador][Forecast]
DEPOIS [Histórico][Planejar][Coleção][Analytics]            [Importar ↧]
┌──────────────────────────────────────────────────────────────┐
│ Quero [Robin Summeretto ▾] [E0 ▾] em [21 dias ▾]             │
│ Tenho [ 42 ] tiros + ~[ 31 ] até lá · pity 26 · 50/50        │
├───────────────┬──────────────────────────────────────────────┤
│    XX%        │ 0 ───────50/50──────┊tenho 73───────── 180   │
│ de chance     │ garantia total: faltam NN tiros              │
└───────────────┴ ▸ distribuição  ▸ fontes  [Salvar meta] ─────┘
```
- **Base/Padrão:** manipulação direta (Shneiderman); Lei de Tesler; limiar de Doherty na resposta.
- **Impacto × Esforço:** ●●● × G

#### UX-16 · Descarte e Síntese como fila de decisão
- **Tela/Fluxo:** `05 → Descarte` e `05 → Síntese`.
- **O que incomoda hoje:** em Descarte, a conta tem 1 peça para descartar e a tela abre com 15 para manter. Em Síntese, as 5 recomendações do HSR trazem os mesmos quatro substats, em caixas douradas largas, e os motivos saem como "Fecha ATK% >= Regen. Energia Rate em Corda".
- **Proposta concreta:** Descarte abre na lista "Descartar (1)". "Protegidas (156)" vira linha recolhida. Cada item é uma linha com ícone, slot, substats e motivo. Síntese vira uma linha por alvo: personagem, slot, main stat e peça atual com nota. Substats iguais sobem para o cabeçalho.

```
ANTES                                  DEPOIS
[156 coringa]     [1 lixo]             DESCARTAR 1 de 321
▌Medalha ... MANTER                    ▌✕ Corda · DEF · 0 crítico · Asta
▌Grilhões ... MANTER                   ▸ Protegidas 156 (dentro dela, CV 30+)
▌Botas ... MANTER   (15 itens)
... lixo no fim da página
```
- **Base/Padrão:** tarefa antes de inventário; triagem do Linear.
- **Impacto × Esforço:** ●●○ × M

#### UX-17 · Farm por domínio, não por personagem
- **Tela/Fluxo:** `05 → Farm Diário`.
- **O que incomoda hoje:** você gasta energia em **domínios**, mas a visão padrão lista personagens. Com 68 de 68 em foco, o topo traz Arlan e Misha no nível 20. A nota do dia recomenda Túnel de Relíquias, e a lista abaixo mostra ascensão.
- **Proposta concreta:** abrir em "Por domínio", que já existe. Cada linha responde quanto gastar e quem ganha. Começar com foco sugerido nos personagens usados no endgame recente, com aviso visível e botão para trocar. A barra de energia atual mostra quantas corridas cabem hoje.

```
ANTES                                 DEPOIS   energia 240 → 6 corridas
▌P1 Astra Yao  ASC 60/80  D 0%        ▌Cálice Rubro        2×  80  ▸ Bailu, Lingsha
▌P1 Yanqing    ASC 60/80  B 36%       ▌Túnel: Águas Mortas 4× 160  ▸ Acheron (Corpo A)
▌P1 Asta       ASC 70/80  C 27%       ─ sobra 0 ───────────────────────────────
```
- **Base/Padrão:** correspondência com o mundo real (Nielsen #2); redução de escolhas (Hick).
- **Impacto × Esforço:** ●●● × M

#### UX-18 · Aba 06 vira "Conta"
- **Tela/Fluxo:** navegação.
- **O que incomoda hoje:** "Tier List" nomeia só uma das três telas da aba; Lacunas e Linha do Tempo ficam escondidas atrás dela. Estatísticas ocupa uma sub-aba de Personagens para mostrar dois gráficos de distribuição.
- **Proposta concreta:** renomear para `06 Conta`, com Tier List, Lacunas e Linha do Tempo. Os gráficos de Estatísticas entram em Lacunas, ao lado da cobertura elemental. Descarte, Síntese e Luck Index ficam onde estão: todos tratam de peças. Ctrl+K continua achando os nomes antigos.
- **Base/Padrão:** cheiro de informação (Pirolli); rótulo que cobre o conteúdo do grupo.
- **Impacto × Esforço:** ●●○ × P

---

### Prateleira C: assinatura Action-Cut

Todas respeitam o teto de 260ms e viram troca direta em `data-motion="reduced"`.

#### UX-19 · HUD vivo
- **Tela/Fluxo:** seletor de jogo do HUD.
- **O que incomoda hoje:** a energia dos três jogos só existe no Início. O seletor, visível em todas as telas, não informa nada além do jogo ativo.
- **Proposta concreta:** barra de 3px sob cada jogo com a energia atual. Acima de 90% fica âmbar; cheia fica vermelha, com um corte Sakuga único no momento em que lota. Passar o mouse mostra `240/240 · cheia há 2h`. Com UX-12, um número indica pendências.

```
┌────────┬───────────┬────────┐
│  ZZZ   │  GENSHIN  │  HSR   │
│████████│███████████│██░░░░░░│
└──red───┴────red────┴─gold───┘
```
- **Base/Padrão:** HUD de jogo (vida e energia sempre visíveis); visibilidade do estado (Nielsen #1).
- **Impacto × Esforço:** ●●● × M

#### UX-20 · Do retrato ao palco
- **Tela/Fluxo:** Galeria → `#build-inspector`.
- **O que incomoda hoje:** o card some e o inspetor aparece. Não há ligação espacial entre o que foi clicado e o que abriu.
- **Proposta concreta:** o retrato clicado se expande até o palco diagonal em 240ms, no corte da cor do elemento, e a splash entra por cima. Ao fechar, volta ao card de origem. Usar `view-transition-name` só no card clicado; o app já usa `startViewTransition` nas abas. Nas setas, a splash entra pelo lado da navegação.
- **Base/Padrão:** elemento compartilhado (Material Motion); constância de objeto.
- **Impacto × Esforço:** ●●● × M

#### UX-21 · Mesa de comando
- **Tela/Fluxo:** global.
- **O que incomoda hoje:** o Ctrl+K navega bem, mas não executa. Não há tecla para trocar de aba, de jogo ou de sub-aba.
- **Proposta concreta:** `1` a `6` para abas, `Q`/`E` para sub-abas, `Z`/`G`/`H` para o jogo, `/` para a busca da tela e `Tab` no inspetor para alternar Build e Meta só quando o foco estiver na barra de abas. Segurar `Alt` mostra as teclas sobre o HUD. No Ctrl+K, entram ações: "sincronizar HSR", "exportar card Acheron", "criar snapshot". Atalhos ficam inativos com foco em campo de texto.
- **Base/Padrão:** aceleradores (Nielsen #7); Raycast e Linear; `Q`/`E` nas abas de menus de jogo.
- **Impacto × Esforço:** ●●○ × M

#### UX-22 · Palco com contexto
- **Tela/Fluxo:** cabeçalho único (depende de UX-11).
- **O que incomoda hoje:** o canto direito do cabeçalho traz a mesma tarja índigo em todas as telas. É assinatura visual sem informação.
- **Proposta concreta:** recorte diagonal da splash relevante atrás do número: MVP do último ciclo em `03`, alvo do banner em `04`, prioridade do dia em `05`, maior nota em `06`. Opacidade até 35%, só no terço direito, e um rótulo curto: `ALVO · Robin Summeretto · 21d`. Clicar abre o personagem. Sem arte, fica a tarja atual.
- **Base/Padrão:** menus de HSR e ZZZ, em que o elenco ocupa o cenário; teste de relevância (a arte precisa dizer algo).
- **Impacto × Esforço:** ●●○ × M

#### UX-23 · Carimbo de conclusão
- **Tela/Fluxo:** Início, Farm do Dia e endgame.
- **O que incomoda hoje:** marcar um passo só muda um checkbox. Fechar o dia não tem desfecho.
- **Proposta concreta:** ao marcar, um carimbo inclinado bate sobre a linha em 160ms, e ela recolhe. Quando o jogo zera as pendências, a coluna apaga e recebe `DIA FECHADO`. O estado persiste até o reset das 04:00. "Desfazer" fica visível por 5 segundos. Sem som.
- **Base/Padrão:** regra do pico-fim; efeito Zeigarnik; tela de missão cumprida.
- **Impacto × Esforço:** ●●○ × P depois de UX-12, M sozinho

---

## 3. Meu Top 5, em ordem

| # | ID | Por que nesta posição |
|---|---|---|
| 1 | **UX-11** Cabeçalho único | É o que mais denuncia crescimento por partes. Corrige as 6 abas e devolve espaço a todas as propostas seguintes. |
| 2 | **UX-01** Orçamento de dourado | Muda a cara do app com pouco código e faz o cabeçalho novo funcionar. |
| 3 | **UX-13** Inspetor por diagnóstico | É a tela mais importante do produto, e hoje a resposta está 1,5 tela abaixo ou em outra aba. |
| 4 | **UX-12** Início como quadro do dia | Entrega o check-in de 10 segundos sem rolagem. |
| 5 | **UX-19** HUD vivo | Menor custo entre as ideias de assinatura, útil em todas as telas. |

**Ficou de fora por pouco:** UX-15. Tem impacto parecido com UX-12, mas você decide gacha a cada banner e abre o Início todo dia.

**Dependências:** UX-22 precisa de UX-11. UX-23 rende mais depois de UX-12. UX-02 deve acompanhar cada tela redesenhada, para não migrar o mesmo CSS duas vezes.

**Blocos sugeridos:** (1) UX-11 + UX-01; (2) UX-13; (3) UX-12 + UX-19. Quick wins independentes: UX-03, UX-05, UX-07 e UX-08.

---

## 4. Limites desta avaliação

- Resultados que exigem POST (simulação, Forecast, Sandbox, AV e calculadora de ascensão) não foram executados. UX-15 foi avaliada pela tela antes do cálculo.
- ZZZ foi visto só no Início. Genshin, no Início e no inspetor. O layout é compartilhado, mas vale conferir os dois antes de implementar.
- Mobile foi visto em Início, Galeria, Endgame, Gacha, Farm, Tier List e Configurações. O inspetor em 390px não foi aberto.
- Os números dentro dos wireframes "depois" são ilustrativos.

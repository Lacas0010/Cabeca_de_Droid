import re
import unittest
from pathlib import Path
from bs4 import BeautifulSoup


ROOT_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = ROOT_DIR / "static"
CSS_DIR = STATIC_DIR / "css"
MODULES_DIR = STATIC_DIR / "js" / "modules"


class TestRpgUiRevampSuite(unittest.TestCase):
    """Testes de contrato e regressão do revamp UI/UX RPG Fosco de Alto Contraste."""

    # Arquivos já migrados para a escala --fs-*
    TYPE_SCALE_FILES = ("style.css", "css/rpg_revamp.css", "css/rpg_motion.css", "css/endgame_strategy.css", "css/gacha.css",
                        "js/modules/stage_header.js", "js/modules/farming.js", "js/modules/gear_queue.js",
                        "js/modules/account_timeline.js", "js/modules/build_comparator.js", "js/modules/gacha_sim.js",
                        "js/modules/gacha_plan.js", "js/modules/home_now.js", "js/modules/stage_cast.js",
                        "js/modules/shortcuts.js", "js/modules/completion_stamp.js", "js/modules/quick_search.js")

    @staticmethod
    def _own_sources():
        """CSS, HTML e JS do projeto, sem os arquivos de terceiros em vendor/."""
        return [
            STATIC_DIR / "index.html", STATIC_DIR / "style.css", STATIC_DIR / "js" / "app.js",
            *sorted(CSS_DIR.glob("*.css")), *sorted(MODULES_DIR.glob("*.js")),
        ]

    def test_top_hud_global_game_switcher_and_6_tabs_without_native_buttons(self):
        html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("<button", html)

        soup = BeautifulSoup(html, "html.parser")
        self.assertIsNotNone(soup.find(id="top-hud"))
        self.assertIsNotNone(soup.find(id="hud-game-switcher"))
        self.assertIsNotNone(soup.find(id="home-energy-section"))

        game_btns = soup.select("#hud-game-switcher [data-global-game]")
        self.assertEqual([b.get("data-global-game") for b in game_btns], ["zzz", "genshin", "hsr"])

        nav_btns = soup.select("#hud-main-nav [data-hud-tab]")
        self.assertEqual(
            [b.get("data-hud-tab") for b in nav_btns],
            ["home", "characters", "endgame", "gacha", "farm-gear", "tier-history"],
        )

        # Sub-barras e ações de sistema
        for required_id in (
            "farm-gear-subbar",
            "tier-history-subbar",
            "btn-open-quick-search",
            "btn-open-quick-search-mobile",
            "hud-btn-codes",
            "hud-codes-badge",
            "btn-sync-all",
            "api-status-dot",
            "api-status-text",
            "hud-btn-config",
            "hud-btn-help",
            "app-version-badge",
            "btn-check-updates",
            "hud-mobile-drawer",
            "legacy-nav-bridge",
        ):
            self.assertIsNotNone(soup.find(id=required_id), f"Missing HUD/shell element #{required_id}")

    def test_single_stage_header_owns_tabs_subtabs_and_actions(self):
        """UX-11: uma faixa de 56px, fora da rolagem, com número, sub-abas e ações nesta ordem."""
        soup = BeautifulSoup((STATIC_DIR / "index.html").read_text(encoding="utf-8"), "html.parser")
        header = soup.select_one("div.app-container > #stage-header")
        self.assertIsNotNone(header)
        self.assertEqual(
            [" ".join(c.get("class", [])) for c in header.find_all(recursive=False)],
            ["stage-art", "stage-num", "stage-tabs", "stage-actions"],
        )
        tabs = [g["data-stage-tabs"] for g in header.select("[data-stage-tabs]")]
        nav = [b["data-hud-tab"] for b in soup.select("#hud-main-nav [data-hud-tab]")]
        self.assertEqual(tabs, nav + ["codes", "config", "help"])
        self.assertEqual(soup.select(".game-banner, .game-subnav-bar, .hud-context-subbar"), [])
        for group in header.select("[data-stage-actions]"):
            self.assertLessEqual(len(group.select(".is-primary")), 1, group["data-stage-actions"])

    def test_type_scale_tokens_and_migrated_stylesheets(self):
        """UX-02: cinco degraus; nos arquivos migrados, px solto só em marca-d'água (> 60px)."""
        css = (CSS_DIR / "rpg_revamp.css").read_text(encoding="utf-8")
        for token in ("--fs-label: 11px", "--fs-body: 13px", "--fs-title: 16px", "--fs-stage: 22px", "--fs-hero: 40px"):
            self.assertIn(token, css)
        for path in self.TYPE_SCALE_FILES:
            sizes = re.findall(r"font-size: *([0-9.]+)px", (STATIC_DIR / path).read_text(encoding="utf-8"))
            self.assertEqual([s for s in sizes if float(s) <= 60], [], path)

    def test_only_exceptions_get_badges_and_loading_is_not_zero(self):
        """UX-05 e UX-08: normal sem selo; antes da resposta, skeleton ou travessão em vez de zero."""
        html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
        comparator = (MODULES_DIR / "build_comparator.js").read_text(encoding="utf-8")
        self.assertNotIn("comparison-badge match", comparator)
        self.assertNotIn("diff-badge-same", comparator)
        soup = BeautifulSoup(html, "html.parser")
        for stat in ("total-pulls", "total-fives", "avg-pity", "winrate", "main-status"):
            self.assertIsNotNone(soup.select_one(f"#tracker-stat-{stat} > .skeleton-value"), stat)
        self.assertTrue(soup.find(id="tracker-luck-badge").has_attr("hidden"))
        self.assertEqual(soup.find(id="tab-gacha-chance-lbl").text, "—")
        self.assertIn('part", "action"', (MODULES_DIR / "modal.js").read_text(encoding="utf-8"))

    def test_all_critical_dom_ids_preserved(self):
        html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
        soup = BeautifulSoup(html, "html.parser")
        required_ids = [
            "tab-home",
            "home-energy-section",
            "tab-zzz",
            "tab-genshin",
            "tab-hsr",
            "view-gallery-zzz",
            "view-gallery-genshin",
            "view-gallery-hsr",
            "view-endgame-zzz",
            "view-endgame-genshin",
            "view-endgame-hsr",
            "view-teamcard-zzz",
            "view-teamcard-genshin",
            "view-teamcard-hsr",
            "endgame-container-zzz",
            "endgame-container-genshin",
            "endgame-container-hsr",
            "tab-gacha",
            "gacha-view-plan",
            "gacha-view-goals",
            "gacha-view-tracker",
            "tab-farm",
            "tab-trash",
            "trash-view-finder",
            "trash-view-craft",
            "tab-luck",
            "tab-audit",
            "audit-view-tierlist",
            "audit-view-gaps",
            "tab-history",
            "tab-codes",
            "tab-config",
            "tab-help",
            "build-inspector",
            "inspector-overlay",
            "panel-build",
            "panel-compare",
            "quick-search-overlay",
            "modal-export-card",
            "modal-relic-sandbox",
            "modal-farm-char-selector",
            "modal-character-diff-detail",
            "modal-export-diff-card",
            "modal-sakuga-updater",
            "modal-pin-lock",
        ]
        for dom_id in required_ids:
            self.assertIsNotNone(soup.find(id=dom_id), f"Critical ID #{dom_id} missing in index.html")

    def test_matte_rpg_design_tokens_zero_blur_and_motion_css(self):
        rpg_css = (CSS_DIR / "rpg_revamp.css").read_text(encoding="utf-8")
        motion_css = (CSS_DIR / "rpg_motion.css").read_text(encoding="utf-8")
        style_css = (STATIC_DIR / "style.css").read_text(encoding="utf-8")

        # Zero backdrop-filter / blur glassmorphism
        self.assertNotIn("backdrop-filter", rpg_css)
        self.assertNotIn("backdrop-filter", motion_css)
        self.assertNotIn("backdrop-filter", style_css)

        # Tokens por jogo + geometria chanfrada + inclinação + tabular-nums
        for token in (
            'html[data-active-game="hsr"]',
            'html[data-active-game="genshin"]',
            'html[data-active-game="zzz"]',
            "--game-accent:",
            "--game-accent-strong:",
            "--game-accent-muted:",
            "--game-accent-fg:",
            "--game-stripe:",
            "clip-path:",
            "skewX(-10deg)",
            "skewX(10deg)",
            "data-stage-num",
            "tabular-nums",
            'html[data-motion="reduced"]',
            "@media (prefers-reduced-motion: reduce)",
            "::view-transition-old(root)",
            ".endgame-mission-board",
            ".inspector-roster-strip",
            ".day-energy-fill",
            ".hud-energy-fill",
        ):
            self.assertIn(token, rpg_css)

        for motion_tok in (
            ".wipe-blade-accent",
            ".wipe-blade-dark",
            ".rpg-ink-bar",
            ".ins-element-slash",
            ".meta-radar-player-poly",
            ".rpg-stagger-item",
            ".qs-active-highlight",
            'html[data-motion="reduced"]',
            "@media (prefers-reduced-motion: reduce)",
        ):
            self.assertIn(motion_tok, motion_css)

    def test_fullscreen_inspector_strip_and_keyboard_navigation(self):
        html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="inspector-roster-strip"', html)
        self.assertIn('id="btn-ins-prev-char"', html)
        self.assertIn('id="btn-ins-next-char"', html)
        self.assertIn('id="ins-roster-counter"', html)

        roster_js = (MODULES_DIR / "roster.js").read_text(encoding="utf-8")
        self.assertIn("window.filteredRoster", roster_js)
        self.assertIn("renderInspectorRosterStrip", roster_js)
        self.assertIn("navigateInspectorChar", roster_js)
        self.assertIn("ArrowLeft", roster_js)
        self.assertIn("ArrowRight", roster_js)
        self.assertIn("is-cut-in-next", roster_js)
        self.assertIn("is-cut-in-prev", roster_js)

    def test_motion_preference_config_and_i18n_wiring(self):
        html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="cfg-ui-motion"', html)
        self.assertIn('data-i18n="cfg_motion_full"', html)
        self.assertIn('data-i18n="cfg_motion_reduced"', html)

        nav_js = (MODULES_DIR / "navigation.js").read_text(encoding="utf-8")
        self.assertIn("setUiMotion", nav_js)
        self.assertIn("getUiMotion", nav_js)
        self.assertIn("startViewTransition", nav_js)
        self.assertIn("setGlobalGame", nav_js)
        self.assertIn("navigateToHudTab", nav_js)

        sakuga_btn = (STATIC_DIR / "vendor" / "sakuga-vfx" / "button.js").read_text(encoding="utf-8")
        self.assertIn("dataset?.motion === 'reduced'", sakuga_btn)

        i18n_js = (MODULES_DIR / "i18n.js").read_text(encoding="utf-8")
        for key in ("cfg_motion_title", "cfg_motion_full", "cfg_motion_reduced", "hud_nav_home", "hud_nav_characters"):
            self.assertEqual(len(re.findall(rf"\b{key}\s*:", i18n_js)), 2, f"Key {key} must appear in both PT and EN")

    def test_action_cut_motion_module_and_html_hooks(self):
        html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
        soup = BeautifulSoup(html, "html.parser")

        self.assertRegex(html, r"css/rpg_motion\.css\?v=\d+\.\d+")
        self.assertRegex(html, r"css/rpg_revamp\.css\?v=\d+\.\d+")

        # Integridade estrutural: main.main-content e sub-árvores devem permanecer dentro de .app-container
        app_container = soup.select_one("div.app-container")
        self.assertIsNotNone(app_container)
        main_content = app_container.find("main", class_="main-content", recursive=False)
        self.assertIsNotNone(main_content, "main.main-content MUST be a direct child of .app-container (no stray </div>!)")
        for shell_id in ("top-hud", "tab-home", "build-inspector"):
            self.assertIsNotNone(app_container.find(id=shell_id), f"#{shell_id} must stay inside .app-container")
        self.assertIsNotNone(soup.select_one("#rpg-game-wipe .wipe-blade-accent"))
        self.assertIsNotNone(soup.select_one("#rpg-game-wipe .wipe-blade-dark"))
        self.assertIsNotNone(soup.find(id="ins-element-slash"))
        for g in ("genshin", "hsr", "zzz"):
            self.assertIsNotNone(soup.find(id=f"energy-bar-fill-{g}"))
        self.assertGreaterEqual(len(soup.select(".hud-skew-inner")), 9)

        ui_motion = (MODULES_DIR / "ui_motion.js").read_text(encoding="utf-8")
        for fn in (
            "runGameWipe",
            "_wipeSeq",
            "clearTimeout",
            "animateTabTransition",
            "updateInkBar",
            "animateSubview",
            "applyStagger",
            "animateCountUp",
            "setInspectorElementColor",
            "triggerElementSlash",
            "syncQuickSearchHighlight",
            "isReducedMotion",
        ):
            self.assertIn(fn, ui_motion)

        app_js = (STATIC_DIR / "js" / "app.js").read_text(encoding="utf-8")
        self.assertRegex(app_js, r'import "\./modules/ui_motion\.js\?v=\d+\.\d+";')

        comp_js = (MODULES_DIR / "build_comparator.js").read_text(encoding="utf-8")
        self.assertIn("meta-radar-player-poly", comp_js)
        self.assertIn("animateCountUp", comp_js)

    def test_inspector_opens_with_diagnosis(self):
        """UX-13: veredito e peças antes dos status; arma, ranks e traços recolhidos."""
        html = (ROOT_DIR / "static" / "index.html").read_text(encoding="utf-8")
        soup = BeautifulSoup(html, "html.parser")
        panel = soup.find(id="panel-build")
        order = [el["id"] for el in panel.find_all(id=True) if el["id"] in {
            "ins-verdict", "ins-relic-pieces", "ins-equip-slot", "ins-stats-grid", "ins-weapon-fold"}]
        self.assertEqual(order, ["ins-verdict", "ins-relic-pieces", "ins-equip-slot", "ins-stats-grid", "ins-weapon-fold"])
        for fold_id in ("ins-weapon-fold", "ins-ranks-card", "ins-skills-card"):
            fold = panel.find(id=fold_id)
            self.assertEqual(fold.name, "details")
            self.assertFalse(fold.has_attr("open"))
        js = (ROOT_DIR / "static" / "js" / "modules" / "inspector_diagnosis.js").read_text(encoding="utf-8")
        for token in ("is-worst", "is-dead", "pickMainSwap", "placeInspectorEquipment", "/api/compare/"):
            self.assertIn(token, js)
        roster_js = (ROOT_DIR / "static" / "js" / "modules" / "roster.js").read_text(encoding="utf-8")
        self.assertIn("skillsFold.open = skillsMissing.length > 0", roster_js)

    def test_endgame_builds_teams_on_one_screen_with_readable_charts(self):
        """UX-10/14/06: Montar times substitui Planejador e Team Matcher; gráficos não esticam o texto."""
        soup = BeautifulSoup((STATIC_DIR / "index.html").read_text(encoding="utf-8"), "html.parser")
        subs = [el["data-stage-sub"] for el in soup.select('[data-stage-tabs="endgame"] [data-stage-sub]')]
        self.assertEqual(subs, ["current", "tools", "analytics"])
        tools_js = (MODULES_DIR / "endgame_tools.js").read_text(encoding="utf-8")
        for token in ("eg_draft_", "/api/endgame/team-match/", "egt-lock-tag", "data-egt-pair", "data-av-side"):
            self.assertIn(token, tools_js)
        # O nome antigo segue válido para links e buscas salvas
        self.assertIn('subtab === "team_matcher" ? "tools"', (MODULES_DIR / "endgame.js").read_text(encoding="utf-8"))
        frame_js = (MODULES_DIR / "chart_frame.js").read_text(encoding="utf-8")
        self.assertIn("ResizeObserver", frame_js)
        self.assertRegex(frame_js, r"HEIGHT\s*[:=]\s*220")
        for name in ("endgame_analytics.js", "gacha_analytics.js"):
            js = (MODULES_DIR / name).read_text(encoding="utf-8")
            self.assertIn("ChartFrame.draw", js)
            self.assertNotIn('preserveAspectRatio="none"', js)

    def test_gacha_plan_replaces_simulator_and_forecast(self):
        """UX-15: uma frase editável responde a chance; o resto fica recolhido."""
        soup = BeautifulSoup((STATIC_DIR / "index.html").read_text(encoding="utf-8"), "html.parser")
        subs = [el["data-stage-sub"] for el in soup.select('[data-stage-tabs="gacha"] [data-stage-sub]')]
        self.assertEqual(subs, ["tracker", "plan", "collection", "analytics"])
        self.assertIsNotNone(soup.select_one('[data-stage-actions="gacha"] #btn-gacha-import'))
        for old_id in ("gacha-view-sim", "gacha-view-forecast"):
            self.assertIsNone(soup.find(id=old_id))
        folds = soup.select("#gacha-view-plan details.plan-fold")
        self.assertEqual(len(folds), 5)
        self.assertFalse(any(f.has_attr("open") for f in folds))
        sim_js = (MODULES_DIR / "gacha_sim.js").read_text(encoding="utf-8")
        self.assertIn('{ sim: "plan", forecast: "plan", goals: "plan" }', sim_js)
        plan_js = (MODULES_DIR / "gacha_plan.js").read_text(encoding="utf-8")
        self.assertIn("/api/gacha/forecast/calculate", plan_js)

    def test_fullscreen_inspector_diagonal_splash_strip(self):
        html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
        soup = BeautifulSoup(html, "html.parser")
        self.assertNotIn("<button", html)

        inspector = soup.find(id="build-inspector")
        self.assertIsNotNone(inspector)
        self.assertIsNone(inspector.find(id="ins-avatar"))
        for req_id in (
            "inspector-splash-pane",
            "ins-splash-art-wrap",
            "ins-splash-img",
            "ins-splash-identity",
            "ins-splash-grade",
            "ins-splash-game-tag",
            "ins-name",
            "ins-meta",
        ):
            self.assertIsNotNone(inspector.find(id=req_id), f"Missing #{req_id} inside #build-inspector")
        self.assertIsNotNone(inspector.select_one(".inspector-splash-ribbon"))
        self.assertIsNotNone(inspector.select_one(".inspector-splash-clip"))
        self.assertIsNotNone(inspector.select_one(".inspector-splash-edge line.splash-edge-left"))
        self.assertIsNotNone(inspector.select_one(".inspector-splash-edge line.splash-edge-right"))

        exporter_js = (MODULES_DIR / "card_exporter.js").read_text(encoding="utf-8")
        self.assertIn("function resolveCharacterSplashCandidates", exporter_js)
        self.assertIn("window.resolveCharacterSplashCandidates", exporter_js)

        roster_js = (MODULES_DIR / "roster.js").read_text(encoding="utf-8")
        self.assertIn("loadInspectorSplashArt", roster_js)
        self.assertIn("updateInspectorSplashGrade", roster_js)
        self.assertIn("resolveCharacterSplashCandidates", roster_js)

        rpg_css = (CSS_DIR / "rpg_revamp.css").read_text(encoding="utf-8")
        self.assertIn("polygon(16% 0, 100% 0, 84% 100%, 0% 100%)", rpg_css)
        self.assertNotIn("backdrop-filter", rpg_css)

        motion_css = (CSS_DIR / "rpg_motion.css").read_text(encoding="utf-8")
        self.assertIn("rpgSplashStripDrop", motion_css)
        self.assertIn("rpgSplashCutInNext", motion_css)
        self.assertNotIn("backdrop-filter", motion_css)

    def test_phase2_interior_redesign_and_card_exporter_contracts(self):
        html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
        soup = BeautifulSoup(html, "html.parser")

        # HUD enxuto em 1080p ("Farm", "Conta")
        farm_tab_lbl = soup.select_one('[data-hud-tab="farm-gear"] [data-i18n="hud_nav_farm_gear"]')
        tier_tab_lbl = soup.select_one('[data-hud-tab="tier-history"] [data-i18n="hud_nav_account"]')
        self.assertIsNotNone(farm_tab_lbl)
        self.assertIsNotNone(tier_tab_lbl)
        self.assertEqual(farm_tab_lbl.get_text(strip=True), "Farm")
        self.assertEqual(tier_tab_lbl.get_text(strip=True), "Conta")

        # 01 Início: uma coluna por jogo
        energy_section = soup.find(id="home-energy-section")
        self.assertIsNotNone(energy_section)
        self.assertEqual(len(energy_section.select("svg.progress-ring")), 0)
        self.assertEqual(len(energy_section.select(".energy-strip-row")), 3)

        # 02 Personagens: Constelações em strip 6-colunas + acento elemental unificado
        style_css = (STATIC_DIR / "style.css").read_text(encoding="utf-8")
        self.assertIn("grid-template-columns: repeat(6, minmax(0, 1fr))", style_css)
        ui_motion_js = (MODULES_DIR / "ui_motion.js").read_text(encoding="utf-8")
        self.assertIn("--char-element-accent", ui_motion_js)

        # 03 Endgame / 04 Gacha Tracker / Canvas 2D Build Card
        endgame_js = (MODULES_DIR / "endgame.js").read_text(encoding="utf-8")
        self.assertIn("endgame-char-mini", endgame_js)
        self.assertNotIn("Nv. 80", endgame_js)

        tracker_js = (MODULES_DIR / "gacha_tracker.js").read_text(encoding="utf-8")
        self.assertIn("tracker-soft-pity-marker", tracker_js)
        self.assertIn("pity-tier-early", tracker_js)

        exporter_js = (MODULES_DIR / "card_exporter.js").read_text(encoding="utf-8")
        self.assertIn("CanvasKit.drawChamferRect", exporter_js)

    def test_phase3_structural_action_cut_contracts(self):
        html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
        soup = BeautifulSoup(html, "html.parser")
        revamp_css = (CSS_DIR / "rpg_revamp.css").read_text(encoding="utf-8")
        for cls in (".rpg-stage-hero", ".rpg-vs-card", ".rpg-telemetry-cell", ".rpg-stamp", ".rpg-split-poster", ".rpg-op-row"):
            self.assertIn(cls, revamp_css)
        self.assertNotIn("backdrop-filter", revamp_css)

        # 03 Endgame: Stage Hero + VS Cards + Squad Rank Rows
        endgame_js = (MODULES_DIR / "endgame.js").read_text(encoding="utf-8")
        self.assertIn("rpg-stage-hero", endgame_js)
        self.assertIn("rpg-vs-card", endgame_js)

        # 04 Gacha: Percentis + Verdict Stamp + Collapsible Log + Soft Pity Zone
        self.assertIsNotNone(soup.find(id="tab-gacha-percentiles-strip"))
        self.assertIsNotNone(soup.find(id="tab-gacha-verdict-stamp"))
        self.assertIsNotNone(soup.select_one("details.rpg-collapsible-log"))
        tracker_js = (MODULES_DIR / "gacha_tracker.js").read_text(encoding="utf-8")
        self.assertIn("tracker-soft-pity-zone", tracker_js)
        self.assertIn("tracker-recent-strip", tracker_js)

        # 05 Farm & 06 Tier List / Luck Index / Gaps
        farming_js = (MODULES_DIR / "farming.js").read_text(encoding="utf-8")
        self.assertIn("farm-week-strip", farming_js)
        self.assertIn("farm-op-row", farming_js)
        self.assertIn("gaps-elem-matrix", farming_js)
        gacha_sim_js = (MODULES_DIR / "gacha_sim.js").read_text(encoding="utf-8")
        self.assertIn("rpg-split-poster", gacha_sim_js)
        self.assertIn("luck-resource-strip", gacha_sim_js)

    def test_json_methods_used_in_modules_exist(self):
        """Pega typos como JSON.stringifyescapeHtml(...), que só quebram em tempo de execução."""
        for path in sorted((STATIC_DIR / "js").rglob("*.js")):
            methods = set(re.findall(r"\bJSON\.(\w+)", path.read_text(encoding="utf-8")))
            self.assertLessEqual(methods, {"parse", "stringify"}, f"Método inexistente de JSON em {path.name}")

    def test_config_and_import_grids_never_use_bare_1fr(self):
        """`1fr` puro equivale a minmax(auto, 1fr): conteúdo largo estica a coluna e corta a tela no mobile."""
        seen = set()
        for path in [STATIC_DIR / "style.css", *sorted(CSS_DIR.glob("*.css"))]:
            css = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.DOTALL)
            for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
                for grid in (".config-sections-grid", ".gacha-import-grid"):
                    if not re.search(re.escape(grid) + r"(?![\w-])", selector):
                        continue
                    for value in re.findall(r"grid-template-columns\s*:\s*([^;]+)", body):
                        seen.add(grid)
                        without_minmax = re.sub(r"minmax\([^()]*\)", "", value)
                        self.assertNotIn("1fr", without_minmax, f"{grid} usa 1fr puro em {path.name}: {value}")
        self.assertEqual(seen, {".config-sections-grid", ".gacha-import-grid"})

    def test_sakuga_occlusion_covers_every_overlay(self):
        """button.js carrega primeiro e define o core que todos os componentes usam."""
        html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
        scripts = re.findall(r"sakuga-vfx/([\w-]+)\.js", html)
        self.assertEqual(scripts[0], "button")
        core = (STATIC_DIR / "vendor" / "sakuga-vfx" / "button.js").read_text(encoding="utf-8")
        overlays = re.search(r"const isOccluded = .*?querySelectorAll\('([^']+)'\)", core, re.DOTALL).group(1)
        for selector in (
            ".build-inspector.open", ".modal-overlay", ".pin-lock-overlay",
            ".wish-modal-overlay", ".quick-search-overlay", ".hud-mobile-drawer",
        ):
            self.assertIn(selector, overlays)
        for path in sorted((STATIC_DIR / "vendor" / "sakuga-vfx").glob("*.js")):
            self.assertNotRegex(path.read_text(encoding="utf-8"), r"isOccluded\?\.\(\)", f"{path.name}: falta o host")

    def test_motion_total_duration_stays_within_260ms(self):
        css = (CSS_DIR / "rpg_motion.css").read_text(encoding="utf-8")
        for name, duration, delay in re.findall(
            r"animation:\s*(rpg\w+)\s+(\d+)ms\s+var\([\w-]+\)(?:\s+(\d+)ms)?(?!\s*infinite)", css
        ):
            self.assertLessEqual(int(duration) + int(delay or 0), 260, name)
        for selector, index in ((".rpg-stagger-item", "stagger"), (".gacha-dist-bar-fill.is-bar-anim", "bar")):
            body = re.search(re.escape(selector) + r" \{([^}]*)\}", css).group(1)
            duration = int(re.search(r"(\d+)ms", body).group(1))
            cap, step = map(int, re.search(index + r"-i, 0\), (\d+)\) \* (\d+)ms", body).groups())
            self.assertLessEqual(duration + cap * step, 260, selector)

    def test_transitions_are_explicit_and_never_animate_width(self):
        for path in [STATIC_DIR / "style.css", *sorted(CSS_DIR.glob("*.css")), STATIC_DIR / "index.html"]:
            for value in re.findall(r"transition:\s*([^;}]+)", path.read_text(encoding="utf-8")):
                self.assertNotRegex(value, r"\b(all|width)\b", path.name)

    def test_backdrop_filter_is_banned_everywhere(self):
        for path in self._own_sources():
            self.assertNotRegex(path.read_text(encoding="utf-8"), r"backdrop-filter|backdropFilter", path.name)

    def test_legacy_navy_and_indigo_only_as_element_rarity_or_rank(self):
        legacy = re.compile(
            r"#(?:0f172a|1e293b|334155|475569|111827|1f2937|0b1120|020617|312e81|4338ca|4f46e5|6366f1|818cf8|7c3aed|8b5cf6)\b"
            r"|rgba?\((?:15, ?23, ?42|30, ?41, ?59|51, ?65, ?85|99, ?102, ?241|79, ?70, ?229|129, ?140, ?248|139, ?92, ?246)\b",
            re.IGNORECASE,
        )
        # Usos com significado: elemento Quântico, raridade 4 estrelas, rank B e a tarja do HSR
        allowed = re.compile(
            r"quantum|quântico|rarity=\"4\"|epicLabel|gradeColors|--game-stripe|--game-accent-secondary", re.IGNORECASE
        )
        for path in self._own_sources():
            lines = path.read_text(encoding="utf-8").splitlines()
            for number, line in enumerate(lines, 1):
                if legacy.search(line):
                    # No CSS o seletor fica na linha de cima
                    context = "\n".join(lines[max(0, number - 3):number])
                    self.assertRegex(context, allowed, f"{path.name}:{number}")

    def test_sakuga_primary_follows_game_accent_in_every_theme(self):
        css = (CSS_DIR / "rpg_revamp.css").read_text(encoding="utf-8")
        for game in ("hsr", "genshin", "zzz"):
            theme = re.search(rf'html\[data-active-game="{game}"\] \{{([^}}]*)\}}', css).group(1)
            self.assertIn("--sk-pri: var(--game-accent);", theme, game)

    def test_z_index_ceiling_stays_below_sakuga_canvas(self):
        found = r"(?:z-index|zIndex|--z-[\w-]+)[\"']?\s*[:=]\s*[\"']?(\d+)"
        for path in self._own_sources():
            for value in re.findall(found, path.read_text(encoding="utf-8")):
                self.assertLessEqual(int(value), 200000, path.name)
        for path in sorted((STATIC_DIR / "vendor" / "sakuga-vfx").glob("*.js")):
            js = path.read_text(encoding="utf-8")
            canvas = re.findall(r"canvas\.sakuga-fx\{[^}]*z-index:(\d+)", js)
            others = re.findall(found, re.sub(r"canvas\.sakuga-fx\{[^}]*\}", "", js))
            self.assertTrue(all(int(v) > 200000 for v in canvas), path.name)
            self.assertTrue(all(int(v) <= 200000 for v in others), path.name)

    def test_inline_styles_never_grow(self):
        """Ao remover estilos inline, baixe o teto do arquivo; ele nunca sobe."""
        ceilings = {
            "index.html": 422,
            "api_client.js": 8,
            "build_comparator.js": 94,
            "card_exporter.js": 2,
            "config_manager.js": 2,
            "endgame.js": 10,
            "endgame_analytics.js": 3,
            "endgame_tools.js": 2,
            "farming.js": 215,
            "gacha_analytics.js": 30,
            "gacha_plan.js": 6,  # só variáveis CSS (--at, --w)
            "gacha_sim.js": 108,
            "gacha_tracker.js": 37,
            "home_now.js": 1,  # só variável CSS (--p)
            "quick_search.js": 2,
            "roster.js": 43,
            "sync_manager.js": 19,
            "team_builder.js": 3,
        }
        for path in [STATIC_DIR / "index.html", *sorted(MODULES_DIR.glob("*.js"))]:
            count = path.read_text(encoding="utf-8").count('style="')
            self.assertLessEqual(count, ceilings.get(path.name, 0), path.name)


    def test_home_day_board_and_live_hud(self):
        soup = BeautifulSoup((STATIC_DIR / "index.html").read_text(encoding="utf-8"), "html.parser")
        columns = soup.select("#tab-home .day-board > .day-col")
        self.assertEqual({c["data-game"] for c in columns}, {"hsr", "genshin", "zzz"})
        for game in ("hsr", "genshin", "zzz"):
            for prefix in ("day-tasks", "day-farm", "day-farm-rest", "day-art", "day-profile", "day-lead",
                           "day-modes", "day-banner", "lbl", "hud-count"):
                self.assertIsNotNone(soup.find(id=f"{prefix}-{game}" + ("-val" if prefix == "lbl" else "")))
            self.assertIsNotNone(soup.select_one(f'#hud-game-switcher [data-global-game="{game}"] .hud-energy-fill'))
        # Perfil, envios e nível da conta ficam no menu do cabeçalho
        for selector in ("#quick-profile-select", '[data-home-action="send-briefing"]', "#ov-hsr-lvl"):
            self.assertIsNotNone(soup.select_one(f"#stage-header .home-menu {selector}"))

        home_js = (MODULES_DIR / "home_now.js").read_text(encoding="utf-8")
        self.assertIn("pct >= 0.9", home_js)
        self.assertIn("isReducedMotion", home_js)


    def test_farm_gear_and_account_tabs_open_on_the_decision(self):
        """UX-07, 09, 16, 17 e 18: a primeira dobra responde o que fazer; inventário e repetição ficam recolhidos."""
        html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
        soup = BeautifulSoup(html, "html.parser")
        subs = [b["data-stage-sub"] for b in soup.select('[data-stage-tabs="tier-history"] .hud-subtab-btn')]
        self.assertEqual(subs, ["tierlist", "gaps", "history"])
        self.assertEqual(
            [b["data-stage-sub"] for b in soup.select('[data-stage-tabs="characters"] .hud-subtab-btn')], ["gallery", "teamcard"]
        )
        self.assertNotIn("chart-rarity-", html)

        read = {n: (MODULES_DIR / f"{n}.js").read_text(encoding="utf-8")
                for n in ("farming", "gear_queue", "account_timeline", "gacha_sim", "quick_search")}
        self.assertIn('=== "priority" ? "priority" : "domain"', read["farming"])
        self.assertIn('ENDGAME_FOCUS = "__endgame__"', read["farming"])
        discard = read["gear_queue"]
        self.assertLess(discard.index("gear-discard-list"), discard.index("gear-keep-fold"))
        self.assertIn("window.historyOnlyChanged ??= true", read["account_timeline"])
        self.assertIn("LUCK_TOP = 10", read["gacha_sim"])
        self.assertIn("LUCK_BOTTOM = 5", read["gacha_sim"])
        # Nomes antigos continuam no Ctrl+K
        gaps = next(line for line in read["quick_search"].splitlines() if 'tab: "gaps"' in line)
        history = next(line for line in read["quick_search"].splitlines() if 'tab: "history"' in line)
        self.assertIn("estatisticas", gaps)
        self.assertIn("linha do tempo", history)

    def test_portrait_morphs_into_the_stage(self):
        """UX-20: elemento compartilhado só no card clicado, 240ms, com saída limpa sem movimento."""
        motion_js = (MODULES_DIR / "ui_motion.js").read_text(encoding="utf-8")
        body = motion_js[motion_js.index("function morphElement"):motion_js.index("function syncQuickSearchHighlight")]
        self.assertLess(body.index("isReducedMotion()"), body.index("startViewTransition(() =>"))
        self.assertIn("!_isOnScreen(fromEl)", body)
        self.assertEqual(body.count('viewTransitionName = "char-portrait"'), 2)
        self.assertEqual(body.count('viewTransitionName = ""'), 2)
        for path in self._own_sources():
            if path.name != "ui_motion.js":
                self.assertNotRegex(path.read_text(encoding="utf-8"), r"viewTransitionName|view-transition-name", path.name)
        css = (CSS_DIR / "rpg_motion.css").read_text(encoding="utf-8")
        group = re.search(r"::view-transition-group\(char-portrait\) \{([^}]*)\}", css).group(1)
        self.assertIn("animation-duration: 240ms", group)
        self.assertIn("returnInspectorToCard", (MODULES_DIR / "roster.js").read_text(encoding="utf-8"))

    def test_single_key_shortcuts_are_locked_while_typing_or_under_layers(self):
        """UX-21."""
        js = (MODULES_DIR / "shortcuts.js").read_text(encoding="utf-8")
        for selector in ("input", "textarea", "select", "[contenteditable]", "sakuga-input"):
            self.assertIn(selector, re.search(r'EDITABLE = "([^"]+)"', js).group(1))
        for layer in (".build-inspector.open", ".quick-search-overlay.open", ".hud-mobile-drawer.open", ".modal-overlay",
                      ".pin-lock-overlay", ".wish-modal-overlay"):
            self.assertIn(layer, js)
        self.assertLess(js.index("_isTyping(e) || _hasOpenLayer()"), js.index("_runShortcut(e.key.toLowerCase())"))
        search = (MODULES_DIR / "quick_search.js").read_text(encoding="utf-8")
        for title in ("Sincronizar ${label}", "Criar snapshot", "Exportar card ${item.title}"):
            self.assertIn(title, search)

    def test_stage_cast_is_faint_clickable_and_desktop_only(self):
        """UX-22."""
        soup = BeautifulSoup((STATIC_DIR / "index.html").read_text(encoding="utf-8"), "html.parser")
        self.assertIsNotNone(soup.select_one("#stage-header .stage-art > #stage-cast-img"))
        self.assertTrue(soup.select_one("#stage-header .stage-tabs > #stage-cast").has_attr("hidden"))
        css = (CSS_DIR / "rpg_revamp.css").read_text(encoding="utf-8")
        art = re.search(r"\n\.stage-cast-img \{([^}]*)\}", css).group(1)
        self.assertLessEqual(float(re.search(r"opacity: ([\d.]+)", art).group(1)), 0.25)
        self.assertIn("width: 33%", art)
        self.assertIn("mask-image", art)
        self.assertRegex(css, r"\.stage-art\.has-cast \.stage-cast-img,\s*\.stage-cast \{\s*display: none;")

    def test_completion_stamp_and_closed_day(self):
        """UX-23: carimbo de 160ms, recolhimento dentro do teto, Desfazer de 5s e selo até o reset."""
        js = (MODULES_DIR / "completion_stamp.js").read_text(encoding="utf-8")
        stamp, collapse = (int(re.search(rf"{name} = (\d+)", js).group(1)) for name in ("STAMP_MS", "COLLAPSE_MS"))
        self.assertEqual(stamp, 160)
        self.assertLessEqual(stamp + collapse, 260)
        self.assertIn("isReducedMotion", js)
        self.assertIn("seconds: 5", js)
        self.assertIn("daily_reset_at", js)
        self.assertNotRegex(js, r"new Audio|\.play\(")
        home = (MODULES_DIR / "home_now.js").read_text(encoding="utf-8")
        self.assertIn('"Dia fechado"', home)
        self.assertIn("DayStamp.stampRow", (MODULES_DIR / "farming.js").read_text(encoding="utf-8"))

    def test_gallery_filters_in_one_row_and_piece_bars(self):
        soup = BeautifulSoup((STATIC_DIR / "index.html").read_text(encoding="utf-8"), "html.parser")
        for game in ("hsr", "genshin", "zzz"):
            toolbar = soup.select_one(f"#view-gallery-{game} .gallery-toolbar")
            buttons = toolbar.select(".gallery-icon-filters .filter-btn")
            self.assertGreaterEqual(len(buttons), 12)
            for btn in buttons:
                self.assertTrue(btn.get("aria-label") and btn.get("title"))
                self.assertEqual(btn.get_text(strip=True), "")
            # Raridade no painel de Filtros; sem botões "Todos"
            self.assertEqual(len(soup.select(f"#audit-panel-{game} .rarity-filters .filter-btn")), 2)
            self.assertIsNotNone(soup.select_one(f"#sync-scope-popover-{game} a.stage-link-btn[download]"))
        self.assertEqual(soup.select('.filter-btn[data-filter="all"], .filter-btn[data-path="all"], .filter-btn[data-rarity="all"]'), [])

        roster_js = (MODULES_DIR / "roster.js").read_text(encoding="utf-8")
        for token in ("function renderPieceBars", "getWorstPieceScore(char)", "rosterLevelCap", "aria-pressed"):
            self.assertIn(token, roster_js)


if __name__ == "__main__":
    unittest.main()

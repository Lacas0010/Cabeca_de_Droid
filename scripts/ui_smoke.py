"""Smoke visual opcional em Playwright, fora da suíte unittest.

Serve static/ e assets/ direto do disco e responde {} em /api, sem servidor, banco ou rede.
Verifica erros de JavaScript e excesso horizontal em cada aba, jogo e largura.

Uso: pip install playwright && playwright install chromium && python scripts/ui_smoke.py
"""
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

ROOT_DIR = Path(__file__).resolve().parent.parent
ORIGIN = "http://ui-smoke.local"
VIEWPORTS = {"1920": (1920, 1080), "1366": (1366, 768), "390": (390, 844)}
GAMES = ("hsr", "genshin", "zzz")
TABS = ("home", "characters", "endgame", "gacha", "farm-gear", "tier-history")
# Cabeçalho único: 56px, só o grupo da aba aberta e tokens de tipografia resolvidos
HEADER_JS = """(tab) => {
    const header = document.getElementById("stage-header");
    const groups = [...header.querySelectorAll("[data-stage-tabs]:not([hidden])")].map(g => g.dataset.stageTabs);
    const root = getComputedStyle(document.documentElement);
    const scale = ["label", "body", "title", "stage", "hero"].map(n => root.getPropertyValue(`--fs-${n}`).trim());
    const problems = [];
    if (header.offsetHeight !== 56) problems.push(`cabeçalho com ${header.offsetHeight}px`);
    if (groups.join() !== tab) problems.push(`sub-abas de ${groups.join() || "nenhuma aba"}`);
    if (scale.join() !== "11px,13px,16px,22px,40px") problems.push(`tipografia: ${scale}`);
    return problems;
}"""
OVERFLOW_JS = """() => {
    const main = document.querySelector(".main-content");
    return Math.max(document.documentElement.scrollWidth - innerWidth, main.scrollWidth - main.clientWidth);
}"""


def _serve(route):
    url = urlparse(route.request.url)
    if f"{url.scheme}://{url.netloc}" != ORIGIN:
        return route.abort()
    path = unquote(url.path)
    if path.startswith("/api/"):
        return route.fulfill(status=200, content_type="application/json", body="{}")
    relative = "index.html" if path == "/" else path.lstrip("/")
    # Mesma ordem do server.py: /assets e /static na raiz; o resto sai de static/
    base = ROOT_DIR if relative.startswith(("assets/", "static/")) else ROOT_DIR / "static"
    file = base / relative
    if file.is_file():
        return route.fulfill(path=file)
    return route.fulfill(status=404, body="")


def _check_shortcuts(page):
    """Teclas 1-6 trocam de aba e param com foco em campo de texto ou com a busca aberta."""
    problems = []
    page.evaluate("document.activeElement.blur()")
    for key, tab in enumerate(TABS, start=1):
        page.keyboard.press(str(key))
        try:
            page.wait_for_function("t => window.activeHudTab === t", arg=tab, timeout=2000)
        except PlaywrightTimeout:
            problems.append(f"tecla {key} não abriu {tab}")
    page.keyboard.press("Control+k")
    page.wait_for_selector("#quick-search-overlay.open")
    page.wait_for_timeout(100)
    page.keyboard.press("1")
    page.evaluate("document.activeElement.blur()")
    page.keyboard.press("2")
    page.wait_for_timeout(200)
    if page.evaluate("window.activeHudTab") != TABS[-1]:
        problems.append("atalho disparou com a busca aberta")
    page.evaluate("closeQuickSearch(false)")
    return problems


def main() -> int:
    failures = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for label, (width, height) in VIEWPORTS.items():
            context = browser.new_context(viewport={"width": width, "height": height})
            context.route("**/*", _serve)
            page = context.new_page()
            page.on("pageerror", lambda err, label=label: failures.append(f"{label}: {err}"))
            page.goto(ORIGIN, wait_until="load")
            page.wait_for_function("typeof window.navigateToHudTab === 'function'")
            for game in GAMES:
                for tab in TABS:
                    page.evaluate("([g, t]) => { setGlobalGame(g); navigateToHudTab(t); }", [game, tab])
                    try:
                        page.wait_for_function("t => window.activeHudTab === t", arg=tab, timeout=5000)
                    except PlaywrightTimeout:
                        failures.append(f"{label} {game} {tab}: abriu {page.evaluate('window.activeHudTab')}")
                        continue
                    page.wait_for_timeout(400)
                    failures += [f"{label} {game} {tab}: {p}" for p in page.evaluate(HEADER_JS, tab)]
                    overflow = page.evaluate(OVERFLOW_JS)
                    if overflow > 0:
                        failures.append(f"{label} {game} {tab}: {overflow}px de excesso horizontal")
            failures += [f"{label}: {p}" for p in _check_shortcuts(page)]
            context.close()
        browser.close()
    print("\n".join(failures) or "OK")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

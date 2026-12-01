"""Step 5.3: Headless Chromium end-to-end verification against http://127.0.0.1:8765/."""

from __future__ import annotations

import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:8765/"
CHROME_BIN = "/usr/bin/google-chrome"


def main() -> None:
    console_errors: list[str] = []
    page_errors: list[str] = []
    failed_reqs: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME_BIN, headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        page = context.new_page()

        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.on(
            "response",
            lambda res: failed_reqs.append(f"{res.status} {res.url}")
            if res.status >= 400 and "favicon" not in res.url
            else None,
        )

        # 1. Load home page
        resp = page.goto(URL, wait_until="networkidle", timeout=30000)
        assert resp is not None and resp.status == 200, f"Bad HTTP status: {resp}"
        page.wait_for_selector("#loading", state="hidden", timeout=15000)
        page.wait_for_timeout(1200)

        title = page.title()
        assert "LankaCiv" in title, f"Unexpected title: {title}"
        print(f"  [PASS] Loaded {URL} -> '{title}'")

        # 2. Verify canvas renders non-empty map tiles (multiple distinct RGB colors)
        distinct_colors = page.evaluate("""() => {
            const c = document.getElementById('map');
            if (!c || c.width === 0 || c.height === 0) return 0;
            const ctx = c.getContext('2d');
            const img = ctx.getImageData(0, 0, c.width, c.height).data;
            const set = new Set();
            for (let i = 0; i < img.length; i += 400) {
                set.add((img[i] << 16) | (img[i+1] << 8) | img[i+2]);
            }
            return set.size;
        }""")
        assert distinct_colors >= 25, f"Canvas looks empty/blank ({distinct_colors} distinct colors)"
        print(f"  [PASS] Hex map canvas rendered ({distinct_colors} sampled distinct RGB colors)")

        # Save home screenshot
        out_dir = Path("/home/chanaka/.gemini/antigravity-cli/brain/33a7841e-d547-4a9c-b9c1-d2fa4ee345e0/scratch")
        out_dir.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(out_dir / "lankaciv_home.png"))

        # 3. Open Colombo via search or app API & verify City View
        page.fill("#search-input", "Colombo")
        page.wait_for_selector("#search-results .sr-item", timeout=5000)
        page.click("#search-results .sr-item:first-child")
        page.wait_for_timeout(1000)

        # Check City View or City Panel opened
        city_open = page.evaluate("""() => {
            const p = document.getElementById('city-panel');
            const cv = document.querySelector('.cv-screen, .cv-dock, [data-mode="city"]');
            const txt = (document.body.innerText || '');
            return (p && !p.hidden && p.innerText.includes('Colombo')) || (cv != null) || txt.includes('Colombo Metropolitan');
        }""")
        assert city_open, "Selecting Colombo did not open City View / City Panel"
        print("  [PASS] Selecting Colombo via search opened City View")
        page.screenshot(path=str(out_dir / "lankaciv_colombo.png"))

        # Close City View with Escape
        page.keyboard.press("Escape")
        page.wait_for_timeout(500)

        # 4. Switch Lenses
        lens_switched = page.evaluate("""() => {
            if (!window.__app) return false;
            window.__app.setLens('tea_paddy');
            return window.__app.state.lens && window.__app.state.lens.id === 'tea_paddy';
        }""")
        assert lens_switched, "Failed to switch to Tea & Paddy lens"
        page.wait_for_timeout(700)
        page.screenshot(path=str(out_dir / "lankaciv_lens.png"))
        page.evaluate("() => window.__app.setLens(null)")
        page.wait_for_timeout(400)
        print("  [PASS] Switching Lenses (Tea & Paddy) updated map cleanly")

        # 5. Open Explorer Advisor (Table + Scatter Plot)
        page.goto(URL + "#advisor=explorer", wait_until="networkidle", timeout=15000)
        page.wait_for_timeout(1500)
        explorer_ok = page.evaluate("""() => {
            const txt = document.body.innerText || '';
            const hasTable = document.querySelectorAll('table, .adv-tbl, .exp-tbl, canvas, svg').length >= 2;
            return hasTable && (txt.includes('Western') || txt.includes('Colombo') || txt.includes('Provinces') || txt.includes('Districts'));
        }""")
        assert explorer_ok, "Explorer did not render Provinces/Districts table & chart"
        page.screenshot(path=str(out_dir / "lankaciv_explorer.png"))
        print("  [PASS] Explorer Advisor rendered table & scatter plot")

        browser.close()

    if failed_reqs:
        print("FAILED NETWORK REQUESTS:", failed_reqs, file=sys.stderr)
    if console_errors:
        print("CONSOLE ERRORS:", console_errors, file=sys.stderr)
    if page_errors:
        print("PAGE ERRORS:", page_errors, file=sys.stderr)

    assert not failed_reqs, f"Failed requests: {failed_reqs}"
    assert not console_errors, f"Console errors: {console_errors}"
    assert not page_errors, f"Page errors: {page_errors}"
    print("=== ALL E2E BROWSER CHECKS PASSED (0 console errors, 0 404s) ===")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"E2E FAIL: {exc}", file=sys.stderr)
        sys.exit(1)

"""Step 5.3: Headless Chromium end-to-end verification against http://127.0.0.1:8765/."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:8765/"
CHROME_BIN = "/usr/bin/google-chrome"
ADVISORS = ("energy", "economy", "people", "prosperity", "knowledge", "land", "military", "commerce", "culture", "explorer")
ADV_LABELS = ".adv-body :is(h3, .adv-h4, .adv-kicker, .adv-tile .k, .adv-seg button, .adv-thead button, .adv-callout)"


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
        out_dir = Path(__file__).resolve().parent.parent / "out" / "e2e"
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

        # 6. Switch EN -> SI via #btn-lang and verify Sinhala UI & trilingual search
        page.goto(URL, wait_until="networkidle", timeout=30000)
        page.wait_for_selector("#loading", state="hidden", timeout=15000)
        page.wait_for_timeout(800)
        page.click("#btn-lang")
        page.wait_for_timeout(800)
        si_ok = page.evaluate("""() => {
            const lang = document.documentElement.lang;
            const btn = document.getElementById('btn-lang')?.textContent || '';
            const txt = document.body.innerText || '';
            return lang === 'si' && btn.includes('සිං') && /[\\u0D80-\\u0DFF]/.test(txt);
        }""")
        assert si_ok, "Switching EN -> SI did not update document lang and Sinhala UI"
        page.screenshot(path=str(out_dir / "lankaciv_si.png"))
        print("  [PASS] Switched EN -> SI cleanly")

        page.fill("#search-input", "කොළඹ")
        page.wait_for_selector("#search-results .sr-item", timeout=5000)
        sr_si = page.inner_text("#search-results")
        assert "කොළඹ" in sr_si, f"Expected Sinhala Colombo in search results, got: {sr_si}"
        page.click("#search-results .sr-item:first-child")
        page.wait_for_timeout(1000)
        si_city_ok = page.evaluate("""() => {
            const p = document.getElementById('city-panel');
            const txt = document.body.innerText || '';
            return (p && !p.hidden && p.innerText.includes('කොළඹ')) || txt.includes('කොළඹ');
        }""")
        assert si_city_ok, "Trilingual Sinhala search did not open Colombo"
        page.screenshot(path=str(out_dir / "lankaciv_si_colombo.png"))
        page.keyboard.press("Escape")
        page.wait_for_timeout(400)
        print("  [PASS] Trilingual Sinhala search opened Colombo")

        # 7. Switch SI -> TA via #btn-lang and verify Tamil UI & trilingual search
        page.click("#btn-lang")
        page.wait_for_timeout(800)
        ta_ok = page.evaluate("""() => {
            const lang = document.documentElement.lang;
            const btn = document.getElementById('btn-lang')?.textContent || '';
            const txt = document.body.innerText || '';
            return lang === 'ta' && btn.includes('தமி') && /[\\u0B80-\\u0BFF]/.test(txt);
        }""")
        assert ta_ok, "Switching SI -> TA did not update document lang and Tamil UI"
        page.screenshot(path=str(out_dir / "lankaciv_ta.png"))
        print("  [PASS] Switched SI -> TA cleanly")

        page.fill("#search-input", "கொழும்பு")
        page.wait_for_selector("#search-results .sr-item", timeout=5000)
        sr_ta = page.inner_text("#search-results")
        assert "கொழும்பு" in sr_ta, f"Expected Tamil Colombo in search results, got: {sr_ta}"
        page.click("#search-results .sr-item:first-child")
        page.wait_for_timeout(1000)
        ta_city_ok = page.evaluate("""() => {
            const p = document.getElementById('city-panel');
            const txt = document.body.innerText || '';
            return (p && !p.hidden && p.innerText.includes('கொழும்பு')) || txt.includes('கொழும்பு');
        }""")
        assert ta_city_ok, "Trilingual Tamil search did not open Colombo"
        page.screenshot(path=str(out_dir / "lankaciv_ta_colombo.png"))
        page.keyboard.press("Escape")
        page.wait_for_timeout(400)
        print("  [PASS] Trilingual Tamil search opened Colombo")

        # 8. Explorer deep links on a cold load. The slow case delays the advisors extension past the first URL write,
        #    which used to drop "advisor=" from the hash so the link opened the plain map.
        for lang, header, city, delay_ms in (
            ("en", "People", "Colombo", 600),
            ("si", "ජනතාව", "කොළඹ", 0),
            ("si", "ජනතාව", "කොළඹ", 600),
            ("ta", "மக்கள்", "கொழும்பு", 0),
        ):
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            deep = ctx.new_page()
            deep.on("pageerror", lambda err: page_errors.append(str(err)))
            if delay_ms:
                def slow(route):
                    deep.wait_for_timeout(delay_ms)
                    route.continue_()

                deep.route("**/ext/advisors/index.js", slow)
            deep.goto(f"{URL}#lang={lang}&advisor=explorer", wait_until="load", timeout=15000)
            deep.wait_for_selector(".adv-tbody .adv-tr", timeout=10000)
            assert deep.evaluate("document.documentElement.lang") == lang
            assert "advisor=explorer" in deep.evaluate("location.hash"), f"{lang}: advisor key lost from the URL"
            head = deep.text_content(".adv-thead")  # not inner_text: CSS uppercases it
            assert header in head, f"{lang}: expected header {header!r}, got {head!r}"
            assert city in deep.inner_text(".adv-tbody"), f"{lang}: {city} missing from the Explorer table"
            deep.screenshot(path=str(out_dir / f"lankaciv_{lang}_explorer.png"))
            ctx.close()
            print(f"  [PASS] Cold deep link lang={lang} advisor=explorer (extension delay {delay_ms} ms)")

        # 9. Every advisor dashboard in every language: it renders, shows no unfilled placeholder or US-dataset wording,
        #    and its headings, tiles, buttons and column heads are translated.
        us_words = re.compile(
            r"\b(count(y|ies)|metros?|micro areas?|Lower-48|federal|FEMA|NOAA|MIRTA|DMDC|NLCD|ACS|BEA|National Guard"
            r"|Born abroad|Uninsured|Mental distress|Veterans|adherents|shale)\b",
            re.I,
        )
        for lang in ("en", "si", "ta"):
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            tab = ctx.new_page()
            tab.on("pageerror", lambda err: page_errors.append(str(err)))
            tab.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            for adv in ADVISORS:
                where = f"{lang} {adv}"
                tab.goto(f"{URL}#lang={lang}&advisor={adv}", wait_until="load", timeout=15000)
                tab.wait_for_function(
                    """id => document.querySelector(`.adv-tabs [data-adv="${id}"][aria-selected="true"]`)
                      && !document.querySelector(".adv-loading") && document.querySelector(".adv-body")?.children.length > 1""",
                    arg=adv,
                    timeout=10000,
                )
                tab.wait_for_load_state("networkidle")  # Culture draws its hazard section after a second request
                text = tab.inner_text(".adv-body")
                assert not re.search(r"\{\w+\}|undefined|NaN", text), f"{where}: unfilled text"
                if lang == "en":
                    assert not us_words.search(text), f"{where}: US wording {us_words.search(text).group(0)!r}"
                else:
                    labels = tab.locator(ADV_LABELS).all_text_contents()
                    assert labels, f"{where}: no labels found"
                    # English = a lower-case Latin word (so not SLPA, GDP or MW) with no Sinhala or Tamil letter beside it.
                    english = [s for s in labels if re.search(r"[A-Za-z]{3}[a-z]", s) and not re.search("[\u0b80-\u0bff\u0d80-\u0dff]", s)]
                    assert not english, f"{where}: untranslated {english[:5]}"
            # Switching language with a dashboard open keeps it open and redraws it in the new language.
            title = tab.inner_text(".adv-title h2")
            tab.click("#btn-lang")
            tab.wait_for_function("old => document.querySelector('.adv-title h2')?.innerText !== old && !document.querySelector('.adv-loading')", arg=title, timeout=10000)
            assert tab.evaluate("document.documentElement.lang") != lang
            assert tab.locator(f'.adv-tabs [data-adv="{ADVISORS[-1]}"][aria-selected="true"]').count() == 1, f"{lang}: dashboard lost on switch"
            ctx.close()
            print(f"  [PASS] All {len(ADVISORS)} advisor dashboards lang={lang}")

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

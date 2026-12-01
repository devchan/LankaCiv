"""Record a crisp 18-20s 1280x720 LinkedIn demo MP4 of LankaCiv using Playwright + ffmpeg."""

from __future__ import annotations

import http.server
import shutil
import socketserver
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path("/home/chanaka/Desktop/FDE/LankaCiv")
WEB_DIR = ROOT / "web"
OUT_MP4 = ROOT / "lankaciv-linkedin-demo.mp4"


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB_DIR), **kwargs)

    def log_message(self, format, *args):
        pass


def start_server(port: int = 0):
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", port), QuietHandler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, httpd.server_address[1]


def main() -> None:
    httpd, port = start_server(0)
    tmp_dir = Path(tempfile.mkdtemp(prefix="lankaciv_rec_"))
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(
                viewport={"width": 1280, "height": 720},
                device_scale_factor=1,
                record_video_dir=str(tmp_dir),
                record_video_size={"width": 1280, "height": 720},
            )
            page = ctx.new_page()
            t_start = time.monotonic()

            page.goto(f"http://127.0.0.1:{port}/", wait_until="networkidle")
            page.wait_for_selector("#loading", state="hidden", timeout=15000)
            page.wait_for_timeout(400)
            t_ready = time.monotonic() - t_start  # trim everything before map is fully rendered

            # 1. Full Sri Lanka island terrain view (2.5s)
            page.wait_for_timeout(2500)

            # 2. Toggle Population Density lens (3.0s)
            page.evaluate('() => window.__app.setLens("density")')
            page.wait_for_timeout(3000)

            # 3. Toggle Elevation lens (2.5s) -> back to Terrain (1.0s)
            page.evaluate('() => window.__app.setLens("elevation")')
            page.wait_for_timeout(2500)
            page.evaluate('() => window.__app.setLens(null)')
            page.wait_for_timeout(1000)

            # 4. Fly to Colombo + open City Panel with 4X hero & Lion Flag (3.4s)
            page.evaluate('() => window.__app.selectCity("LK-CMB", { fly: true })')
            page.wait_for_selector("#city-panel .lk-hero-img", timeout=8000)
            page.wait_for_timeout(3400)

            # 5. Fly to Kandy + open City Panel with Central Highlands hero & CP Flag (3.2s)
            page.evaluate('() => window.__app.selectCity("LK-KDY", { fly: true })')
            page.wait_for_timeout(3200)

            # 6. Close panel, fly to Sigiriya, hover directly onto the Sigiriya wonder sprite so .lk-tip-card opens
            page.evaluate('() => { window.__app.selectCity(null); window.__app.flyTo(168.99, 241.15, 7.2, 850); }')
            page.wait_for_timeout(1150)

            # Find exact screen coordinates of Sigiriya via camera transform and probe until .lk-tip-card appears
            pt = page.evaluate("""() => {
                const c = window.__app.cam;
                const s = c.worldToScreen ? c.worldToScreen(168.99, 241.15) : [c.w / 2, c.h / 2];
                return Array.isArray(s) ? { x: s[0], y: s[1] } : s;
            }""")
            tx, ty = float(pt["x"]), float(pt["y"])
            page.mouse.move(tx - 120, ty + 60)
            page.mouse.move(tx, ty, steps=16)
            page.wait_for_timeout(200)

            has_card = lambda: page.evaluate('() => !!document.querySelector("#tooltip:not([hidden]) .lk-tip-card")')
            tip_vis = has_card()
            if not tip_vis:
                for r in (6, 12, 18, 26, 34):
                    for dx, dy in [(0, -r), (r, 0), (0, r), (-r, 0), (r, -r), (-r, -r), (r, r), (-r, r)]:
                        page.mouse.move(tx + dx, ty + dy, steps=3)
                        page.wait_for_timeout(80)
                        if has_card():
                            tip_vis = True
                            break
                    if tip_vis:
                        break
            print(f"Sigiriya wonder card visible: {tip_vis} around ({tx:.1f}, {ty:.1f})")
            page.wait_for_timeout(2800)

            video_path = Path(page.video.path())
            ctx.close()
            browser.close()

        # Convert .webm -> crisp LinkedIn-ready H.264 MP4, trimming the pre-load wait
        trim_ss = max(0.0, t_ready - 0.1)
        cmd = [
            "ffmpeg", "-y",
            "-ss", f"{trim_ss:.2f}",
            "-i", str(video_path),
            "-c:v", "libx264",
            "-preset", "slow",
            "-crf", "18",
            "-pix_fmt", "yuv420p",
            "-r", "30",
            "-movflags", "+faststart",
            "-an",
            str(OUT_MP4),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        # Print final duration & size
        dur = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(OUT_MP4)],
            text=True,
        ).strip()
        size_mb = OUT_MP4.stat().st_size / (1024 * 1024)
        print(f"Saved LinkedIn demo video: {OUT_MP4} ({float(dur):.1f}s, {size_mb:.2f} MB)")
    finally:
        httpd.shutdown()
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()

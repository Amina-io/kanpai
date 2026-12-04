import sys, asyncio
from playwright.sync_api import sync_playwright
src, out, w, h = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome')
    pg = b.new_page(viewport={'width': w, 'height': h}, device_scale_factor=1)
    pg.goto(src); pg.wait_for_timeout(int(sys.argv[5]) if len(sys.argv)>5 else 300)
    pg.screenshot(path=out, full_page=True); b.close()

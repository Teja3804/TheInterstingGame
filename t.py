from playwright.sync_api import sync_playwright
import urllib.request
U="https://teja3804.github.io/TheInterstingGame/"
with sync_playwright() as p:
    b = p.chromium.launch()
    for w in (1280, 390):
        for v in ("paper", "wrt", "risk", "exits", "strategies", "data", "stocks"):
            pg = b.new_page(viewport=dict(width=w, height=900)); errs = []; bad = []
            pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("response", lambda r: r.status >= 400 and bad.append(r.url))
            pg.goto(U + "#" + v); pg.wait_for_timeout(4000); t = pg.inner_text("main")
            print("PAGE", v, w, pg.evaluate("document.documentElement.scrollWidth"), errs, bad, len(t), "|", t[:60].replace("\n", " "))
            if v == "paper": print("MENU", pg.inner_text("nav").replace("\n", " | ")); print("NOTE", pg.inner_text(".standing-note"))
            pg.close()
    b.close()

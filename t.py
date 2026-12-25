from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch()
    for w, h in ((1280, 900), (390, 800)):
        for v in ("paper", "stocks", "risk", "exits", "strategies", "data"):
            pg = b.new_page(viewport=dict(width=w, height=h)); errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto("https://teja3804.github.io/TheInterstingGame/#" + v); pg.wait_for_timeout(5000)
            t = pg.inner_text("main"); print("PAGE", v, w, pg.evaluate("document.documentElement.scrollWidth"), errs)
            if w == 1280 and v == "exits": print(t[:1500]); print(t[t.find("How far the replacement"):][:500]); print(t[t.find("Order for the next open"):][:700])
            if w == 1280 and v == "risk": print(t[t.find("Past test"):][:1300])
            if w == 1280 and v == "paper": print(t[t.find("Orders for the next open"):][:1300])
            pg.close()
    b.close()

from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch()
    for w, h in ((1280, 900), (390, 800)):
        for v in ("paper", "stocks", "risk", "exits", "strategies", "data"):
            pg = b.new_page(viewport=dict(width=w, height=h)); errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto("https://teja3804.github.io/TheInterstingGame/#" + v); pg.wait_for_timeout(5000)
            t = pg.inner_text("main"); print("PAGE", v, w, pg.evaluate("document.documentElement.scrollWidth"), errs)
            if w == 1280 and v in ("paper", "risk", "data"): print(t[:2600])
            if w == 1280 and v == "strategies": print(t[t.find("Past test"):][:900])
            if w == 1280 and v == "stocks": print(t[t.find("The score below"):][:260])
            pg.close()
    b.close()

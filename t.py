from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch()
    for w, h in ((1280, 900), (390, 800)):
        pg = b.new_page(viewport=dict(width=w, height=h)); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto("https://teja3804.github.io/TheInterstingGame/#exits"); pg.wait_for_timeout(12000)
        one = pg.inner_text("main"); pg.wait_for_timeout(15000); two = pg.inner_text("main")
        print("WIDTH", w, pg.evaluate("document.documentElement.scrollWidth"), errs, "MOVED", one != two)
        if w == 1280: print(two); pg.screenshot(path="a.png", full_page=True)
    pg.goto("https://teja3804.github.io/TheInterstingGame/#paper"); pg.wait_for_timeout(6000); t = pg.inner_text("main"); print("PAPER", t[:900]); print(t[t.find("Rules in force"):][:1200])
    b.close()

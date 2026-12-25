from playwright.sync_api import sync_playwright
U="https://teja3804.github.io/TheInterstingGame/"
with sync_playwright() as p:
    b = p.chromium.launch()
    for w in (1280, 390):
        for tab in ("Account", "Connections", "Risk", "Exits", "What the models say"):
            pg = b.new_page(viewport=dict(width=w, height=900)); errs = []
            pg.on("pageerror", lambda e: errs.append(str(e))); pg.goto(U + "#wrt"); pg.wait_for_timeout(4000)
            pg.get_by_role("tab", name=tab, exact=True).click(); pg.wait_for_timeout(1200); t = pg.inner_text("main")
            print("TAB", tab, w, pg.evaluate("document.documentElement.scrollWidth"), errs, len(t))
            if w == 1280 and tab == "Account": print(t[:1300]); print(t[t.find("Orders for the next open"):][:2300])
            if w == 1280 and tab == "Connections": print(t[t.find("The world now"):][:900]); pg.get_by_placeholder("RELIANCE").fill("reliance"); pg.wait_for_timeout(300); x = pg.inner_text("main"); print("RELIANCE:", x[x.find("same way in most years"):][:260])
            if w == 1280 and tab == "Risk": print(t[t.find("Which monthly stop"):][:420])
            pg.close()
        for v in ("paper", "stocks", "risk", "exits", "strategies", "data"):
            pg = b.new_page(viewport=dict(width=w, height=900)); errs = []
            pg.on("pageerror", lambda e: errs.append(str(e))); pg.goto(U + "#" + v); pg.wait_for_timeout(3000); t = pg.inner_text("main")
            print("PAGE", v, w, pg.evaluate("document.documentElement.scrollWidth"), errs, len(t))
            if v == "risk" and w == 1280: print(t[t.find("If the world moves"):][:600])
            pg.close()
    b.close()

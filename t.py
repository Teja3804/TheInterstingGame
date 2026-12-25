from playwright.sync_api import sync_playwright
U="https://teja3804.github.io/TheInterstingGame/"
with sync_playwright() as p:
    b = p.chromium.launch()
    for w in (1280, 390):
        for v in ("paper", "wrt", "risk", "exits", "strategies", "data"):
            pg = b.new_page(viewport=dict(width=w, height=900)); errs = []; bad = []
            pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("response", lambda r: r.status >= 400 and bad.append(r.url))
            pg.goto(U + "#" + v); pg.wait_for_timeout(4000); t = pg.inner_text("main")
            print("PAGE", v, w, pg.evaluate("document.documentElement.scrollWidth"), errs, bad, len(t))
            if w == 1280:
                o = " / ".join(t.split("\n"))
                if v in ("paper", "wrt"): print("OUT", o[:700]); print("OUT", o[o.find("Orders for the next open"):][:3200])
                if v == "risk": print("OUT", o[:1500])
                if v == "strategies": print("OUT", o[o.find("Live rules against"):][:400])
            pg.close()
    b.close()

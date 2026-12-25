import time
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch()
    for n in range(24):  # wait for the new version, at most 12 minutes
        pg = b.new_page(viewport=dict(width=1280, height=900)); pg.goto(f"https://teja3804.github.io/TheInterstingGame/?n={n}#risk"); pg.wait_for_timeout(5000)
        t = pg.inner_text("main"); pg.close()
        if "No stop on the total loss" in t and "We also opened" in t: break
        time.sleep(25)
    print("TRIES", n); print(t[:1300]); print(t[t.find("Limits the account"):][:900]); print(t[t.find("We also opened"):][:300])
    for w in (1280, 390):
        for v in ("paper", "stocks", "risk", "exits", "strategies", "data"):
            pg = b.new_page(viewport=dict(width=w, height=900)); errs = []
            pg.on("pageerror", lambda e: errs.append(str(e))); pg.goto("https://teja3804.github.io/TheInterstingGame/#" + v); pg.wait_for_timeout(4000)
            t = pg.inner_text("main"); print("PAGE", v, w, pg.evaluate("document.documentElement.scrollWidth"), errs, len(t))
            if v == "paper" and w == 1280: print([x for x in t.split("\n") if "Open " in x or "Close " in x][:9])
            pg.close()
    b.close()

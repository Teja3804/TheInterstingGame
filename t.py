import time
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport=dict(width=1280,height=900)); pg.on('pageerror',lambda e:print('PAGEERR',e)); pg.goto('https://teja3804.github.io/TheInterstingGame/?x=%d#paper'%time.time()); pg.wait_for_timeout(15000)
    print('SEE',pg.locator('.live-note').inner_text(),'|',pg.locator('.stat-row').first.inner_text().replace('\n',' ')[:200]); print('SEE',[h.inner_text() for h in pg.locator('h2').all()])
    for i in range(2): print('SEE NET',pg.locator('.stat-row').nth(1).inner_text().replace('\n',' ')); pg.wait_for_timeout(9000)
    print('SEE CHARGES',pg.locator('section',has_text='paid on entry').last.inner_text().replace('\n',' ')[:500]); b.close()

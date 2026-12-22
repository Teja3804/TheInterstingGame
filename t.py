import time
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport=dict(width=1280,height=900)); pg.on('pageerror',lambda e:print('PAGEERR',e)); pg.goto('https://teja3804.github.io/TheInterstingGame/?x=%d#paper'%time.time()); 
    for i in range(6):
        pg.wait_for_timeout(8000); print('SEE',pg.locator('.live-note').inner_text() if pg.locator('.live-note').count() else 'no live note','|',pg.locator('.stat-row').first.inner_text().replace('\n',' ')[:75],'|',[' '.join(r.inner_text().split()[:1]+r.locator('td').nth(1).inner_text().split()+r.locator('td').nth(2).inner_text().split()) for r in pg.locator('table').first.locator('tbody tr').all()])
    b.close()

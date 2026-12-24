import time
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport=dict(width=1280,height=900)); pg.on('pageerror',lambda e:print('PAGEERR',e)); pg.goto('https://teja3804.github.io/TheInterstingGame/?x=%d#paper'%time.time()); pg.wait_for_timeout(15000)
    print('SEE',pg.locator('.live-note').inner_text(),'|',pg.locator('.stat-row').first.inner_text().replace('\n',' ')); 
    for r in pg.locator('table').first.locator('tbody tr').all(): print('SEE',r.inner_text().replace('\n',' ').replace('\t',' | ')[:150])
    print('SEE',[x.inner_text() for x in pg.locator('.notice').all()])
    for r in pg.locator('section',has_text='Trade history').last.locator('tbody tr').all()[:7]: print('SEE',r.inner_text().replace('\n',' ').replace('\t',' | ')[:150])
    b.close()

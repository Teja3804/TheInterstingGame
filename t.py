import time, urllib.request, sys
from playwright.sync_api import sync_playwright
U='https://teja3804.github.io/TheInterstingGame/'
for _ in range(80):
    if 'theme-color' in urllib.request.urlopen(U+f'?{time.time()}').read().decode(): break
    time.sleep(15)
else: sys.exit('LOOK still old')
bad=0
with sync_playwright() as p:
    b=p.chromium.launch()
    for w in (1280,390):
        g=b.new_page(viewport={'width':w,'height':900}); g.on('pageerror',lambda e:print('LOOK ERR',e))
        for v in ('paper','wrt','risk','exits','strategies','data'):
            g.goto('about:blank'); g.goto(U+'#'+v); g.wait_for_timeout(5000)
            print('LOOK',w,v,g.evaluate("[document.documentElement.scrollWidth,document.querySelectorAll('.panel').length,document.querySelectorAll('.notice-error').length,[...document.fonts].map(f=>f.status).join()]"),g.inner_text('main')[:90].replace('\n',' | '))
        print('LOOK',g.inner_text('.standing-note'))

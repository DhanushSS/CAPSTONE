"""Optional UI check. Use Playwright with a Chromium executable of your choice."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import os
HERE=Path(__file__).resolve().parent
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM'),headless=True,args=['--disable-gpu'])
    print('Chromium',b.version)
    for w,h in [(1340,900),(390,844)]:
        page=b.new_page(viewport={'width':w,'height':h})
        errors=[]
        page.on('pageerror',lambda exc:errors.append(str(exc)))
        page.goto((HERE/'VerdictTrace_SUMO_Lab.html').as_uri())
        assert not errors,errors
        assert '6,843' in page.locator('#cards').inner_text()
        if os.environ.get('CAPTURE'):
            page.screenshot(path=str(Path(os.environ['CAPTURE'])/f'lab{w}.png'),full_page=True)
        for road in ['signals','express','stops']:
            page.select_option('#road',road)
            for mode in ['busy','clear']:
                page.select_option('#link',mode)
                assert page.locator('#scores tbody tr').count()==9
                for value in page.locator('#method option').evaluate_all('elements=>elements.map(el=>el.value)'):
                    page.select_option('#method',value)
                    assert page.locator('#classes tbody tr').count()==7
                    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                for k in ['16','36','81','86']:
                    page.select_option('#case',k)
                    assert 'second '+k+' ' in page.locator('#caseid').inner_text()
                for q in ['0','1','5']:
                    page.locator('#switch').fill(q)
                    rate=float(page.locator('#relative').inner_text().rstrip('%'))
                    if q=='0':assert rate==0
                    elif q=='1':assert 2.94<rate<2.99
                    else:assert rate>10
                assert not errors,errors
        print('Passed',w,h)
        page.close()
    b.close()

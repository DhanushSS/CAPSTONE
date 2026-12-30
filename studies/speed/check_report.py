"""Optional UI regression check for the offline report only. Requires Playwright and Chromium."""
import json, os
from pathlib import Path
from playwright.sync_api import sync_playwright
root = Path(__file__).resolve().parent
summary = json.loads((root/'results/summary.json').read_text())
with sync_playwright() as pw:
    app = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM'),
                             args=['--disable-dev-shm-usage'])
    for width in (1366,390):
        page = app.new_page(viewport={'width':width,'height':940})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('request',lambda r: errors.append(r.url) if not r.url.startswith('file:') else None)
        page.goto((root/'VerdictTrace_Speed_Study.html').as_uri())
        assert page.locator('#score tr').count() == 4
        assert page.locator('#score tr.active td').all_text_contents()[1:] == ['2,001','0','48.04%','17,293','1']
        if os.environ.get('SNAPSHOTS'):
            page.screenshot(path=str(Path(os.environ['SNAPSHOTS'])/f'study{width}.png'),full_page=True)
        count = 0
        for batch in ('old','new'):
            page.select_option('#batch',batch)
            for key,c in summary[batch]['conditions'].items():
                cond, link = key.split('/')
                page.select_option('#link',link)
                page.select_option('#case',cond)
                tr = page.locator('#score tr.active td').all_text_contents()
                assert tr[1:3]==[f"{c['guarded_correct']:,}",f"{c['guarded_wrong']:,}"]
                assert tr[5]==f"{c['prior_errors']+c['journal_errors']+c['guarded_wrong']:,}"
                assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                count += 1
        page.select_option('#link','busy')
        page.select_option('#case','block_glitch')
        page.locator('#cost').press('End')
        assert page.locator('#costOut').inner_text()=='50'
        assert '2,001' in page.locator('#utility').inner_text()
        page.locator('details summary').last.click()
        for alt in ('additional','discrete'):
            page.select_option('#example',alt)
            assert page.locator('#samples tr').count()==8
            assert 'Drive 638' in page.locator('#world').inner_text()
        assert not errors, errors
        assert count == 38
        print('Viewport', width, 'passed', count, 'configurations, cost control and both examples.')
        page.close()
    app.close()

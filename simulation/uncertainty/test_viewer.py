"""Optional local UI test, run directly with Playwright and a Chromium executable."""
import os,json
from pathlib import Path
def main():
    from playwright.sync_api import sync_playwright
    root=Path(__file__).resolve().parent
    problems=[]
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM') or None,args=['--no-sandbox','--disable-dev-shm-usage'])
        for w,h in [(1360,940),(390,844)]:
            page=browser.new_page(viewport={'width':w,'height':h})
            page.on('pageerror',lambda e:problems.append(str(e)))
            page.on('request',lambda r:None if r.url.startswith('file:') else problems.append(r.url))
            page.goto((root/'VerdictTrace_Evidence_Explorer.html').as_uri())
            assert '2,069 more' in page.locator('#finding').inner_text()
            if os.getenv('SCREENSHOTS'):
                page.screenshot(path=str(Path(os.environ['SCREENSHOTS'])/(str(w)+'.png')))
            for batch,primary in [('results','proposed'),('wide','wide')]:
                page.select_option('#batch',batch)
                tables=json.loads((root/batch/'summary.json').read_text())['tables']
                for k,summary in tables.items():
                    case,link,road=k.split('/')
                    page.evaluate("""([c,l,r])=>{for(const [k,v] of Object.entries({noise:c,link:l,road:r})){const sel=document.getElementById(k);sel.value=v;sel.dispatchEvent(new Event('change'))}}""",[case,link,road])
                    item=summary[primary]
                    assert page.locator('#counts tr').count()==len(summary)
                    row=page.locator('#counts .focus td').all_inner_texts()
                    n=item['n']
                    pc=(20000*item['answers']+n)//(2*n)
                    assert row[1:]==[f"{pc//100}.{pc%100:02d}%"]+[f'{q:,}' for q in (item['answers'],item['unanswered'],item['errors'],item['added']['answers'],item['added']['errors'])],(row,k)
                    assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
            page.click('#stale')
            assert page.locator('#evidence .focus').count()==3
            assert '616001' in page.locator('#scenario').inner_text()
            page.click('#swap')
            assert '616002' in page.locator('#scenario').inner_text()
            page.click('#reset')
            assert '2,069 more' in page.locator('#finding').inner_text()
            print(w,'px verified 84 combinations, examples and reset')
            page.close()
        browser.close()
    assert not problems,problems
if __name__=='__main__':main()

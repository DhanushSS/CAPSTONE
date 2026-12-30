"""Optional browser checks. Set CHROMIUM to an installed Chromium binary."""
from pathlib import Path
import os,json
def main():
    from playwright.sync_api import sync_playwright
    home=Path(__file__).resolve().parent
    errors=[]
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM'),args=['--no-sandbox','--disable-dev-shm-usage'])
        for width in (1320,390):
            page=b.new_page(viewport={'width':width,'height':850})
            page.on('pageerror',lambda x:errors.append(str(x)))
            page.on('request',lambda q:None if q.url.startswith('file:') else errors.append(q.url))
            page.goto((home/'VerdictTrace_Identity_Study.html').as_uri())
            assert '216 new errors' in page.inner_text('#finding')
            if os.environ.get('CAPTURE'):
                page.screenshot(path=str(Path(os.environ['CAPTURE'])/f'identity{width}.png'))
            count=0
            for stage,m in [('results','aligned'),('parallel_results','two_axes'),('fresh_results','one')]:
                page.select_option('#stage',stage)
                for key,table in json.loads((home/stage/'summary.json').read_text())['tables'].items():
                    if stage=='results' and not key.endswith('/both/both'):continue
                    case,link,sub=key.replace('/both/both','/all').split('/')
                    page.evaluate("""([c,l,s])=>{for (const [k,v] of Object.entries({condition:c,link:l,subset:s})){document.getElementById(k).value=v}; document.getElementById('condition').dispatchEvent(new Event('change'))}""",[case,link,sub])
                    v=table[m]
                    row=page.locator('.best td').all_inner_texts()
                    assert [int(t.replace(',','')) for t in row[2:]]==[v['answers'],v['n']-v['answers'],v['errors'],v['added'],v['wrong']]
                    assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
                    count+=1
            assert count==54
            page.click('#reset')
            assert '216 new errors' in page.inner_text('#finding')
            for i,word in [(16,'Below'),(17,'At least'),(18,'At least')]:
                page.locator('#pos').evaluate("(e,x)=>{e.value=x;e.dispatchEvent(new Event('input'))}",i)
                assert word in page.inner_text('#explain')
            print('Passed',width,count,'comparisons and interval boundary')
            page.close()
        assert not errors,errors
        b.close()
if __name__=='__main__':main()

"""Optional local-file UI smoke test with Playwright and Chromium."""
from pathlib import Path
import shutil,sys
from playwright.sync_api import sync_playwright
BASE=Path(__file__).resolve().parent
def test():
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        for w,h in [(1330,900),(390,844)]:
            page=browser.new_page(viewport={"width":w,"height":h})
            errors=[]
            page.on("pageerror",lambda err:errors.append(str(err)))
            page.on("request",lambda req:errors.append(req.url) if not req.url.startswith("file:") else None)
            page.goto((BASE/"VerdictTrace_Transfer_Lab.html").as_uri())
            assert not errors,errors
            assert "4,971" in page.inner_text("#headlines")
            assert "1,669" not in page.inner_text("#takeaway")
            if len(sys.argv)>1:
                page.screenshot(path=str(Path(sys.argv[1])/f"proof-{w}.png"))
            for motion in ("route","smooth","changed"):
                page.select_option("#motion",motion)
                for choice in ("blind","copy_bias","one_biased","independent","common_bias"):
                    page.select_option("#condition",choice)
                    assert page.locator("#stats tbody tr").count()==6
                    assert page.locator("#models tbody tr").count()==7
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    assert not errors,errors
            assert "1,669" in page.inner_text("#takeaway")
            for bias in ("clean","bias"):
                page.select_option("#bias",bias)
                for rho in ("0","50","90","99","100"):
                    page.select_option("#corr",rho)
                    assert page.locator("#noisebox tr").count()==3
            assert "undefined" in page.inner_text("#noiseword")
            assert "received" in page.inner_text("#record")
            for key,n in (("holds",5),("unresolved",98),("changed",None),("flags",175),("all",288)):
                page.select_option("#pick",key)
                if n:
                    assert page.locator("#case option").count()==n
                assert page.locator("#case option").count()>1
                assert page.locator("#prev").is_disabled()
                page.click("#next")
                assert page.locator("#prev").is_enabled()
                page.click("#prev")
                assert page.locator("#prev").is_disabled()
            page.click("#example")
            assert "Window 32" in page.inner_text("#record")
            assert not errors,errors
            print(w,"px OK. Motion and condition combinations, 10 noise settings, five filters, case navigation and network isolation checked.")
        browser.close()
if __name__=="__main__":
    test()

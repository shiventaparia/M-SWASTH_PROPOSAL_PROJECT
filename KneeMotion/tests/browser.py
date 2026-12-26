from playwright.sync_api import sync_playwright, expect
from pathlib import Path
import os
with sync_playwright() as p:
    b=p.chromium.launch(headless=True, **({"executable_path": os.environ["CHROMIUM_PATH"]} if "CHROMIUM_PATH" in os.environ else {}))
    page=b.new_page(viewport={'width':1350,'height':1050})
    errors=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.goto(Path('index.html').resolve().as_uri())
    assert page.inner_text('#count')=='5'
    assert page.is_disabled('#start')
    assert 'Demo and file import' in page.text_content('#serialhelp')
    page.emulate_media(media='print')
    assert page.is_visible('#benchreport')
    assert 'Synthetic' in page.inner_text('#reportsource')
    assert '5 completed cycles' in page.inner_text('#reportmotion')
    assert not page.is_visible('#margin')
    page.emulate_media(media='screen')
    page.screenshot(path='dashboard.png',full_page=True)
    page.click('#pin')
    page.click('#fault')
    assert page.is_disabled('#features')
    page.check('#legacy')
    page.set_input_files('#file','examples/steady.csv')
    expect(page.locator('#history')).to_contain_text('change')
    page.click('#demo')
    page.on('dialog',lambda d:d.accept())
    with page.expect_download() as d:
        page.click('#save')
    page.set_input_files('#file',{'name':'session.json','mimeType':'application/json','buffer':d.value.path().read_bytes()})
    expect(page.locator('#peak')).to_contain_text('625')
    page.set_viewport_size({'width':390,'height':844})
    assert page.evaluate("document.body.scrollWidth<=innerWidth")
    assert not errors,errors
    print('Dashboard, gap, CSV, session reload, comparison and mobile passed')
    b.close()
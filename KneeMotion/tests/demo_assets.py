"""Render actual dashboard screenshots and a 30-second synthetic UI walkthrough.
Requires Playwright Chromium and Pillow. No sensor recording or person data."""
from pathlib import Path
from io import BytesIO
from PIL import Image
from playwright.sync_api import sync_playwright
out=Path("demo-assets")
out.mkdir(exist_ok=True)
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True)
    page=browser.new_page(viewport={"width":1100,"height":850},device_scale_factor=1)
    page.goto(Path("index.html").resolve().as_uri())
    page.screenshot(path=str(out/"dashboard.png"),full_page=True)
    frames=[]
    for action,seconds in [(None,10),("#pin",5),("#fault",8),("#demo",7)]:
        if action: page.click(action)
        frame=Image.open(BytesIO(page.screenshot())).convert("RGB")
        frame.thumbnail((900,700))
        frames.append((frame.convert("P",palette=Image.Palette.ADAPTIVE),seconds*1000))
    frames[0][0].save(out/"demo.gif",save_all=True,append_images=[f for f,_ in frames[1:]],duration=[d for _,d in frames],loop=0,disposal=2)
    browser.close()

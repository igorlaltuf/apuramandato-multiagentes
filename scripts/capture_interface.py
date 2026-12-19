"""Captura local de tela; não executa a aprovação humana e não grava webcam."""

import asyncio

from playwright.async_api import async_playwright


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            executable_path="/usr/bin/chromium",
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        page = await browser.new_page(viewport={"width": 1440, "height": 1100})
        await page.goto("http://127.0.0.1:8501/?thread=human-review-001")
        await page.get_by_text("Revisão editorial humana", exact=True).wait_for(timeout=30000)
        await page.wait_for_timeout(1200)
        await page.screenshot(path="entregaveis/interface.png", full_page=True)
        print({"screenshot": "entregaveis/interface.png", "title": await page.title()})
        await browser.close()


asyncio.run(main())

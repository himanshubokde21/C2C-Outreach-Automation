"""Interactive login helper that saves browser state for later searches."""
import asyncio
from storage import ROOT


async def setup_session():
    try:
        from playwright.async_api import async_playwright
    except ImportError as exc:
        raise RuntimeError("Install requirements and run 'playwright install chromium'.") from exc
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()
        await page.goto("https://www.linkedin.com/login", wait_until="domcontentloaded")
        input("Complete login and any security checks in the browser, then press Enter here...")
        if "linkedin.com" not in page.url or any(path in page.url.lower() for path in ("/login", "/checkpoint", "/authwall")):
            await browser.close()
            raise RuntimeError("Login or security verification is still in progress. Complete it until your logged-in LinkedIn feed is visible, then run option 2 again and press Enter.")
        await context.storage_state(path=str(ROOT / "session.json"))
        await browser.close()
    print("Session saved locally.")


def run():
    asyncio.run(setup_session())

import asyncio
import re
import shutil
from urllib.parse import urlparse

_gate = asyncio.Semaphore(1)


def cards(labels, nonstop, limit):
    rows = []
    for label in dict.fromkeys(labels):
        text = " ".join(label.split())
        if not text.startswith("From ") or "Total duration" not in text or "Leaves " not in text:
            continue
        if nonstop and ". Nonstop flight" not in text:
            continue
        # Keep the original currency and date wording, including "From".
        rows.append({"summary": text.removesuffix("Select flight").strip()})
        if len(rows) >= limit:
            break
    return rows


async def rendered(query, nonstop, limit):
    from playwright.async_api import async_playwright, TimeoutError
    async with _gate, async_playwright() as engine:
        browser = await engine.chromium.launch(executable_path=shutil.which("chromium"))
        try:
            page = await browser.new_page(locale="en-US")
            response = await page.goto(query.url(), wait_until="domcontentloaded", timeout=15000)
            if not response or not response.ok or urlparse(page.url).hostname != "www.google.com":
                return [], "page_unavailable"
            selector = '[aria-label^="From "][aria-label*="Total duration"]'
            try:
                await page.wait_for_selector(selector, state="attached", timeout=11000)
            except TimeoutError:
                import os
                if os.getenv("FLIGHTS_SMOKE") == "1":
                    print("Probe page", (await page.locator("body").inner_text())[:800].replace("\n"," "), flush=True)
                return [], "no_cards"
            labels = await page.locator(selector).evaluate_all(
                "nodes => nodes.map(n => n.getAttribute('aria-label'))")
            return cards(labels, nonstop, limit), "cards"
        finally:
            await browser.close()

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
            from fli.search._proto import encode_tfs_payload, encode_tfs_segment
            data = query.pb()
            segments = b"".join(encode_tfs_segment(
                leg.from_airport.airport, leg.to_airport.airport, leg.date,
                max_stops=0 if nonstop else None) for leg in data.data)
            code = encode_tfs_payload(segments, is_one_way=len(data.data)==1,
                passengers=list(data.passengers), seat=data.seat, pin_max_u64=True)
            target = f"https://www.google.com/travel/flights/search?tfs={code}&hl=en&curr={query.currency}"
            response = await page.goto(target, wait_until="domcontentloaded", timeout=15000)
            if not response or not response.ok or urlparse(page.url).hostname != "www.google.com":
                return [], "page_unavailable"
            selector = '[aria-label^="From "][aria-label*="Total duration"]'
            try:
                await page.wait_for_selector(selector, state="attached", timeout=11000)
            except TimeoutError:
                body = await page.locator("body").inner_text(timeout=1500)
                if "Find cheap flights to anywhere" in body:
                    return [], "landing_page"
                if "unusual traffic" in body.lower():
                    return [], "access_limited"
                return [], "no_cards"
            labels = await page.locator(selector).evaluate_all(
                "nodes => nodes.map(n => n.getAttribute('aria-label'))")
            return cards(labels, nonstop, limit), "cards"
        finally:
            await browser.close()

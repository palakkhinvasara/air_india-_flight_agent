import asyncio
import json
from playwright.async_api import async_playwright
from playwright_stealth import stealth_async
import httpx

# pip install playwright playwright-stealth httpx
# playwright install chromium


class FlightStatusAgent:
    def __init__(self, headless=False, use_real_chrome=True):
        self.headless = headless
        self.use_real_chrome = use_real_chrome
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None
        self.captured_response = None

    async def init(self):
        self.playwright = await async_playwright().start()

        launch_kwargs = {
            "headless": self.headless,
            "args": [
                "--disable-blink-features=AutomationControlled",
                "--disable-features=IsolateOrigins,site-per-process",
                "--no-sandbox",
                "--disable-dev-shm-usage",
            ],
        }
        # Use real installed Chrome instead of bundled Chromium —
        # requires Chrome to be installed on the machine.
        if self.use_real_chrome:
            launch_kwargs["channel"] = "chrome"

        self.browser = await self.playwright.chromium.launch(**launch_kwargs)

        self.context = await self.browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/122.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1366, "height": 768},
            locale="en-US",
            extra_http_headers={"Accept-Language": "en-US,en;q=0.9"},
        )

        self.page = await self.context.new_page()

        # Patch automation-detectable JS properties (navigator.webdriver, etc.)
        await stealth_async(self.page)

        # Capture the flight-status API response when it fires
        self.page.on("response", self._handle_response)

    async def _handle_response(self, response):
        if "flight-information" in response.url or "flight-status" in response.url:
            try:
                if "application/json" in response.headers.get("content-type", ""):
                    self.captured_response = await response.json()
            except Exception:
                pass  # not all matching responses will be JSON bodies

    async def get_flight_status(self, origin, destination, date, flight_number=None):
        if not self.page:
            await self.init()

        try:
            await self.page.goto(
                "https://www.airindia.com/in/en/manage/flight-status.html",
                wait_until="domcontentloaded",
                timeout=30000,
            )
        except Exception as e:
            print(f"Navigation failed: {e}")
            return None

        # --- FORM INTERACTION — SELECTORS ARE PLACEHOLDERS ---
        # Open DevTools on the real page, inspect the flight-status form,
        # and replace these selectors with the actual ones.
        try:
            await self.page.wait_for_selector('[data-testid="flight-status-form"]', timeout=15000)

            if flight_number:
                await self.page.fill('input[name="flightNumber"]', flight_number)
            else:
                await self.page.fill('input[name="origin"]', origin)
                await self.page.fill('input[name="destination"]', destination)

            await self.page.fill('input[name="departureDate"]', date)
            await self.page.click('button[type="submit"]')

        except Exception as e:
            print(f"Form interaction failed (selectors likely need updating): {e}")
            return None

        # Give the XHR time to fire and be captured by _handle_response
        for _ in range(20):  # up to ~10s
            if self.captured_response:
                break
            await asyncio.sleep(0.5)

        return self.captured_response

    async def close(self):
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()


async def get_flight_status(self, origin, destination, date, flight_number=None):
    if not self.page:
        await self.init()

    try:
        await self.page.goto(
            "https://www.airindia.com/in/en/manage/flight-status.html",
            wait_until="domcontentloaded",
            timeout=30000,
        )
    except Exception as e:
        print(f"Navigation failed: {e}")
        return None

    # Give the page a moment to render client-side content
    await self.page.wait_for_timeout(3000)

    # --- DEBUG: dump real form elements on the main page ---
    inputs = await self.page.eval_on_selector_all(
        "input, button, select, textarea",
        "els => els.map(e => ({tag: e.tagName, name: e.name, id: e.id, type: e.type, placeholder: e.placeholder, class: e.className, text: e.innerText}))"
    )
    print("=== MAIN PAGE ELEMENTS ===")
    print(json.dumps(inputs, indent=2))

    # --- DEBUG: check for iframes (booking widgets are often embedded) ---
    print("=== FRAMES ON PAGE ===")
    for f in self.page.frames:
        print(f.url)

    # Stop here for now — don't attempt form fill until selectors are confirmed
    return None

async def main():
    agent = FlightStatusAgent(headless=False, use_real_chrome=True)
    try:
        await agent.get_flight_status(origin="DED", destination="DEL", date="2026-07-01")
    finally:
        await agent.close()


if __name__ == "__main__":
    asyncio.run(main())
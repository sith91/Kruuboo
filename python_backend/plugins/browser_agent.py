import os
import asyncio
import re
from typing import Optional, Dict, Any, List
from plugins.base_plugin import BasePlugin

class BrowserAgent(BasePlugin):
    """
    Intelligent Web Browser Automation Agent powered by Playwright.
    Executes automated navigation, multi-step search & booking workflows,
    form filling, interactive clicking, and semantic DOM extraction.
    """

    def __init__(self, headless: bool = False):
        self._headless = headless
        self._playwright = None
        self._browser = None
        self._context = None
        self._page = None

    @property
    def name(self) -> str:
        return "browser_agent"

    def get_capabilities(self) -> list[str]:
        return [
            "navigate",
            "search_web",
            "book_hotel",
            "click",
            "type_text",
            "extract_page_content",
            "take_screenshot",
            "close"
        ]

    async def _ensure_browser(self):
        """Lazy initializer for Playwright browser and page instance."""
        if self._page is not None and not self._page.is_closed():
            return self._page

        from playwright.async_api import async_playwright
        if self._playwright is None:
            self._playwright = await async_playwright().start()

        if self._browser is None or not self._browser.is_connected():
            self._browser = await self._playwright.chromium.launch(
                headless=self._headless,
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--start-maximized"
                ]
            )

        if self._context is None:
            self._context = await self._browser.new_context(
                viewport=None,
                user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
            )

        self._page = await self._context.new_page()
        return self._page

    def execute(self, action: str, params: dict) -> str:
        """
        Synchronous entry point compliant with BasePlugin interface.
        Runs the async workflow on the active event loop or a fresh one.
        """
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # We are in an active event loop, run via nest_asyncio or worker thread
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as pool:
                    return pool.submit(asyncio.run, self._execute_async(action, params)).result()
            else:
                return loop.run_until_complete(self._execute_async(action, params))
        except RuntimeError:
            return asyncio.run(self._execute_async(action, params))

    async def _execute_async(self, action: str, params: dict) -> str:
        """Asynchronous execution router for browser tasks."""
        try:
            if action == "navigate":
                url = params.get("url", "")
                return await self.navigate(url)

            elif action == "search_web":
                query = params.get("query", "")
                platform = params.get("platform", "google")
                return await self.search_web(query, platform=platform)

            elif action == "book_hotel":
                dest = params.get("destination", "")
                checkin = params.get("checkin", "")
                checkout = params.get("checkout", "")
                guests = params.get("guests", 2)
                budget = params.get("budget", None)
                return await self.book_hotel(dest, checkin, checkout, guests, budget)

            elif action == "click":
                target = params.get("target", "")
                return await self.click(target)

            elif action == "type_text":
                target = params.get("target", "")
                text = params.get("text", "")
                return await self.type_text(target, text)

            elif action == "extract_page_content":
                return await self.extract_page_content()

            elif action == "take_screenshot":
                path = params.get("path", "notes/browser_screenshot.png")
                return await self.take_screenshot(path)

            elif action == "close":
                return await self.close()

            else:
                return f"Unsupported browser agent action: '{action}'"

        except Exception as e:
            return f"Browser Agent Error: {str(e)}"

    async def navigate(self, url: str) -> str:
        """Navigate to any specified web URL."""
        if not url.startswith("http://") and not url.startswith("https://"):
            url = "https://" + url

        page = await self._ensure_browser()
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        title = await page.title()
        return f"Successfully navigated to '{title}' ({url})."

    async def search_web(self, query: str, platform: str = "google") -> str:
        """Perform search on popular web engines."""
        plat_lower = platform.lower()
        if "booking" in plat_lower:
            return await self.book_hotel(destination=query)
        elif "amazon" in plat_lower:
            url = f"https://www.amazon.com/s?k={query.replace(' ', '+')}"
        elif "youtube" in plat_lower:
            url = f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}"
        elif "bing" in plat_lower:
            url = f"https://www.bing.com/search?q={query.replace(' ', '+')}"
        else:
            url = f"https://www.google.com/search?q={query.replace(' ', '+')}"

        page = await self._ensure_browser()
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        title = await page.title()
        return f"Opened {platform.capitalize()} search for '{query}'. Page title: '{title}'."

    async def book_hotel(
        self,
        destination: str,
        checkin: str = "",
        checkout: str = "",
        guests: int = 2,
        budget: Optional[str] = None
    ) -> str:
        """
        Multi-step interactive Booking.com reservation & search workflow.
        Navigates destination, applies filters, and extracts top available hotel rooms.
        """
        dest_clean = destination.strip()
        search_url = f"https://www.booking.com/searchresults.html?ss={dest_clean.replace(' ', '+')}&group_adults={guests}"
        if checkin and checkout:
            search_url += f"&checkin={checkin}&checkout={checkout}"

        page = await self._ensure_browser()
        print(f"[BrowserAgent] Navigating to Booking.com for '{dest_clean}'...")
        await page.goto(search_url, wait_until="domcontentloaded", timeout=45000)
        await asyncio.sleep(2)  # Allow dynamic listing hydration

        # Dismiss modal / sign-in popups if present
        try:
            dismiss_btn = page.locator('button[aria-label="Dismiss sign-in info."], button[aria-label="Close"], button:has-text("Accept")')
            if await dismiss_btn.count() > 0:
                await dismiss_btn.first.click(timeout=3000)
        except Exception:
            pass

        # Extract top 3-5 property titles and prices from the page
        listings = []
        try:
            # Booking.com property card title selector
            card_locators = page.locator('[data-testid="property-card"]')
            count = min(await card_locators.count(), 5)

            for i in range(count):
                card = card_locators.nth(i)
                try:
                    title_elem = card.locator('[data-testid="title"]')
                    price_elem = card.locator('[data-testid="price-and-discounted-price"]')
                    rating_elem = card.locator('[data-testid="review-score"]')

                    title = await title_elem.inner_text() if await title_elem.count() > 0 else "Hotel"
                    price = await price_elem.inner_text() if await price_elem.count() > 0 else "Price on request"
                    rating = await rating_elem.inner_text() if await rating_elem.count() > 0 else ""
                    rating_first_line = rating.split("\n")[0] if rating else "N/A"

                    listings.append(f"{i+1}. **{title.strip()}** — {price.strip()} (Rating: {rating_first_line})")
                except Exception:
                    continue
        except Exception as e:
            print(f"[BrowserAgent] Listing parse notice: {e}")

        if listings:
            summary = "\n".join(listings)
            return (
                f"🏨 **Found top hotels in {dest_clean} on Booking.com:**\n\n"
                f"{summary}\n\n"
                f"🌐 *The browser window is open at the results page. Tell me which hotel you'd like to reserve to proceed to checkout!*"
            )
        else:
            title = await page.title()
            return f"Opened Booking.com for '{dest_clean}'. Currently displaying: '{title}'. You can review options directly in the open browser."

    async def click(self, target: str) -> str:
        """Click on button, link, or input element by semantic text or selector."""
        page = await self._ensure_browser()
        locator = page.locator(f'text="{target}"').first
        if await locator.count() == 0:
            locator = page.locator(target).first

        await locator.click(timeout=10000)
        return f"Clicked on element matching '{target}'."

    async def type_text(self, target: str, text: str) -> str:
        """Fill input field with text."""
        page = await self._ensure_browser()
        locator = page.locator(f'input[placeholder*="{target}"], textarea[placeholder*="{target}"]').first
        if await locator.count() == 0:
            locator = page.locator(target).first

        await locator.fill(text, timeout=10000)
        return f"Typed '{text}' into '{target}'."

    async def extract_page_content(self) -> str:
        """Extract visible text summary of the current page."""
        page = await self._ensure_browser()
        title = await page.title()
        text = await page.evaluate("() => document.body.innerText")
        # Truncate to first 1000 chars for concise LLM context
        clean_text = " ".join(text.split())[:1000]
        return f"**Page Title:** {title}\n**Content Snippet:** {clean_text}..."

    async def take_screenshot(self, output_path: str = "notes/browser_screenshot.png") -> str:
        """Capture screenshot of the active browser viewport."""
        os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else ".", exist_ok=True)
        page = await self._ensure_browser()
        await page.screenshot(path=output_path)
        return f"Saved screenshot to '{output_path}'."

    async def close(self) -> str:
        """Cleanly close active browser and context."""
        if self._context:
            await self._context.close()
            self._context = None
        if self._browser:
            await self._browser.close()
            self._browser = None
        if self._playwright:
            await self._playwright.stop()
            self._playwright = None
        self._page = None
        return "Browser closed successfully."

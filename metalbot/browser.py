from playwright.async_api import async_playwright

from metalbot.utils.browser_utils import BrowserUtils


class BrowserManagerPool:
    """
    Manages a single Chromium instance with multiple contexts.
    Supports shared login session via Playwright storage_state.
    """
    def __init__(self, pool_size=1, headless=True, storage_state_path=None):
        self.pool_size = pool_size
        self.headless = headless
        self.storage_state_path = storage_state_path
        self.playwright = None
        self.browser = None
        self.contexts = []
        self.pages = []

    async def __aenter__(self):
        launch_args = BrowserUtils.get_launch_args(self.headless)
        context_args = BrowserUtils.get_context_args(self.storage_state_path)

        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(**launch_args)

        # Create multiple isolated contexts using shared storage state if available
        for _ in range(self.pool_size):
            context = await self.browser.new_context(**context_args)
            page = await context.new_page()
            self.contexts.append(context)
            self.pages.append(page)

        return self.pages

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        for context in self.contexts:
            await context.close()

        await self.browser.close()
        await self.playwright.stop()

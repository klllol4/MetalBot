import asyncio
import logging

from playwright.async_api import Page, Response
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from metalbot.config import TIMEOUT


class PreOrderPage:
    def __init__(self, logger: logging.Logger, page: Page):
        self.logger = logger
        self.page = page

    async def load(self, url):
        """
        Loads the target URL and waits for DOM + JS to stabilize.
        """
        try:
            await self.page.goto(url, wait_until="domcontentloaded", timeout=TIMEOUT*1000)
        except PlaywrightTimeoutError:
            self.logger.error("Page load timed out, continuing with best effort.")
        except Exception as e:
            self.logger.error(f"Failed to load page: {e}")

    async def is_preorder_available(self):
        button = await self.page.query_selector('button[data-bs-text-key="msg.placePreOrder"]')
        return button is not None

    async def click_preorder_button_and_get_status(self) -> int:
        """
        Clicks the 'PLACE PRE-ORDER' button and returns the HTTP response status.
        If no matching response is detected, raises TimeoutError.
        """
        preorder_response_future = asyncio.Future()

        def handle_response(response: Response):
            # Match preorder API or POST requests likely triggered by this button
            if ("/cart/add" in response.url
                    and response.request.method == "POST"
                    and not preorder_response_future.done()):
                preorder_response_future.set_result(response)

        # Listen for network responses before clicking
        self.page.on("response", handle_response)

        # Click the button
        await self.page.click('button[data-bs-text-key="msg.placePreOrder"]')

        # Wait for the preorder request to complete
        try:
            response = await asyncio.wait_for(preorder_response_future, TIMEOUT)
            status = response.status
            self.logger.info(f"Pre-order HTTP {status}: {response.url}")
            return status
        except asyncio.TimeoutError:
            raise TimeoutError("No pre-order response detected (maybe JS queue or site overload?).")

    async def place_preorder(self) -> bool:
        try:
            status = await self.click_preorder_button_and_get_status()
            if status == 200:
                self.logger.info("Pre-order placed successfully!")
                return True
            elif status in (400, 401, 403, 404):
                self.logger.warning("Pre-order failed: unauthorized or invalid request.")
            elif status >= 500:
                self.logger.warning("Server error (retry suggested).")
            else:
                self.logger.error(f"Unexpected pre-order response: HTTP {status}")
            return False
        except TimeoutError as e:
            self.logger.error(e)
            return False

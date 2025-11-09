import asyncio
import logging

from playwright.async_api import Page, Response

from metalbot.config import TIMEOUT


class LoginPage:
    def __init__(self, logger: logging.Logger, page: Page):
        self.logger = logger
        self.page = page

    async def login(self, email: str, password: str, login_url: str) -> bool:
        """
        Perform login and determine success based on HTTP response code.
        """
        try:
            await self.page.goto(login_url, wait_until="domcontentloaded", timeout=TIMEOUT*1000)
            await self.page.wait_for_selector("#e-mail_address", timeout=TIMEOUT*1000)

            # Fill credentials
            await self.page.fill("#e-mail_address", email)
            await self.page.fill("#password", password)

            # Capture login API response
            login_response_future = asyncio.Future()

            def handle_response(response: Response):
                # Common API endpoints for login
                if ("/login" in response.url
                        and response.request.method == "POST"
                        and not login_response_future.done()):
                    login_response_future.set_result(response)

            self.page.on("response", handle_response)

            # Submit login form
            await self.page.click("#sign-in")

            # Wait for the login request to complete
            response = await asyncio.wait_for(login_response_future, TIMEOUT)
            status = response.status

            if status == 200:
                self.logger.info("Login successful! (HTTP 200)")
                return True
            elif status == 401:
                self.logger.warning("Login failed: Unauthorized (HTTP 401)")
            else:
                self.logger.warning(f"Unexpected login response: HTTP {status} ({response.url})")
            return False

        except asyncio.TimeoutError:
            self.logger.warning("Login request timed out (no response from server).")
        except Exception as e:
            self.logger.warning(f"Login failed: {e}")

        return False

    async def is_logged_in(self) -> bool:
        context = self.page.context
        request = await context.request.get("https://p-bandai.com/hk/mypage", max_redirects=0)
        return True if request.status == 200 else False

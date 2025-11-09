import aioconsole
import asyncio

from pathlib import Path
from playwright.async_api import async_playwright

from metalbot.utils.browser_utils import BrowserUtils
from metalbot.utils.logger import get_logger
from metalbot.browser import BrowserManagerPool
from metalbot.login_page import LoginPage
from metalbot.preorder_page import PreOrderPage
from metalbot.config import (
    TARGET_URL, CHECK_INTERVAL, HEADLESS, MAX_RETRIES,
    LOGIN_URL, ACCOUNT_EMAIL, ACCOUNT_PASSWORD,
    SESSION_CHECK_INTERVAL, SESSION_RETRY_LIMIT, STORAGE_STATE_PATH,
    BROWSER_POOL_SIZE
)


class MetalBot:
    def __init__(self):
        self.logger = get_logger("MetalBot")
        self.url = TARGET_URL
        self.stop_event = asyncio.Event()
        self.relogin_required = asyncio.Event()
        self.relogin_attempts = 0

    async def perform_login_once(self) -> bool:
        async with async_playwright() as p:
            launch_args = BrowserUtils.get_launch_args(HEADLESS)
            context_args = BrowserUtils.get_context_args()

            browser = await p.chromium.launch(**launch_args)
            context = await browser.new_context(**context_args)
            page = await context.new_page()

            login = LoginPage(self.logger, page)
            self.logger.info("Performing login to refresh session...")
            success = await login.login(
                email=ACCOUNT_EMAIL,
                password=ACCOUNT_PASSWORD,
                login_url=LOGIN_URL
            )

            if success:
                # Save the new session
                await context.storage_state(path=STORAGE_STATE_PATH)
                self.logger.info(f"Session refreshed and saved to {STORAGE_STATE_PATH}")
                self.relogin_attempts = 0  # reset counter
            else:
                self.logger.error("Session not refreshed due to failed login attempt")
                self.relogin_attempts += 1

            await browser.close()
            return success

    async def worker(self, page, worker_id):
        preorder = PreOrderPage(self.logger, page)
        login = LoginPage(self.logger, page)

        try:
            while not self.stop_event.is_set():
                # Wait if re-login is in progress
                if self.relogin_required.is_set():
                    self.logger.info(f"[Worker-{worker_id}] Waiting for re-login to complete...")
                    await asyncio.sleep(SESSION_CHECK_INTERVAL)
                    continue

                # Check if session expired
                if not await login.is_logged_in():
                    self.logger.warning(f"[Worker-{worker_id}] Session expired. Requesting re-login.")
                    self.relogin_required.set()
                    await asyncio.sleep(SESSION_CHECK_INTERVAL)
                    continue

                try:
                    await preorder.load(self.url)
                    available = await preorder.is_preorder_available()
                    if available:
                        self.logger.info(f"[Worker-{worker_id}] Found pre-order button!")
                        retries = 0
                        while not self.stop_event.is_set():
                            retries += 1
                            success = await preorder.place_preorder()
                            if success or retries >= MAX_RETRIES:
                                self.stop_event.set()
                            self.logger.info(f"[Worker-{worker_id}] Clicked on pre-order button, success: {success}")
                    else:
                        self.logger.info(f"[Worker-{worker_id}] Not available yet.")
                except Exception as e:
                    self.logger.error(f"[Worker-{worker_id}] Error: {e}")

                await asyncio.sleep(CHECK_INTERVAL)

        except asyncio.CancelledError:
            pass

    async def handle_relogin(self):
        while not self.stop_event.is_set():
            await self.relogin_required.wait()
            self.relogin_required.clear()

            success = False
            while not success:
                if self.relogin_attempts >= SESSION_RETRY_LIMIT:
                    self.logger.error("Too many failed re-login attempts. Stopping MetalBot.")
                    self.stop_event.set()
                    return

                try:
                    self.logger.info("Performing session re-login...")
                    success = await self.perform_login_once()
                    if success:
                        self.logger.info("Re-login successful. Workers will resume shortly.")
                except Exception as e:
                    self.logger.error(f"Re-login failed: {e}")

                await asyncio.sleep(SESSION_CHECK_INTERVAL)

    async def verify_storage_state_validity(self) -> bool:
        """
        Checks if the saved storage_state.json still has a valid session.
        Returns True if session is valid; False otherwise.
        """
        if not Path(STORAGE_STATE_PATH).exists():
            self.logger.info("No existing storage_state.json found.")
            return False

        try:
            async with async_playwright() as p:
                launch_args = BrowserUtils.get_launch_args(HEADLESS)
                context_args = BrowserUtils.get_context_args(STORAGE_STATE_PATH)

                browser = await p.chromium.launch(**launch_args)
                context = await browser.new_context(**context_args)
                page = await context.new_page()

                login = LoginPage(self.logger, page)
                valid = await login.is_logged_in()
                self.logger.info(f"Storage state is valid: {valid}")
                return valid
        except Exception as e:
            self.logger.error(f"Failed to validate {STORAGE_STATE_PATH}: {e}")
            return False

    async def _listen_for_stop_key(self):
        """Allow user to type 'q' or 'quit' asynchronously to stop the bot."""
        self.logger.info("Type 'q' or 'quit' + Enter to stop MetalBot anytime.")

        while not self.stop_event.is_set():
            try:
                user_input = await aioconsole.ainput()
            except (EOFError, KeyboardInterrupt):
                self.logger.warning("Input stream closed or interrupted. Stopping bot.")
                self.stop_event.set()
                break

            if user_input.strip().lower() in ("q", "quit"):
                self.logger.warning("User requested shutdown from console.")
                self.stop_event.set()
                break

    async def run(self):
        # Step 1: Initial login if not already logged in
        if not await self.verify_storage_state_validity():
            success = await self.perform_login_once()
            if not success:
                self.logger.error("Initial login failed. Stopping MetalBot.")
                return

        # Step 2: Launch concurrent workers + re-login handler
        self.logger.info(f"Starting MetalBot with {BROWSER_POOL_SIZE} workers.")
        stop_key_task = asyncio.create_task(self._listen_for_stop_key())
        async with BrowserManagerPool(
            pool_size=BROWSER_POOL_SIZE,
            headless=HEADLESS,
            storage_state_path=STORAGE_STATE_PATH
        ) as pages:
            tasks = [
                asyncio.create_task(self.worker(page, i + 1))
                for i, page in enumerate(pages)
            ]
            relogin_task = asyncio.create_task(self.handle_relogin())

            await self.stop_event.wait()
            await asyncio.gather(*tasks, return_exceptions=True)
            for task in tasks:
                task.cancel()
            relogin_task.cancel()
            stop_key_task.cancel()

        self.logger.info("MetalBot stopped after success or failure.")

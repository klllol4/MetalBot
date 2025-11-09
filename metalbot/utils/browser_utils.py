from pathlib import Path


class BrowserUtils:
    """Utility class for providing standardized Playwright browser and context settings."""

    @staticmethod
    def get_launch_args(headless: bool) -> dict:
        """
        Return the launch configuration for Playwright Chromium.
        """
        return {
            "headless": headless,
            "args": [
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
                "--disable-gpu",
                "--window-size=1920,1080",
            ],
        }

    @staticmethod
    def get_context_args(storage_state_path: str | None = None) -> dict:
        """
        Return the context configuration for each browser instance.
        Automatically loads storage state if available.
        """
        storage_state = (
            storage_state_path
            if storage_state_path and Path(storage_state_path).exists()
            else None
        )

        return {
            "viewport": {"width": 1920, "height": 1080},
            "locale": "en-US",
            "java_script_enabled": True,
            "user_agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "storage_state": storage_state,
        }

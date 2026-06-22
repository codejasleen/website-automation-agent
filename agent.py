from __future__ import annotations

import logging
import time
from pathlib import Path

from browser_controller import BrowserController
from config import Settings

logger = logging.getLogger("agent")


class WebsiteAutomationAgent:
    def __init__(self, settings: Settings):
        self.settings = settings

        self.run_dir = Path("runs") / time.strftime("%Y%m%d-%H%M%S")
        self.run_dir.mkdir(parents=True, exist_ok=True)

        self.browser = BrowserController(
            headless=settings.headless,
            viewport_width=settings.viewport_width,
            viewport_height=settings.viewport_height,
            nav_timeout_ms=settings.nav_timeout_ms,
            record_video_dir=str(self.run_dir)
            if settings.record_video
            else None,
        )

        self.screenshot_count = 0
    

    def save_screenshot(self, name="step"):
        png = self.browser.take_screenshot()
        self.screenshot_count += 1

        path = (
            self.run_dir
            / f"{self.screenshot_count:02d}-{name}.png"
        )

        path.write_bytes(png)

        logger.info("Saved screenshot: %s", path)

    def open(self):
        logger.info(self.browser.open_browser())

    def navigate(self):
        logger.info(
            self.browser.navigate_to_url(
                self.settings.target_url
            )
        )

        self.save_screenshot("page_loaded")

    def find_field(self, field_name: str):
        """
        Try multiple strategies to locate an input field.
        Returns a Playwright Locator.
        """

        page = self.browser.page

        strategies = [
            lambda: page.get_by_label(field_name, exact=False),
            lambda: page.get_by_placeholder(field_name),
            lambda: page.get_by_role("textbox", name=field_name),
            lambda: page.locator(f'input[name="{field_name.lower()}"]'),
            lambda: page.locator(f'textarea[name="{field_name.lower()}"]'),
            lambda: page.locator(f'input[id="{field_name.lower()}"]'),
            lambda: page.locator(f'textarea[id="{field_name.lower()}"]'),
            lambda: page.locator("input"),
            lambda: page.locator("textarea"),
        ]
        for strategy in strategies:
            try:
                locator = strategy()

                if locator.count() > 0:
                    logger.info("Found field '%s'", field_name)
                    return locator.first
            except Exception:
                pass

        raise Exception(f"Could not locate field: {field_name}")
    
    def fill_field(self, field_name: str, value: str):
        locator = self.find_field(field_name)

        locator.scroll_into_view_if_needed()

        locator.click()

        locator.fill(value)

        logger.info("%s filled with '%s'", field_name, value)

    def run(self) -> str:
        try:
            logger.info("Opening browser...")
            self.open()

            logger.info("Navigating to page...")
            self.navigate()

            # Scroll until the form is visible
            logger.info("Scrolling to form...")
            self.browser.scroll("down", 900)
            self.save_screenshot("form_visible")

            # Fill every field defined in config.py
            for field, value in self.settings.form_values.items():
                logger.info("Filling %s", field)
                self.fill_field(field, value)
                self.save_screenshot(field.lower())

            logger.info("Automation completed successfully.")

            return "Successfully filled all form fields."

        except Exception as e:
            logger.exception("Automation failed")
            return f"Automation failed: {e}"

        finally:
            # Always try to capture final state and close browser
            try:
                self.save_screenshot("final")
            except Exception:
                pass
            try:
                self.browser.close()
            except Exception:
                pass
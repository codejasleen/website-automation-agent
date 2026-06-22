"""BrowserController — the agent's "hands".

A thin, mechanical wrapper around Playwright (sync API). It implements the seven
primitive actions the assignment asks for and nothing more — no AI lives here.
Every method is small, single-purpose, and returns a short status string; the
agent layer pairs each action with a fresh screenshot so Claude can see the
result of what it just did.

Coordinate model: the browser runs at a fixed viewport with deviceScaleFactor=1,
and screenshots are captured at that native size. So an (x, y) reported against a
screenshot maps 1:1 to a mouse position on the page.
"""

from __future__ import annotations

import base64
import io
import logging

from PIL import Image

from playwright.sync_api import (
    Error as PlaywrightError,
    Page,
    TimeoutError as PlaywrightTimeoutError,
    sync_playwright,
)

logger = logging.getLogger("agent.browser")


class BrowserController:
    def __init__(
        self,
        *,
        headless: bool = False,
        viewport_width: int = 1280,
        viewport_height: int = 800,
        nav_timeout_ms: int = 30_000,
        record_video_dir: str | None = None,
    ) -> None:
        self.headless = headless
        self.viewport_width = viewport_width
        self.viewport_height = viewport_height
        self.nav_timeout_ms = nav_timeout_ms
        # If set, Playwright records the whole session to a .webm in this dir.
        self.record_video_dir = record_video_dir

        self._playwright = None
        self._browser = None
        self._context = None
        self._page: Page | None = None
        self._cdp = None  # CDP session used for flicker-free surface capture
        self.video_path: str | None = None

    # -- lifecycle ---------------------------------------------------------

    @property
    def page(self) -> Page:
        if self._page is None:
            raise RuntimeError("Browser is not open. Call open_browser() first.")
        return self._page

    def open_browser(self) -> str:
        """Launch Chromium and create a single page at the configured viewport."""
        if self._page is not None:
            return "Browser is already open."

        self._playwright = sync_playwright().start()
        self._browser = self._playwright.chromium.launch(headless=self.headless)
        context_kwargs: dict = {
            "viewport": {"width": self.viewport_width, "height": self.viewport_height},
            "device_scale_factor": 1,
        }
        if self.record_video_dir:
            context_kwargs["record_video_dir"] = self.record_video_dir
            context_kwargs["record_video_size"] = {
                "width": self.viewport_width,
                "height": self.viewport_height,
            }
        self._context = self._browser.new_context(**context_kwargs)
        self._page = self._context.new_page()
        self._page.set_default_timeout(self.nav_timeout_ms)
        # Open a CDP session so we can capture screenshots straight from the
        # compositor surface (no on-screen repaint => no visible flash in headed mode).
        try:
            self._cdp = self._context.new_cdp_session(self._page)
        except PlaywrightError as exc:  # pragma: no cover - older Chromium / edge cases
            logger.warning("CDP session unavailable, falling back to page.screenshot: %s", exc)
            self._cdp = None
        logger.info("Browser opened (%dx%d, headless=%s)", self.viewport_width, self.viewport_height, self.headless)
        return f"Browser opened at {self.viewport_width}x{self.viewport_height}."

    def close(self) -> None:
        """Tear everything down. Safe to call multiple times."""
        try:
            # Grab the video path before closing; the file is finalized on close.
            if self._page is not None and self.record_video_dir:
                try:
                    self.video_path = self._page.video.path()
                except PlaywrightError:
                    self.video_path = None
            if self._context is not None:
                self._context.close()
            if self._browser is not None:
                self._browser.close()
            if self._playwright is not None:
                self._playwright.stop()
        except PlaywrightError as exc:  # pragma: no cover - best-effort cleanup
            logger.warning("Error during browser cleanup: %s", exc)
        finally:
            self._page = self._browser = self._context = self._playwright = None
            self._cdp = None
            logger.info("Browser closed.")

    # -- primitive actions -------------------------------------------------

    def navigate_to_url(self, url: str) -> str:
        try:
            self.page.goto(url, wait_until="domcontentloaded")
            # Give client-rendered (React) content a moment to paint.
            self.page.wait_for_timeout(1500)
            logger.info("Navigated to %s", url)
            return f"Navigated to {url}. Page title: {self.page.title()!r}."
        except PlaywrightTimeoutError:
            return f"Timed out loading {url}. The page may be slow or unreachable."
        except PlaywrightError as exc:
            return f"Failed to navigate to {url}: {exc}"

    def take_screenshot(self) -> bytes:
        """Return a PNG of the current viewport, always sized to the CSS viewport.

        Prefers a CDP surface capture (`Page.captureScreenshot` with
        `fromSurface=true`), which reads the already-composited frame from the
        GPU without forcing a repaint — so there's no on-screen flash in headed
        mode (unlike `page.screenshot()`).

        Catch: on a Retina/HiDPI display the surface is at physical resolution
        (e.g. 2560x1600 for a 1280x800 viewport). The model must see the image
        at the SAME pixel scale we click in, so we downscale the capture back to
        the CSS viewport size. That keeps the (x, y) Claude reports 1:1 with the
        mouse position, regardless of display DPI.
        """
        if self._cdp is not None:
            try:
                result = self._cdp.send(
                    "Page.captureScreenshot",
                    {"format": "png", "fromSurface": True, "captureBeyondViewport": False},
                )
                png = base64.b64decode(result["data"])
                return self._normalize_to_viewport(png)
            except PlaywrightError as exc:
                logger.warning("CDP screenshot failed, falling back: %s", exc)
        # Playwright's page.screenshot() already returns CSS-pixel dimensions.
        return self.page.screenshot(full_page=False)

    def _normalize_to_viewport(self, png: bytes) -> bytes:
        """Downscale a (possibly HiDPI) capture to the exact CSS viewport size."""
        target = (self.viewport_width, self.viewport_height)
        with Image.open(io.BytesIO(png)) as img:
            if img.size == target:
                return png
            resized = img.resize(target, Image.LANCZOS)
            buf = io.BytesIO()
            resized.save(buf, format="PNG")
            return buf.getvalue()

    def click_on_screen(self, x: int, y: int) -> str:
        try:
            self.page.mouse.click(x, y)
            self.page.wait_for_timeout(400)
            logger.info("Clicked at (%d, %d)", x, y)
            return f"Clicked at ({x}, {y})."
        except PlaywrightError as exc:
            return f"Failed to click at ({x}, {y}): {exc}"

    def double_click(self, x: int, y: int) -> str:
        try:
            self.page.mouse.dblclick(x, y)
            self.page.wait_for_timeout(400)
            logger.info("Double-clicked at (%d, %d)", x, y)
            return f"Double-clicked at ({x}, {y})."
        except PlaywrightError as exc:
            return f"Failed to double-click at ({x}, {y}): {exc}"

    def send_keys(self, text: str) -> str:
        """Type text into whatever element currently has focus.

        Click the target field first. Typed character-by-character so React's
        onChange handlers fire exactly as they would for a human typist.
        """
        try:
            self.page.keyboard.type(text, delay=20)
            logger.info("Typed %d characters: %r", len(text), text)
            return f"Typed text: {text!r}."
        except PlaywrightError as exc:
            return f"Failed to type text: {exc}"

    def scroll(self, direction: str, amount: int = 600) -> str:
        delta = amount if direction == "down" else -amount
        try:
            self.page.mouse.wheel(0, delta)
            self.page.wait_for_timeout(400)
            logger.info("Scrolled %s by %d px", direction, abs(delta))
            return f"Scrolled {direction} by {abs(delta)} px."
        except PlaywrightError as exc:
            return f"Failed to scroll: {exc}"

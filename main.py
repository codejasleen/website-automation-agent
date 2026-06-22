"""Entry point for the Website Automation Agent.

Usage:
    python main.py                 # run the full agent against the target task
    python main.py --headless      # run without a visible browser window
    python main.py --dry-run       # test the browser primitives only (no Claude/API)
    python main.py --url <URL>     # override the target URL

The agent's goal (from the assignment): navigate to the shadcn react-hook-form
page and automatically fill the form's Name and Description fields.
"""

from __future__ import annotations

import argparse
import logging
import sys

from browser_controller import BrowserController
from config import load_settings


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(name)-14s | %(levelname)-7s | %(message)s",
        datefmt="%H:%M:%S",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler("agent.log", encoding="utf-8"),
        ],
    )


def dry_run(headless: bool, url: str) -> int:
    """Exercise the BrowserController primitives without any AI in the loop.

    Confirms Playwright works, the page loads, and screenshots are captured —
    the mechanical half of the system, independent of the Claude API.
    """
    log = logging.getLogger("dry-run")
    # Dry-run doesn't need the API key; build a controller directly.
    browser = BrowserController(headless=headless)
    try:
        log.info(browser.open_browser())
        log.info(browser.navigate_to_url(url))
        browser.scroll("down", 600)
        png = browser.take_screenshot()
        out = "dry-run-screenshot.png"
        with open(out, "wb") as fh:
            fh.write(png)
        log.info("Saved %d-byte screenshot to %s", len(png), out)
        log.info("Dry run OK — browser primitives work.")
        return 0
    except Exception as exc:  # noqa: BLE001
        log.exception("Dry run failed: %s", exc)
        return 1
    finally:
        browser.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Website Automation Agent")
    parser.add_argument("--headless", action="store_true", help="Run without a visible browser window.")
    parser.add_argument("--dry-run", action="store_true", help="Test browser primitives only (no API calls).")
    parser.add_argument("--record", action="store_true", help="Record the browser session to a video in the run folder.")
    parser.add_argument("--url", default=None, help="Override the target URL.")
    args = parser.parse_args()

    setup_logging()
    log = logging.getLogger("main")

    if args.dry_run:
        # Dry run needs no API key, so default the URL without loading settings strictly.
        url = args.url or "https://ui.shadcn.com/docs/forms/react-hook-form"
        return dry_run(args.headless, url)

    settings = load_settings()

    if args.headless:
        settings.headless = True
    if args.record:
        settings.record_video = True
    if args.url:
        settings.target_url = args.url

    # Import here so --dry-run / --help work even without the anthropic package.
    from agent import WebsiteAutomationAgent

    log.info("Starting Website Automation Agent. Target=%s", settings.target_url)
    agent = WebsiteAutomationAgent(settings)
    summary = agent.run()

    print("\n" + "=" * 70)
    print("AGENT RUN COMPLETE")
    print("=" * 70)
    print(summary)
    print(f"\nScreenshots + log: {agent.run_dir}/ and agent.log")
    if agent.browser.video_path:
        print(f"Session video:     {agent.browser.video_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

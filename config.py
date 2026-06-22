"""Central configuration for the Website Automation Agent.

All tunable settings live here. Secrets (the Anthropic API key) and a few
optional overrides are read from environment variables / a local `.env` file,
so nothing sensitive is hard-coded. See `.env.example`.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

# Load variables from a local .env file (if present) into the environment.
load_dotenv()


def _get_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _get_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw)
    except ValueError:
        return default


@dataclass
class Settings:
    """Runtime settings for one agent run."""

    # --- Browser ---
    headless: bool = field(default_factory=lambda: _get_bool("AGENT_HEADLESS", False))
    # A fixed viewport with deviceScaleFactor=1 keeps screenshot pixels 1:1 with
    # click coordinates, so the (x, y) Claude reports maps exactly to where we click.
    viewport_width: int = field(default_factory=lambda: _get_int("AGENT_VIEWPORT_WIDTH", 1280))
    viewport_height: int = field(default_factory=lambda: _get_int("AGENT_VIEWPORT_HEIGHT", 800))
    nav_timeout_ms: int = 30_000

    # --- Agent loop ---
    # Hard ceiling on agent steps; prevents an infinite loop if the model gets stuck.
    max_steps: int = field(default_factory=lambda: _get_int("AGENT_MAX_STEPS", 25))
    # Record the whole browser session to a video (saved into the run folder).
    record_video: bool = field(default_factory=lambda: _get_bool("AGENT_RECORD_VIDEO", False))

    # --- Target task (the assignment's goal; configurable for the viva) ---
    target_url: str = "https://ui.shadcn.com/docs/forms/react-hook-form"
    # The fields to fill and the values to enter. The agent is told to fill these
    # but is also instructed to adapt to whatever form is actually on the page.
    form_values: dict[str, str] = field(
        default_factory=lambda: {
            "Name": "John Doe",
            "Description": "Automated entry created by the Website Automation Agent.",
        }
    )



def load_settings() -> Settings:
    return Settings()
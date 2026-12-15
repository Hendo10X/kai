"""User-defined commands from config.yaml.

Each entry under ``commands:`` needs a ``phrase`` (may contain {slots}), or
a list of them under ``phrases`` (say it any way, in any language), and
exactly one action key:

    run:  shell command (slots substituted with str.format; spoken slot
          values are checked first so they can't inject shell syntax)
    open: file, app, or URL
    keys: hotkey combo like "ctrl+shift+s"
    say:  spoken/printed response

Optional ``language`` ("fr") says what language the phrases are in, so Kai
answers in it when you type the command rather than say it.
"""

from __future__ import annotations

import logging
import re
import subprocess
from typing import Any

from kai.actions.launcher import launch
from kai.actions.registry import ActionRegistry
from kai.intent import Context
from kai.lang import base_code

log = logging.getLogger(__name__)

ACTION_KEYS = ("run", "open", "keys", "say")

# What a spoken slot value may contain before it goes into a `run` command:
# letters and digits in any script, spaces, and . , : @ + = / _ -
# None of these mean anything special to sh/bash or cmd.exe, so the value
# can't end the command, chain another one, redirect, substitute or expand
# a variable, whatever quotes the template puts around it. The template
# itself is the user's own and keeps every shell feature it already used.
_SAFE_SLOT_RE = re.compile(r"[\w .,:@+=/-]*")


class UnsafeSlotValue(ValueError):
    """A slot value that could change what a shell command does."""


def check_shell_slots(slots: dict[str, str]) -> None:
    """Raise UnsafeSlotValue if any slot value isn't safe to put in a shell."""
    for name, value in slots.items():
        if not _SAFE_SLOT_RE.fullmatch(value):
            raise UnsafeSlotValue(
                f"'{value}' has characters I won't pass to a shell command"
            )
        if value.startswith("-"):  # would read as an option, e.g. "-rf"
            raise UnsafeSlotValue(f"'{value}' looks like a command option, so I skipped it")


def _make_handler(action: str, value: str):
    def handler(slots: dict[str, str], ctx: Context) -> str | None:
        if action == "run" and slots:
            check_shell_slots(slots)
        rendered = value.format(**slots) if slots else value
        if action == "run":
            result = subprocess.run(
                rendered, shell=True, capture_output=True, text=True, timeout=60
            )
            output = (result.stdout or result.stderr or "").strip()
            return output.splitlines()[0] if output else ctx.t("done")
        if action == "open":
            launch(rendered)
            return ctx.t("launcher.opening", name=rendered)
        if action == "keys":
            import pyautogui

            pyautogui.hotkey(*[k.strip() for k in rendered.split("+")])
            return None
        if action == "say":
            return rendered
        return None

    return handler


def register(registry: ActionRegistry, commands: list[dict[str, Any]]) -> int:
    """Register custom commands. Returns how many were registered."""
    count = 0
    for i, entry in enumerate(commands or []):
        phrases = entry.get("phrases") or []
        if isinstance(phrases, str):
            phrases = [phrases]
        if entry.get("phrase"):
            phrases = [entry["phrase"], *phrases]
        phrases = [str(p) for p in phrases if p]
        actions = [k for k in ACTION_KEYS if k in entry]
        if not phrases or len(actions) != 1:
            log.warning(
                "Skipping custom command %d: needs 'phrase' (or 'phrases') and exactly one of %s",
                i, "/".join(ACTION_KEYS),
            )
            continue
        action = actions[0]
        registry.register(
            name=f"custom.{i}.{action}",
            patterns=phrases,
            handler=_make_handler(action, str(entry[action])),
            description=entry.get("description", f"{action}: {entry[action]}"),
            source="custom",
            # Never run a shell command on a guess: fuzzy matches always ask.
            confirm_fuzzy=action == "run",
            language=base_code(entry.get("language")),
        )
        count += 1
    return count

"""Shared executable binding for qualified browser test consumers."""
import hashlib
import os
from pathlib import Path


def browser_launch_options(*, default_channel="chrome"):
    evidence, executable, expected = (
        os.environ.get(name) for name in (
            "AUTHORING_UI_EVIDENCE_ROOT", "AUTHORING_UI_CHROME_EXECUTABLE", "AUTHORING_UI_CHROME_SHA256",
        )
    )
    if evidence is None and executable is None and expected is None:
        options = {"headless": True}
        if default_channel is not None:
            options["channel"] = default_channel
        return options
    if evidence is None or executable is None or expected is None:
        raise ValueError("Complete qualified browser binding is required")
    if not Path(evidence).is_absolute() or not Path(executable).is_absolute():
        raise ValueError("Qualified browser paths must be absolute")
    if len(expected) != 64 or any(char not in "0123456789abcdef" for char in expected):
        raise ValueError("Qualified browser hash is invalid")
    try:
        with Path(executable).open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
    except OSError as error:
        raise ValueError("Qualified browser file is unavailable") from error
    if actual != expected:
        raise ValueError("Qualified browser bytes changed")
    return {"headless": True, "executable_path": executable}


def route_owned_origin(page, origin):
    prefix = origin.rstrip("/") + "/"
    page.route("**/*", lambda route: route.continue_()
               if route.request.url.startswith((prefix, "data:", "blob:"))
               else route.abort())

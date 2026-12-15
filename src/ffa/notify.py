"""Push notifications via ntfy (https://ntfy.sh): free, no account needed.

Install the ntfy app on your phone and subscribe to a hard-to-guess topic
name, then set NTFY_TOPIC to the same name. Anyone who knows the topic can
read it, so treat it like a password.
"""
from __future__ import annotations

import os

import requests


def send(title: str, body: str, topic: str | None = None, server: str | None = None,
         tags: str = "football", click: str | None = None) -> bool:
    topic = topic or os.environ.get("NTFY_TOPIC")
    if not topic:
        print("NTFY_TOPIC not set; skipping notification.")
        return False
    server = (server or os.environ.get("NTFY_SERVER") or "https://ntfy.sh").rstrip("/")
    headers = {"Title": title.encode("utf-8"), "Tags": tags}
    if click:
        headers["Click"] = click
    r = requests.post(f"{server}/{topic}", data=body.encode("utf-8"), headers=headers, timeout=30)
    r.raise_for_status()
    return True

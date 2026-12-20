"""Send messages to Telegram. Advisory only: Seedface never places trades.

Needs two environment variables (in GitHub they come from repo secrets):
TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID. If either is missing, nothing is
sent and the caller is told so.
"""

from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request

LIMIT = 4000


def configured() -> bool:
    return bool(os.environ.get("TELEGRAM_BOT_TOKEN")) and bool(os.environ.get("TELEGRAM_CHAT_ID"))


def _chunks(text: str):
    while text:
        if len(text) <= LIMIT:
            yield text
            return
        cut = text.rfind("\n", 0, LIMIT)
        cut = cut if cut > 0 else LIMIT
        yield text[:cut]
        text = text[cut:].lstrip("\n")


def send(text: str) -> bool:
    if not configured():
        print("Telegram not set up (TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID missing); message not sent.")
        return False
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    chat = os.environ["TELEGRAM_CHAT_ID"]
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    for part in _chunks(text):
        body = urllib.parse.urlencode({"chat_id": chat, "text": part, "disable_web_page_preview": "true"}).encode()
        with urllib.request.urlopen(urllib.request.Request(url, data=body), timeout=30) as resp:
            ok = json.loads(resp.read().decode()).get("ok")
        if not ok:
            raise RuntimeError("Telegram rejected the message")
    return True

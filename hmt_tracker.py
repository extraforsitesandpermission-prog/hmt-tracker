
"""HMT watch stock tracker. Checks once per run; GitHub Actions schedules it."""

import json
import os
import random
import re
import time
import urllib.parse
import urllib.request

from datetime import datetime
from html import unescape


# ==================================================
# WATCH LIST
# Add or remove product URLs as required
# ==================================================

WATCHES = [
    "https://www.hmtwatches.in/product-686-hmt-tareeq-quartz-turquoise-blue",

    "https://www.hmtwatches.in/product-687-hmt-tareeq-quartz-sunray-blue",

    "https://www.hmtwatches.in/product-1153-hmt-kohinoor-quartz-b1-black",

    "https://www.hmtwatches.in/product-1101-hmt-kohinoor-quartz-b1-dark-blue-matte",

    "https://www.hmtwatches.in/product-1098-hmt-kohinoor-quartz-b1-maroon",

    "https://www.hmtwatches.in/product-1050-hmt-himalaya-quartz-green-ips",
]


# ==================================================
# TELEGRAM SETTINGS
# Configure these in GitHub Secrets
# ==================================================

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

STATE_FILE = "hmt_state.json"


# ==================================================
# STOCK CHECK FUNCTION
# ==================================================

def check(url):
    """Return 'in stock', 'out of stock' or 'unknown'."""

    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (stock checker)"}
    )

    page = urllib.request.urlopen(req, timeout=30).read().decode(
        "utf-8", "ignore"
    )

    page = re.sub(
        r"(?s)<(script|style)\b.*?</\1>|<!--.*?-->",
        " ",
        page
    )

    text = " ".join(
        unescape(re.sub(r"<[^>]+>", " ", page)).split()
    )

    # Only read the main product block
    block = re.search(
        r"MRP\s*.{0,800}?(?=Description|Related Products)",
        text,
        re.I
    )

    if not block:
        return "unknown"

    block = block.group(0).lower()

    if "out of stock" in block or "coming soon" in block:
        return "out of stock"

    return "in stock"


# ==================================================
# TELEGRAM ALERT FUNCTION
# ==================================================

def alert(message):

    print("\a" + message)

    if TELEGRAM_TOKEN and TELEGRAM_CHAT_ID:

        data = urllib.parse.urlencode({
            "chat_id": TELEGRAM_CHAT_ID,
            "text": message
        }).encode()

        urllib.request.urlopen(
            f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
            data,
            timeout=30
        )


# ==================================================
# MAIN TRACKER
# ==================================================

def main():

    try:
        with open(STATE_FILE) as f:
            state = json.load(f)

    except (OSError, ValueError):
        state = {}

    manual = os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch"

    report = []

    for url in WATCHES:

        name = url.rsplit("/", 1)[-1]

        try:
            status = check(url)

        except Exception as error:

            status = "unknown"

            print(f"Could not check {name}: {error}")

        report.append(f"{name}: {status}")

        print(report[-1])

        # Alert only when a watch changes to in stock
        if status == "in stock" and state.get(url) != "in stock":

            alert(
                f"IN STOCK: {name}\n{url}"
            )

        # Save known stock status
        if status != "unknown":

            state[url] = status

        # Avoid sending requests too quickly
        time.sleep(random.uniform(3, 8))

    # Save stock history
    with open(STATE_FILE, "w") as f:

        json.dump(state, f, indent=4)

    # Manual workflow run sends a test report
    if manual:

        alert(
            "HMT STOCK TRACKER REPORT\n\n" +
            "\n".join(report)
        )

    # Fail workflow if every product check fails
    if all(line.endswith("unknown") for line in report):

        raise SystemExit("No watch could be checked")


if __name__ == "__main__":

    main()

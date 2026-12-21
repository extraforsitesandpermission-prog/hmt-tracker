"""HMT watch stock tracker. Checks once per run; GitHub Actions schedules it."""
import json, os, random, re, time, urllib.parse, urllib.request
from datetime import datetime
from html import unescape

# Paste the product page links of the watches you want
WATCHES = [
    "https://www.hmtwatches.in/product-1254-hmt-kannadiga-ladies-jlgg-01",
]
# Optional phone alerts through a Telegram bot (leave empty to only print)
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
STATE_FILE = "hmt_state.json"


def check(url):
    """Return 'in stock', 'out of stock' or 'unknown'."""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (stock checker)"})
    page = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
    page = re.sub(r"(?s)<(script|style)\b.*?</\1>|<!--.*?-->", " ", page)
    text = " ".join(unescape(re.sub(r"<[^>]+>", " ", page)).split())
    # Only read the main product block, not related products or pop-ups
    block = re.search(r"MRP\s*.{0,800}?(?=Description|Related Products)", text, re.I)
    if not block:
        return "unknown"
    block = block.group(0).lower()
    if "out of stock" in block or "coming soon" in block:
        return "out of stock"
    return "in stock"


def alert(message):
    print("\a" + message)
    if TELEGRAM_TOKEN and TELEGRAM_CHAT_ID:
        data = urllib.parse.urlencode({"chat_id": TELEGRAM_CHAT_ID, "text": message}).encode()
        urllib.request.urlopen(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage", data, timeout=30)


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
        if status == "in stock" and state.get(url) != "in stock":
            alert(f"IN STOCK: {name}\n{url}")
        if status != "unknown":
            state[url] = status
        time.sleep(random.uniform(3, 8))  # be gentle with the site
    with open(STATE_FILE, "w") as f:
        json.dump(state, f)
    if manual:  # pressing "Run workflow" sends a test message
        alert("Test OK\n" + "\n".join(report))
    if all(line.endswith("unknown") for line in report):
        raise SystemExit("No watch could be checked")


if __name__ == "__main__":
    main()


import urllib.request
import re
import json
import os
import random
import time
from html import unescape
from datetime import datetime, timezone, timedelta

# ============================================================
# HMT WATCHES TO MONITOR
# ============================================================

WATCHES = [
    # Tareeq Series
    "https://www.hmtwatches.in/product-686-hmt-tareeq-quartz-turquoise-blue",
    "https://www.hmtwatches.in/product-687-hmt-tareeq-quartz-sunray-blue",

    # Kohinoor Series
    "https://www.hmtwatches.in/product-1153-hmt-kohinoor-quartz-b1-black",
    "https://www.hmtwatches.in/product-1101-hmt-kohinoor-quartz-b1-dark-blue-matte",
    "https://www.hmtwatches.in/product-1098-hmt-kohinoor-quartz-b1-maroon",
    "https://www.hmtwatches.in/product-1268-hmt-kohinoor-quartz-b1-maroon-black-strap",
    "https://www.hmtwatches.in/product-1269-hmt-kohinoor-quartz-b1-light-blue-sunray-lbs-strap",
    "https://www.hmtwatches.in/product-1271-hmt-kohinoor-quartz-b1-maroon-lbs",
    "https://www.hmtwatches.in/product-1276-hmt-kohinoor-quartz-b1-light-blue-sunray-black-strap",
    "https://www.hmtwatches.in/product-1171-hmt-kohinoor-quartz-b1-dark-blue-sunray",
]

# ============================================================
# CONFIGURATION
# ============================================================

STATE_FILE = "hmt_state.json"

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

IST = timezone(timedelta(hours=5, minutes=30))


# ============================================================
# TELEGRAM NOTIFICATION
# ============================================================

def send_telegram(message):

    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("Telegram credentials not configured.")
        return

    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"

    data = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "disable_web_page_preview": True
    }

    encoded_data = json.dumps(data).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=encoded_data,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            print("Telegram notification sent:", response.status)

    except Exception as error:
        print("Telegram error:", error)


# ============================================================
# LOAD PREVIOUS STOCK STATUS
# ============================================================

def load_state():

    if not os.path.exists(STATE_FILE):
        return {}

    try:
        with open(STATE_FILE, "r", encoding="utf-8") as file:
            return json.load(file)

    except Exception as error:
        print("Could not load state:", error)
        return {}


# ============================================================
# SAVE CURRENT STOCK STATUS
# ============================================================

def save_state(state):

    with open(STATE_FILE, "w", encoding="utf-8") as file:
        json.dump(state, file, indent=4)


# ============================================================
# CHECK PRODUCT STOCK
# ============================================================

def check_stock(url):

    try:
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
            }
        )

        with urllib.request.urlopen(request, timeout=30) as response:
            page = response.read().decode("utf-8", "ignore")

        # Remove scripts, styles and HTML comments
        page = re.sub(
            r"(?is)<(script|style)\b.*?</\1>|<!--.*?-->",
            " ",
            page
        )

        # Convert HTML into readable text
        page_text = unescape(re.sub(r"<[^>]+>", " ", page))
        page_text = " ".join(page_text.split())

        # Find the product information section
        block = re.search(
            r"MRP\s*.{0,800}?(?=Description|Related Products)",
            page_text,
            re.I
        )

        if not block:
            return "unknown"

        product_text = block.group(0).lower()

        if "out of stock" in product_text or "coming soon" in product_text:
            return "out of stock"

        return "in stock"

    except Exception as error:
        print(f"Error checking {url}: {error}")
        return "unknown"


# ============================================================
# GET PRODUCT NAME
# ============================================================

def get_product_name(url):

    slug = url.rstrip("/").split("/")[-1]

    # Remove product ID
    slug = re.sub(r"^product-\d+-", "", slug)

    return slug.replace("-", " ").title()


# ============================================================
# MAIN STOCK CHECKING FUNCTION
# ============================================================

def main():

    print("=" * 50)
    print("HMT WATCH STOCK CHECKER")
    print("=" * 50)

    old_state = load_state()
    new_state = old_state.copy()

    available_watches = []
    unavailable_watches = []
    unknown_watches = []
    newly_available = []

    current_time = datetime.now(IST).strftime("%d-%m-%Y %I:%M:%S %p")

    for index, url in enumerate(WATCHES, start=1):

        name = get_product_name(url)

        print(f"\n[{index}/{len(WATCHES)}] Checking: {name}")

        status = check_stock(url)

        previous_status = old_state.get(url, "unknown")

        print(f"Status: {status}")
        print(f"Previous status: {previous_status}")

        new_state[url] = status

        if status == "in stock":

            available_watches.append((name, url))

            if previous_status != "in stock":
                newly_available.append((name, url))

        elif status == "out of stock":

            unavailable_watches.append((name, url))

        else:

            unknown_watches.append((name, url))

        # Small delay between requests
        time.sleep(random.uniform(2, 5))

    # Save updated stock status
    save_state(new_state)

    # ========================================================
    # NOTIFICATION: NEWLY AVAILABLE WATCHES
    # ========================================================

    if newly_available:

        message = "🚨 HMT WATCH BACK IN STOCK!\n\n"

        for name, url in newly_available:
            message += (
                f"⌚ {name}\n"
                f"{url}\n\n"
            )

        message += f"Checked: {current_time}"

        send_telegram(message)

    # ========================================================
    # COMPLETE REPORT ON MANUAL WORKFLOW RUN
    # ========================================================

    manual_run = os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"

    if manual_run:

        message = (
            "📊 HMT WATCH STOCK REPORT\n"
            f"Checked: {current_time}\n\n"
        )

        message += f"Total watches monitored: {len(WATCHES)}\n"
        message += f"Available: {len(available_watches)}\n"
        message += f"Out of stock: {len(unavailable_watches)}\n"
        message += f"Unknown: {len(unknown_watches)}\n\n"

        message += "🟢 AVAILABLE WATCHES\n"

        if available_watches:
            for name, url in available_watches:
                message += f"\n{name}\n{url}\n"
        else:
            message += "\nNone\n"

        message += "\n🔴 OUT OF STOCK WATCHES\n"

        if unavailable_watches:
            for name, url in unavailable_watches:
                message += f"\n{name}\n{url}\n"
        else:
            message += "\nNone\n"

        message += "\n⚠️ UNKNOWN STATUS\n"

        if unknown_watches:
            for name, url in unknown_watches:
                message += f"\n{name}\n{url}\n"
        else:
            message += "\nNone\n"

        send_telegram(message)

    print("\n" + "=" * 50)
    print("STOCK CHECK COMPLETED")
    print("=" * 50)

    print(f"Available: {len(available_watches)}")
    print(f"Out of stock: {len(unavailable_watches)}")
    print(f"Unknown: {len(unknown_watches)}")


# ============================================================
# RUN
# ============================================================

if __name__ == "__main__":
    main()


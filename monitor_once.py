import json
import os
from pathlib import Path

import requests
from playwright.sync_api import sync_playwright

URL = "https://www.yesstyle.com/en/influencers.html"
STATE_FILE = Path("yesstyle_products.json")
BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
API = f"https://api.telegram.org/bot{BOT_TOKEN}"


def send_product(product, heading):
    name = product.get("name", "Produs YesStyle")
    claimed = product.get("claimed", "")
    url = product["url"]
    caption = f"{heading}\n{name}\n{claimed}\n{url}".strip()

    image = product.get("image")
    if image:
        response = requests.post(
            f"{API}/sendPhoto",
            data={
                "chat_id": CHAT_ID,
                "photo": image,
                "caption": caption[:1024],
            },
            timeout=30,
        )
        if response.ok:
            return

    response = requests.post(
        f"{API}/sendMessage",
        data={
            "chat_id": CHAT_ID,
            "text": caption,
            "disable_web_page_preview": False,
        },
        timeout=30,
    )
    response.raise_for_status()


def send_text(message):
    response = requests.post(
        f"{API}/sendMessage",
        data={
            "chat_id": CHAT_ID,
            "text": message,
            "disable_web_page_preview": True,
        },
        timeout=30,
    )
    response.raise_for_status()


def extract_products(page):
    page.goto(URL, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(7000)

    products = page.evaluate(r"""() => {
      const out = [];
      const seen = new Set();

      for (const link of document.querySelectorAll('a[href]')) {
        const name = (link.innerText || link.textContent || '')
          .trim().replace(/\s+/g, ' ');
        if (!name || name.length < 5) continue;

        let node = link;
        let card = null;
        let cardText = '';
        for (let i = 0; i < 7 && node; i++, node = node.parentElement) {
          const text = (node.innerText || '').replace(/\s+/g, ' ').trim();
          if (/\d+%\s*claimed/i.test(text) && text.length < 1500) {
            card = node;
            cardText = text;
            break;
          }
        }
        if (!card || !link.href.includes('yesstyle.com')) continue;

        const key = link.href.split('?')[0];
        if (seen.has(key)) continue;
        seen.add(key);

        const claimed = (cardText.match(/\d+%\s*claimed/i) || [''])[0];
        const img = card.querySelector('img');
        const image = img
          ? (img.currentSrc || img.src || img.getAttribute('data-src') || '')
          : '';

        out.push({name, url: key, claimed, image});
      }
      return out;
    }""")

    body = page.locator("body").inner_text(timeout=15000)
    if "sponsored products" not in body.lower():
        raise RuntimeError("Pagina nu pare să conțină secțiunea Sponsored Products.")
    if not products:
        raise RuntimeError(
            "Nu am putut extrage produsele. Structura paginii se poate să se fi schimbat."
        )
    return products


def load_previous():
    if not STATE_FILE.exists():
        return None
    return json.loads(STATE_FILE.read_text(encoding="utf-8"))


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        try:
            current = extract_products(page)
        finally:
            browser.close()

    previous = load_previous()

    if previous is None:
        STATE_FILE.write_text(
            json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"Listă inițială salvată: {len(current)} produse.")
        send_text(
            f"✅ Monitorul YesStyle este activ!\n"
            f"Am salvat lista inițială de {len(current)} produse.\n"
            f"Te voi anunța când apare un produs nou sau dispare unul.\n{URL}"
        )
        return

    old_by_url = {x["url"]: x for x in previous}
    new_by_url = {x["url"]: x for x in current}
    added = [x for x in current if x["url"] not in old_by_url]
    removed = [x for x in previous if x["url"] not in new_by_url]
    changed = [
        x for x in current
        if x["url"] in old_by_url and x.get("claimed") != old_by_url[x["url"]].get("claimed")
    ]

    for product in added:
        send_product(product, "🆕 PRODUS NOU ÎN FREE SPONSORED PRODUCTS!")
        print(f"Produs nou notificat: {product['name']}")

    for product in removed:
        send_text(
            f"❌ PRODUS DISPĂRUT DIN FREE SPONSORED PRODUCTS\n"
            f"{product['name']}\n{product['url']}"
        )

    for product in changed:
        send_text(
            f"ℹ️ PROCENT ACTUALIZAT\n"
            f"{product['name']}\n"
            f"Acum: {product.get('claimed', 'Nespecificat')}\n"
            f"{product['url']}"
        )

    if not added and not removed and not changed:
        print("Nicio schimbare.")

    STATE_FILE.write_text(
        json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()

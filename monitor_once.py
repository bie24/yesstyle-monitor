
import json
import os
from pathlib import Path

import requests
from playwright.sync_api import sync_playwright

SPONSORED_URL = "https://www.yesstyle.com/en/influencers.html"
GIVEAWAY_URL = "https://www.yesstyle.com/en/glow-up-giveaway.html"

STATE_FILE = Path("yesstyle_products.json")
GIVEAWAY_STATE_FILE = Path("yesstyle_giveaway_products.json")

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
API = f"https://api.telegram.org/bot{BOT_TOKEN}"


def send_product(product, heading):
    name = product.get("name", "Produs YesStyle")
    url = product["url"]
    caption = f"{heading}\n{name}\n{url}"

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


def extract_sponsored_products(page):
    page.goto(SPONSORED_URL, wait_until="domcontentloaded", timeout=60000)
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
        raise RuntimeError("Secțiunea Sponsored Products nu a fost găsită.")

    if not products:
        raise RuntimeError("Nu am putut extrage produsele Sponsored Products.")

    return products


def extract_giveaway_products(page):
    page.goto(GIVEAWAY_URL, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(7000)

    body = page.locator("body").inner_text(timeout=15000)

    if "glow up giveaway" not in body.lower():
        raise RuntimeError("Pagina Glow Up Giveaway nu a fost identificată.")

    if "coming soon" in body.lower():
        print("Glow Up Giveaway: momentan nu sunt produse.")
        return []

    products = page.evaluate(r"""() => {
      const out = [];
      const seen = new Set();

      for (const link of document.querySelectorAll('a[href]')) {
        const href = link.href;

        if (!href.includes('yesstyle.com')) continue;

        const isProduct =
          /\/info\.html(?:\/|$)/i.test(new URL(href).pathname) ||
          /pid\./i.test(href);

        if (!isProduct) continue;

        let node = link;
        let card = link;
        let img = null;

        for (let i = 0; i < 6 && node; i++, node = node.parentElement) {
          const foundImage = node.querySelector('img');

          if (foundImage) {
            card = node;
            img = foundImage;
          }

          if (i >= 2 && img) break;
        }

        const name =
          (link.innerText || link.textContent || '').trim().replace(/\s+/g, ' ') ||
          (img ? img.alt : '');

        if (!name || name.length < 3) continue;

        const key = href.split('?')[0];

        if (seen.has(key)) continue;
        seen.add(key);

        const image = img
          ? (img.currentSrc || img.src || img.getAttribute('data-src') || '')
          : '';

        out.push({name, url: key, image});
      }

      return out;
    }""")

    if not products:
        raise RuntimeError(
            "Nu am putut identifica produsele Glow Up Giveaway. "
            "Nu am actualizat lista salvată."
        )

    return products


def load_previous(file):
    if not file.exists():
        return None

    return json.loads(file.read_text(encoding="utf-8"))


def save_products(file, products):
    file.write_text(
        json.dumps(products, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        try:
            sponsored = extract_sponsored_products(page)
            giveaway = extract_giveaway_products(page)
        finally:
            browser.close()

    # FREE SPONSORED PRODUCTS
    previous = load_previous(STATE_FILE)

    if previous is None:
        save_products(STATE_FILE, sponsored)

        send_text(
            f"✅ Monitorul YesStyle este activ!\n"
            f"Free Sponsored Products: {len(sponsored)} produse salvate.\n"
            f"Glow Up Giveaway: {len(giveaway)} produse salvate.\n"
            f"Te voi anunța despre produsele noi și cele dispărute "
            f"din Free Sponsored Products și despre produsele noi "
            f"din Glow Up Giveaway."
        )
    else:
        old_by_url = {x["url"]: x for x in previous}
        new_by_url = {x["url"]: x for x in sponsored}

        added = [x for x in sponsored if x["url"] not in old_by_url]
        removed = [x for x in previous if x["url"] not in new_by_url]

        for product in added:
            send_product(
                product,
                "🆕 PRODUS NOU ÎN FREE SPONSORED PRODUCTS!"
            )
            print(f"Produs Sponsored nou: {product['name']}")

        for product in removed:
            send_text(
                f"❌ PRODUS DISPĂRUT DIN FREE SPONSORED PRODUCTS\n"
                f"{product['name']}\n{product['url']}"
            )

        if not added and not removed:
            print("Sponsored Products: nicio schimbare.")

        save_products(STATE_FILE, sponsored)

    # GLOW UP GIVEAWAY, ONLY NEW PRODUCTS
    previous_giveaway = load_previous(GIVEAWAY_STATE_FILE)

    if previous_giveaway is None:
        save_products(GIVEAWAY_STATE_FILE, giveaway)
        print(f"Glow Up Giveaway: lista inițială salvată, {len(giveaway)} produse.")
    else:
        old_urls = {x["url"] for x in previous_giveaway}

        new_giveaway = [
            x for x in giveaway
            if x["url"] not in old_urls
        ]

        for product in new_giveaway:
            send_product(
                product,
                "🎁 PRODUS NOU ÎN GLOW UP GIVEAWAY!"
            )
            print(f"Produs Giveaway nou: {product['name']}")

        if not new_giveaway:
            print("Glow Up Giveaway: niciun produs nou.")

        save_products(GIVEAWAY_STATE_FILE, giveaway)


if __name__ == "__main__":
    main()

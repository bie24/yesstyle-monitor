import json
import os
from pathlib import Path

import requests
from playwright.sync_api import sync_playwright

URL = "https://www.yesstyle.com/en/influencers.html"
STATE_FILE = Path("yesstyle_products.json")
BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]


def notify(message):
    response = requests.post(
        f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
        data={"chat_id": CHAT_ID, "text": message, "disable_web_page_preview": True},
        timeout=20,
    )
    response.raise_for_status()


def extract_products(page):
    page.goto(URL, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(7000)

    products = page.evaluate("""() => {
      const out = [];
      const seen = new Set();

      for (const link of document.querySelectorAll('a[href]')) {
        const name = (link.innerText || link.textContent || '')
          .trim().replace(/\\\\s+/g, ' ');
        if (!name || name.length < 5) continue;

        let node = link;
        let card = '';
        for (let i = 0; i < 7 && node; i++, node = node.parentElement) {
          const text = (node.innerText || '').replace(/\\\\s+/g, ' ').trim();
          if (/\\\\d+%\\\\s*claimed/i.test(text) && text.length < 1500) {
            card = text;
            break;
          }
        }
        if (!card || !link.href.includes('yesstyle.com')) continue;

        const key = link.href.split('?')[0];
        if (seen.has(key)) continue;
        seen.add(key);

        const claimed = (card.match(/\\\\d+%\\\\s*claimed/i) || [''])[0];
        out.push({name, url: key, claimed});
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


def format_list(items):
    return "\n".join(
        f"• {p['name']} {('(' + p['claimed'] + ')') if p.get('claimed') else ''}\n{p['url']}"
        for p in items
    )


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        try:
            current = extract_products(page)
        finally:
            browser.close()

    previous = load_previous()

    # Prima rulare doar salvează lista de referință.
    if previous is None:
        STATE_FILE.write_text(
            json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"Listă inițială salvată: {len(current)} produse.")
        return

    old_by_url = {x["url"]: x for x in previous}
    new_by_url = {x["url"]: x for x in current}
    added = [x for x in current if x["url"] not in old_by_url]
    removed = [x for x in previous if x["url"] not in new_by_url]
    changed = [
        x for x in current
        if x["url"] in old_by_url and x != old_by_url[x["url"]]
    ]

    if added or removed or changed:
        message = "🔔 YesStyle Free Sponsored Products s-a schimbat!\n\n"
        if added:
            message += "🆕 PRODUSE NOI:\n" + format_list(added) + "\n\n"
        if removed:
            message += "❌ PRODUSE DISPĂRUTE:\n" + format_list(removed) + "\n\n"
        if changed and not added and not removed:
            message += "ℹ️ Detalii/procente actualizate:\n" + format_list(changed) + "\n\n"
        message += f"Pagina: {URL}"
        notify(message)
        print("Schimbare detectată. Notificare Telegram trimisă.")
    else:
        print("Nicio schimbare.")

    STATE_FILE.write_text(
        json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()

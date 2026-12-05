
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

PRIVATE_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
GROUP_CHAT_ID = os.environ["TELEGRAM_GROUP_ID"]

CHAT_IDS = list(dict.fromkeys([
    PRIVATE_CHAT_ID,
    GROUP_CHAT_ID,
]))

API = f"https://api.telegram.org/bot{BOT_TOKEN}"

IGNORED_TEXTS = {
    "sign in to claim",
    "sign in",
    "sign in now",
    "claim now",
    "claim",
    "log in",
    "login",
    "register",
    "join now",
    "learn more",
    "view more",
    "shop now",
    "apply now",
    "coming soon",
    "sold out",
    "fully claimed",
    "see more",
    "view all",
    "add to bag",
    "add to cart",
    "shop the product",
    "view product",
    "get started",
}


# ==========================================
# FILTRARE PRODUSE FALSE
# ==========================================

def is_valid_product(product):
    name = " ".join(
        str(product.get("name", "")).lower().split()
    )

    url = str(product.get("url", ""))

    if not name or len(name) < 3:
        return False

    if name in IGNORED_TEXTS:
        return False

    if not url:
        return False

    return True


def clean_products(products):
    if products is None:
        return None

    return [
        product
        for product in products
        if is_valid_product(product)
    ]


# ==========================================
# NOTIFICARI TELEGRAM
# ==========================================


def send_product(product, heading):
    name = product.get("name", "Produs YesStyle")
    url = product["url"]
    caption = f"{heading}\n{name}\n{url}"

    image = product.get("image")
    errors = []

    for chat_id in CHAT_IDS:
        try:
            if image:
                response = requests.post(
                    f"{API}/sendPhoto",
                    data={
                        "chat_id": chat_id,
                        "photo": image,
                        "caption": caption[:1024],
                    },
                    timeout=30,
                )

                if response.ok:
                    print("Notificare cu fotografie trimisa.")
                    continue

            response = requests.post(
                f"{API}/sendMessage",
                data={
                    "chat_id": chat_id,
                    "text": caption,
                    "disable_web_page_preview": False,
                },
                timeout=30,
            )

            response.raise_for_status()
            print("Notificare text trimisa.")

        except requests.RequestException as error:
            status = (
                error.response.status_code
                if error.response is not None
                else "network error"
            )
            errors.append(str(status))

    if errors:
        raise RuntimeError(
            "Trimitere Telegram incompleta: "
            + ", ".join(errors)
        )




def send_text(message):
    errors = []

    for chat_id in CHAT_IDS:
        try:
            response = requests.post(
                f"{API}/sendMessage",
                data={
                    "chat_id": chat_id,
                    "text": message,
                    "disable_web_page_preview": True,
                },
                timeout=30,
            )

            response.raise_for_status()
            print("Mesaj Telegram trimis.")

        except requests.RequestException as error:
            status = (
                error.response.status_code
                if error.response is not None
                else "network error"
            )
            errors.append(str(status))

    if errors:
        raise RuntimeError(
            "Trimitere Telegram incompleta: "
            + ", ".join(errors)
        )



# ==========================================
# FREE SPONSORED PRODUCTS
# ==========================================

def extract_sponsored_products(page):
    page.goto(
        SPONSORED_URL,
        wait_until="domcontentloaded",
        timeout=60000
    )

    page.wait_for_timeout(7000)

    products = page.evaluate(r"""(ignoredTexts) => {
      const out = [];
      const seen = new Set();
      const ignored = new Set(ignoredTexts);

      for (const link of document.querySelectorAll('a[href]')) {

        const name = (link.innerText || link.textContent || '')
          .trim()
          .replace(/\s+/g, ' ');

        const normalizedName = name.toLowerCase();

        // Ignoram textele goale sau prea scurte
        if (!name || name.length < 5) continue;

        // Ignoram butoanele care nu sunt produse
        if (ignored.has(normalizedName)) continue;

        // Ignoram butoanele de autentificare
        if (/^(sign in|log in|login|register|claim now)/i.test(name)) {
          continue;
        }

        // Verificam daca linkul apartine YesStyle
        let parsedUrl;

        try {
          parsedUrl = new URL(link.href);
        } catch {
          continue;
        }

        if (
          parsedUrl.hostname !== 'yesstyle.com' &&
          !parsedUrl.hostname.endsWith('.yesstyle.com')
        ) {
          continue;
        }

        // Acceptam doar linkuri catre produse
        const isProduct =
          /\/info\.html(?:\/|$)/i.test(parsedUrl.pathname) ||
          /pid\./i.test(parsedUrl.pathname);

        if (!isProduct) continue;

        let node = link;
        let card = null;
        let cardText = '';

        for (let i = 0; i < 7 && node; i++, node = node.parentElement) {

          const text = (node.innerText || '')
            .replace(/\s+/g, ' ')
            .trim();

          if (/\d+%\s*claimed/i.test(text) && text.length < 1500) {
            card = node;
            cardText = text;
            break;
          }
        }

        if (!card) continue;

        const key = link.href.split('?')[0];

        if (seen.has(key)) continue;

        seen.add(key);

        const claimed =
          (cardText.match(/\d+%\s*claimed/i) || [''])[0];

        const img = card.querySelector('img');

        const image = img
          ? (
              img.currentSrc ||
              img.src ||
              img.getAttribute('data-src') ||
              ''
            )
          : '';

        out.push({
          name,
          url: key,
          claimed,
          image
        });
      }

      return out;
    }""", sorted(IGNORED_TEXTS))

    body = page.locator("body").inner_text(timeout=15000)

    if "sponsored products" not in body.lower():
        raise RuntimeError(
            "Secțiunea Sponsored Products nu a fost găsită."
        )

    products = clean_products(products)

    if not products:
        raise RuntimeError(
            "Nu am putut extrage produsele Sponsored Products. "
            "Lista salvată nu a fost modificată."
        )

    print(f"Sponsored Products: {len(products)} produse valide.")

    return products


# ==========================================
# GLOW UP GIVEAWAY
# ==========================================

def extract_giveaway_products(page):
    page.goto(
        GIVEAWAY_URL,
        wait_until="domcontentloaded",
        timeout=60000
    )

    page.wait_for_timeout(7000)

    body = page.locator("body").inner_text(timeout=15000)

    if "glow up giveaway" not in body.lower():
        raise RuntimeError(
            "Pagina Glow Up Giveaway nu a fost identificată."
        )

    if "coming soon" in body.lower():
        print("Glow Up Giveaway: momentan nu sunt produse.")
        return []

    products = page.evaluate(r"""(ignoredTexts) => {
      const out = [];
      const seen = new Set();
      const ignored = new Set(ignoredTexts);

      for (const link of document.querySelectorAll('a[href]')) {

        const href = link.href;

        let parsedUrl;

        try {
          parsedUrl = new URL(href);
        } catch {
          continue;
        }

        if (
          parsedUrl.hostname !== 'yesstyle.com' &&
          !parsedUrl.hostname.endsWith('.yesstyle.com')
        ) {
          continue;
        }

        const isProduct =
          /\/info\.html(?:\/|$)/i.test(parsedUrl.pathname) ||
          /pid\./i.test(parsedUrl.pathname);

        if (!isProduct) continue;

        let node = link;
        let img = null;

        for (let i = 0; i < 6 && node; i++, node = node.parentElement) {

          const foundImage = node.querySelector('img');

          if (foundImage) {
            img = foundImage;
          }

          if (i >= 2 && img) break;
        }

        const name =
          (link.innerText || link.textContent || '')
            .trim()
            .replace(/\s+/g, ' ') ||
          (img ? img.alt : '');

        if (!name || name.length < 3) continue;

        const normalizedName = name
          .trim()
          .replace(/\s+/g, ' ')
          .toLowerCase();

        // Ignoram butoanele si textele nevalide
        if (ignored.has(normalizedName)) continue;

        if (/^(sign in|log in|login|register|claim now)/i.test(name)) {
          continue;
        }

        const key = href.split('?')[0];

        if (seen.has(key)) continue;

        seen.add(key);

        const image = img
          ? (
              img.currentSrc ||
              img.src ||
              img.getAttribute('data-src') ||
              ''
            )
          : '';

        out.push({
          name,
          url: key,
          image
        });
      }

      return out;
    }""", sorted(IGNORED_TEXTS))

    products = clean_products(products)

    if not products:
        raise RuntimeError(
            "Nu am putut identifica produsele Glow Up Giveaway. "
            "Nu am actualizat lista salvată."
        )

    print(f"Glow Up Giveaway: {len(products)} produse valide.")

    return products


# ==========================================
# INCARCARE LISTE ANTERIOARE
# ==========================================

def load_previous(file):
    if not file.exists():
        return None

    products = json.loads(
        file.read_text(encoding="utf-8")
    )

    # Eliminam automat produsele false din lista veche
    cleaned = clean_products(products)

    removed_count = len(products) - len(cleaned)

    if removed_count:
        print(
            f"{file.name}: au fost eliminate "
            f"{removed_count} înregistrări nevalide."
        )

    return cleaned


# ==========================================
# SALVARE LISTE PRODUSE
# ==========================================

def save_products(file, products):
    products = clean_products(products)

    file.write_text(
        json.dumps(
            products,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print(f"Salvat {file.name}: {len(products)} produse.")


# ==========================================
# MONITORIZARE PRINCIPALA
# ==========================================

def main():

    print("Pornire verificare YesStyle...")

    with sync_playwright() as p:

        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        try:
            sponsored = extract_sponsored_products(page)
            giveaway = extract_giveaway_products(page)

        finally:
            browser.close()

    # ======================================
    # FREE SPONSORED PRODUCTS
    # ======================================

    previous = load_previous(STATE_FILE)

    if previous is None:

        save_products(STATE_FILE, sponsored)

        send_text(
            f"✅ Monitorul YesStyle este activ!\n\n"
            f"💄 Free Sponsored Products: "
            f"{len(sponsored)} produse salvate.\n"
            f"🎁 Glow Up Giveaway: "
            f"{len(giveaway)} produse salvate.\n\n"
            f"Te voi anunța despre produsele noi și cele dispărute "
            f"din Free Sponsored Products și despre produsele noi "
            f"din Glow Up Giveaway."
        )

    else:

        old_by_url = {
            x["url"]: x for x in previous
        }

        new_by_url = {
            x["url"]: x for x in sponsored
        }

        added = [
            x for x in sponsored
            if x["url"] not in old_by_url
        ]

        removed = [
            x for x in previous
            if x["url"] not in new_by_url
        ]

        # NOTIFICARI PRODUSE NOI

        for product in added:

            send_product(
                product,
                "🆕 PRODUS NOU ÎN FREE SPONSORED PRODUCTS!"
            )

            print(
                f"Produs Sponsored nou: {product['name']}"
            )

        # NOTIFICARI PRODUSE DISPARUTE

        for product in removed:

            send_text(
                f"❌ PRODUS DISPĂRUT DIN FREE SPONSORED PRODUCTS\n"
                f"{product['name']}\n"
                f"{product['url']}"
            )

            print(
                f"Produs Sponsored dispărut: {product['name']}"
            )

        if not added and not removed:
            print("Sponsored Products: nicio schimbare.")

        save_products(STATE_FILE, sponsored)

    # ======================================
    # GLOW UP GIVEAWAY - DOAR PRODUSE NOI
    # ======================================

    previous_giveaway = load_previous(
        GIVEAWAY_STATE_FILE
    )

    if previous_giveaway is None:

        save_products(
            GIVEAWAY_STATE_FILE,
            giveaway
        )

        print(
            f"Glow Up Giveaway: lista inițială salvată, "
            f"{len(giveaway)} produse."
        )

    else:

        old_urls = {
            x["url"] for x in previous_giveaway
        }

        new_giveaway = [
            x for x in giveaway
            if x["url"] not in old_urls
        ]

        for product in new_giveaway:

            send_product(
                product,
                "🎁 PRODUS NOU ÎN GLOW UP GIVEAWAY!"
            )

            print(
                f"Produs Giveaway nou: {product['name']}"
            )

        if not new_giveaway:
            print("Glow Up Giveaway: niciun produs nou.")

        save_products(
            GIVEAWAY_STATE_FILE,
            giveaway
        )

    print("Verificarea YesStyle s-a finalizat.")


if __name__ == "__main__":
    main()

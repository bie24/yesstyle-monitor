
const OWNER = "bie24";
const REPO = "yesstyle-monitor";
const WORKFLOW = "monitor.yml";
const BRANCH = "main";

const BOT_USERNAME = "yesstylealertsbot";
const GROUP_ID = "-1005902947535";

const WEBHOOK_URL =
  "https://yesstyle-telegram-proxy.biancabelei01.workers.dev/";

const SPONSORED_FILE = "yesstyle_products.json";
const GIVEAWAY_FILE = "yesstyle_giveaway_products.json";

// ==========================================
// CONFIGURARE
// ==========================================

function getConfig() {
  const p = PropertiesService.getScriptProperties();

  const config = {
    telegramToken: p.getProperty("TELEGRAM_BOT_TOKEN"),
    chatId: p.getProperty("TELEGRAM_CHAT_ID"),
    groupId: GROUP_ID,
    githubToken: p.getProperty("GITHUB_TOKEN")
  };

  if (!config.telegramToken || !config.chatId || !config.githubToken) {
    throw new Error("Lipsesc setarile Telegram sau GitHub.");
  }

  return config;
}

// ==========================================
// TRIMITERE MESAJE TELEGRAM
// ==========================================

function sendTelegramTo(chatId, message, html = false) {
  const c = getConfig();

  const payload = {
    chat_id: String(chatId),
    text: message,
    link_preview_options: {
      is_disabled: true
    }
  };

  if (html) {
    payload.parse_mode = "HTML";
  }

  const response = UrlFetchApp.fetch(
    "https://api.telegram.org/bot" +
    c.telegramToken + "/sendMessage",
    {
      method: "post",
      contentType: "application/json",
      payload: JSON.stringify(payload),
      muteHttpExceptions: true
    }
  );

  if (response.getResponseCode() !== 200) {
    throw new Error(
      "Telegram error: " + response.getContentText()
    );
  }
}

function sendTelegram(message) {
  sendTelegramTo(getConfig().chatId, message);
}

function sendGroupTelegram(message) {
  sendTelegramTo(getConfig().groupId, message);
}

// ==========================================
// GITHUB - CITIRE LISTE PRODUSE
// ==========================================

function getProductsFromGitHub(fileName) {
  const c = getConfig();

  const url =
    "https://api.github.com/repos/" +
    OWNER + "/" + REPO +
    "/contents/" + fileName +
    "?ref=" + BRANCH;

  const response = UrlFetchApp.fetch(url, {
    method: "get",
    headers: {
      Authorization: "Bearer " + c.githubToken,
      Accept: "application/vnd.github.raw+json",
      "X-GitHub-Api-Version": "2022-11-28"
    },
    muteHttpExceptions: true
  });

  if (response.getResponseCode() !== 200) {
    throw new Error(
      "Nu am putut citi " + fileName +
      ". GitHub error: " +
      response.getResponseCode()
    );
  }

  const products = JSON.parse(
    response.getContentText()
  );

  if (!Array.isArray(products)) {
    throw new Error(
      "Format invalid pentru " + fileName
    );
  }

  return products;
}

// ==========================================
// PROTECTIE FORMATARE HTML
// ==========================================

function escapeHtml(text) {
  return String(text || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

// ==========================================
// FORMATARE PRODUS
// ==========================================

function formatProduct(product, index) {
  const name = escapeHtml(
    String(product.name || "Produs YesStyle")
      .slice(0, 300)
  );

  const url = String(product.url || "");

  let text =
    "<b>" + (index + 1) + ". " + name + "</b>\n";

  if (product.claimed) {
    text +=
      "📊 " +
      escapeHtml(
        String(product.claimed).slice(0, 100)
      ) +
      "\n";
  }

  if (/^https:\/\/(?:[a-z0-9-]+\.)*yesstyle\.com\//i.test(url)
      && url.length <= 1500) {
    text +=
      '🔗 <a href="' +
      escapeHtml(url) +
      '">Vezi produsul</a>\n';
  }

  return text;
}

// ==========================================
// TRIMITERE LISTE LUNGI
// ==========================================

function sendProductList(chatId, title, products) {
  const header =
    "<b>" + title + "</b>\n" +
    "📦 Total: " + products.length +
    " produse\n\n";

  if (products.length === 0) {
    sendTelegramTo(
      chatId,
      header + "Momentan nu sunt produse in lista salvata.",
      true
    );
    return;
  }

  let message = header;

  products.forEach((product, index) => {
    const item = formatProduct(product, index) + "\n";

    // Telegram permite maximum 4096 caractere.
    // Impartim lista in mai multe mesaje.

    if (message.length + item.length > 3800) {
      sendTelegramTo(chatId, message, true);

      message =
        "<b>" + title + " - continuare</b>\n\n";
    }

    message += item;
  });

  if (message.trim()) {
    sendTelegramTo(chatId, message, true);
  }
}

// ==========================================
// LISTA FREE SPONSORED PRODUCTS
// ==========================================

function showSponsoredProducts(chatId) {
  const products = getProductsFromGitHub(
    SPONSORED_FILE
  );

  sendProductList(
    chatId,
    "💄 FREE SPONSORED PRODUCTS",
    products
  );
}

// ==========================================
// LISTA GLOW UP GIVEAWAY
// ==========================================

function showGiveawayProducts(chatId) {
  const products = getProductsFromGitHub(
    GIVEAWAY_FILE
  );

  sendProductList(
    chatId,
    "🎁 GLOW UP GIVEAWAY",
    products
  );
}

// ==========================================
// LISTA TUTUROR PRODUSELOR
// ==========================================

function showAllProducts(chatId) {
  const sponsored = getProductsFromGitHub(
    SPONSORED_FILE
  );

  const giveaway = getProductsFromGitHub(
    GIVEAWAY_FILE
  );

  sendTelegramTo(
    chatId,
    "<b>🛍 YESSTYLE - PRODUSE ACTUALE</b>\n\n" +
    "💄 Sponsored Products: " + sponsored.length +
    "\n🎁 Glow Up Giveaway: " + giveaway.length +
    "\n📦 Total: " +
    (sponsored.length + giveaway.length) +
    "\n\n📋 Lista din ultima verificare salvata in GitHub.",
    true
  );

  sendProductList(
    chatId,
    "💄 FREE SPONSORED PRODUCTS",
    sponsored
  );

  sendProductList(
    chatId,
    "🎁 GLOW UP GIVEAWAY",
    giveaway
  );
}

// ==========================================
// GITHUB ACTIONS
// ==========================================

function runGitHubWorkflow() {
  const c = getConfig();

  const url =
    "https://api.github.com/repos/" +
    OWNER + "/" + REPO +
    "/actions/workflows/" +
    WORKFLOW + "/dispatches";

  const response = UrlFetchApp.fetch(url, {
    method: "post",
    contentType: "application/json",
    headers: {
      Authorization: "Bearer " + c.githubToken,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28"
    },
    payload: JSON.stringify({
      ref: BRANCH
    }),
    muteHttpExceptions: true
  });

  if (response.getResponseCode() !== 204) {
    throw new Error(
      "GitHub error " +
      response.getResponseCode() +
      ": " + response.getContentText()
    );
  }

  PropertiesService.getScriptProperties()
    .setProperty(
      "LAST_CHECK",
      new Date().toISOString()
    );
}

// ==========================================
// PORNIRE MONITORIZARE
// ==========================================

function startMonitor(chatId) {
  chatId = chatId || getConfig().chatId;

  const triggers = ScriptApp.getProjectTriggers()
    .filter(
      t => t.getHandlerFunction() === "runMonitor"
    );

  if (triggers.length > 0) {
    triggers.slice(1).forEach(t => {
      ScriptApp.deleteTrigger(t);
    });

    sendTelegramTo(
      chatId,
      "ℹ️ Monitorul Apps Script este deja pornit."
    );

    return;
  }

  ScriptApp.newTrigger("runMonitor")
    .timeBased()
    .everyMinutes(5)
    .create();

  sendTelegramTo(
    chatId,
    "✅ Monitorul YesStyle este PORNIT.\n\n" +
    "🔄 Solicitari automate la fiecare 5 minute."
  );

  runMonitor();
}

// ==========================================
// OPRIRE MONITORIZARE
// ==========================================

function stopMonitor(chatId) {
  chatId = chatId || getConfig().chatId;

  ScriptApp.getProjectTriggers().forEach(t => {
    if (t.getHandlerFunction() === "runMonitor") {
      ScriptApp.deleteTrigger(t);
    }
  });

  sendTelegramTo(
    chatId,
    "⏸ Monitorul Apps Script a fost OPRIT.\n\n" +
    "ℹ️ Programarea automata din GitHub Actions " +
    "ramane activa independent."
  );
}

// ==========================================
// MONITORIZARE AUTOMATA
// ==========================================

function runMonitor() {
  runGitHubWorkflow();
}

// ==========================================
// STATUS MONITORIZARE
// ==========================================

function checkStatus(chatId) {
  chatId = chatId || getConfig().chatId;

  const active = ScriptApp.getProjectTriggers()
    .some(
      t => t.getHandlerFunction() === "runMonitor"
    );

  const last = PropertiesService.getScriptProperties()
    .getProperty("LAST_CHECK");

  let lastFormatted = "Nicio solicitare inca";

  if (last) {
    lastFormatted = Utilities.formatDate(
      new Date(last),
      "Europe/Bucharest",
      "dd.MM.yyyy HH:mm:ss"
    );
  }

  sendTelegramTo(
    chatId,
    "📊 STATUS YESSTYLE MONITOR\n\n" +
    "Apps Script: " +
    (active ? "🟢 ACTIV" : "🔴 OPRIT") +
    "\n⏱ Interval configurat: 5 minute" +
    "\n🕒 Ultima solicitare Apps Script: " +
    lastFormatted +
    "\n🇷🇴 Ora Romaniei" +
    "\n\nℹ️ GitHub are si o programare independenta." +
    "\n\n🛍 Scrie /products pentru lista produselor."
  );
}

// ==========================================
// MENIU COMENZI
// ==========================================

function sendHelp(chatId) {
  sendTelegramTo(
    chatId,
    "🛍 YESSTYLE ALERTS BOT\n\n" +

    "📦 PRODUSE\n" +
    "/products - Toate produsele actuale\n" +
    "/sponsored - Free Sponsored Products\n" +
    "/giveaway - Glow Up Giveaway\n\n" +

    "⚙️ MONITORIZARE\n" +
    "/start - Porneste monitorizarea Apps Script\n" +
    "/stop - Opreste monitorizarea Apps Script\n" +
    "/status - Statusul monitorului\n" +
    "/check - Verificare manuala\n\n" +

    "ℹ️ INFORMATII\n" +
    "/chatid - ID-ul conversatiei\n" +
    "/help - Afiseaza comenzile\n\n" +

    "🔒 Comenzile administrative sunt " +
    "rezervate proprietarului."
  );
}

// ==========================================
// PROTECTIE DUPLICATE
// ==========================================

function isDuplicateUpdate(updateId) {
  if (updateId === undefined || updateId === null) {
    return false;
  }

  const lock = LockService.getScriptLock();
  lock.waitLock(10000);

  try {
    const cache = CacheService.getScriptCache();
    const key = "telegram_update_" + updateId;

    if (cache.get(key)) {
      return true;
    }

    cache.put(key, "1", 21600);

    return false;

  } finally {
    lock.releaseLock();
  }
}

// ==========================================
// WEBHOOK TELEGRAM
// ==========================================

function doPost(e) {
  let replyChatId = null;

  try {
    const update = JSON.parse(e.postData.contents);
    const message = update.message;

    if (!message || !message.chat || !message.text) {
      return ContentService.createTextOutput("OK");
    }

    const c = getConfig();

    const chatId = String(message.chat.id);

    const userId = String(
      message.from ? message.from.id : ""
    );

    const isPrivate =
      message.chat.type === "private" &&
      chatId === String(c.chatId);

    const isGroup =
      (message.chat.type === "group" ||
       message.chat.type === "supergroup") &&
      chatId === String(c.groupId);

    const isOwner =
      userId === String(c.chatId);

    if (!isPrivate && !isGroup) {
      return ContentService.createTextOutput("OK");
    }

    const raw = message.text
      .trim()
      .split(/\s+/)[0]
      .toLowerCase();

    if (!raw.startsWith("/")) {
      return ContentService.createTextOutput("OK");
    }

    const parts = raw.split("@");

    if (parts[1] && parts[1] !== BOT_USERNAME) {
      return ContentService.createTextOutput("OK");
    }

    const command = parts[0];

    if (isDuplicateUpdate(update.update_id)) {
      return ContentService.createTextOutput("OK");
    }

    replyChatId = chatId;

    const adminCommands = [
      "/start",
      "/stop",
      "/check"
    ];

    if (adminCommands.includes(command) && !isOwner) {
      sendTelegramTo(
        chatId,
        "🔒 Aceasta comanda este rezervata proprietarului."
      );

      return ContentService.createTextOutput("OK");
    }

    switch (command) {

      case "/products":
        showAllProducts(chatId);
        break;

      case "/sponsored":
        showSponsoredProducts(chatId);
        break;

      case "/giveaway":
        showGiveawayProducts(chatId);
        break;

      case "/start":
        startMonitor(chatId);
        break;

      case "/stop":
        stopMonitor(chatId);
        break;

      case "/status":
        checkStatus(chatId);
        break;

      case "/check":
        runMonitor();

        sendTelegramTo(
          chatId,
          "🔄 Verificarea manuala a fost solicitata.\n" +
          "GitHub Actions va procesa solicitarea."
        );
        break;

      case "/chatid":
        sendTelegramTo(
          chatId,
          "🆔 Chat ID: " + chatId +
          "\nTip: " + message.chat.type
        );
        break;

      case "/help":
        sendHelp(chatId);
        break;

      default:
        if (isPrivate || parts[1] === BOT_USERNAME) {
          sendHelp(chatId);
        }
        break;
    }

  } catch (error) {
    console.error("Webhook error: " + error.message);

    if (replyChatId) {
      try {
        sendTelegramTo(
          replyChatId,
          "❌ A aparut o eroare la executarea comenzii.\n" +
          "Verifica logurile din Google Apps Script."
        );
      } catch (sendError) {
        console.error(sendError.message);
      }
    }
  }

  return ContentService.createTextOutput("OK");
}

// ==========================================
// VERIFICARE APLICATIE WEB
// ==========================================

function doGet(e) {
  return ContentService.createTextOutput(
    "YesStyle Telegram Bot is running."
  );
}

// ==========================================
// CONFIGURARE WEBHOOK
// ==========================================

function setTelegramWebhook() {
  const c = getConfig();

  const response = UrlFetchApp.fetch(
    "https://api.telegram.org/bot" +
    c.telegramToken + "/setWebhook",
    {
      method: "post",
      payload: {
        url: WEBHOOK_URL
      },
      muteHttpExceptions: true
    }
  );

  Logger.log(response.getContentText());
}

// ==========================================
// VERIFICARE WEBHOOK
// ==========================================

function testWebhook() {
  const c = getConfig();

  const response = UrlFetchApp.fetch(
    "https://api.telegram.org/bot" +
    c.telegramToken + "/getWebhookInfo"
  );

  Logger.log(response.getContentText());
}

// ==========================================
// TEST MESAJ IN GRUP
// ==========================================

function testGroupMessage() {
  sendGroupTelegram(
    "✅ YesStyle Alerts Bot este conectat la grup!\n\n" +
    "🛍 /products - Toate produsele\n" +
    "💄 /sponsored - Sponsored Products\n" +
    "🎁 /giveaway - Glow Up Giveaway\n" +
    "📊 /status - Status monitorizare\n" +
    "ℹ️ /help - Lista comenzilor"
  );
}

// ==========================================
// TEST MESAJ PRIVAT
// ==========================================

function testPrivateMessage() {
  sendTelegram(
    "✅ YesStyle Alerts Bot functioneaza in privat!"
  );
}

// ==========================================
// TEST LISTE PRODUSE
// ==========================================

function testProducts() {
  showAllProducts(getConfig().groupId);
}

function testSponsored() {
  showSponsoredProducts(getConfig().groupId);
}

function testGiveaway() {
  showGiveawayProducts(getConfig().groupId);
}

// ==========================================
// CONFIGURARE MENIU TELEGRAM
// ==========================================

function setBotCommands() {
  const c = getConfig();

  const commands = [
    {
      command: "products",
      description: "Toate produsele actuale"
    },
    {
      command: "sponsored",
      description: "Free Sponsored Products"
    },
    {
      command: "giveaway",
      description: "Glow Up Giveaway"
    },
    {
      command: "status",
      description: "Status monitorizare"
    },
    {
      command: "check",
      description: "Verificare manuala"
    },
    {
      command: "start",
      description: "Porneste monitorizarea Apps Script"
    },
    {
      command: "stop",
      description: "Opreste monitorizarea Apps Script"
    },
    {
      command: "chatid",
      description: "ID-ul conversatiei"
    },
    {
      command: "help",
      description: "Lista comenzilor"
    }
  ];

  const response = UrlFetchApp.fetch(
    "https://api.telegram.org/bot" +
    c.telegramToken + "/setMyCommands",
    {
      method: "post",
      contentType: "application/json",
      payload: JSON.stringify({
        commands: commands
      }),
      muteHttpExceptions: true
    }
  );

  Logger.log(response.getContentText());
}

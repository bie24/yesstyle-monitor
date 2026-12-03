# YesStyle Free Sponsored Products Monitor

This repository checks the YesStyle Influencer page on a scheduled GitHub Actions run and sends Telegram alerts when the product list changes.

## 1. Create a Telegram bot

1. Open Telegram and message [@BotFather](https://t.me/BotFather).
2. Send `/newbot` and follow the instructions.
3. Copy the bot token.
4. Open your new bot and press Start.
5. Open this URL in a browser, replacing TOKEN:
   `https://api.telegram.org/botTOKEN/getUpdates`
6. Find `"chat":{"id": ...}` in the response. That number is your Chat ID.

## 2. Create a GitHub repository

1. Sign in at https://github.com.
2. Create a new repository. A private repository is fine.
3. Upload all files from this ZIP, including the `.github/workflows/` folder.
4. In the repository, open **Settings → Secrets and variables → Actions**.
5. Add these repository secrets:
   - `TELEGRAM_BOT_TOKEN` = token from BotFather
   - `TELEGRAM_CHAT_ID` = your Telegram chat ID

## 3. Enable the monitor

1. Open the **Actions** tab in the repository.
2. If GitHub asks, enable workflows.
3. Open **YesStyle sponsored products monitor** and tap **Run workflow** once.
4. The first run saves the current products as the baseline. Later runs alert you when the list changes.

The workflow is scheduled every 5 minutes. GitHub scheduled runs are best-effort and can start later than the exact scheduled minute, especially during busy periods. GitHub may also disable scheduled workflows in inactive repositories.

## Notes

- The monitor runs in GitHub's cloud. Your phone and computer do not need to stay on.
- Keep the repository private if you prefer.
- Do not share your Telegram bot token.
- The page may change its layout or block automated access. If that happens, the workflow run will show an error in the Actions log.

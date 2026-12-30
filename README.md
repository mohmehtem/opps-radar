# opps-radar
Daily free bot: hackathons, competitions, conferences, forums, CFPs & grants — KSA + worldwide.

Runs on GitHub Actions at 09:00 KSA and commits:
- `digest.md` — readable digest grouped by type (🇸🇦 = KSA-related)
- `events.csv` — every new item (score, kind, title, when, where, prize, source, url)
- `seen.json` — dedupe memory

## Sources
Devpost API · confs.tech (conferences + CFPs) · WikiCFP RSS · MLH · AIcrowd · DrivenData · Luma discover · Google News RSS (AR + EN, gl=SA)

## Optional Telegram push
@BotFather → `/newbot` → token. Message the bot, then open
`https://api.telegram.org/bot<TOKEN>/getUpdates` and copy `chat.id`.
Settings → Secrets and variables → Actions → add `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`.

## Tune
- `QUERIES_AR` / `QUERIES_EN` — the news searches
- `TOPICS` — confs.tech topics
- `KSA` regex and `score()` — what floats to the top
- `LUMA_KEEP` — which Luma events survive

## Test locally
`python3 bot.py` (stdlib only, nothing to install)

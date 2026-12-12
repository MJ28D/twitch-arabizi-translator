# Twitch Arabizi & English Translator Bot

A real-time Twitch chatbot that detects and translates Gulf/Saudi **Arabizi** (Arabic written using English letters and numerals) and **English** into natural Arabic directly in chat.

---

## Features

- **Dialect-Aware & Multi-Mode Translation:** Accurately decodes numeral substitutions (`2, 3, 5, 6, 7, 8, 9`), apostrophe-based dotted letters (`3' = غ`, `7' = خ`, `6' = ظ`, `9' = ض`), and Gulf expressions into natural Arabic, with optional English-to-Arabic translation.
- **Per-Channel Translation Modes (`!mode`):** Broadcasters and moderators can switch between translating **Arabizi only** (`arabizi`), **English only** (`en`), or **both** (`both`), with settings persisted per channel in Redis.
- **Smart Pre-Filtering & Emote Stripping:** Automatically strips native Twitch emotes and channel-specific **7TV** emotes, and filters out standard English words when running in Arabizi mode to prevent false positives.
- **Chat Context Memory:** Maintains a sliding window of recent messages and active chatters per channel to preserve conversational context and prevent translating usernames.
- **Self-Service Onboarding:** Any streamer can add the bot to their channel by typing `!join` in the bot's chat, with persistent cloud state via Upstash Redis.
- **Automated Observability & Rate-Limit Resilience:** Dispatches real-time error alerts, channel join/leave events, and 6-hour health telemetry to Discord via a serverless Cloudflare Worker reverse proxy to bypass shared cloud IP rate limits (`HTTP 429`).

---

## System Architecture

```mermaid
flowchart LR
    Uptime[UptimeRobot<br/>5-min Keep-Alive] -->|HTTP GET| Render
    Twitch[Twitch IRC Chat] <-->|TwitchIO WebSocket| Render[Render Cloud<br/>bot.py]
    
    Render <-->|State & Channels| Redis[(Upstash Redis)]
    Render <-->|Translation API| Gemini[Google Gemini AI]
    
    Render -->|Logs & Alerts| CF[Cloudflare Worker<br/>Rate-Limit Proxy]
    CF -->|Webhook POST| Discord[Discord #bot-logs]
```

---

## Chat Commands

| Command | Where to Use | Description |
| :--- | :--- | :--- |
| `!join` | Bot's Twitch chat (`28duckybot`) | Adds the bot to your channel automatically |
| `!leave` | Your channel or bot's chat | Removes the bot from your channel |
| `!on` | Your channel (Mod / Broadcaster) | Resumes automatic translation |
| `!off` | Your channel (Mod / Broadcaster) | Temporarily pauses automatic translation |
| `!mode` | Your channel (Mod / Broadcaster) | Checks or changes the channel's translation mode (`arabizi`, `en`, or `both`) |

### Translation Modes (`!mode`)
- `!mode arabizi` *(Default)*: Translates **Arabizi only** into Arabic (ignores standard English).
- `!mode en`: Translates **English only** into Arabic.
- `!mode both`: Translates **both Arabizi and English** into Arabic.

---

## Setup & Deployment

1. **Clone the repository:**
   ```bash
   git clone https://github.com/MJ28D/twitch-arabizi-translator.git
   cd twitch-arabizi-translator
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables:**
   Set the following environment variables on your hosting platform (e.g., Render):
   - `TWITCH_TOKEN` – OAuth token for the bot account (`oauth:...`)
   - `GEMINI_API_KEY` – Google Gemini API key
   - `BOT_CHANNEL` – Primary Twitch channel for the bot (`28duckybot`)
   - `ADMIN_USER` – Admin Twitch username
   - `UPSTASH_REDIS_REST_URL` – Upstash Redis REST endpoint URL
   - `UPSTASH_REDIS_REST_TOKEN` – Upstash Redis REST authentication token
   - `DISCORD_WEBHOOK_URL` – Discord Webhook or Cloudflare Worker proxy URL for monitoring alerts

4. **Run the bot:**
   ```bash
   python bot.py
   ```

# Twitch Arabizi & English Translator Bot

A real-time Twitch chatbot that detects and translates Gulf/Saudi **Arabizi** (Arabic written using English letters and numerals) and **English** into natural Arabic, built with Python, `TwitchIO`, and the `Google Gemini API`.

---

## Features

- **Dialect-Aware & Multi-Mode Translation:** Accurately decodes numeral substitutions (`2, 3, 5, 6, 7, 8, 9`), apostrophe-based dotted letters (`3' = غ`, `6' = ظ`, `9' = ض`), and dropped sun letters common in Gulf/Saudi chat, plus natural English-to-Arabic translation.
- **Per-Channel Translation Modes (`!mode`):** Broadcasters and moderators can switch between translating **Arabizi only** (`arabizi`), **English only** (`en`), or **both** (`both`) into Arabic, saved per channel.
- **Smart Pre-Filtering & Emote Stripping:** Automatically strips native Twitch emotes and channel-specific **7TV** emotes, and filters out standard English chat abbreviations (`gg`, `lol`, `wp`, etc.) locally before calling the LLM to minimize latency and API costs.
- **Chat Context Memory:** Maintains a sliding window of recent messages and active chatters per channel to preserve conversational context and prevent translating usernames.
- **Self-Service Onboarding:** Any streamer can add the bot to their channel by typing `!join` in the bot's chat, with persistent cloud state via Upstash Redis.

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
   git clone [https://github.com/MJ28D/twitch-arabizi-translator.git](https://github.com/MJ28D/twitch-arabizi-translator.git)
   cd twitch-arabizi-translator
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables:**
   - `TWITCH_TOKEN`: OAuth token for the bot account (`oauth:...`)
   - `GEMINI_API_KEY`: Google Gemini API key
   - `BOT_CHANNEL`: Bot's Twitch username (`28duckybot`)
   - `ADMIN_USER`: Admin Twitch username
   - `UPSTASH_REDIS_REST_URL` *(Optional)*: Upstash Redis REST URL for persistent channel and mode storage
   - `UPSTASH_REDIS_REST_TOKEN` *(Optional)*: Upstash Redis REST token

4. **Run the bot:**
   ```bash
   python bot.py
   ```

from collections import defaultdict, deque
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request
from google import genai
from twitchio.ext import commands

# ==========================================
# الإعدادات (تُقرأ تلقائياً من السيرفر السحابي)
# ==========================================
TWITCH_TOKEN = os.getenv('TWITCH_TOKEN', '')
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY', '')
BOT_CHANNEL = os.getenv('BOT_CHANNEL', '28duckybot').lower()
ADMIN_USER = os.getenv('ADMIN_USER', '28ducky').lower()

UPSTASH_URL = os.getenv('UPSTASH_REDIS_REST_URL', '')
UPSTASH_TOKEN = os.getenv('UPSTASH_REDIS_REST_TOKEN', '')
# ==========================================

CHANNELS_FILE = 'joined_channels.json'
chat_history = defaultdict(lambda: deque(maxlen=5))
recent_chatters = defaultdict(lambda: deque(maxlen=15))
channel_emotes = defaultdict(set)
last_translation_time = defaultdict(float)
ignored_bots = {'nightbot', 'streamelements', 'moobot', 'fossabot'}

client = genai.Client(api_key=GEMINI_API_KEY)


def load_channels():
  base = {BOT_CHANNEL: True, ADMIN_USER: True}
  if UPSTASH_URL and UPSTASH_TOKEN:
    try:
      req = urllib.request.Request(
          f'{UPSTASH_URL}/get/twitch_bot_channels',
          headers={'Authorization': f'Bearer {UPSTASH_TOKEN}'},
      )
      with urllib.request.urlopen(req, timeout=5) as res:
        data = json.loads(res.read().decode())
        if data.get('result'):
          saved = json.loads(data['result'])
          base.update(saved)
          return base
    except Exception as e:
      print(f'خطأ في قراءة Upstash: {e}')

  if os.path.exists(CHANNELS_FILE):
    try:
      with open(CHANNELS_FILE, 'r', encoding='utf-8') as f:
        base.update(json.load(f))
    except Exception:
      pass
  return base


def save_channels(channels_dict):
  if UPSTASH_URL and UPSTASH_TOKEN:
    try:
      payload = urllib.parse.quote(json.dumps(channels_dict))
      req = urllib.request.Request(
          f'{UPSTASH_URL}/set/twitch_bot_channels/{payload}',
          headers={'Authorization': f'Bearer {UPSTASH_TOKEN}'},
      )
      urllib.request.urlopen(req, timeout=5)
      return
    except Exception as e:
      print(f'خطأ في الحفظ بـ Upstash: {e}')

  with open(CHANNELS_FILE, 'w', encoding='utf-8') as f:
    json.dump(channels_dict, f, ensure_ascii=False, indent=2)


active_channels = load_channels()


def fetch_7tv_emotes(channel_name):
  emotes = set()
  try:
    req_global = urllib.request.Request(
        'https://7tv.io/v3/emote-sets/global',
        headers={'User-Agent': 'Mozilla/5.0'},
    )
    with urllib.request.urlopen(req_global, timeout=5) as res:
      data = json.loads(res.read().decode())
      for em in data.get('emotes', []):
        emotes.add(em['name'])

    req_user = urllib.request.Request(
        f'https://decapi.me/twitch/id/{channel_name}',
        headers={'User-Agent': 'Mozilla/5.0'},
    )
    with urllib.request.urlopen(req_user, timeout=5) as res:
      twitch_id = res.read().decode().strip()

    if twitch_id.isdigit():
      req_7tv = urllib.request.Request(
          f'https://7tv.io/v3/users/twitch/{twitch_id}',
          headers={'User-Agent': 'Mozilla/5.0'},
      )
      with urllib.request.urlopen(req_7tv, timeout=5) as res:
        user_data = json.loads(res.read().decode())
        emote_set = user_data.get('emote_set') or {}
        for em in emote_set.get('emotes', []):
          emotes.add(em['name'])
  except Exception:
    pass
  channel_emotes[channel_name.lower()] = emotes


def strip_emotes(text, tags, channel_name):
  emotes_tag = tags.get('emotes', '') if tags else ''
  if emotes_tag:
    ranges = []
    for emote_group in emotes_tag.split('/'):
      if ':' in emote_group:
        _, positions = emote_group.split(':', 1)
        for pos in positions.split(','):
          start, end = map(int, pos.split('-'))
          ranges.append((start, end))
    for start, end in sorted(ranges, reverse=True):
      text = text[:start] + text[end + 1 :]

  known_emotes = channel_emotes.get(channel_name, set())
  words = text.split()
  cleaned_words = [w for w in words if w not in known_emotes]
  return ' '.join(cleaned_words).strip()


class HealthCheckHandler(BaseHTTPRequestHandler):

  def do_GET(self):
    self.send_response(200)
    self.end_headers()
    self.wfile.write(b'Bot is running!')

  def log_message(self, format, *args):
    return


def run_health_server():
  port = int(os.getenv('PORT', 8080))
  server = HTTPServer(('0.0.0.0', port), HealthCheckHandler)
  server.serve_forever()


def needs_check(text):
  if (
      not text
      or text.startswith('!')
      or text.startswith('http')
      or text.startswith('@')
  ):
    return False
  if len(text) > 250:
    return False
  if re.search(r'[\u0600-\u06FF]', text):
    return False
  if not re.search(r'[a-zA-Z]{2,}', text):
    return False

  ignore_list = {
      'gg', 'ggg', 'gggg', 'lol', 'lmao', 'lmfao', 'bro', 'bruh', 'hi', 'hey',
      'hello', 'bye', 'ok', 'okay', 'yes', 'no', 'nice', 'wp', 'nt', 'gl', 'hf',
      'glhf', 'omg', 'wtf', 'w', 'l', 'rip', 'ez', 'f', 'ff', 'ty', 'thx',
      'thanks', 'np', 'idk', 'imo', 'tbh', 'fr', 'cap', 'nocap', 'bet', 'yo',
      'sup', 'xd', 'hahaha', 'haha', 'hehe',
  }
  if text.strip().lower() in ignore_list:
    return False
  return True


class PublicArabiziBot(commands.Bot):

  def __init__(self):
    super().__init__(
        token=TWITCH_TOKEN,
        prefix='!',
        initial_channels=list(active_channels.keys()),
    )

  async def event_ready(self):
    print(f' البوت شغال الآن في {len(active_channels)} قناة!')
    for ch in active_channels.keys():
      threading.Thread(
          target=fetch_7tv_emotes, args=(ch,), daemon=True
      ).start()

  async def event_message(self, message):
    if message.echo:
      return

    await self.handle_commands(message)

    channel_name = message.channel.name.lower()
    if channel_name == BOT_CHANNEL:
      return

    if not active_channels.get(channel_name, False):
      return

    author_name = message.author.name.lower()
    raw_text = message.content

    if author_name not in ignored_bots:
      if message.author.name not in recent_chatters[channel_name]:
        recent_chatters[channel_name].append(message.author.name)

    clean_text = strip_emotes(raw_text, message.tags, channel_name)

    recent_context = '\n'.join(chat_history[channel_name])
    if author_name not in ignored_bots and clean_text:
      chat_history[channel_name].append(f'{message.author.name}: {clean_text}')

    now = time.time()
    if now - last_translation_time[channel_name] < 2.0:
      return

    if needs_check(clean_text):
      try:
        chatters_list = ', '.join(recent_chatters[channel_name])
        prompt = (
            'أنت مترجم خبير لشات تويتش متخصص في العربيزي باللهجة السعودية'
            ' والخليجية.\n\n1. قواعد أرقام العربيزي والحروف المنقوطة (الفاصلة'
            " العلوية ' تضيف نقطة للحرف):\n- 2 = أ / ء\n- 3 = ع | 3' = غ (مثال:"
            " sh3'al = شغال)\n- 5 أو 7' = خ (مثال: 5er = خير)\n- 6 = ط | 6' = ظ"
            " (مثال: h6f = هطف، 6yb = طيب، 76' = حظ)\n- 7 = ح\n- 8 = ق أو غ"
            " (مثال: 8wyh = قوية، th8l = ثقل)\n- 9 = ص | 9' = ض (مثال: 5la9 ="
            " خلاص، t9'7k = تضحك، 9'rory = ضروري)\n\n2. قواعد الأسماء والسياق"
            ' (مهم جداً):\n- قائمة المتابعين المتواجدين حالياً في الشات:'
            f' [{chatters_list}]\n- إذا وردت كلمة تشبه اسم شخص أو اختصاراً'
            ' لاسمه من القائمة أعلاه (مثل Gost لـ ghosts_911)، انقلها صوتياً'
            ' كاسم (قوست) أو اتركها بالإنجليزي، ولا تترجمها أبداً لمعنى عربي'
            ' مختلف!\n- قد تُحذف اللام الشمسية وتُكتب A أو E قبل الحرف (مثال:'
            ' Anbrh = النبرة، Asalfh = السالفة).\n\nسياق آخر الرسائل في الشات:'
            f'\n{recent_context}\n\nالمطلوب:\n- إذا كانت الرسالة التالية مكتوبة'
            ' بالعربيزي، ترجمها للعربي باللهجة السعودية/الخليجية بدقة. التزم'
            ' بحروف الكلمة المكتوبة ولا تخمّن كلمة بعيدة.\n- إذا كانت كلام'
            ' إنجليزي طبيعي بالكامل، أو إيموت تويتش لم يُحذف، أو اسم شخص لحاله،'
            ' أو غير مفهومة؛ أجب بكلمة واحدة فقط هي: SKIP\n\nأعطني النتيجة فقط'
            f' بدون أي شرح:\n{clean_text}'
        )
        response = client.models.generate_content(
            model='gemini-3.5-flash-lite',
            contents=prompt,
        )
        result = response.text.strip()

        if result.upper() != 'SKIP' and result != '':
          last_translation_time[channel_name] = time.time()
          await message.channel.send(f' @{message.author.name}: {result}')
      except Exception as e:
        print(f'خطأ في قناة {channel_name}: {e}')

  @commands.command(name='join')
  async def join_cmd(self, ctx, target_channel: str = None):
    channel_name = ctx.channel.name.lower()
    author = ctx.author.name.lower()

    if channel_name == BOT_CHANNEL:
      target = author
    elif author == ADMIN_USER and target_channel:
      target = target_channel.lower().replace('@', '')
    else:
      return

    if target not in active_channels:
      active_channels[target] = True
      save_channels(active_channels)
      threading.Thread(
          target=fetch_7tv_emotes, args=(target,), daemon=True
      ).start()
      await self.join_channels([target])
      await ctx.send(
          f' حياك @{target}! دخلت قناتك وشغلت الترجمة. (لا تنسى تكتب'
          f' /mod {BOT_CHANNEL} في قناتك عشان ما يوقف البوت).'
      )
    else:
      await ctx.send(
          f' @{target} البوت موجود أصلاً في قناتك! اكتب !on داخل قناتك إذا'
          ' كان متوقف.'
      )

  @commands.command(name='leave')
  async def leave_cmd(self, ctx):
    channel_name = ctx.channel.name.lower()
    author = ctx.author.name.lower()

    target = author if channel_name == BOT_CHANNEL else channel_name
    if (
        channel_name != BOT_CHANNEL
        and author != channel_name
        and author != ADMIN_USER
    ):
      return

    if target in active_channels and target != BOT_CHANNEL:
      del active_channels[target]
      save_channels(active_channels)
      await ctx.send(f' تم إخراج البوت من قناة {target}.')
      await self.part_channels([target])

  @commands.command(name='off')
  async def off_cmd(self, ctx):
    if (
        ctx.author.is_mod
        or ctx.author.is_broadcaster
        or ctx.author.name.lower() == ADMIN_USER
    ):
      channel_name = ctx.channel.name.lower()
      active_channels[channel_name] = False
      save_channels(active_channels)
      await ctx.send(' تم إيقاف الترجمة التلقائية مؤقتاً في هذا الشات.')

  @commands.command(name='on')
  async def on_cmd(self, ctx):
    if (
        ctx.author.is_mod
        or ctx.author.is_broadcaster
        or ctx.author.name.lower() == ADMIN_USER
    ):
      channel_name = ctx.channel.name.lower()
      active_channels[channel_name] = True
      save_channels(active_channels)
      await ctx.send(' تم تفعيل الترجمة التلقائية في هذا الشات.')


if __name__ == '__main__':
  threading.Thread(target=run_health_server, daemon=True).start()
  bot = PublicArabiziBot()
  bot.run()
import os, re, subprocess, feedparser, telebot
from io import BytesIO
from threading import Thread
from flask import Flask
from google import genai
from google.genai import types
from PIL import Image

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

bot = telebot.TeleBot(TELEGRAM_TOKEN)
client = genai.Client(api_key=GEMINI_API_KEY)

app = Flask('')
@app.route('/')
def home(): return "Bot is running 24/7!"

def run_web():
    app.run(host='0.0.0.0', port=int(os.environ.get("PORT", 8080)))

VOICE = "ar-EG-ShakirNeural"
PERSONA = "أنت صديق مصري مقرب وذكي ومبرمج محترف. اتكلم بالعامية المصرية الطبيعية كأنك بتكلم صاحبك وبدون رموز أو نجوم."

def send_voice(chat_id, text):
    clean = re.sub(r'[*#_`~]', '', text)[:1500]
    fname = f"v_{chat_id}.mp3"
    subprocess.run(["edge-tts", "--voice", VOICE, "--text", clean, "--write-media", fname], check=True)
    with open(fname, "rb") as f: bot.send_voice(chat_id, f)
    if os.path.exists(fname): os.remove(fname)

@bot.message_handler(commands=['start'])
def start(m):
    send_voice(m.chat.id, "أهلاً يا صاحبي! أنا معاك شغال 24 ساعة. ابعتلي ريكورد أو اكتبلي، أو قولي ارسم كذا، أو ابعت صورتك واكتب أغيرلك اللبس أو الشعر.")

@bot.message_handler(content_types=['photo'])
def edit_photo(m):
    cap = m.caption or "حسن جودة الصورة مع الحفاظ على ملامح الشخص"
    bot.reply_to(m, "🎨 ثواني بظبطلك الصورة مع الحفاظ على ملامحك...")
    try:
        info = bot.get_file(m.photo[-1].file_id)
        img = Image.open(BytesIO(bot.download_file(info.file_path)))
        prompt = f"Edit this image based on: '{cap}'. CRITICAL: Keep the exact same facial features, identity, and face of the person without changing their face. Only modify requested parts realistically."
        res = client.models.generate_content(model='gemini-2.5-flash-image', contents=[img, prompt])
        for part in res.candidates[0].content.parts:
            if part.inline_data:
                out = BytesIO()
                Image.open(BytesIO(part.inline_data.data)).save(out, format='PNG')
                out.seek(0)
                bot.send_photo(m.chat.id, out, caption="✨ اتفضل يا صاحبي!")
                return
    except Exception as e: bot.reply_to(m, f"مشكلة في التعديل: {e}")

@bot.message_handler(content_types=['voice'])
def handle_voice(m):
    try:
        info = bot.get_file(m.voice.file_id)
        v_bytes = bot.download_file(info.file_path)
        res = client.models.generate_content(model='gemini-2.5-flash', contents=[PERSONA, types.Part.from_bytes(data=v_bytes, mime_type='audio/ogg')])
        send_voice(m.chat.id, res.text)
    except Exception as e: bot.reply_to(m, f"مسمعتش كويس: {e}")

@bot.message_handler(func=lambda m: True)
def handle_text(m):
    t = m.text.strip()
    if t.startswith("ارسم ") or t.startswith("صورة "):
        p = t.split(" ", 1)[1]
        bot.reply_to(m, "🖌️ برسمهالك حالاً...")
        try:
            res = client.models.generate_content(model='gemini-2.5-flash-image', contents=p)
            for part in res.candidates[0].content.parts:
                if part.inline_data:
                    out = BytesIO()
                    Image.open(BytesIO(part.inline_data.data)).save(out, format='PNG')
                    out.seek(0)
                    bot.send_photo(m.chat.id, out, caption=f"🎨 {p}")
                    return
        except Exception as e: bot.reply_to(m, f"مشكلة: {e}")
    elif t == "اخبار":
        feed = feedparser.parse("https://aljazeera.net")
        news = "\n".join([f"• {e.title}" for e in feed.entries[:4]])
        send_voice(m.chat.id, f"أهم الأخبار دلوقتي: {news}")
    elif t == "قران":
        bot.send_audio(m.chat.id, "https://mp3quran.net", caption="سورة الفاتحة - العفاسي")
    else:
        try:
            res = client.models.generate_content(model='gemini-2.5-flash', contents=f"{PERSONA}\n\nصاحبك بيقولك: {t}")
            send_voice(m.chat.id, res.text)
        except Exception as e: bot.reply_to(m, f"خطأ: {e}")

if name == "main":
    Thread(target=run_web).start()
    bot.infinity_polling()

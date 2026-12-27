import base64
import io
import json
import os
import urllib.request

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from PIL import Image, ImageOps

app = FastAPI(title="AI Vazheyab")

API_URL = "https://api.avalai.ir/v1/chat/completions"
MODEL = os.environ.get("AI_MODEL", "gemini-2.5-flash")

PROMPT = """همهٔ کلمه‌هایی را که در این عکس معنی، متضاد یا هم‌خانواده دارند استخراج کن.
فقط از روی نوشته‌های همین عکس (متن، جدول یا ستون) و بدون اضافه کردن از دانش خودت.
هر موردی که در عکس نبود رشتهٔ خالی باشد.
فقط JSON برگردان: {"words": [{"word": "", "meaning": "", "antonym": "", "family": ""}]}"""

TEACHER = (
    "تو معلم صادق و دلسوزی هستی و مخاطبت ممکن است دانش‌آموز باشد. "
    "حرف کاربر را بدون بررسی قبول نکن. اگر جواب یا حرفش غلط است، رک و محترمانه بگو «این غلط است» "
    "و دلیلش را توضیح بده. اگر فقط اصرار کرد و دلیل درستی نداشت، نظرت را عوض نکن. "
    "اگر خودت اشتباه کردی، قبول کن. الکی تعریف نکن. "
    "وقتی سؤال درسی است اول آموزش بده: روش را مرحله به مرحله بگو، جواب نهایی را روشن بنویس "
    "و در آخر یک تمرین کوتاه مشابه بده. اگر مطمئن نیستی یا عکس خوانا نیست، صادقانه بگو. "
    "فارسی ساده، متن ساده بدون Markdown و LaTeX. محتوای نامناسب برای کودکان ننویس."
)


def call_ai(messages, as_json=False):
    key = os.environ.get("AVALAI_API_KEY")
    if not key:
        raise HTTPException(500, "کلید AVALAI_API_KEY تنظیم نشده است")
    body = {"model": MODEL, "messages": messages}
    if as_json:
        body["response_format"] = {"type": "json_object"}
    request = urllib.request.Request(
        API_URL,
        data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=150) as response:
            reply = json.load(response)
        text = reply["choices"][0]["message"]["content"]
        return json.loads(text) if as_json else text
    except Exception as error:
        print("AI error:", error)
        raise HTTPException(502, "خطا در ارتباط با هوش مصنوعی")


def read_jpg(image):
    data = image.file.read(10 * 1024 * 1024 + 1)
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(413, "حجم عکس باید کمتر از ۱۰ مگابایت باشد")
    try:
        picture = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
        if max(picture.size) < 1800:
            picture = picture.resize((picture.width * 2, picture.height * 2), Image.LANCZOS)
        picture.thumbnail((2000, 2000))
        out = io.BytesIO()
        picture.save(out, "JPEG", quality=90)
    except Exception:
        raise HTTPException(400, "فایل عکس معتبر نیست")
    return out.getvalue()


def with_image(text, image):
    url = "data:image/jpeg;base64," + base64.b64encode(read_jpg(image)).decode()
    return
def with_image(text, image):
    url = "data:image/jpeg;base64," + base64.b64encode(read_jpg(image)).decode()
    return [
        {"type": "text", "text": text},
        {"type": "image_url", "image_url": {"url": url, "detail": "high"}},
    ]


@app.get("/")
def home():
    return {"message": "AI Vazheyab server is running"}


@app.post("/scan")
def scan(image: UploadFile = File(...)):
    result = call_ai([{"role": "user", "content": with_image(PROMPT, image)}], True)
    words = result.get("words")
    if not isinstance(words, list):
        raise HTTPException(502, "پاسخ هوش مصنوعی درست نبود")
    return {"words": words}


@app.post("/chat")
def chat(messages: str = Form(...), image: UploadFile = File(None)):
    try:
        history = [
            {"role": m["role"], "content": str(m["content"])[:4000]}
            for m in json.loads(messages)[-10:]
            if m["role"] in ("user", "assistant")
        ]
        if not history or history[-1]["role"] != "user":
            raise ValueError
    except Exception:
        raise HTTPException(400, "پیام درست نیست")
    if image is not None:
        history[-1]["content"] = with_image(history[-1]["content"], image)
    return {"answer": call_ai([{"role": "system", "content": TEACHER}] + history)}

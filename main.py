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


def ask_ai(jpg, prompt=PROMPT, as_json=True, model=MODEL):
    key = os.environ.get("AVALAI_API_KEY")
    if not key:
        raise HTTPException(500, "کلید AVALAI_API_KEY تنظیم نشده است")
    body = {
        "model": model,
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {
                "url": "data:image/jpeg;base64," + base64.b64encode(jpg).decode(), "detail": "high"}},
        ]}],
    }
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


@app.get("/")
def home():
    return {"message": "AI Vazheyab server is running"}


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


@app.post("/scan")
def scan(image: UploadFile = File(...)):
    words = ask_ai(read_jpg(image)).get("words")
    if not isinstance(words, list):
        raise HTTPException(502, "پاسخ هوش مصنوعی درست نبود")
    return {"words": words}


@app.post("/solve")
def solve(subject: str = Form(...), image: UploadFile = File(...)):
    prompt = (
        "تو معلم درس «" + subject[:30] + "» هستی. در عکس پیوست یک سؤال چاپی فارسی از کتاب درسی است. "
        "اول متن سؤال را همان‌طور که می‌خوانی بنویس. "
        "بعد آن را به فارسی ساده و مرحله به مرحله حل کن و جواب نهایی را جدا بنویس. "
        "متن ساده بنویس، بدون LaTeX و Markdown."
    )
    model = os.environ.get("SOLVE_MODEL", MODEL)
    return {"answer": ask_ai(read_jpg(image), prompt, False, model)}


@app.post("/chat")
def chat(messages: str = Form(...)):
    key = os.environ.get("AVALAI_API_KEY")
    if not key:
        raise HTTPException(500, "کلید AVALAI_API_KEY تنظیم نشده است")
    try:
        history = [
            {"role": m["role"], "content": str(m["content"])[:2000]}
            for m in json.loads(messages)[-10:]
            if m["role"] in ("user", "assistant")
        ]
    except Exception:
        raise HTTPException(400, "پیام درست نیست")
    system = (
        "تو دستیار درسی مهربانی هستی و مخاطبت ممکن است دانش‌آموز باشد. "
        "فارسی ساده و کوتاه جواب بده، متن ساده و بدون Markdown و LaTeX. "
        "محتوای نامناسب برای کودکان ننویس و اگر مطمئن نیستی بگو."
    )
    body = {"model": MODEL, "messages": [{"role": "system", "content": system}] + history}
    request = urllib.request.Request(
        API_URL,
        data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=150) as response:
            reply = json.load(response)
        return {"answer": reply["choices"][0]["message"]["content"]}
    except Exception as error:
        print("AI error:", error)
        raise HTTPException(502, "خطا در ارتباط با هوش مصنوعی")

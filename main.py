import base64
import io
import json
import os
import urllib.request

from fastapi import FastAPI, UploadFile, File, HTTPException
from PIL import Image, ImageOps

app = FastAPI(title="AI Vazheyab")

API_URL = "https://api.avalai.ir/v1/chat/completions"
MODEL = os.environ.get("AI_MODEL", "gpt-4o-mini")

PROMPT = """همهٔ کلمه‌هایی را که در این عکس معنی، متضاد یا هم‌خانواده دارند استخراج کن.
فقط از روی نوشته‌های همین عکس (متن، جدول یا ستون) و بدون اضافه کردن از دانش خودت.
هر موردی که در عکس نبود رشتهٔ خالی باشد.
فقط JSON برگردان: {"words": [{"word": "", "meaning": "", "antonym": "", "family": ""}]}"""


def ask_ai(jpg):
    key = os.environ.get("AVALAI_API_KEY")
    if not key:
        raise HTTPException(500, "کلید AVALAI_API_KEY تنظیم نشده است")
    body = {
        "model": MODEL,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": PROMPT},
            {"type": "image_url", "image_url": {
                "url": "data:image/jpeg;base64," + base64.b64encode(jpg).decode()}},
        ]}],
    }
    request = urllib.request.Request(
        API_URL,
        data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=150) as response:
            reply = json.load(response)
        return json.loads(reply["choices"][0]["message"]["content"])
    except Exception as error:
        print("AI error:", error)
        raise HTTPException(502, "خطا در ارتباط با هوش مصنوعی")


@app.get("/")
def home():
    return {"message": "AI Vazheyab server is running"}


@app.post("/scan")
def scan(image: UploadFile = File(...)):
    data = image.file.read(10 * 1024 * 1024 + 1)
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(413, "حجم عکس باید کمتر از ۱۰ مگابایت باشد")

    try:
        picture = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
        picture.thumbnail((2000, 2000))
        out = io.BytesIO()
        picture.save(out, "JPEG", quality=90)
    except Exception:
        raise HTTPException(400, "فایل عکس معتبر نیست")

    words = ask_ai(out.getvalue()).get("words")
    if not isinstance(words, list):
        raise HTTPException(502, "پاسخ هوش مصنوعی درست نبود")
    return {"words": words}

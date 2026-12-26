import base64
import io
import json
import os
import urllib.request

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from PIL import Image, ImageOps

app = FastAPI(title="AI Vazheyab")

API_URL = "https://api.avalai.ir/v1/chat/completions"
MODEL = os.environ.get("AI_MODEL", "gpt-4o-mini")

PROMPT = """در عکس پیوست، کلمهٔ «{word}» را پیدا کن.
معنی، متضاد و هم‌خانوادهٔ آن را فقط از روی نوشته‌های همین عکس بردار (متن، جدول یا ستون).
از دانش خودت چیزی اضافه نکن. هر موردی که در عکس نبود خالی باشد.
فقط JSON برگردان با این کلیدها:
word_found (true یا false)، meaning، opposite، family، recognized_text (متن خوانده‌شده از عکس)"""


def ask_ai(word, jpg):
    key = os.environ.get("AVALAI_API_KEY")
    if not key:
        raise HTTPException(500, "کلید AVALAI_API_KEY تنظیم نشده است")
    body = {
        "model": MODEL,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": PROMPT.format(word=word)},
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
        with urllib.request.urlopen(request, timeout=120) as response:
            reply = json.load(response)
        return json.loads(reply["choices"][0]["message"]["content"])
    except Exception as error:
        print("AI error:", error)
        raise HTTPException(502, "خطا در ارتباط با هوش مصنوعی")


@app.get("/")
def home():
    return {"message": "AI Vazheyab server is running"}


@app.post("/search")
def search(word: str = Form(...), image: UploadFile = File(...)):
    word = word.strip()
    if not word or len(word) > 50:
        raise HTTPException(400, "کلمه را درست وارد کنید")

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

    result = ask_ai(word, out.getvalue())
    missing = "در عکس پیدا نشد"
    return {
        "word": word,
        "word_found": result.get("word_found") is True,
        "meaning": result.get("meaning") or missing,
        "opposite": result.get("opposite") or missing,
        "family": result.get("family") or missing,
        "recognized_text": str(result.get("recognized_text") or ""),
    }

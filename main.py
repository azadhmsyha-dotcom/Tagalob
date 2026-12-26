
import io
import re
import unicodedata

import pytesseract
from PIL import Image, ImageOps
from fastapi import FastAPI, UploadFile, File, Form, HTTPException

app = FastAPI(title="AI Vazheyab")

def normalize(text):
    text = text.replace("ي", "ی").replace("ك", "ک")
    text = text.replace("ۀ", "ه").replace("ة", "ه")
    text = re.sub(r"[\u064B-\u065F\u0670]", "", text)
    text = text.replace("ـ", "")
    return unicodedata.normalize("NFC", text).strip()

def find_evidence(lines, word, labels):
    results = []
    for line in lines:
        clean = normalize(line)
        if word in clean and any(label in clean for label in labels):
            if clean not in results:
                results.append(clean)
    return results

@app.get("/")
def home():
    return {"message": "AI Vazheyab server is running"}

@app.post("/search")
async def search(
    word: str = Form(...),
    image: UploadFile = File(...)
):
    if not image.content_type or not image.content_type.startswith("image/"):
        raise HTTPException(400, "لطفاً یک عکس انتخاب کنید")

    data = await image.read()

    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(413, "حجم عکس باید کمتر از ۱۰ مگابایت باشد")

    try:
        picture = Image.open(io.BytesIO(data))
        picture = ImageOps.exif_transpose(picture)
        picture = picture.convert("RGB")
    except Exception:
        raise HTTPException(400, "فایل عکس معتبر نیست")

    try:
        text = pytesseract.image_to_string(
            picture,
            lang="fas",
            config="--psm 6"
        )
    except Exception:
        raise HTTPException(500, "خطا در تشخیص متن فارسی")

    word = normalize(word)
    lines = [normalize(x) for x in text.splitlines() if x.strip()]

    if not word:
        raise HTTPException(400, "کلمه را وارد کنید")

    in_text = any(word in line for line in lines)

    meaning = find_evidence(
        lines, word, ["معنی", "مفهوم", "یعنی"]
    )
    family = find_evidence(
        lines, word, ["هم خانواده", "هم‌خانواده", "هم خانواده‌ی"]
    )
    opposite = find_evidence(
        lines, word, ["متضاد", "مخالف", "ضد"]
    )

    return {
        "word": word,
        "word_found": in_text,
        "meaning": meaning or "در عکس پیدا نشد",
        "family": family or "در عکس پیدا نشد",
        "opposite": opposite or "در عکس پیدا نشد",
        "source": "فقط متن استخراج‌شده از عکس",
        "recognized_text": text
    }

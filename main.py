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

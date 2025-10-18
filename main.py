import os
from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
import httpx
import uvicorn
from langdetect import detect, DetectorFactory

DetectorFactory.seed = 0
load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
if not OPENAI_API_KEY:
    raise RuntimeError("🔑 لطفاً کلید OpenAI خود را در فایل .env با نام OPENAI_API_KEY قرار دهید.")

app = FastAPI(title="Ilia AI (Enhanced)")
templates = Jinja2Templates(directory="templates")
app.mount("/static", StaticFiles(directory="templates"), name="static")


@app.get("/", response_class=HTMLResponse)
async def get_home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request, "reply": None})


@app.post("/", response_class=HTMLResponse)
async def chat(request: Request, message: str = Form(...)):
    if not message.strip():
        return templates.TemplateResponse("index.html", {"request": request, "reply": "پیام خالی است."})

    try:
        user_lang = detect(message)
    except:
        user_lang = "fa"

    if user_lang in ["fa", "ar"]:
        system_prompt = "You are Ilia AI, a helpful Persian-speaking assistant."
    else:
        system_prompt = "You are Ilia AI, a helpful multilingual assistant."

    headers = {"Authorization": f"Bearer {OPENAI_API_KEY}", "Content-Type": "application/json"}
    payload = {
        "model": "gpt-4o-mini",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": message}
        ]
    }

    try:
        async with httpx.AsyncClient(timeout=40) as client:
            r = await client.post("https://api.openai.com/v1/chat/completions", headers=headers, json=payload)
            data = r.json()

        reply = data.get("choices", [{}])[0].get("message", {}).get("content", "❌ پاسخ مدل موجود نیست.")
        print("✅ پاسخ کامل:", data)

        # تشخیص جهت متن پاسخ
        try:
            reply_lang = detect(reply)
        except:
            reply_lang = "fa"
        direction = "rtl" if reply_lang in ["fa", "ar"] else "ltr"

        # اگر در متن دستور ساخت تصویر بود، یک درخواست جدا برای تولید عکس بده
        image_url = None
        if any(word in message.lower() for word in ["تصویر", "عکس", "image", "picture", "generate image"]):
            img_payload = {"model": "gpt-image-1", "prompt": message, "size": "512x512"}
            async with httpx.AsyncClient(timeout=60) as client:
                img_resp = await client.post("https://api.openai.com/v1/images/generations",
                                             headers=headers, json=img_payload)
                img_data = img_resp.json()
                image_url = img_data.get("data", [{}])[0].get("url")

    except Exception as e:
        reply = f"❌ خطا در تماس با مدل: {e}"
        direction = "rtl"
        image_url = None

    return templates.TemplateResponse("index.html", {
        "request": request,
        "reply": reply,
        "message": message,
        "direction": direction,
        "image_url": image_url
    })


if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)



import json
import os
import random
import re
import sys
from datetime import datetime, timezone
from io import BytesIO

import requests
from PIL import Image, ImageDraw, ImageFont

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
GEMINI_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
GRAPH_VERSION = os.getenv("META_GRAPH_VERSION", "v27.0")

FALLBACKS = [
    {"top": "ME: I'LL SLEEP EARLY TONIGHT", "bottom": "ALSO ME AT 2:47 AM: ONE MORE VIDEO", "caption": "The algorithm knows me too well 😂"},
    {"top": "I OPENED THE FRIDGE", "bottom": "AS IF NEW FOOD WOULD HAVE SPAWNED", "caption": "Inventory check. Still nothing. 😭"},
    {"top": "MY BANK ACCOUNT: BE RESPONSIBLE", "bottom": "ME: ADDS TO CART FOR EMOTIONAL SUPPORT", "caption": "Retail therapy has entered the chat 💀"},
    {"top": "I SAID 'QUICK NAP'", "bottom": "WOKE UP IN A DIFFERENT TIME ZONE", "caption": "That nap had a plot twist 😂"},
    {"top": "MONDAY: LET'S BE PRODUCTIVE", "bottom": "ME: LET'S DISCUSS THIS ON FRIDAY", "caption": "Productivity is currently unavailable 🤣"},
]

def get_joke():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("GEMINI_API_KEY not set; using a built-in original fallback.")
        return random.choice(FALLBACKS)

    prompt = (
        "Create one original, clean, highly relatable meme for a broad US audience. "
        "Avoid politics, religion, sexual content, slurs, protected-class stereotypes, "
        "tragedies, copyrighted character references, and jokes about real people. "
        "Return ONLY valid JSON with exactly these string keys: top, bottom, caption. "
        "top and bottom must each be 3-10 words, uppercase, punchy, and suitable for "
        "large text on a square meme. caption should be one short, engaging sentence "
        "with 1-2 relevant emojis and no more than 2 hashtags. Do not include quotation marks."
    )
    response = requests.post(
        GEMINI_URL,
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json={
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.95, "responseMimeType": "application/json"}
        },
        timeout=60,
    )
    response.raise_for_status()
    data = response.json()
    raw = data["candidates"][0]["content"]["parts"][0]["text"]
    joke = json.loads(raw)
    for key in ("top", "bottom", "caption"):
        if not isinstance(joke.get(key), str) or not joke[key].strip():
            raise ValueError(f"Gemini response missing valid {key}")
    joke["top"] = joke["top"].upper().strip()[:120]
    joke["bottom"] = joke["bottom"].upper().strip()[:120]
    joke["caption"] = joke["caption"].strip()[:500]
    return joke

def load_font(size):
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
    ):
        if os.path.exists(path):
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()

def wrap_text(draw, text, font, max_width):
    words = re.sub(r"\s+", " ", text).split()
    lines, current = [], ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if draw.textbbox((0, 0), candidate, font=font)[2] <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines

def draw_centered_block(draw, text, y_center, max_width, max_height, fill):
    size = 82
    while size >= 30:
        font = load_font(size)
        lines = wrap_text(draw, text, font, max_width)
        line_height = int(size * 1.2)
        if len(lines) * line_height <= max_height:
            break
        size -= 4
    total_h = len(lines) * line_height
    y = int(y_center - total_h / 2)
    for line in lines:
        box = draw.textbbox((0, 0), line, font=font, stroke_width=3)
        x = (1080 - (box[2] - box[0])) / 2
        draw.text((x, y), line, font=font, fill=fill, stroke_width=4, stroke_fill=(0, 0, 0))
        y += line_height

def make_image(joke):
    palettes = [
        ((30, 41, 59), (15, 23, 42), (250, 204, 21)),
        ((88, 28, 135), (30, 27, 75), (255, 255, 255)),
        ((153, 27, 27), (69, 10, 10), (255, 247, 237)),
        ((6, 95, 70), (2, 44, 34), (236, 253, 245)),
        ((30, 64, 175), (23, 37, 84), (255, 255, 255)),
    ]
    top, bottom, accent = random.choice(palettes)
    img = Image.new("RGB", (1080, 1080), top)
    draw = ImageDraw.Draw(img)
    for y in range(1080):
        t = y / 1079
        color = tuple(int(top[i] * (1-t) + bottom[i] * t) for i in range(3))
        draw.line((0, y, 1080, y), fill=color)
    draw.rounded_rectangle((38, 38, 1042, 1042), radius=42, outline=accent, width=8)
    draw.rounded_rectangle((82, 82, 998, 470), radius=30, fill=top, outline=accent, width=3)
    draw.rounded_rectangle((82, 528, 998, 916), radius=30, fill=bottom, outline=accent, width=3)
    draw_centered_block(draw, joke["top"], 276, 820, 300, (255, 255, 255))
    draw_centered_block(draw, joke["bottom"], 722, 820, 300, accent)
    brand_font = load_font(34)
    brand = "LAUGH CLUB"
    bb = draw.textbbox((0, 0), brand, font=brand_font)
    draw.text(((1080-(bb[2]-bb[0]))/2, 964), brand, font=brand_font, fill=(255,255,255))
    output = BytesIO()
    img.save(output, format="JPEG", quality=91, optimize=True)
    output.seek(0)
    return output

def publish(image_buffer, caption):
    page_id = os.getenv("FACEBOOK_PAGE_ID")
    token = os.getenv("FACEBOOK_PAGE_ACCESS_TOKEN")
    if not page_id or not token:
        raise RuntimeError("Missing FACEBOOK_PAGE_ID or FACEBOOK_PAGE_ACCESS_TOKEN GitHub Secret.")
    url = f"https://graph.facebook.com/{GRAPH_VERSION}/{page_id}/photos"
    response = requests.post(
        url,
        data={"caption": caption, "access_token": token},
        files={"source": ("laugh-club-meme.jpg", image_buffer, "image/jpeg")},
        timeout=90,
    )
    data = response.json()
    if not response.ok or "error" in data:
        raise RuntimeError(f"Facebook publishing failed: {data.get('error', data)}")
    print(f"Published successfully. Photo ID: {data.get('id', 'unknown')}")
    if data.get("post_id"):
        print(f"Post ID: {data['post_id']}")

def main():
    print(f"Starting Laugh Club post at {datetime.now(timezone.utc).isoformat()}")
    joke = get_joke()
    print("Generated meme text:", json.dumps(joke, ensure_ascii=False))
    publish(make_image(joke), joke["caption"])

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise

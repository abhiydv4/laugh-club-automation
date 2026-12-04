import json
import os
import random
import re
import sys
from datetime import datetime, timezone
from io import BytesIO

import requests
from PIL import Image, ImageDraw, ImageFont, ImageOps

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
GEMINI_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
PIXABAY_URL = "https://pixabay.com/api/"
GRAPH_VERSION = os.getenv("META_GRAPH_VERSION", "v27.0")
SIZE = (1080, 1080)
TIMEOUT = 45


def get_meme_concept():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("Missing GEMINI_API_KEY GitHub Secret.")

    prompt = (
        "Create one original, clean, highly relatable photographic meme for a broad US audience. "
        "The scene must be easy to find as a real stock photograph on Pixabay. "
        "Use everyday situations: work, commuting, relationships, school, pets, money, "
        "sleep, food, or technology. Avoid politics, religion, sexual content, slurs, "
        "protected-class stereotypes, tragedies, copyrighted characters, and jokes about real people. "
        "Return ONLY JSON with exactly these string keys: text, caption, image_query. "
        "text: one funny, natural meme setup or punchline, 8-22 words, no hashtags. "
        "caption: one short engaging sentence with 1-2 relevant emojis. "
        "image_query: 2-5 concrete English search words describing the photograph needed; "
        "do not include meme text, names of celebrities, or copyrighted characters."
    )
    response = requests.post(
        GEMINI_URL,
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json={
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.95,
                "responseMimeType": "application/json",
            },
        },
        timeout=60,
    )
    response.raise_for_status()
    raw = response.json()["candidates"][0]["content"]["parts"][0]["text"]
    meme = json.loads(raw)
    for key in ("text", "caption", "image_query"):
        if not isinstance(meme.get(key), str) or not meme[key].strip():
            raise ValueError(f"Gemini response missing valid {key}")
    meme["text"] = meme["text"].strip()[:180]
    meme["caption"] = meme["caption"].strip()[:500]
    meme["image_query"] = meme["image_query"].strip()[:100]
    return meme


def get_photo(query):
    api_key = os.getenv("PIXABAY_API_KEY")
    if not api_key:
        raise RuntimeError(
            "Missing PIXABAY_API_KEY GitHub Secret. Add your Pixabay API key before running this workflow."
        )
    response = requests.get(
        PIXABAY_URL,
        params={
            "key": api_key,
            "q": query,
            "image_type": "photo",
            "orientation": "horizontal",
            "safesearch": "true",
            "per_page": 30,
            "min_width": 800,
        },
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    hits = response.json().get("hits", [])
    if not hits:
        raise RuntimeError(f"No suitable Pixabay photo found for query: {query}")
    # Prefer larger photos, but vary the result to avoid repeatedly using the first hit.
    hits.sort(key=lambda hit: hit.get("imageWidth", 0) * hit.get("imageHeight", 0), reverse=True)
    candidates = hits[: min(12, len(hits))]
    chosen = random.choice(candidates)
    image_url = chosen.get("largeImageURL") or chosen.get("webformatURL")
    if not image_url:
        raise RuntimeError("Pixabay returned a result without a usable photo URL.")
    photo_response = requests.get(image_url, timeout=TIMEOUT)
    photo_response.raise_for_status()
    photo = Image.open(BytesIO(photo_response.content)).convert("RGB")
    return photo


def load_font(size):
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
    ):
        if os.path.exists(path):
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def wrap_text(draw, text, font, max_width):
    words = re.sub(r"\\s+", " ", text).split()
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


def make_meme(photo, text):
    # Classic photo meme layout: clean white caption area above a real photograph.
    photo_area_height = 760
    photo = ImageOps.fit(photo, (1080, photo_area_height), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
    canvas = Image.new("RGB", SIZE, "white")
    canvas.paste(photo, (0, 320))
    draw = ImageDraw.Draw(canvas)

    max_width = 980
    max_height = 260
    font_size = 76
    while font_size >= 36:
        font = load_font(font_size)
        lines = wrap_text(draw, text, font, max_width)
        line_height = int(font_size * 1.18)
        if len(lines) <= 4 and len(lines) * line_height <= max_height:
            break
        font_size -= 4

    total_height = len(lines) * line_height
    y = max(18, (320 - total_height) // 2)
    for line in lines:
        bounds = draw.textbbox((0, 0), line, font=font)
        x = (1080 - (bounds[2] - bounds[0])) // 2
        draw.text((x, y), line, font=font, fill=(20, 20, 20))
        y += line_height

    output = BytesIO()
    canvas.save(output, format="JPEG", quality=92, optimize=True)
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
        files={"source": ("laugh-club-photo-meme.jpg", image_buffer, "image/jpeg")},
        timeout=90,
    )
    data = response.json()
    if not response.ok or "error" in data:
        raise RuntimeError(f"Facebook publishing failed: {data.get('error', data)}")
    print(f"Published successfully. Photo ID: {data.get('id', 'unknown')}")
    if data.get("post_id"):
        print(f"Post ID: {data['post_id']}")


def main():
    print(f"Starting Laugh Club photo meme at {datetime.now(timezone.utc).isoformat()}")
    meme = get_meme_concept()
    print("Generated meme concept:", json.dumps(meme, ensure_ascii=False))
    photo = get_photo(meme["image_query"])
    publish(make_meme(photo, meme["text"]), meme["caption"])


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise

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

    # Include both classic single-photo memes and two-panel dialogue/reaction memes.
    requested_format = random.choices(["single", "two_panel"], weights=[55, 45])[0]
    prompt = (
        "Create one original, clean, genuinely funny photographic meme for a broad US audience. "
        "The required format is " + requested_format + ". "
        "For two_panel, write a short two-beat exchange: panel 1 is the setup or first line, "
        "panel 2 is the punchline or reaction. The two photographs should plausibly show the "
        "same kind of everyday situation, but do not require the same identifiable person. "
        "For single, write one concise relatable joke for one photo. "
        "Use everyday situations: work, commuting, relationships, school, pets, money, "
        "sleep, food, technology, family, or social awkwardness. Aim for the dry, relatable "
        "reaction humour of classic two-panel sitcom-style memes, but do not use TV/movie "
        "characters, celebrities, screenshots, logos, or copyrighted scenes. "
        "Avoid politics, religion, sexual content, slurs, stereotypes, tragedies, and jokes "
        "targeting real people. "
        "Return ONLY valid JSON with exactly these string keys: format, text, caption, "
        "panel1_text, panel2_text, image_query1, image_query2. "
        "format must be exactly '" + requested_format + "'. "
        "text: for single only, one funny setup/punchline of 8-22 words; for two_panel leave empty. "
        "panel1_text and panel2_text: for two_panel, each a short natural line (2-12 words); "
        "for single leave both empty. "
        "caption: one short engaging Facebook sentence with 1-2 relevant emojis. "
        "image_query1 and image_query2: 2-5 concrete English words each describing real stock "
        "photographs, no meme text, no celebrity names, no copyrighted characters. "
        "For single, image_query2 may be empty."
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
    expected = ["format", "text", "caption", "panel1_text", "panel2_text", "image_query1", "image_query2"]
    for key in expected:
        if not isinstance(meme.get(key), str):
            raise ValueError(f"Gemini response missing valid {key}")
        meme[key] = meme[key].strip()
    if meme["format"] != requested_format:
        raise ValueError("Gemini returned a meme format different from the requested format.")
    if not meme["caption"] or (requested_format == "single" and (not meme["text"] or not meme["image_query1"])):
        raise ValueError("Gemini returned an incomplete single-photo meme.")
    if requested_format == "two_panel" and not all(meme[k] for k in ("panel1_text", "panel2_text", "image_query1", "image_query2")):
        raise ValueError("Gemini returned an incomplete two-panel meme.")
    for key, limit in (("text", 180), ("caption", 500), ("panel1_text", 90), ("panel2_text", 90), ("image_query1", 100), ("image_query2", 100)):
        meme[key] = meme[key][:limit]
    return meme


def get_photo(query):
    api_key = os.getenv("PIXABAY_API_KEY")
    if not api_key:
        raise RuntimeError("Missing PIXABAY_API_KEY GitHub Secret.")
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
    hits.sort(key=lambda hit: hit.get("imageWidth", 0) * hit.get("imageHeight", 0), reverse=True)
    chosen = random.choice(hits[: min(12, len(hits))])
    image_url = chosen.get("largeImageURL") or chosen.get("webformatURL")
    if not image_url:
        raise RuntimeError("Pixabay returned a result without a usable photo URL.")
    photo_response = requests.get(image_url, timeout=TIMEOUT)
    photo_response.raise_for_status()
    return Image.open(BytesIO(photo_response.content)).convert("RGB")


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


def draw_centered_text(draw, text, area_top, area_height, fill, max_font=70, max_lines=3):
    max_width = 980
    font_size = max_font
    while font_size >= 30:
        font = load_font(font_size)
        lines = wrap_text(draw, text, font, max_width)
        line_height = int(font_size * 1.2)
        if len(lines) <= max_lines and len(lines) * line_height <= area_height - 24:
            break
        font_size -= 3
    total_height = len(lines) * line_height
    y = area_top + (area_height - total_height) // 2
    for line in lines:
        bounds = draw.textbbox((0, 0), line, font=font)
        x = (1080 - (bounds[2] - bounds[0])) // 2
        draw.text((x, y), line, font=font, fill=fill, stroke_width=1, stroke_fill=(0, 0, 0) if fill == "white" else None)
        y += line_height


def make_single_meme(photo, text):
    photo_height = 760
    photo = ImageOps.fit(photo, (1080, photo_height), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
    canvas = Image.new("RGB", SIZE, "white")
    canvas.paste(photo, (0, 320))
    draw_centered_text(ImageDraw.Draw(canvas), text, 0, 320, (20, 20, 20), max_font=76, max_lines=4)
    return image_to_buffer(canvas)


def make_two_panel_meme(photo1, photo2, line1, line2):
    # Two stacked photographic panels with compact, high-contrast dialogue captions.
    canvas = Image.new("RGB", SIZE, "black")
    draw = ImageDraw.Draw(canvas)
    panel_height = 534
    caption_height = 112
    for index, (photo, line) in enumerate(((photo1, line1), (photo2, line2))):
        top = index * 540
        fitted = ImageOps.fit(photo, (1080, panel_height - caption_height), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
        canvas.paste(fitted, (0, top))
        draw.rectangle((0, top + panel_height - caption_height, 1080, top + panel_height), fill=(18, 18, 18))
        draw_centered_text(draw, line, top + panel_height - caption_height, caption_height, "white", max_font=48, max_lines=2)
    return image_to_buffer(canvas)


def image_to_buffer(canvas):
    output = BytesIO()
    canvas.save(output, format="JPEG", quality=92, optimize=True)
    output.seek(0)
    return output


def validate_page_token():
    """Fail before spending API calls if the saved Facebook Page token is expired or invalid."""
    page_id = os.getenv("FACEBOOK_PAGE_ID")
    token = os.getenv("FACEBOOK_PAGE_ACCESS_TOKEN")
    if not page_id or not token:
        raise RuntimeError("Missing FACEBOOK_PAGE_ID or FACEBOOK_PAGE_ACCESS_TOKEN GitHub Secret.")
    response = requests.get(
        f"https://graph.facebook.com/{GRAPH_VERSION}/me",
        params={"fields": "id,name", "access_token": token},
        timeout=TIMEOUT,
    )
    data = response.json()
    if not response.ok or "error" in data:
        error = data.get("error", {})
        if error.get("code") == 190 or error.get("error_subcode") == 463:
            raise RuntimeError(
                "Facebook Page access token has expired or is invalid. "
                "Generate a fresh Page Access Token from Graph API Explorer using "
                "a valid User Access Token, then update FACEBOOK_PAGE_ACCESS_TOKEN "
                "in GitHub Settings > Secrets and variables > Actions."
            )
        raise RuntimeError(f"Facebook token validation failed: {error or data}")
    if str(data.get("id")) != str(page_id):
        raise RuntimeError(
            "FACEBOOK_PAGE_ACCESS_TOKEN belongs to a different Facebook Page. "
            "Get the Page token for Laugh Club and update the GitHub secret."
        )
    print(f"Facebook Page token valid for: {data.get('name', 'configured Page')}")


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
    print(f"Starting Laugh Club meme at {datetime.now(timezone.utc).isoformat()}")
    validate_page_token()
    meme = get_meme_concept()
    print("Generated meme concept:", json.dumps(meme, ensure_ascii=False))
    if meme["format"] == "two_panel":
        photo1 = get_photo(meme["image_query1"])
        photo2 = get_photo(meme["image_query2"])
        image_buffer = make_two_panel_meme(photo1, photo2, meme["panel1_text"], meme["panel2_text"])
    else:
        photo = get_photo(meme["image_query1"])
        image_buffer = make_single_meme(photo, meme["text"])
    publish(image_buffer, meme["caption"])


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise

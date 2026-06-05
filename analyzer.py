import base64
import imghdr
import json
import logging

from openai import OpenAI

from config import AVALAI_API_KEY, AVALAI_BASE_URL, AVALAI_MODEL

logger = logging.getLogger(__name__)

client = OpenAI(api_key=AVALAI_API_KEY, base_url=AVALAI_BASE_URL)

_EXTRACTION_PROMPT = """Analyze the provided smart scale screenshot and extract all visible metrics.
Return ONLY a JSON object with the exact keys below. If a value is not found, return null.
Ignore small delta (up/down arrow) numbers and only return the large main numbers.

Required JSON structure:
{
  "datetime": {"date": "YYYY-MM-DD", "time": "HH:MM"},
  "weight_kg": 0.0,
  "body_score": 0,
  "bmi": 0.0,
  "body_fat_percentage": 0.0,
  "body_water_mass_kg": 0.0,
  "fat_mass_kg": 0.0,
  "bone_mineral_content_kg": 0.0,
  "protein_mass_kg": 0.0,
  "muscle_mass_kg": 0.0,
  "muscle_percentage": 0.0,
  "body_water_percent": 0.0,
  "protein_percentage": 0.0,
  "bone_mineral_percentage": 0.0,
  "skeletal_muscle_mass_kg": 0.0,
  "visceral_fat_rating": 0,
  "basal_metabolic_rate_kcal": 0,
  "waist_to_hip_ratio": 0.0,
  "body_age_years": 0,
  "fat_free_body_weight_kg": 0.0,
  "heart_rate_bpm": 0
}"""

_MEDIA_TYPE_MAP = {
    "png": "image/png",
    "jpeg": "image/jpeg",
    "jpg": "image/jpeg",
    "gif": "image/gif",
    "webp": "image/webp",
}


def _detect_media_type(image_bytes: bytes) -> str:
    kind = imghdr.what(None, h=image_bytes)
    media_type = _MEDIA_TYPE_MAP.get(kind, "image/jpeg")
    logger.debug("Detected media type: %s (raw kind: %s)", media_type, kind)
    return media_type


def analyze_image(image_bytes: bytes) -> dict | None:
    media_type = _detect_media_type(image_bytes)
    b64 = base64.standard_b64encode(image_bytes).decode()

    logger.info("Sending image to Avalai — size: %d bytes, type: %s", len(image_bytes), media_type)

    response = client.chat.completions.create(
        model=AVALAI_MODEL,
        messages=[{
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": f"data:{media_type};base64,{b64}"}},
                {"type": "text", "text": _EXTRACTION_PROMPT},
            ],
        }],
        max_tokens=1024,
    )

    if not response.choices:
        logger.warning("Avalai returned empty choices — response: %s", response)
        return None

    raw = response.choices[0].message.content or ""
    if not raw.strip():
        logger.warning("Avalai returned empty content")
        return None

    logger.debug("Raw Avalai response: %s", raw)

    clean = (
        raw.strip()
        .removeprefix("```json")
        .removeprefix("```")
        .removesuffix("```")
        .strip()
    )

    try:
        result = json.loads(clean)
        logger.info("Successfully parsed scale data — weight_kg: %s", result.get("weight_kg"))
        return result
    except json.JSONDecodeError:
        logger.warning("Failed to parse JSON from Avalai response: %s", raw)
        return None

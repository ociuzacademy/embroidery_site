import json
import logging

from PIL import Image
from google import genai
from google.genai import types
from django.conf import settings

logger = logging.getLogger(__name__)

MODEL = "gemini-3.8-flash"

_client = None


def get_client():
    """Create the Gemini client lazily so a missing key doesn't break Django startup."""
    global _client
    if _client is None:
        if not settings.GOOGLE_API_KEY:
            raise RuntimeError("GOOGLE_API_KEY is not configured.")
        _client = genai.Client(api_key=settings.GOOGLE_API_KEY)
    return _client


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def _clean_json_text(text):
    """Strip markdown code fences that the model sometimes wraps around JSON."""
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        if text.rstrip().endswith("```"):
            text = text.rstrip()[:-3]
    return text.strip()


def _load_image(image_path, max_side=1536):
    """Open, convert to RGB and downscale large photos (faster + cheaper API calls)."""
    with Image.open(image_path) as img:
        image = img.convert("RGB")
    image.thumbnail((max_side, max_side))
    return image


def _normalize(data, defaults):
    """Make sure every expected key exists and list fields really are lists."""
    result = dict(defaults)
    if isinstance(data, dict):
        for key, default in defaults.items():
            value = data.get(key, default)
            if isinstance(default, list) and not isinstance(value, list):
                value = [value] if value else []
            result[key] = value
    return result


def _generate_json(prompt, image_path):
    """
    Send prompt + image to Gemini.
    Returns (parsed_dict_or_None, raw_text, error_message_or_None).
    """
    try:
        image = _load_image(image_path)
        response = get_client().models.generate_content(
            model=MODEL,
            contents=[prompt, image],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.4,
            ),
        )
    except Exception as exc:  # network / quota / key problems
        logger.exception("Gemini request failed")
        return None, "", f"AI service is unavailable right now. Please try again. ({exc.__class__.__name__})"

    text = _clean_json_text(response.text)
    try:
        return json.loads(text), text, None
    except json.JSONDecodeError:
        logger.warning("Gemini returned non-JSON: %s", text[:500])
        return None, text, None


# --------------------------------------------------------------------------- #
# Pattern recognition
# --------------------------------------------------------------------------- #

PATTERN_DEFAULTS = {
    "is_embroidery": True,
    "confidence": "",
    "style": "Unknown",
    "origin": "",
    "stitch_type": [],
    "identified_stitches": [],      # [{"name": "", "where_used": ""}]
    "fabric": "",
    "dominant_colors": [],          # [{"name": "", "hex": "#RRGGBB"}]
    "difficulty": "",
    "pattern_description": "",
    "motifs": [],
    "materials": [],
    "recommended_products": [],
    "tutorial_keywords": [],
    "search_keywords": [],
    "care_tips": [],
    "error": None,
}

PATTERN_PROMPT = """
You are an expert in textile arts and hand/machine embroidery.

Carefully examine the image and identify the embroidery pattern.
If the image does NOT show embroidery, set "is_embroidery" to false and
explain what you see in "pattern_description".

Return ONLY valid JSON with exactly these keys:

{
  "is_embroidery": true,
  "confidence": "High | Medium | Low",
  "style": "name of the embroidery style (e.g. Kantha, Chikankari, Crewel, Cross-stitch, Zardozi, Sashiko)",
  "origin": "region / culture the style comes from",
  "stitch_type": ["short stitch names"],
  "identified_stitches": [{"name": "stitch name", "where_used": "which part of the design uses it"}],
  "fabric": "likely base fabric",
  "dominant_colors": [{"name": "color name", "hex": "#RRGGBB"}],
  "difficulty": "Beginner | Intermediate | Advanced",
  "pattern_description": "2-4 sentence description of the design and its layout",
  "motifs": ["flowers, paisley, geometric, ..."],
  "materials": ["thread, needle, hoop, etc. needed to recreate it"],
  "recommended_products": ["products a buyer might want"],
  "tutorial_keywords": ["search phrases for learning this design"],
  "search_keywords": ["5-10 single lowercase words useful for searching a shop, e.g. kantha, floral, silk, cushion"],
  "care_tips": ["how to wash / store this kind of embroidery"]
}
"""


def analyze_embroidery(image_path):
    data, text, error = _generate_json(PATTERN_PROMPT, image_path)

    if error:
        return _normalize({"error": error}, PATTERN_DEFAULTS)

    if data is None:
        return _normalize({"pattern_description": text}, PATTERN_DEFAULTS)

    return _normalize(data, PATTERN_DEFAULTS)


# --------------------------------------------------------------------------- #
# Tutor (learning)
# --------------------------------------------------------------------------- #

TUTOR_DEFAULTS = {
    "is_embroidery": True,
    "stitch_name": "Unknown",
    "other_stitches": [],
    "difficulty": "",
    "estimated_time": "",
    "materials": [],
    "needle_type": "",
    "thread_type": "",
    "fabric": "",
    "preparation": [],
    "steps": [],                    # [{"title": "", "detail": ""}]
    "tips": [],
    "common_mistakes": [],          # [{"mistake": "", "fix": ""}]
    "practice_exercise": "",
    "next_skills": [],
    "search_keywords": [],
    "error": None,
}

TUTOR_PROMPT = """
You are a patient, friendly embroidery instructor teaching a beginner.

Look at the embroidery in the image and teach the student how to recreate it.
If the image does NOT show embroidery, set "is_embroidery" to false.

Return ONLY valid JSON with exactly these keys:

{
  "is_embroidery": true,
  "stitch_name": "main stitch used",
  "other_stitches": ["other stitches visible in the design"],
  "difficulty": "Beginner | Intermediate | Advanced",
  "estimated_time": "e.g. 3-4 hours",
  "materials": ["everything needed"],
  "needle_type": "needle type and size",
  "thread_type": "thread type, strands to use",
  "fabric": "recommended fabric",
  "preparation": ["steps before stitching: washing fabric, transferring the design, hooping"],
  "steps": [{"title": "short step title", "detail": "clear 1-3 sentence instruction"}],
  "tips": ["practical tips"],
  "common_mistakes": [{"mistake": "what goes wrong", "fix": "how to avoid or fix it"}],
  "practice_exercise": "a small exercise to practise the main stitch before the full design",
  "next_skills": ["stitches/techniques to learn next"],
  "search_keywords": ["5-10 single lowercase words useful for finding tutorial videos"]
}

Give 6-12 steps, in order.
"""


def embroidery_tutor(image_path):
    data, text, error = _generate_json(TUTOR_PROMPT, image_path)

    if error:
        return _normalize({"error": error}, TUTOR_DEFAULTS)

    if data is None:
        return _normalize(
            {"steps": [{"title": "AI response", "detail": text}] if text else []},
            TUTOR_DEFAULTS,
        )

    return _normalize(data, TUTOR_DEFAULTS)

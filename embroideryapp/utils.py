import json
from PIL import Image
import google.generativeai as genai
from django.conf import settings

genai.configure(api_key=settings.GOOGLE_API_KEY)

model = genai.GenerativeModel("gemini-2.5-flash")


def analyze_embroidery(image_path):

    image = Image.open(image_path)

    prompt = """
Analyze this embroidery image.

Respond ONLY with valid JSON.

{
"style":"",
"stitch_type":[],
"fabric":"",
"dominant_colors":[],
"difficulty":"",
"pattern_description":"",
"materials":[],
"recommended_products":[],
"tutorial_keywords":[]
}
"""

    response = model.generate_content([prompt, image])

    text = response.text.strip()

    print(text)   # Debug

    if text.startswith("```json"):
        text = text.replace("```json", "").replace("```", "").strip()
    elif text.startswith("```"):
        text = text.replace("```", "").strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {
            "style": "Unknown",
            "stitch_type": [],
            "fabric": "",
            "dominant_colors": [],
            "difficulty": "",
            "pattern_description": text,
            "materials": [],
            "recommended_products": [],
            "tutorial_keywords": []
        }


def embroidery_tutor(image_path):

    image = Image.open(image_path)

    prompt = """
You are an embroidery instructor.

Analyze the embroidery image.

Return ONLY valid JSON.

{
    "stitch_name":"",
    "difficulty":"",
    "estimated_time":"",
    "materials":[],
    "needle_type":"",
    "thread_type":"",
    "fabric":"",
    "steps":[],
    "tips":[],
    "common_mistakes":[]
}
"""

    response = model.generate_content([prompt, image])

    text = response.text.strip()

    if text.startswith("```json"):
        text = text.replace("```json", "").replace("```", "").strip()

    return json.loads(text)
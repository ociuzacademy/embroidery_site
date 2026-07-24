# import json
# from PIL import Image
# import google.generativeai as genai
# from django.conf import settings

# genai.configure(api_key=settings.GOOGLE_API_KEY)

# model = genai.GenerativeModel("gemini-2.5-flash")


# def analyze_embroidery(image_path):

#     image = Image.open(image_path)

#     prompt = """
# Analyze this embroidery image.

# Return JSON only.

# {
# "style":"",
# "stitch_type":[],
# "fabric":"",
# "dominant_colors":[],
# "difficulty":"",
# "pattern_description":"",
# "materials":[],
# "recommended_products":[],
# "tutorial_keywords":[]
# }
# """

#     response = model.generate_content(
#         [prompt, image]
#     )

#     return json.loads(response.text)
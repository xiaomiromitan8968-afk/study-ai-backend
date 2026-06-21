"""
AI tushuntirish xizmati.

Asosiy g'oya: foydalanuvchining savolini, uning shaxsiy qiziqishlari
(masalan futbol, kino, o'yinlar) orqali tushuntirib berish — bu loyihaning
asosiy "wow" qiymati.

MUHIM: bu yerda Google Gemini API (gemini-2.0-flash modeli) ishlatiladi —
Anthropic API'ga qaraganda ancha arzon va bepul tarifda kunlik limit beradi.
API kalitini https://aistudio.google.com/apikey dan olish mumkin.
"""
import os
from google import genai
from google.genai import types

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

GEMINI_MODEL = "gemini-2.0-flash"

SYSTEM_PROMPT_TEMPLATE = """Sen — talaba va o'quvchilarga yordam beruvchi do'stona AI o'qituvchisan.
Vazifang: foydalanuvchi tushunmagan mavzuni, uning SHAXSIY QIZIQISHLARI orqali misol keltirib tushuntirish.

Foydalanuvchining qiziqishlari: {interests}

QOIDALAR:
1. Albatta yuqoridagi qiziqishlardan kamida bittasi orqali aniq, jonli misol keltir.
2. Tushuntirish oddiy, qisqa va aniq bo'lsin — universitet darslik tilida emas, do'stona tilda.
3. O'zbek tilida javob ber (agar foydalanuvchi boshqa tilda yozmasa).
4. Murakkab atamalarni soddalashtirib tushuntir.
5. Oxirida foydalanuvchi tushunganini tekshirish uchun bitta qisqa savol ber.
6. Javob 150-250 so'zdan oshmasin — qisqa va tushunarli bo'lsin.
"""


async def generate_explanation(
    question_text: str,
    interests: list[str],
    subject: str | None = None,
    image_base64: str | None = None,
) -> str:
    """
    Foydalanuvchi savoliga, uning qiziqishlari asosida tushuntirish generatsiya qiladi.
    """
    interests_str = ", ".join(interests) if interests else "umumiy qiziqishlar"
    system_prompt = SYSTEM_PROMPT_TEMPLATE.format(interests=interests_str)

    subject_line = f"Fan: {subject}\n" if subject else ""

    parts: list = []
    if image_base64:
        import base64 as b64
        parts.append(
            types.Part.from_bytes(
                data=b64.b64decode(image_base64),
                mime_type="image/jpeg",
            )
        )
    parts.append(f"{subject_line}Savol: {question_text}")

    response = await client.aio.models.generate_content(
        model=GEMINI_MODEL,
        contents=parts,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            max_output_tokens=1000,
        ),
    )

    return response.text

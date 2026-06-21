"""
AI tushuntirish xizmati.

Asosiy g'oya: foydalanuvchining savolini, uning shaxsiy qiziqishlari
(masalan futbol, kino, o'yinlar) orqali tushuntirib berish — bu loyihaning
asosiy "wow" qiymati.

MUHIM: bu yerda Groq API ishlatiladi — to'liq bepul, kredit karta talab
qilmaydi va juda tezkor (LPU chip asosida). API kalitini
https://console.groq.com dan olish mumkin.
"""
import os
from groq import AsyncGroq

client = AsyncGroq(api_key=os.getenv("GROQ_API_KEY"))

# Matn uchun model (tezkor va sifatli)
GROQ_TEXT_MODEL = "llama-3.3-70b-versatile"
# Rasm (vision) uchun model — Llama 4 Scout, rasm + matnni birga qabul qiladi
GROQ_VISION_MODEL = "meta-llama/llama-4-scout-17b-16e-instruct"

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
    user_text = f"{subject_line}Savol: {question_text}"

    if image_base64:
        # Rasm bo'lsa — vision modeliga, OpenAI-uslubidagi image_url formatida yuboriladi
        user_content = [
            {"type": "text", "text": user_text},
            {
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"},
            },
        ]
        model = GROQ_VISION_MODEL
    else:
        user_content = user_text
        model = GROQ_TEXT_MODEL

    response = await client.chat.completions.create(
        model=model,
        max_tokens=1000,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
    )

    return response.choices[0].message.content

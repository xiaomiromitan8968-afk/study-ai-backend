"""
AI tushuntirish xizmati.

Asosiy g'oya: foydalanuvchining savolini, uning shaxsiy qiziqishlari
(masalan futbol, kino, o'yinlar) orqali tushuntirib berish — bu loyihaning
asosiy "wow" qiymati.
"""
import os
from anthropic import AsyncAnthropic

client = AsyncAnthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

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
    user_content: list[dict] = []

    if image_base64:
        user_content.append({
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": "image/jpeg",
                "data": image_base64,
            },
        })

    user_content.append({
        "type": "text",
        "text": f"{subject_line}Savol: {question_text}",
    })

    response = await client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1000,
        system=system_prompt,
        messages=[{"role": "user", "content": user_content}],
    )

    # Javobdagi barcha matn bloklarini birlashtiramiz
    return "".join(block.text for block in response.content if block.type == "text")

"""
Savol so'rash huquqi va balansni boshqarish mantig'i.

Qoidalar (foydalanuvchi belgilagan):
- Har kuni 2 ta bepul savol
- 3-savoldan boshlab har biri 1000 so'm, balansdan yechiladi
- Kunlik limit har kuni soat 00:00da (mahalliy vaqt) qayta tiklanadi
"""
from datetime import date
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import User

DAILY_FREE_QUESTIONS = 2
PRICE_PER_QUESTION = Decimal("1000")


def reset_daily_limit_if_needed(user: User) -> None:
    """Agar yangi kun boshlangan bo'lsa, bepul savollar sonini qayta tiklaydi."""
    today = date.today()
    if user.last_reset_date < today:
        user.free_questions_today = DAILY_FREE_QUESTIONS
        user.last_reset_date = today


async def charge_for_question(db: AsyncSession, user: User) -> Decimal:
    """
    Savol so'rash uchun to'lov hisoblaydi:
    - Agar bepul savol qolgan bo'lsa -> bepul, sonini kamaytiradi
    - Aks holda -> balansdan yechadi, agar yetarli bo'lmasa xato qaytaradi

    Qaytaradi: shu savol uchun to'langan summa (0 yoki PRICE_PER_QUESTION)
    """
    reset_daily_limit_if_needed(user)

    if user.free_questions_today > 0:
        user.free_questions_today -= 1
        await db.flush()
        return Decimal("0")

    if user.balance < PRICE_PER_QUESTION:
        raise HTTPException(
            status_code=402,
            detail="Balansingiz yetarli emas. Iltimos, hisobingizni to'ldiring."
        )

    user.balance -= PRICE_PER_QUESTION
    await db.flush()
    return PRICE_PER_QUESTION

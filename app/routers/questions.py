"""
Savol berish: matn, rasm yoki ovoz orqali. AI orqali foydalanuvchi
qiziqishlariga moslashtirilgan javob qaytaradi, balansdan/bepul limitdan yechadi.
"""
import base64
import uuid
import os

from fastapi import APIRouter, Depends, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models.models import User, Interest, Question
from app.schemas.schemas import AskQuestionResponse
from app.services.telegram_auth import get_current_user_data
from app.services.billing_service import charge_for_question
from app.services.ai_service import generate_explanation
from app.routers.profile import get_or_create_user

router = APIRouter(prefix="/api/questions", tags=["questions"])

STORAGE_DIR = os.getenv("STORAGE_DIR", "storage")


@router.post("/ask", response_model=AskQuestionResponse)
async def ask_question(
    subject: str | None = Form(None),
    question_text: str | None = Form(None),
    image: UploadFile | None = File(None),
    db: AsyncSession = Depends(get_db),
    tg_user: dict = Depends(get_current_user_data),
):
    """
    Foydalanuvchi savol beradi (matn va/yoki rasm bilan).
    1. Foydalanuvchi balansi/limiti tekshiriladi va pul yechiladi
    2. Uning qiziqishlari olinadi
    3. AI orqali shaxsiylashtirilgan tushuntirish generatsiya qilinadi
    4. Natija saqlanadi va qaytariladi
    """
    user = await get_or_create_user(db, tg_user)

    # Avval to'lovni hisoblaymiz (agar balans yetarli bo'lmasa, bu yerda xato chiqadi
    # va AI chaqirilmaydi — behuda pul sarflanmasligi uchun)
    price_paid = await charge_for_question(db, user)

    interests_result = await db.execute(
        select(Interest.interest_name).where(Interest.user_id == user.telegram_id)
    )
    interests = [row[0] for row in interests_result.all()]

    image_base64 = None
    image_url = None
    if image is not None:
        contents = await image.read()
        image_base64 = base64.b64encode(contents).decode()

        filename = f"{uuid.uuid4()}.jpg"
        filepath = os.path.join(STORAGE_DIR, "images", filename)
        with open(filepath, "wb") as f:
            f.write(contents)
        image_url = f"/storage/images/{filename}"

    answer = await generate_explanation(
        question_text=question_text or "Rasmdagi masalani tushuntir",
        interests=interests,
        subject=subject,
        image_base64=image_base64,
    )

    question = Question(
        user_id=user.telegram_id,
        subject=subject,
        question_text=question_text,
        image_url=image_url,
        ai_answer=answer,
        price_paid=price_paid,
    )
    db.add(question)
    await db.commit()
    await db.refresh(user)

    return AskQuestionResponse(
        answer=answer,
        price_paid=price_paid,
        remaining_free_questions=user.free_questions_today,
        new_balance=user.balance,
    )

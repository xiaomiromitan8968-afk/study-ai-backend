"""
Foydalanuvchi profili: ro'yxatdan o'tish (avtomatik), qiziqishlar, til, avatar.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models.models import User, Interest
from app.schemas.schemas import UserProfile, UpdateInterestsRequest, UpdateLanguageRequest
from app.services.telegram_auth import get_current_user_data
from app.services.billing_service import reset_daily_limit_if_needed

router = APIRouter(prefix="/api/profile", tags=["profile"])


async def get_or_create_user(db: AsyncSession, tg_user: dict) -> User:
    """
    Foydalanuvchini bazadan topadi, agar yo'q bo'lsa — birinchi marta
    kirgani uchun avtomatik yaratadi (alohida "ro'yxatdan o'tish" shart emas).
    """
    result = await db.execute(
        select(User)
        .where(User.telegram_id == tg_user["id"])
    )
    user = result.scalar_one_or_none()

    if user is None:
        user = User(
            telegram_id=tg_user["id"],
            full_name=f"{tg_user.get('first_name', '')} {tg_user.get('last_name', '')}".strip(),
            username=tg_user.get("username"),
            language=tg_user.get("language_code", "uz") if tg_user.get("language_code") in ("uz", "ru", "en") else "uz",
        )
        db.add(user)
        await db.flush()
    else:
        reset_daily_limit_if_needed(user)

    return user


@router.get("/me", response_model=UserProfile)
async def get_my_profile(
    db: AsyncSession = Depends(get_db),
    tg_user: dict = Depends(get_current_user_data),
):
    """
    Joriy foydalanuvchi profilini qaytaradi. Birinchi chaqiriqda
    foydalanuvchi avtomatik yaratiladi — bu "ro'yxatdan o'tish" o'rnini bosadi.
    """
    user = await get_or_create_user(db, tg_user)

    interests_result = await db.execute(
        select(Interest.interest_name).where(Interest.user_id == user.telegram_id)
    )
    interests = [row[0] for row in interests_result.all()]

    await db.commit()

    # MUHIM: model_validate(user) o'rniga qo'lda yasaymiz — chunki User modelidagi
    # "interests" relationship maydoniga avtomatik kirish (lazy-load) async
    # kontekstda xato beradi (MissingGreenlet). Shu sababli faqat User'ning oddiy
    # ustunlarini qo'lda o'qib, "interests"ni alohida so'ralgan ro'yxat bilan to'ldiramiz.
    return UserProfile(
        telegram_id=user.telegram_id,
        full_name=user.full_name,
        username=user.username,
        language=user.language,
        avatar_url=user.avatar_url,
        balance=user.balance,
        free_questions_today=user.free_questions_today,
        interests=interests,
    )


@router.put("/interests", response_model=UserProfile)
async def update_interests(
    body: UpdateInterestsRequest,
    db: AsyncSession = Depends(get_db),
    tg_user: dict = Depends(get_current_user_data),
):
    """
    Foydalanuvchi qiziqishlarini yangilaydi. Eski qiziqishlar o'chirilib,
    yangilari yoziladi — bu orqali interfeys va AI tushuntirishlari
    yangi qiziqishlarga moslashadi.
    """
    user = await get_or_create_user(db, tg_user)

    # Eski qiziqishlarni o'chiramiz
    old_interests = await db.execute(select(Interest).where(Interest.user_id == user.telegram_id))
    for interest in old_interests.scalars().all():
        await db.delete(interest)

    # Yangilarini qo'shamiz
    for name in body.interests:
        db.add(Interest(user_id=user.telegram_id, interest_name=name))

    await db.commit()

    return UserProfile(
        telegram_id=user.telegram_id,
        full_name=user.full_name,
        username=user.username,
        language=user.language,
        avatar_url=user.avatar_url,
        balance=user.balance,
        free_questions_today=user.free_questions_today,
        interests=body.interests,
    )


@router.put("/language", response_model=UserProfile)
async def update_language(
    body: UpdateLanguageRequest,
    db: AsyncSession = Depends(get_db),
    tg_user: dict = Depends(get_current_user_data),
):
    """Ilova tilini o'zgartiradi (uz / ru / en)."""
    user = await get_or_create_user(db, tg_user)
    user.language = body.language
    await db.commit()

    interests_result = await db.execute(
        select(Interest.interest_name).where(Interest.user_id == user.telegram_id)
    )
    interests = [row[0] for row in interests_result.all()]

    return UserProfile(
        telegram_id=user.telegram_id,
        full_name=user.full_name,
        username=user.username,
        language=user.language,
        avatar_url=user.avatar_url,
        balance=user.balance,
        free_questions_today=user.free_questions_today,
        interests=interests,
    )

"""
Admin panel API.

Bo'limlar:
1. POST /api/admin/login           -> login/parol bilan kirish, JWT token oladi
2. GET  /api/admin/users           -> barcha foydalanuvchilar ro'yxati (qidirish bilan)
3. GET  /api/admin/users/{id}      -> bitta foydalanuvchining to'liq profili
4. GET  /api/admin/users/{id}/transactions -> shu foydalanuvchining BARCHA to'lovlari
                                               (pending + approved + rejected)
5. GET  /api/admin/users/{id}/questions    -> shu foydalanuvchining savollar tarixi
6. GET  /api/admin/transactions/pending    -> hammasi bo'yicha kutilayotgan to'lovlar
7. POST /api/admin/transactions/{id}/approve -> to'lovni tasdiqlash
8. POST /api/admin/transactions/{id}/reject  -> to'lovni rad etish
9. GET  /api/admin/stats           -> bosh sahifa uchun umumiy statistika
"""
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_
from pydantic import BaseModel, ConfigDict

from app.database import get_db
from app.models.models import Transaction, User, Question, Interest
from app.services.admin_auth import verify_admin_token, verify_login, create_admin_token
from app.services.bot_notify import notify_user_topup_approved, notify_user_topup_rejected

# --- Login uchun alohida router (token talab qilmaydi) ---
public_router = APIRouter(prefix="/api/admin", tags=["admin-auth"])

# --- Qolgan hamma narsa uchun himoyalangan router ---
router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(verify_admin_token)])


# ============================================================
# LOGIN
# ============================================================
class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


@public_router.post("/login", response_model=LoginResponse)
async def admin_login(body: LoginRequest):
    if not verify_login(body.username, body.password):
        raise HTTPException(status_code=401, detail="Login yoki parol noto'g'ri")
    return LoginResponse(access_token=create_admin_token())


# ============================================================
# FOYDALANUVCHILAR RO'YXATI
# ============================================================
class UserListItemOut(BaseModel):
    telegram_id: int
    full_name: str
    username: str | None
    avatar_url: str | None
    balance: Decimal
    pending_count: int
    approved_count: int
    rejected_count: int
    questions_count: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


@router.get("/users", response_model=list[UserListItemOut])
async def list_users(
    search: str | None = Query(None, description="Ism yoki username bo'yicha qidirish"),
    db: AsyncSession = Depends(get_db),
):
    """
    Barcha foydalanuvchilar ro'yxati, har biri uchun qisqa statistika bilan
    (admin panelning asosiy ro'yxat sahifasi uchun).
    """
    query = select(User)
    if search:
        like = f"%{search}%"
        query = query.where(or_(User.full_name.ilike(like), User.username.ilike(like)))
    query = query.order_by(User.created_at.desc())

    result = await db.execute(query)
    users = result.scalars().all()

    output = []
    for u in users:
        tx_result = await db.execute(
            select(Transaction.status, func.count(Transaction.id))
            .where(Transaction.user_id == u.telegram_id)
            .group_by(Transaction.status)
        )
        counts = {status: count for status, count in tx_result.all()}

        q_result = await db.execute(
            select(func.count(Question.id)).where(Question.user_id == u.telegram_id)
        )
        questions_count = q_result.scalar_one()

        output.append(UserListItemOut(
            telegram_id=u.telegram_id,
            full_name=u.full_name,
            username=u.username,
            avatar_url=u.avatar_url,
            balance=u.balance,
            pending_count=counts.get("pending", 0),
            approved_count=counts.get("approved", 0),
            rejected_count=counts.get("rejected", 0),
            questions_count=questions_count,
            created_at=u.created_at,
        ))

    return output


# ============================================================
# BITTA FOYDALANUVCHI TAFSILOTLARI
# ============================================================
class UserDetailOut(BaseModel):
    telegram_id: int
    full_name: str
    username: str | None
    avatar_url: str | None
    language: str
    balance: Decimal
    free_questions_today: int
    interests: list[str]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


@router.get("/users/{user_id}", response_model=UserDetailOut)
async def get_user_detail(user_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.telegram_id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="Foydalanuvchi topilmadi")

    interests_result = await db.execute(select(Interest.interest_name).where(Interest.user_id == user_id))
    interests = [row[0] for row in interests_result.all()]

    return UserDetailOut(
        telegram_id=user.telegram_id,
        full_name=user.full_name,
        username=user.username,
        avatar_url=user.avatar_url,
        language=user.language,
        balance=user.balance,
        free_questions_today=user.free_questions_today,
        interests=interests,
        created_at=user.created_at,
    )


class UserTransactionOut(BaseModel):
    id: int
    amount: Decimal
    status: str
    receipt_image_url: str | None
    created_at: datetime
    reviewed_at: datetime | None

    model_config = ConfigDict(from_attributes=True)


@router.get("/users/{user_id}/transactions", response_model=list[UserTransactionOut])
async def get_user_transactions(user_id: int, db: AsyncSession = Depends(get_db)):
    """
    Shu foydalanuvchining BARCHA to'lov tarixi — tasdiqlangan, rad etilgan
    va hali kutilayotganlarning hammasi, eng yangisidan boshlab.
    """
    result = await db.execute(
        select(Transaction)
        .where(Transaction.user_id == user_id)
        .order_by(Transaction.created_at.desc())
    )
    return result.scalars().all()


class UserQuestionOut(BaseModel):
    id: int
    subject: str | None
    question_text: str | None
    image_url: str | None
    ai_answer: str | None
    price_paid: Decimal
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


@router.get("/users/{user_id}/questions", response_model=list[UserQuestionOut])
async def get_user_questions(user_id: int, db: AsyncSession = Depends(get_db)):
    """Shu foydalanuvchining savol-javob tarixi."""
    result = await db.execute(
        select(Question)
        .where(Question.user_id == user_id)
        .order_by(Question.created_at.desc())
    )
    return result.scalars().all()


# ============================================================
# KUTILAYOTGAN TO'LOVLAR (hammasi bo'yicha umumiy ro'yxat)
# ============================================================
class PendingTransactionOut(BaseModel):
    id: int
    user_id: int
    user_full_name: str
    user_username: str | None
    user_avatar_url: str | None
    amount: Decimal
    receipt_image_url: str | None
    created_at: datetime


@router.get("/transactions/pending", response_model=list[PendingTransactionOut])
async def list_pending_transactions(db: AsyncSession = Depends(get_db)):
    """
    Barcha "tasdiqlash kutilayotgan" tranzaksiyalar — admin panelning
    asosiy ish ro'yxati, bir vaqtning o'zida 100+ chekni ko'rish uchun.
    """
    result = await db.execute(
        select(Transaction, User)
        .join(User, User.telegram_id == Transaction.user_id)
        .where(Transaction.status == "pending")
        .order_by(Transaction.created_at.asc())
    )

    return [
        PendingTransactionOut(
            id=t.id,
            user_id=t.user_id,
            user_full_name=u.full_name,
            user_username=u.username,
            user_avatar_url=u.avatar_url,
            amount=t.amount,
            receipt_image_url=t.receipt_image_url,
            created_at=t.created_at,
        )
        for t, u in result.all()
    ]


class ReviewTransactionRequest(BaseModel):
    approved_amount: Decimal | None = None


@router.post("/transactions/{transaction_id}/approve")
async def approve_transaction(
    transaction_id: int,
    body: ReviewTransactionRequest,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Transaction).where(Transaction.id == transaction_id))
    transaction = result.scalar_one_or_none()
    if transaction is None:
        raise HTTPException(status_code=404, detail="Tranzaksiya topilmadi")
    if transaction.status != "pending":
        raise HTTPException(status_code=400, detail="Bu tranzaksiya allaqachon ko'rib chiqilgan")

    user_result = await db.execute(select(User).where(User.telegram_id == transaction.user_id))
    user = user_result.scalar_one()

    final_amount = body.approved_amount if body.approved_amount is not None else transaction.amount

    user.balance += final_amount
    transaction.status = "approved"
    transaction.reviewed_at = datetime.now(timezone.utc)

    await db.commit()

    await notify_user_topup_approved(user.telegram_id, final_amount, user.balance)

    return {"status": "approved", "new_balance": str(user.balance)}


@router.post("/transactions/{transaction_id}/reject")
async def reject_transaction(transaction_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Transaction).where(Transaction.id == transaction_id))
    transaction = result.scalar_one_or_none()
    if transaction is None:
        raise HTTPException(status_code=404, detail="Tranzaksiya topilmadi")
    if transaction.status != "pending":
        raise HTTPException(status_code=400, detail="Bu tranzaksiya allaqachon ko'rib chiqilgan")

    transaction.status = "rejected"
    transaction.reviewed_at = datetime.now(timezone.utc)
    await db.commit()

    await notify_user_topup_rejected(transaction.user_id)

    return {"status": "rejected"}


# ============================================================
# UMUMIY STATISTIKA (admin panel bosh sahifasi uchun)
# ============================================================
class StatsOut(BaseModel):
    total_users: int
    total_pending: int
    total_approved: int
    total_rejected: int
    total_revenue: Decimal
    total_questions: int


@router.get("/stats", response_model=StatsOut)
async def get_stats(db: AsyncSession = Depends(get_db)):
    total_users = (await db.execute(select(func.count(User.telegram_id)))).scalar_one()

    tx_counts = (await db.execute(
        select(Transaction.status, func.count(Transaction.id)).group_by(Transaction.status)
    )).all()
    counts = {status: count for status, count in tx_counts}

    revenue_result = (await db.execute(
        select(func.coalesce(func.sum(Transaction.amount), 0)).where(Transaction.status == "approved")
    )).scalar_one()

    total_questions = (await db.execute(select(func.count(Question.id)))).scalar_one()

    return StatsOut(
        total_users=total_users,
        total_pending=counts.get("pending", 0),
        total_approved=counts.get("approved", 0),
        total_rejected=counts.get("rejected", 0),
        total_revenue=revenue_result,
        total_questions=total_questions,
    )

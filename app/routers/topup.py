"""
Balansni to'ldirish oqimi:
1. Foydalanuvchi summa kiritadi -> karta raqami va ko'rsatma qaytariladi, "pending" tranzaksiya yaratiladi
2. Foydalanuvchi chek rasmini yuklaydi -> tranzaksiyaga biriktiriladi
3. Admin panel orqali tasdiqlanadi/rad etiladi (alohida admin routerida)
"""
import base64
import os

from fastapi import APIRouter, Depends, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models.models import Transaction
from app.schemas.schemas import CreateTopUpRequest, CreateTopUpResponse, TransactionOut
from app.services.telegram_auth import get_current_user_data
from app.routers.profile import get_or_create_user

router = APIRouter(prefix="/api/topup", tags=["topup"])

# Bank kartasi raqami - .env orqali sozlanadi, kodga yozilmaydi (xavfsizlik va moslashuvchanlik uchun)
PAYMENT_CARD_NUMBER = os.getenv("PAYMENT_CARD_NUMBER", "8600 0000 0000 0000")
PAYMENT_CARD_OWNER = os.getenv("PAYMENT_CARD_OWNER", "F.I.SH")

# Chek rasmi uchun maksimal hajm (5 MB) — bazani shishirib yubormaslik uchun
MAX_RECEIPT_SIZE_BYTES = 5 * 1024 * 1024


def _build_transaction_out(t: Transaction) -> TransactionOut:
    """Transaction obyektidan TransactionOut yasaydi (relationship maydonlariga tegmasdan)."""
    return TransactionOut(
        id=t.id,
        amount=t.amount,
        status=t.status,
        receipt_image_url=t.receipt_image_url,
        created_at=t.created_at,
    )


@router.post("/create", response_model=CreateTopUpResponse)
async def create_topup_request(
    body: CreateTopUpRequest,
    db: AsyncSession = Depends(get_db),
    tg_user: dict = Depends(get_current_user_data),
):
    """
    Foydalanuvchi to'ldirmoqchi bo'lgan summani kiritadi.
    Natijada "kutilmoqda" holatidagi tranzaksiya yaratiladi va karta raqami qaytariladi.
    """
    user = await get_or_create_user(db, tg_user)

    transaction = Transaction(
        user_id=user.telegram_id,
        amount=body.amount,
        status="pending",
    )
    db.add(transaction)
    await db.commit()
    await db.refresh(transaction)

    return CreateTopUpResponse(
        transaction_id=transaction.id,
        card_number=PAYMENT_CARD_NUMBER,
        amount=body.amount,
        instructions=(
            f"{PAYMENT_CARD_NUMBER} ({PAYMENT_CARD_OWNER}) kartasiga "
            f"{body.amount} so'm o'tkazing, so'ng chek rasmini yuklang."
        ),
    )


@router.post("/{transaction_id}/upload-receipt", response_model=TransactionOut)
async def upload_receipt(
    transaction_id: int,
    receipt: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    tg_user: dict = Depends(get_current_user_data),
):
    """
    Foydalanuvchi to'lov chekini yuklaydi. Bu tranzaksiya admin
    panelida "tasdiqlash kutilmoqda" ro'yxatida ko'rinadi.

    MUHIM: rasm diskka emas, balki bazaning o'ziga (base64 ko'rinishida)
    saqlanadi. Sabab: Railway kabi platformalarda disk vaqtinchalik —
    har qayta deploy bo'lganda fayllar o'chib ketadi, lekin baza saqlanib qoladi.
    """
    user = await get_or_create_user(db, tg_user)

    result = await db.execute(
        select(Transaction).where(
            Transaction.id == transaction_id,
            Transaction.user_id == user.telegram_id,
        )
    )
    transaction = result.scalar_one()

    contents = await receipt.read()
    if len(contents) > MAX_RECEIPT_SIZE_BYTES:
        from fastapi import HTTPException
        raise HTTPException(status_code=413, detail="Rasm hajmi juda katta (5 MB dan kichik bo'lishi kerak)")

    content_type = receipt.content_type or "image/jpeg"
    base64_data = base64.b64encode(contents).decode("utf-8")
    transaction.receipt_image_url = f"data:{content_type};base64,{base64_data}"

    await db.commit()
    await db.refresh(transaction)

    # TODO: bu yerda admin botiga/panelga "yangi chek keldi" deb bildirishnoma yuborish kerak
    # (masalan Telegram bot orqali admin guruhiga xabar, yoki websocket orqali admin panelga signal)

    return _build_transaction_out(transaction)


@router.get("/history", response_model=list[TransactionOut])
async def get_my_transactions(
    db: AsyncSession = Depends(get_db),
    tg_user: dict = Depends(get_current_user_data),
):
    """Foydalanuvchining barcha balans to'ldirish tarixi (sozlamalar bo'limi uchun)."""
    user = await get_or_create_user(db, tg_user)

    result = await db.execute(
        select(Transaction)
        .where(Transaction.user_id == user.telegram_id)
        .order_by(Transaction.created_at.desc())
    )
    return [_build_transaction_out(t) for t in result.scalars().all()]

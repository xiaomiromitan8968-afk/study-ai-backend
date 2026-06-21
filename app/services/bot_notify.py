"""
Telegram bot orqali foydalanuvchiga avtomatik xabar yuborish.

Eslatma: "SMS keladi" deganingiz aslida bu yerda Telegram xabari orqali
amalga oshiriladi - bu arzonroq va tezroq, chunki foydalanuvchi allaqachon
botda. Agar haqiqiy SMS xohlasangiz, bu yerga Eskiz.uz yoki Play Mobile
kabi O'zbek SMS-shlyuz xizmatini ulash mumkin.
"""
import os
import httpx
from decimal import Decimal

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
TELEGRAM_API_URL = f"https://api.telegram.org/bot{BOT_TOKEN}"


async def _send_telegram_message(chat_id: int, text: str) -> None:
    async with httpx.AsyncClient() as client:
        await client.post(
            f"{TELEGRAM_API_URL}/sendMessage",
            json={"chat_id": chat_id, "text": text, "parse_mode": "HTML"},
        )


async def notify_user_topup_approved(telegram_id: int, amount: Decimal, new_balance: Decimal) -> None:
    text = (
        f"✅ To'lovingiz tasdiqlandi!\n\n"
        f"Balansingizga <b>{amount} so'm</b> qo'shildi.\n"
        f"Joriy balans: <b>{new_balance} so'm</b>"
    )
    await _send_telegram_message(telegram_id, text)


async def notify_user_topup_rejected(telegram_id: int) -> None:
    text = (
        "❌ To'lov amalga oshmadi.\n\n"
        "Chek tasdiqlanmadi. Agar bu xato deb hisoblasangiz, "
        "iltimos admin bilan bog'laning."
    )
    await _send_telegram_message(telegram_id, text)

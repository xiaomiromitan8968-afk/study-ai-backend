"""
Telegram Mini App autentifikatsiyasi.

MUHIM: Mini App frontendidan kelgan initData har doim tekshirilishi shart!
Aks holda har qanday odam o'zini boshqa foydalanuvchi (masalan adminning o'zi)
qilib ko'rsatib, balansga ruxsatsiz kira oladi.

Telegram initData'ni HMAC-SHA256 orqali imzolaydi, bot tokenidan kelib chiqib.
Biz shu imzoni qayta hisoblab, mos kelishini tekshiramiz.
"""
import hashlib
import hmac
import json
import os
import time
from urllib.parse import parse_qsl

from fastapi import Header, HTTPException

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
# initData necha soniyagacha "yangi" hisoblanadi (xavfsizlik uchun, replay-attack oldini olish)
MAX_AUTH_AGE_SECONDS = 86400  # 24 soat


def validate_init_data(init_data: str, bot_token: str = BOT_TOKEN) -> dict:
    """
    Telegram Mini App initData satrini tekshiradi va foydalanuvchi
    ma'lumotlarini qaytaradi. Agar imzo noto'g'ri bo'lsa, xato chiqaradi.
    """
    if not init_data:
        raise HTTPException(status_code=401, detail="initData topilmadi")

    parsed = dict(parse_qsl(init_data, strict_parsing=True))
    received_hash = parsed.pop("hash", None)
    if not received_hash:
        raise HTTPException(status_code=401, detail="hash topilmadi")

    # auth_date eskirganmi tekshiramiz
    auth_date = int(parsed.get("auth_date", "0"))
    if time.time() - auth_date > MAX_AUTH_AGE_SECONDS:
        raise HTTPException(status_code=401, detail="initData eskirgan, qayta kiring")

    # Telegram hujjatlashtirilgan algoritm: kalitlarni alifbo tartibida tiz,
    # "key=value" qilib \n bilan birlashtir, shundan secret_key bilan HMAC hisoblanadi
    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(parsed.items()))

    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    calculated_hash = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()

    if not hmac.compare_digest(calculated_hash, received_hash):
        raise HTTPException(status_code=401, detail="Imzo mos kelmadi — ruxsat yo'q")

    user_json = parsed.get("user")
    if not user_json:
        raise HTTPException(status_code=401, detail="Foydalanuvchi ma'lumoti topilmadi")

    return json.loads(user_json)


async def get_current_user_data(x_telegram_init_data: str = Header(...)) -> dict:
    """
    FastAPI dependency: har bir himoyalangan endpoint shu orqali
    "kim so'rov yuboryapti"ni xavfsiz biladi.

    Frontend har bir so'rovda 'X-Telegram-Init-Data' headerini yuborishi shart.
    """
    return validate_init_data(x_telegram_init_data)

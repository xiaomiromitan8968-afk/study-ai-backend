"""
Admin panel uchun login/parol + JWT token orqali autentifikatsiya.

Ishlash tartibi:
1. Admin /api/admin/login ga login va parol yuboradi
2. Agar to'g'ri bo'lsa, server JWT token qaytaradi (24 soat amal qiladi)
3. Admin panel keyingi barcha so'rovlarda shu tokenni
   "Authorization: Bearer <token>" headerida yuboradi
4. Server har bir so'rovda tokenni tekshiradi

MUHIM: login va parol .env faylida saqlanadi (ADMIN_USERNAME, ADMIN_PASSWORD).
Ishlab chiqarishda buni albatta murakkab parolga almashtiring.
"""
import os
from datetime import datetime, timedelta, timezone

from fastapi import Header, HTTPException
from jose import jwt, JWTError

ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
JWT_SECRET = os.getenv("JWT_SECRET", "")
JWT_ALGORITHM = "HS256"
TOKEN_EXPIRE_HOURS = 24


def create_admin_token() -> str:
    """Login muvaffaqiyatli bo'lganda chaqiriladi — yangi JWT token yaratadi."""
    expire = datetime.now(timezone.utc) + timedelta(hours=TOKEN_EXPIRE_HOURS)
    payload = {"sub": "admin", "exp": expire}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def verify_login(username: str, password: str) -> bool:
    """Login va parolni .env dagi qiymatlar bilan solishtiradi."""
    if not ADMIN_PASSWORD or not JWT_SECRET:
        raise HTTPException(
            status_code=500,
            detail="Server sozlanmagan: ADMIN_PASSWORD yoki JWT_SECRET .env faylida yo'q",
        )
    return username == ADMIN_USERNAME and password == ADMIN_PASSWORD


async def verify_admin_token(authorization: str = Header(...)) -> None:
    """
    FastAPI dependency: barcha himoyalangan /api/admin/* endpointlar
    shu orqali "bu chindan ham tizimga kirgan admin"ligini tekshiradi.

    Frontend har bir so'rovda 'Authorization: Bearer <token>' headerini yuboradi.
    """
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Token topilmadi")

    token = authorization.removeprefix("Bearer ").strip()
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        if payload.get("sub") != "admin":
            raise HTTPException(status_code=401, detail="Token yaroqsiz")
    except JWTError:
        raise HTTPException(status_code=401, detail="Token yaroqsiz yoki muddati o'tgan, qayta kiring")

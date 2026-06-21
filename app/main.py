"""
Asosiy FastAPI ilova kirish nuqtasi.

Ishga tushirish: uvicorn app.main:app --reload
"""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.database import engine, Base
from app.routers import profile, questions, topup, admin


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Ilova ishga tushganda jadvallar mavjudligini tekshiradi/yaratadi
    # (Eslatma: ishlab chiqarishda Alembic migratsiyalaridan foydalanish tavsiya etiladi)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield


app = FastAPI(title="O'quv yordamchisi API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Mini App Telegram domenidan ishlaydi, shuning uchun ochiq
    allow_methods=["*"],
    allow_headers=["*"],
)

STORAGE_DIR = os.getenv("STORAGE_DIR", "storage")
os.makedirs(STORAGE_DIR, exist_ok=True)
app.mount("/storage", StaticFiles(directory=STORAGE_DIR), name="storage")

app.include_router(profile.router)
app.include_router(questions.router)
app.include_router(topup.router)
app.include_router(admin.public_router)
app.include_router(admin.router)


@app.get("/health")
async def health_check():
    return {"status": "ok"}

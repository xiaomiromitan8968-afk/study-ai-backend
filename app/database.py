"""
Ma'lumotlar bazasi ulanishi va sozlamalari.
"""
import os
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase

# Masalan: postgresql+asyncpg://user:password@localhost:5432/studyai
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@localhost:5432/studyai"
)

# Railway (va boshqa ko'plab hostinglar) odatda "postgresql://" yoki "postgres://"
# formatida manzil beradi. Bizning kodimiz esa asyncpg drayverini ishlatadi,
# shuning uchun manzilni avtomatik "postgresql+asyncpg://" ga o'giramiz —
# shunda .env'da qaysi format kelishidan qat'iy nazar to'g'ri ishlaydi.
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+asyncpg://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1)

engine = create_async_engine(DATABASE_URL, echo=False, future=True)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """Barcha modellar uchun asosiy klass."""
    pass


async def get_db():
    """FastAPI dependency — har bir so'rov uchun yangi session beradi."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()

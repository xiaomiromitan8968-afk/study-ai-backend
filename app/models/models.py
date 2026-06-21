"""
Ma'lumotlar bazasi modellari (jadvallar).
Avval ko'rsatilgan ERD sxemasiga mos: Users, Interests, Questions, Transactions, Admins.
"""
from datetime import datetime, date
from decimal import Decimal
from sqlalchemy import (
    BigInteger, String, Text, Numeric, Integer, Date,
    DateTime, ForeignKey, func
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class User(Base):
    __tablename__ = "users"

    telegram_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(255))
    username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    language: Mapped[str] = mapped_column(String(10), default="uz")
    avatar_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    balance: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    free_questions_today: Mapped[int] = mapped_column(Integer, default=2)
    last_reset_date: Mapped[date] = mapped_column(Date, default=date.today)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    interests: Mapped[list["Interest"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    questions: Mapped[list["Question"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    transactions: Mapped[list["Transaction"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Interest(Base):
    __tablename__ = "interests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.telegram_id", ondelete="CASCADE"))
    interest_name: Mapped[str] = mapped_column(String(100))

    user: Mapped["User"] = relationship(back_populates="interests")


class Question(Base):
    __tablename__ = "questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.telegram_id", ondelete="CASCADE"))

    subject: Mapped[str | None] = mapped_column(String(100), nullable=True)
    question_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    # MUHIM: rasm/ovoz fayllarning o'zi emas, "data:image/jpeg;base64,..." ko'rinishidagi
    # to'liq matn shu yerga to'g'ridan-to'g'ri yoziladi (diskka emas, bazaga) — sababi
    # Railway kabi platformalarda disk vaqtinchalik, har qayta deploy bo'lganda fayllar yo'qoladi.
    image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    voice_url: Mapped[str | None] = mapped_column(Text, nullable=True)

    ai_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    price_paid: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship(back_populates="questions")


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.telegram_id", ondelete="CASCADE"))

    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending | approved | rejected
    # MUHIM: rasm faylning o'zi emas, balki "data:image/jpeg;base64,..." ko'rinishidagi
    # to'liq matn shu yerga to'g'ridan-to'g'ri yoziladi. Sabab: Railway kabi platformalarda
    # disk vaqtinchalik bo'ladi — har qayta deploy bo'lganda fayllar o'chib ketadi.
    # Bazaga saqlash esa doimiy va ishonchli. Shuning uchun String emas, Text ishlatiladi.
    receipt_image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by_admin: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship(back_populates="transactions")


class Admin(Base):
    __tablename__ = "admins"

    telegram_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(50), default="moderator")  # super_admin | moderator

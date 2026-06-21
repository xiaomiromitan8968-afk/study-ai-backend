"""
API uchun kirish/chiqish ma'lumot formatlari (Pydantic sxemalari).
"""
from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict


class UserProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    telegram_id: int
    full_name: str
    username: str | None
    language: str
    avatar_url: str | None
    balance: Decimal
    free_questions_today: int
    interests: list[str] = []


class UpdateInterestsRequest(BaseModel):
    interests: list[str]


class UpdateLanguageRequest(BaseModel):
    language: str  # "uz" | "ru" | "en"


class AskQuestionRequest(BaseModel):
    subject: str | None = None
    question_text: str | None = None
    # rasm/ovoz alohida multipart/form-data orqali yuboriladi (fayl sifatida)


class AskQuestionResponse(BaseModel):
    answer: str
    price_paid: Decimal
    remaining_free_questions: int
    new_balance: Decimal


class CreateTopUpRequest(BaseModel):
    amount: Decimal


class CreateTopUpResponse(BaseModel):
    transaction_id: int
    card_number: str
    amount: Decimal
    instructions: str


class UploadReceiptRequest(BaseModel):
    transaction_id: int
    # receipt_image alohida fayl sifatida yuboriladi


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    amount: Decimal
    status: str
    receipt_image_url: str | None = None
    created_at: datetime


class QuestionHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    subject: str | None
    question_text: str | None
    ai_answer: str | None
    price_paid: Decimal
    created_at: datetime
